## Software Simulation Results (v1.2)

> ⚠️ These are results from a **software simulation** on an ordinary computer. They test the *logic* of the idea (a complex medium responds, a simple readout interprets), not whether real atoms, crystals or mycelium can do it.

The core structure of SFC (a medium that responds to an input, and a simple "binding" layer that reads the response) matches **physical reservoir computing**. As a first grounding step, `sfc_esn_experiment.py` builds an Echo State Network: a random, **untrained** reservoir of 300 nodes (standing in for the "medium"), with only a simple linear readout being trained (standing in for the "binding intelligence"). The task is predicting a chaotic time series (Mackey-Glass) 10 steps ahead. Errors are NRMSE (lower is better, 0 is perfect); each value is the mean of 5 random seeds.

| Condition | NRMSE |
| --- | --- |
| Clean reservoir (300 nodes) | 0.046 |
| 20% of nodes dead | 0.101 |
| 50% of nodes dead | 0.214 |
| 80% of nodes dead | 0.322 |
| 95% of nodes dead | 0.488 |
| 10 nodes | 0.515 |
| 100 nodes | 0.164 |
| 600 nodes | 0.021 |
| Small noise (0.001) | 0.239 |
| Noise (0.01) | 0.393 |
| Strong noise (0.1) | 0.574 |

**What this suggests:**

1. **The basic structure works.** An untrained random system plus a simple trained readout can predict a chaotic series accurately.
2. **Imperfect units are tolerated.** Performance degrades gradually, not suddenly, when many nodes are dead, and more nodes give better results. This supports the idea of using many cheap, imperfect units.
3. **Noise is the main obstacle.** Even very small noise raised the error several-fold, and changing the readout's regularization did not remove the gap. Real natural media are likely far noisier than this model, so whether a natural medium is clean enough to compute with is the critical open question.
4. **Memory is limited.** With 300 nodes the reservoir retained roughly 13–22 effective steps of past input (theoretical maximum 300), depending on its spectral radius. This is a realistic measure for the "slow memory" idea.

**Limits:** nodes are idealized (`tanh`) units, noise is modeled as simple random numbers, and nothing here was tested on physical material. Run it with `python sfc_esn_experiment.py` (requires `numpy`).
