# Exact M2 implementation plan ? conditional on complete M1 acceptance

No M2 implementation or data inspection is authorized by this plan before M1's
full gate. All real sources remain unapproved; Yahoo/yfinance stay excluded.

1. Freeze the final M1 commit, environment locks, acceptance matrix and unresolved
   limitations. Record outstanding M1 independent audit items; never represent the
   self-review checklist as an independent human audit.
2. Create a source licensing register with provider, exact terms URL, access date,
   permitted acquisition/use/redistribution, restrictions and evidence. Verify primary
   terms before acquisition. FRED/ALFRED is a candidate, not an approved conclusion.
3. Add immutable raw-snapshot acquisition into datasets/raw outside Git. Each snapshot
   gets SHA-256, source identifier, retrieval timestamp, terms reference and a new
   experiment manifest/ledger event. No raw arrays/secrets/sealed material committed.
4. Define typed observation records: series/asset identifier, observation timestamp,
   availability timestamp, vintage timestamp, value, units, revision flag, raw hash
   and source/licence identifiers. Reject missing/ambiguous availability times; do
   not silently substitute observation time. Preserve revisions as new vintages.
5. Implement availability-time as-of joins with an independent simple-loop oracle.
   Decisions may use only releases available at or before their timestamps; targets
   follow the current t to t+1 convention. Synthetic release-calendar fixtures must
   detect a one-period availability shift, revised-vintage substitution and duplicates.
6. Demonstrate vintage support on one ALFRED series only after its terms/access are
   approved. Report revision history and missingness; label revised macro observations.
   Data-quality checks include unit changes, gaps, outliers and timestamp consistency;
   any cleaning is explicit and raw evidence unchanged.
7. Propose partition boundaries without inspecting return outcomes. Obtain the human
   approval required by Acceptance Criteria M2, commit the boundaries and implement
   sealed-final access controls before any return inspection. Discovery cannot read
   sealed_final. A final access needs a preregistration and recorded one-shot event.
8. Document universe provenance and corporate-action availability. Do not claim a
   point-in-time equity universe without supporting historical membership evidence.
9. Run python -m ruff check src tests, python -m ruff format --check src tests and
   python -m pytest in the approved environments. Record actual commands, results,
   source/data/config hashes, timings and memory. Validate an independent clean install.
10. Update PROGRESS, DECISIONS, KNOWN_LIMITATIONS, THREAT_MODEL and the M2 acceptance
    matrix. Commit only after the gate is supported. No dashboard, alpha search,
    production backtester or real-market profitability conclusion is part of M2.

Future CLI design may add `quantlab data acquire`, `validate` and `join`; these
commands do not exist yet and are not claimed executed. Dependencies are added
only when a concrete M2 requirement needs them, with an ADR. Each configuration
starts with the existing pilot budget; no full Cartesian campaign is authorized.
