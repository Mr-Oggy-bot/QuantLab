"""Adapter to the Codex M6 production engine's committed public API.

Status: **no public calibration API is committed** (checked against integration/m2-m5 at
55af15a on 2026-12-06). This adapter therefore refuses to run. When the API is committed it
will be implemented here by calling only that public API - never by copying production code
and never by substituting the lab's reference procedure.
"""

from __future__ import annotations


class ProductionEngineUnavailable(RuntimeError):
    pass


class ProductionEngine:
    name = "codex_m6_production"
    supports_external_indices = False  # unknown until the API exists
    studentize_modes: tuple[str, ...] = ()

    def __init__(self, *_, **__):
        raise ProductionEngineUnavailable(
            "no committed production M6 calibration API; adapter not implemented (NOT EXECUTED)"
        )
