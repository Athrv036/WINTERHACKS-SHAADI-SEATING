"""Pure-Python wedding seating and rebalance API."""

from .engine import SeatingError, solve
from .models import Constraint, Guest, SolverResult, Table, validate_event
from .seed_data import generate_seed_data, get_chaos_scenarios

__all__ = [
    "Constraint", "Guest", "SeatingError", "SolverResult", "Table",
    "generate_seed_data", "get_chaos_scenarios", "solve", "validate_event",
]
