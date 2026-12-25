"""The whole pipeline: drawing, board, protection, two dispatches, comparison, remediation."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from hushgrid import DispatchError, load_site

from .board import board_step
from .compare import deltas, mode_hours, unverified_exposure
from .dispatching import ConstraintInfeasible, DispatchRun, run_constrained, run_unconstrained
from .load_pickup import check_designs, drawn_loads
from .mapping import allowed_modes, map_modes
from .network import NetworkBuild, build_network
from .overlay import apply_overlay
from .protection import ProtectionResult, limit_sweep, verify
from .remediation import FixResult, RunCache, best_fix, run_fixes
from .scenario import Scenario, load_scenario


@dataclass
class PipelineResult:
    scenario: Scenario
    build: NetworkBuild
    board: dict | None
    protection: ProtectionResult
    mapping: dict[str, str]
    verified: list[str]
    allowed: list[str]
    unconstrained: DispatchRun
    constrained: DispatchRun | str
    unverified: dict
    deltas: dict | None
    fixes: list[FixResult]
    best: FixResult | None
    sweep: list[dict] | None
    tradeoff: list[dict]
    claim: dict
    site: object = None
    load_pickup: dict | None = None
    timings: dict = field(default_factory=dict)


def _battery_only_modes(site) -> list[str]:
    return [m.id for m in site.modes if not m.generators and m.battery]


def assess_claim(site, prot: ProtectionResult, policy: str, unc: DispatchRun, unverified: dict,
                 con, best: FixResult | None, ref_bus: str | None = None) -> dict:
    """Test the report's claim on this scenario and say plainly whether it held."""
    silent_modes = _battery_only_modes(site)
    findings, held = [], True
    if not silent_modes:
        return {"held": False, "findings": ["the site declares no battery-only mode"]}
    verified = set(prot.verified(policy))
    sm = silent_modes[0]
    fails = {m.id: sum(m.design_failures.values()) + sum(m.mismatch_failures.values())
             for m in prot.modes}
    # weakest state: lowest min-case three-phase fault current at the reference bus (the main LV
    # board, where source strength decides the incomer's pickup), and most counterexamples.
    # Far buses are limited by cable impedance and say little about the sources.
    if ref_bus is None:
        ref_bus = next(iter(prot.modes[0].min_fault_a))
    min_i = {m.id: m.min_fault_a.get(ref_bus, float("inf")) for m in prot.modes}
    lowest = min(min_i, key=min_i.get)
    most = max(fails, key=fails.get)
    a = sm not in verified
    findings.append(f"Battery-only mode {sm!r} is {'NOT ' if a else ''}verified ({policy} "
                    f"policy); {fails[sm]} counterexamples over both variants.")
    held &= a
    b = lowest == sm or min_i[sm] <= min(min_i.values()) + 1e-6
    findings.append(f"Lowest min-case three-phase fault current at {ref_bus}: mode "
                    f"{lowest!r} ({min_i[lowest]:.0f} A); battery-only {min_i[sm]:.0f} A.")
    c = most == sm or fails[sm] >= max(fails.values())
    findings.append(f"Most counterexamples: mode {most!r} ({fails[most]}).")
    held &= b and c
    others = sorted(m for m in fails if m not in verified and m != sm)
    if others:
        findings.append(f"Other unverified modes: {', '.join(others)} (the claim does not say "
                        "silent mode is the only weak state).")
    req = unc.metrics.get("silent_required_h", 0.0)
    ins = unverified["hours_in_silent_windows"]
    d = req > 0 and ins >= req - 1e-9
    findings.append(f"The unconstrained dispatcher spends {unverified['hours']:.0f} h in "
                    f"unverified modes: {ins:.0f} h of {req:.0f} required silent hours and "
                    f"{unverified['hours_outside_silent_windows']:.0f} h outside them.")
    held &= d
    if isinstance(con, DispatchRun):
        findings.append(f"The constrained dispatcher enters no unverified mode (checked per "
                        f"interval); it breaks emission control for "
                        f"{con.metrics['silent_violation_h']:.0f} h.")
    else:
        findings.append(f"Constrained dispatch: {con}")
    if best is not None:
        bp = best.by_policy[policy]
        findings.append(f"Best fix under the {policy} policy: {best.fix.id!r}; battery-only "
                        f"mode verified: {sm in bp['verified']}.")
    return {"held": bool(held), "silent_mode": sm, "findings": findings, "reference_bus": ref_bus,
            "failures_by_mode": fails, "min_fault_a_by_mode": min_i}


def run_pipeline(scenario: str | Scenario, *, log: Callable[[str], None] = print,
                 with_fixes: bool = True, with_tradeoff: bool = True) -> PipelineResult:
    sc = scenario if isinstance(scenario, Scenario) else load_scenario(scenario)
    t0 = time.perf_counter()
    timings = {}

    log(f"[1] drawing to network: {sc.drawing.name}")
    build = build_network(sc.drawing, sc.overlay, sc.name)
    net = build.network
    timings["network_s"] = time.perf_counter() - t0

    log("[3] protection verification (Faultline)")
    t = time.perf_counter()
    prot = verify(net, sc.night_source)
    verified = prot.verified(sc.policy)
    timings["protection_s"] = time.perf_counter() - t
    log(f"    verified ({sc.policy}): {', '.join(verified) or 'none'}")

    board = None
    if sc.board is not None:
        log(f"[2] board DV and rules: {sc.board.name}")
        board = board_step(str(sc.board), net, sc.board_bus, prot)
        log(f"    DV {board['dv_status']}; rules {board['rule_counts']}")

    log("[4] dispatch (hushgrid)")
    site = load_site(sc.site)
    mapping = map_modes(site, net)
    allowed = allowed_modes(mapping, verified)
    t = time.perf_counter()
    unc = run_unconstrained(site, mapping, sc.horizon_h, sc.lam, sc.time_limit_s)
    cache = RunCache(site, mapping, unc, sc.lam, sc.silent_policy, sc.time_limit_s)
    con = cache.get(allowed, "constrained")
    timings["dispatch_s"] = time.perf_counter() - t
    log(f"    unconstrained fuel {unc.metrics['fuel_l']:.0f} L; constrained "
        f"{con.metrics['fuel_l']:.0f} L" if isinstance(con, DispatchRun) else f"    {con}")

    log("[5] compare")
    unver = unverified_exposure(unc, verified, prot)
    dl = deltas(unc, con) if isinstance(con, DispatchRun) else None

    fixes, best = [], None
    if with_fixes and sc.fixes:
        log(f"[6] remediation: {len(sc.fixes)} candidate fixes")
        t = time.perf_counter()
        fixes = run_fixes(net, sc.fixes, site, cache, sc.night_source)
        best = best_fix(fixes, sc.policy)
        timings["fixes_s"] = time.perf_counter() - t
        for r in fixes:
            log(f"    {r.fix.id}: verified ({sc.policy}) {', '.join(r.by_policy[sc.policy]['verified'])}")

    pickup = None
    if sc.load_pickup:
        nets = {"base design": net} | {
            f.id: apply_overlay(net, f.overlay, label=f"fix {f.id}") for f in sc.fixes}
        pickup = check_designs(nets, drawn_loads(sc.drawing), sc.load_pickup)
        log("    largest direct start at " + sc.load_pickup.motor_bus + ": " + ", ".join(
            f"{k} {v['largest_motor_kw']:.0f} kW" for k, v in pickup["designs"].items()))

    sweep = None
    if sc.limit_sweep:
        s = sc.limit_sweep
        sweep = limit_sweep(net, s.source, s.limits_pu, s.mode, s.trip_time_s, sc.night_source)

    tradeoff = []
    if with_tradeoff and sc.tradeoff_lambdas:
        log(f"    trade-off sweep over lambda {sc.tradeoff_lambdas}")
        t = time.perf_counter()
        designs = [("base design", allowed)]
        if best is not None:
            designs.append((f"fix: {best.fix.id}", best.by_policy[sc.policy]["allowed"]))
        tl = sc.tradeoff_time_limit_s
        for lam in sc.tradeoff_lambdas:
            u = run_unconstrained(site, mapping, sc.horizon_h, lam, tl)
            tradeoff.append({"lambda": lam, "design": "unconstrained", **_pt(u)})
            for name, al in designs:
                if set(al) == set(mapping):  # every mode allowed: the same MILP as unconstrained
                    tradeoff.append({"lambda": lam, "design": f"constrained, {name}", **_pt(u),
                                     "same_as_unconstrained": True})
                    continue
                try:
                    c = run_constrained(site, mapping, al, u, lam=lam,
                                        silent_policy=sc.silent_policy, time_limit=tl)
                    tradeoff.append({"lambda": lam, "design": f"constrained, {name}", **_pt(c)})
                except (ConstraintInfeasible, DispatchError) as exc:  # report, do not hide
                    tradeoff.append({"lambda": lam, "design": f"constrained, {name}",
                                     "error": str(exc)})
        timings["tradeoff_s"] = time.perf_counter() - t

    claim = assess_claim(site, prot, sc.policy, unc, unver, con, best, sc.board_bus)
    timings["total_s"] = time.perf_counter() - t0
    log(f"[7] main claim held: {claim['held']}")
    return PipelineResult(sc, build, board, prot, mapping, verified, allowed, unc, con, unver,
                          dl, fixes, best, sweep, tradeoff, claim, site, pickup, timings)


def _pt(run: DispatchRun) -> dict:
    m = run.metrics
    return {"fuel_l": m["fuel_l"], "exposure": m["exposure"], "silent_h": m["silent_h"],
            "silent_violation_h": m["silent_violation_h"],
            "reserve_shortfall_h": m["reserve_shortfall_h"], "objective": run.objective,
            "mip_gap": run.schedule.mip_gap, "status": run.schedule.status,
            "mode_hours": mode_hours(run)}


def apply_fix_network(result: PipelineResult, fix_id: str) -> dict:
    fx = next(f for f in result.scenario.fixes if f.id == fix_id)
    return apply_overlay(result.build.network, fx.overlay, label=f"fix {fx.id}")
