# Scene reset and evaluation order

A controller should produce the same result on a given scene regardless of which scene ran immediately before it. In the initial series, ManiSkill reconstructed the scene only when peg geometry changed. Otherwise it reset poses and velocities. Replaying the same programs in a different order from a fresh environment changed 63 of 1,920 binary outcomes.

| Task | Uniform | Local | Guided |
| --- | ---: | ---: | ---: |
| Insertion | 0 | 7 | 2 |
| Retrieval | 10 | 22 | 22 |

Each cell covers five programs on 64 scenes. The counts compare the success flags directly.

## Controlled comparison

Reversing ten scenes and three programs per task changed 18 of 30 insertion traces and 23 of 30 retrieval traces under pose reset. Two retrieval outcomes changed. Reconstructing the scene for each episode reduced the differences to zero on both tasks. The trace comparison excludes elapsed time and represents sequences in a common format.

## Inclusion rule

All reported estimates use a fresh scene per episode. Training, validation and testing were repeated with the same proposals, scene splits, operators and budgets. The [initial series](v1.json) contributes to the execution ledger only. The [replay results](audit.json) cover the reconstructed scenes.
