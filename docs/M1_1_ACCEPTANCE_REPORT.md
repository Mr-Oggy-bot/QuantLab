# M1.1 acceptance report

Owner execution subgate M1.1 (heterogeneous factors) met locally. Overall M1
remains open; M1.2 through M1.8 have not started at this gate.
Preregistration commits: 2c07512 (math/design) and 159d55e (campaign schema/failure
recording). Calibration run: `20261205T172203329560Z_m1_1_calibration`.

Required checks, executed this session:

* `python -m ruff check src tests` -> `All checks passed!`
* `python -m ruff format --check src tests` -> `38 files already formatted`
* `python -m pytest -q -p no:cacheprovider` -> `112 passed in 104.46s (0:01:44)`
* `python scripts/mutation_check.py` -> `ALL MUTANTS DETECTED`
* `python scripts/m1_1_pilot.py` -> `CALIBRATION ACCEPTED`

Full outputs: results/m1_1/{ruff,format,pytest,mutations}_final.txt and
pilot_initial.txt. The initial suite also passed; its separate logs are retained.
No tolerance was loosened after observing results. The preregistered covariance
SE derivation was corrected before any factor test execution (D-022).

The pilot evaluated 10780 hypotheses, all retained in hypotheses.jsonl, with
385 replications for each of 28 targeted configurations. All null rejection
counts and all coverage counts were inside the preregistered 99.9% binomial
bands. The T=2520, IC=.10 case rejected in 385/385 replications, Wilson 95% interval
[.9901207581, 1]; its lower bound exceeds the preregistered .8 requirement.
This is evidence about this procedure and these DGP configurations only.
For the T=252 null, the observed rejection rate .0779 is elevated; its ordinary
95% interval excludes .05 even though the wider preregistered gate accepts it.
Keep this result; a separately preregistered follow-up is warranted before broad
size claims. Weak planted effects have low power. No economic claim is made.

Pilot timings and peak from the same manifest: wall 254.9834806 seconds,
CPU 196.375 seconds, Windows peak working set 126099456 bytes. Each case was
within its 1800-second pilot limits. Generation and inference were serial with
one BLAS thread; a separate mutation process overlapped briefly under controlled
concurrency. No final 24 CPU-hour campaign was run.

`results/m1_1/independent_ledger_verification.json` records recomputation of every
case summary and regeneration of the first replication in each case. Ledger
SHA-256 matches the immutable manifest. Factor smoke run:
`20261205T172844399318Z_m1_1_factor_smoke_315da77d`; `verify_run` returned true.
Runs remain exploratory with dirty-tree status and source-file digests; the gate
commit retains the implementation. Official runs reject dirty Git and importing
source from another repository. This is implementation self-verification using
independent calculations, not an independent human audit.

Mutation reasons are explicit in mutations_final.txt: covariance orientation
fails the scalar-loop independent reference; hidden prediction fails the null
IC assertion; future signal alignment fails independent/predictive-mean checks;
future-return research feature fails exact observable pairing; oracle/coefficients
and timestamp exposure fail contract assertions or construction. The coefficient
schema mutation is detected at construction, before feature extraction. Existing
M0 mutants remain detected. Detection does not establish complete correctness.

The estimator uses only asset 0 / signal 0 per replication. N, K and common-loading
strength are nuisance dimensions, not a test of pooled cross-asset inference or
multiple-testing control. The parameter labelled dependence is loading strength,
not an exact pairwise correlation. Matched null/planted configurations use
independent seed ranges; they are not paired-replication comparisons.
Factor recovery is conditional on oracle realized factors, not latent-factor
identification up to rotation. Student residuals are a common-scale multivariate t;
with planted Gaussian predictors the return marginal is a convolution.

All following values trace to the calibration run above. Bias and RMSE are in
asset-0 return units per unit signal. Brackets denote Wilson 95% intervals.

| Case | T | N | K | phi | IC | Innovation | Common loading strength | Rejection rate [CI] | Coverage | Bias | RMSE |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 756 | 5 | 10 | 0.5 | 0.0 | gaussian | 0.3 | 0.0519 [0.0339, 0.0789] | 0.9481 | -3.80358e-06 | 0.000378739 |
| 1 | 252 | 5 | 10 | 0.5 | 0.0 | gaussian | 0.3 | 0.0779 [0.0551, 0.1091] | 0.9221 | -6.90869e-05 | 0.000673339 |
| 2 | 2520 | 5 | 10 | 0.5 | 0.0 | gaussian | 0.3 | 0.0468 [0.0298, 0.0727] | 0.9532 | 1.30814e-06 | 0.000199065 |
| 3 | 756 | 20 | 10 | 0.5 | 0.0 | gaussian | 0.3 | 0.0519 [0.0339, 0.0789] | 0.9481 | 3.72075e-05 | 0.000375243 |
| 4 | 756 | 50 | 10 | 0.5 | 0.0 | gaussian | 0.3 | 0.0390 [0.0238, 0.0633] | 0.9610 | 6.55057e-06 | 0.000349952 |
| 5 | 756 | 5 | 50 | 0.5 | 0.0 | gaussian | 0.3 | 0.0416 [0.0257, 0.0664] | 0.9584 | -2.91554e-05 | 0.000376878 |
| 6 | 756 | 5 | 200 | 0.5 | 0.0 | gaussian | 0.3 | 0.0571 [0.0380, 0.0850] | 0.9429 | -3.38116e-05 | 0.000381735 |
| 7 | 756 | 5 | 10 | 0.0 | 0.0 | gaussian | 0.3 | 0.0597 [0.0401, 0.0880] | 0.9403 | 2.97149e-05 | 0.000381606 |
| 8 | 756 | 5 | 10 | 0.9 | 0.0 | gaussian | 0.3 | 0.0468 [0.0298, 0.0727] | 0.9532 | -2.94393e-05 | 0.000379873 |
| 9 | 756 | 5 | 10 | 0.98 | 0.0 | gaussian | 0.3 | 0.0494 [0.0318, 0.0758] | 0.9506 | 2.78773e-05 | 0.000418476 |
| 10 | 756 | 5 | 10 | 0.5 | 0.02 | gaussian | 0.3 | 0.0909 [0.0661, 0.1238] | 0.9195 | -5.29357e-06 | 0.000388834 |
| 11 | 756 | 5 | 10 | 0.5 | 0.05 | gaussian | 0.3 | 0.3117 [0.2675, 0.3596] | 0.9481 | 6.66843e-06 | 0.000378945 |
| 12 | 756 | 5 | 10 | 0.5 | 0.1 | gaussian | 0.3 | 0.7844 [0.7406, 0.8226] | 0.9636 | -1.88207e-06 | 0.000357532 |
| 13 | 756 | 5 | 10 | 0.5 | 0.0 | student_t | 0.3 | 0.0338 [0.0198, 0.0569] | 0.9662 | 2.65915e-05 | 0.000365228 |
| 14 | 756 | 5 | 10 | 0.5 | 0.0 | gaussian | 0.0 | 0.0468 [0.0298, 0.0727] | 0.9532 | 4.97486e-05 | 0.000312184 |
| 15 | 756 | 5 | 10 | 0.5 | 0.0 | gaussian | 0.8 | 0.0675 [0.0465, 0.0971] | 0.9325 | 2.42315e-05 | 0.000477529 |
| 16 | 252 | 5 | 10 | 0.5 | 0.1 | gaussian | 0.3 | 0.3688 [0.3222, 0.4181] | 0.9429 | 5.74424e-06 | 0.000651167 |
| 17 | 2520 | 5 | 10 | 0.5 | 0.1 | gaussian | 0.3 | 1.0000 [0.9901, 1.0000] | 0.9506 | 5.46589e-06 | 0.000211286 |
| 18 | 756 | 20 | 10 | 0.5 | 0.1 | gaussian | 0.3 | 0.8000 [0.7572, 0.8369] | 0.9506 | -1.65965e-06 | 0.000353909 |
| 19 | 756 | 50 | 10 | 0.5 | 0.1 | gaussian | 0.3 | 0.7948 [0.7516, 0.8321] | 0.9377 | 1.89638e-05 | 0.000388303 |
| 20 | 756 | 5 | 50 | 0.5 | 0.1 | gaussian | 0.3 | 0.8208 [0.7794, 0.8559] | 0.9532 | 1.4827e-05 | 0.000366114 |
| 21 | 756 | 5 | 200 | 0.5 | 0.1 | gaussian | 0.3 | 0.7636 [0.7187, 0.8033] | 0.9455 | -3.83337e-06 | 0.000383009 |
| 22 | 756 | 5 | 10 | 0.0 | 0.1 | gaussian | 0.3 | 0.7974 [0.7544, 0.8345] | 0.9532 | -1.72339e-06 | 0.000362724 |
| 23 | 756 | 5 | 10 | 0.9 | 0.1 | gaussian | 0.3 | 0.7792 [0.7351, 0.8178] | 0.9403 | 1.89985e-05 | 0.000387369 |
| 24 | 756 | 5 | 10 | 0.98 | 0.1 | gaussian | 0.3 | 0.7455 [0.6997, 0.7864] | 0.9662 | 2.37872e-05 | 0.000379846 |
| 25 | 756 | 5 | 10 | 0.5 | 0.1 | student_t | 0.3 | 0.7455 [0.6997, 0.7864] | 0.9455 | -1.66914e-05 | 0.000401615 |
| 26 | 756 | 5 | 10 | 0.5 | 0.1 | gaussian | 0.0 | 0.8052 [0.7627, 0.8417] | 0.9403 | 3.30863e-06 | 0.000312455 |
| 27 | 756 | 5 | 10 | 0.5 | 0.1 | gaussian | 0.8 | 0.7792 [0.7351, 0.8178] | 0.9247 | 1.12717e-05 | 0.000491142 |
