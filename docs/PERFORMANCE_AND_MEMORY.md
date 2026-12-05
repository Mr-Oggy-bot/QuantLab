# M1 performance and memory evidence ? current accepted subgates

Every number below comes from the named immutable manifest; hypothesis counts
were independently counted from each retained ledger. All campaigns are exploratory.
Peak memory is process working set (Windows) or Linux ru_maxrss converted to bytes;
it is not whole-machine or concurrent-process peak. Missing peaks were not measured.
No final 24 CPU-hour campaign has run. Pilot limits remain 1800 seconds per
configuration; the planned final maximum is not a licence to execute a full design.

| Run ID | Hypotheses | Wall seconds | CPU seconds | Peak bytes |
|---|---|---|---|---|
| 20261205T172203329560Z_m1_1_calibration | 10780 | 254.9834805999999 | 196.375 | 126099456 |
| 20261205T174029205735Z_m1_2_mean_partial | 1540 | 72.40899949999948 | 58.546875 | NOT MEASURED |
| 20261205T174900664493Z_m1_2_arch_parameter_pilot | 770 | 32.19486269499998 | 29.739646994 | 160706560 |
| 20261205T180338166537Z_m1_3_sv_mean_v1 | 2310 | 44.118483548 | 42.129015706000004 | 107126784 |
| 20261205T181651701068Z_m1_4_regime_mean_v1 | 1540 | 25.4207971 | 22.424394821 | 108908544 |
| 20261205T182658006356Z_m1_5_break_mean_v1 | 1540 | 26.965037605000003 | 23.520165118 | 109305856 |
| 20261205T183609516704Z_m1_6_bias_v1 | 1540 | 12.820757175999997 | 9.435630767 | 108990464 |
