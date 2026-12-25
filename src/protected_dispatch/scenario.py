"""Scenario directory: one ``scenario.yaml`` that names the drawing, overlay, board, site and
fixes. Paths are relative to the scenario directory."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .load_pickup import StartAssumptions
from .protection import POLICIES


class ScenarioError(ValueError):
    pass


@dataclass
class Fix:
    id: str
    title: str
    description: str
    overlay: dict
    kind: str = "settings"  # settings, hardware, devices
    note: str = ""


@dataclass
class LimitSweep:
    source: str
    mode: str
    limits_pu: list[float]
    trip_time_s: float | None = None


@dataclass
class Scenario:
    name: str
    root: Path
    drawing: Path
    overlay: dict
    site: Path
    board: Path | None
    board_bus: str | None
    night_source: str | None = "PV"
    policy: str = "strict"
    horizon_h: float | None = None
    lam: float | None = None
    silent_policy: str = "breach"
    fixes: list[Fix] = field(default_factory=list)
    tradeoff_lambdas: list[float] = field(default_factory=list)
    limit_sweep: LimitSweep | None = None
    load_pickup: StartAssumptions | None = None
    description: str = ""
    time_limit_s: float = 120.0
    tradeoff_time_limit_s: float = 30.0


def _read(p: Path) -> dict:
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def load_scenario(path: str | Path) -> Scenario:
    p = Path(path)
    root = p if p.is_dir() else p.parent
    cfg_path = root / "scenario.yaml" if p.is_dir() else p
    if not cfg_path.exists():
        raise ScenarioError(f"{cfg_path} not found")
    c = _read(cfg_path)
    for key in ("name", "drawing", "overlay", "site"):
        if key not in c:
            raise ScenarioError(f"scenario.yaml needs '{key}'")
    policy = c.get("policy", "strict")
    if policy not in POLICIES:
        raise ScenarioError(f"policy must be one of {POLICIES}")
    fixes = []
    if c.get("fixes"):
        fx = _read(root / c["fixes"]) if isinstance(c["fixes"], str) else {"fixes": c["fixes"]}
        only = c.get("fix_ids")
        for f in fx.get("fixes", []):
            if only and f["id"] not in only:
                continue
            fixes.append(Fix(f["id"], f.get("title", f["id"]), f.get("description", ""),
                             f.get("overlay") or {}, f.get("kind", "settings"), f.get("note", "")))
    sweep = None
    if c.get("limit_sweep"):
        s = c["limit_sweep"]
        sweep = LimitSweep(s["source"], s["mode"], [float(x) for x in s["limits_pu"]],
                           s.get("trip_time_s"))
    pickup = None
    if c.get("load_pickup"):
        try:
            pickup = StartAssumptions(**c["load_pickup"])
        except (TypeError, ValueError) as exc:
            raise ScenarioError(f"scenario.yaml load_pickup: {exc}") from exc
    board = c.get("board") or {}
    return Scenario(
        name=c["name"], root=root, drawing=root / c["drawing"],
        overlay=_read(root / c["overlay"]), site=root / c["site"],
        board=(root / board["file"]) if board.get("file") else None,
        board_bus=board.get("bus"), night_source=c.get("night_source", "PV"), policy=policy,
        horizon_h=c.get("horizon_h"), lam=c.get("lambda"),
        silent_policy=c.get("silent_policy", "breach"), fixes=fixes,
        tradeoff_lambdas=[float(x) for x in c.get("tradeoff_lambdas", [])],
        limit_sweep=sweep, load_pickup=pickup, description=c.get("description", ""),
        time_limit_s=float(c.get("time_limit_s", 120.0)),
        tradeoff_time_limit_s=float(c.get("tradeoff_time_limit_s", 30.0)),
    )
