# Table 4. Value of each preparation lever (full plan minus ablated plan; paired)

| evaluation | lever removed | LB-based point | optimization interval | % of ablated LB [interval] | paired bootstrap | sign |
|---|---|---|---|---|---|---|
| seed60_screen100 | initial fleet x0 | 3,170 | [1,823, 4,286] | 3.82 [2.20, 5.17] | [2,564, 3,840] | A>B |
| seed60_screen100 | commitments n (min Σn) | 5,996 | [1,431, 7,112] | 7.49 [1.79, 8.88] | [4,762, 7,912] | A>B |
| seed60_screen100 | charger reservations b | 11,563 | [10,614, 12,679] | 15.52 [14.24, 17.02] | [11,371, 11,752] | A>B |
| seed60_screen100 | x0 and b | 16,020 | [14,682, 17,136] | 22.87 [20.96, 24.46] | [15,459, 16,633] | A>B |
| seed60_screen100 | n and b | 16,470 | [13,207, 17,586] | 23.66 [18.97, 25.26] | [16,049, 16,996] | A>B |
| seed61_screen100 | initial fleet x0 | 1,792 | [556, 3,256] | 2.09 [0.65, 3.80] | [959, 2,459] | A>B |
| seed61_screen100 | commitments n (min Σn) | 4,689 | [1,084, 6,154] | 5.66 [1.31, 7.42] | [3,868, 5,456] | A>B |
| seed61_screen100 | charger reservations b | 11,323 | [10,429, 12,787] | 14.85 [13.68, 16.77] | [10,646, 11,764] | A>B |
| seed62_screen100 | initial fleet x0 | 2,511 | [1,210, 3,727] | 3.00 [1.45, 4.45] | [1,892, 3,205] | A>B |
| seed62_screen100 | commitments n (min Σn) | 6,017 | [1,348, 7,233] | 7.50 [1.68, 9.02] | [4,844, 8,047] | A>B |
| seed62_screen100 | charger reservations b | 11,663 | [10,662, 12,878] | 15.64 [14.30, 17.27] | [11,444, 11,878] | A>B |
| seed60_confirm500 | initial fleet x0 | 2,758 | [1,738, 3,568] | 3.25 [2.05, 4.20] | [2,446, 3,102] | A>B |
| seed60_confirm500 | commitments n (min Σn) | 5,172 | [1,808, 5,982] | 6.27 [2.19, 7.26] | [4,864, 5,497] | A>B |
| seed60_confirm500 | charger reservations b | 11,772 | [11,023, 12,581] | 15.52 [14.53, 16.59] | [11,687, 11,856] | A>B |

- Full plan = TS-CVaR; ablations retrained with the lever removed (x0 = 0; Σn fixed at its minimum feasible total; b = 0). Risk-neutral criterion. Denominator: LB of Z(ablated plan).
