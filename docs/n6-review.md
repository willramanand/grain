# Independent review of the coherent grid benchmarks

This report covers [the earlier N6 checkout](https://github.com/willramanand/grain/tree/ea60738b01ed3fb2627b71e57893dc710de695aa). Use that revision for the associated source, verification logs and allocation evidence.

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

The [allocation evidence](https://github.com/willramanand/grain/blob/2d3e9f1e7a87f950e0301483571b55aa202cc88d/probes/evidence.json) matches the same Grain sources after line-ending normalization. The separate [probe](../probes/consumer/src/main.agni) includes raw and normalized fractals, cached and uncached simplex, and a positive allocation and reallocation control. All four monitored event streams responded to the control. The recorded cold, warm and rejection intervals had no events. This observation is limited to those instrumented calls.

### Optimized code

I inspected the frozen candidate with `dumpbin /disasm:nobytes`. The plane loop begins at RVA 0x1FF70, calls RVA 0x13A90 three times and branches back at 0x20100. The volume loop begins at 0x21520, calls 0x11D10 three times and branches back at 0x21704. The call sites set the seed argument to 0, 0x539 and 0xFFFFF93F in order. The fast comparator is byte-identical to the [previously inspected reference](benchmark-review.md#optimized-batch-inspection). The new candidate contains YMM byte shuffles at RVA 0xDDA0 and variable right shifts at 0xF180, consistent with the packed simplex tables. I found no packed single-precision fused multiply-add in the candidate disassembly. That observation does not extend to all linked runtime code or other builds.

## Strip and table build

I independently recomputed all 960 paired results across [fast A](../bench/results/n6/fast-a/timings.csv), [fast B](../bench/results/n6/fast-b/timings.csv), [B2 A](../bench/results/n6/b2-a/timings.csv), [B2 B](../bench/results/n6/b2-b/timings.csv) and [strict](../bench/results/n6/strict/timings.csv). Each manifest names `babdf3a`, which changed only the probes after `b1569e6`. The executable and source digests match the frozen build above. Both runners reported AVX2, matching buffer alignment and mask `0x40` before and after each case. The warmups, seed receipts, cycle counts, alternating order, medians, bootstrap intervals and p95 ratios checked out. The shortest batch was 40.39 ms.

**Nine primary cases passed both fast sessions. H2 remained uncertain.** Its paired median was 1.088× in A and 1.209× in B. The [B interval](../bench/results/n6/fast-b/timing-report.json) of 1.1860–1.2549 crossed 1.25 despite a passing p95 ratio of 1.286. This build therefore missed overall qualification. B2 met its separate stretch rule in both sessions. All ten strict cases met the timing thresholds in one diagnostic session.

[Order and drift](../bench/results/n6/order.json) matter on this host. The Grain-first median ratio for T2 in A exceeded the reference-first median by 16.5%. The F2 median ratio in B rose 11.7% from the first ten pairs to the last ten. All observations remain in the results.

## Row build

Revision `ae193d01697a3e2f0307ed1d46944918527509c1` changes [planar row preparation](../src/plane.agni) and the reported scratch size. It prepares each octave's y lattice keys, displacements and fades eight rows at a time. Repeating the last valid index fills only the private tail of a 32-row array. The inner loop consumes the requested rows. Multiplication by the odd y prime preserves distinct 32-bit lattice keys, and row zero always initializes all four corner gradients. This works for arbitrary validated heights and widths. The extra three 32-element arrays add 384 bytes, bringing local array storage to 1,408 bytes for one branch and 3,456 for a fused strip.

I checked the [source and compiler digests](../bench/results/n6-rows/replay.json) and replayed candidate SHA-256 `92f0133c7942c7557a3cd4b6294cbee94136b6c8afaeb4ce449877c69b4b407d`. All 6,293,091 candidate samples matched the oracle bitwise. All 66 candidate and comparator receipts matched the original checked buffers. The [quality record](../bench/results/n6-rows/quality.json) reproduced all eight recipes' earlier statistics with no flags. The [allocation record](../probes/evidence.json) matches this source tree. All control hooks fired, with no observed events during the cold, warm or rejected calls.

The release disassembly retains three ordered seed calls per cycle in each dimension. The 2D loop at RVA 0x20250 calls 0x13D70 and the 3D loop at 0x21800 calls 0x11FF0. The seed arguments are 0, 0x539 and 0xFFFFF93F. I found no packed single-precision fused multiply-add. The same equivalent-work classification applies.

### Row build timing audit

**All ten primary cases met the interval and p95 limits in [fast A](../bench/results/n6-rows/fast-a/timings.csv), [fast B](../bench/results/n6-rows/fast-b/timings.csv) and the [reverse-order confirmation](../bench/results/n6-rows/reverse/timings.csv).** The H2 median ratios were 0.598×, 0.427× and 0.597× respectively. The largest fast upper interval endpoint was 1.007× for S2 in B, below its 1.10× limit but compatible with equal performance. The largest fast p95 ratio was 0.933×. The separate [B2 A](../bench/results/n6-rows/b2-a/timings.csv) and [B2 B](../bench/results/n6-rows/b2-b/timings.csv) sessions met the stretch rule. The single [strict diagnostic](../bench/results/n6-rows/strict/timings.csv) met all ten timing limits.

I independently checked all 1,260 pairs against the frozen executable, source and validation receipts. Both runners used AVX2, matching output alignment and verified mask `0x40`. All warmups, cycle counts and pair orders conformed. The shortest batch was 29.64 ms. I reproduced the paired medians, bootstrap intervals, p95 ratios and threshold decisions. Reversing case order preserved GF/FG alternation within each case.

[First-to-last ten-pair drift](../bench/results/n6-rows/order.json) for P2 was −10.7% in A, −17.9% in B and −0.5% in reverse order. S2 moved +10.5%, +6.3% and −3.9% respectively. The confirmation retained all observations, including batches around 2.5× their runner's median. These data support qualification for this release pair, host and CPU policy only. The variation limits claims about precise speedups.
