"""Typed expression trees, a bounded JSON parser and conservative canonicalization."""

import json
import math
from dataclasses import dataclass
from typing import Literal

from quantlab.data.storage import canonical, sha256

MAX_DEPTH = 8
MAX_NODES = 63
MAX_WINDOW = 64
MAX_EXPRESSION_BYTES = 8192
LANGUAGE_VERSION = "m5-expr-v1"


@dataclass(frozen=True, slots=True)
class ValueType:
    unit: str
    axis: Literal["panel", "shared", "scalar"]
    currency: str | None = None

    def __post_init__(self):
        if self.unit not in {
            "price",
            "return",
            "excess",
            "return_risk",
            "excess_risk",
            "yield",
            "score",
            "bool",
        } or self.axis not in {"panel", "shared", "scalar"}:
            raise ValueError("unknown expression type")
        if (self.currency is not None) != (self.unit == "price") or (
            self.currency is not None
            and (
                len(self.currency) != 3
                or not self.currency.isascii()
                or not self.currency.isalpha()
                or not self.currency.isupper()
            )
        ):
            raise ValueError("prices require an explicit three-letter uppercase currency")

    @property
    def dimension(self):
        return self.unit, self.currency


@dataclass(frozen=True, slots=True)
class Expr:
    op: str
    args: tuple["Expr", ...] = ()
    parameter: str | int | float | tuple[int, float] | None = None


@dataclass(frozen=True, slots=True)
class Hypothesis:
    expression: Expr
    horizon: int = 1

    def __post_init__(self):
        if type(self.horizon) is not int or not 1 <= self.horizon <= MAX_WINDOW:
            raise ValueError("predictive horizon must be a positive bounded step")


@dataclass(frozen=True, slots=True)
class Complexity:
    depth: int
    operators: int
    independent_inputs: int
    lookback: int
    work_per_cell: int


@dataclass(frozen=True, slots=True)
class Program:
    root: Expr
    horizon: int
    result: ValueType
    complexity: Complexity
    inputs: tuple[str, ...]
    key: str


_ARITY = {
    "input": 0,
    "constant": 0,
    "neg": 1,
    "add": 2,
    "sub": 2,
    "mul": 2,
    "div": 2,
    "lag": 1,
    "mean": 1,
    "volatility": 1,
    "ewmean": 1,
    "momentum": 1,
    "rank": 1,
    "risk_adjust": 2,
    "spread": 2,
    "gt": 2,
    "where": 3,
}
_AXIS = {"scalar": 0, "shared": 1, "panel": 2}
_WINDOW = {"mean", "volatility", "ewmean", "momentum"}


def expression_object(expr: Expr):
    return [expr.op, expr.parameter, [expression_object(child) for child in expr.args]]


def parse_expression(source: str) -> Expr:
    if len(source.encode("utf-8")) > MAX_EXPRESSION_BYTES:
        raise ValueError("expression exceeds the byte limit")
    count = 0

    def decode(value, depth):
        nonlocal count
        count += 1
        if count > MAX_NODES or depth > MAX_DEPTH:
            raise ValueError("expression exceeds the tree limits")
        if type(value) is not list or len(value) != 3:
            raise ValueError("expected an operation, parameter and argument list")
        op, parameter, args = value
        if (
            type(op) is not str
            or op not in _ARITY
            or type(args) is not list
            or len(args) != _ARITY[op]
        ):
            raise ValueError("unknown operation or argument count")
        if op == "ewmean" and type(parameter) is list:
            parameter = tuple(parameter)
        node = Expr(op, tuple(decode(item, depth + 1) for item in args), parameter)
        _parameter(node)
        return node

    try:
        return decode(json.loads(source), 1)
    except RecursionError as exc:
        raise ValueError("expression exceeds the tree limits") from exc


def _parameter(expr):
    op, parameter = expr.op, expr.parameter
    if op == "input":
        if type(parameter) is not str or not parameter or len(parameter) > 64:
            raise ValueError("input names must be nonempty and bounded")
    elif op == "constant":
        if (
            type(parameter) not in {float, int}
            or abs(parameter) > 1e6
            or not math.isfinite(parameter)
        ):
            raise ValueError("constant must be a finite bounded score")
    elif op == "ewmean":
        if (
            type(parameter) is not tuple
            or len(parameter) != 2
            or type(parameter[0]) is not int
            or not 1 <= parameter[0] <= MAX_WINDOW
            or type(parameter[1]) not in {float, int}
            or not 0 < parameter[1] <= 1
        ):
            raise ValueError("EW mean requires a trailing width and alpha in (0, 1]")
    elif op in (_WINDOW - {"ewmean"}) | {"lag"}:
        lower = 2 if op == "volatility" else 1
        if type(parameter) is not int or not lower <= parameter <= MAX_WINDOW:
            raise ValueError("lag or trailing window must be positive and bounded")
    elif parameter is not None:
        raise ValueError("operation does not accept a parameter")


def _type(expr, children, schema):
    op = expr.op
    if op == "input":
        if expr.parameter not in schema:
            raise ValueError("unknown observable input")
        return schema[expr.parameter]
    if op == "constant":
        return ValueType("score", "scalar")
    axis = max((t.axis for t in children), key=_AXIS.__getitem__)
    a = children[0]
    if op == "where":
        left, right = children[1:]
        if a.unit != "bool" or left.dimension != right.dimension:
            raise ValueError(
                "where requires an observed predicate and dimensionally matching branches"
            )
        return ValueType(left.unit, axis, left.currency)
    if op == "lag":
        return a
    if any(t.unit == "bool" for t in children):
        raise ValueError("numeric operator received a Boolean input")
    if op in {"neg", "mean", "ewmean"}:
        return a
    if op in {"volatility", "momentum"}:
        if a.unit not in {"return", "excess"}:
            raise ValueError("this window requires simple or excess returns")
        return ValueType(a.unit + "_risk", axis) if op == "volatility" else a
    if op == "rank":
        if a.axis != "panel":
            raise ValueError("cross-sectional rank needs a numeric instrument panel")
        return ValueType("score", "panel")
    b = children[1]
    if op == "risk_adjust":
        if a.unit not in {"return", "excess"} or b.unit != a.unit + "_risk":
            raise ValueError("risk adjustment requires a matching return and volatility")
        return ValueType("score", axis)
    if op == "spread":
        if any(t.unit != "yield" or t.axis != "shared" for t in children) or any(
            child.op != "input" for child in expr.args
        ):
            raise ValueError("yield spread requires two shared yield inputs")
        return ValueType("yield", "shared")
    if op == "mul" and "score" in {a.unit, b.unit}:
        unit = b if a.unit == "score" else a
        return ValueType(unit.unit, axis, unit.currency)
    if op == "div" and b.unit == "score":
        return ValueType(a.unit, axis, a.currency)
    if a.dimension == b.dimension and op in {"add", "sub", "gt", "div"}:
        if op in {"gt", "div"}:
            return ValueType("bool" if op == "gt" else "score", axis)
        return ValueType(a.unit, axis, a.currency)
    raise ValueError("incompatible operand dimensions")


def _canonical(expr: Expr, children: tuple[Expr, ...]) -> Expr:
    op, p = expr.op, expr.parameter
    if op == "constant":
        return Expr(op, (), float(p))
    if op == "ewmean":
        return Expr(op, children, (p[0], float(p[1])))
    if op in {"mul", "add"}:
        children = tuple(sorted(children, key=lambda node: canonical(expression_object(node))))
    if op == "neg" and children[0].op == "neg":
        return children[0].args[0]
    if op in {"add", "sub", "mul", "div", "neg"} and all(
        node.op == "constant" for node in children
    ):
        first = children[0].parameter
        second = children[-1].parameter
        if op != "div" or second != 0:
            value = {
                "add": lambda: first + second,
                "sub": lambda: first - second,
                "mul": lambda: first * second,
                "div": lambda: first / second,
                "neg": lambda: -first,
            }[op]()
            if math.isfinite(value) and abs(value) <= 1e6:
                return Expr("constant", (), value)
    return Expr(op, children, p)


def compile_hypothesis(
    hypothesis: Hypothesis, schema: dict[str, ValueType], *, width: int
) -> Program:
    count = 0

    def visit(node, depth):
        nonlocal count
        count += 1
        if depth > MAX_DEPTH or count > MAX_NODES:
            raise ValueError("expression exceeds the tree limits")
        if (
            type(node) is not Expr
            or type(node.op) is not str
            or node.op not in _ARITY
            or type(node.args) is not tuple
            or len(node.args) != _ARITY[node.op]
        ):
            raise ValueError("unknown operation or argument count")
        _parameter(node)
        children = tuple(visit(child, depth + 1) for child in node.args)
        result = _type(node, tuple(t for _, t in children), schema)
        return _canonical(node, tuple(child for child, _ in children)), result

    if type(hypothesis) is not Hypothesis or type(width) is not int or width < 1:
        raise ValueError("invalid hypothesis or panel width")
    expr, result = visit(hypothesis.expression, 1)
    if result.unit == "bool" or result.axis == "scalar":
        raise ValueError("a hypothesis must yield an observable numeric score")

    def measure(node):
        children = [measure(child) for child in node.args]
        inputs = set().union(*(item[4] for item in children))
        if node.op == "input":
            inputs.add(node.parameter)
        extension, work = 0, 1
        if node.op == "lag":
            extension = node.parameter
        elif node.op in _WINDOW:
            work = node.parameter[0] if node.op == "ewmean" else node.parameter
            extension = work - 1
        elif node.op == "rank":
            work = 1 + width.bit_length()
        return (
            1 + max((item[0] for item in children), default=0),
            int(bool(children)) + sum(item[1] for item in children),
            extension + max((item[2] for item in children), default=0),
            work + sum(item[3] for item in children),
            inputs,
        )

    depth, operators, lookback, work, sources = measure(expr)
    source_types = {name: [schema[name].dimension, schema[name].axis] for name in sorted(sources)}
    payload = [LANGUAGE_VERSION, hypothesis.horizon, expression_object(expr), source_types]
    return Program(
        expr,
        hypothesis.horizon,
        result,
        Complexity(depth, operators, len(sources), lookback, work),
        tuple(sorted(sources)),
        sha256(canonical(payload)),
    )
