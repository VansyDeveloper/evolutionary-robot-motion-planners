# Reproducing the study

Run from the root of a fully extracted project using Python 3.12. Keep the experiment and study directories together. The simulator tasks are PegInsertionSide-v1, PullCubeTool-v1 and PokeCube-v1. [The article](../paper/main.pdf) defines the contact and terminal criteria and their evaluation order.

## Check the records on a CPU

Run `python verify.py` from the root for a check of the selection file, logs, regenerated search histories, tables, two independent estimates, reverse replay and all cached requests. Use Python 3.12 with assertions enabled. Use a fresh virtual environment. The independent computation needs only NumPy. The full audit also imports OpenCV through the program interpreter.

```bash
python -m pip install numpy==1.26.4 opencv-python==4.11.0.86
python verify.py
cd experiment
python independent.py --compare tables
python score.py --src evidence.zip --out preview/rebuilt
python development.py --src evidence.zip --out preview/rebuilt
python duplicate_audit.py verify
```

The root verifier restores the original `PROTOCOL.md` files in `experiment/` and `matched/` and checks their bytes against the archived decision records. These files enter the run identifiers. Run `python -B verify.py --prepare` at the project root to check the manifest and restore just these inputs. An existing file with different contents stops verification. [Three-task design](DESIGN.md) · [Registered text](registration.zip)

The independent calculation rebuilds selection and reverse replay from population, validation and test logs. It recomputes the three contrasts and checks the estimates to an absolute tolerance of 1e-12. The second analysis regenerates each offspring and ancestry record, checks observation IDs and evaluation counts, and validates all 576 Qwen records. The [cache audit](QA.md) compares the repeated simulation of each cached request with its original result and writes `tables/cache_audit.json`.

[Contact.ipynb](Contact.ipynb) runs the independent calculation. The section *Direction of local probes* reads the [two-task comparison](../matched/README.md) in cell 8. The last cell reads the [two-pin connector results](../transfer/README.md).

## Search and evaluation seeds

Use task bases 4,000,000 for the peg, 5,000,000 for the hook and 6,000,000 for the rod. For task base B, trial i in 0 through 23 and generation g in 0 through 7, training episodes use B + 1000i + 10g + {0, ..., 7}. The validation set is B + 1000i + {500, ..., 531}. All trials within the task use the same test scenes B + {100000, ..., 100127}. The crossed bootstrap uses 20,000 draws and seed 17122026. Each generation consumes 64 training and 32 validation requests. Eight generations cost 768 requests per search.

The frozen records account for 221,184 search evaluations, including 53,448 exact repeated requests. The latter were separately re-executed and checked. There are also 36,864 test episodes, 18,432 deployment checks and 36,864 replay episodes. The development grids contain a separate 16,896 episodes. Aggregate worker time in hours is 1.04 for development, 10.32 for search, 3.33 for test plus diagnostics, 2.22 for reverse replay and 3.20 for the repeated requests. Concurrent worker durations are added. Proposal generation took 22.6 minutes across 576 calls and 141,039 tokens.

## Run physics from scratch

Complete the root verification above first, then run these commands inside the experiment directory of a fresh project copy. Input data files and source modules are retained as delivered. Outputs for a new run are written to dev, runs, reproduction.zip, preview and film/raw inside that copy of experiment.

The measured configuration used Linux, Python 3.12, CPU physics, a Vulkan-capable NVIDIA device for optical rendering and one thread per worker. Use an environment with a working graphics driver. Install the pinned simulator dependencies in an isolated environment. The command below uses the official CPU PyTorch wheel source as an extra package index. Reproducing from the saved inputs requires no API key or model download.

```bash
python -m pip install -r ../study/requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
python -m pip check
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python pool.py develop.py grid --out dev
python pool.py develop.py timing --out dev
python pool.py develop.py check --out dev
python pool.py experiment.py train
python experiment.py lock runs
python pool.py experiment.py test
python pool.py experiment.py repeat
python pack.py --output reproduction.zip
python score.py --src reproduction.zip --out preview/reproduced
python development.py --src reproduction.zip --out preview/reproduced
python independent.py --src reproduction.zip --compare preview/reproduced
python cases.py runs
```

Each stage must finish before the next. The default is one worker. The recorded pool invocations used `nice -n 15` and the flags `--workers 6 --reserve 6400`. The latter stops the supervisor's own workers if NVIDIA reports less than 6,400 MiB free. Each search can resume from completed, atomically written generations. For a clean replication start with absent `dev/` and `runs/` directories in a separate project copy. Keep the published logs, selections and outputs intact. A driver or physics version change can change the trajectories. Durations and raw file hashes may differ even when outcomes match. Recheck all comparisons in that case.

`experiment.py lock` reconstructs and writes all selections. Testing refuses to run without the lock. The selected programs are in `locked.json` and in the identical archive member `runs/locked.json`. The 72 matched groups draw from disjoint training and validation sets and share only the test set for each task. The signed difference always subtracts the named comparator from Calibrated. The exact decision rule is preserved in [registration.zip](registration.zip).

## Evidence map

- `repeat_search.zip` contains 72 batches of fresh ManiSkill runs for requests originally served from the cache. Each recorded location maps to the generation, method, population member and scene in the original search.
- `evidence.zip` contains 384 development batches, 576 matched generation records, 72 held-out batches, 72 independent replay batches and the selection lock. The JSON inside each compressed record preserves all episodes, programs and measured run times.
- In `runs/peg-00-g0.json.gz`, the four entries in `methods` have identical initial programs. Each `rows` matrix has eight programs by eight training scenes. The training winner is tested on 32 additional validation configurations in `val`.
- In `runs/peg-00-test.json.gz`, the four selected programs and the two descriptive interventions have 128 rows each. The corresponding `-repeat` member repeats the four primary methods in a new worker process. These replicates are dependent.
- `tables/ledger.csv` records charged and actually simulated counts. `programs.csv` gives every final program, native and strict outcomes and failure categories. `curves.csv` contains every generation's validation score and running maximum.
- `tables/pilots.csv` is the complete developmental grid. `development.csv` and `development.json` isolate the paired development contrasts. `results.json` contains the crossed bootstrap estimates. `audit.json` includes the shared bank cost, counts and summed worker time. `independent.json` stores the second estimate from paired cell differences.
- `../film/raw/index.json` identifies the recorded cases. The raw clips correspond to actual display-camera images. The synchronized JSON traces store 20 Hz poses, joint readings, score and command endpoints. Every capture is checked against the original test record.

## Proposal bank

The shared bank was originally generated by [Qwen2.5-Coder-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF) Q4_K_M. The model SHA-256 is `509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c`. Prompts, grammar, sampler and fixed per-call seeds are in `../study/generate.py`. Each JSON bank entry contains the prompt, original text, parsed program and usage. To sample another bank use a separate llama-cpp-python environment and run `python ../study/generate.py coder.gguf --threads 2 --count 192 --out preview/new-bank`. Different model builds can change the samples. The included bank is the authoritative input.

## Rebuild the paper and interactive records

From the project root, after verification, run the following in a separate output copy. The calculations use NumPy and OpenCV, with Matplotlib for the figures. Build the text using Tectonic and the included ICML 2025 style. Times New Roman and Consolas were available when the PDF was built. Changing fonts may alter line breaks.

```bash
cd experiment
python score.py
python development.py
python independent.py --compare tables --out tables/independent.json
python case_geometry.py
python ../lab/data.py
cd ..
python lab/history.py
python paper/figures.py
python paper/flow.py
python paper/matched_figures.py
python paper/diagnostic_tables.py
python paper/transfer_figures.py
cd paper
tectonic main.tex
```

The three Blender stills show the hook at control ticks 36, 75 and 96. The example table is a direct transcription of the eight training winners in lab/history.json for task tool and trial 0. See the [media guide](../film/README.md) for all camera, music and offline browser builds.
