# M5 controlled search performance

The original [registered pilot manifest](../experiments/codex_m5/20261205T221000051047Z_m5_recovery_v1/manifest.json)
records 96 searches with one BLAS thread. Each search used up to 32 raw proposals,
a 260,000-unit work allowance and the same 176-by-3 discovery grid. The work
allowance counts weighted cell operations using the canonical tree. Wall time
includes scoring, recording, hashing and synchronizing the evidence. Whole-pilot
wall time was 17.45 seconds and process CPU time was 5.76 seconds. [Run output](../results/codex_m5/20261205T220853Z/pilot.txt)

The hardened replay recorded 20.05 seconds wall time and 6.83 seconds CPU time
with identical scientific outputs. Those are single-run observations under local
I/O and system load. [Replay output](../results/codex_m5/20261205T221142Z/pilot.txt)

| Search algorithm | Mean distinct typed identities | Mean work | Mean wall s per trial | B–E direct-screen recoveries |
|---|---:|---:|---:|---:|
| Random | 17.33 | 52,228 | 0.180 | 16/16 |
| Bounded exhaustive | 26.00 | 51,216 | 0.188 | 16/16 |
| Beam | 25.13 | 63,008 | 0.175 | 15/16 |
| Evolutionary | 24.17 | 82,060 | 0.179 | 16/16 |

Algorithms received equal attempt and work caps. Their actual work differed as
the proposals differed. All searches reached the attempt cap. Across both arms,
3,072 proposals yielded 2,223 distinct typed identities summed within search and
29 repeated canonical proposals. The ledger recorded 820 typing rejections, 82
budget rejections, 149 constant results and 1,992 scored outcomes. None of the
2,141 evaluations recorded a numerical operation failure. The adversarial suite
exercised illegal denominators independently of this finite sample.

| Complexity penalty | Mean operators in selected expressions | Mean work | B–E direct-screen recoveries |
|---|---:|---:|---:|
| 0 | 1.410 | 63,030 | 31/32 |
| 0.015 | 1.097 | 61,226 | 32/32 |

The penalty selected smaller trees and used less weighted work on this fixture.
It left raw proposal count unchanged and changed mean unique identities from
23.167 to 23.146. The shared starting terminals already included the direct
predictor. These paired runs measure ranking and effort within the bounded grammar.
Process RSS, larger markets and unrestricted enumeration were **NOT EXECUTED**.
