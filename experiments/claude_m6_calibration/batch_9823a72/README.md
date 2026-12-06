# Batch 9823a72: pilot v3 (studentisation diagnostic). Runner defect recorded

Three registered exploratory runs at lab commit 9823a72 (clean WSL clone; manifests show `clean: true`, no modified sources, `studentize = "iid"`):

* `20261206T030222144411Z_pilot_v3_studentize_iid_main`
* `20261206T030639827925Z_pilot_v3_studentize_iid_L20`
* `20261206T030905956946Z_pilot_v3_studentize_iid_short`

**Runner defect (first version of `calibration_lab/run_pilots_wsl.sh`).** The clone at 9823a72 already contained the committed pilot v1 evidence. The harness therefore appended the v3 events to the clone's copy of the v1 ledger. The final `cp -r experiments/claude_m6_calibration/. OUT/` then:

1. **overwrote the live v3 console log** with the clone's committed v1 `pilot_console.txt`. The `pilot_console.txt` here is that v1 copy plus the v3 batch's final `STATUS_AFTER 4 changed paths` / `DONE` lines. **The v3 console output (RUN/EXIT lines) is lost.** The manifests and ledger, which are the primary evidence, are intact;
2. copied the nine v1 run directories here. They were verified byte-identical to the committed ones: 18/18 manifest and summary files, checked with `cmp`. They are left on disk, ignored by git, and not deleted.

`ledger.jsonl` is kept exactly as produced: 24 lines. The first 18 are byte-identical to the committed v1 ledger; the last 6 are the v3 `run_started` / `run_finished` events. The runner was fixed afterwards: it copies only untracked run directories and the batch's own ledger lines, and refuses a non-empty output directory.
