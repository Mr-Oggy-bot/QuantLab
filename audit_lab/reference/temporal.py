"""Brute-force point-in-time knowledge for vintaged observations.

A vintage is ``(observation, availability, value)``. At decision ``d`` the known value of
an observation is the value of its vintage with the latest availability ``<= d``. The
latest *known observation* at ``d`` is the one with the largest observation instant
among those with any vintage available by ``d``. No sorting or indexing tricks are used:
every query scans every vintage.
"""

from __future__ import annotations


def known_value(vintages, observation, decision):
    best = None
    for obs, avail, value in vintages:
        if obs == observation and avail <= decision and (best is None or avail > best[0]):
            best = (avail, value)
    return None if best is None else best[1]


def latest_known(vintages, decision):
    """(observation, value) of the newest observation with a vintage available by decision."""
    observations = {obs for obs, avail, _ in vintages if avail <= decision}
    if not observations:
        return None
    newest = max(observations)
    return newest, known_value(vintages, newest, decision)


def trainable_pairs(feature_obs_avail, label_spans, cutoff):
    """Training pairs (feature index, label index) admissible at ``cutoff``.

    ``feature_obs_avail[i] = (observation, availability)`` of feature i.
    ``label_spans[i] = (start, end, availability)`` of the label paired with feature i.
    A pair is admissible only when the feature *and* its label were available by cutoff,
    and the label interval starts at or after the feature observation (no overlap).
    """
    out = []
    for i, ((f_obs, f_av), (l_start, _l_end, l_av)) in enumerate(
        zip(feature_obs_avail, label_spans, strict=True)
    ):
        if f_av <= cutoff and l_av <= cutoff and l_start >= f_obs:
            out.append(i)
    return out
