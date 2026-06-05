"""Date cascade and At-Risk auto-promotion for flat WBS project plans."""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Iterable, Mapping

from .calendar import add_workdays, workdays_between


@dataclass
class CascadeReport:
    """Diagnostics from one cascade pass."""

    projected_rows: int = 0
    promoted_at_risk: int = 0
    cyclic_rows_skipped: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def as_log_line(self) -> str:
        s = (
            f"projected: {self.projected_rows}  "
            f"At-Risk promoted: {self.promoted_at_risk}"
        )
        if self.cyclic_rows_skipped:
            s += f"  cyclic skipped: {len(self.cyclic_rows_skipped)}"
        if self.warnings:
            s += f"  warnings: {len(self.warnings)}"
        return s


def _parse_iso(value: Any) -> date | None:
    if value in (None, "", "null"):
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _build_dependency_graph(
    work_items: Iterable[Mapping[str, Any]],
) -> tuple[dict[str, list[str]], dict[str, int]]:
    """Return ``(successors_by_id, indegree_by_id)`` for Kahn's algorithm."""
    ids = {wi["id"] for wi in work_items if "id" in wi}
    succ: dict[str, list[str]] = {wid: [] for wid in ids}
    indeg: dict[str, int] = {wid: 0 for wid in ids}
    for wi in work_items:
        wid = wi.get("id")
        if not wid:
            continue
        for pred in wi.get("predecessors") or ():
            pid = pred.get("id")
            if pid and pid in ids and pid != wid:
                succ[pid].append(wid)
                indeg[wid] = indeg.get(wid, 0) + 1
    return succ, indeg


def _topological_order(
    work_items: list[Mapping[str, Any]],
) -> tuple[list[str], list[str]]:
    """Return ``(order, cyclic_ids)``."""
    succ, indeg = _build_dependency_graph(work_items)
    ready = [wid for wid, d in indeg.items() if d == 0]
    order: list[str] = []
    while ready:
        wid = ready.pop(0)
        order.append(wid)
        for child in succ.get(wid, ()):
            indeg[child] -= 1
            if indeg[child] == 0:
                ready.append(child)
    cyclic = [wid for wid, d in indeg.items() if d > 0]
    return order, cyclic


def _compute_finish(
    row: Mapping[str, Any],
    start: date,
    calendar: Mapping[str, Any] | None,
) -> date:
    """Compute ``finish_projected`` for a row given its projected start."""
    duration = row.get("duration_workdays")
    try:
        n = int(duration) if duration is not None else 0
    except (TypeError, ValueError):
        n = 0
    if n < 0:
        n = 0
    if n > 0:
        return add_workdays(start, n, calendar=calendar)
    target = _parse_iso(row.get("target_due_date"))
    if target and target >= start:
        return target
    return start


def project_dates(
    plan: Mapping[str, Any],
    *,
    today: date | None = None,
) -> tuple[dict[str, Any], CascadeReport]:
    """Fill in projected start/finish dates by cascading through predecessors."""
    today = today or date.today()
    out = copy.deepcopy(dict(plan))
    work_items = out.get("work_items") or []
    by_id = {wi["id"]: wi for wi in work_items if "id" in wi}
    report = CascadeReport()
    calendar = out.get("calendar")

    order, cyclic = _topological_order(work_items)
    report.cyclic_rows_skipped = list(cyclic)
    if cyclic:
        report.warnings.append(
            f"predecessor cycle involves {len(cyclic)} row(s); skipping"
            " projection for those rows. First few: "
            + ", ".join(cyclic[:5])
        )

    for wid in order:
        row = by_id.get(wid)
        if row is None:
            continue
        start_actual = _parse_iso(row.get("start_actual"))
        finish_actual = _parse_iso(row.get("finish_actual"))

        pred_finishes: list[date] = []
        for pred in row.get("predecessors") or ():
            pid = pred.get("id")
            if not pid:
                continue
            ptype = (pred.get("type") or "FS").upper()
            if ptype != "FS":
                report.warnings.append(
                    f"{wid}: predecessor {pid} has type {ptype!r}; treating"
                    " as FS"
                )
            lag_raw = pred.get("lag_days") or 0
            try:
                lag = int(lag_raw)
            except (TypeError, ValueError):
                lag = 0
            if lag < 0:
                report.warnings.append(
                    f"{wid}: predecessor {pid} has lag_days={lag}; "
                    "clamped to 0"
                )
                lag = 0
            ppath = by_id.get(pid) or {}
            pfin = (
                _parse_iso(ppath.get("finish_projected"))
                or _parse_iso(ppath.get("finish_actual"))
            )
            if pfin is None:
                continue
            pred_finishes.append(
                add_workdays(pfin, lag, calendar=calendar) if lag else pfin
            )

        candidates: list[date] = []
        if pred_finishes:
            candidates.append(max(pred_finishes))
        if start_actual:
            candidates.append(start_actual)
        if not candidates:
            target = _parse_iso(row.get("target_due_date"))
            if target is None:
                continue
            row["start_projected"] = target.isoformat()
            row["finish_projected"] = target.isoformat()
            report.projected_rows += 1
            continue

        start_projected = max(candidates)
        if finish_actual:
            finish_projected = finish_actual
        else:
            finish_projected = _compute_finish(row, start_projected, calendar)

        row["start_projected"] = start_projected.isoformat()
        row["finish_projected"] = finish_projected.isoformat()
        report.projected_rows += 1

    return out, report


def promote_at_risk(
    plan: Mapping[str, Any],
    *,
    default_buffer_workdays: int = 0,
) -> tuple[dict[str, Any], int]:
    """Flip status to At Risk when projected finish slips past target due."""
    work_items = plan.get("work_items") or []
    calendar = plan.get("calendar")
    promoted = 0
    promotable_statuses = {"In Progress", "Not Started"}
    for row in work_items:
        if row.get("status") not in promotable_statuses:
            continue
        target = _parse_iso(row.get("target_due_date"))
        finish_proj = _parse_iso(row.get("finish_projected"))
        if not target or not finish_proj:
            continue
        buffer = row.get("risk_buffer_workdays")
        try:
            buffer = int(buffer) if buffer is not None else default_buffer_workdays
        except (TypeError, ValueError):
            buffer = default_buffer_workdays
        slip = workdays_between(target, finish_proj, calendar=calendar)
        if slip > buffer:
            prev_status = row.get("status", "")
            row["status"] = "At Risk"
            note = (
                f"auto: projected finish {finish_proj.isoformat()} "
                f"is {slip} working day(s) past target due "
                f"{target.isoformat()} (buffer {buffer})"
            )
            row["source_status"] = (
                f"{prev_status} -> At Risk (cascade) | {note}"
            )
            promoted += 1
    return plan, promoted


def apply_cascade(
    plan: Mapping[str, Any],
    *,
    today: date | None = None,
    default_buffer_workdays: int = 0,
) -> tuple[dict[str, Any], CascadeReport]:
    """Project dates then promote at-risk rows."""
    projected, report = project_dates(plan, today=today)
    projected, promoted = promote_at_risk(
        projected, default_buffer_workdays=default_buffer_workdays,
    )
    report.promoted_at_risk = promoted
    return projected, report


__all__ = [
    "CascadeReport",
    "apply_cascade",
    "project_dates",
    "promote_at_risk",
]
