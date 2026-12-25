"""Step 7: Markdown and JSON report, schedules as CSV, the merged network as YAML."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np
import yaml

from . import __version__
from .compare import DELTA_KEYS, mode_hours
from .dispatching import DispatchRun
from .pipeline import PipelineResult

PIPELINE_DIAGRAM = """\
site_sld.dxf ---> boardcheck sld ---> Faultline network <--- overlay.yaml
 (synthetic)      (DXF to graph)       (export)               (inverters, modes,
                                          |                    setting groups)
                                          v
board_msb_a.yaml -> boardcheck dv,    Faultline check: every mode x setting group
                    rules (DV record) x case x bus x fault type, PV on and off
                          |                         |
                          |                         v  verified modes (strict policy)
                          |           site.yaml -> hushgrid dispatch
                          |                         (a) all modes  (b) verified modes only
                          v                         v
                    report: DV record + protection verdict + schedule comparison
                                                    ^
                    fixes.yaml ---------------------+  remediation loop: re-check, re-dispatch
"""


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.floating,)):
        o = float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return _clean(o.tolist())
    if isinstance(o, float) and not math.isfinite(o):
        return None
    if isinstance(o, float):
        return round(o, 6)
    return o


def _f(x, fmt="{:,.0f}") -> str:
    if x is None:
        return "n/a"
    if isinstance(x, float) and not math.isfinite(x):
        return "n/a"
    return fmt.format(x)


def _yn(b: bool) -> str:
    return "yes" if b else "**no**"


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out


def to_json(r: PipelineResult) -> dict:
    con = r.constrained
    return _clean({
        "protected_dispatch_version": __version__,
        "scenario": r.scenario.name,
        "policy": r.scenario.policy,
        "silent_policy": r.scenario.silent_policy,
        "network": {"exported_from": r.build.drawing, "gaps_filled_by_overlay": r.build.gaps,
                    "boardcheck_warnings": r.build.boardcheck_warnings,
                    "drawn_inverters": r.build.drawn_inverters},
        "board": {k: v for k, v in (r.board or {}).items() if k != "dv_markdown"},
        "protection": r.protection.to_dict(),
        "mapping": r.mapping,
        "verified_modes": r.verified,
        "allowed_modes": r.allowed,
        "unconstrained": r.unconstrained.summary() | {"mode_hours": mode_hours(r.unconstrained)},
        "constrained": (con.summary() | {"mode_hours": mode_hours(con)})
        if isinstance(con, DispatchRun) else con,
        "unconstrained_in_unverified_modes": r.unverified,
        "comparison": r.deltas,
        "remediation": [f.to_dict() for f in r.fixes],
        "best_fix": r.best.fix.id if r.best else None,
        "load_pickup": r.load_pickup,
        "limit_sweep": r.sweep,
        "tradeoff": r.tradeoff,
        "claim": r.claim,
        "timings_s": r.timings,
        "assumptions": {"network": r.build.network.get("assumptions", []),
                        "site": list(r.site.assumptions) if r.site else []},
    })


def _metric_rows(runs: list[tuple[str, DispatchRun]]) -> list[list[str]]:
    rows = []
    for key, label in DELTA_KEYS:
        rows.append([label] + [_f(run.metrics[key], "{:,.1f}") for _, run in runs])
    rows.append(["Dispatch objective (cost units)"] + [_f(run.objective) for _, run in runs])
    return rows


def to_markdown(r: PipelineResult, figures: list[str] | None = None) -> str:
    sc = r.scenario
    pol = sc.policy
    L: list[str] = []
    L.append(f"# protected-dispatch report: {sc.name}")
    L.append("")
    L.append("Synthetic scenario. Every value is synthetic or illustrative and labelled. No real "
             "site, company design or classified data. The exposure index is an illustrative "
             "proxy, not a detection or sensor model. This is not a signed protection study.")
    L.append("")
    L.append("**Claim tested.** A signature-aware dispatcher that goes silent puts the site into "
             "an inverter-only island, its weakest protection state. The dispatcher should "
             "therefore only enter operating modes that Faultline has verified.")
    L.append("")
    verdict = "HELD" if r.claim["held"] else "DID NOT HOLD"
    L.append(f"**Result on this scenario: the claim {verdict}.**")
    L.append("")
    for f in r.claim["findings"]:
        L.append(f"* {f}")
    L.append("")
    L.append("## Pipeline")
    L.append("")
    L.append("```text")
    L.append(PIPELINE_DIAGRAM.rstrip())
    L.append("```")
    L.append("")
    L.append(f"Policy: `{pol}` (a mode must pass under its intended setting group"
             + (" and under every other group" if pol == "strict" else "") + ", with PV in and "
             f"out of service). Silent policy: `{sc.silent_policy}`. Run time "
             f"{r.timings.get('total_s', 0):.1f} s.")
    L.append("")

    # ---- step 1
    net = r.build.network
    L.append("## 1. Drawing to network")
    L.append("")
    L.append(f"boardcheck read `{Path(r.build.drawing).name}`: {len(net['buses'])} buses, "
             f"{len(net['branches'])} branches, {len(net['devices'])} protective devices, "
             f"{len(r.build.exported['sources'])} sources from drawing attributes. The overlay "
             "added what the export cannot carry:")
    L.append("")
    for g in r.build.gaps:
        L.append(f"* {g}")
    if r.build.boardcheck_warnings:
        L.append("")
        L.append("boardcheck warnings: " + "; ".join(r.build.boardcheck_warnings))
    L.append("")

    # ---- step 2
    if r.board:
        b = r.board
        L.append(f"## 2. Board {b['board']}: DV record and multi-mode protection verdict")
        L.append("")
        L.append(f"* DV status: **{b['dv_status']}** (draft, unsigned). Route: {b['dv_route']}.")
        for c in b["dv_record"].get("compartments", []):
            if c.get("t_top_c") is not None:
                comps = ", ".join(f"{cc['circuit']} {cc['air_temp_c']:.1f} degC "
                                  f"(limit {cc['max_air_temp_c']:g})"
                                  for cc in c.get("components", []))
                L.append(f"* {c['id']}: air {c['t_top_c']:.1f} degC at the top"
                         + (f"; {comps}" if comps else ""))
        L.append("* Rules: " + ", ".join(f"{k} {v}" for k, v in sorted(b["rule_counts"].items())))
        L.append("")
        L += _table(["Rule", "Outcome", "Reason"],
                    [[x["id"], x["outcome"], x["reason"]] for x in b["rules"]])
        L.append("")
        L.append("Cross-checks between the board file, the drawing and Faultline:")
        L.append("")
        L += _table(["Check", "Status", "Detail"],
                    [[c["id"], c["status"], c["detail"]] for c in b["cross_checks"]])
        L.append("")
        L.append(f"Protection verdict for faults at {b['bus']} and the buses it feeds "
                 f"({', '.join(b['buses_fed'])}):")
        L.append("")
        L += _table(["Mode", "Verified", "Failures at this board", "Rules", "Buses"],
                    [[v["mode"], _yn(v["verified_strict"]), v["failures_at_board"],
                      ", ".join(v["rules"]) or "-", ", ".join(v["buses"]) or "-"]
                     for v in b["protection_by_mode"]])
        L.append("")

    # ---- step 3
    L.append("## 3. Protection verification (Faultline)")
    L.append("")
    pv = r.protection.to_dict()["variants"]
    L.append("Faults solved: " + ", ".join(f"{k} {v['faults_solved']}" for k, v in pv.items())
             + "; rule checks: " + ", ".join(f"{k} {v['rule_checks']}" for k, v in pv.items())
             + ".")
    L.append("")
    ref = r.claim.get("reference_bus")
    variants = list(r.protection.variants)
    hdr = ["Mode", "Sources", "Group"] + [f"Passes ({v})" for v in variants] + [
        "Passes every group", "Verified (strict)", "Verified (intended)", "Failures by rule",
        f"Min 3ph at {ref} (A)"]
    rows = []
    for m in r.protection.modes:
        rows.append([m.id, ", ".join(m.sources), m.intended_group or "-"]
                    + [_yn(m.passes[v]) for v in variants]
                    + [_yn(all(m.passes_all_groups.values())), _yn(m.verified("strict")),
                       _yn(m.verified("intended")),
                       "; ".join(f"{k} {n}" for k, n in m.failures_by_rule.items()) or "-",
                       _f(m.min_fault_a.get(ref))])
    L += _table(hdr, rows)
    L.append("")
    bad = [m for m in r.protection.modes if not m.verified(pol)]
    if bad:
        L.append("Representative counterexamples in unverified modes:")
        L.append("")
        for m in bad:
            for w in m.witnesses:
                g = f", group {'/'.join(str(x) for x in w['groups'])}" if w["mismatch"] else ""
                L.append(f"* `{m.id}` ({w['variant']}{g}), {w['label']}, {w['fault_type']} at "
                         f"{w['bus']}, {w['case']} case, {w['fault_current_a']} A: "
                         f"{w['message']}")
        L.append("")

    # ---- step 4 and 5
    unc, con = r.unconstrained, r.constrained
    L.append("## 4. Dispatch two ways (hushgrid)")
    L.append("")
    s = unc.schedule
    L.append(f"Horizon {s.n * s.dt_h:.0f} h at {s.dt_h:g} h steps, exposure price lambda "
             f"{unc.schedule.lambda_exposure:g}, silent hours required "
             f"{unc.metrics['silent_required_h']:.0f}. Allowed modes in the constrained run: "
             f"{', '.join(r.allowed)}.")
    if isinstance(con, DispatchRun) and con.silent_relaxed:
        L.append("")
        L.append("No battery-only mode is verified, so the constrained dispatcher cannot honour "
                 "the silent windows. Under `silent_policy: breach` it runs a set in them at the "
                 "full silent-state exposure weight, and the breach hours are counted.")
    L.append("")
    if isinstance(con, DispatchRun):
        allm = sorted(set(mode_hours(unc)) | set(mode_hours(con)))
        L += _table(["Mode", "Verified", "Unconstrained (h)", "Constrained (h)"],
                    [[m, _yn(m in r.verified), _f(mode_hours(unc).get(m, 0.0)),
                      _f(mode_hours(con).get(m, 0.0))] for m in allm])
        L.append("")
        L.append(f"MIP gap: unconstrained {_f(unc.schedule.mip_gap, '{:.4f}')}, constrained "
                 f"{_f(con.schedule.mip_gap, '{:.4f}')}. Solve time: "
                 f"{unc.solve_time_s:.1f} s and {con.solve_time_s:.1f} s.")
    else:
        L.append(f"Constrained run: {con}")
    L.append("")
    L.append("## 5. Comparison")
    L.append("")
    u = r.unverified
    L.append(f"The unconstrained dispatcher spends **{u['hours']:.0f} h** in modes Faultline did "
             f"not verify: {u['hours_in_silent_windows']:.0f} h inside silent windows and "
             f"{u['hours_outside_silent_windows']:.0f} h outside them.")
    L.append("")
    for mid, d in u["by_mode"].items():
        rules = "; ".join(f"{k} {n}" for k, n in d["failures_by_rule"].items())
        L.append(f"* `{mid}`: {d['hours']:.0f} h. Counterexamples that apply: {rules}.")
    L.append("")
    if r.deltas:
        rows = []
        for d in r.deltas.values():
            pct = "" if d["delta_pct"] is None else f" ({d['delta_pct']:+.1f} %)"
            rows.append([d["label"], _f(d["unconstrained"], "{:,.1f}"),
                         _f(d["constrained"], "{:,.1f}"), _f(d["delta"], "{:+,.1f}") + pct])
        L += _table(["Metric", "Unconstrained", "Constrained (verified modes)",
                     "Cost of the constraint"], rows)
        L.append("")
        if isinstance(con, DispatchRun) and con.silent_relaxed:
            L.append("Read the objective row with care: hushgrid's objective has no price for an "
                     "emission-control breach, because silent windows are hard constraints there. "
                     "The constrained run relaxes them, so the battery no longer has to carry the "
                     "windows and the run can avoid reserve-shortfall penalties that the "
                     "unconstrained run cannot. Compare fuel, exposure, silent and breach hours.")
            L.append("")

    # ---- step 6
    if r.fixes:
        L.append("## 6. Remediation loop")
        L.append("")
        L.append("Each fix is applied to the base network as an overlay. Faultline re-checks "
                 "every mode; hushgrid re-dispatches with the new verified set; the cost is "
                 "measured against the same unconstrained schedule.")
        L.append("")
        sm = r.claim.get("silent_mode")
        rows = []
        base_obj = unc.objective
        for f in r.fixes:
            for p in ("strict", "intended"):
                d = f.by_policy[p]
                run = d["run"]
                if isinstance(run, DispatchRun):
                    m = run.metrics
                    rows.append([f.fix.id, f.fix.kind, p, len(d["verified"]),
                                 _yn(sm in d["verified"]), _f(m["fuel_l"]), _f(m["exposure"]),
                                 _f(m["silent_h"]), _f(m["silent_violation_h"]),
                                 _f(m["reserve_shortfall_h"]),
                                 _f(run.objective - base_obj, "{:+,.0f}")])
                else:
                    rows.append([f.fix.id, f.fix.kind, p, len(d["verified"]),
                                 _yn(sm in d["verified"]), run, "", "", "", "", ""])
        if isinstance(con, DispatchRun):
            m = con.metrics
            rows.insert(0, ["(base design)", "-", pol, len(r.verified), _yn(sm in r.verified),
                            _f(m["fuel_l"]), _f(m["exposure"]), _f(m["silent_h"]),
                            _f(m["silent_violation_h"]), _f(m["reserve_shortfall_h"]),
                            _f(con.objective - base_obj, "{:+,.0f}")])
        L += _table(["Fix", "Kind", "Policy", "Verified modes", f"`{sm}` verified", "Fuel (L)",
                     "Exposure", "Silent h", "EMCON breach h", "Reserve shortfall h",
                     "Objective vs unconstrained"], rows)
        L.append("")
        L.append("Fixes are ranked by emission-control breach hours, then by objective. The "
                 "objective does not price a breach (see section 5).")
        L.append("")
        for f in r.fixes:
            L.append(f"* **{f.fix.id}**: {f.fix.title}. {f.fix.description.strip()} "
                     + (f"Caveat: {f.fix.note.strip()}" if f.fix.note else ""))
            mv = f.protection.mode(sm)
            if not mv.verified(pol) and mv.witnesses:
                w = mv.witnesses[0]
                L.append(f"  Remaining counterexample in `{sm}`: {w['label']}, {w['fault_type']} "
                         f"at {w['bus']}: {w['message']}")
        L.append("")
        if r.best:
            L.append(f"Lowest-cost fix under the `{pol}` policy: **{r.best.fix.id}**.")
            full = [f.fix.id for f in r.fixes if sm in f.by_policy[pol]["verified"]]
            if full:
                L.append("")
                L.append(f"Fixes that verify `{sm}` under the `{pol}` policy: "
                         f"{', '.join(full)}. Where two fixes verify the same modes, the "
                         "dispatch is identical and the choice rests on the caveats above.")
        else:
            L.append(f"No fix gives a feasible constrained dispatch under the `{pol}` policy.")
        L.append("")
    if r.load_pickup:
        a, designs = r.load_pickup["assumptions"], r.load_pickup["designs"]
        L.append(f"### Motor starting at `{a['motor_bus']}`")
        L.append("")
        L.append("The largest motor that can start while every other drawn load on the path runs "
                 f"at full power. Start current {a['start_multiple']:g} x full-load current for "
                 f"{a['start_time_s']:g} s, running power factor {a['running_pf']:g}, motor "
                 f"efficiency {a['motor_efficiency']:g} and power factor {a['motor_pf']:g} "
                 "(assumed). Breakers use the fast edge of their tolerance band, in the worst "
                 "setting group.")
        L.append("")
        L += _table(["Design", "Largest motor (kW)", "Set by", "Setting group",
                     "Load drawn on the bus (kW)"],
                    [[k, _f(v["largest_motor_kw"]), v["set_by"], v["group"],
                      _f(v["installed_kw"])] for k, v in designs.items()])
        L.append("")
        L.append("Not checked: voltage dip, the inverter's own limit during a start, and the "
                 "inrush of any transformer below the LV boards.")
        L.append("")
    if r.sweep:
        s = sc.limit_sweep
        L.append(f"### {s.source} current-limit sweep (mode `{s.mode}`, base settings)")
        L.append("")
        L.append("The overload curve's last point moves with the limit and keeps its time.")
        L.append("")
        L += _table(["Limit (pu)", "Verified (strict)", "Verified (intended)", "Failures",
                     "By rule"],
                    [[_f(x["limit_pu"], "{:g}"), _yn(x["verified_strict"]),
                      _yn(x["verified_intended"]), x["failures"],
                      "; ".join(f"{k} {n}" for k, n in x["failures_by_rule"].items()) or "-"]
                     for x in r.sweep])
        L.append("")
    if r.tradeoff:
        L.append("### Fuel and exposure trade-off over the exposure price")
        L.append("")
        L.append(f"Each solve stops at a 0.5 % MIP gap or after {sc.tradeoff_time_limit_s:g} s; "
                 "the achieved gap is listed. Differences smaller than the gap are noise. A fixed "
                 "design that verifies every mode has the same MILP as the unconstrained run, so "
                 "its row repeats that result.")
        L.append("")
        L += _table(["lambda", "Design", "Fuel (L)", "Exposure", "Silent h", "EMCON breach h",
                     "Reserve shortfall h", "MIP gap"],
                    [[_f(t["lambda"], "{:g}"), t["design"], _f(t.get("fuel_l")),
                      _f(t.get("exposure"), "{:,.1f}"), _f(t.get("silent_h")),
                      _f(t.get("silent_violation_h")), _f(t.get("reserve_shortfall_h")),
                      _f(t.get("mip_gap"), "{:.2%}")]
                     if "error" not in t else [_f(t["lambda"], "{:g}"), t["design"], t["error"],
                                               "", "", "", "", ""]
                     for t in r.tradeoff])
        L.append("")
    if figures:
        L.append("## Figures")
        L.append("")
        for fig in figures:
            L.append(f"![{Path(fig).stem}]({Path(fig).name})")
            L.append("")
    L.append("## Assumptions and limits")
    L.append("")
    for a in net.get("assumptions", []):
        L.append(f"* Network: {a}")
    if r.site is not None:
        for a in r.site.assumptions:
            L.append(f"* Site: {a}")
        for k, v in r.site.bases.items():
            if v:
                L.append(f"* Site {k}: {v}")
    L += [
        ("* Faultline is a phasor-domain screening tool: no 40 to 80 ms inverter settling window, "
         "no genset AC decrement, generic device curves from standards' device classes. Motor "
         "starting has a separate, simple check in section 6."),
        "* hushgrid's exposure index is illustrative. It is not a detection model.",
        "* Not a signed protection study or design verification.",
    ]
    L.append("")
    return "\n".join(L)


def write_outputs(r: PipelineResult, out_dir: str | Path, plots: bool = True) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    figures: list[str] = []
    if plots:
        from .plots import plot_all

        figures = [str(p) for p in plot_all(r, out)]
    (out / "network.yaml").write_text(yaml.safe_dump(r.build.network, sort_keys=False),
                                      encoding="utf-8")
    (out / "network.boardcheck-export.yaml").write_text(
        yaml.safe_dump(r.build.exported, sort_keys=False), encoding="utf-8")
    written += [out / "network.yaml", out / "network.boardcheck-export.yaml"]
    if r.board:
        p = out / f"{r.board['board']}.dv.md"
        p.write_text(r.board["dv_markdown"], encoding="utf-8")
        written.append(p)
    runs = [("unconstrained", r.unconstrained)]
    if isinstance(r.constrained, DispatchRun):
        runs.append(("constrained", r.constrained))
    if r.best is not None and isinstance(r.best.by_policy[r.scenario.policy]["run"],
                                         DispatchRun):
        runs.append((f"constrained-{r.best.fix.id}",
                     r.best.by_policy[r.scenario.policy]["run"]))
    silent = np.asarray(r.unconstrained.schedule.silent, bool)
    for name, run in runs:
        rows = run.schedule.rows()
        for row, sil in zip(rows, silent, strict=True):
            row["silent_window"] = int(sil)
            row["mode_verified_base"] = int(row["mode"] in r.verified)
        p = out / f"schedule.{name}.csv"
        with p.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        written.append(p)
    p = out / "report.json"
    p.write_text(json.dumps(to_json(r), indent=2) + "\n", encoding="utf-8")
    written.append(p)
    p = out / "report.md"
    p.write_text(to_markdown(r, figures), encoding="utf-8")
    written.append(p)
    return written + [Path(f) for f in figures]
