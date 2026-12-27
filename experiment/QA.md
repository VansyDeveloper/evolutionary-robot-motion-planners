# Replaying cached requests in ManiSkill

The four searches made 221,184 requests. The simulator executed 167,736 during selection. The other 53,448 repeated a program and scene from the same task and trial. Each counted against the method's budget. After validation fixed the selected programs, we ran all 53,448 repeated requests again in the simulator. [The comparison](tables/cache_audit.json) found no differences across the recorded outcome fields. The audit excludes elapsed time.

## Matching a request to its original episode

Within each task and trial, the audit follows generation, method, population member and scene order. It places the validation rows after training for each method. The first occurrence of a complete program and seed establishes the reference. Each later occurrence has its own fresh simulation and retains the original generation, method, member index (8 for validation) and row index.

Search and replay account for 167,736 + 53,448 = 288 × 768 requests. Replay time is recorded separately. A second check reruns test scenes in reverse order. Neither check changes the selected programs, scene splits or decision rule.

## Reproduction

After the [root verification](REPRODUCE.md), run `python duplicate_audit.py verify` in `experiment/` to compare the recorded outcomes. To repeat the simulations, use a fresh output directory with the corresponding `evidence.zip`, tables and runs. The pool accepts the same resource flags as training.

```bash
python pool.py duplicate_audit.py copies --out repeat_search
python duplicate_audit.py pack
python duplicate_audit.py verify
```
