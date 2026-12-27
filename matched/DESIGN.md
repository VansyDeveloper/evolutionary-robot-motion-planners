# Matched contact search on unseen scenes

The [three-task comparison](../experiment/DESIGN.md) varied the initial setting and the search rule together. This experiment compares local search rules on fresh insertion and retrieval scenes. The primary comparison gives both searches the same calibrated centre and coordinate scales.

[Original decision record, 26 December 2026](../evidence/protocols.zip) · [Paired estimates](tables/results.json) · [Reproduction commands](README.md)

## Sampling and cost

Each task has 12 paired runs. All methods in run i start with the same eight programs from bank block i. The 128 test scenes are shared across runs, so each method has 1,536 assignments per task. A separate runtime check repeated 24 episodes per task across machines and two further episodes per task. The development scenes are disjoint from this sample.

For base B of 31,000,000 (peg) or 32,000,000 (hook), block i = 0..11, generation g = 0..7, training IDs are B+1000i+10g+[0..7]. Validation uses B+1000i+[500..531]. Test IDs are B+100000+[0..127]. All motion candidates in a generation use identical training scenes. A training winner receives 32 validation evaluations. The best validation winner over eight generations is sealed before any test scoring. Rank by strict successes, summed progress rounded to five decimals, fewer ticks and earlier occurrence. Preserve perception failures, timeouts and failed grasps in the denominator.

Charge each of the nine searches 8 × (8 × 8 + 32) = 768 queries per run. Fixed has no online search. Evaluate it on the same 32 validation scenes solely for comparison. Controller access, strict contact endpoints, scoring and all step limits stay unchanged. Exact program and seed repeats within a training block may reuse an execution. In the sealed test evaluate each distinct program once per scene and reuse identical entries by index. The ledger records both charged evaluations and simulator calls. No algorithm sees a cache, a test episode or an evaluator pose. Log time, candidates, lineage, observations and diagnostics. The 16,896 historical development episodes are an additional cost for using the prior.

## Comparisons

The primary contrast is Calibrated minus Random, averaged equally over the two tasks. A paired two-sided 95% interval entirely above zero supports improvement. All other contrasts are descriptive.

- Uniform uses the existing random edit operator. Guided uses the original failure diagnosis. Relaxed drops only the requirement for an overhead transfer H in the diagnosis. It still checks the gripper width.
- Calibrated uses the original repair and six signed coordinate probes. Warm starts its first edit with the elite, the same fixed centre and six distinct ordinary mutations of that centre. Later it uses the unchanged Uniform algorithm.
- Random retains the same elite and centre rule as Calibrated. It samples six distinct neighbours uniformly from the 26 nonzero vectors in {-1,0,1} cubed scaled by the same three steps. Both use the same per-coordinate bounds, projection and duplicate/timing rule. This changes joint direction and typical distance as well as pairing. Drawing six distinct single-axis neighbours would reproduce Calibrated exactly.
- To isolate pairing at matched step length, Pairs and Angles both draw a random signed diagonal in each of the three coordinate planes. The second probe flips both signs for Pairs and one random sign for Angles. Shared random seeds give the same first direction. Each second draw has the same marginal distribution. Both retain the original centre, projection and spare-slot rule.
- Free keeps the best eligible pick/approach/stroke parent as the centre. It inherits its route, timing, flags and offsets, with no pull back to the engineered centre. It tries the six original signed steps subject to the language bounds. Vacant slots take a pause or a tempo change. This bundles removal of the route, timing and numerical prior. It is not an isolated test of model quality.
- Fixed executes the first engineered centre with no selection. Assert that this program is the same across runs within a task.

## Verification and analysis

The source identifier is fixed before training. The verifier reconstructs proposals and validation selections from the observations. Each test process checks the SHA-256 of the ordered decisions. Replay test indices 0, 31, 62, 93 and 124 on each task with decision order reversed in fresh processes. Match all fields except duration. Do not mix hardware within the comparison.

Resample 12 runs and 128 scene indices independently with replacement within each task. Reuse each draw across methods. For the macro effect average task means equally. Use 20,000 draws from NumPy default_rng(27122026), linear percentile endpoints at 2.5% and 97.5%. Report paired net successes and task-specific intervals. Do not treat copies of Fixed as independent measurements. Report validation curves separately from test outcomes. Any further stress or model experiments use separate scenes and do not change this decision.

