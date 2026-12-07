"""Step 5: compare the unconstrained and the constrained schedules."""

from __future__ import annotations

from collections import Counter

import numpy as np

from .dispatching import DispatchRun
from .protection import ProtectionResult

DELTA_KEYS = (
    ("fuel_l", "Fuel (L)"),
    ("exposure", "Exposure index (illustrative)"),
    ("silent_h", "Silent hours (no set running)"),
    ("silent_violation_h", "Emission-control breach hours"),
    ("reserve_shortfall_h", "Hours below the reserve requirement"),
    ("generator_run_h", "Generator run time (set-hours)"),
    ("generator_starts", "Generator starts"),
    ("low_load_h", "Set-hours below 30 % load"),
    ("unserved_kwh", "Unserved energy (kWh)"),
)


def unverified_exposure(run: DispatchRun, verified: list[str],
                        protection: ProtectionResult) -> dict:
    """Hours a schedule spends in modes that Faultline did not verify, and why they fail."""
    sched = run.schedule
    dt = sched.dt_h
    ok = set(verified)
    bad = np.array([m not in ok for m in sched.modes])
    silent = np.asarray(sched.silent, bool)
    # silent windows as required by the threat path (the constrained run may have relaxed them)
    by_mode = Counter(m for m in sched.modes if m not in ok)
    detail = {}
    for mid, n in by_mode.items():
        mv = protection.mode(mid)
        detail[mid] = {"hours": n * dt, "failures_by_rule": mv.failures_by_rule,
                       "witnesses": mv.witnesses}
    return {
        "hours": float(bad.sum() * dt),
        "hours_in_silent_windows": float((bad & silent).sum() * dt),
        "hours_outside_silent_windows": float((bad & ~silent).sum() * dt),
        "intervals": [int(i) for i in np.flatnonzero(bad)],
        "by_mode": detail,
    }


def deltas(base: DispatchRun, other: DispatchRun) -> dict:
    out = {}
    for key, label in DELTA_KEYS:
        a, b = float(base.metrics[key]), float(other.metrics[key])
        out[key] = {"label": label, "unconstrained": a, "constrained": b, "delta": b - a,
                    "delta_pct": (100.0 * (b - a) / a) if abs(a) > 1e-9 else None}
    out["objective"] = {"label": "Dispatch objective (cost units)", "unconstrained": base.objective,
                        "constrained": other.objective, "delta": other.objective - base.objective,
                        "delta_pct": 100.0 * (other.objective - base.objective) / base.objective
                        if base.objective else None}
    return out


def mode_hours(run: DispatchRun) -> dict[str, float]:
    c = Counter(run.schedule.modes)
    return {k: v * run.schedule.dt_h for k, v in sorted(c.items())}
