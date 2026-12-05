"""Freeze an M5 expression, fit M4 on eligible labels, and emit typed M3 decisions."""

from dataclasses import asdict, dataclass
from datetime import datetime

import numpy as np

from quantlab.backtest.contracts import ExecutionConfig
from quantlab.backtest.intents import DecisionView, NoOrder, TargetAllocation
from quantlab.data.storage import DatasetStore, canonical, sha256
from quantlab.discovery.evaluator import evaluate
from quantlab.discovery.language import Hypothesis
from quantlab.discovery.market import MISSING_REFERENCE, M2Input, MarketData
from quantlab.discovery.search import SearchResult
from quantlab.integration.market import ExecutionMarket
from quantlab.integration.timing import prediction_window, require_execution_horizon
from quantlab.observations import immutable_array
from quantlab.research.alpha import fit_predictive_line
from quantlab.research.portfolio import mean_variance

MODEL = "m4-linear-matched-interval-and-mean-variance-v2"


@dataclass(frozen=True, slots=True)
class ModelFit:
    identity: str
    expression: str
    cutoff: int
    latest_label_available: int
    training_origins: tuple[int, ...]
    instruments: tuple[str, ...]
    coefficients: np.ndarray
    covariance: np.ndarray


@dataclass(frozen=True, slots=True)
class ModelDecision:
    model: str
    fit: str | None
    latest_training_availability_us: int | None
    prediction_time: datetime
    horizon: int
    instruments: tuple[str, ...]
    execution_time: datetime | None
    execution_assumptions: str
    observable_sha256: str | None
    forecast: tuple[float, ...] | None
    allocation: TargetAllocation | None
    abstention: str | None
    label_start: datetime | None
    label_end: datetime | None
    submitted_at: datetime | None
    timing_class: str
    latest_feature_availability_us: int | None


@dataclass(frozen=True, slots=True)
class TemporalInputs:
    store: DatasetStore
    version: str
    dates: tuple[datetime, ...]
    instruments: tuple[str, ...]
    sources: tuple[M2Input, ...]

    @classmethod
    def from_execution(cls, store, market: ExecutionMarket, sources):
        return cls(store, market.dataset_version, market.decisions, market.instruments, sources)

    def through(self, period: int) -> MarketData:
        if not 0 <= period < len(self.dates):
            raise ValueError("decision is outside the registered schedule")
        return MarketData.from_m2(
            self.store,
            self.version,
            self.dates[: period + 1],
            self.instruments,
            self.sources,
            as_of_labels=True,
        )


def fit_expression(
    data: MarketData, hypothesis: Hypothesis, expression: str, *, start: int = 0
) -> ModelFit:
    origin, label = data.predictive_rows(hypothesis.horizon, start=start)
    available = data.predictive_availability(hypothesis.horizon, start=start)
    score = evaluate(hypothesis, data).values[origin]
    mask = np.isfinite(label).all(axis=1) & np.isfinite(data.field("return").values[origin]).all(
        axis=1
    )
    x, y = score[mask], label[mask]
    if len(x) < 3 or not np.isfinite(x).all():
        raise ValueError("predictive fit lacks a complete fixed training cohort")
    coefficients = np.array([fit_predictive_line(x[:, i], y[:, i]) for i in range(x.shape[1])])
    covariance = np.atleast_2d(np.cov(y, rowvar=False))
    if not np.isfinite(covariance).all():
        raise ValueError("training covariance is nonfinite")
    origins = tuple(int(value) for value in data.origins[origin[mask]])
    cutoff = int(data.origins[-1])
    latest = int(available[mask].max())
    if latest > cutoff:
        raise ValueError("training label became available after the fit cutoff")
    digest = sha256(
        canonical(
            [
                MODEL,
                expression,
                hypothesis.horizon,
                data.instruments,
                cutoff,
                origins,
                x.tolist(),
                y.tolist(),
                available[mask].tolist(),
            ]
        )
    )
    return ModelFit(
        digest,
        expression,
        cutoff,
        latest,
        origins,
        data.instruments,
        immutable_array(coefficients),
        immutable_array(covariance),
    )


class ExpressionStrategy:
    name = MODEL

    def __init__(
        self,
        inputs: TemporalInputs,
        market: ExecutionMarket,
        search: SearchResult,
        cutoff_period: int,
        config: ExecutionConfig,
        *,
        risk_aversion: float,
    ):
        if (inputs.version, inputs.dates, inputs.instruments) != (
            market.dataset_version,
            market.decisions,
            market.instruments,
        ):
            raise ValueError("strategy binds to the registered M2/M3 schedule and instruments")
        self._inputs = inputs
        self._sessions = market.periods
        self._config = config
        self._horizon = search.horizon
        require_execution_horizon(self._horizon, config)
        self._risk_aversion = risk_aversion
        self._cutoff = cutoff_period
        sample = inputs.through(cutoff_period)
        if search.eligible_identity != sample.eligible_identity:
            raise ValueError("search did not use the fixed eligible fit-cutoff cohort")
        self.fit = None
        self._hypothesis = None
        self._used_fields = ()
        self._reason = "no comparable discovery candidate"
        self.receipts: list[ModelDecision] = []
        if search.ranked:
            selected = search.ranked[0].program
            if selected.horizon != self._horizon:
                raise ValueError("selected hypothesis differs from the registered search horizon")
            self._hypothesis = Hypothesis(selected.root, selected.horizon)
            self._used_fields = selected.inputs
            try:
                self.fit = fit_expression(
                    sample, self._hypothesis, selected.key, start=search.first_origin
                )
            except (ValueError, np.linalg.LinAlgError) as exc:
                self._reason = str(exc)

    def decide(self, view: DecisionView):
        period, instruments = view.period, view.instruments
        if instruments != self._inputs.instruments or not 0 <= period < len(self._sessions):
            raise ValueError("execution decision differs from the pinned strategy schedule")
        config = self._config
        window = prediction_window(self._sessions, period, self._horizon, config)

        fit, hypothesis = self.fit, self._hypothesis
        forecast = allocation = information = None
        latest_feature = None
        reason = "decision precedes the frozen fit" if period < self._cutoff else self._reason
        if period >= self._cutoff and fit is not None and hypothesis is not None:
            data = self._inputs.through(period)
            information = data.identity
            latest_feature = max(
                (int(data.field(name).availability.max()) for name in self._used_fields),
                default=MISSING_REFERENCE,
            )
            if latest_feature == MISSING_REFERENCE:
                latest_feature = None
            score = evaluate(hypothesis, data).values[-1]
            reason = "expression unavailable for part or all of the portfolio"
            if window.label_end is None:
                reason = "forecast holding interval extends beyond the pinned calendar"
            elif np.isfinite(score).all():
                prediction = fit.coefficients[:, 0] + fit.coefficients[:, 1] * score
                forecast = tuple(map(float, prediction))
                try:
                    target = mean_variance(fit.covariance, prediction, self._risk_aversion)
                except (ValueError, np.linalg.LinAlgError) as exc:
                    reason = f"portfolio optimizer abstained: {exc}"
                else:
                    allocation = TargetAllocation(
                        instruments,
                        tuple(map(float, target.weights)),
                        target.cash,
                        (0.0,) * len(instruments),
                        (1.0,) * len(instruments),
                    )
                    reason = None

        self.receipts.append(
            ModelDecision(
                MODEL,
                None if fit is None or period < self._cutoff else fit.identity,
                None if fit is None or period < self._cutoff else fit.latest_label_available,
                window.decision,
                self._horizon,
                instruments,
                window.execution,
                f"{window.classification}; execution config {canonical(asdict(config)).decode()}",
                information,
                forecast,
                allocation,
                reason,
                window.label_start,
                window.label_end,
                window.decision if allocation is not None else None,
                window.classification,
                latest_feature,
            )
        )
        return NoOrder(reason) if allocation is None else allocation
