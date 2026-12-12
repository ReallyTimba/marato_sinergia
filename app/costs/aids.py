# app/costs/aids.py
"""
Aid application waiting-time tracker and timing recommendation rules engine
(pure Python logic, independent of database and UI).

Policy benchmarks (official challenge slides 6-7):
  - 60 days: Catalonia Pla Cura target resolution period
  - 180 days: Statutory maximum resolution period under Spanish law
  - 261 days: Observed average waiting time in Catalonia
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
    Compute waiting days and policy milestone status for a single aid row.
    Input dictionary matches `Database.TABLES['aids']`.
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

    # Once resolved (granted or denied) with a resolution date, freeze waiting days at resolved_on; otherwise count up to today
    end_dt = resolved_dt if (resolved_dt and status != 'pending') else today_dt
    days_waited = max(0, (end_dt - applied_dt).days)

    if days_waited > CATALONIA_AVG_WAIT_DAYS:
        milestone = 'over_cat_average'     # > 261 days
    elif days_waited > LEGAL_MAX_WAIT_DAYS:
        milestone = 'over_legal_limit'     # 181 .. 261 days (exceeds statutory limit)
    elif days_waited > PLA_CURA_TARGET_DAYS:
        milestone = 'over_pla_cura'        # 61 .. 180 days (exceeds Pla Cura target)
    else:
        milestone = 'within_pla_cura'      # <= 60 days

    return {
        **aid,
        'days_waited': days_waited,
        'milestone': milestone,
        'is_overdue_legal': status == 'pending' and days_waited > LEGAL_MAX_WAIT_DAYS,
    }


def summarize_aids(aids_rows: list[dict], today: str | None = None) -> dict:
    """
    Summarize all aid applications and extract earliest start dates for waiting-period cost calculations.
    """
    analyzed = [analyze_aid_wait(r, today=today) for r in aids_rows]
    pending = [a for a in analyzed if a.get('status') == 'pending']
    granted = [a for a in analyzed if a.get('status') == 'granted']

    # Total granted monthly public support (EUR/month)
    monthly_granted_eur = sum(float(a.get('amount') or 0) for a in granted)

    # Earliest application dates (all-time and currently pending) for assumed waiting-cost calculations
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
    Check whether the patient recorded a worse EQ-5D check-in AFTER a dependency aid was granted.
    - Right after marking an aid granted (no post-grant check-in yet) -> returns (False, []).
    - If a subsequent check-in shows clinically meaningful decline vs. the grant-time baseline -> returns (True, dims).
    """
    granted_deps = [a for a in dep_aids if a.get('status') == 'granted']
    if not granted_deps or not eq5d_result:
        return False, []

    # Backwards-compatible fallback for unit tests that do not pass eq5d_history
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
            # Same calendar day (e.g. live demo): compare high-precision timestamps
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
    Core aid advisor engine: determines WHEN to apply, WHICH aid to consider, and WHEN to request a grade review or follow-up.
    Output format aligns with `ml/daily/runtime.py` alerts:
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

    # Check recent daily_log entries for frequent high fatigue (>= HIGH_FATIGUE_THRESHOLD on >= 5 days)
    high_fatigue_recently = False
    if recent_daily_logs:
        high_days = sum(
            1 for r in recent_daily_logs
            if (r.get('fatigue') or 0) >= HIGH_FATIGUE_THRESHOLD
        )
        high_fatigue_recently = high_days >= 5

    recs: list[dict] = []

    # --- Rule 1: ALS (ELA) priority fast-track & Grade III+ support (slides 6, 8, 11) ---
    if disease == 'ela':
        if not has_dependency or not has_disability:
            recs.append({
                'code': 'apply_ela_fast_track',
                'level': 'high',
                'because': ['disease_ela_rapid_progression', 'ela_grau_iii_plus_support'],
            })

    # If no EQ-5D check-in exists yet, gently invite a 15-second check-in (still checking pending-aid delays below)
    if not eq5d_result:
        recs.append({
            'code': 'complete_eq5d_first',
            'level': 'info',
            'because': ['eq5d_needed_for_personalized_advice'],
        })
    else:
        severity = eq5d_result['severity']          # 'none' | 'mild' | 'moderate' | 'severe'
        adl_impact = eq5d_result['adl_impact']      # Peak mobility / self-care score (1..5)
        worsened = eq5d_result['worsened']          # Clinically meaningful decline (MID >= 0.07)
        worsened_dims = eq5d_result['worsened_dims']

        # --- Rule 2: Early Disability Certificate (>= 33%) guidance ---
        # Severe motor loss is not required; mild impact or chronic fatigue unlocks tax, workplace, and PUA benefits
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

        # --- Rule 3: Dependency Law (Ley de Dependencia) lead-time warning ---
        if not has_dependency and disease != 'ela':
            if adl_impact >= 3 or severity in ('moderate', 'severe'):
                # Moderate/severe ADL or overall functional impact -> apply now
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
                # Early lead-time rule: slight mobility/self-care effort (level 2) -> consult CAP social work ahead of the 261-day wait
                recs.append({
                    'code': 'prepare_dependency_early',
                    'level': 'medium',
                    'because': [
                        'mild_mobility_or_selfcare_difficulty',
                        'anticipate_261_days_waiting_time',
                    ],
                })

        # --- Rule 4: Granted dependency aid + post-grant clinical decline (no pending revision) -> Grade Revision (Revisió de grau) ---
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

        # --- Rule 5: Emotional & patient-association support (EQ-5D anxiety/depression >= 3) ---
        if eq5d_result.get('needs_emotional_support'):
            recs.append({
                'code': 'seek_psychosocial_support',
                'level': 'info',
                'because': ['eq5d_anxiety_or_depression_moderate_plus'],
            })

    # --- Rule 6: Overdue resolution follow-up for pending applications ---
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