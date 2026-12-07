"""Step 3: protection verification with Faultline over every mode and setting group.

A mode is checked twice: with every source in its Faultline mode in service, and with the
night source (PV) out of service, because a fault can happen at night. A mode is *verified*
only if it passes in both variants.

Two policies:

* ``strict`` (default): the mode must also pass under every setting group other than its
  intended one (``passing_modes(net, include_mismatch=True)``). This covers a group change that
  lags or fails (PES-PSRC report 114).
* ``intended``: the mode must pass under its intended group only. This is valid only if the
  dispatcher enters the mode after every trip unit confirms the new group (an interlock that
  Faultline does not model).
"""

from __future__ import annotations

import copy
from collections import Counter
from dataclasses import dataclass, field

from faultline import check_network, network_from_dict, solve_fault
from faultline.check import Report

from .overlay import without_source

POLICIES = ("strict", "intended")

RULE_LABELS = {
    "source_survival": "source-overload race",
    "selectivity": "loss of selectivity",
    "sensitivity": "uncleared or slow fault",
}


@dataclass
class ModeVerdict:
    id: str
    sources: list[str]
    intended_group: str | None
    passes: dict[str, bool]  # variant -> passes under intended group
    passes_all_groups: dict[str, bool]
    design_failures: dict[str, int]
    mismatch_failures: dict[str, int]
    failures_by_rule: dict[str, int] = field(default_factory=dict)  # all variants, all groups
    witnesses: list[dict] = field(default_factory=list)  # a few representative failures
    min_fault_a: dict[str, float] = field(default_factory=dict)  # bus -> min-case 3ph, worst var.

    def verified(self, policy: str = "strict") -> bool:
        if policy not in POLICIES:
            raise ValueError(f"policy must be one of {POLICIES}")
        d = self.passes_all_groups if policy == "strict" else self.passes
        return all(d.values())

    def to_dict(self) -> dict:
        return {
            "id": self.id, "sources": self.sources, "intended_group": self.intended_group,
            "verified_strict": self.verified("strict"),
            "verified_intended": self.verified("intended"),
            "passes": self.passes, "passes_all_groups": self.passes_all_groups,
            "design_failures": self.design_failures, "mismatch_failures": self.mismatch_failures,
            "failures_by_rule": self.failures_by_rule, "witnesses": self.witnesses,
            "min_fault_a": self.min_fault_a,
        }


@dataclass
class ProtectionResult:
    network: dict
    variants: dict[str, Report]
    modes: list[ModeVerdict]

    def verified(self, policy: str = "strict") -> list[str]:
        return [m.id for m in self.modes if m.verified(policy)]

    def mode(self, mid: str) -> ModeVerdict:
        for m in self.modes:
            if m.id == mid:
                return m
        raise KeyError(mid)

    @property
    def faults_solved(self) -> int:
        return sum(r.faults_solved for r in self.variants.values())

    @property
    def rule_checks(self) -> int:
        return sum(r.checks for r in self.variants.values())

    def to_dict(self) -> dict:
        return {
            "variants": {k: {"faults_solved": r.faults_solved, "rule_checks": r.checks,
                             "counterexamples": len(r.counterexamples)}
                         for k, r in self.variants.items()},
            "verified_strict": self.verified("strict"),
            "verified_intended": self.verified("intended"),
            "modes": [m.to_dict() for m in self.modes],
        }


def _witness(variant: str, c) -> dict:
    return {
        "variant": variant, "rule": c.rule, "label": RULE_LABELS.get(c.rule, c.rule),
        "severity": c.severity, "case": c.case, "bus": c.bus, "fault_type": c.fault_type,
        "groups": c.groups, "mismatch": c.mismatch, "fault_current_a": round(c.fault_current_a),
        "message": c.message,
    }


def verify(network: dict, night_source: str | None = "PV", witness_limit: int = 4,
           fault_buses: list[str] | None = None) -> ProtectionResult:
    """Run Faultline on the network (and its night variant) and return per-mode verdicts."""
    variants = {"all sources": network}
    if night_source and any(s["id"] == night_source for s in network.get("sources", [])):
        variants[f"{night_source} offline"] = without_source(network, night_source,
                                                             f"{night_source} offline")
    reports = {k: check_network(network_from_dict(copy.deepcopy(v)))
               for k, v in variants.items()}
    nets = {k: network_from_dict(copy.deepcopy(v)) for k, v in variants.items()}
    studied = fault_buses or [b["id"] for b in network["buses"] if b.get("fault_study", True)]
    out = []
    for m in network["modes"]:
        mid = m["id"]
        passes, all_g, dfail, mfail = {}, {}, {}, {}
        rules: Counter = Counter()
        wit = []
        for k, rep in reports.items():
            summ = next(s for s in rep.modes if s.id == mid)
            passes[k], all_g[k] = summ.passes, summ.passes_all_groups
            dfail[k], mfail[k] = summ.design_failures, summ.mismatch_failures
            cxs = [c for c in rep.counterexamples if c.mode == mid]
            rules.update(RULE_LABELS.get(c.rule, c.rule) + (" (group mismatch)" if c.mismatch
                                                            else "") for c in cxs)
            seen = set()
            for c in cxs:  # ranked by Faultline: design failures first, then severity
                key = (c.rule, c.bus, c.mismatch)
                if key in seen or len(wit) >= witness_limit:
                    continue
                seen.add(key)
                wit.append(_witness(k, c))
        min_fault = {}
        for bus in studied:
            vals = []
            for k, n in nets.items():
                sources = next(mm for mm in variants[k]["modes"] if mm["id"] == mid)["sources"]
                if not sources:
                    continue
                vals.append(solve_fault(n, mid, "min", bus, "3ph").fault_current_a)
            if vals:
                min_fault[bus] = round(min(vals))
        out.append(ModeVerdict(mid, list(m["sources"]), m.get("setting_group"), passes, all_g,
                               dfail, mfail, dict(rules), wit, min_fault))
    return ProtectionResult(network, reports, out)


def limit_sweep(network: dict, source: str, limits_pu: list[float], mode: str,
                trip_time_s: float | None = None, night_source: str | None = "PV") -> list[dict]:
    """Re-verify ``mode`` with the inverter ``source`` at each current limit.

    The overload curve's last point moves with the limit and keeps its time (or
    ``trip_time_s``), so the unit carries the new limit for the same time before it trips.
    """
    rows = []
    for lim in limits_pu:
        net = copy.deepcopy(network)
        src = next(s for s in net["sources"] if s["id"] == source)
        src["current_limit_pu"] = lim
        src.pop("current_limit_by_mode", None)
        ot = src.get("overload_trip")
        if ot:
            pts = [list(p) for p in ot["points"]]
            t_last = trip_time_s if trip_time_s is not None else pts[-1][1]
            pts = [p for p in pts if p[0] < lim] + [[lim, t_last]]
            src["overload_trip"] = {**ot, "points": pts}
        net["modes"] = [m for m in net["modes"] if m["id"] == mode]
        res = verify(net, night_source, witness_limit=2)
        mv = res.modes[0]
        rows.append({
            "limit_pu": lim, "verified_strict": mv.verified("strict"),
            "verified_intended": mv.verified("intended"),
            "failures": sum(mv.design_failures.values()) + sum(mv.mismatch_failures.values()),
            "failures_by_rule": mv.failures_by_rule,
        })
    return rows
