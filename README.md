# Evolving robot motion programs

[![Franka Panda in the simulated workspace](film/cover.jpg)](film/Panda.mp4)

[English paper](paper/main.pdf) · [Run the notebook](experiment/Contact.ipynb) · [Two-minute film](film/Panda.mp4) · [English captions](film/Panda.en.srt) · [Interactive laboratory](Lab.html) · [Connector close-up](transfer/Connector.mp4)

A simulated Franka Panda must insert a peg, pull a cube with a hook and push a cube with a rod. A short program describes the movements. The interpreter estimates the relevant contact points from two calibrated RGB-D cameras and controls the arm using inverse kinematics. The search edits the program, executes the alternatives and selects a winner before testing on unseen scenes.

In the three-task comparison the full procedure gained **12.79 percentage points** over uniform mutation. Most of that difference was already present in a fixed program developed on separate scenes. We then gave competing searches the same starting setting to study the value of the editing rule. Finally, we transferred motion sequences to a two-pin plug and compared three ways to initialise a new search.

## Contact calibration and search on three tasks

| Program or search | Side insertion | Hook retrieval | Rod push | Mean | Successes |
|---|---:|---:|---:|---:|---:|
| Uniform mutation | 47.40% | 82.94% | 96.74% | 75.69% | 6,976 |
| Fixed setting | 73.44% | 91.41% | 94.53% | 86.46% | 7,968 |
| Calibrated search | 75.81% | 92.38% | 97.27% | **88.49%** | **8,155** |

Each row covers 9,216 test assignments. There are 24 matched search runs and 128 shared test scenes per task. Fixed deploys one task-specific program without online search. Its repeated outcomes enter paired differences but provide only 128 distinct test configurations per task. [Complete four-search comparison and two deployment checks](experiment/tables/results.json)

- **Full procedure versus Uniform.** The net gain is 1,179 successes. The multiplicity-adjusted interval ranges from +9.67 to +16.11 percentage points.
- **Fixed versus Uniform.** The preset accounts for 992 of those net successes, or 84.1%. The development experiments used [16,896 additional simulations](experiment/tables/pilots.csv).
- **Search versus Fixed.** Selection adds a further 187 net successes, or +2.03 points. The descriptive 95% interval is [+0.05, +4.10]. The individual intervals for insertion and retrieval include zero. On the rod push, Fixed loses 68 successes to Uniform and selection recovers 84 over Fixed.

Each comparison pairs the programs on the same test scenes. The [insertion diagram](paper/method.pdf) shows how the search perturbs one coordinate at a time. The reported gain covers the entire procedure. The [analysis](experiment/independent.py) resamples search runs and scenes as separate dimensions while keeping method pairs together.

## Search from a common starting point

The [matched comparison](matched/README.md) uses fresh configurations for insertion and retrieval. Each run starts from the same eight archived candidates across nine methods. **Warm** gives ordinary mutation a calibrated start. **Random** uses the same centre rule and coordinate scales as Calibrated but draws six distinct neighbouring vectors. **Pairs** and **Angles** isolate a change in directional pairing at the same scaled length. **Free** removes the preset route, timing and numerical centre together. **Relaxed** changes the transfer diagnosis in Guided. The [design](matched/DESIGN.md) specifies one primary contrast and separates all other comparisons.

| Search on new scenes | Insertion | Retrieval | Mean |
|---|---:|---:|---:|
| Uniform | 42.64% | 73.44% | 58.04% |
| Warm | 73.37% | 93.68% | 83.53% |
| Random | 77.73% | 94.27% | 86.00% |
| Calibrated | 77.73% | 94.14% | 85.94% |

On 12 paired runs per task and 128 new scenes per task, Warm recovered **783 of the 857** net successes separating Uniform and Calibrated. The two-task comparison uses the first 12 bank blocks and has 3,072 test assignments per method. The three-task comparison uses all 24 blocks and has 9,216 assignments per method.

The primary comparison is Calibrated minus Random. Calibrated succeeded alone in 46 paired cases. Random succeeded alone in 48. The difference is −0.07 percentage points with a 95% crossed bootstrap interval of [−1.17, +0.91]. This range admits a small benefit in either direction. [All nine methods and Fixed](matched/tables/results.json) · [Validation curves](paper/same_start.pdf) · [Episode outcomes](matched/tables/test.csv)

## Route proposals from Qwen and random sampling

In a separate [route experiment](matched/EXTRA.md), four sources each proposed four changes to an initial sequence from a grammar of 24 routes. They used 40 evaluations per block. Another 56 evaluations tested numerical adjustments with the route held fixed. The routes and refinements were frozen before testing on 64 new scenes per task, repeated over six matched blocks.

- In [the first hook block](matched/example.py), the initial route ASCPFW retrieved the cube once in 64 trials. The selected route ASCHPWFW succeeded 48 times. Adding 3 mm to the approach height gave 47 successes. In scene 36100000, direct contact between the robot and cube disqualified the last motion despite meeting the simulator goal.
- Over all six blocks, the random proposer obtained 318 hook successes out of 384 before refinement. Qwen with failure summaries obtained 194. Both proposed overhead travel 14 times. The random proposer covered all six blocks, Qwen four. For insertion their respective counts were 296 and 310. [Matched intervals](matched/tables/extra.json) · [Proposal history](matched/tables/routes.csv) · [Held-out outcomes](matched/tables/route_test.csv)
- The three Qwen conditions made 144 constrained requests with 25,856 input and 715 output tokens. Every response was valid under the grammar. Requests took 64.92 seconds summed over clients. The main comparisons reused the bank and required no new sampling.

## Depth noise and insertion accuracy

For one frozen insertion program, independent depth noise with a standard deviation of 2 mm prevented detection in all 64 trials. Filtering and rounding the same measurements recovered 63 detections. Of those, 46 ended in successful insertion. On clean depth the same program succeeded 5, 52 and 62 times at radial clearances of 1, 3 and 5 mm. The opening changes both the physical constraint and the simulator's acceptance region. [All programs and settings](matched/tables/sensing.csv) · [Mask measurements on an example image](matched/camera/areas.json)

| Clean observation | 2 mm depth noise | Filtered depth |
|---|---|---|
| ![Original silhouette](matched/camera/clean.png) | ![Fragmented silhouette](matched/camera/noisy.png) | ![Recovered silhouette](matched/camera/filtered.png) |

## Transfer to a two-pin connector

In [PlugCharger-v1](transfer/README.md), a two-pin connector must enter a socket with 0.5 mm clearance on each side of each blade. We extracted three command sequences and timing offsets from 48 validation-selected peg and hook programs. The new task uses the same robot controller, with new target geometry and an upward-looking depth view. All methods received both. The [protocol](transfer/PROTOCOL.md) fixes the three starts, evaluation budgets and paired analysis before search.

| Starting population | 20 evaluations | 40 | 60 | 80 |
|---|---:|---:|---:|---:|
| Library of earlier routines | 95.51% | 97.98% | 97.92% | 97.98% |
| Cold, three random routes | 95.31% | 96.03% | 97.79% | 97.85% |
| Span, three types of transport | 94.92% | 97.85% | 97.79% | 97.85% |

The same 96 new configurations were used in all 16 search blocks. The primary comparison averaged the four checkpoint differences. The mean difference between Library and Cold was **+0.60 percentage points** (95% paired interval −1.56 to +3.42). At 80 evaluations, Library solved 1,505 of 1,536 cases and both controls solved 1,503. A fixed lift and carry from the hook task, adapted to the new part, already solved 94 of 96 scenes.

**What matters at contact?** The selected Library programs achieved 1,505/1,536 successes with correction and 299/1,536 when the entire adjustment stage was omitted, a difference of 78.52 points. In a follow-up control we kept the camera reading and the nine-tick motion but commanded zero displacement. That control achieved 290/1,536 (18.88%). With time matched, the measured displacement added **79.10 points** (95% interval +69.47 to +87.89). This comparison concerns the controller on this specific fixture. The task scores terminal pose while the hand may still hold the plug.

[Paired close-up in Blender](transfer/Connector.mp4) · [English captions](transfer/Connector.en.srt) · [Recorded success](transfer/replay/success.mp4) · [Zero displacement](transfer/replay/zero.mp4) · [Missed grasp](transfer/replay/failure.mp4) · [Full results](transfer/tables/results.json) · [Time-matched observations](transfer/tables/timing.csv)

## Computational cost

The [execution ledger](matched/tables/ledger.json) counts 838,444 executions through the camera tests. Adding the [7,201 connector executions](transfer/tables/results.json) gives **845,645 simulator executions** across the recorded stages. Each entry counts a simulator run, including repeated measurements, checks and the initial series excluded after the [scene reset test](evidence/RESET.md). Distinct scene counts and evaluation budgets appear separately in each protocol. The matched comparison used 129,772 executions including repeats and took 4 hours 50 minutes on a shared RTX 3090 host with CPU physics. A cached execution still counts against each method's evaluation budget.

## Check the results on a CPU

Use an extracted local copy with Python 3.12. The commands below read existing logs without starting the simulator or the language model. Enable Python assertions.

```bash
python -m pip install numpy==1.26.4 opencv-python==4.11.0.86
python -B check_study.py
python -B verify.py
python -B matched/recount.py
python -B transfer/recount_transfer.py
python -B matched/example.py
python -B matched/mask_example.py
python -B film/measure.py
```

The first check uses the Python standard library to reconstruct the gains from paired outcomes. The verifier checks the manifest and restores two original protocol files from [the contact registration](experiment/registration.zip) and [the archived protocols](evidence/protocols.zip). Their exact contents enter the run identifiers. It then checks model proposals, populations, test assignments, repeats, camera traces and estimates.

The following command reproduces the initial search and the route comparison in a fresh directory. The route comparison measures Adaptive against Uniform (−2.56 percentage points). The three-task result above measures Calibrated against Uniform (+12.79 points) on a new set of scenes.

```bash
python -B evidence/replay.py rebuilt-history
```

The interactive viewer works offline after extraction. Open [Lab.html](Lab.html) in a WebGL 2 browser. The 3D mode shows two measured programs per task. The other views let you inspect eight generations and all 128 scene outcomes in each of 24 runs. The viewer and the film illustrate the three-task comparison. Their captions are in Russian.

## One program, two different outcomes

| Task | Calibrated success | Calibrated failure | Same configuration, Uniform |
|---|---|---|---|
| PegInsertionSide-v1 | [Insertion](film/raw/peg-win-calibrated.mp4) | [Miss](film/raw/peg-miss-calibrated.mp4) | [First scene](film/raw/peg-win-uniform.mp4) · [Second scene](film/raw/peg-miss-uniform.mp4) |
| PullCubeTool-v1 | [Retrieval](film/raw/tool-win-calibrated.mp4) | [Miss](film/raw/tool-miss-calibrated.mp4) | [First scene](film/raw/tool-win-uniform.mp4) · [Second scene](film/raw/tool-miss-uniform.mp4) |
| PokeCube-v1 | [Push](film/raw/poke-win-calibrated.mp4) | [Miss](film/raw/poke-miss-calibrated.mp4) | [First scene](film/raw/poke-win-uniform.mp4) · [Second scene](film/raw/poke-miss-uniform.mp4) |

On insertion scene 4100001 the axial position of the tip is −94.0 mm for Uniform and −0.9 mm for Calibrated. On scene 4100056 the ranking reverses. The recordings were selected by a fixed illustration rule. The full test matrices determine success rates. [Episode catalogue](film/raw/index.json) · [Blender scene sources and selection details](film/README.md)

## Experiments, data and code

| Stage | Measurement | Records and code |
|---|---|---|
| Mechanics | Grasp, transfer and release on two stacking tasks | [StackCube](evidence/stack-success.mp4), [StackPyramid](evidence/pyramid-success.mp4) and the [reset check](evidence/RESET.md) |
| Initial search | Program edits guided by execution feedback | [Protocol](evidence/initial-protocol.md), [raw runs](evidence/initial.zip), [held-out scenes](evidence/summary.json) and [feedback probes](evidence/FEEDBACK.md) |
| Transport | Success after changing the route from grasp to target | [Protocol](evidence/transport-protocol.md), [raw runs](evidence/transport.zip), [operators](study/design.py) and [interventions](evidence/route_interventions.csv) |
| Calibration | Effect of the preset and local search on unseen scenes | [Design](experiment/DESIGN.md), [development](experiment/develop.py), [mutation](experiment/calibration.py), [locked selections](experiment/locked.json) and [raw runs](experiment/evidence.zip) |
| Matched alternatives | Local probes from the same calibrated centre | [Design](matched/DESIGN.md), [operators](matched/methods.py), [raw runs](matched/records.zip) and [test assignments](matched/tables/test.csv) |
| Diagnostics | Route feedback and sensitivity to depth noise | [Pilot code](matched/routes.py), [sensor test](matched/sensor.py), [logs](matched/diagnostics.zip) and [offline audit](matched/diagnostics.py) |
| Skill reuse | Connector insertion under three initialisation rules | [Protocol](transfer/PROTOCOL.md), [source skills](transfer/skills.json), [search](transfer/series.py), [outcomes](transfer/tables/results.json) and [test observations](transfer/observations.zip) |

## Reproduce the simulations

Fresh simulation requires Linux, CPU physics, Vulkan rendering, the appropriate robot assets and [pinned Python dependencies](study/requirements.txt). Use an isolated environment and a separate working copy. The archived proposal bank suffices for both full search comparisons. Model weights are needed only to sample new strings.

- [Early trials and transport](evidence/README.md)
- [Three-task search, development grids, independent analysis and figure build](experiment/REPRODUCE.md)
- [Matched controls, language sampling and stress tests](matched/README.md)
- [Two-pin connector, skill transfer and visual feedback](transfer/README.md)
- [Package checksums](SHA256SUMS)

## Scope and attribution

The [three-task controller](study/program.py) uses calibrated viewpoints, known geometry, colour thresholds and timed primitives. During execution, only the [original evaluator](study/world.py) and the [connector evaluator](transfer/sim.py) access object identities, ground-truth poses and contact pairs. The search can receive aggregate scores and the robot's instruction traces after execution. On tool tasks, strict success requires simultaneous two-finger grip and tool contact with the cube, no direct robot contact with the cube, and a terminal cube height strictly between 12 and 35 mm. All evidence comes from simulation.

Qwen2.5-Coder-7B-Instruct supplied the [initial bank](study/bank/) and the model proposals in the separate feedback experiments. The main evolutionary loops use Python operators. Codex assisted with implementation, execution, analysis, writing and visualisation. The [paper](paper/main.pdf) discusses limitations and cites the methods that motivated the design. [Geometry licences](study/cinema/) · [Viewer notices](lab/NOTICE.txt)
