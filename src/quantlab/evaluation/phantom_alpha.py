"""Phantom Alpha campaign (M3.8): per-seed backtests and preregistered paired analysis."""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from quantlab.backtest import BacktestEngine, ExecutionConditions, ExecutionConfig
from quantlab.backtest import metrics as M
from quantlab.backtest.adapters import panel_from_synthetic
from quantlab.backtest.defects import (
    CostOmissionEngine,
    LookAheadEngine,
    retrospective_weight_returns,
)
from quantlab.backtest.inference import naive_mean_test, newey_west_mean_test
from quantlab.backtest.strategies import EqualWeight, ReturnMomentum, SignalTilt
from quantlab.evaluation.calibration import wilson_interval
from quantlab.reproducibility.config import NullMarketConfig, PlantedSignalConfig
from quantlab.simulation import generate

STRATEGIES = {
    "equal_weight": EqualWeight,
    "signal_tilt_k0": lambda: SignalTilt(0),
    "return_momentum": ReturnMomentum,
}
VARIANTS = ("correct", "look_ahead", "cost_omission", "instantaneous", "retrospective_weights")


def _one_sided(test):
    if math.isnan(test.statistic):
        return math.nan
    # two-sided p -> one-sided for H1: mean > 0
    return test.p_value / 2 if test.statistic > 0 else 1 - test.p_value / 2


def path_metrics(net, gross, turnover, costs, nav, initial, periods_per_year):
    nw, naive = newey_west_mean_test(net), naive_mean_test(net)
    return dict(
        ann_mean=M.annualized_arithmetic_mean(net, periods_per_year),
        sharpe=M.sharpe_ratio(net, periods_per_year),
        ann_return=M.annualized_return(net, periods_per_year),
        turnover=M.average_turnover(turnover),
        ann_cost=float(periods_per_year * np.mean(costs)),
        max_drawdown=M.max_drawdown(nav, initial),
        nw_one_sided_p=_one_sided(nw),
        naive_one_sided_p=_one_sided(naive),
        gross_nw_two_sided_p=newey_west_mean_test(gross).p_value,
        gross_naive_two_sided_p=naive_mean_test(gross).p_value,
    )


def run_seed(spec: dict, seed: int) -> list[dict]:
    """All (dgp, strategy, variant) backtests for one seed (common random numbers)."""
    P = spec["periods_per_year"]
    ec = spec["execution_conditions"]
    records = []
    for dgp_name, raw in spec["dgps"].items():
        cfg = (NullMarketConfig if raw["generator"] == "null_market" else PlantedSignalConfig)(
            **raw
        )
        market = generate(cfg, seed)
        panel = panel_from_synthetic(market)
        cond = ExecutionConditions.constant(
            *panel.close.shape,
            fixed_fee=ec["fixed_fee"],
            proportional_rate=ec["proportional_rate"],
            half_spread_rate=ec["half_spread_rate"],
            volatility_rate=ec["volatility_rate"],
            impact_coefficient=ec["impact_coefficient"],
        )
        base = ExecutionConfig(delay=1, initial_cash=spec["initial_cash"])
        instant = ExecutionConfig(delay=0, initial_cash=spec["initial_cash"])
        for s_name, factory in STRATEGIES.items():
            runs = {
                "correct": BacktestEngine(panel, cond, base).run(factory()),
                "look_ahead": LookAheadEngine(panel, cond, base).run(factory()),
                "cost_omission": CostOmissionEngine(panel, cond, base).run(factory()),
                "instantaneous": BacktestEngine(panel, cond, instant).run(factory()),
            }
            for variant in VARIANTS:
                res = runs["correct" if variant == "retrospective_weights" else variant]
                prev = np.concatenate([[res.initial_cash], res.nav[:-1]])
                if variant == "retrospective_weights":
                    net = retrospective_weight_returns(res, panel)
                    nav = res.initial_cash * np.cumprod(1 + net)
                else:
                    net, nav = res.returns(), res.nav
                costs = (res.fees + res.implicit_costs) / prev
                gross = res.holding_pnl / prev
                rec = dict(
                    seed=seed,
                    dgp=dgp_name,
                    strategy=s_name,
                    variant=variant,
                    data_hashes=market.content_hashes(),
                    **path_metrics(net, gross, res.turnover, costs, nav, res.initial_cash, P),
                )
                records.append(rec)
    return records


def paired_test(diffs, direction: str = "greater") -> dict:
    d = np.asarray(diffs, dtype=float)
    n = len(d)
    mean, sd = float(d.mean()), float(d.std(ddof=1))
    se = sd / math.sqrt(n)
    if se == 0:
        t = math.inf if mean > 0 else (-math.inf if mean < 0 else math.nan)
    else:
        t = mean / se
    p_greater = float(stats.t.sf(t, n - 1)) if not math.isnan(t) else math.nan
    p_less = float(stats.t.cdf(t, n - 1)) if not math.isnan(t) else math.nan
    q = stats.t.ppf(0.995, n - 1)
    return dict(
        n=n,
        mean=mean,
        sd=sd,
        se=se,
        t=t,
        p_greater=p_greater,
        p_less=p_less,
        ci99=(mean - q * se, mean + q * se),
        direction=direction,
    )


def decide(test: dict, alpha: float) -> str:
    favourable = test["p_greater"] if test["direction"] == "greater" else test["p_less"]
    adverse = test["p_less"] if test["direction"] == "greater" else test["p_greater"]
    if favourable < alpha:
        return "supported"
    if adverse < alpha:
        return "contradicted"
    return "inconclusive"


def kendall_tau(a, b) -> float:
    """Kendall tau-a between two score vectors over the same items (no tie correction)."""
    n = len(a)
    s = 0
    for i in range(n):
        for j in range(i + 1, n):
            s += np.sign(a[i] - a[j]) * np.sign(b[i] - b[j])
    return float(s / (n * (n - 1) / 2))


def table(records: list[dict]) -> dict:
    out: dict = {}
    for r in records:
        out.setdefault((r["dgp"], r["strategy"], r["variant"]), {})[r["seed"]] = r
    return out


def analyse(spec: dict, records: list[dict]) -> dict:
    tab = table(records)
    seeds = sorted({r["seed"] for r in records})
    prim = spec["primary_hypotheses"]
    alpha = 0.05 / len(prim)
    primary = []
    for h in prim:
        metric, s = h["metric"], h["strategy"]
        if h["id"] == "H5":
            a, b = tab[("planted", s, "correct")], tab[("null", s, "correct")]
        else:
            a, b = tab[(h["dgp"], s, h["variant"])], tab[(h["dgp"], s, "correct")]
        test = paired_test([a[k][metric] - b[k][metric] for k in seeds], h["direction"])
        primary.append(dict(hypothesis=h, alpha=alpha, decision=decide(test, alpha), **test))
    secondary = {}
    for dgp in spec["dgps"]:
        for s in STRATEGIES:
            for v in VARIANTS[1:]:
                key = f"{dgp}/{s}/{v}"
                secondary[key] = {
                    m: paired_test(
                        [tab[(dgp, s, v)][k][m] - tab[(dgp, s, "correct")][k][m] for k in seeds],
                        "two_sided",
                    )
                    for m in ("sharpe", "ann_mean", "turnover", "ann_cost")
                }
    levels = {}
    for (dgp, s, v), rows in tab.items():
        vals = [rows[k] for k in seeds]
        levels[f"{dgp}/{s}/{v}"] = {
            m: float(np.mean([x[m] for x in vals]))
            for m in ("ann_mean", "sharpe", "turnover", "ann_cost", "max_drawdown")
        }
        for test in ("nw", "naive"):
            hits = sum(x[f"{test}_one_sided_p"] < 0.05 for x in vals)
            levels[f"{dgp}/{s}/{v}"][f"{test}_positive_discovery"] = dict(
                count=int(hits), rate=hits / len(vals), wilson95=wilson_interval(hits, len(vals))
            )
    size = {}
    lo, hi = stats.binom.ppf([0.0005, 0.9995], len(seeds), 0.05)
    for s in STRATEGIES:
        rows = tab[("null", s, "correct")]
        for test in ("nw", "naive"):
            hits = sum(rows[k][f"gross_{test}_two_sided_p"] < 0.05 for k in seeds)
            size[f"{s}/{test}"] = dict(
                rejections=int(hits),
                rate=hits / len(seeds),
                wilson95=wilson_interval(hits, len(seeds)),
                band=(int(lo), int(hi)),
                within_band=bool(lo <= hits <= hi),
            )
    ranking = {}
    names = list(STRATEGIES)
    for dgp in spec["dgps"]:
        for v in VARIANTS:
            firsts = dict.fromkeys(names, 0)
            taus = []
            for k in seeds:
                sc = [tab[(dgp, s, v)][k]["sharpe"] for s in names]
                ref = [tab[(dgp, s, "correct")][k]["sharpe"] for s in names]
                firsts[names[int(np.argmax(sc))]] += 1
                taus.append(kendall_tau(sc, ref))
            ranking[f"{dgp}/{v}"] = dict(
                first_place_share={s: c / len(seeds) for s, c in firsts.items()},
                mean_kendall_tau_vs_correct=float(np.mean(taus)),
            )
    return dict(
        primary=primary, secondary=secondary, levels=levels, gross_size=size, ranking=ranking
    )
