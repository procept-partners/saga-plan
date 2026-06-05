"""Overlay merge tests."""
from __future__ import annotations

from saga_plan import merge


def test_merge_override_supersede_and_overlay_only():
    auto = {
        "schema_version": "1.0",
        "work_items": [
            {
                "id": "WI-1",
                "type": "task",
                "name": "One",
                "status": "In Progress",
                "affects_risks": [{"risk_id": "R-01", "kind": "mitigates"}],
            },
            {
                "id": "WI-2",
                "type": "task",
                "name": "Two",
                "status": "Not Started",
            },
        ],
    }
    overlay = {
        "work_items": [
            {
                "id": "WI-1",
                "_comment": "strip me",
                "status": "Blocked",
                "_supersedes_risk_ids": ["R-01"],
                "affects_risks": [
                    {"risk_id": "R-04", "kind": "mitigates", "source": "team_overlay"},
                ],
                "predecessors": [
                    {"id": "WI-2", "type": "FS", "source": "team_overlay"},
                ],
            },
            {
                "id": "WI-NEW",
                "type": "external_task",
                "name": "Vendor check",
                "status": "In Progress",
            },
        ],
    }

    merged, summary = merge(auto, overlay)
    by_id = {wi["id"]: wi for wi in merged["work_items"]}

    assert summary.rows_merged == 1
    assert summary.rows_overlay_only == 1
    assert summary.risk_links_superseded == 1
    assert summary.predecessors_added == 1

    one = by_id["WI-1"]
    assert one["status"] == "Blocked"
    assert one["source"] == "merged"
    assert "_comment" not in one
    assert all(r["risk_id"] != "R-01" for r in one["affects_risks"])
    assert any(r["risk_id"] == "R-04" for r in one["affects_risks"])
    assert any(p["id"] == "WI-2" for p in one["predecessors"])

    assert by_id["WI-NEW"]["source"] == "team_overlay"
