import json

import pytest
from calibration_lab import paired


def _rec(env, rep, arm, v, s, true_nulls=20):
    return {
        "environment": env,
        "replication": rep,
        "arms": {arm: {"V": v, "S": s, "true_nulls": true_nulls, "family": 20}},
    }


def _write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def test_paired_counts_discordance_and_event_kind(tmp_path):
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    # Null environment: A errs on reps 0, 1; B errs on rep 1, 2.
    _write(a, [_rec("N1", r, "P", int(r in (0, 1)), 0) for r in range(4)])
    _write(b, [_rec("N1", r, "P", int(r in (1, 2)), 0) for r in range(4)])
    (line,) = paired.compare(a, "P", b, "P")
    assert "FWER" in line and "A=0.500" in line and "B=0.500" in line
    assert "b=1 c=1" in line and "McNemar p=1.000" in line


def test_paired_uses_power_on_alternatives_and_refuses_unpaired(tmp_path):
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    _write(a, [_rec("A1", r, "P", 0, 1, true_nulls=19) for r in range(10)])
    _write(b, [_rec("A1", r, "C", 0, 0, true_nulls=19) for r in range(10)])
    (line,) = paired.compare(a, "P", b, "C")
    assert "power_any" in line and "b=10 c=0" in line and "McNemar p=0.002" in line
    _write(b, [_rec("A1", r, "C", 0, 0, true_nulls=19) for r in range(9)])
    with pytest.raises(SystemExit):
        paired.compare(a, "P", b, "C")
