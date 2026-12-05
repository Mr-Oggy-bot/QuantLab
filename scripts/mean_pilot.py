"""Execute an explicit preregistration through the shared mean benchmark."""

import os

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
from pathlib import Path
import sys
from quantlab.evaluation.mean_pilot import run_mean_pilot

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    accepted, _ = run_mean_pilot(Path(sys.argv[1]), root)
    sys.exit(0 if accepted else 1)
