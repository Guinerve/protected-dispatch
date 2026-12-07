"""Step 6: remediation loop. Apply each candidate design fix as an overlay, re-verify with
Faultline, re-run the constrained dispatch and recompute the cost of the constraint.

The unconstrained schedule does not depend on protection, so it is computed once and reused.
Constrained runs are cached by their allowed-mode set.
"""

from __future__ import annotations

from dataclasses import dataclass

from hushgrid import Site

from .compare import deltas, unverified_exposure
from .dispatching import ConstraintInfeasible, DispatchRun, run_constrained
from .mapping import allowed_modes, map_modes
from .overlay import apply_overlay
from .protection import ProtectionResult, verify
from .scenario import Fix


@dataclass
class FixResult:
    fix: Fix
    protection: ProtectionResult
    by_policy: dict[str, dict]  # policy -> {verified, allowed, run, deltas, unverified}

    def to_dict(self) -> dict:
        return {
            "id": self.fix.id, "title": self.fix.title, "kind": self.fix.kind,
            "description": self.fix.description, "note": self.fix.note,
            "overlay": self.fix.overlay,
            "protection": self.protection.to_dict(),
            "by_policy": {
                p: {k: (v.summary() if isinstance(v, DispatchRun) else v)
                    for k, v in d.items()}
                for p, d in self.by_policy.items()
            },
        }


class RunCache:
    def __init__(self, site: Site, mapping: dict, reference: DispatchRun, lam, silent_policy,
                 time_limit: float):
        self.site, self.mapping, self.reference = site, mapping, reference
        self.lam, self.silent_policy, self.time_limit = lam, silent_policy, time_limit
        self._runs: dict[frozenset, DispatchRun | str] = {}

    def get(self, allowed: list[str], label: str) -> DispatchRun | str:
        key = frozenset(allowed)
        if key not in self._runs:
            try:
                self._runs[key] = run_constrained(
                    self.site, self.mapping, allowed, self.reference, lam=self.lam,
                    silent_policy=self.silent_policy, label=label, time_limit=self.time_limit)
            except ConstraintInfeasible as exc:
                self._runs[key] = f"infeasible: {exc}"
        return self._runs[key]


def evaluate_design(network: dict, site: Site, cache: RunCache, night_source: str | None,
                    policies=("strict", "intended"), label: str = "") -> tuple[
                        ProtectionResult, dict]:
    prot = verify(network, night_source)
    mapping = map_modes(site, network)
    out = {}
    for pol in policies:
        ver = prot.verified(pol)
        allowed = allowed_modes(mapping, ver)
        run = cache.get(allowed, f"constrained ({label}, {pol})" if label else "constrained")
        entry = {"verified": ver, "allowed": allowed, "run": run}
        if isinstance(run, DispatchRun):
            entry["deltas"] = deltas(cache.reference, run)
        entry["unconstrained_unverified"] = unverified_exposure(cache.reference, ver, prot)
        out[pol] = entry
    return prot, out


def run_fixes(base_network: dict, fixes: list[Fix], site: Site, cache: RunCache,
              night_source: str | None) -> list[FixResult]:
    results = []
    for fx in fixes:
        net = apply_overlay(base_network, fx.overlay, label=f"fix {fx.id}")
        prot, by_pol = evaluate_design(net, site, cache, night_source, label=fx.id)
        results.append(FixResult(fx, prot, by_pol))
    return results


def best_fix(results: list[FixResult], policy: str) -> FixResult | None:
    """The best fix under ``policy``: fewest emission-control breach hours first, then the lowest
    dispatch objective, then the most verified modes.

    Breach hours come first because hushgrid's objective does not price a breach (silent windows
    are hard constraints there), so a run that relaxes them can show a lower objective.
    """
    ok = [r for r in results if isinstance(r.by_policy[policy]["run"], DispatchRun)]
    if not ok:
        return None

    def key(r: FixResult):
        run = r.by_policy[policy]["run"]
        return (run.metrics["silent_violation_h"], run.objective,
                -len(r.protection.verified(policy)))

    return min(ok, key=key)
