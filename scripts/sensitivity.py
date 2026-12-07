"""Protection sensitivity of the battery-only mode to three assumed values.

Grid: BESS current limit x PCS virtual impedance x short-time pickups (incomers Q_A and Q_B,
compute feeder Q_A1).
For each point, Faultline re-checks the battery-only mode (PV on and off, every setting group)
and the one-set mode G1. Writes Markdown and JSON next to the main results.

Usage: uv run python scripts/sensitivity.py [scenario_dir] [out_dir]
"""

from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

from protected_dispatch.network import build_network
from protected_dispatch.overlay import apply_overlay
from protected_dispatch.protection import verify
from protected_dispatch.scenario import load_scenario

LIMITS = [1.2, 1.5, 2.0, 3.0]
VIRTUAL_X = [0.05, 0.15, 0.25]
# (label, incomer Q_A/Q_B short-time pickup x Ir, compute feeder Q_A1 short-time pickup x Ir)
SETTINGS = [("base", 4.0, 5.0), ("mid", 2.0, 4.0), ("low-set fix", 1.5, 4.0)]


def main(argv: list[str]) -> int:
    sc = load_scenario(argv[1] if len(argv) > 1 else "scenario")
    out = Path(argv[2] if len(argv) > 2 else f"results/{sc.name}")
    out.mkdir(parents=True, exist_ok=True)
    base = build_network(sc.drawing, sc.overlay, sc.name).network
    rows = []
    for lim, vx, (label, isd, isd_f) in itertools.product(LIMITS, VIRTUAL_X, SETTINGS):
        net = apply_overlay(base, {
            "patch_sources": {"BESS": {
                "current_limit_pu": lim, "virtual_impedance_pu": [0.0, vx],
                "overload_trip": {"points": [[1.1, 600], [lim, 2.0]]}}},
            "patch_settings": {"Q_A": {"normal": {"isd_x": isd}},
                               "Q_B": {"normal": {"isd_x": isd}},
                               "Q_A1": {"normal": {"isd_x": isd_f}}},
        })
        net["modes"] = [m for m in net["modes"] if m["id"] in ("BESS", "G1")]
        res = verify(net, sc.night_source, witness_limit=1)
        b, g = res.mode("BESS"), res.mode("G1")
        rows.append({
            "limit_pu": lim, "virtual_x_pu": vx, "settings": label, "incomer_isd_x": isd,
            "feeder_q_a1_isd_x": isd_f,
            "bess_verified": b.verified("strict"),
            "bess_failures": sum(b.design_failures.values()) + sum(b.mismatch_failures.values()),
            "bess_rules": b.failures_by_rule, "bess_min_3ph_msb_a": b.min_fault_a.get("MSB_A"),
            "bess_first_failure": b.witnesses[0]["message"] if b.witnesses else None,
            "g1_verified": g.verified("strict"),
        })
    (out / "sensitivity.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Protection sensitivity of the battery-only mode",
        "",
        ("Synthetic site. Each row re-checks mode `BESS` (and `G1`) with Faultline, PV on and off, "
        "strict policy. The BESS overload point moves with the limit and keeps 2 s. Settings: "
        "base (incomers 4 x Ir, Q_A1 5 x Ir), mid (2 x Ir, 4 x Ir), low-set fix (1.5 x Ir, "
        "4 x Ir)."),
        "",
        ("| BESS limit (pu) | PCS virtual X (pu) | Settings | BESS verified | Failures | "
        "Min 3ph at MSB_A (A) | G1 verified | First BESS counterexample |"),
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r['limit_pu']:g} | {r['virtual_x_pu']:g} | {r['settings']} | "
                     f"{'yes' if r['bess_verified'] else 'no'} | {r['bess_failures']} | "
                     f"{r['bess_min_3ph_msb_a']} | {'yes' if r['g1_verified'] else 'no'} | "
                     f"{r['bess_first_failure'] or '-'} |")
    n_ok = sum(r["bess_verified"] for r in rows)
    lines += ["", f"Battery-only mode verified in {n_ok} of {len(rows)} combinations.", ""]
    (out / "sensitivity.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
