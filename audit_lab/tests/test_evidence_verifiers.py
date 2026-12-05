"""The independent chain verifier must reject tampering (it imports no quantlab code)."""

import json

import pytest
from verify_m5_chains import GENESIS, check_chain, encode, sha


def _chain(events):
    previous, lines = GENESIS, []
    for number, (event, payload) in enumerate(events, start=1):
        row = {"event": event, "sequence": number, "previous": previous, "payload": payload}
        digest = sha(encode(row))
        lines.append(encode({**row, "sha256": digest}))
        previous = digest
    return b"\n".join(lines) + b"\n", {"events": len(events), "head": previous}


EVENTS = [
    ("search_started", {"dataset": "d", "algorithm": "a"}),
    ("proposal", {"dataset": "d", "algorithm": "a", "generation": 1}),
    ("outcome", {"dataset": "d", "algorithm": "a", "generation": 1, "status": "scored"}),
    ("assessment_started", {"dataset": "d", "identity": "x"}),
    ("assessment_finished", {"dataset": "d", "identity": "x", "status": "scored"}),
]


def test_clean_chain_passes():
    blob, anchor = _chain(EVENTS)
    assert check_chain(blob, anchor)[0] == []


def _edit_line(blob, index, fn):
    lines = blob.split(b"\n")
    row = json.loads(lines[index])
    fn(row)
    lines[index] = encode(row)
    return b"\n".join(lines)


@pytest.mark.parametrize(
    ("label", "mutate", "code"),
    [
        (
            "payload edit",
            lambda b: _edit_line(b, 2, lambda r: r["payload"].update(status="x")),
            "C2",
        ),
        ("dropped row", lambda b: b"\n".join(b.split(b"\n")[:1] + b.split(b"\n")[2:]), "C3"),
        (
            "swapped rows",
            lambda b: b"\n".join(
                [*b.split(b"\n")[:1], *b.split(b"\n")[1:3][::-1], *b.split(b"\n")[3:]]
            ),
            "C3",
        ),
        (
            "non-canonical spacing",
            lambda b: b.replace(b'{"event":"search_started"', b'{"event": "search_started"', 1),
            "C2",
        ),
        ("truncated tail", lambda b: b"\n".join(b.split(b"\n")[:4]) + b"\n", "C4"),
    ],
)
def test_tampering_is_detected(label, mutate, code):
    blob, anchor = _chain(EVENTS)
    problems, _ = check_chain(mutate(blob), anchor)
    assert any(p.startswith(code) for p in problems), (label, problems)


def test_unpaired_proposal_is_detected():
    events = [*EVENTS[:2], ("search_finished", {})]
    blob, anchor = _chain(events)
    assert any(p.startswith("C5") for p in check_chain(blob, anchor)[0])
