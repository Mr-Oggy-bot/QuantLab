"""Independent M6 statistical calibration laboratory (Claude track).

This package is deliberately separate from ``src/quantlab``. It is a set of reference
oracles, synthetic truth specifications and an evaluation harness. Its job is to try to
falsify the reliability of the production M6 falsification engine (Codex track). It is not
a competing production engine: nothing in ``src/`` imports it. It depends only on numpy and
scipy.
"""

LAB_VERSION = "0.3.0"  # 0.2.0: fixed directions (A5), mechanism filter; 0.3.0: studentize
