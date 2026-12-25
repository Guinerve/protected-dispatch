# Findings

All numbers come from `uv run protected-dispatch run scenario/` and
`uv run python scripts/sensitivity.py`. The full output is in
[`results/expeditionary-compute-site/`](../results/expeditionary-compute-site/report.md).
The site is synthetic. Every value is illustrative and labelled in the scenario files.

## 1. The claim and how it was tested

The design report claims: a signature-aware dispatcher that goes silent puts the site into an
inverter-only island, its weakest protection state, so the dispatcher should only enter modes
that Faultline has verified. The pipeline tests four parts of that claim:

1. Faultline does not verify the battery-only mode (strict policy).
2. The battery-only mode is the weakest: lowest fault level at the main LV board and the most
   counterexamples.
3. The unconstrained dispatcher spends every required silent hour in it.
4. A dispatcher limited to verified modes never enters it. The cost of that limit is measured,
   and at least one design fix is tried.

**Result: all four parts held on this scenario.** The claim also needs a qualifier: the
one-set mode without the BESS (`G1`) is unverified too, so the silent mode is the weakest state,
not the only weak one. The dispatcher never chooses `G1`, because `G1+BESS` dominates it.

## 2. Scenario

| Item | Value | Basis |
|---|---|---|
| Sets | 3 x 1000 kVA (800 kW), 11 kV, X''d 0.16 pu | drawing attributes, assumed |
| BESS | 1500 kVA grid-forming PCS, 6000 kWh, limit 1.2 pu for 2 s, 1.1 pu for 600 s | overlay, assumed inside the 1.1 to 2 pu range of the report |
| PV | 1000 kVA grid-following, limit 1.1 pu | overlay, assumed |
| MV/LV | two 1000 kVA 11/0.415 kV Dyn11 transformers, boards MSB_A (compute) and MSB_B (support) | drawing |
| Main LV board | MSB_A, 1250 A, incomer ACB 1600 A frame, Ir 1250 A, Isd 4 x Ir, tsd 0.4 s | drawing and board file |
| Feeders | Q_A1 630 A frame Ir 500 A Isd 5 x Ir; Q_A2 400 A Ir 320 A; Q_B1 400 A Ir 250 A; rack MCB 63 A C; socket MCB 32 A C | drawing |
| Load | 570 to 920 kW, synthetic | site file |
| Horizon | 96 h at 1 h; silent windows 5 h and 4 h (9 h); one 12 h elevated-threat night; 3 h reserve | site file |
| Fuel curve | generic affine curve, 0.08145 L/h per rated kW + 0.246 L/kWh | coefficients commonly quoted for HOMER; not checked against the current manual |

## 3. Drawing to network, and the board

boardcheck read 10 buses, 9 branches, 7 protective devices and 3 gensets from the DXF. The
overlay added the BESS and PV inverters, 7 modes, bus flags for the two inverter terminal buses
and the study parameters (see [pipeline.md](pipeline.md), "Export gaps").

MSB_A DV record: **pass** (draft, unsigned), route cl. 10.10.4.3 (calculation, not over
1600 A). Top air temperatures: incomer section 43.3 degC, feeder section 49.0 degC; device
margins Q_A 39.7 against 60 degC, Q_A1 47.2 against 55 degC, Q_A2 45.5 against 55 degC.
Rules: 4 pass, 2 needs evidence (cl. 2.5.5 separation not confirmed; ZD requirement not
checked), 1 not applicable. Cross-checks: the three circuit ids and frame ratings match the
drawing, and the largest prospective fault at MSB_A over all modes, 17.44 kA (line-to-ground,
`G1+G2+G3+BESS`, max case), is below the 25 kA Icw.

The same board carries its protection verdict: in mode `BESS`, 20 counterexamples at MSB_A and
DB_A1; in mode `G1`, 1 at MSB_A; none in the other five modes.

## 4. Verified mode table (base design, strict policy)

Faultline solved 294 faults per variant (7 modes x 1 group x 2 cases x 7 buses x 3 fault
types), 2,174 rule checks in total.

| Mode | Passes, PV on | Passes, PV off | Verified | Failures | Min 3ph at MSB_A (A) |
|---|---|---|---|---|---|
| G1 | yes | no | no | sensitivity 2 | 6,004 |
| G1+G2 | yes | yes | yes | 0 | 9,440 |
| G1+G2+G3 | yes | yes | yes | 0 | 11,664 |
| G1+BESS | yes | yes | yes | 0 | 7,828 |
| G1+G2+BESS | yes | yes | yes | 0 | 10,874 |
| G1+G2+G3+BESS | yes | yes | yes | 0 | 12,845 |
| BESS | no | no | no | source-overload race 29, sensitivity 6 | 2,504 |

Typical counterexamples:

* `BESS`, line-to-line fault at MSB_A: the BESS carries 1506 A (its 1.2 pu limit at 0.69 kV,
  2504 A at 415 V) and trips after 2 s. The incomer Q_A sees 2504 A, below its sure short-time
  pickup of 5500 A (4 x 1250 A x 1.1), so only its long-time element acts, after about 108 s
  nominal (86 to 129 s with Faultline's tolerances). This is the PV-off case. With PV on, the
  incomer sees 2733 A in the max case and needs 72 to 108 s, which is the 108 s in the report's
  counterexample list.
  The whole site goes dark. This is the Narara failure mode in the report.
* `BESS`, faults at DB_A1: the feeder Q_A1 (sure short-time pickup 2750 A) also sees about
  2504 A and needs 8.8 to 10.3 s. Q_A2 and Q_B1 (lower pickups) clear in time.
* `G1` with PV offline, line-to-line at MSB_A or MSB_B: 5199 A, below the incomer's 5500 A sure
  pickup; 30 s to clear, above the 5 s sensitivity limit.

Hand check of the first counterexample: rated PCS current 1500 / (sqrt(3) x 0.69) = 1255 A;
1.2 pu = 1506 A; referred to 415 V, 1506 x 0.69 / 0.415 = 2504 A. Nominal long-time trip
12 s x 36 / (2504 / 1250)^2 = 108 s.

## 5. The two schedules

| Mode | Verified | Unconstrained (h) | Constrained (h) |
|---|---|---|---|
| BESS | no | 24 | 0 |
| G1+BESS | yes | 70 | 96 |
| G1+G2+BESS | yes | 2 | 0 |

The unconstrained dispatcher is battery-only in 9 of 9 silent hours, 5 of 12 elevated-threat
hours and 10 of 75 low-threat hours (7 of them at midday with PV, 3 at the end of the horizon).
It goes silent more often as the threat rises, which is the report's point: the weak state is
entered most when the threat is highest.

## 6. Comparison (lambda 3)

| Metric | Unconstrained | Constrained | Cost of the constraint |
|---|---|---|---|
| Hours in unverified modes | 24 | 0 | |
| Fuel (L) | 18,959 | 19,967 | +1,008 (+5.3 %) |
| Exposure index (illustrative) | 487.3 | 1,415.3 | +927.9 (+190 %) |
| Silent hours | 24 | 0 | -24 |
| Emission-control breach hours | 0 | 9 | +9 |
| Hours below the reserve requirement | 1 | 0 | -1 |
| Generator run time (set-hours) | 74 | 96 | +22 |
| Generator starts | 9 | 1 | -8 |
| Unserved energy (kWh) | 0 | 0 | 0 |

No battery-only mode is verified, so the constrained dispatcher cannot honour the silent windows.
It runs one set (594 to 644 kW) through them and breaks emission control for 9 h. The exposure
index nearly triples because the set now runs at the silent-state weight. The fuel cost is small
(5.3 %); the exposure and silent-hour costs are large. MIP gap 0.5 % unconstrained, 0 %
constrained.

## 7. Remediation

| Fix | Policy | BESS verified | Fuel (L) | Exposure | Silent h | Breach h |
|---|---|---|---|---|---|---|
| base design | strict | no | 19,967 | 1,415 | 0 | 9 |
| island-group (second setting group on islanding) | strict | no | 19,967 | 1,415 | 0 | 9 |
| island-group | intended | yes | 18,959 | 487 | 24 | 0 |
| low-set-one-group (incomers 1.5 x Ir, Q_A1 4 x Ir) | strict | yes | 18,959 | 487 | 24 | 0 |
| pcs-2pu (2 pu PCS for 3 s, settings unchanged) | strict | no | 19,967 | 1,415 | 0 | 9 |
| type-b-mcbs | strict | no | 19,967 | 1,415 | 0 | 9 |
| pcs-2pu-mid-set (2 pu PCS, incomers 2 x Ir, Q_A1 4 x Ir) | strict | yes | 18,959 | 487 | 24 | 0 |

Two fixes make the silent mode verifiable under the strict policy, and with them the cost of
the constraint falls to zero: the constrained schedule equals the unconstrained one. Both also
verify `G1`.

What the fixes show:

* **The island setting group works only with an interlock.** With the island group active the
  battery-only mode passes, but if the normal group is still active (a lagging or failed group
  change), the same 35 counterexamples return. Under the strict policy the fix verifies nothing
  new.
* **A bigger PCS alone does not work.** The BESS current-limit sweep with base settings never
  verifies the mode, even at 5 pu: 27 to 35 failures at 1.1 to 1.5 pu, 14 at 2 pu, 10 from 3 pu
  up. Above about 3 pu the PCS virtual impedance (0.15 pu, assumed) and the two transformers,
  not the current limit, cap the fault current. Line-to-line faults at the boards stay at 3.7 to
  4.3 kA, below the incomer's 5.5 kA sure short-time pickup.
* **Type B MCBs do not address the failures here**, which are at the main boards and the large
  feeder, not at final circuits.
* **Settings decide the result.** The low-set fix works at the assumed 1.2 pu PCS limit but
  puts the incomer short-time pickup at 1875 A on a 1250 A board, close to motor starting
  currents. The motor-start check below gives the limit. The combined
  fix keeps 2 x Ir (2500 A) but needs at least 1.5 pu from the PCS.

### Motor starting

`load_pickup.py` finds the largest motor that can start at DB_A2 (cooling plant, 180 kW drawn)
while every other drawn load on the path runs at full power. Loads come from the drawing. Assumed:
7 x full-load current for 10 s, efficiency 0.94, motor power factor 0.86, running power factor
0.9. Breakers use the fast edge of their band, in the worst setting group.

| Design | Largest start (kW) | Set by |
|---|---|---|
| base, pcs-2pu, type-b-mcbs | 100 | Q_A2, long-time element |
| low-set-one-group, island-group | 86 | Q_A, short-time pickup 1875 A less 10 % |
| pcs-2pu-mid-set | 100 | Q_A2, as in the base design |

The base design already limits a direct start to 100 kW, so the low-set fix costs 15 kW more (100.2 to 85.6 kW). The
result depends on the assumptions:

| Start | base | low-set | mid-set |
|---|---|---|---|
| 6 x for 10 s | 120 | 102 | 120 |
| 7 x for 5 s | 111 | 86 | 111 |
| 7 x for 15 s | 77 | 77 | 77 |
| 8 x for 10 s | 86 | 74 | 86 |
| 3 x (soft starter), 5 to 15 s | 180 | 180 | 180 |

Not checked: voltage dip, the inverter's own current limit during a start, and the inrush of any
transformer below the LV boards. The drawing has no such transformer. The site's 11 kV
transformers draw their inrush on the 11 kV side, so the LV incomers do not carry it.

## 8. Sensitivity of the protection verdict

`scripts/sensitivity.py` re-checks the battery-only mode over BESS limit (1.2, 1.5, 2, 3 pu) x
PCS virtual reactance (0.05, 0.15, 0.25 pu) x settings (base, mid, low-set). The battery-only
mode is verified in 21 of 36 combinations:

| Settings | Verified at limit 1.2 pu | Verified at 1.5 pu and above |
|---|---|---|
| base (incomers 4 x Ir, Q_A1 5 x Ir) | 0 of 3 | 0 of 9 |
| mid (2 x Ir, 4 x Ir) | 0 of 3 | 9 of 9 |
| low-set (1.5 x Ir, 4 x Ir) | 3 of 3 | 9 of 9 |

With the base settings the result does not depend on the inverter assumptions in this range:
the silent mode always fails. That is the case the claim is about. With moderate settings the
verdict turns on the PCS current limit, which is the uncertain inverter parameter the report
flags (1.1 to 2 pu).

## 9. Fuel and exposure trade-off

Over lambda 0, 1, 3, 10 and 30, the base-design constrained runs stay at 19,967 to 20,203 L and
an exposure index of 1,358 to 1,415, against 18,879 to 19,000 L and 462 to 669 for the
unconstrained runs. The verified fix reproduces the unconstrained points exactly (same MILP).
Unconstrained solves at lambda 10 and 30 stopped at the 30 s limit with gaps of 0.85 % and
about 1.5 % (it varies per run); differences smaller than the gap are noise.

## 10. Naval variant

`protected-dispatch naval scenario-naval/` uses Faultline's public-proxy plant (a 333 kW
electrical laser load, a 1000 kVA supply, a 1000 V DC zone with SSCBs). It is not the Type 26
or the Hunter class. The magazine time constant tau is swept over 13 values from 0 to 3 s.

* MIL-STD-1399-300 (as encoded in Faultline): tau 0 gives a 156 kW deviation (limit 50 kW) and
  a 313 kVA/s ramp (limit 300). The smallest compliant grid value is 0.64 s (48.0 kW, 248
  kVA/s), which matches Faultline's own sizing result.
* DC false-trip margin: the storage breaker Q_ESS carries about 405 A during the pulse for any
  tau above zero against a 570 A sure-no-trip current (41 % margin, 10 % required). No tau gives
  a pulse that looks like a fault. The front end is blind to a DC bus fault at every tau, so
  DC-side breakers must clear it; that does not depend on tau.
* Storage power is set by the pulse peak (317 to 330 kW for any tau above zero). The trade-off
  is energy swing (6 to 304 Wh) against the source ramp.
* With cost = storage kW + swing Wh + lambda x peak ramp, the cost-only choice is tau 0 (no
  magazine, not compliant) for lambda 0.5, 1 and 2; the verified choice is 0.64, 1.0 and 2.0 s,
  at a cost of 377, 340 and 179 units. At lambda 5 the cost-only choice (3 s) is already
  verified.

The naval result has the same shape as the main one: a controller optimised on cost alone can
pick an operating point that the protection and power-quality checks reject, and the check is
cheap enough to sit inside the optimiser's loop. The MIL-STD ramp and pulse-window limits were
not re-read from the standard (see Faultline's naval documentation).

## 11. What this does and does not show

* It shows that on a plausible synthetic site, built from a drawing through three independent
  tools, a dispatcher free to go silent spends every silent hour in a mode where the first fault
  at a main board blacks out the site, and that a protection-aware constraint prevents it.
* It shows that the cost of the constraint can be removed by a settings change, and that
  the cheapest one also lowers the largest direct motor start from 100 to 86 kW. A group change
  only helps with an interlock.
* It does not show that real sites behave this way. Device curves are generic bands, the fault
  solver is phasor-domain, the 40 to 80 ms inverter settling window and genset decrement are not
  modelled, MV protection is not modelled, and the exposure index is illustrative.
* The scenario was not tuned to force the result. The settings were chosen once as a plausible
  selective LV design for genset operation. Two things were changed after the first run, and
  both are recorded: the MSB_A incomer Ir went from 1400 A to 1250 A to match the 1250 A board
  rating, and the claim test moved from "lowest fault current at any bus" to "lowest fault
  current at the main LV board". At the far socket circuit every mode gives 1186 to 1224 A,
  because the cable limits the current, so that bus cannot rank the sources.
