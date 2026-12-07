"""Command line: ``protected-dispatch run scenario/`` and ``protected-dispatch make-drawing``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .drawing import make_site_dxf


def _cmd_run(args: argparse.Namespace) -> int:
    from .mapping import MappingError
    from .pipeline import run_pipeline
    from .report import write_outputs
    from .scenario import load_scenario

    sc = load_scenario(args.scenario)
    if args.horizon is not None:
        sc.horizon_h = args.horizon
    if args.no_tradeoff:
        sc.tradeoff_lambdas = []
    try:
        res = run_pipeline(sc, with_fixes=not args.no_fixes)
    except MappingError as exc:
        print(f"mode mapping error: {exc}", file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else Path("protected-dispatch-out") / sc.name
    files = write_outputs(res, out, plots=not args.no_plots)
    for f in files:
        print(f"wrote {f}")
    return 0 if res.claim["held"] else 1


def _cmd_naval(args: argparse.Namespace) -> int:
    from .naval import naval_study, write_naval

    res = naval_study(args.scenario)
    out = Path(args.out) if args.out else Path("protected-dispatch-out") / "naval"
    for f in write_naval(res, out):
        print(f"wrote {f}")
    for c in res["choices"]:
        v = c["constrained"]
        print(f"lambda {c['lambda']:g}: cost-only tau {c['unconstrained']['tau_s']:g} s "
              f"(verified: {c['unconstrained']['verified']}); verified tau "
              f"{'none' if v is None else v['tau_s']}; cost of constraint "
              f"{c['cost_of_constraint']}")
    return 0


def _cmd_drawing(args: argparse.Namespace) -> int:
    print(f"wrote {make_site_dxf(args.out)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="protected-dispatch",
        description="Join boardcheck, Faultline and hushgrid: verify every operating mode and "
                    "limit the dispatcher to verified modes.")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the whole pipeline on a scenario directory")
    r.add_argument("scenario", help="scenario directory (with scenario.yaml) or file")
    r.add_argument("--out", help="output directory (default protected-dispatch-out/<name>)")
    r.add_argument("--horizon", type=float, help="override the dispatch horizon in hours")
    r.add_argument("--no-fixes", action="store_true", help="skip the remediation loop")
    r.add_argument("--no-tradeoff", action="store_true", help="skip the lambda sweep")
    r.add_argument("--no-plots", action="store_true", help="do not draw figures")
    r.set_defaults(func=_cmd_run)
    n = sub.add_parser("naval", help="optional naval variant: magazine time constant check")
    n.add_argument("scenario", help="naval scenario directory (with scenario.yaml)")
    n.add_argument("--out", help="output directory (default protected-dispatch-out/naval)")
    n.set_defaults(func=_cmd_naval)
    d = sub.add_parser("make-drawing", help="write the synthetic site SLD as DXF")
    d.add_argument("out", help="output .dxf path")
    d.set_defaults(func=_cmd_drawing)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
