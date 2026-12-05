"""Audit-suite configuration: bind to the extracted subject and expose the reference oracles."""

import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))  # makes ``reference`` importable; it never imports quantlab


def pytest_sessionstart(session):
    import quantlab

    subject = os.environ.get("QUANTLAB_AUDIT_SUBJECT")
    location = Path(quantlab.__file__).resolve()
    if subject and Path(subject).resolve() not in location.parents:
        raise pytest.UsageError(f"quantlab imported from {location}, not the subject {subject}")


def pytest_report_header(config):
    import quantlab

    return f"audit subject: quantlab at {Path(quantlab.__file__).resolve().parent}"
