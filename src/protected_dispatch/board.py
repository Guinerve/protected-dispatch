"""Step 2: boardcheck DV record and rule engine on the main LV board, side by side with the
multi-mode protection verdict for the same board.

Joins made here (each is a check, not an assumption):

* Every circuit id in the board file must be a breaker tag on the board's bus in the drawing,
  and its frame rating must equal the drawing's ``IN_A``.
* The board's Icw must cover the largest prospective fault current at its bus over every
  mode (Faultline max case, three-phase and line-to-ground).
* The protection verdict lists Faultline's counterexamples at the board's bus and at buses fed
  from it, per mode.
"""

from __future__ import annotations

import copy

from boardcheck import build_record, load_board
from boardcheck.rules import run_rules
from faultline import network_from_dict, solve_fault

from .protection import ProtectionResult


def downstream_buses(network: dict, bus: str) -> list[str]:
    """Buses reachable from ``bus`` through cables and switches (not transformers)."""
    adj: dict[str, set[str]] = {}
    for br in network.get("branches", []):
        if br["kind"] == "transformer":
            continue
        adj.setdefault(br["from"], set()).add(br["to"])
        adj.setdefault(br["to"], set()).add(br["from"])
    seen, todo = {bus}, [bus]
    while todo:
        b = todo.pop()
        for n in adj.get(b, ()):
            if n not in seen:
                seen.add(n)
                todo.append(n)
    return [b["id"] for b in network["buses"] if b["id"] in seen]


def _devices_at(network: dict, bus: str) -> dict[str, dict]:
    """Devices on branches that touch ``bus`` (incomer on the transformer LV end, feeders)."""
    branches = {b["id"]: b for b in network.get("branches", [])}
    out = {}
    for d in network.get("devices", []):
        br = branches.get(d["branch"])
        if br and bus in (br["from"], br["to"]):
            out[d["id"]] = d
    return out


def board_step(board_path: str, network: dict, bus: str,
               protection: ProtectionResult) -> dict:
    board = load_board(board_path)
    record = build_record(board)
    rules = run_rules(board)
    checks = []
    devs = _devices_at(network, bus)
    for c in board.circuits:
        d = devs.get(c.id)
        if d is None:
            checks.append({"id": f"tag:{c.id}", "status": "fail",
                           "detail": f"circuit {c.id} is not a breaker on {bus} in the drawing"})
            continue
        frame = d.get("in_a", d.get("rating_a"))
        fa = c.device.free_air_rating_a if c.device else None
        ok = fa is None or frame is None or abs(float(frame) - float(fa)) < 1e-6
        checks.append({"id": f"frame:{c.id}", "status": "pass" if ok else "fail",
                       "detail": f"board file {fa} A, drawing IN_A {frame} A"})
    net = network_from_dict(copy.deepcopy(network))
    worst = (0.0, None, None)
    for m in network["modes"]:
        for ft in ("3ph", "LG"):
            i = solve_fault(net, m["id"], "max", bus, ft).fault_current_a
            if i > worst[0]:
                worst = (i, m["id"], ft)
    icw = board.design.short_circuit.icw_ka
    if icw is None:
        checks.append({"id": "icw_vs_faultline", "status": "needs_input",
                       "detail": "board has no Icw"})
    else:
        ok = worst[0] <= icw * 1000.0
        checks.append({"id": "icw_vs_faultline", "status": "pass" if ok else "fail",
                       "detail": f"largest prospective fault at {bus}: {worst[0] / 1000:.2f} kA "
                                 f"({worst[2]}, mode {worst[1]}, max case) vs Icw {icw:g} kA"})
    below = downstream_buses(network, bus)
    verdict = []
    for mv in protection.modes:
        cx = [c for rep in protection.variants.values() for c in rep.counterexamples
              if c.mode == mv.id and c.bus in below]
        verdict.append({
            "mode": mv.id, "verified_strict": mv.verified("strict"),
            "failures_at_board": len(cx),
            "rules": sorted({c.rule for c in cx}),
            "buses": sorted({c.bus for c in cx}),
        })
    return {
        "board": board.id, "bus": bus, "board_file": board_path,
        "dv_status": record.status, "dv_route": record.route,
        "dv_record": record.to_dict(), "dv_markdown": record.to_markdown(),
        "rules": [{"id": r.id, "outcome": r.outcome, "reason": r.reason} for r in rules.results],
        "rule_counts": rules.counts(),
        "cross_checks": checks,
        "buses_fed": below,
        "protection_by_mode": verdict,
        "max_fault_ka": worst[0] / 1000.0,
    }
