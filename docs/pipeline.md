# Pipeline, file formats and export gaps

This page describes what `protected-dispatch run <scenario>` does, the files a scenario
needs, and what the three tools could not pass to each other directly.

## Steps

| Step | Tool | What happens | Code |
|---|---|---|---|
| 1. Drawing to network | boardcheck | `read_dxf` reads the SLD (buses, wires, block attributes) into a graph; `to_faultline_dict` exports a Faultline network. The overlay adds what the export lacks. | `network.py`, `overlay.py`, `drawing.py` |
| 2. Board DV and rules | boardcheck | `build_record` (TR 60890-style temperature rise, applicability gate) and `run_rules` on the board file. Cross-checks: circuit ids and frame ratings against the drawing; Icw against the largest prospective fault from Faultline. | `board.py` |
| 3. Protection verification | Faultline | `check_network` on the network and on a copy with PV out of every mode. Per-mode verdicts under two policies. | `protection.py` |
| 4. Dispatch two ways | hushgrid | `dispatch` with all declared modes, then with `allowed_modes` = verified modes. Same horizon, threat path, reserve and exposure price. | `dispatching.py`, `mapping.py` |
| 5. Compare | | Hours in unverified modes (inside and outside silent windows), the counterexamples that apply there, and the metric differences. | `compare.py` |
| 6. Remediation | all | Each fix in `fixes.yaml` is an overlay. Re-verify, re-dispatch, recompute the cost. | `remediation.py` |
| 7. Report | | `report.md`, `report.json`, schedules as CSV, the merged network, the DV record, figures. | `report.py`, `plots.py` |

The CLI exit code is 0 when the claim held on the scenario, 1 when it did not, and 2 on a
mode-mapping error.

## Scenario directory

`scenario.yaml`:

| Key | Meaning |
|---|---|
| `name`, `description` | Report title and text. |
| `drawing` | DXF single line diagram (boardcheck conventions, `boardcheck/docs/sld-dxf.md`). |
| `overlay` | Overlay merged into boardcheck's export (below). |
| `site` | hushgrid site file. It must declare `modes:` whose ids equal the Faultline mode ids. |
| `board` | `{file, bus}`: a boardcheck board file and the drawing bus it describes. |
| `load_pickup` | Optional motor-start check: `motor_bus`, `start_multiple`, `start_time_s`, `running_pf`, `motor_efficiency`, `motor_pf`. Loads come from the drawing's `SLD_LOAD` blocks. |
| `fixes` | File with candidate fixes (`fixes: [{id, title, kind, description, note, overlay}]`). `fix_ids` selects a subset. |
| `night_source` | Source taken out of every mode for the second check (default `PV`). |
| `policy` | `strict` (default) or `intended`. |
| `silent_policy` | `breach` (default) or `fail`. |
| `horizon_h`, `time_limit_s` | Dispatch horizon and MILP time limit. |
| `limit_sweep` | `{source, mode, limits_pu}`: re-check one mode over inverter current limits. |
| `tradeoff_lambdas`, `tradeoff_time_limit_s` | Exposure prices for the fuel and exposure trade-off (default time limit 30 s per solve). |

## Policies

* **strict**: a mode is verified when it passes under its intended setting group and under every
  other group, with PV in and out of service. This is `passing_modes(net,
  include_mismatch=True)` applied to both variants. It covers a setting-group change that lags
  or fails after the mode change (PES-PSRC report 114).
* **intended**: the mode must pass under its intended group only (both PV variants). Use it only
  if the dispatcher enters the mode after every trip unit confirms the new group. Faultline does
  not model that interlock; the pipeline reports both policies for every fix.

## Silent policy

hushgrid treats a silent window as a hard constraint: no set may run. If no battery-only mode is
verified, the constrained MILP is infeasible. With `silent_policy: breach` the constrained run
uses a copy of the site whose silent states no longer forbid sets but keep their exposure
weight, and the original site scores the result, so `silent_violation_h` counts the breach
hours. With `fail` the pipeline raises `ConstraintInfeasible`.

hushgrid's objective has no price for a breach. Do not compare objectives between a run that
breaches and one that does not. The fix ranking uses breach hours first.

## Mode mapping

`mapping.map_modes` requires exact identity: every hushgrid mode id is a Faultline mode id, and
the hushgrid sources of the mode (sets, `BESS` if `battery: true`, `PV` if `pv: true`) equal the
Faultline mode's sources as a set. Any difference raises `MappingError`; there is no fuzzy match.
After each dispatch, `check_schedule` checks every interval: an unmapped mode, or a mode outside
the allowed list, raises.

## Overlay format

An overlay is a YAML mapping. Each key has one merge rule. Unknown keys, unknown ids and
overwrites are errors (`OverlayError`).

| Key | Rule |
|---|---|
| `name`, `description`, `schema_version` | Replace. |
| `study` | Shallow-merge into `study`. |
| `add_sources` | Append. Error if the id exists or the bus is unknown. An inverter must appear as an `SLD_INV` block in the drawing. |
| `patch_sources` | `{id: {field: value}}`, shallow merge. |
| `patch_buses` | `{id: {field: value}}`, shallow merge. |
| `add_grounding` | Append grounding elements. |
| `add_setting_groups` | `{device: {group: settings}}`. The device must be a trip unit without that group. |
| `patch_settings` | `{device: {group: {field: value}}}`. The group must exist. |
| `patch_devices` | `{device: {field: value}}`, for example an MCB `curve`. |
| `modes` | Replace the mode list. Every source must exist. |
| `patch_modes` | `{mode: {field: value}}`. May not change `sources`. |
| `assumptions` | Append. |

## Export gaps (what boardcheck's export does not carry)

These are the gaps found when the three tools were joined. The overlay fills each one, and
the report lists them under step 1.

| Gap | Effect | Filled by |
|---|---|---|
| No inverter block in the SLD conventions. | BESS and PV cannot come from the drawing. boardcheck ignores the `SLD_INV` blocks drawn here. | `add_sources` with full inverter data (limit, control, overload curve, negative-sequence policy). The overlay may only add an inverter that the drawing shows. |
| One mode, `normal`, with every drawn source in service. | No multi-mode study possible from the export alone. | `modes` with the hushgrid mode ids. |
| One setting group per trip unit (`GROUP` attribute). | Group-change studies need a second group. | `add_setting_groups`, `patch_modes`. |
| Inverter terminal buses are not flagged `has_load: false`. | Faultline's survival rule and pair filter would treat them as load buses. | `patch_buses`. |
| No study parameters. | Faultline defaults would apply silently. | `study`. |

None of these gaps is a bug in boardcheck: its documentation states the single mode and the
block list. They are candidates for a boardcheck `SLD_INV` block and a mode table in the drawing.
