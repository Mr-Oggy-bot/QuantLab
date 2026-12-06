"""Exclusive append-only event writer and independent integrity reader."""

import json
import os
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from quantlab.data.storage import canonical, sha256

_GENESIS = "0" * 64


@dataclass(frozen=True, slots=True)
class Anchor:
    events: int
    head: str


class Ledger:
    def __init__(self, path: Path):
        self._path = Path(path)
        self._stream = None
        self._anchor = Anchor(0, _GENESIS)

    def __enter__(self):
        self._stream = self._path.open("xb", buffering=0)
        return self

    def __exit__(self, *exc):
        self._stream.close()

    @property
    def anchor(self):
        return self._anchor

    def append(self, event: str, **payload):
        row = {
            "event": event,
            "sequence": self._anchor.events + 1,
            "previous": self._anchor.head,
            "payload": payload,
        }
        digest = sha256(canonical(row))
        line = canonical({**row, "sha256": digest}) + b"\n"
        if self._stream is None or self._stream.closed:
            raise RuntimeError("use the ledger in an exclusive writer context")
        if self._stream.write(line) != len(line):
            self._stream.close()
            raise OSError("short ledger write; preserve the partial chain")
        try:
            os.fsync(self._stream.fileno())
        except OSError:
            self._stream.close()
            raise
        self._anchor = Anchor(row["sequence"], digest)


def verify_ledger(path: Path, expected: Anchor):
    """Verify the anchored count, chain, encoding, and final digest."""
    with Path(path).open("rb") as stream:
        return _verify_stream(stream, expected)


def verified_ledger_bytes(path: Path, expected: Anchor, *, max_bytes: int) -> bytes:
    """Read a bounded ledger snapshot and verify the exact bytes returned."""
    with Path(path).open("rb") as stream:
        snapshot = stream.read(max_bytes + 1)
    if len(snapshot) > max_bytes:
        raise ValueError("ledger exceeds the snapshot budget")
    _verify_stream(BytesIO(snapshot), expected)
    return snapshot


def _verify_stream(stream, expected):
    count, previous, pending = 0, _GENESIS, None
    for line in stream:
        count += 1
        try:
            row = json.loads(line)
            original = canonical(row) + b"\n"
            digest = row.pop("sha256")
            if (
                original != line
                or set(row) != {"sequence", "previous", "event", "payload"}
                or row["sequence"] != count
                or row["previous"] != previous
                or sha256(canonical(row)) != digest
            ):
                raise ValueError("ledger encoding or chain mismatch")
            event, payload = row["event"], row["payload"]
            if event in {"proposal", "outcome"}:
                key = (
                    "proposal",
                    payload["dataset"],
                    payload["algorithm"],
                    payload["generation"],
                )
            elif event in {"assessment_started", "assessment_finished"}:
                key = ("assessment_started", payload["dataset"], payload["identity"])
            else:
                key = None
            if pending is not None:
                if key != pending or event not in {"outcome", "assessment_finished"}:
                    raise ValueError("attempt lacks its paired outcome")
                pending = None
            elif event in {"proposal", "assessment_started"}:
                pending = key
            elif event in {"outcome", "assessment_finished"}:
                raise ValueError("outcome has no matching attempt")
            previous = digest
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"invalid ledger event {count}") from exc
    if Anchor(count, previous) != expected:
        raise ValueError("ledger count or head differs from the externally pinned manifest")
    if pending is not None:
        raise ValueError("ledger ends with an unresolved attempt")
    return expected
