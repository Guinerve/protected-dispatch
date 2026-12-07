# protected-dispatch

protected-dispatch joins three tools into one pipeline and uses it to test one claim:

> A signature-aware dispatcher that goes silent puts the site into an inverter-only island,
> which is its weakest protection state. The dispatcher should therefore only enter operating
> modes that a protection checker has verified.

The three tools are separate repositories in this series:

* boardcheck: reads a DXF single line diagram, writes a Faultline network, makes
  a switchboard design-verification (DV) record and checks some Australian rules.
* Faultline: checks protection coordination in every operating mode and setting
  group of an inverter-dominated microgrid.
* hushgrid: dispatches PV, a battery and diesel sets against fuel, an exposure
  index and a battery reserve, and names the operating mode of every interval.

Version 0.1. MIT licence. Python 3.11 or later.

## Scope

The site is synthetic. It is an expeditionary compute site of about 1 MW with MV/LV switchgear,
a battery, PV and diesel sets, of the kind a public job posting describes as working "where grid
power is not always guaranteed". No value comes from a real site, a company design or classified
data. hushgrid's exposure index is an illustrative proxy: it is not a detection or sensor model.
Nothing here is a signed protection study.

## Pipeline

```text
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
```

1. boardcheck reads the drawing and exports a Faultline network. An overlay adds what the export
   cannot carry: the inverters, the operating modes, extra setting groups and study parameters.
2. boardcheck makes a DV record and runs its rules on the main LV board. The report puts the
   board's protection verdict for every mode next to it.
3. Faultline checks every mode, with PV in and out of service. A mode is verified only if it
   also passes under every other setting group (a group change can lag the mode change).
4. hushgrid dispatches the site twice over the same 96 h: with every mode allowed, and with only
   the verified modes. Mode ids must match exactly; an unmapped mode is an error.
5. The comparison counts hours in unverified modes and the cost of the constraint.
6. Candidate design fixes are applied, and steps 3 to 5 run again.
7. The report is written as Markdown, JSON, CSV and two figures.

Details and file formats: [docs/pipeline.md](docs/pipeline.md).

## Run it

The three tools are local path dependencies (`../faultline`, `../hushgrid`, `../boardcheck`), so
check out all four repositories side by side:

```sh
uv sync --extra plot
uv run protected-dispatch run scenario/          # about 80 s; writes protected-dispatch-out/
uv run protected-dispatch run scenario-small/    # 30 h horizon, about 2 s
uv run python scripts/sensitivity.py             # protection sensitivity grid, about 3 s
```

The exit code is 0 when the claim held on the scenario, 1 when it did not, and 2 on a mode
mapping error. The committed output of the main scenario is in
[results/expeditionary-compute-site](results/expeditionary-compute-site/report.md).

## Results

The claim held on this scenario. Full numbers: [docs/findings.md](docs/findings.md).

**Protection.** Of the 7 modes the dispatcher can enter, Faultline verified 5. The battery-only
mode failed 35 checks: 29 source-overload races and 6 slow or uncleared faults. In a
line-to-line fault at the main board, the battery delivers its 1.2 pu limit (2504 A at 415 V)
and trips after 2 s. The incomer needs about 108 s at that current, because 2504 A is below its
short-time pickup. The site goes dark. The battery-only mode also has the lowest fault level at
the main board: 2504 A, against 6004 to 12,845 A in the other modes. One other mode failed: one
set without the battery, at night with PV off (2 sensitivity failures).

**Dispatch** (96 h, exposure price 3):

| Metric | Unconstrained | Verified modes only | Cost of the constraint |
|---|---|---|---|
| Hours in unverified modes | 24 | 0 | |
| Fuel (L) | 18,959 | 19,967 | +1,008 (+5.3 %) |
| Exposure index (illustrative) | 487 | 1,415 | +928 (+190 %) |
| Silent hours | 24 | 0 | -24 |
| Emission-control breach hours | 0 | 9 | +9 |
| Generator run time (set-hours) | 74 | 96 | +22 |

The unconstrained dispatcher was battery-only in all 9 required silent hours, in 5 of 12
elevated-threat hours and in 10 of 75 low-threat hours. It enters the weak state more often as
the threat rises. Limited to verified modes, it cannot go silent at all: it runs one set through
both silent windows.

**Remediation.**

| Fix | Silent mode verified | Constraint cost |
|---|---|---|
| Second setting group applied on islanding | only if the group change is interlocked | unchanged under the strict policy |
| PCS rated 2 pu for 3 s, settings unchanged | no (still fails at 5 pu) | unchanged |
| Type B MCBs on final circuits | no | unchanged |
| Incomer short-time pickup lowered from 4 to 1.5 x Ir, feeder from 5 to 4 x Ir | yes | zero |
| PCS 2 pu plus incomer pickup 2 x Ir, feeder 4 x Ir | yes | zero |

Two fixes make the silent mode verifiable, and the constrained schedule then equals the
unconstrained one. Both are settings changes, and both must still pass a load-pickup and inrush
check that Faultline does not do. A bigger inverter alone does not help here. Above about 3 pu,
the inverter's virtual impedance and the two transformers limit the fault current to 3.7 to
4.3 kA at the boards. That stays below the incomer's 5.5 kA short-time pickup.

**Sensitivity.** Over 36 combinations of inverter limit, inverter impedance and settings, the
silent mode was verified in 21. With the base settings it failed in all 12.

![Mode timeline](results/expeditionary-compute-site/timeline.png)

![Fuel and exposure](results/expeditionary-compute-site/tradeoff.png)

## Naval variant (optional)

`uv run protected-dispatch naval scenario-naval/` applies the same idea to a ship. It uses
Faultline's public-proxy naval scenario (not the Type 26 or the Hunter class): a 333 kW laser
load behind an energy magazine on a 1000 kVA supply. A controller tuned on cost alone (energy
swing against generator ramp, illustrative weights) chooses the magazine time constant tau.
Faultline then checks that tau against the MIL-STD-1399-300 deviation and ramp limits, as
encoded in Faultline, and against the DC pulse false-trip margin.

| Price of generator ramp | Cost-only tau | Verified | Verified tau | Cost of the constraint |
|---|---|---|---|---|
| 0.5 | 0 s (no magazine) | no | 0.64 s | 377 |
| 1 | 0 s | no | 1.0 s | 340 |
| 2 | 0 s | no | 2.0 s | 179 |
| 5 | 3 s | yes | 3 s | 0 |

Taus below 0.64 s break the 50 kW deviation limit. The DC breakers keep at least 41 % false-trip
margin at every tau, so the MIL-STD limits are the binding check in this proxy. Output:
[results/naval/naval.md](results/naval/naval.md).

## What the results mean

* A protection-aware constraint is not free. Here it costs 5 % more fuel, every silent hour and
  9 h of broken emission control. That cost is a design input, not only a warning.
* The cost depends on the protection design. A settings change removed it completely on this
  site, and a hardware change alone did not. Those are engineering decisions that the joined
  tools make visible.
* A second setting group is only as good as the group change. If the change can lag, the mode
  is not verified.
* The board's DV record (temperature rise) passed while its multi-mode protection verdict
  failed. One shop drawing can carry both results.

## Limits

* Synthetic site, loads, PV and weather. Generic device curves from standards' device classes,
  not maker curves.
* Phasor-domain protection. No 40 to 80 ms inverter settling window, no genset AC decrement, no
  MV protection, no load-pickup, motor-start or inrush check.
* The exposure index is illustrative. It is not a detection model.
* The dispatch has a 0.5 % MIP gap; trade-off solves at high exposure prices stop at 30 s with
  gaps up to 1.5 %.
* hushgrid's objective has no price for an emission-control breach, so objectives of breaching
  and non-breaching runs are not compared.
* Not a signed protection study or design verification.

## Development

```sh
uv sync --extra plot
uv run ruff check .
uv run pytest -q
```

CI checks out the three sibling repositories next to this one. Until they are public under the
same owner, CI cannot fetch them; run the checks locally.

## Licence

MIT. See [LICENSE](LICENSE).
