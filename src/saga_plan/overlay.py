"""Auto + overlay merge for flat WBS project plans."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping


def _strip_underscore_keys(d: dict[str, Any]) -> None:
    """Remove every key on ``d`` that starts with ``_``. Mutates."""
    for k in [k for k in d if k.startswith("_")]:
        d.pop(k, None)


@dataclass
class MergeSummary:
    """Diagnostics for one merge pass."""

    auto_rows: int = 0
    overlay_rows: int = 0
    rows_merged: int = 0
    rows_overlay_only: int = 0
    fields_overridden: int = 0
    predecessors_added: int = 0
    predecessors_superseded: int = 0
    risk_links_added: int = 0
    risk_links_superseded: int = 0
    warnings: list[str] = field(default_factory=list)

    def as_log_line(self) -> str:
        return (
            f"merged: {self.rows_merged}  "
            f"overlay-only: {self.rows_overlay_only}  "
            f"fields overridden: {self.fields_overridden}  "
            f"+pred: {self.predecessors_added} "
            f"(-{self.predecessors_superseded})  "
            f"+risk: {self.risk_links_added} "
            f"(-{self.risk_links_superseded})"
        )


def load_overlay(path: Path | None) -> dict[str, Any] | None:
    """Load an overlay JSON. Returns None when missing."""
    if path is None or not Path(path).is_file():
        return None
    return json.loads(Path(path).read_text(encoding="utf-8"))


def merge(
    auto: Mapping[str, Any],
    overlay: Mapping[str, Any] | None,
) -> tuple[dict[str, Any], MergeSummary]:
    """Apply overlay to auto and return ``(merged_plan, summary)``."""
    summary = MergeSummary(
        auto_rows=len(auto.get("work_items") or []),
        overlay_rows=len(overlay.get("work_items") or []) if overlay else 0,
    )
    merged: dict[str, Any] = {
        k: v for k, v in auto.items() if k != "work_items"
    }

    by_id: dict[str, dict[str, Any]] = {
        wi["id"]: dict(wi) for wi in (auto.get("work_items") or ()) if "id" in wi
    }

    if overlay:
        for ov_raw in overlay.get("work_items") or ():
            ov = dict(ov_raw)
            wid = ov.get("id")
            if not wid:
                summary.warnings.append("overlay row missing 'id' — skipped")
                continue
            if wid in by_id:
                _merge_into(by_id[wid], ov, summary)
            else:
                _add_overlay_only(by_id, wid, ov, summary)

    merged["work_items"] = list(by_id.values())
    return merged, summary


def _merge_into(
    auto_row: dict[str, Any],
    ov: dict[str, Any],
    summary: MergeSummary,
) -> None:
    """Apply ``ov`` onto ``auto_row`` in place."""
    sup_preds = set(ov.pop("_supersedes_predecessor_ids", None) or ())
    sup_risks = set(ov.pop("_supersedes_risk_ids", None) or ())
    _strip_underscore_keys(ov)

    if sup_preds:
        before = list(auto_row.get("predecessors") or ())
        auto_row["predecessors"] = [
            p for p in before if p.get("id") not in sup_preds
        ]
        summary.predecessors_superseded += len(before) - len(
            auto_row["predecessors"]
        )

    if sup_risks:
        before = list(auto_row.get("affects_risks") or ())
        auto_row["affects_risks"] = [
            r for r in before if r.get("risk_id") not in sup_risks
        ]
        summary.risk_links_superseded += len(before) - len(
            auto_row["affects_risks"]
        )

    overrides = 0
    for k, v in ov.items():
        if k == "id":
            continue
        if k == "predecessors":
            edges = list(v or ())
            auto_row.setdefault("predecessors", []).extend(edges)
            summary.predecessors_added += len(edges)
            continue
        if k == "affects_risks":
            links = list(v or ())
            auto_row.setdefault("affects_risks", []).extend(links)
            summary.risk_links_added += len(links)
            continue
        if v is None:
            continue
        if auto_row.get(k) != v:
            auto_row[k] = v
            overrides += 1

    auto_row["source"] = "merged"
    summary.rows_merged += 1
    summary.fields_overridden += overrides


def _add_overlay_only(
    by_id: dict[str, dict[str, Any]],
    wid: str,
    ov: dict[str, Any],
    summary: MergeSummary,
) -> None:
    """Insert a team-authored row that does not exist in the auto layer."""
    _strip_underscore_keys(ov)
    ov.setdefault("source", "team_overlay")
    by_id[wid] = ov
    summary.rows_overlay_only += 1


__all__ = [
    "MergeSummary",
    "load_overlay",
    "merge",
]
