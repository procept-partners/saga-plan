"""I/O helpers for flat WBS project plans."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from .validate import validate_plan


def load_plan(path: Path) -> dict[str, Any]:
    """Load a plan JSON from disk. Raises on missing file or bad JSON."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_plan(
    plan: Mapping[str, Any],
    path: Path,
    *,
    validate: bool = True,
    schema_path: Path | None = None,
    risk_register: Mapping[str, Any] | None = None,
    risk_register_key: str = "risks",
    risk_id_key: str = "id",
) -> tuple[Path, list[str]]:
    """Write ``plan`` to ``path`` as JSON.

    When ``validate`` is true, runs :func:`validate_plan` first and
    refuses to write if any errors surface.
    """
    errors: list[str] = []
    if validate:
        errors = validate_plan(
            plan,
            schema_path=schema_path,
            risk_register=risk_register,
            risk_register_key=risk_register_key,
            risk_id_key=risk_id_key,
        )
        if errors:
            return path, errors
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(plan, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return path, errors


__all__ = ["load_plan", "write_plan"]
