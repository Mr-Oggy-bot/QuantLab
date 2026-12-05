"""Vectorized causal evaluation of typed programs, with explicit missingness."""

from dataclasses import dataclass

import numpy as np
from scipy.stats import rankdata

from quantlab.discovery.language import Hypothesis, Program, compile_hypothesis
from quantlab.discovery.market import MISSING_REFERENCE, MarketData
from quantlab.observations import immutable_array


@dataclass(frozen=True, slots=True)
class Evaluation:
    values: np.ndarray
    invalid_operations: int


def evaluate(hypothesis: Hypothesis, data: MarketData) -> Evaluation:
    program = compile_hypothesis(hypothesis, data.schema, width=len(data.instruments))
    return _execute(program, data)


def _execute(program: Program, data: MarketData) -> Evaluation:
    shape = (len(data.origins), len(data.instruments))
    failures = 0

    def visit(node):
        nonlocal failures
        op = node.op
        if op == "input":
            return np.broadcast_to(data.field(node.parameter).values, shape)
        if op == "constant":
            return np.full(shape, node.parameter, dtype=float)
        children = tuple(visit(child) for child in node.args)
        a = children[0]
        old = np.logical_and.reduce([np.isfinite(item) for item in children])
        if op == "lag":
            out = np.full(shape, np.nan)
            out[node.parameter :] = a[: -node.parameter]
            return out
        if op in {"mean", "volatility", "ewmean", "momentum"}:
            window = node.parameter[0] if op == "ewmean" else node.parameter
            out = np.full(shape, np.nan)
            if window > shape[0]:
                return out
            frames = np.lib.stride_tricks.sliding_window_view(a, window, axis=0)
            observed = np.isfinite(frames).all(axis=-1)
            if op == "mean":
                values = frames.mean(axis=-1)
            elif op == "volatility":
                values = frames.std(axis=-1)
            elif op == "ewmean":
                weights = (1 - node.parameter[1]) ** np.arange(window - 1, -1, -1)
                values = np.einsum("tnw,w->tn", frames, weights / weights.sum())
            else:
                # Input dimensional validation distinguishes total from excess returns.
                kind = _expression_unit(node, data)
                values = (
                    frames.sum(axis=-1)
                    if kind == "excess"
                    else np.where(
                        (frames >= -1).all(axis=-1), np.prod(1 + frames, axis=-1) - 1, np.nan
                    )
                )
            failures += int(np.count_nonzero(observed & ~np.isfinite(values)))
            out[window - 1 :] = np.where(observed & np.isfinite(values), values, np.nan)
            return out
        if op == "rank":
            out = np.full(shape, np.nan)
            if shape[1] > 1:
                eligible = old.all(axis=1) & (np.ptp(a, axis=1) > 0)
                out[eligible] = (rankdata(a[eligible], axis=1) - 1) / (shape[1] - 1)
                failures += int(np.count_nonzero(old.all(axis=1) & ~eligible)) * shape[1]
            return out
        if op == "neg":
            result = -a
        elif op == "where":
            return np.where(np.isfinite(a), np.where(a != 0, children[1], children[2]), np.nan)
        else:
            b = children[1]
            if op in {"div", "risk_adjust"}:
                valid = (b != 0) if op == "div" else (b > 0)
                result = np.divide(a, b, out=np.full(shape, np.nan), where=valid)
            elif op == "gt":
                result = (a > b).astype(float)
            elif op == "add":
                result = a + b
            elif op == "mul":
                result = a * b
            else:
                result = a - b
                if op == "spread":
                    left, right = (data.field(arg.parameter).references for arg in node.args)
                    if left is None or right is None:
                        raise ValueError("yield spread requires reference timestamps")
                    result = np.where((left == right) & (left != MISSING_REFERENCE), result, np.nan)
        good = np.isfinite(result)
        failures += int(np.count_nonzero(old & ~good))
        return np.where(old & good, result, np.nan)

    with np.errstate(over="ignore", invalid="ignore", divide="ignore", under="ignore"):
        values = visit(program.root)
    return Evaluation(immutable_array(values), failures)


def _expression_unit(node, data):
    return compile_hypothesis(
        Hypothesis(node), data.schema, width=len(data.instruments)
    ).result.unit
