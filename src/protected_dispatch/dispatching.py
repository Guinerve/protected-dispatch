"""Step 4: dispatch the site twice with hushgrid, unconstrained and limited to verified modes.

Both runs use the same site, horizon, exposure price, threat path and reserve requirement, and
both use hushgrid's per-set model with declared modes, so the only difference is the allowed
mode list.

If no allowed mode is battery-only, hushgrid cannot honour a silent window (its MILP is
infeasible). The ``silent_policy`` decides what happens then:

* ``breach`` (default): the silent states stop forbidding generators in the constrained run,
  but keep their exposure weight. The site breaks emission control rather than enter an
  unverified mode. ``evaluate`` against the original site counts the breach hours
  (``silent_violation_h``).
* ``fail``: raise :class:`ConstraintInfeasible`.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass

import numpy as np
from hushgrid import Schedule, Site, dispatch, evaluate, objective_value

from .mapping import check_schedule

METRIC_KEYS = (
    "fuel_l", "exposure", "silent_h", "silent_required_h", "silent_violation_h",
    "reserve_shortfall_h", "generator_run_h", "generator_starts", "low_load_h",
    "unserved_kwh", "battery_cycles", "renewable_fraction", "pv_curtailed_kwh", "convoys",
)


class ConstraintInfeasible(RuntimeError):
    """The verified mode set cannot meet the silent windows and the policy is ``fail``."""


@dataclass
class DispatchRun:
    label: str
    schedule: Schedule
    metrics: dict
    objective: float
    allowed: list[str] | None
    silent_relaxed: bool
    solve_time_s: float

    def summary(self) -> dict:
        m = {k: self.metrics[k] for k in METRIC_KEYS if k in self.metrics}
        return {"label": self.label, "allowed": self.allowed,
                "silent_relaxed": self.silent_relaxed, "objective": self.objective,
                "solve_time_s": self.solve_time_s, "mip_gap": self.schedule.mip_gap,
                "metrics": m}


def _relax_silent(site: Site) -> Site:
    states = {k: dataclasses.replace(v, silent=False) for k, v in site.threat.states.items()}
    return site.with_overrides(threat=dataclasses.replace(site.threat, states=states))


def _battery_only(site: Site, allowed: list[str]) -> list[str]:
    return [m.id for m in site.modes if m.id in allowed and not m.generators and m.battery]


def _finish(label, site, sched, lam, allowed, relaxed, mapping) -> DispatchRun:
    check_schedule(sched.modes, mapping, allowed)
    m = evaluate(site, sched)
    return DispatchRun(label, sched, m, objective_value(site, sched, m, lam), allowed, relaxed,
                       sched.solve_time_s)


def run_unconstrained(site: Site, mapping: dict[str, str], horizon_h: float | None = None,
                      lam: float | None = None, time_limit: float = 120.0) -> DispatchRun:
    lam = site.costs.lambda_exposure if lam is None else lam
    sched = dispatch(site, horizon_h, allowed_modes=None, lam=lam, time_limit=time_limit)
    return _finish("unconstrained", site, sched, lam, None, False, mapping)


def run_constrained(site: Site, mapping: dict[str, str], allowed: list[str],
                    reference: DispatchRun, lam: float | None = None,
                    silent_policy: str = "breach", label: str = "constrained",
                    time_limit: float = 120.0) -> DispatchRun:
    """Dispatch with ``allowed_modes=allowed`` over the reference run's horizon.

    The threat path and the reserve requirement come from the reference (unconstrained) run, so
    both runs face the same conditions even when the silent states are relaxed.
    """
    if silent_policy not in ("breach", "fail"):
        raise ValueError("silent_policy must be 'breach' or 'fail'")
    if not allowed:
        raise ConstraintInfeasible("no verified mode: the site cannot be dispatched at all")
    lam = site.costs.lambda_exposure if lam is None else lam
    ref = reference.schedule
    needs_silent = bool(np.any(ref.silent))
    relaxed = needs_silent and not _battery_only(site, allowed)
    if relaxed and silent_policy == "fail":
        raise ConstraintInfeasible(
            "silent windows need a battery-only mode, and none is verified")
    run_site = _relax_silent(site) if relaxed else site
    sched = dispatch(run_site, ref.n * site.dt_h, allowed_modes=allowed, lam=lam,
                     threat_path=list(ref.threat), reserve_kwh=ref.reserve_required,
                     time_limit=time_limit)
    # metrics against the original site, so EMCON breaches are counted
    return _finish(label, site, sched, lam, list(allowed), relaxed, mapping)
