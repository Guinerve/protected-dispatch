# protected-dispatch naval variant: type26-like-public-proxy

Public-proxy plant from Faultline's naval example. It is not the Type 26 or the Hunter class. MIL-STD-1399-300 limits are as encoded in Faultline (the ramp and pulse-window limits were not re-read from the standard; the 1 s ramp window is an assumption). Cost weights are illustrative.

Pulse load `laser_100kW_class`: 333 kW electrical on a 1000 kVA supply. Deviation limit 50 kW, ramp limit 0.3 pu/s. DC false-trip margin required 10%.

## Time-constant sweep

| tau (s) | Storage (kW) | Swing (Wh) | Max deviation (kW) | Max ramp (kVA/s) | MIL-STD ok | Min DC margin | DC ok | Verified |
|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 0.0 | 156.4 | 313.3 | **no** | 153% | yes | **no** |
| 0.05 | 317 | 6.2 | 141.0 | 313.3 | **no** | 42% | yes | **no** |
| 0.1 | 323 | 12.6 | 125.6 | 313.3 | **no** | 42% | yes | **no** |
| 0.2 | 326 | 25.3 | 99.2 | 311.2 | **no** | 41% | yes | **no** |
| 0.3 | 328 | 38.1 | 80.5 | 302.2 | **no** | 41% | yes | **no** |
| 0.4 | 328 | 50.8 | 67.3 | 287.6 | **no** | 41% | yes | **no** |
| 0.5 | 328 | 63.5 | 57.7 | 270.9 | **no** | 41% | yes | **no** |
| 0.64 | 329 | 81.3 | 48.0 | 247.7 | yes | 41% | yes | yes |
| 0.8 | 329 | 101.5 | 40.3 | 223.6 | yes | 41% | yes | yes |
| 1 | 329 | 126.1 | 33.5 | 198.1 | yes | 41% | yes | yes |
| 1.5 | 329 | 182.5 | 23.7 | 152.5 | yes | 41% | yes | yes |
| 2 | 330 | 229.7 | 18.4 | 123.3 | yes | 41% | yes | yes |
| 3 | 330 | 303.5 | 12.7 | 88.8 | yes | 41% | yes | yes |

Coupling-study flags at every tau: VSI blind to DC_MAIN fault. These do not depend on tau: the DC-side breakers must clear a DC bus fault.

## Cost-only choice against the verified choice

Cost = 1 x storage kW + 1 x swing Wh + lambda x peak source ramp (kVA/s). The ramp term stands for generator stress; all weights are illustrative.

| lambda | Cost-only tau (s) | Verified? | Verified tau (s) | Storage (kW) cost-only -> verified | Cost of the constraint |
|---|---|---|---|---|---|
| 0.5 | 0 | **no** | 0.64 | 0 -> 329 | 377.3 |
| 1 | 0 | **no** | 1 | 0 -> 329 | 340.1 |
| 2 | 0 | **no** | 2 | 0 -> 330 | 179.2 |
| 5 | 3 | yes | 3 | 330 -> 330 | 0.0 |

## Assumptions

* Bus voltage 6.6 kV, 60 Hz, high-resistance earthed. Not from a public Type 26 source.
* Generator reactances, power factor 0.8, load-step acceptance and the load list are generic assumptions.
* Laser wall-plug efficiency 0.3 is an assumption. The research notes found no primary source for naval laser electrical input.
* MV relays are represented by Faultline's generic LSI trip unit (inverse-time L and definite-time S elements).
* Earth faults are not checked (high-resistance earthing; insulation monitoring assumed).
* Cost weights are illustrative. The ramp term is a proxy for generator stress, not a fuel or wear model.
* The storage converter rating is set by the pulse peak (317 to 330 kW for any tau above zero), so the trade-off is energy swing against source ramp.
* tau values are a grid; the true smallest compliant tau lies between grid points.
