# protected-dispatch report: expeditionary-compute-site

Synthetic scenario. Every value is synthetic or illustrative and labelled. No real site, company design or classified data. The exposure index is an illustrative proxy, not a detection or sensor model. This is not a signed protection study.

**Claim tested.** A signature-aware dispatcher that goes silent puts the site into an inverter-only island, its weakest protection state. The dispatcher should therefore only enter operating modes that Faultline has verified.

**Result on this scenario: the claim HELD.**

* Battery-only mode 'BESS' is NOT verified (strict policy); 35 counterexamples over both variants.
* Lowest min-case three-phase fault current at MSB_A: mode 'BESS' (2504 A); battery-only 2504 A.
* Most counterexamples: mode 'BESS' (35).
* Other unverified modes: G1 (the claim does not say silent mode is the only weak state).
* The unconstrained dispatcher spends 24 h in unverified modes: 9 h of 9 required silent hours and 15 h outside them.
* The constrained dispatcher enters no unverified mode (checked per interval); it breaks emission control for 9 h.
* Best fix under the strict policy: 'low-set-one-group'; battery-only mode verified: True.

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

Policy: `strict` (a mode must pass under its intended setting group and under every other group, with PV in and out of service). Silent policy: `breach`. Run time 81.1 s.

## 1. Drawing to network

boardcheck read `site_sld.dxf`: 10 buses, 9 branches, 7 protective devices, 3 sources from drawing attributes. The overlay added what the export cannot carry:

* inverter sources BESS, PV (boardcheck has no inverter block; the drawing shows them as SLD_INV, which boardcheck ignores)
* 7 operating modes (the export has one mode, normal, with every drawn source in service)
* bus flags on BESS_LV, PV_LV (has_load: false for inverter terminals the export cannot recognise as source buses)
* study parameters (margins, voltage factors, clearing-time limit)

## 2. Board MSB_A: DV record and multi-mode protection verdict

* DV status: **pass** (draft, unsigned). Route: Verification by calculation, assembly not over 1600 A (AS/NZS 61439.1:2026 / IEC 61439-1:2020 cl. 10.10.4.3) using the IEC TR 60890 method.
* S1-incomer: air 43.3 degC at the top; Q_A 39.7 degC (limit 60)
* S2-feeders: air 49.0 degC at the top; Q_A1 47.2 degC (limit 55), Q_A2 45.5 degC (limit 55)
* S3-cables: air 35.0 degC at the top
* Rules: needs_evidence 2, not_applicable 1, pass 4

| Rule | Outcome | Reason |
|---|---|---|
| ASNZS3000-2.5.5 | needs_evidence | Form 3b is a candidate; confirm the separation design against the clause |
| FORM | pass | Form 3b meets Form 3b |
| IP | pass | IP54 covers IP54; evidence: synthetic: assembly IP assessment reference to be added |
| ZD | needs_evidence | the specification has not been checked for a ZD requirement |
| SC-BASIS | pass | basis 'reference_design' and ratings cover the specification |
| SC-REF | pass | every checklist item answered yes against REF-B (synthetic) |
| SC-EXEMPT | not_applicable | no exemption data given |

Cross-checks between the board file, the drawing and Faultline:

| Check | Status | Detail |
|---|---|---|
| frame:Q_A | pass | board file 1600.0 A, drawing IN_A 1600.0 A |
| frame:Q_A1 | pass | board file 630.0 A, drawing IN_A 630.0 A |
| frame:Q_A2 | pass | board file 400.0 A, drawing IN_A 400.0 A |
| icw_vs_faultline | pass | largest prospective fault at MSB_A: 17.44 kA (LG, mode G1+G2+G3+BESS, max case) vs Icw 25 kA |

Protection verdict for faults at MSB_A and the buses it feeds (MSB_A, DB_A1, RACK_A1, DB_A2):

| Mode | Verified | Failures at this board | Rules | Buses |
|---|---|---|---|---|
| G1 | **no** | 1 | sensitivity | MSB_A |
| G1+G2 | yes | 0 | - | - |
| G1+G2+G3 | yes | 0 | - | - |
| G1+BESS | yes | 0 | - | - |
| G1+G2+BESS | yes | 0 | - | - |
| G1+G2+G3+BESS | yes | 0 | - | - |
| BESS | **no** | 20 | sensitivity, source_survival | DB_A1, MSB_A |

## 3. Protection verification (Faultline)

Faults solved: all sources 294, PV offline 294; rule checks: all sources 1159, PV offline 1015.

| Mode | Sources | Group | Passes (all sources) | Passes (PV offline) | Passes every group | Verified (strict) | Verified (intended) | Failures by rule | Min 3ph at MSB_A (A) |
|---|---|---|---|---|---|---|---|---|---|
| G1 | G1, PV | normal | yes | **no** | **no** | **no** | **no** | uncleared or slow fault 2 | 6,004 |
| G1+G2 | G1, G2, PV | normal | yes | yes | yes | yes | yes | - | 9,440 |
| G1+G2+G3 | G1, G2, G3, PV | normal | yes | yes | yes | yes | yes | - | 11,664 |
| G1+BESS | G1, BESS, PV | normal | yes | yes | yes | yes | yes | - | 7,828 |
| G1+G2+BESS | G1, G2, BESS, PV | normal | yes | yes | yes | yes | yes | - | 10,874 |
| G1+G2+G3+BESS | G1, G2, G3, BESS, PV | normal | yes | yes | yes | yes | yes | - | 12,845 |
| BESS | BESS, PV | normal | **no** | **no** | **no** | **no** | **no** | source-overload race 29; uncleared or slow fault 6 | 2,504 |

Representative counterexamples in unverified modes:

* `G1` (PV offline), uncleared or slow fault, LL at MSB_B, min case, 5199 A: no device on the path from G1 clears within 5.0 s (fastest sure clearing: Q_B at 30 s)
* `G1` (PV offline), uncleared or slow fault, LL at MSB_A, min case, 5199 A: no device on the path from G1 clears within 5.0 s (fastest sure clearing: Q_A at 30 s)
* `BESS` (all sources), source-overload race, LL at MSB_B, max case, 2733 A: BESS carries 1506 A and shuts down after 2 s, before Q_B isolates the fault (108 s); the healthy part of the system loses supply
* `BESS` (all sources), source-overload race, LL at MSB_A, max case, 2733 A: BESS carries 1506 A and shuts down after 2 s, before Q_A isolates the fault (108 s); the healthy part of the system loses supply
* `BESS` (all sources), source-overload race, LL at DB_A1, max case, 2715 A: BESS carries 1506 A and shuts down after 2 s, before Q_A1 isolates the fault (8.79 s); the healthy part of the system loses supply
* `BESS` (all sources), uncleared or slow fault, LL at MSB_B, min case, 2929 A: no device on the path from PV clears within 5.0 s (fastest sure clearing: Q_B at 94.4 s)

## 4. Dispatch two ways (hushgrid)

Horizon 96 h at 1 h steps, exposure price lambda 3, silent hours required 9. Allowed modes in the constrained run: G1+G2, G1+G2+G3, G1+BESS, G1+G2+BESS, G1+G2+G3+BESS.

No battery-only mode is verified, so the constrained dispatcher cannot honour the silent windows. Under `silent_policy: breach` it runs a set in them at the full silent-state exposure weight, and the breach hours are counted.

| Mode | Verified | Unconstrained (h) | Constrained (h) |
|---|---|---|---|
| BESS | **no** | 24 | 0 |
| G1+BESS | yes | 70 | 96 |
| G1+G2+BESS | yes | 2 | 0 |

MIP gap: unconstrained 0.0050, constrained 0.0000. Solve time: 5.5 s and 0.0 s.

## 5. Comparison

The unconstrained dispatcher spends **24 h** in modes Faultline did not verify: 9 h inside silent windows and 15 h outside them.

* `BESS`: 24 h. Counterexamples that apply: source-overload race 29; uncleared or slow fault 6.

| Metric | Unconstrained | Constrained (verified modes) | Cost of the constraint |
|---|---|---|---|
| Fuel (L) | 18,959.0 | 19,967.1 | +1,008.1 (+5.3 %) |
| Exposure index (illustrative) | 487.3 | 1,415.3 | +927.9 (+190.4 %) |
| Silent hours (no set running) | 24.0 | 0.0 | -24.0 (-100.0 %) |
| Emission-control breach hours | 0.0 | 9.0 | +9.0 |
| Hours below the reserve requirement | 1.0 | 0.0 | -1.0 (-100.0 %) |
| Generator run time (set-hours) | 74.0 | 96.0 | +22.0 (+29.7 %) |
| Generator starts | 9.0 | 1.0 | -8.0 (-88.9 %) |
| Set-hours below 30 % load | 0.0 | 0.0 | +0.0 |
| Unserved energy (kWh) | 0.0 | 0.0 | +0.0 |
| Dispatch objective (cost units) | 32,210.7 | 34,220.1 | +2,009.3 (+6.2 %) |

Read the objective row with care: hushgrid's objective has no price for an emission-control breach, because silent windows are hard constraints there. The constrained run relaxes them, so the battery no longer has to carry the windows and the run can avoid reserve-shortfall penalties that the unconstrained run cannot. Compare fuel, exposure, silent and breach hours.

## 6. Remediation loop

Each fix is applied to the base network as an overlay. Faultline re-checks every mode; hushgrid re-dispatches with the new verified set; the cost is measured against the same unconstrained schedule.

| Fix | Kind | Policy | Verified modes | `BESS` verified | Fuel (L) | Exposure | Silent h | EMCON breach h | Reserve shortfall h | Objective vs unconstrained |
|---|---|---|---|---|---|---|---|---|---|---|
| (base design) | - | strict | 5 | **no** | 19,967 | 1,415 | 0 | 9 | 0 | +2,009 |
| island-group | settings | strict | 5 | **no** | 19,967 | 1,415 | 0 | 9 | 0 | +2,009 |
| island-group | settings | intended | 7 | yes | 18,959 | 487 | 24 | 0 | 1 | +0 |
| low-set-one-group | settings | strict | 7 | yes | 18,959 | 487 | 24 | 0 | 1 | +0 |
| low-set-one-group | settings | intended | 7 | yes | 18,959 | 487 | 24 | 0 | 1 | +0 |
| pcs-2pu | hardware | strict | 5 | **no** | 19,967 | 1,415 | 0 | 9 | 0 | +2,009 |
| pcs-2pu | hardware | intended | 5 | **no** | 19,967 | 1,415 | 0 | 9 | 0 | +2,009 |
| type-b-mcbs | devices | strict | 5 | **no** | 19,967 | 1,415 | 0 | 9 | 0 | +2,009 |
| type-b-mcbs | devices | intended | 5 | **no** | 19,967 | 1,415 | 0 | 9 | 0 | +2,009 |
| pcs-2pu-mid-set | hardware and settings | strict | 7 | yes | 18,959 | 487 | 24 | 0 | 1 | +0 |
| pcs-2pu-mid-set | hardware and settings | intended | 7 | yes | 18,959 | 487 | 24 | 0 | 1 | +0 |

Fixes are ranked by emission-control breach hours, then by objective. The objective does not price a breach (see section 5).

* **island-group**: Setting group 'island' applied when the site enters a set-free or one-set mode. Adds a second setting group to the incomers Q_A and Q_B (short-time pickup 1.5 x Ir instead of 4 x Ir) and to the compute feeder Q_A1 (4 x Ir instead of 5 x Ir). The modes BESS and G1 intend the island group. Under the strict policy the old group must also be safe, because the group change can lag the mode change. Caveat: Needs a group-change command from the site controller to every trip unit.
  Remaining counterexample in `BESS`: source-overload race, LL at MSB_B: BESS carries 1506 A and shuts down after 2 s, before Q_B isolates the fault (108 s); the healthy part of the system loses supply
* **low-set-one-group**: Lower short-time pickups in the only setting group. Keeps one setting group and lowers the short-time pickups permanently: Q_A and Q_B to 1.5 x Ir, Q_A1 to 4 x Ir. No group change can lag, because there is none. Caveat: A 1.5 x Ir (1875 A) short-time pickup on a 1250 A incomer sits close to motor starting currents. The report's motor-start check gives the largest motor that can start.
* **pcs-2pu**: Grid-forming PCS with a 2 pu short-time current rating for 3 s. Replaces the BESS power conversion system with one that holds 2.0 pu for 3 s (an oversized PCS or a fault-current module). Protection settings unchanged. Caveat: Hardware cost; the 2 pu for 3 s figure is a design target, not a product's rating.
  Remaining counterexample in `BESS`: source-overload race, LL at MSB_B: BESS carries 2510 A and shuts down after 3 s, before Q_B isolates the fault (41.6 s); the healthy part of the system loses supply
* **type-b-mcbs**: Type B MCBs on the final circuits. Changes the rack circuit F_RA1 and the socket circuit F_SB1 from Type C to Type B (magnetic band 3 to 5 In instead of 5 to 10 In). Caveat: Cheap; included to test whether it addresses the counterexamples that occur here.
  Remaining counterexample in `BESS`: source-overload race, LL at MSB_B: BESS carries 1506 A and shuts down after 2 s, before Q_B isolates the fault (108 s); the healthy part of the system loses supply
* **pcs-2pu-mid-set**: 2 pu PCS plus moderate short-time pickups. Combines the 2 pu for 3 s PCS with moderate pickups in the only setting group: Q_A and Q_B to 2 x Ir (2500 A), Q_A1 to 4 x Ir. Less aggressive than 1.5 x Ir on the incomers. Caveat: Hardware cost. The incomer pickup stays high enough that the cooling feeder, not the incomer, limits motor starting. The sensitivity grid (results/.../sensitivity.md) shows this setting needs a PCS limit of at least 1.5 pu.

Lowest-cost fix under the `strict` policy: **low-set-one-group**.

Fixes that verify `BESS` under the `strict` policy: low-set-one-group, pcs-2pu-mid-set. Where two fixes verify the same modes, the dispatch is identical and the choice rests on the caveats above.

### Motor starting at `DB_A2`

The largest motor that can start while every other drawn load on the path runs at full power. Start current 7 x full-load current for 10 s, running power factor 0.9, motor efficiency 0.94 and power factor 0.86 (assumed). Breakers use the fast edge of their tolerance band, in the worst setting group.

| Design | Largest motor (kW) | Set by | Setting group | Load drawn on the bus (kW) |
|---|---|---|---|---|
| base design | 100 | Q_A2 | normal | 180 |
| island-group | 86 | Q_A | island | 180 |
| low-set-one-group | 86 | Q_A | normal | 180 |
| pcs-2pu | 100 | Q_A2 | normal | 180 |
| type-b-mcbs | 100 | Q_A2 | normal | 180 |
| pcs-2pu-mid-set | 100 | Q_A2 | normal | 180 |

Not checked: voltage dip, the inverter's own limit during a start, and the inrush of any transformer below the LV boards.

### BESS current-limit sweep (mode `BESS`, base settings)

The overload curve's last point moves with the limit and keeps its time.

| Limit (pu) | Verified (strict) | Verified (intended) | Failures | By rule |
|---|---|---|---|---|
| 1.1 | **no** | **no** | 27 | source-overload race 20; uncleared or slow fault 7 |
| 1.2 | **no** | **no** | 35 | source-overload race 29; uncleared or slow fault 6 |
| 1.5 | **no** | **no** | 30 | source-overload race 24; uncleared or slow fault 6 |
| 2 | **no** | **no** | 14 | source-overload race 12; uncleared or slow fault 2 |
| 2.5 | **no** | **no** | 14 | source-overload race 12; uncleared or slow fault 2 |
| 3 | **no** | **no** | 10 | source-overload race 8; uncleared or slow fault 2 |
| 3.5 | **no** | **no** | 10 | source-overload race 8; uncleared or slow fault 2 |
| 4 | **no** | **no** | 10 | source-overload race 8; uncleared or slow fault 2 |
| 5 | **no** | **no** | 10 | source-overload race 8; uncleared or slow fault 2 |

### Fuel and exposure trade-off over the exposure price

Each solve stops at a 0.5 % MIP gap or after 30 s; the achieved gap is listed. Differences smaller than the gap are noise. A fixed design that verifies every mode has the same MILP as the unconstrained run, so its row repeats that result.

| lambda | Design | Fuel (L) | Exposure | Silent h | EMCON breach h | Reserve shortfall h | MIP gap |
|---|---|---|---|---|---|---|---|
| 0 | unconstrained | 18,889 | 669.4 | 24 | 0 | 1 | 0.50% |
| 0 | constrained, base design | 19,967 | 1,415.3 | 0 | 9 | 0 | 0.00% |
| 0 | constrained, fix: low-set-one-group | 18,889 | 669.4 | 24 | 0 | 1 | 0.50% |
| 1 | unconstrained | 18,879 | 531.5 | 25 | 0 | 1 | 0.40% |
| 1 | constrained, base design | 19,967 | 1,415.3 | 0 | 9 | 0 | 0.00% |
| 1 | constrained, fix: low-set-one-group | 18,879 | 531.5 | 25 | 0 | 1 | 0.40% |
| 3 | unconstrained | 18,959 | 487.3 | 24 | 0 | 1 | 0.50% |
| 3 | constrained, base design | 19,967 | 1,415.3 | 0 | 9 | 0 | 0.00% |
| 3 | constrained, fix: low-set-one-group | 18,959 | 487.3 | 24 | 0 | 1 | 0.50% |
| 10 | unconstrained | 18,996 | 462.3 | 24 | 0 | 1 | 0.85% |
| 10 | constrained, base design | 20,081 | 1,373.7 | 0 | 9 | 0 | 0.00% |
| 10 | constrained, fix: low-set-one-group | 18,996 | 462.3 | 24 | 0 | 1 | 0.85% |
| 30 | unconstrained | 19,000 | 462.8 | 24 | 0 | 1 | 1.48% |
| 30 | constrained, base design | 20,203 | 1,357.5 | 0 | 9 | 0 | 0.00% |
| 30 | constrained, fix: low-set-one-group | 19,000 | 462.8 | 24 | 0 | 1 | 1.48% |

## Figures

![timeline](timeline.png)

![tradeoff](tradeoff.png)

## Assumptions and limits

* Network: Topology and data read from DXF block attributes by boardcheck; check them against the drawing.
* Network: One operating mode ('normal') with every source in service was generated; add other modes by hand.
* Network: Synthetic site. Scale (1 to 3 MW class), MV/LV switchgear, BESS, PV and diesel sets follow the public job posting cited in the design report; no value comes from any real site or company design.
* Network: Assumed BESS: 1500 kVA grid-forming PCS, current limit 1.2 pu, overload trip after 2.0 s at 1.2 pu and 600 s at 1.1 pu, ieee2800 negative-sequence policy with gain 2. These are generic values inside the 1.1 to 2 pu range in the design report; they are not a product's data.
* Network: Assumed PV: 1000 kVA grid-following, limit 1.1 pu, reactive gain k = 2, no active current during the fault, no negative-sequence current.
* Network: Assumed gensets (from drawing attributes): 1000 kVA, X''d 0.16 pu, X/R 15, neutral earthed. Subtransient model only; no AC decrement and no AVR field forcing.
* Network: MV protection (generator breakers, MV feeder relays) is not modelled, and MV faults are not studied. In the battery-only mode the 11 kV system has no earthed neutral (all transformers are delta on the MV side); a real design needs an earthing transformer.
* Network: Setting groups are system-wide (Faultline v0.2). The base design has one group, 'normal'.
* Site: Sets start in a fixed order (G1, then G2, then G3), so the mode list has three set counts with and without the BESS, plus battery-only.
* Site: Exposure parameters are illustrative and should be swept; they describe no real sensor and are not a detection model.
* Site: Reserve: the battery must cover a 3 h silent period starting at any non-silent interval (T = 3 h, p = 1).
* Site ambient: synthetic dry-season temperature and an illustrative two-level background noise floor
* Site load: synthetic: flat compute load + daytime activity + temperature-driven cooling; not measured and not military data
* Site pv: synthetic clear-sky PV shape (dry season, 12.5 S) with random daily cloud; not measured
* Faultline is a phasor-domain screening tool: no 40 to 80 ms inverter settling window, no genset AC decrement, generic device curves from standards' device classes. Motor starting has a separate, simple check in section 6.
* hushgrid's exposure index is illustrative. It is not a detection model.
* Not a signed protection study or design verification.
