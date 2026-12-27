# How the motion experiments developed

[Initial decision record](initial-protocol.md) · [Reset diagnosis](RESET.md) · [Additional scenes](HOLDOUT.md) · [Prompting experiments](FEEDBACK.md) · [Route decision record](transport-protocol.md)

The two warm-up recordings use a fixed pick-and-place sequence with seed 0. StackCube-v1 executes 100 control ticks and StackPyramid-v1 executes 228. The recordings include 32 additional display frames each. These are checks of execution, not estimates of stacking reliability. [Single-cube trace](stack-success.json) · [Pyramid trace](pyramid-success.json)

## Verify from the archived observations

Run `python -B evidence/replay.py rebuilt-history` at the package root with the CPU dependencies listed in the main README. Choose a fresh output path for each run. The script expands the first archive, checks the original programs, outcomes and recordings, then reads the second archive through the transport analysis. It does not invoke the simulator. The extracted initial source and observations can also be inspected directly.

[initial.zip](initial.zip) preserves the code, seed proposals, training, validation, test, supplementary scenes, feedback and movies for the early search. The excluded subdirectory retains the superseded records that preceded the fresh-scene reset. The [scene reset comparison](RESET.md) explains the inclusion rule. The [original route and matched protocols](protocols.zip) preserve the decision records used by the analyses.

The [first complete search](initial-results.json) used 16,320 simulator executions after the reset change. The [supplementary results](summary.json) use 1,920 extra episodes with frozen programs. The [cost ledger](costs.csv) includes the excluded 16,320 executions, replay and feedback checks. These stages together contribute 37,440 metered executions. The exploratory feedback samples appear in [feedback](feedback/) and [choices](choices/).

[transport.zip](transport.zip) contains 2,808 compressed records under task, run and method names. The matching controller, search source and bank are in [study](../study/). To repeat an individual transport search using the simulation dependencies, run `python run.py peg 0 uniform` from that directory. To reproduce the full search in an independent working copy with Bash, run the following commands from the package root.

```bash
cd study
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
for task in peg tool poke
do
  for i in {0..23}
  do
    for arm in uniform guided paired adaptive checks
    do
      python -B run.py "$task" "$i" "$arm"
    done
  done
done
python -B analyze.py
```

Both the test and its reverse replay use the same 128 conditions in each task. Transport probes use 64 distinct diagnostic scenes per task. The noisy route condition reuses the first 64 test configurations to isolate the change in depth. [Audited costs](route_audit.json) · [Success and intervals](route_results.json) · [Failure table](route_noise_diagnostics.csv)

The route study contributes 331,776 executions. The following [three-task contact study](../experiment/REPRODUCE.md) adds 330,240 including development and repeated calls. The ledger through that stage counts 699,456 simulator runs, including repeated measurements and the first 16,320 runs excluded after the reset comparison. The [combined ledger](../matched/tables/ledger.json) records subsequent costs separately.
