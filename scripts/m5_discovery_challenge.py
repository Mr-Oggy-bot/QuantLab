"""Execute or verify the commit-pinned observational discovery challenge."""

import argparse
import json
import subprocess
import time
import tomllib
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from statistics import correlation, fmean

from quantlab.data.storage import canonical, publish_once, sha256
from quantlab.discovery.evaluator import evaluate
from quantlab.discovery.language import Hypothesis, expression_object
from quantlab.discovery.ledger import Anchor, Ledger, verify_ledger
from quantlab.discovery.market import MarketData
from quantlab.discovery.partitions import PartitionRole
from quantlab.discovery.search import Budget, assess, discover
from quantlab.evaluation.discovery_challenge import CASES, generate_challenge
from quantlab.reproducibility.manifest import git_state, require_tracked_executables

ROOT = Path(__file__).resolve().parents[1]
REGISTRATION = "campaigns/m5_discovery_challenge_v1/prereg.toml"
INELIGIBLE = {"null", "unstable", "unsupported"}


def write(path, data):
    payload = canonical(data) + b"\n"
    publish_once(path, payload)
    return sha256(payload)


def family(root):
    """Link declared structural sign and scale aliases without changing expression identity."""
    if root.op == "neg" or (root.op == "add" and root.args[0] == root.args[1]):
        return family(root.args[0])
    if root.op == "mul":
        for scalar, node in (root.args, root.args[::-1]):
            if scalar.op == "constant" and scalar.parameter != 0:
                return family(node)
    return sha256(canonical(expression_object(root)))


def oracle_alignment(candidate, observed, scorer, origin):
    program = candidate.program
    values = evaluate(Hypothesis(program.root, program.horizon), observed).values[origin]
    target = scorer.oracle_driver[origin]
    aligned = []
    for x, y in zip(values.T, target.T, strict=True):
        try:
            aligned.append(correlation(x.tolist(), y.tolist()))
        except ValueError:
            aligned.append(0.0)
    return abs(fmean(aligned))


def trial(settings, case, seed, arm, output, commit):
    first, second = (
        generate_challenge(case, seed, role, settings["periods"], settings["assets"])
        for role in (0, 1)
    )
    discovery = MarketData.from_observations(first.observations)
    assessment = MarketData.from_observations(second.observations, partition=PartitionRole.ASSESSMENT)
    budget = Budget(**settings["search"])
    start = settings["warmup"]
    horizon = settings["horizon"]
    origins, _ = assessment.predictive_rows(horizon, start=start)
    receipt = output / "trials" / f"{case}-{seed}-{arm}.jsonl"
    selected = []
    counts = Counter()
    start_cpu = time.process_time()
    with Ledger(receipt) as ledger:
        search = discover(
            discovery,
            ledger,
            algorithm="exhaustive",
            seed=seed,
            budget=budget,
            code_version=commit,
            horizon=horizon,
            start=start,
            terminals_only=arm == "terminals",
        )
        for candidate in search.ranked[: settings["shortlist"]]:
            score = assess(
                candidate,
                assessment,
                budget,
                ledger,
                start=start,
                minimum_ic=settings["minimum_directional_ic"],
            )
            stable = score.directional_status in {
                "positive_predictability",
                "negative_predictability",
            }
            alignment = (
                oracle_alignment(candidate, assessment, second, origins)
                if case not in INELIGIBLE and score.status == "scored"
                else None
            )
            recovered = (
                stable
                and alignment is not None
                and alignment >= settings["minimum_oracle_alignment"]
            )
            row = {
                "expression": expression_object(candidate.program.root),
                "identity": candidate.program.key,
                "declared_family": family(candidate.program.root),
                "operator_count": candidate.program.complexity.operators,
                "discovery_ic": candidate.score.pearson,
                "frozen_direction": candidate.score.direction,
                "assessment_ic": score.pearson,
                "oriented_ic": score.oriented_pearson,
                "directional_status": score.directional_status,
                "oracle_alignment": alignment,
                "recovered": recovered,
                "false_lead": stable and case == "null",
            }
            counts[row["directional_status"]] += 1
            ledger.append("scorer_classification", **row)
            selected.append(row)
        anchor = ledger.anchor
    verify_ledger(receipt, anchor)
    return {
        "case": case,
        "seed": seed,
        "arm": arm,
        "proposals": search.proposals,
        "work": search.work,
        "unique": search.unique,
        "ranked": search.scored,
        "selected": selected,
        "assessment_counts": dict(counts),
        "terminal_abstention": not any(
            row["recovered"]
            or row["false_lead"]
            or row["directional_status"]
            in {
                "positive_predictability",
                "negative_predictability",
            }
            for row in selected
        ),
        "ledger": str(receipt.relative_to(output)),
        "anchor": asdict(anchor),
        "ledger_sha256": sha256(receipt.read_bytes()),
    }, time.process_time() - start_cpu


def summarize(trials):
    report = {}
    for case in CASES:
        for arm in ("grammar", "terminals"):
            rows = [row for row in trials if row["case"] == case and row["arm"] == arm]
            selected = [(row["seed"], item) for row in rows for item in row["selected"]]
            report[f"{case}/{arm}"] = {
                "paths": len(rows),
                "paths_with_recovery": sum(
                    any(x["recovered"] for x in r["selected"]) for r in rows
                ),
                "selected": len(selected),
                "distinct_seed_families": len(
                    {(seed, x["declared_family"]) for seed, x in selected}
                ),
                "false_leads": sum(item["false_lead"] for _, item in selected),
                "sign_instability": sum(
                    item["directional_status"] == "sign_instability" for _, item in selected
                ),
                "paths_without_directional_lead": sum(row["terminal_abstention"] for row in rows),
                "operator_counts": dict(
                    Counter(str(item["operator_count"]) for _, item in selected)
                ),
                "proposals": sum(row["proposals"] for row in rows),
                "work": sum(row["work"] for row in rows),
            }
    return report


def execute(destination):
    git = git_state(ROOT)
    if not git["commit"] or git["dirty"]:
        raise SystemExit("challenge requires a clean pinned analysis commit")
    executable_start = require_tracked_executables(ROOT, Path(__file__), ROOT / REGISTRATION)
    registration = subprocess.check_output(["git", "show", f"HEAD:{REGISTRATION}"], cwd=ROOT)
    settings = tomllib.loads(registration.decode())
    if tuple(settings["cases"]) != CASES or settings["partition"] != "synthetic_ground_truth":
        raise SystemExit("invalid challenge registration")
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ_") + settings["id"]
    output = destination / run_id
    (output / "trials").mkdir(parents=True, exist_ok=False)
    header = {"run_id": run_id, "git": git, "registration_sha256": sha256(registration)}
    registered_digest = write(output / "registration.json", header)
    receipts, rows, errors, cpu = {}, [], {}, {}
    events = output / "events.jsonl"
    started = time.perf_counter()
    with Ledger(events) as ledger:
        ledger.append("registered", run_id=run_id, registration=registered_digest)
        for case in CASES:
            for seed in settings["seeds"]:
                for arm in ("grammar", "terminals"):
                    key = f"{case}-{seed}-{arm}"
                    ledger.append("trial_started", trial=key)
                    try:
                        row, elapsed = trial(settings, case, seed, arm, output, git["commit"])
                        cpu[key] = elapsed
                        rows.append(row)
                    except Exception as exc:
                        errors[key] = f"{type(exc).__name__}: {exc}"
                        row = {"failure": errors[key]}
                    receipts[key] = write(output / "receipts" / f"{key}.json", row)
                    ledger.append("trial_finished", trial=key, sha256=receipts[key])
            print(case, "recorded", flush=True)
        ledger.append("completed", failures=errors)
        anchor = ledger.anchor
    manifest = {
        **header,
        "summary": summarize(rows),
        "trial_sha256": receipts,
        "failures": errors,
        "events": asdict(anchor),
        "events_sha256": sha256(events.read_bytes()),
        "cpu_seconds": cpu,
        "wall_seconds": time.perf_counter() - started,
    }
    manifest["executable_provenance"] = require_tracked_executables(
        ROOT, Path(__file__), ROOT / REGISTRATION, previous=executable_start
    )
    if git_state(ROOT)["source_sha256"] != git["source_sha256"]:
        raise RuntimeError("source changed during challenge; receipts retained")
    verify_ledger(events, anchor)
    write(output / "manifest.json", manifest)
    print("M5 CHALLENGE RECORDED", run_id, f"trials={len(receipts)} failures={len(errors)}")
    return int(bool(errors))


def verify(path):
    manifest = json.loads((path / "manifest.json").read_bytes())
    recorded = json.loads((path / "registration.json").read_bytes())
    code = manifest["git"]["commit"]
    registration = subprocess.check_output(["git", "show", f"{code}:{REGISTRATION}"], cwd=ROOT)
    if (
        any(manifest[key] != recorded[key] for key in recorded)
        or sha256(registration) != manifest["registration_sha256"]
    ):
        raise ValueError("challenge provenance does not match the committed registration")
    events = path / "events.jsonl"
    if sha256(events.read_bytes()) != manifest["events_sha256"]:
        raise ValueError("challenge event file differs from its manifest")
    verify_ledger(events, Anchor(**manifest["events"]))
    rows = []
    for key, digest in manifest["trial_sha256"].items():
        payload = (path / "receipts" / f"{key}.json").read_bytes()
        if sha256(payload) != digest:
            raise ValueError(f"trial receipt changed: {key}")
        row = json.loads(payload)
        if "ledger" in row:
            ledger = path / row["ledger"]
            verify_ledger(ledger, Anchor(**row["anchor"]))
            if sha256(ledger.read_bytes()) != row["ledger_sha256"]:
                raise ValueError(f"trial ledger changed: {key}")
            rows.append(row)
    if summarize(rows) != manifest["summary"]:
        raise ValueError("challenge summary differs from the verified trial receipts")
    print("M5 CHALLENGE CHAINS VERIFIED", manifest["run_id"], len(manifest["trial_sha256"]))
    return manifest["trial_sha256"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path)
    parser.add_argument("--verify", nargs="+", type=Path)
    args = parser.parse_args()
    if args.verify:
        results = [verify(path) for path in args.verify]
        if any(item != results[0] for item in results[1:]):
            raise SystemExit("M5 CHALLENGE REPLAY DIFFERS")
        if len(results) > 1:
            print("M5 CHALLENGE REPLAY MATCHES ALL TRIAL RECEIPTS")
    elif args.output:
        raise SystemExit(execute(args.output.resolve()))
    else:
        parser.error("provide a destination or --verify")
