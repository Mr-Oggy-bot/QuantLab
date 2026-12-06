"""Synthetic False Alpha Challenge environments with exact truth relative to an information set.

Timing (docs/MATHEMATICAL_SPECIFICATION.md §1). A candidate value s_{j,t,i} is known at t and
trades into r_{t+1,i}. Generators produce **predictive pairs** directly: row t holds the
signal at t and the return r_{t+1} realised after it. The return is generated *from* the
signal, so no index arithmetic is needed downstream. Cost candidates also use s_{j,t-1},
which is still known at t.

Hypotheses. For candidate j the per-period score is the frozen-direction strategy return
pooled over N instruments, d_{t,j} = (1/N) sum_i s_{j,t,i} r_{t+1,i} (net of costs where the
environment defines costs). Its truth is

    theta_j = E[d_{t,j}]   with information set I_t = {all candidate values up to t}.

H0_j: theta_j <= 0 (no positive expected frozen-direction return); H1_j: theta_j > 0.
Candidates are unit-variance by construction, and nothing is standardised with sample
moments, so the hypothesis uses no future information. theta_j is derived analytically
below; each environment's docstring records the derivation. Monte Carlo agreement is tested.

A candidate's ``mechanism`` names the equivalence class of the true mechanism it represents
(None for pure noise). A rejection of a hypothesis with theta_j <= 0 is a false discovery,
whatever its mechanism label. A true discovery whose mechanism was already discovered in
the same replication is a duplicate.

Assumption classes (``Environment.assumption``):
* ``supported``: strictly stationary, weakly dependent at the bootstrap block scale, with
  finite moments above 2 for the mean CLT. The joint time-index stationary bootstrap of the
  scores is asymptotically valid. These families gate error control.
* ``supported_slow``: valid asymptotically, but convergence is slow (heavy tails or
  persistence). The family gates error control, but its finite-sample size is the object of
  study.
* ``out_of_assumption``: non-stationary (break) or dependent beyond any feasible block length
  (very persistent regimes). **Stress only**: rejection rates are reported and never counted
  as confirmatory error-control evidence.
* ``information_violation``: the statistic uses future information (in-sample demeaning).
  Demonstration only.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

SIGMA = 0.01  # return scale; irrelevant to studentised inference


@dataclass(frozen=True)
class Candidate:
    name: str
    theta: float
    mechanism: str | None = None
    lookback: int = 0
    # 0: the direction is chosen by the sign of the discovery statistic (valid when the score
    # is linear in the position, so -d is the score of the reversed position).
    # +1 / -1: the hypothesis is one-sided as written and must never be sign-flipped. Needed
    # for net-of-cost scores, where -(s r - k|ds|) = -s r + k|ds| turns costs into income
    # and is the score of no tradable strategy (defect found in pilot v1, A5_costs).
    fixed_direction: int = 0


@dataclass(frozen=True)
class Market:
    scores: np.ndarray  # (T, K) predictive-pair scores d_{t,j}
    candidates: tuple[Candidate, ...]
    mechanisms: tuple[str, ...]  # true mechanisms present in the market
    representable: tuple[str, ...]  # mechanisms that at least one candidate represents

    @property
    def theta(self) -> np.ndarray:
        return np.array([c.theta for c in self.candidates])

    @property
    def false_null(self) -> np.ndarray:
        return self.theta > 0


@dataclass(frozen=True)
class Environment:
    name: str
    kind: str  # "null" | "alternative" | "stress"
    assumption: str
    description: str
    generate: Callable[..., Market] = field(repr=False)
    params: dict = field(default_factory=dict)

    @property
    def gates_error_control(self) -> bool:
        return self.kind == "null" and self.assumption in {"supported", "supported_slow"}

    def __call__(
        self, rng: np.random.Generator, periods: int, instruments: int, pool: int
    ) -> Market:
        market = self.generate(rng, periods, instruments, pool, **self.params)
        order = rng.permutation(len(market.candidates))  # no positional information
        return Market(
            market.scores[:, order],
            tuple(market.candidates[i] for i in order),
            market.mechanisms,
            market.representable,
        )


# ------------------------------------------------------------------------------------------
# Building blocks
# ------------------------------------------------------------------------------------------
def _ar1(rng, periods, instruments, phi, innovations=None):
    """Stationary unit-variance AR(1) per instrument, started from its stationary law."""
    e = rng.normal(size=(periods, instruments)) if innovations is None else innovations
    x = np.empty((periods, instruments))
    x[0] = rng.normal(size=instruments)
    c = math.sqrt(1 - phi * phi)
    for t in range(1, periods):
        x[t] = phi * x[t - 1] + c * e[t]
    return x


def _null_candidates(rng, r_next, count, start=0, signal=None):
    """Signals independent of returns: theta = 0 exactly."""
    t, n = r_next.shape
    cols, cands = [], []
    for j in range(count):
        s = rng.normal(size=(t, n)) if signal is None else signal(rng, t, n)
        cols.append((s * r_next).mean(axis=1))
        cands.append(Candidate(f"noise{start + j}", 0.0))
    return cols, cands


def _market(cols, cands, mechanisms=(), representable=()):
    return Market(np.column_stack(cols), tuple(cands), tuple(mechanisms), tuple(representable))


def _planted(rng, periods, instruments, ics):
    """Independent unit-variance signals z_m with r_{t+1} = sigma (sum_m rho_m z_m + c e).

    Cov(z_m, r) = sigma rho_m, so theta(z_m) = sigma rho_m; requires sum rho^2 < 1.
    """
    z = [rng.normal(size=(periods, instruments)) for _ in ics]
    resid = 1 - sum(r * r for r in ics)
    if resid <= 0:
        raise ValueError("planted ICs too large")
    r_next = SIGMA * (
        sum(r * zz for r, zz in zip(ics, z, strict=True))
        + math.sqrt(resid) * rng.normal(size=(periods, instruments))
    )
    return z, r_next


# ------------------------------------------------------------------------------------------
# Null families
# ------------------------------------------------------------------------------------------
def gen_iid_gaussian(rng, periods, instruments, pool):
    """N1. r ~ iid N(0, sigma^2); candidates iid N(0, 1), independent of returns; theta = 0."""
    r_next = SIGMA * rng.normal(size=(periods, instruments))
    return _market(*_null_candidates(rng, r_next, pool))


def gen_factor(rng, periods, instruments, pool, beta=(0.3, 0.8), common=0.3, shared=0.3):
    """N2. Cross-sectionally dependent returns and candidates.

    r_{t+1,i} = sigma (b_i f_t + sqrt(1 - b_i^2) e_{t,i}), with b_i ~ U(beta) drawn per
    replication. Candidates: s_{j,t,i} = sqrt(common) G_t + sqrt(shared) H_{j,t}
    + sqrt(1 - common - shared) u_{j,t,i}. G is shared by all candidates (dependence across
    hypotheses); H is shared across instruments. Candidates are independent of returns, so
    theta = 0. The scores d_{t,j} are dependent across j and heavy through the products G f.
    """
    b = rng.uniform(*beta, size=instruments)
    f = rng.normal(size=(periods, 1))
    r_next = SIGMA * (b * f + np.sqrt(1 - b * b) * rng.normal(size=(periods, instruments)))
    g = rng.normal(size=(periods, 1))
    idio = 1 - common - shared

    def signal(rng, t, n):
        return (
            math.sqrt(common) * g
            + math.sqrt(shared) * rng.normal(size=(t, 1))
            + math.sqrt(idio) * rng.normal(size=(t, n))
        )

    return _market(*_null_candidates(rng, r_next, pool, signal=signal))


def _garch(rng, periods, instruments, alpha, beta, burn=500):
    omega = 1 - alpha - beta
    total = periods + burn
    z = rng.normal(size=(total, instruments))
    h = np.ones(instruments)
    out = np.empty((total, instruments))
    for t in range(total):
        out[t] = np.sqrt(h) * z[t]
        h = omega + alpha * out[t] ** 2 + beta * h
    return out[burn:]


def gen_garch(rng, periods, instruments, pool, alpha=0.08, beta=0.90):
    """N3. GARCH(1,1) returns with unit unconditional variance; candidates independent; theta = 0.

    The fourth moment is finite: (alpha + beta)^2 + 2 alpha^2 = 0.9732 < 1 (Gaussian
    innovations). The scores are martingale differences with clustered variance.
    """
    r_next = SIGMA * _garch(rng, periods, instruments, alpha, beta)
    return _market(*_null_candidates(rng, r_next, pool))


def gen_heavy_tails(rng, periods, instruments, pool, df_returns=3.0, df_signals=4.0):
    """N4. Student-t returns (nu = 3) and signals (nu = 4), scaled to unit variance; theta = 0.

    d = s r has finite variance (independent finite-variance factors) but infinite fourth
    moment, so the studentised mean converges slowly: ``supported_slow``.
    """

    def t_unit(rng, shape, df):
        return rng.standard_t(df, size=shape) * math.sqrt((df - 2) / df)

    r_next = SIGMA * t_unit(rng, (periods, instruments), df_returns)
    return _market(
        *_null_candidates(
            rng, r_next, pool, signal=lambda rng, t, n: t_unit(rng, (t, n), df_signals)
        )
    )


def gen_persistent(rng, periods, instruments, pool, phi=0.98):
    """N5. AR(1) candidates (phi = 0.98, unit variance), iid returns; theta = 0.

    d_t = s_t r_{t+1} is a martingale difference whose variance moves slowly with s_t^2:
    ``supported_slow``.
    """
    r_next = SIGMA * rng.normal(size=(periods, instruments))
    return _market(
        *_null_candidates(rng, r_next, pool, signal=lambda rng, t, n: _ar1(rng, t, n, phi))
    )


def gen_overlapping_horizon(rng, periods, instruments, pool, horizon=5, phi=0.9):
    """N8 (lab 0.4.0). Serially correlated null scores: overlapping multi-period targets.

    Candidates are AR(1) (phi, unit variance) and independent of returns. The target is the
    forward h-period return R_{t,h} = (r_{t+1} + ... + r_{t+h}) / sqrt(h), known only after
    t + h, with r iid N(0, sigma^2). Then theta = E[s_t R_{t,h}] = 0 exactly, but consecutive
    targets overlap, so for 0 <= j < h

        Cov(d_t, d_{t+j}) = phi^j (h - j) / h * sigma^2 / N   (> 0),

    and zero for j >= h. The scores are **not** martingale differences. An iid studentiser
    underestimates Var(theta_hat) by the factor 1 + 2 sum_{j=1}^{h-1} phi^j (h - j) / h; a
    block method needs blocks well beyond h. Class ``supported``: stationary, (h-1)-dependent
    given the signal path, with geometrically decaying signal dependence.
    """
    e = SIGMA * rng.normal(size=(periods + horizon - 1, instruments))
    c = np.vstack([np.zeros((1, instruments)), np.cumsum(e, axis=0)])
    target = (c[horizon:] - c[:-horizon])[:periods] / math.sqrt(horizon)
    return _market(
        *_null_candidates(rng, target, pool, signal=lambda rng, t, n: _ar1(rng, t, n, phi))
    )


def gen_stambaugh(rng, periods, instruments, pool, phi=0.98, corr=-0.9, load=0.8, demean=False):
    """N6. Persistent candidates whose innovations correlate with the next return innovation.

    s_{j,t+1} = phi s_{j,t} + sqrt(1 - phi^2) u_{j,t+1}, with u_j = sqrt(load) U
    + sqrt(1 - load) v_j, and r_{t+1} = sigma (corr U_{t+1} + sqrt(1 - corr^2) e_{t+1}).
    s_t is built from innovations up to t, and r_{t+1} depends only on time-(t+1)
    innovations, so theta_j = E[s_{j,t} r_{t+1}] = 0 exactly. This is the Stambaugh (1999)
    setting.

    ``demean=True`` replaces s_t by s_t - mean(s) over the **whole** sample. That uses future
    information and induces the finite-sample bias of predictive regressions, so it is
    labelled ``information_violation`` and the stated theta (0) is the truth of the *causal*
    hypothesis, not of the biased statistic.
    """
    total = periods + 1
    big_u = rng.normal(size=(total, instruments))
    r_next = SIGMA * (
        corr * big_u[1:] + math.sqrt(1 - corr * corr) * rng.normal(size=(periods, instruments))
    )
    cols, cands = [], []
    for j in range(pool):
        u = math.sqrt(load) * big_u + math.sqrt(1 - load) * rng.normal(size=(total, instruments))
        s = _ar1(rng, total, instruments, phi, innovations=u)[:-1]  # s_t for t = 0..T-1
        if demean:
            s = s - s.mean(axis=0)
        cols.append((s * r_next).mean(axis=1))
        cands.append(Candidate(f"persistent{j}", 0.0))
    return _market(cols, cands)


def gen_redundant_null(rng, periods, instruments, pool, groups=3):
    """N7. Many near-duplicate expressions of a few null latent signals; theta = 0.

    Latents q_g (iid N(0, 1)) are independent of returns. Candidates cycle over
    noisy copies sqrt(l) q + sqrt(1 - l) noise with l in {0.95, 0.8}, sign(q) and
    q^3 / sqrt(15), all unit variance. The hypotheses are strongly dependent in clusters.
    """
    r_next = SIGMA * rng.normal(size=(periods, instruments))
    latents = [rng.normal(size=(periods, instruments)) for _ in range(groups)]
    forms = [
        lambda q, rng: math.sqrt(0.95) * q + math.sqrt(0.05) * rng.normal(size=q.shape),
        lambda q, rng: math.sqrt(0.8) * q + math.sqrt(0.2) * rng.normal(size=q.shape),
        lambda q, rng: np.sign(q),
        lambda q, rng: q**3 / math.sqrt(15.0),
    ]
    cols, cands = [], []
    for j in range(pool):
        g, f = j % groups, (j // groups) % len(forms)
        s = forms[f](latents[g], rng)
        cols.append((s * r_next).mean(axis=1))
        cands.append(Candidate(f"latent{g}_form{f}_{j}", 0.0))
    return _market(cols, cands)


# ------------------------------------------------------------------------------------------
# Stress families (out of assumption; never confirmatory)
# ------------------------------------------------------------------------------------------
def gen_break(rng, periods, instruments, pool, ic=0.10):
    """S1. Sign break at mid-sample: corr(z_t, r_{t+1}) = +ic, then -ic.

    The full-sample average theta(z) is 0, but the process is not stationary and the local
    estimands are +/- sigma ic. The 'null' is ill-defined as a stationary hypothesis.
    """
    z = rng.normal(size=(periods, instruments))
    sign = np.where(np.arange(periods) < periods // 2, 1.0, -1.0)[:, None]
    r_next = SIGMA * (
        sign * ic * z + math.sqrt(1 - ic * ic) * rng.normal(size=(periods, instruments))
    )
    cols, cands = _null_candidates(rng, r_next, pool - 1)
    cols.append((z * r_next).mean(axis=1))
    cands.append(Candidate("break_signal", 0.0, "break"))
    return _market(cols, cands, ("break",), ("break",))


def gen_regime(rng, periods, instruments, pool, stay=0.995, ic_a=0.05, vol_a=2.0):
    """S2. Persistent two-state Markov regimes (expected duration 200 periods).

    State A: volatility vol_a sigma, IC ic_a. State B: volatility sigma, IC ic_b.
    ic_b = -ic_a vol_a makes the unconditional theta = 0.5 sigma (vol_a ic_a + ic_b) = 0.
    The chain is symmetric, so the stationary probabilities are 1/2 and the start is drawn
    from them. Dependence lasts far beyond feasible block lengths: out of assumption.
    """
    ic_b = -ic_a * vol_a
    state = np.empty(periods, int)
    state[0] = rng.integers(2)
    flips = rng.random(periods) > stay
    for t in range(1, periods):
        state[t] = state[t - 1] ^ int(flips[t])
    vol = np.where(state == 0, vol_a, 1.0)[:, None]
    ic = np.where(state == 0, ic_a, ic_b)[:, None]
    z = rng.normal(size=(periods, instruments))
    r_next = SIGMA * vol * (ic * z + np.sqrt(1 - ic * ic) * rng.normal(size=(periods, instruments)))
    cols, cands = _null_candidates(rng, r_next, pool - 1)
    cols.append((z * r_next).mean(axis=1))
    cands.append(Candidate("regime_signal", 0.0, "regime"))
    return _market(cols, cands, ("regime",), ("regime",))


# ------------------------------------------------------------------------------------------
# Alternative families
# ------------------------------------------------------------------------------------------
def gen_single_signal(rng, periods, instruments, pool, ic=0.05):
    """A1. One true signal z with corr(z, r_{t+1}) = ic among pool - 1 nulls.

    theta(z) = sigma ic. The pooled noncentrality is about ic sqrt(N T).
    """
    (z,), r_next = _planted(rng, periods, instruments, [ic])
    cols, cands = _null_candidates(rng, r_next, pool - 1)
    cols.append((z * r_next).mean(axis=1))
    cands.append(Candidate("signal", SIGMA * ic, "signal"))
    return _market(cols, cands, ("signal",), ("signal",))


def gen_interaction(rng, periods, instruments, pool, ic=0.08, offered=True):
    """A2 (offered) / A8 (not offered). r_{t+1} = sigma (ic x1 x2 + sqrt(1 - ic^2) e).

    x1 and x2 are iid N(0, 1), so x1 x2 has unit variance and theta(x1 x2) = sigma ic.
    theta(x1) = E[x1 (ic x1 x2)] sigma = 0, and likewise theta(x2) = 0. The ingredients are
    **true nulls** under the linear frozen-direction hypothesis even though the market is
    predictable. With ``offered=False`` the product is not in the pool: no candidate can
    represent the mechanism.
    """
    x1, x2 = rng.normal(size=(2, periods, instruments))
    r_next = SIGMA * (
        ic * x1 * x2 + math.sqrt(1 - ic * ic) * rng.normal(size=(periods, instruments))
    )
    extra = 3 if offered else 2
    cols, cands = _null_candidates(rng, r_next, pool - extra)
    cols += [(x1 * r_next).mean(axis=1), (x2 * r_next).mean(axis=1)]
    cands += [Candidate("x1", 0.0), Candidate("x2", 0.0)]
    if offered:
        cols.append((x1 * x2 * r_next).mean(axis=1))
        cands.append(Candidate("mul(x1,x2)", SIGMA * ic, "interaction"))
    return _market(cols, cands, ("interaction",), ("interaction",) if offered else ())


def gen_redundant_true(
    rng, periods, instruments, pool, ic=0.05, loads=(1.0, 0.9, 0.8, 0.7, 0.6, 0.5)
):
    """A3. One mechanism z and noisy proxies sqrt(l) z + sqrt(1 - l) eta.

    theta = sigma ic sqrt(l). Every proxy is a true discovery of the same mechanism, so more
    than one confirmed proxy counts as duplicates.
    """
    (z,), r_next = _planted(rng, periods, instruments, [ic])
    cols, cands = _null_candidates(rng, r_next, pool - len(loads))
    for k, lam in enumerate(loads):
        s = math.sqrt(lam) * z + math.sqrt(1 - lam) * rng.normal(size=z.shape)
        cols.append((s * r_next).mean(axis=1))
        cands.append(Candidate(f"proxy{k}", SIGMA * ic * math.sqrt(lam), "z"))
    return _market(cols, cands, ("z",), ("z",))


def gen_incremental(rng, periods, instruments, pool, b1=0.05, b2=0.02, corr=0.6):
    """A4. Two correlated predictors; the second adds a weak incremental mechanism.

    x1, x2 ~ N(0, 1) with corr c. r_{t+1} = sigma (b1 x1 + b2 x2 + s_e e), where
    s_e^2 = 1 - (b1^2 + b2^2 + 2 c b1 b2). Then:
    * theta(x1) = sigma (b1 + c b2), mechanism M1;
    * theta(x2) = sigma (c b1 + b2), mechanism 'M1+M2' (proxy-dominated composite);
    * theta(x2_perp) = sigma b2 sqrt(1 - c^2), with x2_perp = (x2 - c x1) / sqrt(1 - c^2) the
      population residual. Mechanism M2, the incremental one. The residualisation uses the
      known population coefficient, so it is part of the hypothesis expression, not estimated.
    """
    x1 = rng.normal(size=(periods, instruments))
    x2 = corr * x1 + math.sqrt(1 - corr * corr) * rng.normal(size=(periods, instruments))
    s_e = math.sqrt(1 - (b1 * b1 + b2 * b2 + 2 * corr * b1 * b2))
    r_next = SIGMA * (b1 * x1 + b2 * x2 + s_e * rng.normal(size=(periods, instruments)))
    perp = (x2 - corr * x1) / math.sqrt(1 - corr * corr)
    cols, cands = _null_candidates(rng, r_next, pool - 3)
    cols += [(x * r_next).mean(axis=1) for x in (x1, x2, perp)]
    cands += [
        Candidate("x1", SIGMA * (b1 + corr * b2), "M1"),
        Candidate("x2", SIGMA * (corr * b1 + b2), "M1+M2"),
        Candidate("x2_perp_x1", SIGMA * b2 * math.sqrt(1 - corr * corr), "M2"),
    ]
    return _market(cols, cands, ("M1", "M2"), ("M1", "M2"))


def gen_costs(rng, periods, instruments, pool, ic=0.05, kappa=0.06, phi_fast=0.0, phi_slow=0.95):
    """A5. Net-of-cost hypotheses: d = s_t r_{t+1} - kappa sigma |s_t - s_{t-1}|.

    For a stationary unit-variance AR(1), Var(s_t - s_{t-1}) = 2 (1 - phi), so
    E|delta s| = sqrt(4 (1 - phi) / pi), and theta_net = sigma (ic - kappa E|delta s|).
    * fast (phi = 0):    sigma (0.05 - 0.06 * 1.1284) = -0.0177 sigma: predictability that
      **vanishes after costs** (gross true, net false);
    * slow (phi = 0.95): sigma (0.05 - 0.06 * 0.2523) = +0.0349 sigma: survives costs;
    * nulls (phi = 0):   -0.0677 sigma.

    Every candidate is one-sided (``fixed_direction = +1``: long the signal as defined). The
    null H0: theta_net <= 0 is composite and the noise candidates sit strictly inside it, so
    their rejection rate is expected to be far below alpha.
    """
    total = periods + 1

    def unit_ar(phi):
        return _ar1(rng, total, instruments, phi)

    fast, slow = unit_ar(phi_fast), unit_ar(phi_slow)
    r_next = SIGMA * (
        ic * fast[1:]
        + ic * slow[1:]
        + math.sqrt(1 - 2 * ic * ic) * rng.normal(size=(periods, instruments))
    )

    def net(s_all):
        s, prev = s_all[1:], s_all[:-1]
        return (s * r_next - kappa * SIGMA * np.abs(s - prev)).mean(axis=1)

    def mean_abs_delta(phi):
        return math.sqrt(4 * (1 - phi) / math.pi)

    cols, cands = [], []
    for j in range(pool - 2):
        cols.append(net(unit_ar(phi_fast)))
        cands.append(
            Candidate(
                f"noise{j}",
                -kappa * SIGMA * mean_abs_delta(phi_fast),
                lookback=1,
                fixed_direction=1,
            )
        )
    cols += [net(fast), net(slow)]
    cands += [
        Candidate("fast_signal_net", SIGMA * (ic - kappa * mean_abs_delta(phi_fast)), "fast", 1, 1),
        Candidate("slow_signal_net", SIGMA * (ic - kappa * mean_abs_delta(phi_slow)), "slow", 1, 1),
    ]
    return _market(cols, cands, ("fast", "slow"), ("fast", "slow"))


def gen_mixture(rng, periods, instruments, pool, ic=0.05, mechanisms=3):
    """A6. Several independent true mechanisms among many nulls (non-trivial FDR denominator)."""
    z, r_next = _planted(rng, periods, instruments, [ic] * mechanisms)
    cols, cands = _null_candidates(rng, r_next, pool - mechanisms)
    names = []
    for m, zz in enumerate(z):
        cols.append((zz * r_next).mean(axis=1))
        cands.append(Candidate(f"mechanism{m}", SIGMA * ic, f"m{m}"))
        names.append(f"m{m}")
    return _market(cols, cands, names, names)


def gen_outside_grammar(rng, periods, instruments, pool, ic=0.10, phi=0.9):
    """A7. Returns load on a hidden AR(1) state that no candidate can express.

    r_{t+1} = sigma (ic h_t + sqrt(1 - ic^2) e). Every offered candidate is independent of
    h, so theta = 0 for all candidates. The market is predictable, but not from this
    information set. The correct outcome is 'no discovery', not 'unpredictable market'.
    """
    h = _ar1(rng, periods, instruments, phi)
    r_next = SIGMA * (ic * h + math.sqrt(1 - ic * ic) * rng.normal(size=(periods, instruments)))
    return _market(*_null_candidates(rng, r_next, pool), mechanisms=("hidden_state",))


# ------------------------------------------------------------------------------------------
# Registry
# ------------------------------------------------------------------------------------------
def _env(name, kind, assumption, gen, description, **params):
    return Environment(name, kind, assumption, description, gen, params)


ENVIRONMENTS: dict[str, Environment] = {
    e.name: e
    for e in [
        _env(
            "N1_iid_gaussian",
            "null",
            "supported",
            gen_iid_gaussian,
            "iid Gaussian returns and signals",
        ),
        _env(
            "N2_factor",
            "null",
            "supported",
            gen_factor,
            "factor returns, cross-correlated hypotheses",
        ),
        _env("N3_garch", "null", "supported", gen_garch, "GARCH(1,1) returns"),
        _env(
            "N4_heavy_tails",
            "null",
            "supported_slow",
            gen_heavy_tails,
            "Student-t(3) returns, t(4) signals",
        ),
        _env(
            "N5_persistent", "null", "supported_slow", gen_persistent, "AR(1) phi=0.98 predictors"
        ),
        _env(
            "N6_stambaugh",
            "null",
            "supported_slow",
            gen_stambaugh,
            "persistent predictors, corr(u_j, e) = -0.80",
        ),
        _env(
            "N7_redundant",
            "null",
            "supported",
            gen_redundant_null,
            "near-duplicate null expressions",
        ),
        _env(
            "N8_overlapping_horizon",
            "null",
            "supported",
            gen_overlapping_horizon,
            "overlapping 5-period targets, AR(1) 0.9 signals: autocorrelated null scores",
        ),
        _env("S1_break", "stress", "out_of_assumption", gen_break, "sign break at mid-sample"),
        _env("S2_regime", "stress", "out_of_assumption", gen_regime, "persistent Markov regimes"),
        _env(
            "S3_stambaugh_insample_demeaned",
            "stress",
            "information_violation",
            gen_stambaugh,
            "N6 with full-sample demeaning (future information)",
            demean=True,
        ),
        _env(
            "A1_weak", "alternative", "supported", gen_single_signal, "one signal, IC 0.02", ic=0.02
        ),
        _env(
            "A1_moderate",
            "alternative",
            "supported",
            gen_single_signal,
            "one signal, IC 0.05",
            ic=0.05,
        ),
        _env(
            "A1_strong",
            "alternative",
            "supported",
            gen_single_signal,
            "one signal, IC 0.10",
            ic=0.10,
        ),
        _env(
            "A2_interaction",
            "alternative",
            "supported",
            gen_interaction,
            "hidden x1*x2 interaction, offered",
        ),
        _env(
            "A3_redundant_true",
            "alternative",
            "supported",
            gen_redundant_true,
            "six proxies of one mechanism",
        ),
        _env(
            "A4_incremental",
            "alternative",
            "supported",
            gen_incremental,
            "weak incremental predictor",
        ),
        _env(
            "A5_costs", "alternative", "supported", gen_costs, "net-of-cost: fast signal vanishes"
        ),
        _env("A6_mixture", "alternative", "supported", gen_mixture, "three mechanisms among nulls"),
        _env(
            "A7_outside_grammar",
            "alternative",
            "supported",
            gen_outside_grammar,
            "hidden state not expressible",
        ),
        _env(
            "A8_interaction_not_offered",
            "alternative",
            "supported",
            gen_interaction,
            "x1*x2 mechanism, product not offered",
            offered=False,
        ),
    ]
}
