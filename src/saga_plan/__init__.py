"""Saga Plan — flat WBS project planning core.

Public API:

- :func:`merge`, :func:`load_overlay` — auto + team overlay merge
- :func:`apply_cascade`, :func:`project_dates`, :func:`promote_at_risk` — scheduling
- :func:`add_workdays`, :func:`workdays_between` — working-day calendar
- :func:`validate_plan`, :func:`load_plan`, :func:`write_plan` — I/O and validation
- :func:`normalize_status` — upstream status vocabulary normalizer
"""
from .constants import (
    DEFAULT_CALENDAR,
    GENERATOR,
    SCHEMA_VERSION,
    normalize_status,
)
from .calendar import add_workdays, is_working_day, next_working_day, workdays_between
from .io import load_plan, write_plan
from .overlay import MergeSummary, load_overlay, merge
from .project import CascadeReport, apply_cascade, project_dates, promote_at_risk
from .validate import default_schema_path, validate_plan

__all__ = [
    "CascadeReport",
    "DEFAULT_CALENDAR",
    "GENERATOR",
    "MergeSummary",
    "SCHEMA_VERSION",
    "add_workdays",
    "apply_cascade",
    "default_schema_path",
    "is_working_day",
    "load_overlay",
    "load_plan",
    "merge",
    "next_working_day",
    "normalize_status",
    "project_dates",
    "promote_at_risk",
    "validate_plan",
    "workdays_between",
    "write_plan",
]
