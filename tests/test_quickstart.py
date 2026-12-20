"""Replay the README examples through the installed command-line interface."""

import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("market", ["planted_signal", "null_market"])
def test_quickstart(tmp_path: Path, market: str) -> None:
    root = Path(__file__).resolve().parents[1]
    config = root / "configs" / f"m0_{market}_smoke.toml"
    cli = [sys.executable, "-m", "quantlab"]
    subprocess.run(
        [*cli, "run", str(config), "--no-data", "--experiments-dir", str(tmp_path)],
        cwd=root,
        check=True,
    )
    (manifest,) = tmp_path.glob("*/manifest.json")
    result = subprocess.run(
        [*cli, "verify", str(manifest)], cwd=root, capture_output=True, text=True
    )
    print(result.stdout)
    assert result.returncode == 0, result.stderr or result.stdout
    assert result.stdout.strip().endswith("VERIFIED")
}
