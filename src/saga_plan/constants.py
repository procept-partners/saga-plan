"""Generic project-plan constants and status normalization."""
from __future__ import annotations

from typing import Any

SCHEMA_VERSION = "1.0"
GENERATOR = "saga-plan 0.1"

DEFAULT_CALENDAR: dict[str, Any] = {
    "working_days": [0, 1, 2, 3, 4],
    "holidays": [],
}

_NORMALIZE_STATUS: dict[str, str] = {
    "": "Not Started",
    "not started": "Not Started",
    "draft": "Not Started",
    "plan": "Not Started",
    "open": "Not Started",
    "investigate": "In Progress",
    "implement": "In Progress",
    "in progress": "In Progress",
    "on track": "In Progress",
    "at risk": "At Risk",
    "realized": "At Risk",
    "blocked": "Blocked",
    "verification": "Complete",
    "complete": "Complete",
    "completed": "Complete",
    "closed": "Closed",
    "verified": "Closed",
    "mitigated": "Closed",
    "accepted": "Closed",
    "void": "Closed",
    "deferred": "Deferred",
}


def normalize_status(raw: Any) -> str:
    """Map any source status string into the schema-allowed vocabulary."""
    if not raw:
        return "Not Started"
    return _NORMALIZE_STATUS.get(str(raw).strip().lower(), "In Progress")


__all__ = [
    "DEFAULT_CALENDAR",
    "GENERATOR",
    "SCHEMA_VERSION",
    "normalize_status",
]
