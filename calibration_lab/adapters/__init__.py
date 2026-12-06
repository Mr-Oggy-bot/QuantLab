"""Adapters between the calibration lab and an M6 falsification engine.

``protocol`` defines what the lab needs from any engine (coordination contract §2).
``reference`` wraps the lab's own oracles: a numerical comparator, never a substitute for
the production procedure. ``production`` is the adapter to Codex's committed public API;
it refuses to run until that API exists. ``fixtures`` and ``conformance`` hold the
hand-calculated and independently generated comparison cases.
"""
