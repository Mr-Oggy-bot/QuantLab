"""Integration-specific fault injections in disposable source copies."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST = ROOT / "tests/integration/test_m2_m5.py"
SOURCE = ROOT / "src"

# The evidence column names an independently computed result each mutant must violate.
MUTANTS = (
    (
        "off_by_one_session",
        "integration/market.py",
        "enumerate(sessions[1:])",
        "enumerate(sessions[1:], start=1)",
        "test_event_clock_and_instrument_order",
        "First executable session has period zero after the reference session.",
    ),
    (
        "future_label",
        "discovery/market.py",
        "or row.clock.availability > dates[-1]",
        "or False",
        "test_causal_m5_fit_and_revision",
        "A label published eight hours after the close enters at the next decision.",
    ),
    (
        "instrument_mapping",
        "integration/market.py",
        "instrument_ids=instruments,",
        "instrument_ids=instruments[::-1],",
        "test_event_clock_and_instrument_order",
        "The declared column ID must correspond to its raw bars and split/dividend amounts.",
    ),
    (
        "unknown_actions_as_absent",
        "data/temporal.py",
        'raise Unavailable("corporate action coverage is unavailable for the return interval")',
        "coverage = [current]",
        "test_missing_inputs_refused[action_coverage-coverage]",
        "Absence of actions requires a covering receipt, even for zero dividends and unit splits.",
    ),
    (
        "silent_renormalization",
        "backtest/intents.py",
        "magnitude = 0.0",
        "if residual != 0:\n        return AllocationAudit(target, instruments, "
        'tuple(w * budget / gross for w in weights[::-1]), residual, 0, "rounded", True)\n'
        "    magnitude = 0.0",
        "test_allocation_roundoff_repair_and_box",
        "Normalizing every weight moves a position fixed by equal lower and upper bounds.",
    ),
    (
        "abstention_liquidates",
        "backtest/engine.py",
        "elif isinstance(decision, (NoOrder, CancelPending)):\n                        w = None",
        "elif isinstance(decision, (NoOrder, CancelPending)):\n"
        "                        w = np.zeros(n)",
        "test_pending_instructions_distinct_and_cash_guard",
        "No new order preserves the pending buy and the shares acquired upon filling it.",
    ),
    (
        "double_costs",
        "backtest/accounting.py",
        "return float(ctx.fixed_fee[i]) + size * float(ctx.mid[i]) * rate",
        "return 2 * (float(ctx.fixed_fee[i]) + size * float(ctx.mid[i]) * rate)",
        "test_pending_instructions_distinct_and_cash_guard",
        "A $100 account, $55 fill and $2 fee buy 98/55 shares and end the fill with NAV $98.",
    ),
    (
        "pending_ignores_cash",
        "backtest/accounting.py",
        "scale = (available - fixed) / variable * CASH_SAFETY",
        "scale = 1.0",
        "test_pending_instructions_distinct_and_cash_guard",
        "Two split-adjusted shares plus fixed fee cost $112; a $100 account cannot pay it.",
    ),
    (
        "forward_filled_price",
        "integration/market.py",
        "    index = TemporalIndex(records)",
        """    records = list(records)
    seen = {
        (row.series, row.clock.observation): row for row in records if isinstance(row, PriceBar)
    }
    for previous, current in pairwise(sessions):
        for instrument in instruments:
            if (instrument, current.closes) not in seen:
                last = seen[instrument, previous.closes]
                row = last.model_copy(update={
                    "clock": last.clock.model_copy(update={"observation": current.closes,
                        "event": current.closes, "availability": current.closes,
                        "publication": current.closes}),
                    "previous_close": previous.closes, "start": current.opens,
                    "open": last.close, "high": last.close, "low": last.close,
                })
                seen[instrument, current.closes] = row
                records.append(row)
    index = TemporalIndex(records)""",
        "test_missing_inputs_refused[bar-execution price]",
        "Replacing an absent scheduled price with the previous close invents an executable mark.",
    ),
    (
        "future_revision",
        "data/temporal.py",
        "if row.clock.availability <= self.decision:",
        'if row.clock.availability <= self.decision or row.kind == "macro":',
        "test_causal_m5_fit_and_revision",
        "A future revision changes a value at its reference date only after its publication.",
    ),
    (
        "latent_observable_boundary",
        "integration/synthetic.py",
        "if type(data) is not Observations:",
        "if False:",
        "test_macro_snapshot_and_latent_inputs_refused",
        "A producer-shaped object that also carries hidden state must never enter the adapter.",
    ),
    (
        "sealed_discovery_boundary",
        "discovery/search.py",
        "if type(data) is not MarketData or type(ledger) is not Ledger:",
        "if type(ledger) is not Ledger:",
        "test_macro_snapshot_and_latent_inputs_refused",
        "Discovery refuses the forged sealed carrier before it invokes its accessor.",
    ),
)


def main():
    detected = 0
    for name, path, old, new, test, expected in MUTANTS:
        print(f"{name}: {expected}", flush=True)
        with tempfile.TemporaryDirectory(prefix="quantlab-integration-mutant-") as scratch:
            root = Path(scratch)
            shutil.copytree(SOURCE, root / "src", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copy(TEST, root / TEST.name)
            source = root / "src/quantlab" / path
            code = source.read_text(encoding="utf-8")
            if code.count(old) != 1:
                raise ValueError(f"mutation {name} requires exactly one matching location")
            modified = code.replace(old, new, 1)
            compile(modified, str(source), "exec")
            source.write_text(modified, encoding="utf-8")
            process = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", f"{TEST.name}::{test}"],
                cwd=root,
                env={**os.environ, "PYTHONPATH": str(root / "src")},
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=90,
                check=False,
            )
            failed = process.returncode == 1 and "1 failed" in process.stdout
            detected += int(failed)
            print(process.stdout.rstrip())
            print("DETECTED" if failed else "UNVERIFIED OR SURVIVED", name)
    print(f"INTEGRATION MUTANTS DETECTED: {detected}/{len(MUTANTS)}")
    return int(detected != len(MUTANTS))


if __name__ == "__main__":
    raise SystemExit(main())
