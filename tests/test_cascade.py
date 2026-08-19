"""Date cascade and At-Risk promotion tests."""
from __future__ import annotations

from datetime import date

from saga_plan import add_workdays, apply_cascade, workdays_between


CAL = {
    "working_days": [0, 1, 2, 3, 4],
    "holidays": ["2026-06-19"],
}


def _wi(
    wid: str,
    *,
    status: str = "In Progress",
    duration: int = 0,
    target: str | None = None,
    start_actual: str | None = None,
    finish_actual: str | None = None,
    preds: list[dict] | None = None,
    buffer: int | None = None,
) -> dict:
    row = {
        "id": wid,
        "type": "task",
        "name": wid,
        "status": status,
        "duration_workdays": duration,
        "predecessors": preds or [],
    }
    if target:
        row["target_due_date"] = target
    if start_actual:
        row["start_actual"] = start_actual
    if finish_actual:
        row["finish_actual"] = finish_actual
    if buffer is not None:
        row["risk_buffer_workdays"] = buffer
    return row


def test_linear_chain_and_parallel_fan_in():
    plan = {
        "schema_version": "1.0",
        "calendar": CAL,
        "work_items": [
            _wi("WI-A1", duration=3, start_actual="2026-06-01", target="2026-06-05"),
            _wi(
                "WI-A2",
                duration=2,
                preds=[{"id": "WI-A1", "type": "FS", "lag_days": 0}],
                target="2026-06-10",
            ),
            _wi(
                "WI-A3",
                duration=4,
                preds=[{"id": "WI-A2", "type": "FS", "lag_days": 1}],
                target="2026-06-18",
            ),
            _wi("WI-B1", duration=2, start_actual="2026-06-01"),
            _wi("WI-B2", duration=5, start_actual="2026-06-01"),
            _wi(
                "WI-B3",
                duration=1,
                preds=[
                    {"id": "WI-B1", "type": "FS"},
                    {"id": "WI-B2", "type": "FS"},
                ],
                target="2026-06-15",
            ),
        ],
    }

    out, report = apply_cascade(plan, today=date(2026, 6, 1))
    by_id = {wi["id"]: wi for wi in out["work_items"]}

    assert by_id["WI-A1"]["finish_projected"] == "2026-06-04"
    assert by_id["WI-A2"]["start_projected"] == "2026-06-04"
    assert by_id["WI-A2"]["finish_projected"] == "2026-06-08"
    assert by_id["WI-A3"]["start_projected"] == "2026-06-09"
    assert by_id["WI-A3"]["finish_projected"] == "2026-06-15"
    assert by_id["WI-B3"]["start_projected"] == "2026-06-08"
    assert by_id["WI-B3"]["finish_projected"] == "2026-06-09"
    assert report.projected_rows == 6


def test_cycle_skipped_and_at_risk_promotion():
    plan = {
        "schema_version": "1.0",
        "calendar": CAL,
        "work_items": [
            _wi("WI-C1", duration=1, preds=[{"id": "WI-C2", "type": "FS"}]),
            _wi("WI-C2", duration=1, preds=[{"id": "WI-C1", "type": "FS"}]),
            _wi(
                "WI-AR",
                duration=10,
                start_actual="2026-06-01",
                target="2026-06-05",
            ),
            _wi(
                "WI-BUF",
                duration=10,
                start_actual="2026-06-01",
                target="2026-06-05",
                buffer=20,
            ),
        ],
    }

    out, report = apply_cascade(plan, today=date(2026, 6, 1))
    by_id = {wi["id"]: wi for wi in out["work_items"]}

    assert "WI-C1" in report.cyclic_rows_skipped
    assert "WI-C2" in report.cyclic_rows_skipped
    assert by_id["WI-AR"]["status"] == "At Risk"
    assert by_id["WI-BUF"]["status"] == "In Progress"


def test_calendar_helpers():
    assert add_workdays(date(2026, 6, 15), 5, calendar=CAL) == date(2026, 6, 23)
    assert workdays_between(date(2026, 6, 15), date(2026, 6, 23), calendar=CAL) == 5


def test_ss_dependency_starts_with_predecessor():
    """SS: successor starts when the predecessor STARTS, not when it finishes.

    Previously SS was silently downgraded to FS, which serialised work the plan
    had declared as parallel and pushed successors later than necessary.
    """
    plan = {
        "calendar": CAL,
        "work_items": [
            _wi("WI-P", duration=20, start_actual="2026-06-01"),
            _wi("WI-S", duration=5, preds=[{"id": "WI-P", "type": "SS"}]),
        ],
    }
    out, report = apply_cascade(plan, today=date(2026, 6, 1))
    by_id = {w["id"]: w for w in out["work_items"]}

    # Predecessor runs 06-01 -> 20 workdays (06-19 is a holiday) = 06-30.
    assert by_id["WI-P"]["start_projected"] == "2026-06-01"
    assert by_id["WI-P"]["finish_projected"] == "2026-06-30"
    # SS pins the successor to the predecessor's START, so it runs in parallel.
    assert by_id["WI-S"]["start_projected"] == "2026-06-01"
    assert by_id["WI-S"]["finish_projected"] == "2026-06-08"
    assert not [w for w in report.warnings if "SS" in w]


def test_ss_dependency_honours_lag():
    plan = {
        "calendar": CAL,
        "work_items": [
            _wi("WI-P", duration=20, start_actual="2026-06-01"),
            _wi(
                "WI-S",
                duration=5,
                preds=[{"id": "WI-P", "type": "SS", "lag_days": 3}],
            ),
        ],
    }
    out, _ = apply_cascade(plan, today=date(2026, 6, 1))
    by_id = {w["id"]: w for w in out["work_items"]}
    assert by_id["WI-S"]["start_projected"] == "2026-06-04"


def test_ff_dependency_finishes_no_earlier_than_predecessor():
    """FF: successor may not finish before the predecessor finishes.

    Duration is preserved — the start shifts forward by the same number of
    working days the finish had to move.
    """
    plan = {
        "calendar": CAL,
        "work_items": [
            _wi("WI-P", duration=20, start_actual="2026-06-01"),
            _wi(
                "WI-S",
                duration=5,
                start_actual="2026-06-01",
                preds=[{"id": "WI-P", "type": "FF"}],
            ),
        ],
    }
    out, _ = apply_cascade(plan, today=date(2026, 6, 1))
    by_id = {w["id"]: w for w in out["work_items"]}

    assert by_id["WI-P"]["finish_projected"] == "2026-06-30"
    # Natural finish would be 06-08; FF drags it to the predecessor's finish.
    assert by_id["WI-S"]["finish_projected"] == "2026-06-30"
    # Duration preserved: 5 workdays back from 06-30 (06-19 holiday already past).
    assert (
        workdays_between(
            date.fromisoformat(by_id["WI-S"]["start_projected"]),
            date.fromisoformat(by_id["WI-S"]["finish_projected"]),
            calendar=CAL,
        )
        == 5
    )


def test_unsupported_dependency_type_still_warns_and_falls_back():
    plan = {
        "calendar": CAL,
        "work_items": [
            _wi("WI-P", duration=5, start_actual="2026-06-01"),
            _wi("WI-S", duration=5, preds=[{"id": "WI-P", "type": "SF"}]),
        ],
    }
    out, report = apply_cascade(plan, today=date(2026, 6, 1))
    by_id = {w["id"]: w for w in out["work_items"]}
    # SF is not modelled; falls back to FS and says so.
    assert by_id["WI-S"]["start_projected"] == by_id["WI-P"]["finish_projected"]
    assert any("unsupported type 'SF'" in w for w in report.warnings)
