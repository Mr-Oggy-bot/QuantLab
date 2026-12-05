"""Deliberately simple exact-arithmetic reference for portfolio accounting (M3.5).

Independence rules (tested by ``test_oracle_does_not_import_engine``):
* imports nothing from ``quantlab.backtest``; written from the text of
  docs/M3_EXECUTION_SPECIFICATION.md, not from engine code;
* every quantity is a 60-significant-digit ``decimal.Decimal`` (floats convert exactly;
  each operation rounds at ~1e-60 relative, far below float64's 1.1e-16). Exact
  ``Fraction`` arithmetic was tried first and abandoned: denominators compound every
  period and a 60-period, 4-asset run did not finish within 120 s;
* plain nested loops over periods and assets, state in dicts/lists, no numpy maths.

It takes an *exogenous* target-weight schedule (decision period → weights or None),
so it never calls a strategy. The engine uses one float-only deviation: when the cash
constraint binds it scales buys by (1 − 4ε) to guarantee nonnegative float cash. The
oracle uses the exact factor, so agreement is expected to ~1e-15 relative, not bitwise.
"""

from __future__ import annotations

import math
from decimal import Decimal, localcontext

PRECISION = 60
ONE = Decimal(1)
ZERO = Decimal(0)
NOISE = Decimal("1e-12")  # spec §4: |dq*P| <= 1e-12 * NAV is not an order


def _q(x):
    return x if isinstance(x, Decimal) else Decimal(float(x))


def _floor_lot(x, lot):
    if lot == 0:
        return x
    return Decimal(math.floor(x / lot)) * lot


def oracle_backtest(*args, **kwargs):
    """See :func:`_oracle_backtest`; evaluated under a 60-digit decimal context."""
    with localcontext() as ctx:
        ctx.prec = PRECISION
        return _oracle_backtest(*args, **kwargs)


def _oracle_backtest(
    close,
    schedule,
    *,
    fixed_fee,
    proportional_rate,
    half_spread_rate,
    volatility_rate,
    impact_coefficient,
    liquidity_notional,
    initial_cash,
    timing="close",
    delay=1,
    open_=None,
    dividend=None,
    split_factor=None,
    tradable=None,
    reference_close=None,
    lot_size=0.0,
    participation_cap=1.0,
):
    """Replay the spec in exact arithmetic. Arrays are nested sequences [t][i].

    ``schedule`` maps decision period -> sequence of N weights, or None (no order).
    ``liquidity_notional`` entries may be math.inf (unlimited).
    Returns a dict of per-period lists of Decimals and a list of fill dicts.
    """
    T, N = len(close), len(close[0])
    P = [[_q(close[t][i]) for i in range(N)] for t in range(T)]
    OPN = None if open_ is None else [[_q(open_[t][i]) for i in range(N)] for t in range(T)]
    D = [[_q(dividend[t][i]) if dividend is not None else ZERO for i in range(N)] for t in range(T)]
    K = [
        [_q(split_factor[t][i]) if split_factor is not None else ONE for i in range(N)]
        for t in range(T)
    ]
    TR = [
        [bool(tradable[t][i]) if tradable is not None else True for i in range(N)] for t in range(T)
    ]
    lot = _q(lot_size)
    cap = _q(participation_cap)
    if timing == "next_open" and OPN is None:
        raise ValueError("next_open requires opens")

    cash = _q(initial_cash)
    hold = [ZERO] * N
    basis = [ZERO] * N  # average cost per share
    realized = ZERO
    fee_total = ZERO
    div_total = ZERO
    pending = []  # list of [fill_period, decision_period, [dq_i]]
    out = {
        k: [] for k in ("nav", "cash", "positions", "realized", "unrealized", "fees", "dividends")
    }
    fills = []

    def fill_batch(t, decision, dq_list, mids):
        nonlocal cash, realized, fee_total
        price = [ZERO] * N
        want = [ZERO] * N
        for i in range(N):
            dq = dq_list[i]
            if dq == 0 or not TR[t][i]:
                continue
            m = mids[i]
            size = abs(dq)
            L = liquidity_notional[t][i]
            if not math.isinf(L):
                Lq = _q(L)
                limit = _floor_lot(cap * Lq / m, lot)
                size = min(size, limit)
            if dq < 0:
                size = min(size, hold[i])
            if size == 0:
                continue
            impact = ZERO
            if not math.isinf(L) and L > 0:
                impact = _q(impact_coefficient[t][i]) * size * m / _q(L)
            sgn = 1 if dq > 0 else -1
            price[i] = m * (1 + sgn * (_q(half_spread_rate[t][i]) + impact))
            want[i] = sgn * size

        def fee(i, size):
            r = _q(proportional_rate[t][i]) + _q(volatility_rate[t][i])
            return _q(fixed_fee[t][i]) + size * mids[i] * r

        def book(i, dq, x, f):
            nonlocal cash, realized, fee_total
            if dq > 0:
                basis[i] = (hold[i] * basis[i] + dq * x) / (hold[i] + dq)
                hold[i] += dq
            else:
                realized += (-dq) * (x - basis[i])
                hold[i] += dq
                if hold[i] == 0:
                    basis[i] = ZERO
            cash -= dq * x + f
            fee_total += f
            fills.append(dict(decision=decision, period=t, asset=i, qty=dq, price=x, fee=f))

        for i in range(N):
            if want[i] < 0:
                f = fee(i, -want[i])
                if cash + (-want[i]) * price[i] - f < 0:
                    continue
                book(i, want[i], price[i], f)
        buys = [i for i in range(N) if want[i] > 0]
        if buys:
            fixed = sum((_q(fixed_fee[t][i]) for i in buys), ZERO)
            var = sum(
                (
                    want[i]
                    * (
                        price[i]
                        + mids[i] * (_q(proportional_rate[t][i]) + _q(volatility_rate[t][i]))
                    )
                    for i in buys
                ),
                ZERO,
            )
            if fixed + var <= cash:
                lam = ONE
            elif cash > fixed and var > 0:
                lam = (cash - fixed) / var
            else:
                lam = ZERO
            nav_fill = cash + sum((hold[i] * mids[i] for i in range(N)), ZERO)
            for i in buys:
                size = _floor_lot(want[i] * lam, lot)
                if size * mids[i] <= NOISE * nav_fill:
                    size = ZERO
                if size > 0:
                    book(i, size, price[i], fee(i, size))

    for t in range(T):
        # OPEN: dividends on shares held at previous close, then splits
        for i in range(N):
            income = hold[i] * D[t][i]
            cash += income
            div_total += income
        for i in range(N):
            hold[i] *= K[t][i]
            basis[i] /= K[t][i]
        for b in pending:
            b[2] = [b[2][i] * K[t][i] for i in range(N)]
        if timing == "next_open":
            for b in [b for b in pending if b[0] == t]:
                pending.remove(b)
                fill_batch(t, b[1], b[2], OPN[t])
        else:
            for b in [b for b in pending if b[0] == t]:
                pending.remove(b)
                fill_batch(t, b[1], b[2], P[t])
        # DECISION at close t
        if t in schedule and schedule[t] is not None:
            w = [_q(x) for x in schedule[t]]
            nav = cash + sum((hold[i] * P[t][i] for i in range(N)), ZERO)
            proj = list(hold)
            for b in pending:
                for i in range(N):
                    proj[i] += b[2][i]
            dq = []
            for i in range(N):
                d = w[i] * nav / P[t][i] - proj[i]
                if abs(d) * P[t][i] <= NOISE * nav:
                    d = ZERO
                d = (1 if d > 0 else -1) * _floor_lot(abs(d), lot) if d != 0 else ZERO
                dq.append(d)
            if any(d != 0 for d in dq):
                f_t = t + delay + (1 if timing == "next_open" else 0)
                if f_t < T:
                    if timing == "close" and f_t == t:
                        fill_batch(t, t, dq, P[t])
                    else:
                        pending.append([f_t, t, dq])
        nav = cash + sum((hold[i] * P[t][i] for i in range(N)), ZERO)
        out["nav"].append(nav)
        out["cash"].append(cash)
        out["positions"].append(list(hold))
        out["realized"].append(realized)
        out["unrealized"].append(sum((hold[i] * (P[t][i] - basis[i]) for i in range(N)), ZERO))
        out["fees"].append(fee_total)
        out["dividends"].append(div_total)
    out["fills"] = fills
    return out
