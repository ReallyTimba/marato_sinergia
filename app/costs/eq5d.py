# app/costs/eq5d.py
"""
EQ-5D-5L functional health assessment logic.
Uses the official Spanish EuroQol value set (Ramos-Goñi et al., Value in Health 2018).
"""
from __future__ import annotations

import datetime

DIMENSIONS = (
    'mobility',          # MO: mobility
    'self_care',         # SC: self-care
    'usual_activities',  # UA: usual activities
    'pain',              # PD: pain / discomfort
    'anxiety',           # AD: anxiety / depression
)

# Official Spanish EQ-5D-5L utility decrements for levels 1..5
# Source: Ramos-Goñi JM et al. (2018), Value in Health 21(5):596-604
SPANISH_DECREMENTS = {
    'mobility':         (0.000, 0.084, 0.099, 0.249, 0.337),
    'self_care':        (0.000, 0.050, 0.053, 0.164, 0.196),
    'usual_activities': (0.000, 0.044, 0.049, 0.135, 0.153),
    'pain':             (0.000, 0.078, 0.101, 0.245, 0.382),
    'anxiety':          (0.000, 0.081, 0.128, 0.270, 0.348),
}

# Minimally Important Difference (MID ≈ 0.07)
MID_THRESHOLD = 0.07
# Sustained high-fatigue reassessment cut-off (6.0 accounts for chronic-fatigue adaptation and aligns with ml/daily)
HIGH_FATIGUE_THRESHOLD = 6.0


def validate_scores(scores: dict) -> dict[str, int]:
    """Clamp all 5 dimension scores to integers in 1..5 (defaulting missing/None entries to 1)."""
    result = {}
    for dim in DIMENSIONS:
        raw = scores.get(dim)
        result[dim] = max(1, min(5, int(1 if raw is None else raw)))
    return result


def spanish_utility_index(scores: dict) -> float:
    """
    Compute the official Spanish EQ-5D-5L health utility index.
    Range: 1.000 (full health '11111') down to -0.416 (worst state '55555').
    """
    clean = validate_scores(scores)
    loss = sum(SPANISH_DECREMENTS[dim][clean[dim] - 1] for dim in DIMENSIONS)
    return round(1.0 - loss, 3)


def evaluate_eq5d(current: dict, previous: dict | None = None) -> dict:
    """
    Evaluate an EQ-5D-5L state and return its 5-digit profile, Spanish utility index,
    functional severity tier, and clinically meaningful worsening vs. `previous`.
    """
    scores = validate_scores(current)
    profile = ''.join(str(scores[d]) for d in DIMENSIONS)  # 5-digit state code, e.g. '23221'
    utility = spanish_utility_index(scores)                # Spanish utility index, e.g. 0.684
    lss = sum(scores.values())                             # Level sum score (5..25)

    # Peak limitation across mobility & self-care (core BVD criteria under Spain's Dependency Law)
    adl_impact = max(scores['mobility'], scores['self_care'])

    # Map Spanish utility + functional dimensions to a severity tier for cost & aid guidance
    if lss == 5:
        severity = 'none'
    elif utility < 0.50 or adl_impact >= 4 or max(scores.values()) == 5:
        severity = 'severe'
    elif utility < 0.80 or adl_impact == 3 or max(scores.values()) >= 3:
        severity = 'moderate'
    else:
        severity = 'mild'

    # Detect clinically meaningful decline using MID (0.07) or crossing into moderate+ ADL limitation
    worsened = False
    worsened_dims = []
    utility_change = 0.0
    if previous:
        prev_scores = validate_scores(previous)
        prev_utility = spanish_utility_index(prev_scores)
        utility_change = round(utility - prev_utility, 3)  # negative means lower health utility
        worsened_dims = [d for d in DIMENSIONS if scores[d] > prev_scores[d]]
        prev_adl = max(prev_scores['mobility'], prev_scores['self_care'])

        # Utility drop >= MID (0.07), or core ADL newly crossing into moderate/severe (>= 3)
        if utility_change <= -MID_THRESHOLD or (adl_impact >= 3 and prev_adl < 3):
            worsened = True

    return {
        'scores': scores,
        'profile': profile,           # e.g. '23221' (ready for clinical / social work summaries)
        'utility': utility,           # Spanish EQ-5D-5L utility index (1.000 .. -0.416)
        'utility_change': utility_change,
        'severity': severity,         # 'none' | 'mild' | 'moderate' | 'severe'
        'adl_impact': adl_impact,     # 1..5
        'needs_emotional_support': scores['anxiety'] >= 3,
        'worsened': worsened,
        'worsened_dims': worsened_dims,
    }


def should_reassess(
    last_eval_date: str | None,
    recent_daily_logs: list[dict] | None = None,
    today: str | None = None,
) -> dict:
    """Check whether to gently prompt the patient to refresh their 15-second EQ-5D check-in."""
    today_dt = datetime.date.fromisoformat(today) if today else datetime.date.today()
    reasons = []

    if not last_eval_date:
        return {'recommend': True, 'because': ['never_assessed']}

    days_since = (today_dt - datetime.date.fromisoformat(last_eval_date)).days
    if days_since >= 30:
        reasons.append('monthly_check')

    if recent_daily_logs and days_since >= 7:
        fatigues = [r['fatigue'] for r in recent_daily_logs if r.get('fatigue') is not None]
        if fatigues and (sum(fatigues) / len(fatigues)) >= HIGH_FATIGUE_THRESHOLD:
            reasons.append('recent_high_fatigue')
        if any(r.get('symptoms_over_24h') for r in recent_daily_logs):
            reasons.append('symptoms_over_24h')

    return {
        'recommend': len(reasons) > 0,
        'because': reasons,
    }