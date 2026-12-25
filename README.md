# protected-dispatch

Tests whether a microgrid that goes silent is still protected, and limits its dispatcher to the operating modes that a protection checker has verified. It joins three tools: boardcheck, Faultline and hushgrid.

[![CI](https://github.com/Guinerve/protected-dispatch/actions/workflows/ci.yml/badge.svg)](https://github.com/Guinerve/protected-dispatch/actions/workflows/ci.yml) [![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE) [![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml) [![Status: research prototype](https://img.shields.io/badge/status-research%20prototype-lightgrey.svg)](#limits)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-mode-timeline-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/hero-mode-timeline-light.svg">
  <img alt="Timeline of 96 hours. With all modes allowed, the dispatcher runs on battery only for 24 hours, including both silent windows of 5 and 4 hours. Battery only is an unverified mode. With verified modes only, it has 0 unverified hours, but a generator runs through both silent windows." src="assets/hero-mode-timeline-light.svg">
</picture>

*With every mode allowed, the dispatcher runs on battery only for 24 of 96 h, including all 9 h in the silent windows. That mode fails its protection check. Limited to verified modes, it spends 0 h there, but burns 1,008 L more fuel (5.3 %) and breaks silence for 9 h. One synthetic site, one scenario.*

> [!IMPORTANT]
> **This is a demonstration on one synthetic site. It is not a signed protection study.** Device curves are generic, and the fault model covers the phasor domain only. The exposure index is illustrative: there is no sensor model and no detection model behind it. See [Limits](#limits).

## Why

A site that wants to be quiet turns its generators off and runs on its battery. That also removes most of its fault current, because an inverter limits its own current. In a published Australian case, the battery of an islanded microgrid shut down before the feeder breaker cleared the fault, and the whole site went dark ([Brown, CIGRE 2025](https://cse.cigre.org/cse-n039/a-case-study-of-protection-of-an-lv-microgrid)). A second setting group can help, but a group change can lag the mode change, and then the settings no longer match the network ([PES-PSRC report 114](https://pes-psrc.org/kb/report/114.pdf)).

So the dispatcher can end up in its weakest state most often when the threat is highest. A dispatch tool does not see this, and a protection study of the normal mode does not show it. This repository tests one claim:

> A dispatcher that goes silent puts the site into an inverter-only island, its weakest protection state. It should therefore enter only the modes that a protection checker has verified.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/fault-race-at-main-board-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/fault-race-at-main-board-light.svg">
  <img alt="Top: trip band of the main board's incomer against current. At 2,504 A the battery quits after 2 s and the incomer needs 86 to 129 s. Above 5,500 A the incomer trips in 0.32 to 0.48 s. Bottom: lowest fault current per mode. Battery only gives 2,504 A; the other six modes give 6,004 to 12,845 A." src="assets/fault-race-at-main-board-light.svg">
</picture>

*On battery only, a three-phase fault at the main board draws 2,504 A, against 6,004 to 12,845 A in the other modes. The incomer then needs 86 to 129 s (about 108 s nominal), and the battery shuts down after 2 s. One generator without the battery also fails: its line-to-line fault gives 5,199 A, below 5,500 A, the current at which the incomer is sure to trip fast. Lowest currents, with PV on or off.*

## What it does

| Step | Repository | What it does |
|---|---|---|
| 1. Read the drawing | [boardcheck](https://github.com/Guinerve/boardcheck) | Turns a DXF single line diagram into a network file, and makes a draft design-verification record for the main board. |
| 2. Check every mode | [faultline](https://github.com/Guinerve/faultline) | Solves the faults in each of 7 modes, with PV on and off. A mode is verified only if every rule passes under every setting group. |
| 3. Dispatch twice | [hushgrid](https://github.com/Guinerve/hushgrid) | Schedules 96 h with every mode allowed, then with verified modes only. |
| 4. Compare | this one | Counts the hours in unverified modes, and the cost of avoiding them. |
| 5. Try design fixes | this one | Applies 5 candidate fixes, then checks and dispatches again for each. Finds the largest motor that can still start. |
| 6. Report | this one | Writes Markdown, JSON and CSV, with every number on this page. |

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/pipeline-family-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/pipeline-family-light.svg">
  <img alt="Six-step pipeline with the repository for each step. boardcheck reads the drawing, faultline checks every mode, hushgrid dispatches twice, and protected-dispatch compares, tries fixes and reports. Each fix goes back to faultline." src="assets/pipeline-family-light.svg">
</picture>

*The three tools share source ids and mode ids. The ids must match exactly, and an unmapped mode is an error. Counts are from the main scenario.*

The drawing cannot carry inverter limits or operating modes. An overlay adds them, and may add only an inverter that the drawing shows. This is an excerpt from [`scenario/overlay.yaml`](scenario/overlay.yaml):

```yaml
add_sources:
  - kind: inverter
    id: BESS
    bus: BESS_LV
    control: grid_forming
    sn_kva: 1500
    current_limit_pu: 1.2
    overload_trip:
      points: [[1.1, 600], [1.2, 2.0]]     # [pu, s]: 2 s at the limit, then shutdown

modes:                                     # the same ids as in hushgrid's site.yaml
  - {id: G1+BESS, sources: [G1, BESS, PV], setting_group: normal}
  - {id: BESS, sources: [BESS, PV], setting_group: normal}
```

A design fix is also an overlay, so it goes through the same check. File formats, policies and the gaps between the tools are in [docs/pipeline.md](docs/pipeline.md).

## Quick start

You need [uv](https://docs.astral.sh/uv/) and Python 3.11 or later. `uv` fetches the other three tools from their tagged releases.

```sh
git clone https://github.com/Guinerve/protected-dispatch
cd protected-dispatch
uv sync --extra plot
uv run protected-dispatch run scenario-small/    # 30 h horizon, about 2 s
uv run protected-dispatch run scenario/          # the full 96 h study, about 80 s
```

Output goes to `protected-dispatch-out/<scenario name>/`. The exit code is 0 when the claim held on the scenario, 1 when it did not, and 2 on a mode-mapping error. Add `--no-tradeoff` to skip the exposure-price sweep, which takes most of the time.

## Example output

```
$ uv run protected-dispatch run scenario/
[1] drawing to network: site_sld.dxf
[3] protection verification (Faultline)
    verified (strict): G1+G2, G1+G2+G3, G1+BESS, G1+G2+BESS, G1+G2+G3+BESS
[2] board DV and rules: board_msb_a.yaml
    DV pass; rules {'needs_evidence': 2, 'pass': 4, 'not_applicable': 1}
[4] dispatch (hushgrid)
    unconstrained fuel 18959 L; constrained 19967 L
[5] compare
[6] remediation: 5 candidate fixes
    island-group: verified (strict) G1+G2, G1+G2+G3, G1+BESS, G1+G2+BESS, G1+G2+G3+BESS
    low-set-one-group: verified (strict) G1, G1+G2, G1+G2+G3, G1+BESS, G1+G2+BESS, G1+G2+G3+BESS, BESS
    ...
[7] main claim held: True
```

The committed output of this run is in [results/expeditionary-compute-site](results/expeditionary-compute-site/report.md).

## Results

### Which modes are verified

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/mode-verdict-matrix-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/mode-verdict-matrix-light.svg">
  <img alt="Matrix of seven modes by three rules. Five modes pass everything. Battery only has 29 survival failures and 6 sensitivity failures. One generator alone has 2 sensitivity failures. With all modes allowed, the dispatcher uses battery only for 24 h, one generator plus battery for 70 h and two generators plus battery for 2 h." src="assets/mode-verdict-matrix-light.svg">
</picture>

*Battery only has 35 failures: 29 where the battery quits first and 6 with no sure trip within 5 s. One generator alone (`G1`) has 2, both with PV off, so the silent mode is the weakest state but not the only weak one. PV is a source in every mode, and failures with PV on and off are added. "Not applicable" means that no source in the mode has an overload trip.*

### What the limit costs

| Over 96 h, exposure price 3 | All modes allowed | Verified modes only | Cost of the limit |
|---|---|---|---|
| Hours in unverified modes | 24 | 0 | |
| Fuel (L) | 18,959 | 19,967 | +1,008 (+5.3 %) |
| Exposure index (illustrative) | 487 | 1,415 | +928 (+190 %) |
| Silent hours | 24 | 0 | -24 |
| Hours that break a silent window | 0 | 9 | +9 |
| Generator run time (set-hours) | 74 | 96 | +22 |

With every mode allowed, the dispatcher chose battery only in 10 of 75 low-threat hours, 5 of 12 elevated-threat hours and 9 of 9 silent hours. Silent hours can happen outside the windows too, which is why there are 24. No silent mode is verified, so the limited dispatcher cannot honour the windows. It runs one generator through them, and the report counts each hour as a breach.

### Which fixes remove the cost

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/remediation-cost-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/remediation-cost-light.svg">
  <img alt="Extra fuel, exposure and breach hours for each fix. Lower pickups, and a 2 pu inverter with moderate pickups, bring all three to zero; motors up to 86 kW and 100 kW can then start directly. A second setting group does so only if the group change is interlocked. A 2 pu inverter alone and Type B MCBs leave the cost at 1,008 L, 928 index points and 9 h." src="assets/remediation-cost-light.svg">
</picture>

*Two of five fixes verify the silent mode outright, and a third needs an interlock. In those cases the limited schedule equals the free one, so the cost is 0.*

| Fix | Silent mode verified? | Cost of the limit | Open question |
|---|---|---|---|
| Incomer short-time pickup 4 to 1.5 x Ir, compute feeder 5 to 4 x Ir | yes | 0 | largest direct motor start falls from 100 to 86 kW |
| Inverter 2 pu for 3 s, incomer 2 x Ir, feeder 4 x Ir | yes | 0 | hardware cost; motor starting stays at 100 kW |
| Second setting group on islanding | only if the change is interlocked | 0 with interlock, unchanged without | the interlock is not modelled |
| Inverter 2 pu for 3 s, settings unchanged | no, and still no at 5 pu | unchanged | |
| Type B MCBs on final circuits | no | unchanged | |

> [!WARNING]
> **Check motor starting before you use the 1.5 x Ir pickup.** It puts the short-time pickup at 1,875 A on a 1,250 A incomer, which is close to normal starting currents. The next section gives the limit for this site.

### Can the site still start its motors?

A lower pickup can trip on a motor start, so the pipeline finds the largest motor that can start at the cooling board while every other drawn load on the path runs at full power.

| Design | Largest direct-on-line start | Set by |
|---|---|---|
| Base design | 100 kW | cooling feeder Q_A2, long-time element |
| Incomer 1.5 x Ir | 86 kW | incomer Q_A, short-time pickup |
| Inverter 2 pu, incomer 2 x Ir | 100 kW | cooling feeder Q_A2, as before |

*Assumed: start current 7 x full-load current for 10 s, motor efficiency 0.94 and power factor 0.86, running power factor 0.9. Breakers use the fast edge of their tolerance band. The drawing gives the cooling plant as one 180 kW load. At 3 x, a typical soft-starter value, all 180 kW can start at once in every design.*

So the 1.5 x Ir fix costs about 15 % of the direct starting capacity (100.2 to 85.6 kW), and the 2 x Ir fix with a bigger inverter costs none. The check ignores voltage dip and the inverter's own limit during a start. The inrush of the site's 11 kV transformers is not part of it, because the LV incomers do not carry that current when the transformers are energised from 11 kV.

A bigger inverter alone fails because, above about 3 pu, its virtual impedance and the two transformers set the fault current. Line-to-line faults at the boards stay at 3.7 to 4.3 kA, below the incomer's 5.5 kA sure pickup.

## What the result means and does not mean

**It means** that on this site a dispatcher left free uses an unprotected mode in every required silent hour, and that a list of verified modes prevents it. The price of that list depends on the protection design. Here a settings change removes it, and the motor-start check shows what that change costs.

**It does not mean** that real sites behave this way, that the silent mode always fails, or that the winning settings are safe to use. The low exposure numbers do not mean that a site is hard to detect.

The board's heat record passes while its protection verdict fails in battery-only mode. Those are separate checks, and one does not replace the other.

## Validation and sensitivity

The three tools carry their own validation. This table covers the joined result.

| Check | Result | Kind |
|---|---|---|
| Battery fault current | 1500 kVA at 0.69 kV and 1.2 pu gives 1,506 A, or 2,504 A at 415 V | hand calculation, agrees |
| Incomer trip time at 2,504 A | 12 s x 36 / (2504 / 1250)² = 108 s; Faultline gives 86 to 129 s with tolerances | hand calculation, inside the band |
| Drawing against board file | Circuit ids and 3 frame ratings match; 17.44 kA largest fault against 25 kA Icw | automatic cross-check |
| Full rerun, 25 December 2026 | Schedules, verdicts and costs identical to the committed ones | reproducibility, same machine |
| Motor-start limit, 1.5 x Ir fix | 86 kW from the pickup, the 510 kW drawn load and the assumed motor data | hand calculation in `tests/test_load_pickup.py`, agrees |
| 36-point protection grid | Silent mode verified in 21 of 36 | sensitivity study |
| Field data | none | not validated against a real site |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/silent-mode-sensitivity-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/silent-mode-sensitivity-light.svg">
  <img alt="Three grids of inverter current limit by virtual reactance. Base settings: 0 of 12 combinations pass. Moderate settings: 9 of 12, all but the 1.2 pu limit. Low settings: 12 of 12." src="assets/silent-mode-sensitivity-light.svg">
</picture>

*With the base settings, the silent mode fails at every inverter limit and reactance tried. With moderate settings, the verdict depends on the inverter: it needs at least 1.5 pu. Failure counts are for battery-only mode, PV on and off.*

**Two things changed after the first run.** Both are recorded in [docs/findings.md](docs/findings.md), section 11.

1. The main board's incomer Ir went from 1,400 A to 1,250 A, to match the 1,250 A board rating. The battery-only verdict did not change.
2. The test for "weakest" moved from the lowest fault current at any bus to the lowest at the main LV board. At the far socket circuit the cable limits the current, so every mode gives 1,186 to 1,224 A and that bus cannot rank the sources.

<details>
<summary>Exposure-price sweep, and the two solves that hit the time limit</summary>

| Exposure price (lambda) | Fuel, all modes (L) | Fuel, verified only (L) | Exposure, all modes | Exposure, verified only | MIP gap, all modes |
|---|---|---|---|---|---|
| 0 | 18,889 | 19,967 | 669 | 1,415 | 0.50 % |
| 1 | 18,879 | 19,967 | 531 | 1,415 | 0.40 % |
| 3 | 18,959 | 19,967 | 487 | 1,415 | 0.50 % |
| 10 | 18,996 | 20,081 | 462 | 1,374 | 0.85 % |
| 30 | 19,000 | 20,203 | 463 | 1,358 | about 1.5 % |

The all-modes solves at 10 and 30 stopped at the 30 s limit, before they reached the 0.5 % target gap. Differences smaller than the gap are noise. The verified-only runs break silence for 9 h at every price.

</details>

<details>
<summary>Naval variant: the same idea with a different control variable</summary>

`uv run protected-dispatch naval scenario-naval/` uses Faultline's public-proxy ship plant: a 333 kW laser load behind an energy magazine on a 1000 kVA supply. It is not the Type 26 or the Hunter class. A controller tuned on cost alone picks the magazine time constant tau. Faultline then checks tau against the MIL-STD-1399-300 deviation and ramp limits and the DC false-trip margin.

| Price of generator ramp | Cost-only tau | Verified? | Verified tau | Cost of the limit |
|---|---|---|---|---|
| 0.5 | 0 s (no magazine) | no | 0.64 s | 377 |
| 1 | 0 s | no | 1.0 s | 340 |
| 2 | 0 s | no | 2.0 s | 179 |
| 5 | 3 s | yes | 3 s | 0 |

Below 0.64 s, the tau values tried break the 50 kW deviation limit. The cost weights are illustrative, and the ramp and pulse-window limits were not re-read from the standard. Output: [results/naval/naval.md](results/naval/naval.md).

</details>

## Limits

* One synthetic site and one 96 h scenario. Loads, PV, weather and threat windows are made up.
* Device curves are generic bands from standards' device classes, not makers' curves.
* Phasor domain only. There is no 40 to 80 ms inverter settling window and no decay of generator fault current. Both matter for fast trips.
* No medium-voltage protection. The motor-start check is a constant-current screen with assumed motor data: no voltage dip, no inverter limit during a start, and no inrush of transformers below the LV boards.
* The exposure index is an illustrative proxy. It models no sensor and no detection.
* The interlock for the second setting group is assumed, not modelled.
* hushgrid's objective puts no price on a broken silent window. Compare fuel, exposure and breach hours, not objectives.
* The fuel-curve coefficients are commonly quoted defaults and were not checked against their source manual.
* Not a signed protection study or a signed design verification.

## Project family

Four related tools. Each works alone except this one.

* [faultline](https://github.com/Guinerve/faultline): does the protection work in every operating mode? Lists the modes that pass, and a counterexample for each failure.
* [hushgrid](https://github.com/Guinerve/hushgrid): when should the generators run? Trades fuel against an exposure index and a battery reserve, and names the mode of each interval.
* [boardcheck](https://github.com/Guinerve/boardcheck): does the switchboard stay within its temperature limits? Makes draft design-verification records, and reads a DXF drawing into a Faultline network.
* **protected-dispatch** (this repository): do the three answers agree on one site? Joins them, measures the conflict and tries fixes.

## Development

```sh
uv sync --extra plot
uv run ruff check .
uv run pytest -q
uv run python scripts/sensitivity.py                              # 36-point grid, about 3 s
uv run --group figures python scripts/make_figures.py             # redraw every figure in assets/
uv run --group figures python scripts/make_figures.py --rerun     # run the pipeline first, about 80 s
```

**Figures.** The fault-current figure and the verdict matrix come from a live Faultline run. The matrix's hours column, the timeline, the remediation figure, the pipeline counts and the sensitivity grid read saved results from `results/expeditionary-compute-site/`. With `--rerun`, the script runs the pipeline and the grid again, draws from the new output, and compares it with the saved results. It prints every number it draws, and two runs give identical SVGs.

**Changing a sibling tool.** The versions are pinned in `pyproject.toml` under `[tool.uv.sources]`. To work on two repositories at once, install your checkout over the pinned one, then use `--no-sync`:

```sh
uv pip install -e ../faultline
uv run --no-sync pytest -q
```

Documentation: [docs/pipeline.md](docs/pipeline.md) (steps, file formats, policies, export gaps) and [docs/findings.md](docs/findings.md) (every result, and what it does not show).

## Licence

MIT. See [LICENSE](LICENSE).
