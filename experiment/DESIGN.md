# Contact calibration on three tasks

The robot inserts a peg, retrieves a cube with a hook and pushes a cube with a rod. The [route comparison](../evidence/transport-protocol.md) tested which movement to make after grasping. This comparison varies the point of contact and the timing of that movement. The two stages share a controller and use separate scenes.

## Measurement

The controller uses calibrated RGB-D views and joint encoders. Insertion requires the simulator's terminal success condition. The hook and rod tasks also require both fingers to hold the tool while it touches the cube, no direct robot contact with the cube, and a final cube height strictly between 12 and 35 mm. The limits are 100, 100 and 50 control ticks respectively.

## Search

All four searches start each matched run with the same eight proposals. The [bank](../study/bank/) contains 576 programs from Qwen. Each task has 24 runs. Every generation evaluates eight programs on eight new scenes each, then its winner on 32 validation scenes. Eight generations cost 768 evaluations per method and run. A repeated request counts toward the budget even if the simulator result is cached. The [replay audit](QA.md) checks every such request.

- **Uniform** samples permitted changes across the program. **Guided** uses the observed failure to choose an edit. **Paired** evaluates alternative transport routes on shared scenes. Their [operators](../study/evolution.py) and [selection rules](../study/design.py) also define the controls in the route experiment.
- **Calibrated** retains the elite. It uses a task-specific transport sequence, dwell and initial offsets from separate development scenes. From a permitted centre it tests positive and negative steps in the grasp, lateral and vertical coordinates. Later centres can inherit winning displacements within one step of the preset. [Exact operator](calibration.py) · [Insertion example](../paper/method.pdf)
- **Fixed** deploys the initial centre without search. **Reset** replaces the selected program's lateral, vertical and grasp offsets with those of the first shared proposal. Both measure deployment effects outside the four-search comparison.

All methods use the same controller, [instruction set](../study/program.py) and scoring rules. The development grids used 16,896 additional simulations.

## Selection and test

Training ranks programs by strict successes, total progress, fewer ticks and then order. Validation selects one program per run. The [288 selections](locked.json) precede testing. Each method receives 128 common test configurations per task, giving 9,216 assignments. The fixed setting repeats the same program on each task. [Seed ranges, budgets and commands](REPRODUCE.md)

The three prespecified differences subtract Uniform, Guided and Paired from Calibrated. Each task has equal weight. The analysis uses 20,000 paired bootstrap draws over runs and scenes within each task, with seed 17122026. The rule requires a mean improvement of at least five percentage points over Uniform and positive lower endpoints for all three Bonferroni-adjusted 98⅓% intervals. Fixed and Reset have separate descriptive intervals.

[Complete estimates](tables/results.json) · [Independent calculation](independent.py) · [Original registered text, 17 December 2026](registration.zip)

This page describes the design. The archived protocol supplies the exact bytes used in the run identifiers. The root verifier checks and restores that file before replay.
