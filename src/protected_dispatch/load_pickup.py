"""Load pickup: how large a motor can start before a breaker trips?

Lower short-time pickups help the battery-only mode, but they also bring the pickup closer to
normal starting currents. Faultline does not look at loads, so this module does.

It reads the loads from the drawing and gives one number per load bus: the largest motor that
can start across the line (or at another start multiple) while every other load on the path runs
at full power. The limit is the smallest over the trip units between the bus and the MV board,
and over their setting groups.

A start is safe only if no trip unit on the path can trip inside the start time, on the fast
edge of its tolerance band. Load and starting currents are added as magnitudes, which is
conservative. The start is one constant current for a fixed time.

Not modelled: voltage dip, the inverter's own limit during a start, the DC offset in the first
cycles, and the magnetising inrush of any transformer below the LV boards (the drawing has
none). The inrush of the site's own 11 kV transformers flows on their 11 kV side when they are
energised from there, so the LV incomers do not carry it.
"""

from __future__ import annotations

import copy
import math
from dataclasses import asdict, dataclass

from boardcheck.sld import read_dxf
from faultline import network_from_dict
from faultline.devices import curve_for


@dataclass(frozen=True)
class StartAssumptions:
    motor_bus: str  # load bus that feeds the motors
    running_pf: float = 0.9
    motor_efficiency: float = 0.94
    motor_pf: float = 0.86
    start_multiple: float = 7.0  # starting current / full-load current
    start_time_s: float = 10.0

    def __post_init__(self) -> None:
        for name in ("running_pf", "motor_efficiency", "motor_pf"):
            if not 0 < getattr(self, name) <= 1:
                raise ValueError(f"load_pickup: {name} must be above 0 and at most 1")
        if self.start_multiple < 1 or self.start_time_s <= 0:
            raise ValueError("load_pickup: start_multiple must be at least 1 and "
                             "start_time_s above 0")


def drawn_loads(drawing) -> dict[str, float]:
    """Load in kW per bus, from the SLD_LOAD blocks in the drawing."""
    out: dict[str, float] = {}
    for e in read_dxf(drawing).elements:
        if e.kind == "load":
            out[e.nodes[0]] = out.get(e.nodes[0], 0.0) + float(e.attrs["KW"])
    return out


def _parents(network: dict) -> dict[str, tuple[str, str]]:
    """bus -> (upstream bus, branch id). The LV side of the drawing is radial."""
    out: dict[str, tuple[str, str]] = {}
    for b in network["branches"]:
        if b["to"] in out:
            raise ValueError(f"load_pickup: bus {b['to']!r} has two infeeds; only radial LV "
                             "networks are supported")
        out[b["to"]] = (b["from"], b["id"])
    return out


def _path(bus: str, parents: dict) -> list[str]:
    """Branch ids from ``bus`` up to the source board."""
    out = []
    while bus in parents:
        bus, branch = parents[bus]
        out.append(branch)
    return out


def _full_load_a(kw: float, kv: float, pf: float, efficiency: float = 1.0) -> float:
    return kw / (math.sqrt(3) * kv * pf * efficiency)


def largest_start(network: dict, loads: dict[str, float], a: StartAssumptions) -> dict:
    """Largest motor (kW) that can start at ``a.motor_bus``, and the trip unit that sets it."""
    if a.motor_bus not in loads:
        raise ValueError(f"load_pickup: no load drawn on bus {a.motor_bus!r}")
    net = network_from_dict(copy.deepcopy(network))
    parents = _parents(network)
    kv = {b["id"]: b["kv"] for b in network["buses"]}[a.motor_bus]
    paths = {bus: _path(bus, parents) for bus in loads}
    installed = loads[a.motor_bus]
    rows = []
    for branch in paths[a.motor_bus]:
        downstream = sum(kw for bus, kw in loads.items() if branch in paths[bus])
        for d in network["devices"]:
            if d["branch"] != branch or "settings" not in d:
                continue
            for group in d["settings"]:
                curve = curve_for(net.device(d["id"]), group)

                def current(kw: float, total: float = downstream) -> float:
                    return (_full_load_a(total - kw, kv, a.running_pf)
                            + a.start_multiple
                            * _full_load_a(kw, kv, a.motor_pf, a.motor_efficiency))

                def rides(kw: float, c=curve, cur=current) -> bool:
                    return c.interval(cur(kw)).t_min > a.start_time_s

                if not rides(0.0):
                    limit = 0.0
                elif rides(installed):
                    limit = installed
                else:
                    lo, hi = 0.0, installed
                    for _ in range(60):
                        mid = 0.5 * (lo + hi)
                        lo, hi = (mid, hi) if rides(mid) else (lo, mid)
                    limit = lo
                s = d["settings"][group]
                rows.append({"device": d["id"], "group": group, "largest_motor_kw": limit,
                             "downstream_kw": downstream, "running_a": current(0.0),
                             "current_at_limit_a": current(limit),
                             "short_time_pickup_a": s["isd_x"] * s["ir_a"]})
    if not rows:
        raise ValueError(f"load_pickup: no trip unit between {a.motor_bus!r} and the source")
    worst = min(rows, key=lambda r: r["largest_motor_kw"])
    return {"largest_motor_kw": worst["largest_motor_kw"], "set_by": worst["device"],
            "group": worst["group"], "installed_kw": installed,
            "whole_load_can_start": worst["largest_motor_kw"] >= installed, "devices": rows}


def check_designs(designs: dict[str, dict], loads: dict[str, float],
                  a: StartAssumptions) -> dict:
    """The same check for each design. ``designs`` maps a name to a Faultline network dict."""
    return {"assumptions": asdict(a), "loads_kw": loads,
            "designs": {k: largest_start(n, loads, a) for k, n in designs.items()}}
