# Can an earlier motion program help with a new part?

A two-pin plug introduces a second, much tighter insertion problem. The connector has two blades, an independently rotated receptacle and 0.5 mm of clearance per side. The [ManiSkill task implementation](https://maniskill.readthedocs.io/en/latest/_modules/mani_skill/envs/tasks/tabletop/plug_charger.html) defines success by final translation and rotation errors of at most 5 mm and 0.2 radians. A release is not required. All runs use the original PlugCharger-v1, its PandaWristCam arm and its 200-tick limit. The installed plug_charger.py in ManiSkill 3.0.1 has SHA-256 `13b08f30d4975185fdfa42380ab160f86624419e5d2e0749b3a845c92d81278c`.

[Decision record](PROTOCOL.md) · [Outcome tables](tables/results.json) · [Test assignments](tables/test.csv) · [Validation histories](tables/validation.csv) · [Frozen observations](observations.zip)

## Outcomes

Across 16 paired search blocks and 96 common test scenes, Library achieved 1,505/1,536 at the last checkpoint, compared with 1,503 for each control. Averaged across checkpoints it gained 0.60 percentage points against Cold (95% interval −1.56 to +3.42) and 0.24 against Span (−1.60 to +2.21). These estimates apply to the fixed source library and this target adapter. Ten of the 16 final Library choices retained the hook command sequence. Six took a different route.

The selected programs achieved 299/1,536 when the adjustment phase was removed. In a follow-up we kept the phase and replaced a valid measured offset with zero. The same amount of time was available in both runs of each pair. Success dropped from 1,505 to 290. In the adjusted run, 1,215 failures became successes and no successes became failures. The improvement was 79.10 points (95% interval +69.47 to +87.89). The fixed nominal lift and carry achieved 94/96 with adjustment, 14/96 with the stage removed and 12/96 with zero displacement. The time-matched control uses the same frozen test configurations and was designed after the primary results. It adds 960 executions to the original 6,241. [Timing code](timing.py) · [Raw observations](timing.zip) · [Paired outcomes](tables/timing.csv)

The final Library policies skipped adjustment in 29/1,536 assignments (1.89%) when the blade estimate was missing. The corresponding number for each other search was 31/1,536 (2.02%). No final search policy missed the overhead detection, exhausted its time or recorded an inverse-kinematics fault. All 140 reversed-order checks reproduced the original observations exactly.

## What is transferred?

[The extraction code](library.py) reads all 48 earlier validation winners on peg insertion and hook retrieval. It stores three different reusable routines in [skills.json](skills.json). They are executable operation sequences, including pauses and relative movement times. The two peg routines differ by one pause. The hook routine lifts the object and carries it over the destination before approach. The same [joint controller](../study/robot.py) executes moves, holds and inverse kinematics. Task-specific offsets and physical locations are recomputed from sensor observations. Every method uses the same target-specific primitives. Library alone receives the saved starting routines. Cold samples three legal routes. Span deliberately samples three different kinds of transport without looking at earlier outcomes.

[The target adapter](policy.py) fits the planar upper faces of the plug and socket in an overhead depth image. Known dimensions and the specified orientation range resolve the ambiguity of the plug axis. The second simulated depth camera looks up from the plane of the table. At approach, the [feedback rule](align.py) estimates the lateral position of the two blades between 37 and 46 mm in front of the fixture. Projection uses the height of the hand from forward kinematics, plus the known vertical offset to the bottom of the blades. A trimmed outer edge reduces bias from seeing a blade's side. The correction is clipped to 2 mm. If either blade has fewer than eight valid points the policy skips correction. The original feedback ablation removes the measurement and the nine-tick adjustment together. It cannot isolate changes in timing from changes in aim.

The new camera placement and part-specific geometry were designed during development. [Pilot observations](development.zip) store the 25 initial trials, 32 independent images at approach and four settings on 48 development configurations. The 249 executions include repeated settings and scenes. The source snapshot accompanying the pilot reflects the controller at the end of development. The initial probe used no upward view or feedback. The [camera archive](inspection.zip) pairs the 32 depth captures with reference poses for offline measurement. Only [the measurement script](inspection.py) reads those reference poses. Do not infer accuracy on a physical camera from this simulation.

## Recompute from the distribution

Use Python 3.12 with the two [CPU dependencies](../README.md) and run these commands from the root of Panda. Keep assertions enabled. No GPU, model or simulator is needed for these checks.

```bash
python -B transfer/library.py
python -B transfer/use_skills.py
python -B transfer/inspection.py
python -B transfer/analysis_transfer.py
python -B transfer/recount_transfer.py
python -B transfer/verify_transfer.py
```

[use_skills.py](use_skills.py) provides Python callables over the stored sequences. For example, pass the arm and the depth-derived perception tuple to the hook routine.

~~~python
from use_skills import skills
carry = skills()['ASCAHPF']
notes = carry(arm, observation)
~~~

Run the example from the transfer directory with an initialized simulation arm. The command-line demonstration checks operation order and movement times without physics. It disables the correction for that demonstration alone. The experiment uses Skill.program() and the same interpreter directly.

The first analysis reconstructs the search and the retained candidates from training and validation observations. The second ranks the populations independently, reads the raw episode rows by program identity and contracts the bootstrap weights in reverse order. Each column of 96 configurations is shared by all 16 blocks. The row and scene bootstrap preserves those dependencies and the pairing across all four budgets. Running the first analysis with a new directory argument writes regenerated tables for comparison. [runtime.txt](runtime.txt) separates the selection commitment from test and reverse replay.

## Run new simulations

Use an isolated Linux working copy with the [pinned packages](../study/requirements.txt), CPU PyTorch, SAPIEN, Vulkan and the Panda assets, following the [simulation setup](../matched/README.md). A single worker suffices for the commands below. Four workers were used for the recorded experiment. Each worker needs a separate simulation scene. The simulator rebuilds the scene for every execution. The recorded test is the reference when different hardware changes contact outcomes.

```bash
bash transfer/replicate.sh work/connector 1
bash transfer/timing.sh work/connector work/time 1
python -B transfer/record.py work/connector work/connector-video
python -B transfer/record_timing.py work/connector work/time work/connector-video
```

The launcher checks the pre-run signature before training, writes a selection digest before testing and stores a new observations.zip inside work/connector. Choose a fresh directory when starting over. The four repeated scenes use fresh processes under four-worker scheduling. Only the evaluator in [sim.py](sim.py) reads simulator poses and computes outcome measures. The search receives a rank based on aggregate successes, terminal error and duration. Individual trajectories are never optimised on test scenes.

## Replay

[Paired close-up](Connector.mp4) · [English captions](Connector.en.srt) · [Same movement time, zero displacement](replay/zero.mp4) · [Control scene](zero.blend) · [Stage omitted](disabled.blend)

[Successful insertion](replay/success.mp4) · [Failed attempt](replay/failure.mp4) · [Without lateral adjustment](replay/disabled.mp4) · [Blender scene](success.blend)

The two time-matched traces agree exactly from reset through tick 117. A 0.472 mm correction changes the final position error from 17.328 to 0.444 mm. Both traces end at tick 158. The recordings use the first success and first failure among the selected Library programs in block and scene order. The additional disabled example is the first case where the selected program passes with correction and fails without it. These are illustrations. The full matrices supply the rates. Frame zero in a pose trace is the reset state. The simulator MP4 starts after the first control tick. The footage replays the same simulated episodes for display. Each recorded test assignment counts once in the success rate.

To regenerate the Blender view in a separate output directory, use Blender 4.5 with the bundled [Panda rig](../film/peg-win-calibrated.blend). This reuses mesh geometry only. The robot links, plug and socket follow the new episode. The socket uses open slots instead of the simulator's gold visual inserts. Materials, small edge bevels, lighting and presentation cameras are for display.

```bash
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P transfer/scene.py -- success work/success.blend
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P transfer/film.py -- work/success.blend work/check.json check Contacts 1280 8
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P transfer/film.py -- work/success.blend work/approach.mp4 clip Contacts 1280 8
```


## Rebuild the paired film

For the 21-second cut, render the two stored scenes into a separate work directory and assemble them with [edit_film.py](edit_film.py). Supply a directory with the Segoe UI regular and semibold fonts. This example uses Blender 4.5.14, FFmpeg with ffprobe and libx264, and Python with Pillow. The same scene keys, render settings and frame intervals reproduce the edit. Encoded pixels can differ with GPU, operating system, fonts and codec.

~~~bash
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P transfer/film.py -- transfer/success.blend work/success-Wide.mp4 clip Wide 1920 32 0 35
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P transfer/film.py -- transfer/success.blend work/success-Bench.mp4 clip Bench 1920 32 36 116
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P transfer/film.py -- transfer/success.blend work/success-Contacts.mp4 clip Contacts 1536 64 117 158
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P transfer/film.py -- transfer/zero.blend work/zero-Contacts.mp4 clip Contacts 1536 64 117 158
python -B transfer/edit_film.py work work/Connector.mp4 "C:/Windows/Fonts"
~~~

The first shot holds the initial pose for the title. Through tick 116 the film shows the shared pickup at 20 Hz. A pause at tick 117 introduces the comparison. The two streams then show exactly the same tick on the left and right, with four display frames per sample. The last view holds the final pose and reports the full-sample rates. No interpolation is used between recorded ticks. The CPU verifier also recomputes terminal position, relative angle and the success predicate from the two body poses in each of the four traces. The inspection view and overhead depth inputs are separate from these presentation cameras. The [scene audit](success-qa.json) and [zero-command audit](zero-qa.json) record the largest transform errors measured after reopening the files.

To extract the two stills used by the paper, select frame 0 and frame 41 of the success contact render. The other plots are regenerated by running python -B paper/transfer_figures.py from the project root with Matplotlib and NumPy installed.
