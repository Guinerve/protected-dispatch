"""Optional naval variant: choose an energy-magazine time constant by a hushgrid-style weighted
cost, then check it against MIL-STD-1399-300 limits and the DC pulse false-trip margin.

The structure matches the main pipeline. A controller tuned on cost alone (storage size against
generator stress) picks the time constant ``tau`` with the lowest weighted cost. Faultline's
naval layer decides which ``tau`` values are *verified*: the source side meets the
MIL-STD-1399-300 deviation and ramp limits (as encoded in Faultline, with its labelled
unconfirmed limits) and every DC breaker on the storage and front-end paths keeps its pulse
false-trip margin, with no fault that looks like a pulse. The constrained choice is the
lowest-cost verified ``tau``.

The plant is Faultline's public-proxy scenario (``faultline/examples/naval_type26_proxy.yaml``).
It is not the Type 26 or the Hunter class. The cost weights are illustrative.
"""

from __future__ import annotations

import copy
import math
from pathlib import Path

import numpy as np
import yaml
from faultline.dc import coupling_study, dc_system_from_dict
from faultline.naval import check_compliance, classify_pulses, load_scenario, magazine_response
from faultline.naval.pulse import sample_steps


def _margin(dev, pulse_peak_a: float) -> float | None:
    """Fractional false-trip margin: sure-no-trip current over the pulse peak, minus one."""
    i_trip = getattr(dev, "i_trip_a", None)
    if i_trip is None or pulse_peak_a <= 0:
        return None
    return i_trip * (1.0 - getattr(dev, "i_trip_tol", 0.0)) / pulse_peak_a - 1.0


def naval_study(config_path: str | Path) -> dict:
    cfg_path = Path(config_path)
    root = cfg_path if cfg_path.is_dir() else cfg_path.parent
    cfg = yaml.safe_load((root / "scenario.yaml" if cfg_path.is_dir() else cfg_path).read_text())
    sc = load_scenario(root / cfg["naval_scenario"])
    taus = [float(t) for t in cfg["taus_s"]]
    w_kw = float(cfg.get("cost_per_storage_kw", 1.0))
    w_wh = float(cfg.get("cost_per_swing_wh", 0.0))
    lambdas = [float(x) for x in cfg.get("lambdas", [1.0])]

    pulse = sc.pulse
    load = max(pulse.loads, key=lambda ld: ld.electrical_kw)
    mag, lim = pulse.magazine, pulse.limits
    steps = load.step_list()
    _t, p = sample_steps(steps, mag.dt_s)
    pulses = classify_pulses(steps, 60.0, lim)
    peak = float(p.max())

    d = copy.deepcopy(sc.dc)
    d.setdefault("study", {})["smoothing_sweep_s"] = taus
    dcs = dc_system_from_dict(d)
    coupling = {round(r["tau_s"], 6): r for r in coupling_study(dcs)}
    req = dcs.study.pulse_margin

    rows = []
    for tau in taus:
        r = magazine_response(p, mag.dt_s, tau, mag.efficiency)
        c = check_compliance(r.p_source, mag.dt_s, pulse.supply_kva, load.pf, lim, peak, pulses)
        storage_kw = max(r.peak_discharge_kw, r.peak_charge_kw)
        cp = coupling.get(round(tau, 6))
        devs = []
        dc_ok = True
        for x in (cp or {}).get("devices", []):
            m = _margin(dcs.device(x["device"]), x["pulse_peak_a"])
            ok = (not x["pulse_looks_like_fault"] and not x["fault_looks_like_pulse"]
                  and (m is None or m >= req))
            dc_ok &= ok
            devs.append({"device": x["device"], "pulse_peak_a": x["pulse_peak_a"],
                         "false_trip_margin": None if m is None else round(m, 3), "ok": ok})
        rows.append({
            "tau_s": tau, "storage_kw": round(storage_kw, 1), "swing_wh": round(r.swing_wh, 2),
            "max_deviation_kw": round(c.max_deviation_kw, 1), "deviation_ok": c.deviation_ok,
            "max_ramp_kva_per_s": round(c.max_ramp_kva_per_s, 1),
            "ramp_limit_kva_per_s": round(c.ramp_limit_kva_per_s, 1), "ramp_ok": c.ramp_ok,
            "mil_std_ok": c.passed, "dc_devices": devs, "dc_ok": dc_ok,
            "dc_flags": (cp or {}).get("flags", []),
            "front_end_pulse_didt_a_per_ms": (cp or {}).get("front_end_pulse_didt_a_per_ms"),
            "verified": bool(c.passed and dc_ok),
        })

    choices = []
    for lam in lambdas:
        def cost(row, lam=lam):
            return (w_kw * row["storage_kw"] + w_wh * row["swing_wh"]
                    + lam * row["max_ramp_kva_per_s"])
        best = min(rows, key=cost)
        ver = [x for x in rows if x["verified"]]
        bv = min(ver, key=cost) if ver else None
        choices.append({
            "lambda": lam,
            "unconstrained": {"tau_s": best["tau_s"], "cost": round(cost(best), 1),
                              "verified": best["verified"], "storage_kw": best["storage_kw"],
                              "max_ramp_kva_per_s": best["max_ramp_kva_per_s"],
                              "max_deviation_kw": best["max_deviation_kw"]},
            "constrained": None if bv is None else {
                "tau_s": bv["tau_s"], "cost": round(cost(bv), 1), "storage_kw": bv["storage_kw"],
                "max_ramp_kva_per_s": bv["max_ramp_kva_per_s"],
                "max_deviation_kw": bv["max_deviation_kw"]},
            "cost_of_constraint": None if bv is None else round(cost(bv) - cost(best), 1),
        })
    return {
        "scenario": sc.name, "pulse_load": load.id, "electrical_kw": load.electrical_kw,
        "supply_kva": pulse.supply_kva, "deviation_limit_kw": lim.deviation_kw,
        "ramp_limit_pu_per_s": lim.ramp_pu_per_s, "dc_pulse_margin_required": req,
        "weights": {"cost_per_storage_kw": w_kw, "cost_per_swing_wh": w_wh},
        "rows": rows, "choices": choices,
        "assumptions": list(sc.assumptions) + list(cfg.get("assumptions", [])),
    }


def naval_markdown(res: dict) -> str:
    def yn(b):
        return "yes" if b else "**no**"

    L = [f"# protected-dispatch naval variant: {res['scenario']}", "",
         ("Public-proxy plant from Faultline's naval example. It is not the Type 26 or the Hunter "
         "class. MIL-STD-1399-300 limits are as encoded in Faultline (the ramp and pulse-window "
         "limits were not re-read from the standard; the 1 s ramp window is an assumption). "
         "Cost weights are illustrative."), "",
         (f"Pulse load `{res['pulse_load']}`: {res['electrical_kw']:.0f} kW electrical on a "
         f"{res['supply_kva']:.0f} kVA supply. Deviation limit {res['deviation_limit_kw']:g} kW, "
         f"ramp limit {res['ramp_limit_pu_per_s']:g} pu/s. DC false-trip margin required "
         f"{res['dc_pulse_margin_required']:.0%}."), "",
         "## Time-constant sweep", "",
         ("| tau (s) | Storage (kW) | Swing (Wh) | Max deviation (kW) | Max ramp (kVA/s) | "
         "MIL-STD ok | Min DC margin | DC ok | Verified |"),
         "|---|---|---|---|---|---|---|---|---|"]
    for r in res["rows"]:
        ms = [d["false_trip_margin"] for d in r["dc_devices"] if d["false_trip_margin"] is not None]
        mm = f"{min(ms):.0%}" if ms else "n/a"
        L.append(f"| {r['tau_s']:g} | {r['storage_kw']:,.0f} | {r['swing_wh']:,.1f} | "
                 f"{r['max_deviation_kw']:,.1f} | {r['max_ramp_kva_per_s']:,.1f} | "
                 f"{yn(r['mil_std_ok'])} | {mm} | {yn(r['dc_ok'])} | {yn(r['verified'])} |")
    flags = sorted({f for r in res["rows"] for f in r["dc_flags"]})
    if flags:
        L += ["", "Coupling-study flags at every tau: " + "; ".join(flags) + ". These do not "
              "depend on tau: the DC-side breakers must clear a DC bus fault."]
    w = res["weights"]
    L += ["", "## Cost-only choice against the verified choice", "",
          (f"Cost = {w['cost_per_storage_kw']:g} x storage kW + {w['cost_per_swing_wh']:g} x swing "
          "Wh + lambda x peak source ramp (kVA/s). The ramp term stands for generator stress; "
          "all weights are illustrative."), "",
          ("| lambda | Cost-only tau (s) | Verified? | Verified tau (s) | Storage (kW) cost-only "
          "-> verified | Cost of the constraint |"),
          "|---|---|---|---|---|---|"]
    for c in res["choices"]:
        u, v = c["unconstrained"], c["constrained"]
        v_tau = "none" if v is None else f"{v['tau_s']:g}"
        v_kw = "n/a" if v is None else f"{v['storage_kw']:,.0f}"
        cc = "n/a" if c["cost_of_constraint"] is None else c["cost_of_constraint"]
        L.append(f"| {c['lambda']:g} | {u['tau_s']:g} | {yn(u['verified'])} | {v_tau} | "
                 f"{u['storage_kw']:,.0f} -> {v_kw} | {cc} |")
    L += ["", "## Assumptions", ""] + [f"* {a}" for a in res["assumptions"]] + [""]
    return "\n".join(L)


def write_naval(res: dict, out: str | Path) -> list[Path]:
    import json

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)

    def clean(o):
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, list):
            return [clean(v) for v in o]
        if isinstance(o, (np.floating, float)):
            return None if not math.isfinite(float(o)) else float(o)
        if isinstance(o, np.bool_):
            return bool(o)
        return o

    pj, pm = out / "naval.json", out / "naval.md"
    pj.write_text(json.dumps(clean(res), indent=2) + "\n", encoding="utf-8")
    pm.write_text(naval_markdown(res), encoding="utf-8")
    return [pj, pm]
