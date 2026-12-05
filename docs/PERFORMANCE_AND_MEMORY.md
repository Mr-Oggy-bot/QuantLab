# M1 performance and memory evidence

Every number below traces to its immutable manifest and retained path/fit ledger.
The final read-only audit verified raw ledger hashes and counted **25410 evaluation records**
across 11 campaigns: mean hypotheses, parameter-fit attempts and independent resampled paths.
These units are distinct; the historical m1_review artifact's field named hypotheses
should be read as evaluation records for mixed campaign types. All runs are exploratory.

Peak memory is process working set (Windows) or Linux ru_maxrss converted to bytes,
not whole-machine/concurrent-process peak. Missing peaks were not measured.
BLAS/OpenMP threads were capped at one. Pilot limits are 1800 CPU/wall seconds per
configuration. No final 24 CPU-hour campaign or exhaustive Cartesian design ran.
The 2 GB allocation guard is retained; passing small pilots is not a 16 GB stress test.

| Run ID | Evaluation records | Wall seconds | CPU seconds | Peak bytes |
|---|---|---|---|---|
| 20261205T172203329560Z_m1_1_calibration | 10780 | 254.983481 | 196.375000 | 126099456 |
| 20261205T174029205735Z_m1_2_mean_partial | 1540 | 72.408999 | 58.546875 | NOT MEASURED |
| 20261205T174900664493Z_m1_2_arch_parameter_pilot | 770 | 32.194863 | 29.739647 | 160706560 |
| 20261205T180338166537Z_m1_3_sv_mean_v1 | 2310 | 44.118484 | 42.129016 | 107126784 |
| 20261205T181651701068Z_m1_4_regime_mean_v1 | 1540 | 25.420797 | 22.424395 | 108908544 |
| 20261205T182658006356Z_m1_5_break_mean_v1 | 1540 | 26.965038 | 23.520165 | 109305856 |
| 20261205T183609516704Z_m1_6_bias_v1 | 1540 | 12.820757 | 9.435631 | 108990464 |
| 20261205T190112885153Z_m1_7_exact_dependence_v1 | 770 | 18.156466 | 15.249393 | 111489024 |
| 20261205T190125285707Z_m1_7_bootstrap_mean_v1 | 1540 | 17.631948 | 14.177719 | 107872256 |
| 20261205T191414872818Z_m1_8_cost_economics_v1 | 1540 | 19.695101 | 16.260074 | 108793856 |
| 20261205T192707710875Z_m1_final_volatility_acf_v1 | 1540 | 47.259797 | 43.157036 | 108441600 |

Source: results/m1_final/evidence_audit.json and experiments/<run_id>/manifest.json.
Full regression: python -m pytest -q -p no:cacheprovider -> 200 passed in 80.77s (0:01:20),
results/m1_final/pytest.txt. Runtime excludes shell startup as specified in each log.

The M2 result for immutable local datasets and as-of query cost is recorded in
[M2 performance report](M2_PERFORMANCE_REPORT.md).
