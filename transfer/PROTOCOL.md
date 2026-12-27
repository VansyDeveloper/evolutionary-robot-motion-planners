# A transfer test on a two-pin connector

27 December 2026. Freeze this design and all selection code before training.

Does starting with reusable motion programs improve success early in the search for a way to insert a two-pin charger? The target task is the unmodified PlugCharger-v1 in ManiSkill 3.0.1, with PandaWristCam, CPU physics, 200 control ticks and the native terminal predicate. It requires a pose error no greater than 5 mm and an angle error no greater than 0.2 radians. The two slots have a nominal 0.5 mm clearance per side. The predicate does not require release. Keep at most one execution per (program, scene) in a block. No edits may depend on held-out scenes.

Use the same object detector, calibrated depth observations, joint controller and target-specific motion anchors for every method. The under-table view is modelled as an upward-looking inspection camera flush with the table. It estimates the lateral error of both pins after pickup. The geometry, camera and timing adapter were developed on 249 executions, including a 25-scene initial probe, 32 depth captures and four 48-scene checks. Some scenes and routes were reused during this development, including the transferred routes. This is a test of a known task on new configurations, not zero-shot transfer to an unknown environment.

## Interventions

Extract the three distinct (operation sequence, relative movement time) pairs found among all 48 validation-selected insertion and retrieval programs in experiment/locked.json. Retain order and pauses. Rebind grasp location and target coordinates to the new body. All candidates start at the centre of the new part. The new lateral adjustment is available to every search.

- Library starts with all three transferred routines.
- Cold starts with three different random routes from the same grammar, without replacement. Each route has one of the two possible initial speed offsets.
- Span, a coverage control without access to saved programs, includes a direct approach, a lift with overhead transfer and one partial transfer. It samples pauses and the speed offsets. This control tests whether a good result requires the source library or simply a range of routes.

All routes begin ASC, optionally lift A and/or transfer H, approach P, wait zero to two times, then insert F. Movement time offsets start at 0 or 2 ticks. In subsequent populations keep the training winner and change either its route or one number. The three grasp offsets are -3, 0, +3 mm and the three time offsets are 0, 2, 4 ticks. One offspring changes route, the other changes one number. The source code fixes all seeds and tie breaks.

## Allocation and estimates

Run 16 blocks. In block i use seeds 42000000 + 100 i + 10 g + j for training, with generations g = 0 through 3 and j = 0 through 3. Use eight shared validation scenes (offsets 50 through 57). The training leader is scored on validation, with the best validation program so far retained after each generation. Rank lexicographically by more successes, smaller summed terminal distance in millimetres rounded to 5 decimal places, then fewer ticks, then earlier position. A program has to work across scenes. Ground truth stays inside the evaluator, which returns an aggregate rank after executions. Each method spends 4 × (3 × 4 + 8) = 80 evaluations in each block. The archived 48 source programs are an additional input to Library.

Seal the four validation incumbents per method and block before any test call. Evaluate each checkpoint on the same 96 held-out scenes numbered 43000000 through 43000095. Also evaluate the final Library programs with the lateral correction disabled, and the single full-transfer program ASCAHPF at nominal settings with and without correction. Cache identical programs, with every logical assignment retained. Repeat the first four scenes in reverse program order in a fresh process. Keep these repeats out of success rates.

The primary contrast is Library minus Cold in mean held-out success across the four equally spaced checkpoints (20, 40, 60 and 80 evaluations). A positive value means higher average success over this budget. Report first and last differences, Span comparisons and feedback ablations separately. For all differences use a paired crossed bootstrap over the 16 blocks and 96 physical configurations (20,000 independent draws of row and column weights, NumPy seed 271242). Resample all four checkpoints together. Report variability conditional on these source programs and the target apparatus. An interval spanning zero does not establish an advantage. Include the average fraction of missed observations and IK faults. No stopping based on scores. Illustrate the first native success and first failure of the final Library policies in block-major, scene-major order. Test outcomes never determine the learned programs.

