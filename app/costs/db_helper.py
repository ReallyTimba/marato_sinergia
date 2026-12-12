# app/costs/db_helper.py
"""
Costs 模块数据库粘合层与状态总管 (Repository & Orchestrator)
负责对接 app.db_manager.Database，并将数据喂给 eq5d / aids / calculator 三个纯逻辑引擎。
"""
from __future__ import annotations

import datetime

from app.config import CONSENT_PURPOSES
from app.costs.aids import get_aid_recommendations, summarize_aids
from app.costs.calculator import (
    LEGAL_CARE_HOURLY_EUR,
    calculate_waiting_impact,
    get_stage_benchmark,
    summarize_expenses,
)
from app.costs.eq5d import (
    DIMENSIONS,
    evaluate_eq5d,
    should_reassess,
    spanish_utility_index,
    validate_scores,
)
from app.db_manager import Database

EQ5D_TABLE_DEF = {
    'id': 'INTEGER PRIMARY KEY',
    'date': 'TEXT NOT NULL',
    'mobility': 'INTEGER NOT NULL',
    'self_care': 'INTEGER NOT NULL',
    'usual_activities': 'INTEGER NOT NULL',
    'pain': 'INTEGER NOT NULL',
    'anxiety': 'INTEGER NOT NULL',
    'profile': 'TEXT',
    'utility': 'REAL',
    'note': 'TEXT',
    'created_at': 'TEXT',
}

_READY_DB_FILE: str | None = None


def ensure_schema() -> None:
    """
    确保 eq5d_log 表与 disease_type 设置列已注册并在当前 SQLite 文件中建好。
    即使主分支的 db_manager.py 尚未合入新字段，或测试时切换了 DB_FILE，也能自动补齐。
    """
    global _READY_DB_FILE
    if _READY_DB_FILE == Database.DB_FILE:
        return

    if 'disease_type' not in Database.COLUMNS:
        Database.COLUMNS['disease_type'] = "TEXT DEFAULT 'em'"

    if 'eq5d_log' not in Database.TABLES:
        Database.TABLES['eq5d_log'] = EQ5D_TABLE_DEF

    if 'aids' in Database.TABLES and 'updated_at' not in Database.TABLES['aids']:
        Database.TABLES['aids']['updated_at'] = 'TEXT'

    if 'eq5d_log' not in Database.PERSONAL_TABLES:
        Database.PERSONAL_TABLES = (*Database.PERSONAL_TABLES, 'eq5d_log')

    Database.initialize()
    _READY_DB_FILE = Database.DB_FILE


def _now_precise() -> str:
    """精确到微秒的 ISO 时间戳，确保同一秒内先后点击或测试也能严格区分顺序。"""
    return datetime.datetime.now().isoformat()


def _today_iso(today: str | None = None) -> str:
    return today or datetime.date.today().isoformat()


# =====================================================================
# 1. 基础设置：病种 (EM / ELA) 与 GDPR 隐私授权状态
# =====================================================================

def get_disease_type() -> str:
    ensure_schema()
    val = Database.get('disease_type')
    return val if val in ('em', 'ela') else 'em'


def set_disease_type(disease_type: str) -> None:
    ensure_schema()
    clean = 'ela' if (disease_type or '').lower() == 'ela' else 'em'
    Database.set(disease_type=clean)


def get_privacy_consents() -> dict[str, bool]:
    """读取与社工报告导出、政策研究相关的 GDPR 授权状态。"""
    ensure_schema()
    all_consents = Database.get_consents()
    return {
        'share_professional': all_consents.get('share_professional', False),
        'research': all_consents.get('research', False),
    }


def set_privacy_consent(purpose: str, granted: bool) -> None:
    ensure_schema()
    if purpose in CONSENT_PURPOSES:
        Database.set_consent(purpose, granted)


# =====================================================================
# 2. EQ-5D-5L 测评记录存取
# =====================================================================

def save_eq5d(scores: dict, date: str | None = None, note: str = '') -> int:
    """保存一次 EQ-5D-5L 测评结果，返回新增行 id。"""
    ensure_schema()
    clean = validate_scores(scores)
    profile = ''.join(str(clean[k]) for k in DIMENSIONS)
    utility = spanish_utility_index(clean)
    return Database.add(
        'eq5d_log',
        date=_today_iso(date),
        mobility=clean['mobility'],
        self_care=clean['self_care'],
        usual_activities=clean['usual_activities'],
        pain=clean['pain'],
        anxiety=clean['anxiety'],
        profile=profile,
        utility=utility,
        note=note or None,
        created_at=_now_precise(),
    )


def get_eq5d_history() -> list[dict]:
    """获取全部 EQ-5D 历史记录（按日期与写入先后严格升序排列）。"""
    ensure_schema()
    rows = Database.get_rows('eq5d_log', date_column='date')
    rows.sort(key=lambda r: (r.get('date') or '', r.get('id') or 0))
    return rows


def get_latest_and_previous_eq5d() -> tuple[dict | None, dict | None]:
    """返回 (最新一次记录, 上一次记录)，供恶化趋势对比。"""
    history = get_eq5d_history()
    if not history:
        return None, None
    if len(history) == 1:
        return history[-1], None
    return history[-1], history[-2]


# =====================================================================
# 3. 开销与家庭照护记录 (expenses) 增删查
# =====================================================================

def add_expense(
    category: str,
    amount: float = 0.0,
    hours: float | None = None,
    date: str | None = None,
    description: str = '',
) -> int:
    """
    新增一笔疾病相关开销或家人无偿照护时长。
    - 常规开销: add_expense('therapy', amount=45.0)
    - 家人无偿照护: add_expense('care', amount=0.0, hours=10.0)
    """
    ensure_schema()
    return Database.add(
        'expenses',
        date=_today_iso(date),
        category=category,
        amount=float(amount or 0.0),
        hours=float(hours) if hours is not None else None,
        description=description or None,
    )


def delete_expense(expense_id: int) -> None:
    ensure_schema()
    Database.delete('expenses', expense_id)


def get_expenses(start: str | None = None, end: str | None = None) -> list[dict]:
    ensure_schema()
    rows = Database.get_rows('expenses', start=start, end=end, date_column='date')
    rows.sort(key=lambda r: (r.get('date') or '', r.get('id') or 0), reverse=True)
    return rows


# =====================================================================
# 4. 补助申请进度 (aids) 增删改查
# =====================================================================

def add_aid(
    aid_type: str,
    applied_on: str,
    name: str = '',
    status: str = 'pending',
    resolved_on: str | None = None,
    amount: float | None = None,
    note: str = '',
) -> int:
    """
    新增一条补助申请记录。
    aid_type: 'disability' | 'dependency' | 'other'
    status: 'pending' | 'granted' | 'denied'
    """
    ensure_schema()
    ts = _now_precise()
    return Database.add(
        'aids',
        type=aid_type,
        name=name or None,
        applied_on=applied_on,
        resolved_on=resolved_on or None,
        status=status,
        amount=float(amount) if amount is not None else None,
        note=note or None,
        created_at=ts,
        updated_at=ts,
    )


def update_aid(aid_id: int, **fields) -> None:
    """更新补助状态，如获批：update_aid(1, status='granted', resolved_on='2026-12-12', amount=315.9)"""
    ensure_schema()
    allowed = {'type', 'name', 'applied_on', 'resolved_on', 'status', 'amount', 'note'}
    clean_fields = {k: v for k, v in fields.items() if k in allowed}
    if clean_fields:
        clean_fields['updated_at'] = _now_precise()
        Database.update('aids', aid_id, **clean_fields)


def delete_aid(aid_id: int) -> None:
    ensure_schema()
    Database.delete('aids', aid_id)


def get_aids() -> list[dict]:
    ensure_schema()
    return Database.get_rows('aids', date_column='applied_on')


# =====================================================================
# 5. 外部只读联动 (daily_log) 与 一站式页面状态总管
# =====================================================================

def get_recent_daily_logs(days: int = 14, today: str | None = None) -> list[dict]:
    """只读读取队友 daily_log 表最近 N 天的记录（若无数据则返回空列表，绝不报错）。"""
    ensure_schema()
    try:
        end_dt = datetime.date.fromisoformat(_today_iso(today))
        start_iso = (end_dt - datetime.timedelta(days=days - 1)).isoformat()
        return Database.get_rows('daily_log', start=start_iso, end=end_dt.isoformat())
    except Exception:
        return []


def get_costs_snapshot(
    care_hourly_rate: float = LEGAL_CARE_HOURLY_EUR,
    today: str | None = None,
) -> dict:
    """
    【UI 唯一需要调用的总管函数】
    一次性读取数据库并运行全部三个计算引擎，返回页面渲染所需的完整字典。
    """
    today_str = _today_iso(today)
    disease_type = get_disease_type()
    consents = get_privacy_consents()

    eq5d_history = get_eq5d_history()
    latest_row = eq5d_history[-1] if eq5d_history else None
    prev_row = eq5d_history[-2] if len(eq5d_history) >= 2 else None
    eq5d_eval = evaluate_eq5d(latest_row, prev_row) if latest_row else None
    severity = eq5d_eval['severity'] if eq5d_eval else 'mild'

    recent_logs = get_recent_daily_logs(days=14, today=today_str)
    reassess_prompt = should_reassess(
        last_eval_date=latest_row['date'] if latest_row else None,
        recent_daily_logs=recent_logs,
        today=today_str,
    )

    aids_rows = get_aids()
    aids_summary = summarize_aids(aids_rows, today=today_str)
    recommendations = get_aid_recommendations(
        eq5d_result=eq5d_eval,
        aids_rows=aids_rows,
        disease_type=disease_type,
        recent_daily_logs=recent_logs,
        today=today_str,
        eq5d_history=eq5d_history,
    )

    expenses_rows = get_expenses()
    benchmark = get_stage_benchmark(disease_type=disease_type, severity=severity)
    expenses_summary = summarize_expenses(expenses_rows, care_hourly_rate=care_hourly_rate)
    waiting_impact = calculate_waiting_impact(
        expenses_rows=expenses_rows,
        aids_rows=aids_rows,
        disease_type=disease_type,
        severity=severity,
        care_hourly_rate=care_hourly_rate,
        today=today_str,
    )

    return {
        'today': today_str,
        'disease_type': disease_type,
        'consents': consents,
        # 1. EQ-5D 状态与重测提示
        'latest_eq5d_row': latest_row,
        'eq5d': eq5d_eval,
        'reassess': reassess_prompt,
        # 2. 补助列表与行动建议
        'aids': aids_summary,
        'recommendations': recommendations,
        # 3. 温和参考基准、日常支出分类与底部折叠区的等待期隐性成本报告
        'benchmark': benchmark,
        'expenses_rows': expenses_rows,
        'expenses_summary': expenses_summary,
        'waiting_impact': waiting_impact,
    }