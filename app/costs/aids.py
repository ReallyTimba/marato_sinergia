# app/costs/aids.py
"""
补助申请进度追踪与申请时机规则引擎（纯逻辑，不依赖数据库和 UI）
政策基准（见挑战赛 PPT 第 6-7 页）：
  - 60 天：加泰罗尼亚 Pla Cura 目标等待期
  - 180 天：西班牙法律规定的审批上限
  - 261 天：加泰罗尼亚现实平均等待天数
"""
from __future__ import annotations

import datetime

from app.costs.eq5d import HIGH_FATIGUE_THRESHOLD, evaluate_eq5d

PLA_CURA_TARGET_DAYS = 60
LEGAL_MAX_WAIT_DAYS = 180
CATALONIA_AVG_WAIT_DAYS = 261


def _parse_date(d: str | datetime.date | None) -> datetime.date | None:
    if not d:
        return None
    return d if isinstance(d, datetime.date) else datetime.date.fromisoformat(str(d))


def analyze_aid_wait(aid: dict, today: str | None = None) -> dict:
    """
    计算单条补助记录的等待天数与政策超期状态。
    输入 aid 字典结构对齐 Database.TABLES['aids']。
    """
    today_dt = _parse_date(today) or datetime.date.today()
    applied_dt = _parse_date(aid.get('applied_on'))
    resolved_dt = _parse_date(aid.get('resolved_on'))
    status = aid.get('status') or 'pending'

    if not applied_dt:
        return {
            **aid,
            'days_waited': 0,
            'milestone': 'unknown',
            'is_overdue_legal': False,
        }

    # 若已出结果（获批或被拒）且填了获批日期，等待天数定格在获批日；否则算到今天
    end_dt = resolved_dt if (resolved_dt and status != 'pending') else today_dt
    days_waited = max(0, (end_dt - applied_dt).days)

    if days_waited > CATALONIA_AVG_WAIT_DAYS:
        milestone = 'over_cat_average'     # > 261 天
    elif days_waited > LEGAL_MAX_WAIT_DAYS:
        milestone = 'over_legal_limit'     # 181 .. 261 天（超法定上限）
    elif days_waited > PLA_CURA_TARGET_DAYS:
        milestone = 'over_pla_cura'        # 61 .. 180 天（超 Pla Cura 目标）
    else:
        milestone = 'within_pla_cura'      # <= 60 天

    return {
        **aid,
        'days_waited': days_waited,
        'milestone': milestone,
        'is_overdue_legal': status == 'pending' and days_waited > LEGAL_MAX_WAIT_DAYS,
    }


def summarize_aids(aids_rows: list[dict], today: str | None = None) -> dict:
    """
    汇总用户所有的补助记录，提取最早等待起点（供计算器算等待期垫付成本）。
    """
    analyzed = [analyze_aid_wait(r, today=today) for r in aids_rows]
    pending = [a for a in analyzed if a.get('status') == 'pending']
    granted = [a for a in analyzed if a.get('status') == 'granted']

    # 总获批月度补贴额（EUR/月）
    monthly_granted_eur = sum(float(a.get('amount') or 0) for a in granted)

    # 找到最早申请日期（历史全部 & 当前仍在排队的申请），用于后续统计“等待期家庭累计垫付成本”
    applied_dates = [a['applied_on'] for a in analyzed if a.get('applied_on')]
    earliest_applied = min(applied_dates) if applied_dates else None

    pending_dates = [a['applied_on'] for a in pending if a.get('applied_on')]
    earliest_pending = min(pending_dates) if pending_dates else None

    return {
        'items': analyzed,
        'has_any': len(analyzed) > 0,
        'pending_count': len(pending),
        'granted_count': len(granted),
        'monthly_granted_eur': round(monthly_granted_eur, 2),
        'earliest_applied_on': earliest_applied,
        'earliest_pending_on': earliest_pending,
        'max_days_waited': max((a['days_waited'] for a in analyzed), default=0),
    }


def _check_post_grant_worsening(
    eq5d_result: dict | None,
    eq5d_history: list[dict] | None,
    dep_aids: list[dict],
) -> tuple[bool, list[str]]:
    """
    判断在依赖补助【获批之后】，患者是否又新做过更差的 EQ-5D 自评。
    - 刚点“标记今日获批”时，尚无获批后的新自评 -> 返回 (False, [])，不误弹调级提醒；
    - 获批后若再次自评且较获批时基线（或获批后首次自评）发生显著恶化 -> 返回 (True, worsened_dims)。
    """
    granted_deps = [a for a in dep_aids if a.get('status') == 'granted']
    if not granted_deps or not eq5d_result:
        return False, []

    # 兼容未传 eq5d_history 的纯函数单测调用
    if eq5d_history is None:
        return bool(eq5d_result.get('worsened')), list(eq5d_result.get('worsened_dims') or [])

    if not eq5d_history:
        return False, []

    latest_grant = max(
        granted_deps,
        key=lambda a: (
            a.get('resolved_on') or a.get('applied_on') or '',
            a.get('updated_at') or a.get('created_at') or '',
            a.get('id') or 0,
        ),
    )
    res_date = latest_grant.get('resolved_on') or latest_grant.get('applied_on') or ''
    res_ts = latest_grant.get('updated_at') or latest_grant.get('created_at') or ''

    def _is_after_grant(row: dict) -> bool:
        eq_date = row.get('date') or ''
        eq_ts = row.get('created_at') or ''
        if res_date and eq_date:
            if eq_date > res_date:
                return True
            if eq_date < res_date:
                return False
            # 同一天内（如路演现场演示）：比较精确时间戳
            return bool(eq_ts and res_ts and eq_ts > res_ts)
        return bool(eq_ts and res_ts and eq_ts > res_ts)

    before_or_at = [r for r in eq5d_history if not _is_after_grant(r)]
    after = [r for r in eq5d_history if _is_after_grant(r)]

    if not after:
        return False, []

    latest_after = after[-1]
    baselines: list[dict] = []
    if before_or_at:
        baselines.append(before_or_at[-1])
    else:
        if len(after) >= 2:
            baselines.append(after[0])
            if after[-2] is not after[0]:
                baselines.append(after[-2])

    for base in baselines:
        cmp = evaluate_eq5d(latest_after, base)
        if cmp['worsened']:
            return True, cmp['worsened_dims']

    return False, []


def get_aid_recommendations(
    eq5d_result: dict | None,
    aids_rows: list[dict],
    disease_type: str = 'em',
    recent_daily_logs: list[dict] | None = None,
    today: str | None = None,
    eq5d_history: list[dict] | None = None,
) -> list[dict]:
    """
    核心补助顾问引擎：判断【何时申请】、【申请哪种】、【是否需要调级或催办】。
    返回列表格式对齐 ml/daily/runtime.py：
      [{'code': str, 'level': 'info'|'medium'|'high', 'because': list[str]}, ...]
    """
    disease = (disease_type or 'em').lower()
    analyzed_aids = [analyze_aid_wait(r, today=today) for r in aids_rows]

    has_disability = any(
        a.get('type') == 'disability' and a.get('status') in ('pending', 'granted')
        for a in analyzed_aids
    )
    dep_aids = [
        a for a in analyzed_aids
        if a.get('type') == 'dependency' and a.get('status') in ('pending', 'granted')
    ]
    has_dependency = len(dep_aids) > 0
    has_granted_dependency = any(a.get('status') == 'granted' for a in dep_aids)
    has_pending_dependency = any(a.get('status') == 'pending' for a in dep_aids)

    # 检查近期日常打卡是否有持续高疲劳（>= HIGH_FATIGUE_THRESHOLD 分的天数 >= 5 天）
    high_fatigue_recently = False
    if recent_daily_logs:
        high_days = sum(
            1 for r in recent_daily_logs
            if (r.get('fatigue') or 0) >= HIGH_FATIGUE_THRESHOLD
        )
        high_fatigue_recently = high_days >= 5

    recs: list[dict] = []

    # --- 规则 1：ELA（渐冻症）快速通道最高优提醒（PPT 第 6, 8, 11 页）---
    if disease == 'ela':
        if not has_dependency or not has_disability:
            recs.append({
                'code': 'apply_ela_fast_track',
                'level': 'high',
                'because': ['disease_ela_rapid_progression', 'ela_grau_iii_plus_support'],
            })

    # 如果用户还没做过 EQ-5D 测评，温和引导先花 15 秒自测（但依然检查已有申请是否超期）
    if not eq5d_result:
        recs.append({
            'code': 'complete_eq5d_first',
            'level': 'info',
            'because': ['eq5d_needed_for_personalized_advice'],
        })
    else:
        severity = eq5d_result['severity']          # 'none' | 'mild' | 'moderate' | 'severe'
        adl_impact = eq5d_result['adl_impact']      # 行动与自理最高分 (1..5)
        worsened = eq5d_result['worsened']          # 是否比上次显著恶化 (MID >= 0.07)
        worsened_dims = eq5d_result['worsened_dims']

        # --- 规则 2：残疾证 (Certificado de Discapacidad >=33%) 早期提醒 ---
        # 不用等到卧床，只要有轻度以上受限或慢性高疲劳，就建议申请以获税务/职场/辅具保护
        if not has_disability and (severity != 'none' or high_fatigue_recently):
            reasons = []
            if severity != 'none':
                reasons.append(f'eq5d_severity_{severity}')
            if high_fatigue_recently:
                reasons.append('frequent_high_fatigue_in_log')
            reasons.append('disability_33_early_benefits')
            recs.append({
                'code': 'apply_disability_certificate',
                'level': 'info' if severity == 'mild' else 'medium',
                'because': reasons,
            })

        # --- 规则 3：依赖护理补助 (Ley de Dependencia) 提前量预警 ---
        if not has_dependency and disease != 'ela':
            if adl_impact >= 3 or severity in ('moderate', 'severe'):
                # 行动或洗澡穿衣已达中重度困难（或整体受限达中重度）-> 立即正式提交申请
                primary_reason = (
                    f'adl_limitation_level_{adl_impact}'
                    if adl_impact >= 3
                    else f'eq5d_severity_{severity}'
                )
                recs.append({
                    'code': 'apply_dependency_now',
                    'level': 'high',
                    'because': [
                        primary_reason,
                        'catalonia_avg_wait_261_days',
                    ],
                })
            elif adl_impact == 2:
                # 黄金提前量逻辑：刚出现轻度行动/自理吃力 (2分)，提醒趁早找 CAP 社工建档排队！
                recs.append({
                    'code': 'prepare_dependency_early',
                    'level': 'medium',
                    'because': [
                        'mild_mobility_or_selfcare_difficulty',
                        'anticipate_261_days_waiting_time',
                    ],
                })

        # --- 规则 4：已获批依赖补助后，新自评较获批时显著恶化（且未交新申请）-> 建议调级 (Revisió de grau) ---
        post_worsened, post_dims = _check_post_grant_worsening(eq5d_result, eq5d_history, dep_aids)
        if has_granted_dependency and not has_pending_dependency and post_worsened:
            reasons = ['eq5d_worsened_clinically']
            for dim in post_dims[:2]:
                reasons.append(f'worsened_{dim}')
            recs.append({
                'code': 'request_grade_revision',
                'level': 'high' if severity == 'severe' else 'medium',
                'because': reasons,
            })

        # --- 规则 5：情绪与病友协会支持提醒（EQ-5D 第 5 题 >= 3 分）---
        if eq5d_result.get('needs_emotional_support'):
            recs.append({
                'code': 'seek_psychosocial_support',
                'level': 'info',
                'because': ['eq5d_anxiety_or_depression_moderate_plus'],
            })

    # --- 规则 6：审批超时催办提醒（针对正在 pending 排队的申请）---
    overdue_legal = [a for a in analyzed_aids if a['is_overdue_legal']]
    overdue_pla_cura = [
        a for a in analyzed_aids
        if a.get('status') == 'pending'
        and PLA_CURA_TARGET_DAYS < a['days_waited'] <= LEGAL_MAX_WAIT_DAYS
    ]

    if overdue_legal:
        recs.append({
            'code': 'follow_up_overdue_aid',
            'level': 'medium',
            'because': ['exceeded_180_days_legal_limit', 'can_export_report_for_social_worker'],
        })
    elif overdue_pla_cura:
        recs.append({
            'code': 'waiting_over_pla_cura_target',
            'level': 'info',
            'because': ['exceeded_60_days_pla_cura_goal'],
        })

    return recs