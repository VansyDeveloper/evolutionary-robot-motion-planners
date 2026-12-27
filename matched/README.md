# What does search add after calibration?

[Study design](DESIGN.md) · [Secondary experiments](EXTRA.md) · [Primary tables](tables/results.json) · [Pilot results](tables/extra.json) · [Execution ledger](tables/ledger.json)

The comparison holds the cameras, interpreter, search budget, starting population and scene IDs constant within each run. All methods run on the same machine with a fresh set of simulated scenes. Its estimates concern insertion and retrieval. The earlier [three-task results](../experiment/tables/results.json) have a different denominator.

## Check the saved observations

Use Python 3.12 and the two CPU dependencies in the [main instructions](../README.md). Run from the project root.

```bash
python -B verify.py --prepare
python -B matched/test_methods.py
python -B matched/verify.py
python -B matched/recount.py
python -B matched/example.py
python -B matched/route_coverage.py
```

The [first hook example](example.py) prints the training ranks, the three programs, all three success counts on 64 held-out configurations and the earliest test scene where the selected route succeeds while the starting route fails. The unmodified starting route is available on every scene because Blind selected it independently in that block.

The verifier reconstructs proposals, parent links, scores, selected programs, hardware comparisons and the reverse-order repeat. It also replays the language model's decision history from saved responses, rebuilds each prompt from the available training observations and checks the complete grammar and settings. It never invokes a model. The separate recount uses only NumPy and the standard library. It looks up test outcomes by the full program in the archive, independently of the stored index, and computes the intervals by contracting the scene dimension first.

To regenerate tables in a new directory without changing the supplied ones, run the following commands.

```bash
python -B matched/analysis.py matched/records.zip rebuilt
python -B matched/diagnostics.py matched/diagnostics.zip matched/records.zip rebuilt
python -B matched/recount.py matched/records.zip rebuilt
python -B matched/ledger.py
```

## What is in each archive?

| Archive | Entry | Meaning |
|---|---|---|
| [records.zip](records.zip) | task-run-generation.json.gz | Nine populations, ancestry, per-scene observations, best candidate and validation. Generation 1 also holds the Fixed scores. Indexing begins at zero. |
| records.zip | selection.json | All 216 locked winners and two Fixed programs, with source signature |
| records.zip | test-task-seed.json.gz | One row per distinct program. The assignment index maps algorithms to these rows. |
| records.zip | reverse-task-seed.json.gz | Ten scene repeats in fresh processes, with program order reversed |
| [diagnostics.zip](diagnostics.zip) | policy-task-block.json.gz | Full prompts, outputs, transcribed calls, tested routes, chosen string, local probes and measurements |
| diagnostics.zip | routes-lock.json and route-task-seed.json.gz | Locked route variants and test outcomes before and after numerical selection |
| diagnostics.zip | view-task-index.json.gz | Fixed programs with paired depth noise, image filtering and socket changes |

The primary search charges 165,888 evaluations. The additional Fixed reference uses 768 validation scores in total. The test maps 109 entries per task to 128 scenes each. A single Fixed outcome is reused across 12 paired comparisons. Counting those copies as fresh measurements would overstate precision. The five reverse test scene indices on each task were specified in advance.

[Validation](tables/validation.csv) stores successes out of 32 for the current leader and running maximum. The Fixed row repeats the same reference for plotting. In [test.csv](tables/test.csv), run −1 indicates Fixed. [Route choices](tables/routes.csv) retain proposal order, and step 0 retains the preset. [Pilot test outcomes](tables/route_test.csv) use tuned 0 before refinement and 1 after it. [Sensing](tables/sensing.csv) counts an explicit perception exception as missing. A detected but inaccurate pose can also cause a miss, so seen_failed is not proof of a motor fault. The median operation includes re-quantisation. A different socket changes both the collision geometry and the native success region.

## Run new simulations

Use a working copy with a fresh runs directory. The original experiment used Linux, an RTX 3090 for Vulkan rendering, Python 3.12, SAPIEN 3.0.3, ManiSkill 3.0.1 and CPU physics. Install the [pinned packages](../study/requirements.txt) in a separate environment with the CPU PyTorch wheel index. The robot models and a functioning Vulkan ICD must be available. Test scripts require Python assertions.

```bash
python -m pip install -r study/requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
python -m pip check
python -B verify.py --prepare
python matched/run_series.py stamp
bash matched/replicate.sh main
bash matched/replicate.sh sensor
```

The launcher defaults to one worker. Use WORKERS=4 to reproduce four-way scheduling. The load thresholds in [control.py](control.py) reflect the original shared system. For a dedicated host one can instead use the train, seal, test and reverse commands of [run_series.py](run_series.py) directly, keeping the selection SHA-256 in MIPT_LOCK during testing. Completed generations are resumable. Use a separate directory for any modified code, bank or protocol.

The pre-run signature is `8a7460344309c155b4cb018771506883eb688930ac883720499ecdc0e4ec7b3b`. [methods.py](methods.py) specifies the included files and line-ending normalisation. A preflight on the new machine reproduced all 48 old binary outcomes and durations in ticks. Twelve secondary progress values and one trace differed. Two further repeats on the new machine agreed in all 96 comparisons. The [observations](runtime/) and [ledger code](ledger.py) preserve those checks. Different graphics drivers or simulation builds can affect later choices. The archived outcomes are the reference for the reported estimates.

## Optional language-model run

Only resampling the structural pilot needs model weights. Use [Qwen2.5-Coder-7B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF) Q4_K_M and the Vulkan build of [llama.cpp b13723](https://github.com/ggml-org/llama.cpp/releases/tag/b13723). The expected weight SHA-256 is `509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c`. Set library paths for the installed binary. The script starts a single local server on a Unix socket and shuts it down at the end. Use a short working path on Linux. It requires at least 13,000 MiB of free VRAM at startup. Sampling on another build or GPU may yield different valid strings even with the same seed.

```bash
bash matched/replicate.sh routes /path/to/llama-server /path/to/model.gguf
bash matched/replicate.sh report
```

The report command reads the new main, sensor and pilot runs together. The unrefined route uses 40 observations per source and block. The refined route costs an additional 56. The four sources share the same budget at each stage. Token counts and the sum of client request times measure model usage separately. Concurrent client times can overlap, so their sum cannot be interpreted as elapsed wall time.

## Inspect the camera example

[Unannotated camera arrays](runtime/views.npz) store the two RGB images and optical depth fields from tick 10, before a program moves toward the peg. [The side projection](camera/side.png) marks the contour and inferred centre. [The wall mask](camera/mask.png) shows the enclosed opening. The marker is added after inference. The following commands regenerate the images and compare the estimated opening centre with the archived static fixture for this scene. The camera recapture is excluded from the test counts.

```bash
python -B matched/camera_case.py inspect matched/runtime/views.npz rebuilt-camera
python -B matched/mask_example.py rebuilt-camera
python -B film/measure.py
```

The [mask example](mask_example.py) uses this same overhead image to isolate the detector. Its [three measurements](camera/areas.json) give the largest contour area before noise, at 2 mm of depth noise and after median filtering and rounding. The 100-square-pixel threshold applies to one contour. The total number of remaining pixels alone does not determine visibility.
