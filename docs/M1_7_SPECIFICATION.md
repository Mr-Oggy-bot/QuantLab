# M1.7 separate resampling gates ? owner approved before execution

Prerequisite M1.6 6ee77ed and explicit owner approval of D-040. Original cutoff
criterion is preserved in ACCEPTANCE_CRITERIA and M1_7_GATE_PROPOSAL; it is replaced
because geometric continuation has no finite lag cutoff, and moving blocks have
finite-source offset/end effects. No other gate is weakened.

Politis, D. N. and Romano, J. P. (1994), The Stationary Bootstrap, Journal of the
American Statistical Association 89(428), 1303?1313. DOI
https://doi.org/10.1080/01621459.1994.10476870 . Publisher metadata/abstract verified.
The following conditional finite-source derivation is explicit project algebra.

Stationary bootstrap: initial index uniform on n values; at each step restart
uniformly with p=1/L, otherwise continue modulo n. Lengths are geometric on
1,2,..., P(B>=k)=(1-p)^(k-1). For fixed centered source x, no restart over h steps
has probability q^h and pairs i with i+h modulo n; at least one restart makes the
endpoint independent/uniform, contributing zero. Thus exact conditional covariance
is q^h*gamma_circular(h). This is not zero generically beyond L. Joint assets use
one index path. Independent predictors remove source/predictor coupling, not all
return-history relationships. Source covariance is retained at lag zero in expectation.

Classic moving blocks: starts uniform 0..n-L, integer L<=n, fixed boundaries in
target time. Offset means m_j and same-block lag products are separately enumerated;
cross-block expectation is m_j*m_k. Weight by exact target-position counts. This
is a separate finite-source lag-product criterion, not a stationary covariance
formula or an exact short-lag preservation assertion.

R=385 from worst-case binomial 95% halfwidth .05 is a common pilot replication
budget; it does not alone guarantee covariance precision. Each path is the unit
of MC uncertainty: compute its lag-product/hazard/frequency metrics, then SEM from
385 independent path-level values. Never count dependent observations within a path
as independent replications. Covariance calibration uses T=32768, n=257, L=8 and
lags 0,1,4,8,16. Require SEM <=.0025*max source marginal variance for every covariance
cell, so 7 SEM <=1.75% of that variance; this precision cap prevents an arbitrarily
wide seven-SE pass. Seven SEM is a conservative simulator guard across many cells,
not an exact Gaussian tail guarantee or a recommended research significance rule.
Deterministic analytical tests and mutations are essential complements.

Separate checks: stationary covariance formula; moving finite-source lag-product
oracle. Geometric survival event rates and restart probability are measured per
independent path; uniform restart-index frequencies use per-path ratios conditional
on flags. Validate circular wrapping, common multi-asset indices, constants (ACF
undefined for zero variance), L=1, L=n for moving blocks and very large stationary L.
Deterministic stubs force exact wrap/restart/index boundary behavior.

Mutations must detect: 10% incorrect mean block length/restart probability,
fixed-length substitution for geometric restarts, broken circular wrapping,
moving wrong block lengths and desynchronized asset indices. Known defects must
not be hidden by the 7-SEM guard; exact tests catch discrete semantic violations.
Source/predictor null/power pilot separately uses fixed 99.9% binomial bands and
planted-power lower Wilson bound >=.8, R=385. Per configuration CPU/wall<=1800s,
serial BLAS=1; conservative 2GB array guard. No real source used or licensed.
Interfaces accept supplied return arrays without file access for a future approved
real-data extension; resampled real returns are never called a universal null.
