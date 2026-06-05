# saga-plan

Flat WBS project planning core: working-day calendar math, auto + overlay merge, predecessor date cascade, At-Risk promotion, and JSON Schema validation.

Extracted from the QSIP program tooling. Domain-specific synthesizers (Salesforce CAPA ingestion, program action registers, etc.) stay in consumer repos; this package holds the reusable scheduling kernel.

## Install

```bash
pip install -e .
# or from a sibling repo:
pip install -e ../saga-plan
```

Requires Python 3.11+ and `jsonschema`.

## Quick start

```python
from datetime import date
from saga_plan import apply_cascade, merge, validate_plan, write_plan

auto = {
    "schema_version": "1.0",
    "calendar": {"working_days": [0, 1, 2, 3, 4], "holidays": []},
    "work_items": [
        {
            "id": "WI-1",
            "type": "task",
            "name": "Design",
            "duration_workdays": 5,
            "start_actual": "2026-06-01",
            "status": "In Progress",
        },
        {
            "id": "WI-2",
            "type": "task",
            "name": "Build",
            "duration_workdays": 10,
            "predecessors": [{"id": "WI-1", "type": "FS"}],
            "status": "Not Started",
        },
    ],
}

projected, report = apply_cascade(auto, today=date(2026, 6, 1))
print(report.as_log_line())

overlay = {
    "work_items": [
        {"id": "WI-2", "status": "Blocked", "_comment": "waiting on vendor"},
    ]
}
merged, summary = merge(projected, overlay)

errors = validate_plan(merged)
assert not errors
```

## Public API

| Module | Functions |
|--------|-----------|
| `calendar` | `add_workdays`, `workdays_between`, `is_working_day`, `next_working_day` |
| `overlay` | `merge`, `load_overlay`, `MergeSummary` |
| `project` | `apply_cascade`, `project_dates`, `promote_at_risk`, `CascadeReport` |
| `validate` | `validate_plan`, `default_schema_path` |
| `io` | `load_plan`, `write_plan` |
| `constants` | `DEFAULT_CALENDAR`, `normalize_status` |

## Schema

Bundled at `saga_plan/schema/work_plan.schema.json`. Consumers with domain-specific fields (e.g. CAPA gating blocks) should ship their own schema and pass `schema_path=` to `validate_plan` / `write_plan`.

## Adapter pattern

1. **Auto layer** — your synthesizer builds `work_items[]` from upstream systems.
2. **Overlay layer** — team edits committed as JSON; merged with `merge()`.
3. **Cascade** — `apply_cascade()` fills projected dates and promotes At-Risk rows.
4. **Validate + persist** — `write_plan()` with your schema path.

## Tests

```bash
pip install -e ".[dev]"
pytest
```
