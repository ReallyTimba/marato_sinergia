# app/costs/calculator.py
"""
Disease cost estimation, informal family-care valuation, and waiting-period hidden-cost calculator
(pure Python logic).

Policy and clinical literature benchmarks (Spain & Catalonia 2026):
  - Replacement care hourly wage: 9.55 €/h (BOE Real Decreto 126/2026, Art. 4.2 minimum domestic hourly wage)
  - MS family burden: early stage 7,442 €/yr (~620 €/mo) to severe 18,647 €/yr (~1,554 €/mo) (SEN Consensus)
  - ALS care burden: early stage 36,871 €/yr (~3,073 €/mo) to severe 137,549 €/yr (~11,462 €/mo) (Fundación Luzón 2026)
  - Dependency Law monthly benefit caps (SAAD 2026 + Catalonia Decree-Law 1/2026):
      Grade I:    180.00 € (PECEF) .. 313.50 € (PEVS)
      Grade II:   315.90 € (PECEF) .. 445.30 € (PEVS)
      Grade III:  455.40 € (PECEF) .. 747.25 € (PEVS/AP)
      Grade III+ (extreme ALS, state + Catalonia supplement): 9,859.00 € + 4,929.50 € = 14,788.50 €/mo
"""
from __future__ import annotations

import datetime

from app.costs.aids import CATALONIA_AVG_WAIT_DAYS, PLA_CURA_TARGET_DAYS

# Statutory minimum hourly wage for domestic/personal care (Real Decreto 126/2026)
LEGAL_CARE_HOURLY_EUR = 9.55

EXPENSE_CATEGORIES = ('therapy', 'transport', 'adaptation', 'care', 'other')

# Literature stage benchmarks used for orientative planning when no personal entries exist yet.
# Tuple format: (reference_monthly_family_cost_eur, suggested_aid_tier_key, min_public_aid_eur, max_public_aid_eur)
STAGE_BENCHMARKS = {
    'em': {
        'none':     (180.0,  'disability_33',    0.0,    100.0),   # Early preventive physio + >=33% tax/PUA relief
        'mild':     (620.0,  'grado_i',        180.0,    313.5),   # SEN early-stage mean 7,442 €/yr / 12
        'moderate': (1085.0, 'grado_ii',       315.9,    445.3),   # SEN mid-stage interpolation (~13,000 €/yr)
        'severe':   (1554.0, 'grado_iii',      455.4,    747.25),  # SEN advanced-stage mean 18,647 €/yr / 12
    },
    'ela': {
        'none':     (3073.0, 'grado_i_ii',     313.5,    445.3),   # Fundación Luzón initial stage 36,871 €/yr / 12
        'mild':     (3073.0, 'grado_ii',       315.9,    747.25),
        'moderate': (7260.0, 'grado_iii',      455.4,    747.25),  # Mid-progression stage
        'severe':   (11462.0, 'grado_iii_plus', 9859.0, 14788.5),  # Severe 137,549 €/yr / 12; Catalonia cap 14,788.5 €/mo
    },
}


def _parse_date(d: str | datetime.date | None) -> datetime.date | None:
    if not d:
        return None
    return d if isinstance(d, datetime.date) else datetime.date.fromisoformat(str(d))


def get_stage_benchmark(disease_type: str = 'em', severity: str = 'mild') -> dict:
    """
    Return official Spanish literature monthly care benchmarks and public-aid ranges
    for the given condition (`em` / `ela`) and EQ-5D functional severity tier.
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
    Aggregate direct out-of-pocket expenses and informal family care valuation over a date window.
    `by_category` is directly compatible with `app.charts.pie_chart(donut=True)`.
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
            # Unpaid informal family care: value hours at the statutory replacement rate (9.55 €/h)
            care_val = hrs * care_hourly_rate
            informal_care_hours += hrs
            by_category['care'] += care_val
        else:
            # Direct out-of-pocket spending (including paid caregiving when `amount` > 0)
            direct_out_of_pocket += amt
            by_category[cat] += amt

    informal_care_eur = round(informal_care_hours * care_hourly_rate, 2)
    direct_out_of_pocket = round(direct_out_of_pocket, 2)
    total_combined = round(sum(by_category.values()), 2)
    by_category = {k: round(v, 2) for k, v in by_category.items() if v > 0}

    # Estimate daily and monthly burn rate (smoothed over at least 30 days to avoid single-day spikes)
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
        'direct_eur': direct_out_of_pocket,          # Direct out-of-pocket spending
        'informal_care_hours': round(informal_care_hours, 1),
        'informal_care_eur': informal_care_eur,      # Valued informal family care
        'care_hourly_rate': care_hourly_rate,
        'total_hidden_eur': total_combined,          # Combined hidden burden
        'monthly_rate_eur': monthly_rate,            # Estimated monthly burden
        'by_category': by_category,                  # Category breakdown for donut chart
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
    Compute core policy metrics (challenge slides 7 & 11) for the collapsible social-work & policy report:
      1. Family-assumed cost between earliest `applied_on` and `resolved_on` (or `today` while pending).
      2. Projected family burden under Catalonia's 261-day average wait vs. the 60-day Pla Cura target.
    """
    today_dt = _parse_date(today) or datetime.date.today()
    benchmark = get_stage_benchmark(disease_type, severity)

    # Identify active or historical aid waiting window
    valid_aids = [a for a in aids_rows if _parse_date(a.get('applied_on'))]
    if valid_aids:
        # Prioritize currently pending applications; fall back to historical resolved applications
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

    # Use recorded monthly burn rate when entries exist; otherwise fall back to literature benchmark
    all_time_summary = summarize_expenses(expenses_rows, care_hourly_rate=care_hourly_rate)
    effective_monthly_eur = (
        all_time_summary['monthly_rate_eur']
        if all_time_summary['has_records']
        else benchmark['benchmark_monthly_eur']
    )
    daily_burn = effective_monthly_eur / 30.44

    # Policy delay comparison: 261-day Catalonia average wait vs. 60-day Pla Cura target
    projected_261d_eur = round(daily_burn * CATALONIA_AVG_WAIT_DAYS, 2)
    projected_60d_eur = round(daily_burn * PLA_CURA_TARGET_DAYS, 2)
    pla_cura_savings_eur = round(projected_261d_eur - projected_60d_eur, 2)

    return {
        'has_aid_application': len(valid_aids) > 0,
        'is_still_waiting': is_still_waiting,
        'wait_start': wait_start_dt.isoformat() if wait_start_dt else None,
        'wait_end': wait_end_dt.isoformat() if wait_end_dt else None,
        'days_waited': days_waited,
        # Recorded family-assumed costs during the waiting window
        'assumed_direct_eur': wait_summary['direct_eur'],
        'assumed_care_hours': wait_summary['informal_care_hours'],
        'assumed_care_eur': wait_summary['informal_care_eur'],
        'care_hourly_rate': care_hourly_rate,
        'assumed_total_eur': wait_summary['total_hidden_eur'],
        # Policy waiting-time simulation (from recorded rate or literature benchmark fallback)
        'using_benchmark_fallback': not all_time_summary['has_records'],
        'effective_monthly_eur': round(effective_monthly_eur, 2),
        'projected_261d_wait_eur': projected_261d_eur,
        'projected_60d_pla_cura_eur': projected_60d_eur,
        'pla_cura_savings_eur': pla_cura_savings_eur,
    }