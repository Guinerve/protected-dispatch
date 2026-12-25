"""Regenerate every README figure from real protected-dispatch runs.

Usage (from the repo root):

    uv run --group figures python scripts/make_figures.py
    uv run --group figures python scripts/make_figures.py --rerun           # run the pipeline first
    uv run --group figures python scripts/make_figures.py --png /some/dir   # also PNG previews

Each figure is written twice, as ``assets/<name>-light.svg`` and ``assets/<name>-dark.svg``,
for GitHub's light and dark themes. The README switches between them with ``<picture>`` and
``prefers-color-scheme``. Backgrounds are transparent. Text is drawn as paths, so every machine
renders the same glyphs (DejaVu Sans, bundled with matplotlib).

Sources of the numbers:

* ``fault-race-at-main-board`` and ``mode-verdict-matrix`` are computed here: the script builds
  the network from the drawing and the overlay, and runs Faultline on it. It stops if a verdict
  differs from the saved ``report.json``.
* ``hero-mode-timeline``, ``remediation-cost`` and ``pipeline-family`` read the saved pipeline
  output in ``results/expeditionary-compute-site/``. ``silent-mode-sensitivity`` reads
  ``sensitivity.json`` in the same directory.
* ``--rerun`` runs the whole pipeline and the sensitivity grid again (about 80 s), writes them to
  ``protected-dispatch-out/figures-rerun/`` (ignored by git), draws every figure from that output,
  and says whether the schedules and costs equal the saved ones. It does not change ``results/``.

Nothing is typed in by hand except axis limits, colours and wording. The script prints every
number it draws, so a reviewer can compare them with the README.

The palette and sizes follow the style guide shared by faultline, hushgrid, boardcheck and
protected-dispatch. The theme code is copied from faultline's ``scripts/make_figures.py``.
"""

from __future__ import annotations

import csv
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from faultline import network_from_dict, solve_fault
from faultline.devices import curve_for
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

from protected_dispatch.network import build_network
from protected_dispatch.overlay import without_source
from protected_dispatch.protection import verify
from protected_dispatch.scenario import load_scenario

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
SAVED = ROOT / "results" / "expeditionary-compute-site"
RERUN = ROOT / "protected-dispatch-out" / "figures-rerun"

# --------------------------------------------------------------------- style

WIDTH_IN = 8.8  # 880 px at 100 dpi, the width of a GitHub README column
BASE_PT = 10.5


@dataclass(frozen=True)
class Theme:
    name: str
    ink: str  # primary text and lines
    muted: str  # secondary text, axis labels
    faint: str  # grid lines, spines
    neutral: str  # neutral data (context)
    accent: str  # the repo accent (protected-dispatch: indigo)
    fail: str  # generic fail (Okabe-Ito vermillion)
    warn: str  # generic warn (Okabe-Ito orange)
    ok: str  # pass (Okabe-Ito bluish green)
    undecided: str  # grey for "cannot decide"
    # one colour per failing rule (Okabe-Ito), shared with the other three repos
    survival: str
    sensitivity: str
    selectivity: str
    cell_text: str  # text on status-coloured cells (always dark)
    # accents of the other three repos, for the family diagram only
    faultline: str
    hushgrid: str
    boardcheck: str


LIGHT = Theme(
    name="light", ink="#1F2328", muted="#59636E", faint="#D1D9E0", neutral="#8C959F",
    accent="#2A3F9D", fail="#D55E00", warn="#E69F00", ok="#009E73", undecided="#B7BDC5",
    survival="#D55E00", sensitivity="#E69F00", selectivity="#F0E442", cell_text="#111111",
    faultline="#0072B2", hushgrid="#CC79A7", boardcheck="#7B4FBF",
)
DARK = Theme(
    name="dark", ink="#E6EDF3", muted="#9198A1", faint="#3D444D", neutral="#8C959F",
    accent="#8C9EFF", fail="#D55E00", warn="#E69F00", ok="#009E73", undecided="#8C959F",
    survival="#D55E00", sensitivity="#E69F00", selectivity="#F0E442", cell_text="#111111",
    faultline="#56B4E9", hushgrid="#E7A6CC", boardcheck="#B79CF0",
)


def apply_theme(t: Theme) -> None:
    plt.rcdefaults()
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": BASE_PT,
        "axes.titlesize": BASE_PT + 1,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.labelsize": BASE_PT,
        "axes.labelcolor": t.muted,
        "axes.edgecolor": t.faint,
        "axes.linewidth": 0.8,
        "axes.facecolor": "none",
        "axes.grid": True,
        "axes.axisbelow": True,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "grid.color": t.faint,
        "grid.linewidth": 0.6,
        "grid.alpha": 0.8,
        "xtick.color": t.muted,
        "ytick.color": t.muted,
        "xtick.labelsize": BASE_PT - 1,
        "ytick.labelsize": BASE_PT - 1,
        "text.color": t.ink,
        "figure.facecolor": "none",
        "savefig.facecolor": "none",
        "savefig.transparent": True,
        "svg.fonttype": "path",
        "svg.hashsalt": "protected-dispatch",
        "legend.frameon": False,
        "hatch.linewidth": 1.4,
    })


PREVIEW_DIR: Path | None = None  # set by --png DIR, for checking the figures by eye


def save(fig, name: str, t: Theme) -> Path:
    ASSETS.mkdir(exist_ok=True)
    path = ASSETS / f"{name}-{t.name}.svg"
    fig.savefig(path, format="svg", metadata={"Date": None, "Creator": None})
    if PREVIEW_DIR is not None:
        PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
        bg = "#FFFFFF" if t.name == "light" else "#0D1117"
        fig.savefig(PREVIEW_DIR / f"{name}-{t.name}.png", dpi=100, facecolor=bg,
                    transparent=False)
    plt.close(fig)
    return path


def suptitle(fig, text: str, t: Theme) -> None:
    fig.suptitle(text, x=0.01, ha="left", fontsize=BASE_PT + 1, fontweight="bold", color=t.ink)


# ---------------------------------------------------------------------- data


def spans(flags) -> list[tuple[int, int]]:
    """Runs of true values as half-open index ranges."""
    out, start = [], None
    for i, f in enumerate([*flags, False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            out.append((start, i))
            start = None
    return out


@dataclass
class Saved:
    report: dict
    unc: list[dict]
    con: list[dict]
    sens: list[dict]


def load_saved(d: Path) -> Saved:
    def rows(name):
        with (d / name).open(newline="") as f:
            return list(csv.DictReader(f))

    return Saved(json.loads((d / "report.json").read_text()), rows("schedule.unconstrained.csv"),
                 rows("schedule.constrained.csv"), json.loads((d / "sensitivity.json").read_text()))


@dataclass
class ModePoint:
    id: str
    i_3ph: float  # lowest min-case current through the incomer, PV on or off
    i_ll: float
    verified: bool
    survival_applies: bool  # some source in the mode has an overload trip
    failures: dict[str, int]  # Faultline rule -> counterexamples, PV on and off together


@dataclass
class Race:
    modes: list[ModePoint]
    curve: object  # incomer Q_A
    overload_a: list[tuple[float, float]]  # BESS overload curve in amps on the 415 V side
    limit_a: float
    survival_s: float
    q_at_limit: tuple[float, float]
    q_nominal_s: float
    pickup_a: float  # nominal short-time pickup
    sure_pickup_a: float  # upper tolerance edge
    clear_fast: tuple[float, float]  # Q_A interval above the pickup
    ir_a: float
    isd_x: float


def protection_data(report: dict) -> Race:
    sc = load_scenario(ROOT / "scenario")
    network = build_network(sc.drawing, sc.overlay, sc.name).network
    res = verify(network, sc.night_source)
    if res.verified("strict") != report["verified_modes"]:
        raise SystemExit("Faultline's verdicts differ from the saved report.json; use --rerun")
    nets = [network_from_dict(network),
            network_from_dict(without_source(network, sc.night_source, "night"))]
    net = nets[0]
    bess = net.source("BESS")
    modes = []
    for m in res.modes:
        def lowest(ft, mid=m.id):
            return min(solve_fault(n, mid, "min", sc.board_bus, ft).fault_current_a for n in nets)

        rules = {r: 0 for r in ("source_survival", "sensitivity", "selectivity")}
        for rep in res.variants.values():
            for c in rep.counterexamples:
                if c.mode == m.id:
                    rules[c.rule] += 1
        applies = any(getattr(net.source(s), "overload_trip", None) for s in m.sources)
        modes.append(ModePoint(m.id, lowest("3ph"), lowest("LL"), m.verified("strict"), applies,
                               rules))
    dev = net.device("Q_A")
    s, tol = dev.settings["normal"], dev.tolerances
    curve = curve_for(dev, "normal")
    rated = bess.rated_current_a(0.415)
    limit = next(m.i_3ph for m in modes if m.id == "BESS")
    q = curve.interval(limit)
    pickup = s.isd_x * s.ir_a
    sure = pickup * (1 + tol.sd_pickup)
    top = curve.interval(max(m.i_3ph for m in modes))
    return Race(modes, curve, [(p * rated, sec) for p, sec in bess.overload_trip.points], limit,
                bess.overload_trip.points[-1][1], (q.t_min, q.t_max),
                s.tr_s * 36 / (limit / s.ir_a) ** 2, pickup, sure, (top.t_min, top.t_max), s.ir_a,
                s.isd_x)


# ------------------------------------------------------------------- figures


def mode_label(mid: str) -> str:
    return {"BESS": "BESS (battery only)", "G1": "G1 (one generator)"}.get(mid, mid)


def fig_hero(d: Saved, t: Theme):
    """96 h of operating modes: every mode allowed against verified modes only."""
    n = len(d.unc)
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 4.9), layout="constrained")
    ax.grid(False)
    silent = spans([r["silent_window"] == "1" for r in d.unc])
    elevated = spans([r["threat"] == "elevated" for r in d.unc])
    states = [(a, b, "silent", 0.45, t.ink) for a, b in silent]
    states += [(a, b, "elevated", 0.18, t.ink) for a, b in elevated]
    ax.add_patch(Rectangle((0, 3.12), n, 0.42, facecolor="none", edgecolor=t.faint, lw=0.8))
    ax.text(0, 3.63, "Threat state over time", fontweight="bold", va="bottom",
            fontsize=BASE_PT + 0.5)
    for a, b, word, alpha, colour in states:
        ax.add_patch(Rectangle((a, 3.12), b - a, 0.42, facecolor=t.neutral, alpha=alpha, lw=0))
        ax.text((a + b) / 2, 3.33, f"{word}\n{b - a} h", ha="center", va="center",
                fontsize=BASE_PT - 2, color=colour, linespacing=1.15)
        for y in (0.28, 1.72):  # carry each state down to the two schedules
            ax.add_patch(Rectangle((a, y - 0.06), b - a, 0.84, facecolor=t.neutral, alpha=alpha,
                                   lw=0, zorder=0))

    h = 0.72
    lanes = [(1.72, d.unc, "All modes allowed", d.report["unconstrained"]["metrics"]),
             (0.28, d.con, "Verified modes only", d.report["constrained"]["metrics"])]
    for y, rows, name, m in lanes:
        bad = [r["mode_verified_base"] == "0" for r in rows]
        breach = [r["silent_window"] == "1" and r["mode"] != "BESS" for r in rows]
        for a, b in spans([not x for x in bad]):
            ax.add_patch(Rectangle((a, y), b - a, h, facecolor=t.ok, alpha=0.6, lw=0))
        for a, b in spans(bad):
            ax.add_patch(Rectangle((a, y), b - a, h, facecolor=t.fail, lw=0))
        for a, b in spans(breach):
            ax.add_patch(Rectangle((a, y), b - a, h, facecolor="none", edgecolor=t.ink,
                                   hatch="///", lw=0))
        nb, ns = sum(bad), sum(breach)
        ax.text(0, y + h + 0.09, name, fontweight="bold", va="bottom", fontsize=BASE_PT + 0.5)
        txt = (f"{nb} of {n} h unverified, {m['fuel_l']:,.0f} L" if nb else
               f"0 h unverified, {m['fuel_l']:,.0f} L, silence broken for {ns} h")
        ax.text(n, y + h + 0.09, txt, ha="right", va="bottom", fontsize=BASE_PT - 0.5,
                color=t.ink)
    ax.set_xlim(0, n)
    ax.set_ylim(0.1, 3.95)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(12))
    ax.set_xlabel("Time (h from 00:00 on day 1, 1 h steps)")
    # key, drawn with the same patches
    key = [({"facecolor": t.fail, "lw": 0}, "battery only, unverified"),
           ({"facecolor": t.ok, "alpha": 0.6, "lw": 0}, "generators on, verified"),
           ({"facecolor": "none", "edgecolor": t.ink, "hatch": "///", "lw": 0},
            "a generator breaks a silent window")]
    kx = fig.add_axes([0.01, 0.0, 0.98, 0.05])
    kx.set_in_layout(False)
    kx.set_xlim(0, 100)
    kx.set_ylim(0, 1)
    kx.axis("off")
    for x, (style, label) in zip((1, 34, 65), key, strict=True):
        kx.add_patch(Rectangle((x, 0.2), 3.2, 0.6, **style))
        kx.text(x + 4.2, 0.5, label, va="center", fontsize=BASE_PT - 1.5, color=t.ink)
    fig.get_layout_engine().set(rect=(0, 0.06, 1, 0.94))
    nb = sum(r["mode_verified_base"] == "0" for r in d.unc)
    suptitle(fig, f"Left free, the dispatcher spends {nb} of {n} h in a mode that fails its "
                  "protection check", t)
    return fig


def fig_race(r: Race, t: Theme):
    """Incomer trip band against the BESS shutdown, over the fault current of each mode."""
    fig = plt.figure(figsize=(WIDTH_IN, 5.4), layout="constrained")
    gs = fig.add_gridspec(2, 1, height_ratios=[1.35, 1])
    a1 = fig.add_subplot(gs[0])
    a2 = fig.add_subplot(gs[1], sharex=a1)
    x_lo, x_hi, y_lo, y_hi = 1800.0, 16000.0, 0.1, 2000.0

    i = np.geomspace(x_lo, x_hi, 600)
    iv = [r.curve.interval(x) for x in i]
    lo = np.clip([v.t_min for v in iv], y_lo, y_hi)
    hi = np.clip([v.t_max for v in iv], y_lo, y_hi)
    a1.fill_between(i, lo, hi, color=t.ink, alpha=0.16, lw=0)
    a1.plot(i, lo, color=t.ink, lw=1.1)
    a1.plot(i, hi, color=t.ink, lw=1.1)
    a1.text(6300, 1.2, f"incomer Q_A trips in {r.clear_fast[0]:.2f} to {r.clear_fast[1]:.2f} s\n"
            f"above {r.sure_pickup_a:,.0f} A", fontsize=BASE_PT - 1, va="bottom")
    a1.text(2700, 500, "incomer Q_A,\nfastest and slowest trip", fontsize=BASE_PT - 1, va="center")
    xs = [p[0] for p in r.overload_a]
    ys = [p[1] for p in r.overload_a]
    a1.plot(xs, ys, color=t.accent, lw=2.6)
    a1.plot([r.limit_a] * 2, [r.survival_s, y_lo], color=t.accent, lw=1.8, ls=(0, (1, 1.6)))
    a1.add_patch(Rectangle((r.limit_a / 1.02, r.survival_s), r.limit_a * 0.04,
                           r.q_at_limit[0] - r.survival_s, facecolor=t.fail,
                           alpha=0.45 if t.name == "light" else 0.65, lw=0, zorder=4))
    a1.plot([r.limit_a], [r.survival_s], "o", color=t.accent, ms=8, zorder=6)
    a1.annotate(f"battery quits\nafter {r.survival_s:g} s, incomer\nneeds "
                f"{r.q_at_limit[0]:.0f} to {r.q_at_limit[1]:.0f} s",
                (r.limit_a * 1.02, 6), xytext=(2850, 6), fontsize=BASE_PT - 0.5,
                fontweight="bold", va="center",
                arrowprops={"arrowstyle": "-", "color": t.ink, "lw": 0.8})
    a1.text(1840, 1.2, "battery\noverload\ncurve", color=t.accent, fontsize=BASE_PT - 1,
            fontweight="bold", va="center")
    a1.set_xscale("log")
    a1.set_yscale("log")
    a1.set_ylim(y_lo, y_hi)
    a1.set_ylabel("Time (s, log scale)")
    a1.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _p: f"{v:g}"))
    a1.tick_params(labelbottom=False)
    a1.minorticks_off()

    order = sorted(r.modes, key=lambda m: m.i_3ph)
    for k, m in enumerate(order):
        y = len(order) - 1 - k
        c = t.ink if m.verified else t.fail
        a2.plot([m.i_ll, m.i_3ph], [y, y], color=c, lw=1.4, alpha=0.7)
        a2.plot([m.i_ll], [y], "o", ms=6, mfc=t.fail if m.i_ll < r.sure_pickup_a else "none",
                mec=c, mew=1.3)
        a2.plot([m.i_3ph], [y], "D", ms=6, color=c)
        a2.text(m.i_3ph * 1.035, y, f"{m.i_3ph:,.0f} A", va="center", fontsize=BASE_PT - 2)
    a2.axvline(r.sure_pickup_a, color=t.muted, lw=1.1, ls=(0, (4, 3)))
    a1.axvline(r.sure_pickup_a, color=t.muted, lw=1.1, ls=(0, (4, 3)))
    a2.text(r.sure_pickup_a / 1.02, 0.0, f"sure pickup\n{r.sure_pickup_a:,.0f} A", ha="right",
            va="center", fontsize=BASE_PT - 2, color=t.muted)
    a2.text(1840, 0.0, "circle: line to line\ndiamond: three phase", va="center",
            fontsize=BASE_PT - 2, color=t.muted)
    a2.set_yticks(range(len(order)), [mode_label(m.id) for m in order[::-1]])
    for lab, m in zip(a2.get_yticklabels(), order[::-1], strict=True):
        lab.set_color(t.ink)
        lab.set_fontweight("normal" if m.verified else "bold")
    a2.set_ylim(-0.7, len(order) - 0.4)
    a2.set_xlim(x_lo, x_hi)
    a2.set_xticks([2000, 3000, 4000, 6000, 8000, 10000, 15000])
    a2.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _p: f"{v:,.0f}"))
    a2.minorticks_off()
    a2.set_xlabel("Lowest fault current at main board MSB_A (A RMS, 415 V side, log scale)")
    suptitle(fig, "On battery alone, the source quits long before the incomer trips", t)
    return fig


def fig_matrix(r: Race, d: Saved, t: Theme):
    """Seven modes by rule, with the verdict and the hours the free dispatcher uses each mode."""
    hours = d.report["unconstrained"]["mode_hours"]
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 4.4), layout="constrained")
    names = ["survival", "sensitivity", "selectivity"]
    heads = ["survival\nsource outlasts fault", "sensitivity\nsure trip within 5 s",
             "selectivity\nnearest device first", "verified?\npasses all three",
             "hours used\nall modes allowed"]
    keys = ["source_survival", "sensitivity", "selectivity"]
    colour = dict(zip(keys, (t.survival, t.sensitivity, t.selectivity), strict=True))
    rows = r.modes
    nr = len(rows)

    def cell(x, y, face, main, sub=None, text=t.cell_text, bold=True):
        ax.add_patch(Rectangle((x + 0.02, y + 0.05), 0.96, 0.9, facecolor=face or "none",
                               edgecolor="none" if face else t.faint, lw=1))
        ax.text(x + 0.5, y + (0.65 if sub else 0.5), main, ha="center", va="center", color=text,
                fontsize=BASE_PT - 1.5, fontweight="bold" if bold else "normal")
        if sub:
            ax.text(x + 0.5, y + 0.28, sub, ha="center", va="center", color=text,
                    fontsize=BASE_PT - 2.5)

    for k, m in enumerate(rows):
        y = nr - 1 - k
        for c, rule in enumerate(keys):
            nf = m.failures[rule]
            if rule == "source_survival" and not m.survival_applies:
                cell(c, y, None, "not applicable", text=t.muted, bold=False)
            elif nf:
                cell(c, y, colour[rule], names[c], f"{nf} failures")
            else:
                cell(c, y, t.ok, "pass")
        cell(3, y, t.ok if m.verified else t.fail, "yes" if m.verified else "no")
        hrs = hours.get(m.id, 0)
        cell(4, y, None, f"{hrs:.0f} h", text=t.ink if hrs else t.muted, bold=hrs > 0)
    ax.set_xlim(0, 5)
    ax.set_ylim(0, nr)
    ax.set_xticks(np.arange(5) + 0.5, heads)
    ax.set_yticks(np.arange(nr) + 0.5, [mode_label(m.id) for m in rows][::-1])
    ax.xaxis.tick_top()
    ax.tick_params(length=0, colors=t.ink, labelsize=BASE_PT - 1)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    n_ok = sum(m.verified for m in rows)
    suptitle(fig, f"{n_ok} of {nr} modes pass every check. The silent mode has the most failures",
             t)
    return fig


FIX_ROWS = [  # (fix id, policy, label, status, status text)
    ("low-set-one-group", "strict", "Lower short-time pickups\n(incomers 4 to 1.5 x Ir)", "ok",
     "works, motors\nto {kw:.0f} kW"),
    ("pcs-2pu-mid-set", "strict", "2 pu inverter and\nincomers at 2 x Ir", "ok",
     "works, motors\nto {kw:.0f} kW"),
    ("island-group", "intended", "Second setting group,\nchange interlocked", "warn",
     "works only\nwith interlock"),
    ("island-group", "strict", "Second setting group,\nchange can lag", "fail", "fails"),
    ("pcs-2pu", "strict", "2 pu inverter,\nsettings unchanged", "fail", "fails"),
    ("type-b-mcbs", "strict", "Type B MCBs on\nfinal circuits", "fail", "fails"),
]
COSTS = [("fuel_l", "Extra fuel (L)"), ("exposure", "Exposure (index)"),
         ("silent_violation_h", "Silence broken (h)")]


def fix_costs(d: Saved) -> list[tuple]:
    fixes = {f["id"]: f for f in d.report["remediation"]}
    pickup = d.report["load_pickup"]["designs"]
    out = []
    for fid, pol, label, status, words in FIX_ROWS:
        e = fixes[fid]["by_policy"][pol]
        kw = pickup[fid]["largest_motor_kw"]
        works = "BESS" in e["verified"]
        assert works == (status != "fail"), f"{fid} {pol}: wording does not match the result"
        out.append((fid, pol, label, status, words.format(kw=kw),
                    [e["deltas"][k]["delta"] for k, _ in COSTS]))
    return out


def fig_remediation(d: Saved, t: Theme):
    rows = fix_costs(d)
    base = [d.report["comparison"][k]["delta"] for k, _ in COSTS]
    base_kw = d.report["load_pickup"]["designs"]["base design"]["largest_motor_kw"]
    nr = len(rows)
    fig, axes = plt.subplots(1, 4, figsize=(WIDTH_IN, 4.7), layout="constrained", sharey=True,
                             gridspec_kw={"width_ratios": [1, 1, 1, 0.85]})
    for j, (ax, (_, name)) in enumerate(zip(axes[:3], COSTS, strict=True)):
        for k, row in enumerate(rows):
            y = nr - 1 - k
            v = row[5][j]
            ax.plot([base[j]] * 2, [y - 0.36, y + 0.36], color=t.ink, lw=1.6, zorder=4)
            if v > 1e-6:
                ax.barh(y, v, height=0.5, color=t.neutral, alpha=0.75)
                ax.text(v * 0.5, y, f"{v:,.0f}", ha="center", va="center", color=t.cell_text,
                        fontsize=BASE_PT - 1.5)
            else:
                ax.annotate("", (base[j] * 0.17, y), (base[j] * 0.98, y),
                            arrowprops={"arrowstyle": "-|>", "color": t.accent, "lw": 1.6})
                ax.text(base[j] * 0.02, y, "0", ha="left", va="center", color=t.accent,
                        fontweight="bold", fontsize=BASE_PT + 1)
        ax.set_xlim(0, base[j] * 1.12)
        ax.set_xlabel(name)
        ax.grid(axis="y", visible=False)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(3, integer=True))
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _p: f"{v:,.0f}"))
        ax.tick_params(axis="y", length=0)
    axes[0].set_yticks(range(nr), [r[2] for r in rows][::-1])
    axes[0].tick_params(axis="y", labelcolor=t.ink)
    av = axes[3]
    av.set_xlim(0, 1)
    av.grid(False)
    av.set_xticks([])
    av.tick_params(axis="y", length=0)
    for s in av.spines.values():
        s.set_visible(False)
    face = {"ok": t.ok, "warn": t.warn, "fail": t.fail}
    for k, row in enumerate(rows):
        y = nr - 1 - k
        av.add_patch(Rectangle((0.02, y - 0.36), 0.96, 0.72, facecolor=face[row[3]], lw=0))
        av.text(0.5, y, row[4], ha="center", va="center", color=t.cell_text,
                fontsize=BASE_PT - 1.5, fontweight="bold")
    axes[0].set_ylim(-0.6, nr - 0.4)
    suptitle(fig, "Lower pickups remove the whole cost. A bigger inverter alone removes none\n", t)
    fig.text(0.01, 0.925, "Cost of allowing verified modes only, over 96 h. Vertical line: base "
             "design. kW: largest motor that can start directly (base design "
             f"{base_kw:.0f} kW).",
             fontsize=BASE_PT - 2, color=t.muted, va="center")
    return fig


def fig_family(d: Saved, r: Race, t: Theme):
    """Which repository does which step, with counts from the run."""
    rep = d.report
    faults = sum(v["faults_solved"] for v in rep["protection"]["variants"].values())
    checks = sum(v["rule_checks"] for v in rep["protection"]["variants"].values())
    n_modes, n_ok = len(rep["protection"]["modes"]), len(rep["verified_modes"])
    n = len(d.unc)
    hrs = rep["unconstrained_in_unverified_modes"]["hours"]
    fixes = rep["remediation"]
    n_fix = sum("BESS" in f["by_policy"]["strict"]["verified"] for f in fixes)
    c = rep["comparison"]
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 3.9), layout="constrained")
    ax.set_xlim(0, 3)
    ax.set_ylim(0.04, 2.2)
    ax.axis("off")
    boxes = [
        ("1  Read the drawing", "boardcheck", t.boardcheck,
         "DXF single line diagram to a\nnetwork file, plus a draft\nheat record for the main board",
         (0, 1)),
        ("2  Check every mode", "faultline", t.faultline,
         f"{n_modes} modes, {faults} faults,\n{checks:,} rule checks:\n{n_ok} modes verified",
         (1, 1)),
        ("3  Dispatch twice", "hushgrid", t.hushgrid,
         f"{n} h with all modes, then\n{n} h with the {n_ok} verified\nmodes only", (2, 1)),
        ("4  Compare", "protected-dispatch", t.accent,
         (f"{hrs:.0f} h in an unverified mode;\navoiding it costs "
          f"{c['fuel_l']['delta']:,.0f} L and\n{c['silent_violation_h']['delta']:.0f} h of "
          "broken silence"), (2, 0)),
        ("5  Try design fixes", "protected-dispatch", t.accent,
         (f"{len(fixes)} candidates, each checked\nand dispatched again: {n_fix} make\n"
          "the silent mode pass"), (1, 0)),
        ("6  Report", "protected-dispatch", t.accent,
         "Markdown, JSON and CSV:\nverdicts, schedules, costs\nand every counterexample", (0, 0)),
    ]
    w, h = 0.9, 0.82
    pos = {}
    for k, (head, repo, colour, body, (cx, cy)) in enumerate(boxes):
        x0, y0 = cx + (1 - w) / 2, cy + (1 - h) / 2
        ax.add_patch(FancyBboxPatch((x0, y0), w, h, boxstyle="round,pad=0,rounding_size=0.04",
                                    facecolor=colour, alpha=0.12, edgecolor="none"))
        ax.add_patch(FancyBboxPatch((x0, y0), w, h, boxstyle="round,pad=0,rounding_size=0.04",
                                    facecolor="none", edgecolor=colour, lw=1.4))
        ax.add_patch(Rectangle((x0 + 0.04, y0 + h - 0.15), 0.03, 0.075, facecolor=colour, lw=0))
        ax.text(x0 + 0.09, y0 + h - 0.115, repo, color=t.ink, fontsize=BASE_PT - 1.5,
                va="center")
        ax.text(x0 + 0.04, y0 + h - 0.23, head, fontweight="bold", fontsize=BASE_PT + 0.5, va="top")
        ax.text(x0 + 0.04, y0 + h - 0.41, body, color=t.muted, fontsize=BASE_PT - 1.5, va="top",
                linespacing=1.35)
        pos[k] = (cx + 0.5, cy + 0.5, x0, y0)

    def arrow(p, q, colour=t.muted, ls="-"):
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=12, color=colour,
                                     lw=1.2, ls=ls, shrinkA=2, shrinkB=2))

    for a, b in [(0, 1), (1, 2)]:
        arrow((pos[a][2] + w, pos[a][1]), (pos[b][2], pos[b][1]))
    arrow((pos[2][0], pos[2][3]), (pos[3][0], pos[3][3] + h))
    for a, b in [(3, 4), (4, 5)]:
        arrow((pos[a][2], pos[a][1]), (pos[b][2] + w, pos[b][1]))
    arrow((pos[4][0], pos[4][3] + h), (pos[1][0], pos[1][3]), t.accent, (0, (3, 2)))
    ax.text(pos[4][0] + 0.04, 1.0, "each fix", va="center", fontsize=BASE_PT - 2, color=t.accent)
    ax.text(0.05, 2.19, "Four repositories, one pipeline: which one does each step",
            fontweight="bold", fontsize=BASE_PT + 1, va="top")
    counts = {"faults": faults, "checks": checks, "modes": n_modes, "verified": n_ok,
              "unverified_h": hrs, "fixes": len(fixes), "fixes that verify BESS": n_fix}
    return fig, counts


SETTING_TITLES = {"base": "Base settings", "mid": "Moderate settings",
                  "low-set fix": "Low settings (the fix)"}


def fig_sensitivity(rows: list[dict], t: Theme):
    limits = sorted({r["limit_pu"] for r in rows})
    xs = sorted({r["virtual_x_pu"] for r in rows})
    settings = list(dict.fromkeys(r["settings"] for r in rows))
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH_IN, 3.7), layout="constrained", sharey=True)
    for ax, s in zip(axes, settings, strict=True):
        sub = [r for r in rows if r["settings"] == s]
        for r in sub:
            x, y = limits.index(r["limit_pu"]), xs.index(r["virtual_x_pu"])
            good = r["bess_verified"]
            ax.add_patch(Rectangle((x + 0.03, y + 0.04), 0.94, 0.92, lw=0,
                                   facecolor=t.ok if good else t.fail))
            ax.text(x + 0.5, y + 0.5, "pass" if good else f"{r['bess_failures']}\nfail",
                    ha="center", va="center", color=t.cell_text, fontsize=BASE_PT - 1.5)
        n_ok = sum(r["bess_verified"] for r in sub)
        ax.set_title(f"{SETTING_TITLES[s]}: {n_ok} of {len(sub)}\nincomers "
                     f"{sub[0]['incomer_isd_x']:g} x Ir, feeder {sub[0]['feeder_q_a1_isd_x']:g} "
                     "x Ir", fontsize=BASE_PT - 1, color=t.ink)
        ax.set_xlim(0, len(limits))
        ax.set_ylim(0, len(xs))
        ax.set_xticks(np.arange(len(limits)) + 0.5, [f"{v:g}" for v in limits])
        ax.set_yticks(np.arange(len(xs)) + 0.5, [f"{v:g}" for v in xs])
        ax.tick_params(length=0)
        ax.grid(False)
        for sp in ax.spines.values():
            sp.set_visible(False)
    axes[0].set_ylabel("Inverter virtual reactance (pu)")
    axes[1].set_xlabel("Battery inverter current limit (pu)")
    n_ok = sum(r["bess_verified"] for r in rows)
    suptitle(fig, f"The silent mode passes in {n_ok} of {len(rows)} combinations, and in none "
                  "with base settings", t)
    return fig


# ---------------------------------------------------------------------- main


def rerun() -> None:
    cmd = [sys.executable, "-m", "protected_dispatch.cli", "run", "scenario", "--no-plots",
           "--out", str(RERUN)]
    subprocess.run(cmd, check=True, cwd=ROOT)
    subprocess.run([sys.executable, "scripts/sensitivity.py", "scenario", str(RERUN)], check=True,
                   cwd=ROOT, stdout=subprocess.DEVNULL)
    a, b = load_saved(SAVED), load_saved(RERUN)
    same = {"schedules": a.unc == b.unc and a.con == b.con, "sensitivity grid": a.sens == b.sens,
            "protection verdicts": a.report["protection"] == b.report["protection"],
            "comparison": a.report["comparison"] == b.report["comparison"],
            "fix costs": fix_costs(a) == fix_costs(b)}
    for k, v in same.items():
        print(f"rerun against saved results, {k}: {'identical' if v else 'DIFFERENT'}")


def main(argv: list[str]) -> int:
    global PREVIEW_DIR
    args = list(argv)
    source = SAVED
    if "--rerun" in args:
        args.remove("--rerun")
        rerun()
        source = RERUN
    if len(args) == 2 and args[0] == "--png":
        PREVIEW_DIR = Path(args[1])
    elif args:
        print(__doc__)
        return 2
    d = load_saved(source)
    r = protection_data(d.report)

    written, counts = [], {}
    for t in (LIGHT, DARK):
        apply_theme(t)
        written.append(save(fig_hero(d, t), "hero-mode-timeline", t))
        written.append(save(fig_race(r, t), "fault-race-at-main-board", t))
        written.append(save(fig_matrix(r, d, t), "mode-verdict-matrix", t))
        written.append(save(fig_remediation(d, t), "remediation-cost", t))
        fig, counts = fig_family(d, r, t)
        written.append(save(fig, "pipeline-family", t))
        written.append(save(fig_sensitivity(d.sens, t), "silent-mode-sensitivity", t))

    print(f"Saved numbers read from {source.relative_to(ROOT)}")
    print("Hero:")
    for name, rows, key in (("all modes", d.unc, "unconstrained"),
                            ("verified only", d.con, "constrained")):
        bad = [x["mode_verified_base"] == "0" for x in rows]
        sil = [x["silent_window"] == "1" for x in rows]
        ele = [x["threat"] == "elevated" for x in rows]
        m = d.report[key]["metrics"]
        print(f"  {name}: {len(rows)} h, unverified {sum(bad)} h at {spans(bad)}; in silent windows "
              f"{sum(a and b for a, b in zip(bad, sil, strict=True))} of {sum(sil)}, in elevated "
              f"threat {sum(a and b for a, b in zip(bad, ele, strict=True))} of {sum(ele)}; fuel "
              f"{m['fuel_l']:,.0f} L, exposure {m['exposure']:,.0f}, silent {m['silent_h']:.0f} h, "
              f"breach {m['silent_violation_h']:.0f} h")
    print(f"  silent windows {spans([x['silent_window'] == '1' for x in d.unc])}, elevated "
          f"{spans([x['threat'] == 'elevated' for x in d.unc])}")
    print("Fault race at MSB_A (lowest min-case current, PV on or off):")
    for m in r.modes:
        print(f"  {m.id:14s} 3ph {m.i_3ph:8,.0f} A, LL {m.i_ll:8,.0f} A, verified {m.verified}, "
              f"failures {m.failures}, survival rule applies {m.survival_applies}")
    print("  BESS overload curve on the 415 V side: "
          + ", ".join(f"{a:,.0f} A for {s:g} s" for a, s in r.overload_a))
    print(f"  Q_A at {r.limit_a:,.0f} A: {r.q_at_limit[0]:.1f} to {r.q_at_limit[1]:.1f} s, nominal "
          f"{r.q_nominal_s:.1f} s; BESS shuts down after {r.survival_s:g} s")
    print(f"  Q_A short-time pickup {r.isd_x:g} x {r.ir_a:g} = {r.pickup_a:,.0f} A nominal, "
          f"{r.sure_pickup_a:,.0f} A sure; above it {r.clear_fast[0]:.2f} to {r.clear_fast[1]:.2f} s")
    print(f"Hours per mode, all modes allowed: {d.report['unconstrained']['mode_hours']}")
    print("Remediation (extra fuel L, extra exposure, breach h):")
    print("  base design: " + ", ".join(f"{d.report['comparison'][k]['delta']:,.1f}"
                                        for k, _ in COSTS))
    for fid, pol, _, _, words, v in fix_costs(d):
        print(f"  {fid} ({pol}): " + ", ".join(f"{x:,.1f}" for x in v)
              + f"; {' '.join(words.split())}")
    print(f"Pipeline counts: {counts}")
    print("Sensitivity (settings, limit pu, virtual X pu, verified, failures):")
    for x in d.sens:
        print(f"  {x['settings']:12s} {x['limit_pu']:g} {x['virtual_x_pu']:g} "
              f"{x['bess_verified']} {x['bess_failures']}")
    print(f"  verified in {sum(x['bess_verified'] for x in d.sens)} of {len(d.sens)}")
    for p in written:
        print(f"wrote {p.relative_to(ROOT)} ({p.stat().st_size / 1024:.0f} KiB)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
