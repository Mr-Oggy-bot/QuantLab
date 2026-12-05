"""Check that a later checkpoint preserves every committed evidence file of a baseline.

Usage: python audit_lab/verify_evidence.py BASE NEW [--repo R] [--moved OLD_PATH=NEW_PATH ...]

Evidence roots: experiments/, results/, campaigns/ (preregistrations). Compares git blob ids,
so any byte change is detected. Deleted or modified baseline files are failures; additions
are listed for review (corrections must be new runs, so additions are expected).
Append-only ledgers (``*ledger*.jsonl``) may grow: they pass only if the baseline bytes are an
exact prefix of the new bytes, and the growth is reported.
``--moved`` declares a baseline file preserved byte-for-byte under another path (for example
an agent ledger archived on integration). Its new path must hold the identical blob.
"""

import subprocess
import sys

ROOTS = ("experiments", "results", "campaigns")


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True).stdout


def tree(repo, commit):
    out = git(repo, "ls-tree", "-r", commit, "--", *ROOTS).decode().splitlines()
    return {line.split("\t", 1)[1]: line.split()[2] for line in out}


def main(base, new, repo=".", moved=()):
    old, cur = tree(repo, base), tree(repo, new)
    failures = []
    grown = []
    relocated = dict(item.split("=", 1) for item in moved)
    for path, blob in sorted(old.items()):
        if path in relocated:
            target = relocated[path]
            ok = cur.get(target) == blob
            grown.append(f"MOVED {path} -> {target} {'identical' if ok else 'DIFFERENT'}")
            if not ok:
                failures.append(f"MOVED-DIFFERENT {path}")
            continue
        if path not in cur:
            failures.append(f"DELETED {path}")
        elif cur[path] != blob:
            if "ledger" in path and path.endswith(".jsonl"):
                a = git(repo, "show", f"{base}:{path}")
                b = git(repo, "show", f"{new}:{path}")
                if b.startswith(a):
                    grown.append(f"APPENDED {path} +{b.count(b'\n') - a.count(b'\n')} lines")
                    continue
            failures.append(f"MODIFIED {path}")
    added = sorted(set(cur) - set(old))
    print(f"BASE {base} files={len(old)}  NEW {new} files={len(cur)}  added={len(added)}")
    for line in grown:
        print(" ", line)
    for path in added:
        print("  ADDED", path)
    for line in failures:
        print("  FAIL", line)
    print("RESULT", "PASS" if not failures else f"FAIL ({len(failures)})")
    return 0 if not failures else 1


if __name__ == "__main__":
    args = sys.argv[1:]
    repo, moved, positional = ".", [], []
    while args:
        item = args.pop(0)
        if item == "--repo":
            repo = args.pop(0)
        elif item == "--moved":
            moved.append(args.pop(0))
        else:
            positional.append(item)
    sys.exit(main(*positional, repo=repo, moved=moved))
