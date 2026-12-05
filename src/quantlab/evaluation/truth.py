"""Versioned information-relative truth, with explicit unresolved states."""

import math
from dataclasses import dataclass
from enum import StrEnum

REGISTRY_VERSION = "1.0.0"


class Category(StrEnum):
    MARGINAL = "marginal_statistical"
    INCREMENTAL = "incremental_statistical"
    GROSS = "gross_economic"
    NET = "net_economic"


class Status(StrEnum):
    ANALYTICAL = "analytically_established"
    NUMERICAL = "numerically_approximated"
    EMPIRICAL = "empirically_estimated"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True)
class Truth:
    hypothesis: str
    category: Category
    information: tuple[str, ...]
    baseline: tuple[str, ...]
    status: Status
    holds: bool | None
    explanation: str
    horizon: int = 1

    def __post_init__(self):
        if self.status == Status.UNRESOLVED and self.holds is not None:
            raise ValueError("unresolved truth cannot have binary label")
        if self.status != Status.UNRESOLVED and self.holds is None:
            raise ValueError("established truth requires a label")


@dataclass(frozen=True)
class DGPTruthSpecification:
    generator: str
    version: str
    observable_variables: tuple[str, ...]
    latent_variables: tuple[str, ...]
    information_filtration: str
    available_predictors: tuple[str, ...]
    prediction_horizon: str
    decision_timestamp: str
    execution_timestamp: str
    conditional_expectation: str
    conditional_variance: str
    predictive_dependencies: str
    transaction_cost_model: str
    identification_assumptions: str


SPECIFICATIONS = {
    "cost_liquidity": DGPTruthSpecification(
        "cost_liquidity",
        "1.0.0",
        ("returns", "signals", "current executable quotes"),
        ("future liquidity path", "liquidity change date"),
        "F_t includes current available quotes, never future fill conditions",
        ("signals_t", "returns_through_t", "current quotes"),
        "return horizon one after actual fill",
        "close t",
        "close t+delay; earn return_(t+delay+1)",
        "underlying planted conditional mean",
        "underlying planted conditional variance",
        "execution delays attenuate signal covariance; costs may remove net advantage",
        "fixed currency fee + absolute notional * (proportional + half spread + volatility rate)",
        "controlled currency-notional model, no empirical impact/capacity/financing claims",
    ),
    "bootstrap_market": DGPTruthSpecification(
        "bootstrap_market",
        "1.0.0",
        ("returns", "independent signals"),
        ("source array", "resampling indices", "restart flags"),
        "observable return/signal history; source indices not research features",
        ("signals_t", "returns_through_t"),
        "one period",
        "close t",
        "position for (t,t+1]",
        "beta*s_t plus resampled-return history conditional mean",
        "finite-source conditional mixture",
        "independent signals remove predictor coupling; return-lag dependence may remain",
        "costs unspecified; net unresolved",
        "synthetic fixed source; joint common index path; not a universal null",
    ),
    "correlated_predictive": DGPTruthSpecification(
        "correlated_predictive",
        "1.0.0",
        ("returns", "signals"),
        ("u innovations", "v innovations", "beta"),
        "F_t=sigma(r_u,s_u:u<=t)",
        ("signals_t", "returns_through_t"),
        "one period",
        "close t",
        "position for (t,t+1]",
        "mu+beta*x_t",
        "sigma_u^2",
        "beta drives genuine prediction; correlated current innovations alone do not",
        "costs unspecified; net unresolved",
        (
            "stationary Gaussian AR predictor, iid joint Gaussian innovations, "
            "intercept OLS bias identity"
        ),
    ),
    "structural_break": DGPTruthSpecification(
        "structural_break",
        "1.0.0",
        ("returns", "signals"),
        ("breakpoints", "parameter paths", "innovation family"),
        "F_t=sigma(observable history); breakpoint schedule excluded from research API",
        ("signals_t", "returns_through_t"),
        "one period",
        "close t",
        "position for (t,t+1]",
        "mu[t+1]+C[t+1]*s_t",
        "B[t+1] Q[t+1] B[t+1]' + diag(d[t+1]^2)",
        "time-varying direct signal and persistent-signal inherited return dependence",
        "costs unspecified; net unresolved",
        "deterministic hidden schedule; independent innovations; common factor dimension",
    ),
    "regime_market": DGPTruthSpecification(
        "regime_market",
        "1.0.0",
        ("returns", "signals"),
        ("regimes", "regime age", "coefficients"),
        "F_t=sigma(observable history); latent regimes excluded",
        ("signals_t", "returns_through_t"),
        "one period",
        "close t",
        "position for (t,t+1]",
        "posterior predictive mixture of state/age conditional means",
        "within-state covariance plus posterior between-state mean variation",
        (
            "direct/state-dependent signals may cancel marginally; "
            "persistent regimes convey indirect information"
        ),
        "costs unspecified; net truth unresolved",
        (
            "known-parameter forward oracle exact for decay=1; "
            "state-age filtering otherwise unresolved"
        ),
    ),
    "stochastic_volatility": DGPTruthSpecification(
        "stochastic_volatility",
        "1.0.0",
        ("returns", "signals"),
        ("log variance", "Gaussian leverage driver"),
        "observable F_t=sigma(r_u,s_u:u<=t); not latent state",
        ("signals_t", "returns_through_t"),
        "one period",
        "close t",
        "position for (t,t+1]",
        "mu+c*s_t,0",
        "E[exp(x_next)|observable F_t]; latent-state formula is a different filtration",
        "volatility dependent; zero conditional mean when mu=c=0",
        "costs unspecified; net unresolved",
        "stationary Gaussian log variance; fresh return shock independent of current log variance",
    ),
    "garch_market": DGPTruthSpecification(
        "garch_market",
        "1.0.0",
        ("returns", "signals"),
        ("variance state", "standardized shocks"),
        "F_t=sigma(r_u,s_u:u<=t); deterministic known h0",
        ("signals_t", "returns_through_t"),
        "one period",
        "close t",
        "position for (t,t+1]",
        "mu+c*s_t,0",
        "omega+alpha*epsilon_t^2+beta*h_t, recursively identified at true parameters",
        "variance predictable; mean zero when mu=c=0",
        "unspecified costs; net unresolved",
        "alpha,beta>=0; alpha+beta<1; innovations independent over time",
    ),
    "null_market": DGPTruthSpecification(
        "null_market",
        "0.1.0",
        ("returns", "signals"),
        ("innovation shocks",),
        "F_t=sigma(r_u,s_u:u<=t)",
        ("signals_t", "returns_through_t"),
        "one period",
        "close t",
        "position for (t,t+1]",
        "mu",
        "sigma^2 R",
        "none for centered returns",
        "none; net economic truth unresolved",
        "independent return innovations over time and independent signal streams",
    ),
    "planted_signal": DGPTruthSpecification(
        "planted_signal",
        "0.1.0",
        ("returns", "signals"),
        ("innovation shocks", "s_-1"),
        "F_t=sigma(r_u,s_u:u<=t)",
        ("signals_t", "returns_through_t"),
        "one period",
        "close t",
        "position for (t,t+1]",
        "mu+sigma*rho*s_t,k*",
        "sigma^2(1-rho^2)R",
        "direct signal and inherited return-lag information",
        "none; net economic truth unresolved",
        "independent AR signals and residual shocks",
    ),
    "factor_market": DGPTruthSpecification(
        "factor_market",
        "1.0.0",
        ("returns", "signals"),
        ("common factors", "idio shocks", "s_-1"),
        "F_t=sigma(r_u,s_u:u<=t); realized factors not observed",
        ("signals_t", "returns_through_t"),
        "one period",
        "close t",
        "position for (t,t+1]",
        "mu + C*s_t,0",
        "B Q B' + diag(d^2)",
        "cross-sectional shocks do not create temporal mean prediction",
        "none; net economic truth unresolved",
        "Q positive definite; fresh factors independent of F_t",
    ),
}


def planted_truth(
    rho,
    phi,
    predictor,
    category=Category.MARGINAL,
    baseline=(),
    sigma=1.0,
    zero_costs_explicit=False,
):
    if not (
        all(math.isfinite(v) for v in (rho, phi, sigma))
        and -1 < rho < 1
        and 0 <= phi < 1
        and sigma > 0
    ):
        raise ValueError("truth query outside stationary parameter domain")
    info = (predictor,)
    if category in (Category.GROSS, Category.NET):
        if predictor != "linear_signal_rule" or (
            category == Category.NET and not zero_costs_explicit
        ):
            return Truth(
                predictor,
                category,
                info,
                tuple(baseline),
                Status.UNRESOLVED,
                None,
                "Requires specified rule, benchmark and execution costs",
            )
        return Truth(
            predictor,
            category,
            info,
            tuple(baseline),
            Status.ANALYTICAL,
            sigma * rho > 0,
            "E[s_t r_(t+1)] = sigma*rho; zero benchmark; explicit zero costs if net",
        )
    if category == Category.MARGINAL and predictor in ("planted_signal", "return_lag"):
        value = rho if predictor == "planted_signal" else rho * rho * phi
        return Truth(
            predictor,
            category,
            info,
            (),
            Status.ANALYTICAL,
            value != 0,
            (
                "Nonzero covariance establishes conditional-mean dependence; "
                "zero follows from DGP independence"
            ),
        )
    if (
        category == Category.INCREMENTAL
        and predictor == "return_lag"
        and baseline == ("planted_signal",)
    ):
        return Truth(
            predictor,
            category,
            info,
            baseline,
            Status.ANALYTICAL,
            False,
            "Fresh residual independent of full F_t; signal already determines conditional mean",
        )
    if (
        category == Category.INCREMENTAL
        and predictor == "planted_signal"
        and baseline == ("return_lag",)
    ):
        return Truth(
            predictor,
            category,
            info,
            baseline,
            Status.ANALYTICAL,
            rho != 0,
            "Signal has fresh nondegenerate innovation and |rho|,|phi|<1",
        )
    return Truth(
        predictor,
        category,
        info,
        tuple(baseline),
        Status.UNRESOLVED,
        None,
        "No established result for this hypothesis and information set",
    )
