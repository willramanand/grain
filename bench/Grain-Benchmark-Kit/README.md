# Grain benchmark kit

Revision 1 · Companion to the Grain design and implementation handoff, sections 10–13.

Use this small offline kit in the standalone Grain benchmark directory. It defines ten fixed cases and scores elapsed times collected by an implementation agent. The kit has no game dependency. **Do not inspect, run, modify or measure vortex-crux or its shim.**

No timing evidence is included. The test suite creates artificial input solely to test arithmetic. No Grain library, native runner, reference sources, downloads or install steps are bundled. The implementation agent builds those runners separately. The Python tools use the standard library. Use Python 3.10 or later and record the exact interpreter version.

## Files

| File | Purpose |
|---|---|
| contract.json | Immutable grain-fn2-v1 case definitions. B2 is a separate unscored stretch case. |
| timings-template.csv | Empty template for one measured session |
| run-manifest.template.json | Fill out one copy per session. Attach actual build and validation evidence. |
| score.py | Reads paired times, emits a JSON timing report on standard output and returns a status code. |
| test_score.py | Synthetic unit tests for arithmetic, invalid inputs, incomplete sessions, uncertain results and p95 regressions |

## How to run

1. Enter the extracted directory. Run the test suite once with the command below. Keep contract.json next to score.py.
2. Create a separate results directory per host, build pair, numerical profile, ISA policy and session. Copy both templates there. Rename them timings.csv and run-manifest.json.
3. Verify the pinned FastNoise2 source, its dependency versions and the actual backend. Audit the requested work against each upstream node. For every case, replace the null entry in case_review with the E, W or D classification, a reason, observed backend, numerical mapping and paths to evidence. E means exact on the declared corpus. W means verified equivalent work with disclosed differences. D is diagnostic only.
4. Warm each side for at least a second. Calibrate one cycle count per case so the faster side takes comfortably over 20 ms per batch. Allocate before timing. A cycle is one complete grid per seed in listed order. Consume each fill via an optimization barrier. Check full output separately. Time equal work, including min/max, through native batch loops on both sides.
5. Append 30 paired rows per case in chronological order. Use pairs 0 through 29, GF on even indices and FG on odd indices. GF means Grain first. Report integer nanoseconds for the complete batch on each side. Keep the two duration columns in the same order regardless of execution order. Keep cycles fixed per case. Use 300 rows for the full matrix. Never substitute zeros for missing measurements.
6. Execute the scoring command with the path to your data and retain the JSON report, raw inputs, manifest and independent correctness evidence. Repeat a second full session before making performance claims.

```sh
python3 -m unittest -v
python3 score.py results/timings.csv > results/timing-report.json
```

Exit 0 indicates every timing row set is within its limit. Exit 1 means a missing, uncertain, over-limit or tail-over case. Exit 2 indicates malformed input. A partial P2-only run is useful and returns 1. A missing case is never silently skipped. Keep B2, matched-ISA diagnostics, strict runs and scaling studies separate from the primary comparison. Do not pass a B2 row to this scorer.

## Interpretation

The score uses median paired elapsed-time ratios and a fixed-seed bootstrap interval with 10,000 resamples. A case passes the timing rule if the upper 95% interval endpoint is at most its limit and the p95 ratio is at most 1.35. P95 is computed independently on the two sets of batch ns/sample using nearest rank. See section 12 for the complete method.

The manifest is a record for human review. The scorer reads only the contract and CSV. It checks format and arithmetic, not authenticity, machine settings, actual execution order, timing instrumentation or mathematical equivalence. Its status is never sufficient to claim performance qualification. Verify the full checklist in the handoff.
