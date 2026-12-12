# app/costs/eq5d.py
"""
EQ-5D-5L 身体状态评估逻辑
采用 EuroQol 西班牙官方效用权重集 (Ramos-Goñi et al., Value in Health 2018)
"""
from __future__ import annotations

import datetime

DIMENSIONS = (
    'mobility',          # MO: 行动能力
    'self_care',         # SC: 自我照顾
    'usual_activities',  # UA: 日常活动
    'pain',              # PD: 疼痛/不适
    'anxiety',           # AD: 焦虑/抑郁
)

# 西班牙官方 EQ-5D-5L 扣分权重表 (Level 1..5 对应的效用扣减值)
# 来源: Ramos-Goñi JM et al. (2018), Value in Health 21(5):596-604
SPANISH_DECREMENTS = {
    'mobility':         (0.000, 0.084, 0.099, 0.249, 0.337),
    'self_care':        (0.000, 0.050, 0.053, 0.164, 0.196),
    'usual_activities': (0.000, 0.044, 0.049, 0.135, 0.153),
    'pain':             (0.000, 0.078, 0.101, 0.245, 0.382),
    'anxiety':          (0.000, 0.081, 0.128, 0.270, 0.348),
}

# 最小临床重要差异 (Minimally Important Difference, MID ≈ 0.07)
MID_THRESHOLD = 0.07
# 持续高疲劳复评阈值（设为 6.0：兼顾慢性疲劳患者适应症状后评分偏低的情况，且与主模型高疲劳口径一致）
HIGH_FATIGUE_THRESHOLD = 6.0


def validate_scores(scores: dict) -> dict[str, int]:
    """确保 5 个维度的分数都在 1..5 整数范围内（对未填的 None 安全兜底为 1）。"""
    result = {}
    for dim in DIMENSIONS:
        raw = scores.get(dim)
        result[dim] = max(1, min(5, int(1 if raw is None else raw)))
    return result


def spanish_utility_index(scores: dict) -> float:
    """
    计算西班牙官方 EQ-5D-5L 健康效用指数 (Utility Index)。
    范围：1.000 (完全健康 '11111') 到 -0.416 (极度受限 '55555')。
    """
    clean = validate_scores(scores)
    loss = sum(SPANISH_DECREMENTS[dim][clean[dim] - 1] for dim in DIMENSIONS)
    return round(1.0 - loss, 3)


def evaluate_eq5d(current: dict, previous: dict | None = None) -> dict:
    """
    评估当前 EQ-5D-5L 状态，输出官方五位状态码、西班牙效用指数、受限分级及恶化判定。
    """
    scores = validate_scores(current)
    profile = ''.join(str(scores[d]) for d in DIMENSIONS)  # 官方五位码，如 '23221'
    utility = spanish_utility_index(scores)                # 官方效用值，如 0.684
    lss = sum(scores.values())                             # 维度总和 (5..25)

    # 行动与自理最高受限等级（直接对应西班牙依赖法 BVD 核心评估项）
    adl_impact = max(scores['mobility'], scores['self_care'])

    # 结合西班牙效用值与功能维度划分受限程度（用于匹配成本基准与补助建议）
    if lss == 5:
        severity = 'none'
    elif utility < 0.50 or adl_impact >= 4 or max(scores.values()) == 5:
        severity = 'severe'
    elif utility < 0.80 or adl_impact == 3 or max(scores.values()) >= 3:
        severity = 'moderate'
    else:
        severity = 'mild'

    # 基于临床 MID (0.07) 和 Pareto 恶化原则判定是否比上次显著变差
    worsened = False
    worsened_dims = []
    utility_change = 0.0
    if previous:
        prev_scores = validate_scores(previous)
        prev_utility = spanish_utility_index(prev_scores)
        utility_change = round(utility - prev_utility, 3)  # 负数代表健康效用下降
        worsened_dims = [d for d in DIMENSIONS if scores[d] > prev_scores[d]]
        prev_adl = max(prev_scores['mobility'], prev_scores['self_care'])

        # 效用下降达到临床 MID (>=0.07)，或核心自理能力新跨入中重度门槛 (>=3分)
        if utility_change <= -MID_THRESHOLD or (adl_impact >= 3 and prev_adl < 3):
            worsened = True

    return {
        'scores': scores,
        'profile': profile,           # 例如 '23221'（写进社工/临床报告非常专业）
        'utility': utility,           # 西班牙官方效用指数 (1.000 ~ -0.416)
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
    """判断是否需要温和提醒患者更新一次 15 秒 EQ-5D 评估。"""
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