# M1.2 GARCH acceptance report

Owner subgate M1.2 met in the explicitly authorized independent Linux environment.
M1 overall remains open. Acceptance follows actual arch execution, not replacement
with the self-written scalar reference. M0 and factor acceptance commits remain
9952baa / 1be966b and 8d8974f respectively.

Required Linux commands (isolated WSL Python):

* `python -m ruff check src tests` -> `All checks passed!`
* `python -m ruff format --check src tests` -> `40 files already formatted`
* `python -m pytest -q -p no:cacheprovider` -> `126 passed in 49.35s`
* `python -m pytest -q tests/test_garch_market.py -m oracle -p no:cacheprovider`
  -> `1 passed, 12 deselected in 2.43s`
* `python scripts/m1_2_arch_pilot.py` -> `ARCH PARAMETER PILOT ACCEPTED`

Logs: results/m1_2/linux_{ruff,format,pytest}_final.txt,
linux_arch_recursion_verified.txt, linux_arch_parameter_pilot.txt.
`python scripts/mutation_check.py` (Windows numerical environment, one thread)
-> `ALL MUTANTS DETECTED`; output: results/m1_2/mutations_initial.txt.
Both omitted-alpha and unsquared-shock GARCH mutations fail independent scalar
recursion assertions for Gaussian and Student cases. Every prior mutant remains
detected. This is not evidence of complete correctness.

Windows full suite failure remains: `1 failed, 124 passed in 130.32s (0:02:10)`;
pandas native offsets/aggregations imports were blocked by Application Control.
No policy was disabled, modified or bypassed. The owner explicitly authorized
existing WSL2/Docker. Ubuntu-24.04 WSL2 was available with Python 3.12.3;
Docker Desktop was also available but not used for validation. Isolated venv:
/home/wibblebonk/.venvs/quantlab-linux-oracle. Linux numerical imports all passed:
numpy 2.5.5, scipy 1.18.1, pandas 3.1.2, statsmodels 0.15.0, arch 9.0.0.
Complete environment and dependency freeze: linux_imports_verified.txt and
linux_dependency_freeze.txt. Requirements are pinned in requirements-linux-oracle.txt.

Additional failures retained: nested shell quoting caused a SyntaxError before
import verification (linux_imports.txt); a Linux full run found the smoke name/stem
mismatch (`1 failed, 125 passed in 56.74s`, linux_pytest.txt). Its name was corrected,
not a statistical criterion. The subsequent complete suite above genuinely passed.
Windows imports remain policy-blocked; Linux is the approved oracle execution path.

Independent arch parameter run: `20261205T174900664493Z_m1_2_arch_parameter_pilot`.
385 independent seeds in each innovation family, 770/770 fits converged. Every
fit attempt is retained in hypotheses.jsonl. Inputs were observed returns only,
with default data-based starting values/backcast; true parameters were used only
by campaign scorers. Mean bias magnitude passed the preregistered bound of mean
reported standard error, a gross-misspecification diagnostic, not unbiasedness.
Coverage below is empirical; nominal 95% is NOT assumed established. In particular,
Student alpha coverage is below nominal with its Wilson interval excluding .95.
These finite-sample arch CIs are not approved as a calibrated research procedure.
No coverage gate was relaxed; the preregistration required reporting these values.

| Innovation | Parameter | Bias | RMSE | Coverage [Wilson 95% CI] |
|---|---|---|---|---|
| gaussian | omega | 3.6863014e-07 | 1.7288694e-06 | 0.9377 [0.9089, 0.9578] |
| gaussian | alpha | -0.0012376358 | 0.013552676 | 0.9351 [0.9059, 0.9556] |
| gaussian | beta | -0.0031807981 | 0.02616156 | 0.9351 [0.9059, 0.9556] |
| student_t | omega | 2.9906771e-07 | 1.6077788e-06 | 0.9299 [0.8999, 0.9514] |
| student_t | alpha | -0.001027605 | 0.014588013 | 0.9195 [0.8880, 0.9427] |
| student_t | beta | -0.0025074196 | 0.025752631 | 0.9299 [0.8999, 0.9514] |

The mean benchmark run `20261205T174029205735Z_m1_2_mean_partial` retained null and planted results through
the shared estimator: both innovation families met the fixed size, coverage and
power criteria. Its historical manifest correctly says arch had not yet executed
at that earlier stage; later evidence is the separate arch run above.

Windows/Linux comparison run: `20261205T174946261954Z_windows_linux_comparison`.
`python scripts/cross_platform_check.py verify ...` ->
`CROSS-PLATFORM OUTPUTS VERIFIED: 14 arrays; rtol 1e-12 atol 1e-14` and
`MAXIMUM ABSOLUTE DIFFERENCE: 0.0`. Source inventories matched. This covers the
recorded seeds/configurations, all current generator families and GARCH variance
states on one physical machine, not universal cross-machine reproducibility.
The old Windows golden hash was unchanged and also passed the Linux full suite.
Comparison arrays are ignored by Git; metadata and hashes are retained.

Arch pilot performance from its manifest: wall 32.194862695 seconds,
CPU 29.739646994 seconds, peak working set 160706560 bytes (Linux ru_maxrss units
converted to bytes). Per-configuration pilot limits were respected. Ledger bias
and RMSE summaries were independently recomputed from all retained attempts;
results/m1_2/ledger_verification.json. Smoke:
20261205T175200330341Z_m1_2_garch_smoke_a5f75d00, verified locally.

Mathematical limits: h0 is deterministic unconditional variance, not a draw from
its stationary distribution. Second moments are constant; reported fourth moments
and squared-return ACF are stationary limits with conditions stated in the spec.
When fourth moments do not exist the labels are null. Research never receives h.
Finite variance predictability does not imply mean predictability. Costs remain
unspecified. No real-market or economic advantage claim.

Linux CI workflow added at .github/workflows/linux-statistical.yml and the existing
matrix installs oracle dependencies. Remote CI: NOT EXECUTED. All local outputs,
Windows failures, exploratory statuses and source hashes are retained.
