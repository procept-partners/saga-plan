"""Validation for flat WBS project plans."""
from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path
from typing import Any, Mapping


def default_schema_path() -> Path:
    """Return a filesystem path to the bundled generic work-plan schema.

    Prefer passing ``schema_path=None`` to :func:`validate_plan`, which
    loads the bundled schema via ``importlib.resources`` and works in
    editable installs. This helper exists for callers that need a
    concrete ``Path`` (e.g. logging or subprocess hand-off).
    """
    from importlib.resources import as_file

    ref = files("saga_plan") / "schema" / "work_plan.schema.json"
    with as_file(ref) as p:
        return Path(p)


def _load_schema(schema_path: Path | None) -> tuple[dict[str, Any] | None, str | None]:
    if schema_path is None:
        ref = files("saga_plan") / "schema" / "work_plan.schema.json"
        try:
            return json.loads(ref.read_text(encoding="utf-8")), None
        except (OSError, json.JSONDecodeError, TypeError) as e:
            return None, f"schema load: {e!r}"
    try:
        return json.loads(schema_path.read_text(encoding="utf-8")), None
    except (OSError, json.JSONDecodeError) as e:
        return None, f"schema load: {e!r}"


def validate_plan(
    plan: Mapping[str, Any],
    *,
    schema_path: Path | None = None,
    risk_register: Mapping[str, Any] | None = None,
    risk_register_key: str = "risks",
    risk_id_key: str = "id",
) -> list[str]:
    """Validate ``plan`` against JSON Schema plus reference checks.

    Returns a list of human-readable error strings (empty == OK).

    ``risk_register`` is optional. When provided, every
    ``affects_risks[].risk_id`` must resolve to an entry in
    ``risk_register[risk_register_key]`` using ``risk_id_key``.
    """
    errs: list[str] = []
    schema, load_err = _load_schema(schema_path)
    if load_err:
        errs.append(load_err)
        return errs
    assert schema is not None

    try:
        from jsonschema import Draft202012Validator  # type: ignore
        v = Draft202012Validator(schema)
        for e in sorted(v.iter_errors(plan), key=lambda er: tuple(er.absolute_path)):
            errs.append(f"schema: {list(e.absolute_path)} :: {e.message}")
    except ImportError:
        errs.append("schema: jsonschema not installed; skipping shape check")

    work_items = list(plan.get("work_items") or ())
    ids = {wi["id"] for wi in work_items if "id" in wi}
    risk_ids = {
        str(r.get(risk_id_key))
        for r in (risk_register or {}).get(risk_register_key) or ()
        if r.get(risk_id_key)
    }

    parents: dict[str, str | None] = {}
    preds: dict[str, list[str]] = {}
    for wi in work_items:
        wid = wi.get("id", "<unknown>")
        parents[wid] = wi.get("parent_id")
        preds[wid] = [
            p["id"] for p in (wi.get("predecessors") or ())
            if isinstance(p, Mapping) and p.get("id")
        ]
        parent = wi.get("parent_id")
        if parent and parent not in ids:
            errs.append(f"ref: {wid} parent_id {parent!r} not found")
        for p in wi.get("predecessors") or ():
            if p.get("id") and p["id"] not in ids:
                errs.append(
                    f"ref: {wid} predecessor {p['id']!r} not found"
                )
        for risk in wi.get("affects_risks") or ():
            rid = risk.get("risk_id")
            if rid and risk_ids and rid not in risk_ids:
                errs.append(
                    f"ref: {wid} affects_risks {rid!r} not in risk register"
                )

    for cyc in _find_parent_cycles(parents):
        errs.append("cycle: parent_id chain " + " -> ".join(cyc))
    for cyc in _find_predecessor_cycles(preds):
        errs.append("cycle: predecessors " + " -> ".join(cyc))

    return errs


def _find_parent_cycles(parents: Mapping[str, str | None]) -> list[list[str]]:
    cycles: list[list[str]] = []
    seen_cycles: set[tuple[str, ...]] = set()
    for start in parents:
        chain: list[str] = []
        cur: str | None = start
        local_seen: set[str] = set()
        while cur is not None:
            if cur in local_seen:
                idx = chain.index(cur)
                cyc = chain[idx:] + [cur]
                key = tuple(sorted(cyc[:-1]))
                if key not in seen_cycles:
                    seen_cycles.add(key)
                    cycles.append(cyc)
                break
            local_seen.add(cur)
            chain.append(cur)
            cur = parents.get(cur)
    return cycles


def _find_predecessor_cycles(
    preds: Mapping[str, list[str]],
) -> list[list[str]]:
    cycles: list[list[str]] = []
    visited: set[str] = set()
    in_stack: set[str] = set()
    stack: list[str] = []

    def dfs(node: str) -> None:
        if node in in_stack:
            idx = stack.index(node)
            cycles.append(stack[idx:] + [node])
            return
        if node in visited:
            return
        visited.add(node)
        in_stack.add(node)
        stack.append(node)
        for nb in preds.get(node, ()):
            dfs(nb)
        stack.pop()
        in_stack.discard(node)

    for wid in preds:
        dfs(wid)

    seen: set[tuple[str, ...]] = set()
    unique: list[list[str]] = []
    for cyc in cycles:
        key = tuple(sorted(set(cyc)))
        if key in seen:
            continue
        seen.add(key)
        unique.append(cyc)
    return unique


__all__ = ["default_schema_path", "validate_plan"]
