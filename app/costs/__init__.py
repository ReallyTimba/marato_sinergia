"""Costs estimation, aid timing recommendations, and support planning module."""
from .aids import analyze_aid_wait, get_aid_recommendations, summarize_aids
from .calculator import calculate_waiting_impact, get_stage_benchmark, summarize_expenses
from .db_helper import get_costs_snapshot
from .eq5d import evaluate_eq5d, should_reassess, spanish_utility_index

__all__ = [
    'CostsPage',
    'get_costs_snapshot',
    'evaluate_eq5d',
    'should_reassess',
    'spanish_utility_index',
    'analyze_aid_wait',
    'summarize_aids',
    'get_aid_recommendations',
    'get_stage_benchmark',
    'summarize_expenses',
    'calculate_waiting_impact',
]


def __getattr__(name: str):
    if name == 'CostsPage':
        from .page import CostsPage
        return CostsPage
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
