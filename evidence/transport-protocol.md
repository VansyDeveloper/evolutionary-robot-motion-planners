# Adaptive selection of transport routes

This experiment measures how route choice affects success on unseen scenes under equal search budgets. Each search starts with fresh route counts. The [initial search](initial-results.json) and pilot scenes use separate observations.

[Original protocol, 17 December 2026](protocols.zip) · [Estimates](route_results.json) · [Controller and operators](../study/design.py)

## Design

ManiSkill 3.0.1, CPU physics, single Panda, fully reconstructed scenes. The
controller uses optical depth, RGB, joint encoders, camera and robot calibration
and designed object-relative motion anchors. It never observes evaluator fields.
The optimizer receives terminal success, a scalar tie-break score, tick count
and the controller's own traces. Each movement is limited by an episode clock.
Insertion and hook retrieval keep the first study's 100-tick limits and metrics.
PokeCube-v1 uses its 50-tick limit, including five sensing ticks, compressed
command durations and a final hold to tick 50. Its official endpoint is cube
center within 50 mm (horizontal) of the target and a stationary arm. For either
tool task primary success also requires simultaneous both-finger/implement and
implement/cube contact on one physics substep, no robot-cube contact at any
substep and final cube center height strictly between 12 and 35 mm. Also report
native success. Insertion uses the native terminal test. Camera failures,
truncation, inverse-kinematics errors and ineffective actions consume their full
evaluation allocation.

Tasks are peg, tool, poke. The last is a transfer of the search algorithm to a
different manipulation primitive with a designed task adapter, new prompts and
new searches. It is not zero-shot transfer of a trained controller. Poke development includes
a ten-scene control script for instrument alignment and target segmentation.
These scenes have IDs 0–9. The initial false target detection motivated a
chroma check. All four scripted paths then passed 10/10 on these development
examples. A ceiling effect on this task is possible.

## Variation

Each of 24 trials per task starts from eight shared frozen Qwen proposals.
One grammar-constrained slot per bank ensures a valid edit location. The seven
remaining proposals use the broad command grammar. No selection by performance.
Use exactly the same bank, training batches, validation and test configurations
for all four arms in a matched trial. In each generation evaluate all eight
members on eight new scenes, then the best training member on 32 fixed validation
scenes. Rank lexicographically by success count, summed scalar progress and
fewer ticks. Resolve perfect ties by first occurrence. Retain the best validation
tuple across eight generations. Evaluate that one program on 128 held-out scenes.

- **Uniform** uses the first study's uniform-site evolutionary operator.
- **Guided** uses its fixed first-violation rule with signed residuals.
- **Paired** and **Adaptive** form a four-way block in generations 2 to 8. Pick
  the highest training-ranked eligible template. Between the first closure C
  and subsequent approach P allow exactly an empty string, A, H or AH. A later
  F is required. All four strings must fit in 14 opcodes. Only that interval
  varies. A raises above the source and H travels above the target. Preserve
  the elite if it is outside this block. Fill other slots with distinct offspring
  from the same Uniform mutation family, resampling the route of compatible
  offspring. For Paired this draw is uniform. Adaptive draws with probabilities
  0.05 + 0.80 × (wins_r + 1)/(sum of route wins + 4). Counts use only the completed
  training blocks within this task and trial. Reset each search. The second
  generation uses uniform weights in both arms. Equal evaluation counts include
  elites and repetitions. The four alternatives test the effect of the command
  under a fixed clock, including changes in time available for later commands.

## Scene splits and accounting

In design.splits the task base B is one, two or three million. Generation g
and trial i are zero based. Training is B + 1000i + 10g + 0…7, validation
B + 1000i + 500…531. The common test set is B + 100000 + 0…127. The small
integration profile adds 400000 and never contributes to the study.

| Partition | Episodes |
| --- | ---: |
| 3 tasks × 24 trials × 4 methods × 8 generations × 96 | 221184 |
| Selected programs × 128 test scenes | 36864 |
| Interleaved reverse-order independent replay of tests | 36864 |
| 4 interventions × 3 tasks × 24 trials × 64 other scenes | 18432 |
| Noise check on first 64 test configurations per program | 18432 |
| Total | 331776 |

Replay uses a fresh process in a separate pinned installation. Compare every
saved field except elapsed compute time. Diagnose discrepancies before reporting.
The intervention check uses the final Adaptive training block on the disjoint
range B + 200000 + 0…63, irrespective of test outcomes. Estimate marginal effects
of A and H by averaging their paired differences over the other factor, and
the interaction as both minus lift minus transfer plus direct. Depth stress
adds independent Gaussian noise (2 mm standard deviation) to positive optical
depth at each pixel. Common noise seeds per scene and read index permit a
paired clean comparison. Report these analyses separately from primary scores.

## Inference and reporting

Average the three task success rates with equal weights. Primary comparisons
are Adaptive minus each of Uniform, Guided and Paired. Draw 20000 crossed
bootstrap replicates with seed 17122026, resampling trial indices and scene
indices independently within each task and keeping methods paired. Use
two-sided percentile intervals of 98 1/3 percent each for a Bonferroni family
of three comparisons. The target is a point gain of at least five percentage
points against Uniform and positive lower bounds against all three controls.
Also show each task and all trials with descriptive 95 percent intervals and
leave-one-trial-out sensitivity.
Report validation best-so-far against charged episodes, achieved contact and
timeout rates, model tokens and compute time. The controller and search rules are fixed across the comparison.

For an illustrative demonstration, use the first mixed block per task in
trial and then scene order, with at least one success and one failure. If no
such block exists, show the first successful block, or the first block if all
failed. Retain every outcome for statistics. Label presentation camera renders
and distinguish them from the simulator's recordings.
