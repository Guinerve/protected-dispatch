"""Figures (optional extra ``plot``): a mode timeline and the fuel/exposure trade-off."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .dispatching import DispatchRun


def _mpl():
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        return plt
    except ImportError:  # pragma: no cover - depends on the optional extra
        return None


def plot_timeline(r, path: Path) -> Path | None:
    plt = _mpl()
    if plt is None:
        return None
    from matplotlib.patches import Patch

    runs = [("unconstrained", r.unconstrained, r.verified)]
    if isinstance(r.constrained, DispatchRun):
        runs.append(("constrained, base design", r.constrained, r.verified))
    pol = r.scenario.policy
    if r.best is not None and isinstance(r.best.by_policy[pol]["run"], DispatchRun):
        runs.append((f"constrained, fix {r.best.fix.id}", r.best.by_policy[pol]["run"],
                     r.best.by_policy[pol]["verified"]))
    modes = [m.id for m in r.site.modes]
    # no red in the mode palette: red marks unverified intervals
    palette = ["#4c72b0", "#55a868", "#8172b2", "#64b5cd", "#ccb974", "#8c8c8c", "#dd8452",
               "#937860", "#2f4f4f", "#b0c4de"]
    colour = {m: palette[i % len(palette)] for i, m in enumerate(modes)}
    s0 = r.unconstrained.schedule
    n, dt = s0.n, s0.dt_h
    silent = np.asarray(s0.silent, bool)
    fig, ax = plt.subplots(figsize=(12, 1.6 + 0.8 * len(runs)))
    for t in np.flatnonzero(silent):
        ax.axvspan(t * dt, (t + 1) * dt, color="0.85", zorder=0)
    for row, (label, run, verified) in enumerate(runs):
        y = len(runs) - 1 - row
        for t, m in enumerate(run.schedule.modes):
            bad = m not in verified
            ax.broken_barh([(t * dt, dt)], (y - 0.35, 0.7), facecolors=colour.get(m, "k"),
                           edgecolor="red" if bad else "none", hatch="///" if bad else None,
                           linewidth=1.2 if bad else 0)
    ax.set_yticks(range(len(runs)))
    ax.set_yticklabels([lab for lab, _, _ in reversed(runs)])
    ax.set_xlim(0, n * dt)
    ax.set_xlabel("hour")
    used = sorted({m for _, run, _ in runs for m in run.schedule.modes}, key=modes.index)
    handles = [Patch(facecolor=colour[m], label=m) for m in used]
    handles += [Patch(facecolor="white", edgecolor="red", hatch="///",
                      label="mode not verified (in that design)"),
                Patch(facecolor="0.85", label="silent window required")]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.28),
              ncol=min(len(handles), 6), fontsize=8, frameon=False)
    ax.set_title("Operating mode per hour (synthetic site)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def plot_tradeoff(r, path: Path) -> Path | None:
    plt = _mpl()
    if plt is None:
        return None
    pts = [t for t in r.tradeoff if "error" not in t]
    fig, ax = plt.subplots(figsize=(7, 5))
    if pts:
        styles = [{"marker": "o", "ms": 11, "mfc": "none", "ls": "--", "lw": 2.5},
                  {"marker": "s", "ms": 6, "ls": "-", "lw": 1.5},
                  {"marker": "^", "ms": 6, "ls": "-", "lw": 1}]
        for i, design in enumerate(dict.fromkeys(t["design"] for t in pts)):
            ds = sorted((t for t in pts if t["design"] == design), key=lambda t: t["lambda"])
            same = all(t.get("same_as_unconstrained") for t in ds)
            label = design + (" (same as unconstrained)" if same else "")
            ax.plot([t["fuel_l"] for t in ds], [t["exposure"] for t in ds],
                    label=label, color=f"C{i}", **styles[i % len(styles)])
            for t in ds:
                ax.annotate(f"{t['lambda']:g}", (t["fuel_l"], t["exposure"]), fontsize=7,
                            xytext=(3, 3), textcoords="offset points")
        ax.set_title("Fuel against exposure index; labels are lambda")
    else:
        runs = [("unconstrained", r.unconstrained)]
        if isinstance(r.constrained, DispatchRun):
            runs.append(("constrained, base design", r.constrained))
        pol = r.scenario.policy
        if r.best is not None and isinstance(r.best.by_policy[pol]["run"], DispatchRun):
            runs.append((f"constrained, fix {r.best.fix.id}", r.best.by_policy[pol]["run"]))
        for i, (lab, run) in enumerate(runs):
            ax.plot(run.metrics["fuel_l"], run.metrics["exposure"], "o", color=f"C{i}",
                    label=lab)
        ax.set_title("Fuel against exposure index")
    ax.set_xlabel("fuel (L)")
    ax.set_ylabel("exposure index (illustrative, not a detection model)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def plot_all(r, out: Path) -> list[Path]:
    paths = [plot_timeline(r, out / "timeline.png"), plot_tradeoff(r, out / "tradeoff.png")]
    return [p for p in paths if p is not None]
