# Configuration verification (dry run)

Generated 2026-12-01T14:25:23. All checks passed: **True**.

| Check | OK | Detail |
|---|---|---|
| full preset: horizon start (min) | yes | `{"actual": 360, "expected": 360}` |
| full preset: horizon end (min) | yes | `{"actual": 1200, "expected": 1200}` |
| full preset: bin size (min) | yes | `{"actual": 15, "expected": 15}` |
| full preset: periods | yes | `{"actual": 56, "expected": 56}` |
| full preset: expected passengers | yes | `{"actual": 2000, "expected": 2000}` |
| full preset: booking share | yes | `{"actual": 0.4, "expected": 0.4}` |
| full preset: destinations | yes | `{"actual": 9, "expected": 9}` |
| full preset: max initial fleet | yes | `{"actual": 40, "expected": 40}` |
| full preset: aircraft/passenger ratio | yes | `{"actual": 0.3, "expected": 0.3}` |
| full preset: expected incoming aircraft | yes | `{"actual": 600.0, "expected": 600.0}` |
| full preset: charging units | yes | `{"actual": 35, "expected": 35}` |
| full preset: max departures / period | yes | `{"actual": 17, "expected": 17}` |
| full preset: seats / aircraft | yes | `{"actual": 4, "expected": 4}` |
| full preset: battery kWh | yes | `{"actual": 110.0, "expected": 110.0}` |
| full preset: charging kW | yes | `{"actual": 120.0, "expected": 120.0}` |
| full preset: departure SoC % | yes | `{"actual": 70.0, "expected": 70.0}` |
| full preset: arrival SoC min % | yes | `{"actual": 20.0, "expected": 20.0}` |
| full preset: arrival SoC max % | yes | `{"actual": 60.0, "expected": 60.0}` |
| full preset: max wait (periods of 15 min = 30 min) | yes | `{"actual": 2, "expected": 2}` |
| full preset: CVaR alpha | yes | `{"actual": 0.9, "expected": 0.9}` |
| full preset: CVaR weight | yes | `{"actual": 22.0, "expected": 22.0}` |
| full preset: booked risk weight | yes | `{"actual": 2.0, "expected": 2.0}` |
| full preset: on-demand risk weight | yes | `{"actual": 1.0, "expected": 1.0}` |
| full preset: default raw scenarios | yes | `{"actual": 100, "expected": 100}` |
| full preset: default retained scenarios | yes | `{"actual": 10, "expected": 10}` |
| all other parameters equal the pilot defaults | yes | `"identical"` |
| explicit overrides win over the preset | yes | `{"raw_scenarios": 30, "optimization_scenarios": 4, "seed": 61, "solver": {"gap_rel": 0.05, "time_limit": 3600.0}, "periods": 56}` |
| model periods = 56 covering 06:00-20:00 | yes | `{"first_period_start_h": 6.0, "last_period_start_h": 19.75, "horizon_end_h": 20.0}` |
| nine destinations in demand and model input | yes | `["Dallas CBD", "Dallas Love Field Airport", "Arlington Municipal Airport", "Fort Worth City Center", "Mesquite Metro Airport", "Dallas Executive Airport (RBD)", "Denton Municipal Airport", "Fort Worth Meacham Internat...` |
| fares/distances for every destination | yes | `{"Arlington Municipal Airport": 69.78, "Dallas CBD": 69.55, "Dallas Executive Airport (RBD)": 74.35, "Dallas Love Field Airport": 54.69, "Denton Municipal Airport": 88.09, "Fort Worth City Center": 78.69, "Fort Worth ...` |
| baseline total demand = 2000 | yes | `1999.999999999998` |
| advance-booked demand = 800 | yes | `800` |
| baseline expected on-demand = 1200 | yes | `1199.9999999999984` |
| expected incoming aircraft = 600 (generator and config) | yes | `{"generator": 599.9999999999995, "config": 600.0}` |
| scenario demand and aircraft consistent with the generator (|z| < 3) | yes | `{"ondemand_mean": 1214.6, "ondemand_sd": 199.01717132639237, "z": 0.4018120288957649, "aircraft_mean": 599.8, "aircraft_sd": 88.55132935780514, "z_aircraft": -0.012370735966981008}` |
| arrival SoC within 20-60 % | yes | `{"min": 20.0, "max": 59.9494467098271, "mean": 42.08702844012127}` |
| charging durations from 110 kWh / 120 kW / 15 min / 70 % rule | yes | `{"durations": [1, 2], "energy_per_period_kWh": 30.0, "max_energy_kWh": 55.0}` |
| demand, arrivals and factor share the 56-period grid; arrival clock = period start | yes | `{"series_lengths": [56]}` |
| electricity price indexed by charging start period (16:00 = period 41 is peak) | yes | `{"period_1": 0.15561, "period_40": 0.15561, "period_41": 0.2223, "period_56": 0.2223}` |
| charging cannot start before arrival or complete after period 56 | yes | `{"violating_start_variables": 0, "incoming aircraft with no feasible start (arrive too late to finish)": 12}` |
| booking feasibility screen (data cut and exact first-stage MILP) | yes | `{"cut_ok": true, "exact_ok": true, "peak_booked_per_period": 33}` |
| pilot configuration produces the same instance as before the change | yes | `{"now": {"periods": 12, "booked_total": 36, "ondemand_total": 54.0, "booked_hash": "f23b08c85ddd11e8", "fares_hash": "7676976981b1920a", "raw_hash": "f781349a0978e9a3", "reduced": [[11, 0.033333333, "tail"], [17, 0.06...` |
