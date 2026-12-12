# app/costs/calculator.py
"""
疾病成本估算、非正式家庭照护折算与审批等待期隐性成本计算器（纯逻辑）

真实政策与医学文献基准（西班牙 & 加泰罗尼亚 2026）：
  - 照护替代时薪: 9.55 €/h (BOE Real Decreto 126/2026, Art. 4.2 家政钟点最低工资)
  - EM 家庭负担: 早期 7,442 €/年 (~620 €/月) 至晚期 18,647 €/年 (~1,554 €/月) (SEN 共识文件)
  - ELA 照护成本: 初期 36,871 €/年 (~3,073 €/月) 至晚期 137,549 €/年 (~11,462 €/月) (Fundación Luzón 2026)
  - 依赖法月度补贴上限 (SAAD 2026 + Catalunya Decret llei 1/2026):
      Grado I: 180.00 € (PECEF) ~ 313.50 € (PEVS)
      Grado II: 315.90 € (PECEF) ~ 445.30 € (PEVS)
      Grado III: 455.40 € (PECEF) ~ 747.25 € (PEVS/AP)
      Grado III+ (ELA 极重度, 加泰罗尼亚叠加): 9,859.00 € + 4,929.50 € = 14,788.50 €/月
"""
import datetime

from app.costs.aids import CATALONIA_AVG_WAIT_DAYS, PLA_CURA_TARGET_DAYS

# 法定最低家政/照护时薪 (Real Decreto 126/2026)
LEGAL_CARE_HOURLY_EUR = 9.55

EXPENSE_CATEGORIES = ('therapy', 'transport', 'adaptation', 'care', 'other')

# 官方文献阶段基准表：用于用户尚未记账时的温和预算参考与可争取补助提示
# 格式: (月均家庭负担参考 EUR, 对应常见补助等级代码, 月度政府补贴下限 EUR, 月度政府补贴上限 EUR)
STAGE_BENCHMARKS = {
    'em': {
        'none':     (180.0,  'disability_33',    0.0,    100.0),   # 早期预防/偶发理疗 + 33%残疾证个税与PUA减免
        'mild':     (620.0,  'grado_i',        180.0,    313.5),   # SEN 早期均值 7,442 €/年 ÷ 12
        'moderate': (1085.0, 'grado_ii',       315.9,    445.3),   # SEN 中期插值 (~13,000 €/年)
        'severe':   (1554.0, 'grado_iii',      455.4,    747.25),  # SEN 晚期均值 18,647 €/年 ÷ 12
    },
    'ela': {
        'none':     (3073.0, 'grado_i_ii',     313.5,    445.3),   # Fundación Luzón 初期 36,871 €/年 ÷ 12
        'mild':     (3073.0, 'grado_ii',       315.9,    747.25),
        'moderate': (7260.0, 'grado_iii',      455.4,    747.25),  # 中期过渡阶段
        'severe':   (11462.0, 'grado_iii_plus', 9859.0, 14788.5),  # 晚期 137,549 €/年 ÷ 12；加泰叠加最高 14,788.5 €/月
    },
}


def _parse_date(d: str | datetime.date | None) -> datetime.date | None:
    if not d:
        return None
    return d if isinstance(d, datetime.date) else datetime.date.fromisoformat(str(d))


def get_stage_benchmark(disease_type: str = 'em', severity: str = 'mild') -> dict:
    """
    根据病种 (em / ela) 与 EQ-5D 受限等级，返回西班牙官方文献的月度参考预算与可申请补助区间。
    用于在用户未记账时提供“家庭财务规划参考”，强调政府补助能分担的部分。
    """
    disease = 'ela' if (disease_type or '').lower() == 'ela' else 'em'
    sev = severity if severity in STAGE_BENCHMARKS[disease] else 'mild'
    monthly_cost, aid_tier, aid_min, aid_max = STAGE_BENCHMARKS[disease][sev]

    return {
        'disease_type': disease,
        'severity': sev,
        'benchmark_monthly_eur': monthly_cost,
        'benchmark_annual_eur': round(monthly_cost * 12, 2),
        'suggested_aid_tier': aid_tier,
        'public_aid_min_monthly_eur': aid_min,
        'public_aid_max_monthly_eur': aid_max,
        'source_code': 'fundacion_luzon_2026' if disease == 'ela' else 'sen_consenso_em',
    }


def summarize_expenses(
    expenses_rows: list[dict],
    start_date: str | None = None,
    end_date: str | None = None,
    care_hourly_rate: float = LEGAL_CARE_HOURLY_EUR,
) -> dict:
    """
    汇总指定时间段内的真实花销与家庭无偿照护折算。
    输出的 by_category 可直接传给 app.charts.pie_chart(donut=True) 绘图。
    """
    start_dt = _parse_date(start_date)
    end_dt = _parse_date(end_date)

    by_category = {cat: 0.0 for cat in EXPENSE_CATEGORIES}
    direct_out_of_pocket = 0.0
    informal_care_hours = 0.0
    matched_dates: list[datetime.date] = []

    for row in expenses_rows:
        r_dt = _parse_date(row.get('date'))
        if not r_dt:
            continue
        if start_dt and r_dt < start_dt:
            continue
        if end_dt and r_dt > end_dt:
            continue

        matched_dates.append(r_dt)
        cat = row.get('category') or 'other'
        if cat not in by_category:
            cat = 'other'

        amt = float(row.get('amount') or 0.0)
        hrs = float(row.get('hours') or 0.0)

        if cat == 'care' and hrs > 0 and amt == 0:
            # 家人无偿照护：用小时数 × 法定替代时薪 (9.55 €/h) 折算隐性价值
            care_val = hrs * care_hourly_rate
            informal_care_hours += hrs
            by_category['care'] += care_val
        else:
            # 显性真金白银支出（包括自费请护工填了 amount 的情况）
            direct_out_of_pocket += amt
            if cat == 'care' and hrs > 0:
                informal_care_hours += hrs
            by_category[cat] += amt

    informal_care_eur = round(informal_care_hours * care_hourly_rate, 2)
    direct_out_of_pocket = round(direct_out_of_pocket, 2)
    total_combined = round(sum(by_category.values()), 2)
    by_category = {k: round(v, 2) for k, v in by_category.items() if v > 0}

    # 估算记录跨度的日均与月均消耗率（至少按 30 天平滑，防止只记了 1 天导致月均暴增失真）
    if start_dt and end_dt:
        span_days = max(30, (end_dt - start_dt).days + 1)
    elif matched_dates:
        span_days = max(30, (max(matched_dates) - min(matched_dates)).days + 1)
    else:
        span_days = 30

    daily_rate = total_combined / span_days
    monthly_rate = round(daily_rate * 30.44, 2)

    return {
        'has_records': len(matched_dates) > 0,
        'record_count': len(matched_dates),
        'direct_eur': direct_out_of_pocket,          # 显性自掏腰包金额
        'informal_care_hours': round(informal_care_hours, 1),
        'informal_care_eur': informal_care_eur,      # 家人无偿照护折算价值
        'care_hourly_rate': care_hourly_rate,
        'total_hidden_eur': total_combined,          # 合计真实负担
        'monthly_rate_eur': monthly_rate,            # 折合月均负担
        'by_category': by_category,                  # 供环形图展示比例
    }


def calculate_waiting_impact(
    expenses_rows: list[dict],
    aids_rows: list[dict],
    disease_type: str = 'em',
    severity: str = 'mild',
    care_hourly_rate: float = LEGAL_CARE_HOURLY_EUR,
    today: str | None = None,
) -> dict:
    """
    核心政策指标计算（对应 PPT 第 7、11 页，专供底部折叠的“社工评估与政策研究报告”调用）：
      1. 统计从最早补助申请日 (applied_on) 到获批日 (resolved_on 或今天) 期间，家庭已实际承担的成本。
      2. 对比加泰罗尼亚现实平均等待期 (261天) 与 Pla Cura 目标 (60天) 的家庭垫付差额。
    """
    today_dt = _parse_date(today) or datetime.date.today()
    benchmark = get_stage_benchmark(disease_type, severity)

    # 寻找有效的补助等待时间窗
    valid_aids = [a for a in aids_rows if _parse_date(a.get('applied_on'))]
    if valid_aids:
        # 优先看仍在排队的申请；若全都已批复，则看最早申请的那笔历史等待期
        pending_aids = [a for a in valid_aids if a.get('status') == 'pending']
        target_aids = pending_aids if pending_aids else valid_aids

        wait_start_dt = min(_parse_date(a['applied_on']) for a in target_aids)
        if pending_aids:
            wait_end_dt = today_dt
            is_still_waiting = True
        else:
            resolved_dates = [_parse_date(a.get('resolved_on')) or today_dt for a in target_aids]
            wait_end_dt = max(resolved_dates)
            is_still_waiting = False

        days_waited = max(0, (wait_end_dt - wait_start_dt).days)
        wait_summary = summarize_expenses(
            expenses_rows,
            start_date=wait_start_dt.isoformat(),
            end_date=wait_end_dt.isoformat(),
            care_hourly_rate=care_hourly_rate,
        )
    else:
        wait_start_dt = None
        wait_end_dt = None
        is_still_waiting = False
        days_waited = 0
        wait_summary = summarize_expenses([], care_hourly_rate=care_hourly_rate)

    # 计算日常月均负担：有记账用真实月均，没记账则回退到官方文献基准值，保证政策模拟永远有数可看
    all_time_summary = summarize_expenses(expenses_rows, care_hourly_rate=care_hourly_rate)
    effective_monthly_eur = (
        all_time_summary['monthly_rate_eur']
        if all_time_summary['has_records']
        else benchmark['benchmark_monthly_eur']
    )
    daily_burn = effective_monthly_eur / 30.44

    # 政策对比：等 261 天 (加泰均值) vs 等 60 天 (Pla Cura 目标) 家庭分别需要垫付多少
    projected_261d_eur = round(daily_burn * CATALONIA_AVG_WAIT_DAYS, 2)
    projected_60d_eur = round(daily_burn * PLA_CURA_TARGET_DAYS, 2)
    pla_cura_savings_eur = round(projected_261d_eur - projected_60d_eur, 2)

    return {
        'has_aid_application': len(valid_aids) > 0,
        'is_still_waiting': is_still_waiting,
        'wait_start': wait_start_dt.isoformat() if wait_start_dt else None,
        'wait_end': wait_end_dt.isoformat() if wait_end_dt else None,
        'days_waited': days_waited,
        # 等待期内已发生的真实记录成本
        'assumed_direct_eur': wait_summary['direct_eur'],
        'assumed_care_hours': wait_summary['informal_care_hours'],
        'assumed_care_eur': wait_summary['informal_care_eur'],
        'assumed_total_eur': wait_summary['total_hidden_eur'],
        # 政策延迟对比模拟（基于真实记账月均或官方文献基准）
        'using_benchmark_fallback': not all_time_summary['has_records'],
        'effective_monthly_eur': round(effective_monthly_eur, 2),
        'projected_261d_wait_eur': projected_261d_eur,
        'projected_60d_pla_cura_eur': projected_60d_eur,
        'pla_cura_savings_eur': pla_cura_savings_eur,
    }