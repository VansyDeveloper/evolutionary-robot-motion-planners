# Evaluation protocol

Fixed before the full run on 17 December 2026 (Moscow time).
The primary unit is an independently evolved program, evaluated on common new scenes.

* Two endpoints, reported separately. Standard final success in PegInsertionSide-v1.
  In PullCubeTool-v1 also require simultaneous contacts between both fingers and tool and
  between tool and cube during a physics step, no hand/robot contact with the cube,
  and final cube-centre height 12–35 mm. Also report the stock pull metric.
* Three search methods. Uniform samples the edit site without diagnosis. Local uses
  the first violated contract and random signs for perturbations with measured magnitudes.
  Guided uses those magnitudes and signs. All three have the same low-level controller,
  visual servo option, retry branch, instruction set and scalar scores.
* Five search seeds per method and task. Each matched triplet shares eight frozen LLM
  programs and training, validation and test configurations. Six generations. Each of
  eight candidates receives eight scenes per generation. Ranking is by success count,
  summed diagnostic progress, then fewer ticks. One elite survives. The top training
  program receives 16 validation scenes per generation. The best validation program,
  with the earlier winner retained on ties, gets exactly 64 test episodes. Never use
  test results for search or selection. No early stopping.
* Search and validation budget per run is 480 episodes. The final test adds 64.
  Total 2 × 3 × 5 × 544 = 16,320. The same 64 scenes per task are reused across
  seeds and methods to enable pairing. Counts of physical episodes include repeated
  candidate programs. Only one shared bank of 80 task-specific LLM responses is needed.
* Amendment after the first complete execution. A permuted replay changed 63 of 1,920
  binary outcomes. Rebuild the entire scene on every reset and repeat all 16,320
  episodes. No change to operators, winner selection, budget, scenes or test criteria.
  This rerun reuses the originally specified splits. It is not a new independent test set.
* All scene numbers are determined by experiment.splits, disjoint from development
  and smoke tests. Complete episode resets, no restarts for bad perception, no
  simulator state in the program API. One tick is 50 ms, the budget is 100 ticks
  including an initial ten-tick sensing movement. Timeout is scored at the final state.
* Report final rates and guided minus comparator differences in percentage points
  with descriptive 95% crossed paired bootstrap intervals (resample search seeds and
  scene IDs independently, keep all methods paired, 20,000 draws). Show all seeds.
  An advantage is supported on a task only when the interval for that contrast is
  wholly positive. With five searches, intervals are exploratory. Do not equate an
  isolated successful execution with robustness.
* Plot cumulative best **validation** success against actual episode counts and
  include costs, instruction lineage, failed perception and representative videos.
  Warm-ups and engineering tests do not count as evidence for the hypothesis.

