"""Exact portfolio ledger: replays an explicit event list with rational arithmetic.

Conventions (docs/M3_EXECUTION_SPECIFICATION.md, restated independently):
* a fill of ``qty`` shares at execution price ``px`` with explicit fee ``fee`` moves cash by
  ``-qty*px - fee``; the implicit cost is already inside ``px``;
* a dividend ``d`` per share pays ``q*d`` to cash and is applied before a same-day split;
* a split ``k`` multiplies shares by ``k``; cash is unchanged;
* NAV = cash + sum(q_i * mark_i).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction


def exact(x) -> Fraction:
    """Exact rational value of a float or decimal string (no decimal rounding)."""
    return Fraction(x)


@dataclass
class Ledger:
    cash: Fraction
    shares: list[Fraction]
    fees: Fraction = Fraction(0)
    dividends: Fraction = Fraction(0)
    traded_notional: Fraction = Fraction(0)
    log: list[tuple] = field(default_factory=list)

    @classmethod
    def start(cls, cash, n: int) -> Ledger:
        return cls(exact(cash), [Fraction(0)] * n)

    def fill(self, asset: int, qty, px, fee=0) -> None:
        qty, px, fee = exact(qty), exact(px), exact(fee)
        self.cash -= qty * px + fee
        self.shares[asset] += qty
        self.fees += fee
        self.traded_notional += abs(qty) * px
        self.log.append(("fill", asset, qty, px, fee))

    def dividend(self, asset: int, per_share) -> None:
        paid = self.shares[asset] * exact(per_share)
        self.cash += paid
        self.dividends += paid
        self.log.append(("dividend", asset, paid))

    def split(self, asset: int, factor) -> None:
        self.shares[asset] *= exact(factor)
        self.log.append(("split", asset, exact(factor)))

    def nav(self, marks) -> Fraction:
        return self.cash + sum(
            (q * exact(m) for q, m in zip(self.shares, marks, strict=True)), Fraction(0)
        )
