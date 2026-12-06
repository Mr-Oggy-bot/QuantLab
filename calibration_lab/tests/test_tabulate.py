"""The tabulator only formats recorded numbers; check the pooled count and n/a handling."""

import json

from calibration_lab import tabulate as tb
from calibration_lab.metrics import wilson


def _arm(fwer, reps=100, power=None):
    return {
        "fwer": fwer,
        "fwer_wilson95": list(wilson(round(fwer * reps), reps)),
        "replications": reps,
        "abstention_rate": 0.0,
        "ineligible_rate": 0.0,
        "duplicate_rate": 0.0,
        "power_any": power,
        "power_any_wilson95": None if power is None else [0.0, 1.0],
        "power_average": power,
        "fdr": 0.0,
        "fdr_mc_se": 0.0,
        "mechanism_recovery": None,
        "simultaneous_coverage": 1.0,
        "replications_with_false_null_frozen": 0,
    }


def test_pooled_fwer_sums_counts_over_gating_nulls_only(tmp_path):
    def env(kind, gates, fwer):
        return {
            "kind": kind,
            "assumption": "supported" if gates else "out_of_assumption",
            "gates_error_control": gates,
            "arms": {a: _arm(fwer) for a in tb.ARMS},
        }

    summary = {
        "N_a": env("null", True, 0.05),
        "N_b": env("null", True, 0.07),
        "S_x": env("stress", False, 0.50),  # must not enter the pooled count
        "A_y": {
            "kind": "alternative",
            "assumption": "supported",
            "gates_error_control": False,
            "arms": {a: _arm(0.0) for a in tb.ARMS},
        },
    }
    manifest = {
        "run_id": "r",
        "commit": "c",
        "clean": True,
        "confirmatory": False,
        "config": {
            "stage": "pilot",
            "replications": 100,
            "instruments": 1,
            "pool": 2,
            "arm": {
                "frozen": 1,
                "discovery": 10,
                "gap": 0,
                "assessment": 10,
                "draws": 9,
                "mean_block": 1.0,
            },
        },
    }
    (tmp_path / "summary.json").write_text(json.dumps(summary))
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    text = "\n".join(tb.tables(tmp_path))
    assert "D     12/200 = 0.0600" in text
    assert "pany=n/a[n/a]" in text
