# Table A1. Ground inventory and hypothetical stand capacities (seed 60, 500 scenarios)

| plan | x0 | peak mean | peak q95 | end-of-day mean | peak awaiting charge | P(>100) | P(>150) | P(>200) |
|---|---|---|---|---|---|---|---|---|
| EV | 40 | 170.6 | 249.0 | 130.6 | 132.9 | 97% | 65% | 21% |
| BO | 0 | 139.5 | 213.0 | 99.9 | 102.1 | 83% | 36% | 9% |
| TS-RN | 28 | 161.4 | 238.0 | 122.1 | 124.3 | 93% | 58% | 16% |
| TS-CVaR | 31 | 164.6 | 241.0 | 125.0 | 127.0 | 94% | 61% | 18% |

- Inventory before departures = x0 + cumulative arrivals - earlier departures; excess aircraft are not removed. Stand capacities are hypothetical screening values, not documented capacities of a DFW vertiport.
- 70% SoC range check: 77 kWh at departure, longest one-way leg 32.7 miles; covered if the aircraft uses at most 2.36/2.02/1.68/1.35 kWh/mile at reserves of 0%/10%/20%/30% of battery. The model has no flight-energy parameter, so feasibility depends on the aircraft type and is not established here.
