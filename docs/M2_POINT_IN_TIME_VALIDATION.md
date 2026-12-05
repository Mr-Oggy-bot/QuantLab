# M2 point-in-time validation

The paired synthetic run `20261205T205712505913Z_m2_alignment_v1` used the
[committed preregistration](../campaigns/m2_alignment_v1/prereg.toml) at `72e98f9`.
The [manifest](../experiments/codex_m2/20261205T205712505913Z_m2_alignment_v1/manifest.json),
[run output](../results/codex_m2/20261205T205713Z/campaign.txt) and
[branch ledger](../experiments/codex_m2/ledger.jsonl) pin the dataset version,
raw receipt, decision criteria, measurements and hypothesis outcomes.

The fixture publishes an original macro value by each decision. The next day,
when the return is realized, it publishes a revision whose value equals the
return's sign. A latest-vintage join by reference date leaks that sign into
the previous day's decision. The point-in-time join restricts the same records
to those available at each decision. The benchmark uses an unchanged series.

| Alignment / signal | Pearson IC | OLS slope | Mean signed simple return | Conditional p-value |
|---|---:|---:|---:|---:|
| Naive revised candidate | 1.0 | 0.010 | 0.010 | 0.02857 |
| Point-in-time candidate | 0.0 | 0.000 | 0.000 | 1.00000 |
| Benchmark | 0.5 | 0.005 | 0.005 | 0.48571 |

All three intercepts were zero. The benchmark moved from second to first when
the candidate used eligible vintages. The naive p-value shows apparent
significance. The revised signal was constructed from the labels, so the
fixed-signal exchangeability assumption is invalid for it. The exact oracle
matched enumeration. Under the registered null, 2 of 70 assignments rejected
at the registered threshold. Both of the two registered extreme alternatives
rejected. These finite-design checks concern the sign fixture and its conditional
test. Market time series require separate calibration and return evidence.

To reproduce, install the checkout at `72e98f9`, start with a clean worktree,
and run `python scripts/m2_campaign.py`. The runner appends a new campaign receipt
and pins any newly generated dataset under `datasets/cache/codex_m2`. Compare
the dataset version, measurements and rankings to the recorded manifest. Run
IDs, timestamps and performance measurements are specific to each execution.
