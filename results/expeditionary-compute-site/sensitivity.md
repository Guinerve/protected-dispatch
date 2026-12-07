# Protection sensitivity of the battery-only mode

Synthetic site. Each row re-checks mode `BESS` (and `G1`) with Faultline, PV on and off, strict policy. The BESS overload point moves with the limit and keeps 2 s. Settings: base (incomers 4 x Ir, Q_A1 5 x Ir), mid (2 x Ir, 4 x Ir), low-set fix (1.5 x Ir, 4 x Ir).

| BESS limit (pu) | PCS virtual X (pu) | Settings | BESS verified | Failures | Min 3ph at MSB_A (A) | G1 verified | First BESS counterexample |
|---|---|---|---|---|---|---|---|
| 1.2 | 0.05 | base | no | 35 | 2504 | no | BESS carries 1506 A and shuts down after 2 s, before Q_B isolates the fault (127 s); the healthy part of the system loses supply |
| 1.2 | 0.05 | mid | no | 10 | 2504 | yes | BESS carries 1506 A and shuts down after 2 s, before Q_B isolates the fault (127 s); the healthy part of the system loses supply |
| 1.2 | 0.05 | low-set fix | yes | 0 | 2504 | yes | - |
| 1.2 | 0.15 | base | no | 35 | 2504 | no | BESS carries 1506 A and shuts down after 2 s, before Q_B isolates the fault (108 s); the healthy part of the system loses supply |
| 1.2 | 0.15 | mid | no | 10 | 2504 | yes | BESS carries 1506 A and shuts down after 2 s, before Q_B isolates the fault (108 s); the healthy part of the system loses supply |
| 1.2 | 0.15 | low-set fix | yes | 0 | 2504 | yes | - |
| 1.2 | 0.25 | base | no | 34 | 2504 | no | BESS carries 1506 A and shuts down after 2 s, before Q_B isolates the fault (99.1 s); the healthy part of the system loses supply |
| 1.2 | 0.25 | mid | no | 8 | 2504 | yes | BESS carries 1506 A and shuts down after 2 s, before Q_B isolates the fault (129 s); the healthy part of the system loses supply |
| 1.2 | 0.25 | low-set fix | yes | 0 | 2504 | yes | - |
| 1.5 | 0.05 | base | no | 30 | 3130 | no | BESS carries 1883 A and shuts down after 2 s, before Q_B isolates the fault (80.9 s); the healthy part of the system loses supply |
| 1.5 | 0.05 | mid | yes | 0 | 3130 | yes | - |
| 1.5 | 0.05 | low-set fix | yes | 0 | 3130 | yes | - |
| 1.5 | 0.15 | base | no | 30 | 3130 | no | BESS carries 1883 A and shuts down after 2 s, before Q_B isolates the fault (71.5 s); the healthy part of the system loses supply |
| 1.5 | 0.15 | mid | yes | 0 | 3130 | yes | - |
| 1.5 | 0.15 | low-set fix | yes | 0 | 3130 | yes | - |
| 1.5 | 0.25 | base | no | 26 | 3130 | no | BESS carries 1883 A and shuts down after 2 s, before Q_B isolates the fault (66.3 s); the healthy part of the system loses supply |
| 1.5 | 0.25 | mid | yes | 0 | 3130 | yes | - |
| 1.5 | 0.25 | low-set fix | yes | 0 | 3130 | yes | - |
| 2 | 0.05 | base | no | 14 | 4174 | no | BESS carries 2510 A and shuts down after 2 s, before Q_B isolates the fault (45.5 s); the healthy part of the system loses supply |
| 2 | 0.05 | mid | yes | 0 | 4174 | yes | - |
| 2 | 0.05 | low-set fix | yes | 0 | 4174 | yes | - |
| 2 | 0.15 | base | no | 16 | 4174 | no | BESS carries 2103 A and shuts down after 10.8 s, before Q_B isolates the fault (52.2 s); the healthy part of the system loses supply |
| 2 | 0.15 | mid | yes | 0 | 4174 | yes | - |
| 2 | 0.15 | low-set fix | yes | 0 | 4174 | yes | - |
| 2 | 0.25 | base | no | 20 | 4174 | no | BESS carries 2263 A and shuts down after 5.39 s, before Q_B isolates the fault (47.5 s); the healthy part of the system loses supply |
| 2 | 0.25 | mid | yes | 0 | 4174 | yes | - |
| 2 | 0.25 | low-set fix | yes | 0 | 4174 | yes | - |
| 3 | 0.05 | base | no | 12 | 6260 | no | BESS carries 2899 A and shuts down after 8.83 s, before Q_B isolates the fault (34.1 s); the healthy part of the system loses supply |
| 3 | 0.05 | mid | yes | 0 | 6260 | yes | - |
| 3 | 0.05 | low-set fix | yes | 0 | 6260 | yes | - |
| 3 | 0.15 | base | no | 10 | 6260 | no | BESS carries 2526 A and shuts down after 19.4 s, before Q_B isolates the fault (41.1 s); the healthy part of the system loses supply |
| 3 | 0.15 | mid | yes | 0 | 6260 | yes | - |
| 3 | 0.15 | low-set fix | yes | 0 | 6260 | yes | - |
| 3 | 0.25 | base | no | 16 | 5163 | no | BESS carries 2263 A and shuts down after 36.2 s, before Q_B isolates the fault (47.5 s); the healthy part of the system loses supply |
| 3 | 0.25 | mid | yes | 0 | 5163 | yes | - |
| 3 | 0.25 | low-set fix | yes | 0 | 5163 | yes | - |

Battery-only mode verified in 21 of 36 combinations.
