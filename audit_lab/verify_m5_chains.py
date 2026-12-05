"""Independent verification of committed M5 evidence: trial-ledger hash chains and anchors.

Usage: python audit_lab/verify_m5_chains.py COMMIT [REPO]

Reads committed blobs with ``git show COMMIT:path`` (never the working tree) and imports
nothing from quantlab. The row encoding is re-implemented from the documented format:
canonical JSON (sorted keys, compact separators, NaN forbidden, ASCII escapes), one row per
line, ``sha256`` over the canonical row without its ``sha256`` field, ``previous`` linking to
the prior digest from a genesis of 64 zeros, ``sequence`` counting from 1.

Checks, per run directory under experiments/codex_m5/:
  C1 trial ledger bytes hash to the manifest's ``ledger_sha256``;
  C2 every row re-encodes to its exact line bytes and its digest recomputes;
  C3 sequence and previous-link chain is unbroken from genesis;
  C4 (events, head) equals the manifest's pinned ``anchor``;
  C5 every proposal is followed by its outcome (same dataset, algorithm, generation) and
     every assessment_started by its assessment_finished (same dataset, identity);
  C6 proposals counted in the ledger equal the manifest's ``proposals``;
  C7 campaign ledger ``manifest_sha256`` equals the committed manifest bytes;
  C8 manifest ``registration_sha256`` equals the committed preregistration bytes.
Exit status 0 only if every check passes; every failure is printed.
"""

import hashlib
import json
import subprocess
import sys
from collections import Counter

GENESIS = "0" * 64


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True).stdout


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pair_key(event, payload):
    if event in ("proposal", "outcome"):
        return ("p", payload["dataset"], payload["algorithm"], payload["generation"])
    if event in ("assessment_started", "assessment_finished"):
        return ("a", payload["dataset"], payload["identity"])
    return None


def check_chain(blob, anchor):
    """Return (problems, counts) for one trial ledger."""
    problems, counts = [], Counter()
    previous, pending = GENESIS, None
    lines = blob.split(b"\n")
    if lines[-1] != b"":
        problems.append("C2 final line lacks newline terminator")
    lines = lines[:-1]
    for number, line in enumerate(lines, start=1):
        row = json.loads(line)
        if encode(row) != line:
            problems.append(f"C2 row {number} is not canonically encoded")
        digest = row.pop("sha256", None)
        if set(row) != {"event", "sequence", "previous", "payload"}:
            problems.append(f"C2 row {number} has fields {sorted(row)}")
            continue
        if sha(encode(row)) != digest:
            problems.append(f"C2 row {number} digest mismatch")
        if row["sequence"] != number:
            problems.append(f"C3 row {number} sequence {row['sequence']}")
        if row["previous"] != previous:
            problems.append(f"C3 row {number} broken previous link")
        event, payload = row["event"], row["payload"]
        counts[event] += 1
        key = pair_key(event, payload)
        if pending is not None:
            if event not in ("outcome", "assessment_finished") or key != pending:
                problems.append(f"C5 row {number} does not close attempt {pending}")
            pending = None
        elif event in ("proposal", "assessment_started"):
            pending = key
        elif event in ("outcome", "assessment_finished"):
            problems.append(f"C5 row {number} {event} without an open attempt")
        previous = digest
    if pending is not None:
        problems.append("C5 ledger ends with an open attempt")
    if {"events": len(lines), "head": previous} != anchor:
        problems.append(f"C4 anchor ({len(lines)}, {previous[:12]}) != manifest {anchor}")
    return problems, counts


def main(commit, repo="."):
    base = "experiments/codex_m5"
    names = git(repo, "ls-tree", "-r", "--name-only", commit, base).decode().splitlines()
    runs = sorted({n.split("/")[2] for n in names if n.count("/") >= 3})
    campaign = [
        json.loads(x) for x in git(repo, "show", f"{commit}:{base}/ledger.jsonl").splitlines()
    ]
    completed = {r["run_id"]: r["manifest_sha256"] for r in campaign if r["event"] == "completed"}
    failures = 0
    for run in runs:
        raw = git(repo, "show", f"{commit}:{base}/{run}/manifest.json")
        manifest = json.loads(raw)
        problems = []
        if completed.get(run) != sha(raw):
            problems.append(f"C7 campaign ledger manifest hash {completed.get(run)} != {sha(raw)}")
        prereg = git(repo, "show", f"{manifest['code']}:campaigns/m5_recovery_v1/prereg.toml")
        if sha(prereg) != manifest["registration_sha256"]:
            problems.append("C8 preregistration bytes differ from registration_sha256")
        events = proposals = 0
        for trial in manifest["trial_results"]:
            blob = git(repo, "show", f"{commit}:{base}/{run}/trials/{trial['ledger']}")
            if sha(blob) != trial["ledger_sha256"]:
                problems.append(f"C1 {trial['ledger']} bytes differ from ledger_sha256")
            chain, counts = check_chain(blob, trial["anchor"])
            problems += [f"{trial['ledger']}: {p}" for p in chain]
            if counts["proposal"] != trial["proposals"]:
                problems.append(f"C6 {trial['ledger']} proposals {counts['proposal']}")
            events += sum(counts.values())
            proposals += counts["proposal"]
        failures += len(problems)
        print(
            f"RUN {run} trials={len(manifest['trial_results'])} events={events} "
            f"proposals={proposals} manifest_summary_events={manifest['summary']['ledger_events']} "
            f"problems={len(problems)}"
        )
        for p in problems:
            print("  FAIL", p)
    print("RESULT", "PASS" if failures == 0 else f"FAIL ({failures} problems)")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
