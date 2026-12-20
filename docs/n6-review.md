# Independent review of the coherent grid benchmarks

## Scope and controls

The original [benchmark review](benchmark-review.md) explains the workload mapping, reference pins, prior measurements and octave checks. The new comparison changes both the Grain implementation and process placement. Comparing old and new ratios alone cannot isolate a code speedup.

The timing driver pins its own process before creating either runner. I independently checked the Windows CPU set records. Logical processors 0–15 have efficiency class 1 and 16–31 have class 0. Logical processor 6 shares its physical core with 7. A separate test process set mask `0x40`, verified it, spawned a child and read the same mask back from that child. This policy holds both runners to the same logical CPU. It cannot reserve the processor, exclude activity on the sibling, control clock frequency or eliminate other system load.

The driver checks both child masks before calibration and after the paired measurements. It sets the reference output pointer to match the Grain buffer's address modulo 64. Validation dumps, startup, process communication, plan creation and calibration are outside the paired timers. Each batch uses one reusable output on each side. Each timed fill consumes both its output and extrema through the existing optimizer barriers. The out-of-timer preflight also checks every seed's reported range against its entire buffer.

## Workload mapping

The optimized routines use the validated recipe and inputs. I found no branches specific to the contract seeds, exact benchmark dimensions or named workloads. The 2D Perlin path reuses gradient coefficients while the y cell is unchanged. The 3D path can reuse the same two lattice faces while z stays in the same cell. The cache is local to an octave and coordinate group, so the seed, lattice scale and transverse coordinates are fixed across each reuse. Neither transformation drops corners or octaves. The index-to-world mapping still applies the step and offset at the global index. Repeating valid x lanes in a short group leaves min and max unchanged and only valid slots are stored.

The 2D fused path recognizes an fBm plus a ridged field times a Perlin mask. It evaluates the three branches under the same root seed without allocating branch-sized destination grids. The raw sums, signed mask, gradient differences, 3D simplex rank boundary limitation and separate multiply/add policy described in the prior review still apply.

## Simplex tiles

The [simplex implementation](../src/simplex.agni) chooses cached gradients from the extent of each skewed tile. Increasing a grid index cannot decrease a skewed coordinate under the validated positive step, scale and skew. Endpoint floors therefore bound every intervening base cell. When each span is at most two cells, the base offsets plus the upper neighbor fit four lattice coordinates per axis. The 2D implementation duplicates 16 bytes across the two halves of a register. The 3D implementation packs the 64 vertices into eight words, four bits per gradient. Each lookup decodes the same signs and axis selection as the uncached mixer. Wider spans use direct corner evaluation. Scalar tails avoid reading or writing outside the grid.

I independently evaluated the endpoint rule in binary32. All 64 tiles of S2 and the single S3 tile use the table on the timed grids. The coarser step-8 quality grids use direct evaluation on all 16 S2 tiles and the one S3 tile. The quality statistics therefore describe the wider spatial corpus, while the full timed-grid comparison below checks the optimized lookup. The speed measurements apply to the specified steps and feature sizes. They do not predict the cost of sparse sampling.

## Frozen build and comparison checks

The Windows x64 release candidate at `b1569e65dac9a2bac0684ec4400abdc3bb62a471` has SHA-256 `cd31a1f6013686b8aafb0ab7a26992819c6555e5df190774671f0b6224c87a33`. I verified every compiler and source digest in the [replay record](../bench/results/n6/replay.json). The [quality report](../bench/results/n6/quality.json) names that candidate and the original fast and strict reference binaries.

I reran both fast executables on the eleven cases, following the [independent replay procedure](benchmark-review.md#independent-replay). All 66 full-buffer hashes matched their earlier receipts. All 5,506,659 primary samples and 786,432 B2 samples from Grain agreed bitwise with the independent binary32 oracle. The new quality report reproduced the previous eight-seed statistics exactly across all eight distinct recipes. The timed-grid checks recorded zero bit differences for each of the three Grain comparisons against strict scalar and for the strict reference's SSE2 versus AVX2 comparison. These results and the workload audit support **W, equivalent work**, for the ten primary cases and separately for B2. The libraries still generate different patterns.

The [allocation evidence](../probes/evidence.json) matches the same Grain sources after line-ending normalization. The separate [probe](../probes/consumer/src/main.agni) includes raw and normalized fractals, cached and uncached simplex, and a positive allocation and reallocation control. All four monitored event streams responded to the control. The recorded cold, warm and rejection intervals had no events. This observation is limited to those instrumented calls.

### Optimized code

I inspected the frozen candidate with `dumpbin /disasm:nobytes`. The plane loop begins at RVA 0x1FF70, calls RVA 0x13A90 three times and branches back at 0x20100. The volume loop begins at 0x21520, calls 0x11D10 three times and branches back at 0x21704. The call sites set the seed argument to 0, 0x539 and 0xFFFFF93F in order. The fast comparator is byte-identical to the [previously inspected reference](benchmark-review.md#optimized-batch-inspection). The new candidate contains YMM byte shuffles at RVA 0xDDA0 and variable right shifts at 0xF180, consistent with the packed simplex tables. I found no packed single-precision fused multiply-add in the candidate disassembly. That observation does not extend to all linked runtime code or other builds.

## Strip and table build

I independently recomputed all 960 paired results across [fast A](../bench/results/n6/fast-a/timings.csv), [fast B](../bench/results/n6/fast-b/timings.csv), [B2 A](../bench/results/n6/b2-a/timings.csv), [B2 B](../bench/results/n6/b2-b/timings.csv) and [strict](../bench/results/n6/strict/timings.csv). Each manifest names `babdf3a`, which changed only the probes after `b1569e6`. The executable and source digests match the frozen build above. Both runners reported AVX2, matching buffer alignment and mask `0x40` before and after each case. The warmups, seed receipts, cycle counts, alternating order, medians, bootstrap intervals and p95 ratios checked out. The shortest batch was 40.39 ms.

**Nine primary cases passed both fast sessions. H2 remained uncertain.** Its paired median was 1.088× in A and 1.209× in B. The [B interval](../bench/results/n6/fast-b/timing-report.json) of 1.1860–1.2549 crossed 1.25 despite a passing p95 ratio of 1.286. This build therefore missed overall qualification. B2 met its separate stretch rule in both sessions. All ten strict cases met the timing thresholds in one diagnostic session.

[Order and drift](../bench/results/n6/order.json) matter on this host. The Grain-first median ratio for T2 in A exceeded the reference-first median by 16.5%. The F2 median ratio in B rose 11.7% from the first ten pairs to the last ten. All observations remain in the results.
