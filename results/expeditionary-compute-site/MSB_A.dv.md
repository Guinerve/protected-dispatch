# Design verification record, temperature rise: MSB_A

> This is a draft record produced by software. It is not a signed design verification. The verifying engineer stays responsible for the verification. Rules are paraphrased and must be checked against the purchased standards (AS/NZS 61439.1:2026, AS/NZS 61439.2:2026, IEC TR 60890:2022). Factor tables come from a public manufacturer guide and are unverified against the standard.

Synthetic 1250 A LV main switchboard for compute hall A: an incomer section with a 1600 A frame ACB, a feeder section with two MCCBs (compute row 1 and cooling plant), and a cable zone. Containerised, naturally ventilated.

* Generated: 2026-12-25 by boardcheck 0.1.1
* Status: **PASS: the calculation indicates that every stated limit is met (draft, unsigned)**
* Verification route: Verification by calculation, assembly not over 1600 A (AS/NZS 61439.1:2026 / IEC 61439-1:2020 cl. 10.10.4.3) using the IEC TR 60890 method
* Why this route: TR 60890 calculation route (default when 10.10.4.2 does not apply)
* Assembly current used by the gate: 1250 A
* Ambient air temperature used: 35 degC

## Applicability gate

| Check | Status | Condition (paraphrased) | Detail | Source |
|---|---|---|---|---|
| no_forced_ventilation | pass | The calculation route covers enclosures without forced ventilation. | no forced ventilation | IEC TR 60890 scope (per iTeh preview and secondary summaries); ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 |
| max_1600_a | pass | Calculation is limited to assemblies not over 1600 A (10.10.4.3). | assembly current 1250 A (max of InA and the sum of incoming I_nc) | ABB, 'Low Voltage Switchgear and IEC 61439' presentation (quotes cl. 10.10.4.2 methods a to c); ABB workbook 'The standard IEC 61439 in practice', 2CPC000313B0201 (2011 basis); conflicting: New India Electricals blog on IEC 61439 (secondary source) |
| loss_data | pass | Power-loss data is available for every component and conductor, at its verification current (I_ng for outgoing circuits). | complete | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251; KEMA Labs white paper 'IEC 61439-1:2020 What's new' (RDF = I_ng / I_nc) |
| derating:Q_A | pass | Each circuit's rated current I_nc is at most 80 % of the free-air rated current of its device. | Q_A: I_nc 1250 A / 1600 A = 78% | BEAMA guide to IEC 61439 (conditions of the 1600 A calculation route); ABB Technical Application Paper No. 11, 1SDC007110G0203, section 7.3 |
| derating:Q_A1 | pass | Each circuit's rated current I_nc is at most 80 % of the free-air rated current of its device. | Q_A1: I_nc 500 A / 630 A = 79% | BEAMA guide to IEC 61439 (conditions of the 1600 A calculation route); ABB Technical Application Paper No. 11, 1SDC007110G0203, section 7.3 |
| derating:Q_A2 | pass | Each circuit's rated current I_nc is at most 80 % of the free-air rated current of its device. | Q_A2: I_nc 320 A / 400 A = 80% | BEAMA guide to IEC 61439 (conditions of the 1600 A calculation route); ABB Technical Application Paper No. 11, 1SDC007110G0203, section 7.3 |
| partitions:S1-incomer | pass | No more than three horizontal partitions in each section. | S1-incomer: 0 horizontal partitions | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 |
| vents:S1-incomer | pass | With ventilation openings, the outlet area is at least 1.1 times the inlet area. | S1-incomer: outlet/inlet = 1.25 | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251; ABB Technical Application Paper No. 11, 1SDC007110G0203, section 7.3 |
| section_size:S1-incomer | pass | A section wider than about 1.5 m or with Ae above about 11.5 m2 is split into fictitious sections before the calculation (mark the cut faces 'fictitious'). | S1-incomer: width 0.8 m, Ae 6.02 m2 | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 |
| partitions:S2-feeders | pass | No more than three horizontal partitions in each section. | S2-feeders: 1 horizontal partitions | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 |
| partition_open:S2-feeders | pass | Each horizontal partition has an open area of at least 50 % for convection. | S2-feeders: 60 % open | BEAMA guide to IEC 61439 (conditions of the 1600 A calculation route); ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 |
| section_size:S2-feeders | pass | A section wider than about 1.5 m or with Ae above about 11.5 m2 is split into fictitious sections before the calculation (mark the cut faces 'fictitious'). | S2-feeders: width 0.8 m, Ae 5.38 m2 | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 |
| partitions:S3-cables | pass | No more than three horizontal partitions in each section. | S3-cables: 0 horizontal partitions | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 |
| section_size:S3-cables | pass | A section wider than about 1.5 m or with Ae above about 11.5 m2 is split into fictitious sections before the calculation (mark the cut faces 'fictitious'). | S3-cables: width 0.6 m, Ae 5.07 m2 | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 |
| confirm:eddy_losses_negligible | pass | Conductors above 200 A and structural parts are arranged so that eddy-current losses are negligible. | confirmed | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 (conditions list); IEC TR 60890 assumptions |
| confirm:even_loss_distribution | pass | Power loss is spread roughly evenly in each section and nothing blocks its escape from the assembly. | confirmed | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 (conditions list); IEC TR 60890 assumptions |
| confirm:air_circulation_unimpeded | pass | The installed assembly is arranged so that air circulation is little impeded. | confirmed | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 (conditions list); IEC TR 60890 assumptions |
| permissible_air_temp | pass | Each device has a permissible surrounding air temperature at its loading, from the device maker's derating data. | complete | ABB Technical Application Paper No. 11, 1SDC007110G0203, section 7.3; ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 (worked example) |
| factor_range:S1-incomer | pass | All inputs lie inside the published factor tables. | S1-incomer: in range | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 |
| factor_range:S2-feeders | pass | All inputs lie inside the published factor tables. | S2-feeders: in range | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 |
| factor_range:S3-cables | pass | All inputs lie inside the published factor tables. | S3-cables: in range | ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251 |

## Loads and power losses

| Item | Kind | Compartment | I_nc (A) | RDF | Current used (A) | Loss (W) | I_nc / free-air rating | Basis |
|---|---|---|---|---|---|---|---|---|
| Q_A | incoming circuit | S1-incomer | 1250 | - | 656 | 50.4 | 78% | sum of outgoing I_ng; Pn 300 W at 1600 A scaled by (I/In)^2 |
| Q_A1 | outgoing circuit | S2-feeders | 500 | 0.80 | 400 | 36.3 | 79% | I_ng = board RDF x I_nc; Pn 90 W at 630 A scaled by (I/In)^2 |
| Q_A2 | outgoing circuit | S2-feeders | 320 | 0.80 | 256 | 24.6 | 80% | I_ng = board RDF x I_nc; Pn 60 W at 400 A scaled by (I/In)^2 |
| main-bus-S1 | conductor | S1-incomer | - | - | 1000 | 34.0 | - | I^2 R, copper 2x80x10 mm, 0.8 m, 1000 A, 70 degC, ac factor 1.1 (IEC 60028 annealed copper (1/58 ohm mm2/m), widely published) |
| main-bus-S2 | conductor | S2-feeders | - | - | 660 | 29.7 | - | I^2 R, copper 1x80x10 mm, 0.8 m, 660 A, 70 degC, ac factor 1.1 (IEC 60028 annealed copper (1/58 ohm mm2/m), widely published) |
| dropper-S2 | conductor | S2-feeders | - | - | 660 | 90.6 | - | I^2 R, copper 1x50x10 mm, 1.6 m, 660 A, 70 degC, ac factor 1.05 (IEC 60028 annealed copper (1/58 ohm mm2/m), widely published) |
| incomer-links | conductor | S1-incomer | - | - | - | 35.0 | - | loss given by the user |
| meter-and-control | other | S1-incomer | - | - | - | 25.0 | - | given |

## Results per compartment

### S1-incomer

* Power loss P = 144.5 W; effective cooling surface Ae = 6.016 m2
* Factors: k = 0.1349, d = 1, x = 0.715, c = 1.7486, f = 3.983, vented = True, installation type 2
* Air at mid-height: rise 4.7 K, temperature 39.7 degC
* Air at the top: rise 8.3 K, temperature 43.3 degC

| Device | Height fraction | Air temp (degC) | Limit (degC) | Margin (K) | Result |
|---|---|---|---|---|---|
| Q_A | 0.4 | 39.7 | 60 | +20.3 | pass |

### S2-feeders

* Power loss P = 181.1 W; effective cooling surface Ae = 5.376 m2
* Factors: k = 0.1525, d = 1.05, x = 0.804, c = 1.3392, f = 3.983, vented = False, installation type 3
* Air at mid-height: rise 10.5 K, temperature 45.5 degC
* Air at the top: rise 14.0 K, temperature 49.0 degC

| Device | Height fraction | Air temp (degC) | Limit (degC) | Margin (K) | Result |
|---|---|---|---|---|---|
| Q_A1 | 0.75 | 47.2 | 55 | +7.8 | pass |
| Q_A2 | 0.35 | 45.5 | 55 | +9.5 | pass |

### S3-cables

* Power loss P = 0.0 W; effective cooling surface Ae = 5.072 m2
* Factors: k = 0.1586, d = 1, x = 0.804, c = 1.4074, f = 5.311, vented = False, installation type 2
* Air at mid-height: rise 0.0 K, temperature 35.0 degC
* Air at the top: rise 0.0 K, temperature 35.0 degC

| Device | Height fraction | Air temp (degC) | Limit (degC) | Margin (K) | Result |
|---|---|---|---|---|---|

## Evidence referenced

* Q_A: synthetic illustrative value; use the maker's loss and derating tables
* Q_A1: synthetic illustrative value
* Q_A2: synthetic illustrative value
* main-bus-S1: geometry of the synthetic design; ac_factor 1.1 is an assumption
* main-bus-S2: geometry of the synthetic design
* dropper-S2: geometry of the synthetic design
* incomer-links: synthetic allowance for connections and terminals
* meter-and-control: synthetic allowance for a power meter, CTs, protection relay I/O and control wiring

## Notes, conflicts and assumptions

* Sources disagree about calculation above 1600 A. ABB's 2011-edition workbook says verification above 1600 A must be by test. A secondary source (New India Electricals) says IEC 61439-2:2020 allows comparison with a reference design combined with calculation above 1600 A. boardcheck refuses a calculated result above 1600 A. Check AS/NZS 61439.2:2026 before you change this.

## Unverified values

* surface factor b: ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251, Table 4 (unverified, check against the purchased standard (IEC TR 60890:2022))
* factor d: ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251, Tables 5 and 6 (unverified, check against the purchased standard (IEC TR 60890:2022))
* exponent x: ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251, procedure diagram p. 247 (unverified, check against the purchased standard (IEC TR 60890:2022))
* k, no vents, Ae > 1.25 m2: ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251, Table 7 (unverified, check against the purchased standard (IEC TR 60890:2022))
* c, no vents, Ae > 1.25 m2: ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251, Table 8 (unverified, check against the purchased standard (IEC TR 60890:2022))
* k, with vents, Ae > 1.25 m2: ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251, Table 9 (unverified, check against the purchased standard (IEC TR 60890:2022))
* c, with vents, Ae > 1.25 m2: ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251, Table 10 (unverified, check against the purchased standard (IEC TR 60890:2022))
* k, no vents, Ae <= 1.25 m2: ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251, Table 11 (unverified, check against the purchased standard (IEC TR 60890:2022))
* c, no vents, Ae <= 1.25 m2: ABB SACE, Electrical installation handbook, 6th ed. (2010), 1SDC010002D0206, Annex B, pp. 247-251, Table 12 (unverified, check against the purchased standard (IEC TR 60890:2022))
* Air temperature profile between mid-height and top, and the use of the mid-height value below mid-height (boardcheck interpretation)
* All gate conditions: paraphrased from public guides, not from the standard text
* Clause numbers 10.10.2, 10.10.3, 10.10.4.2, 10.10.4.3: from ABB and Siemens guides

## Sign-off

boardcheck does not sign design verifications. The verifying engineer completes this block after checking every input, condition and factor.

* Verified by: ____________________
* Date: ____________________
