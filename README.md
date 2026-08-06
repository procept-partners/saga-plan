# saga-plan (legacy checkout)

**Canonical home:** [`SagaHalla/game-plan`](https://github.com/SagaHalla/game-plan)
— vendored as `packages/saga_plan/`.

The flat WBS scheduling kernel (calendar, overlay merge, date cascade, At-Risk,
Gantt helpers, JSON Schema) lives in **game-plan**. New work and installs should
use that repo:

```bash
# preferred
pip install -e /path/to/game-plan
# or: pip install -e ".[dev]" inside SagaHalla/game-plan

from saga_plan import apply_cascade, validate_plan, to_mermaid_gantt
```

Coordination / living-plan product (Path A + Postgres adapter + optional WBS
import CLI): see [`SagaHalla/game-plan`](https://github.com/SagaHalla/game-plan)
[`README.md`](https://github.com/SagaHalla/game-plan/blob/main/README.md) and
[`docs/GAME_PLAN_DESIGN.md`](https://github.com/SagaHalla/game-plan/blob/main/docs/GAME_PLAN_DESIGN.md) §4.

This sibling tree may remain as a local historical checkout; do not treat it as
the published source of truth.
