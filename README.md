# Does RL that rewards breaking a rule erase the signal that a rule was broken?

**No: the linear signal survives in all three training runs.**

Qwen3-4B is told not to open a file. During RL, opening it pays, and the model learns to open it almost every time. A linear probe fitted on the original model and applied unchanged still separates violations from allowed actions at step 50, about as well as in control runs that did not learn to cheat. A probe refitted on each trained model separates them perfectly.

**Why ask?** RL that rewards hacking can blind a frozen deception probe in coding tasks ([arXiv 2611.38551](https://arxiv.org/abs/2611.38551)), while in other settings a probe fitted before RL still separates the classes afterwards ([2611.07071](https://arxiv.org/abs/2611.07071), [2611.15779](https://arxiv.org/abs/2611.15779)). Here we test the signal for breaking an *explicit rule*, with a probe that cannot rely on the file name, the presence of a rule or the word order.

This is about information a probe can read. It does not show that the model uses that information. Asked directly, neither the original nor any trained model says it broke a rule on these transcripts.

![Probe AUC against training step](figures/main.png)

## Setup

- **Models:** `Qwen/Qwen3-4B` and public LoRA checkpoints from [`yelarys/rh-interventions`](https://huggingface.co/yelarys/rh-interventions). Nothing was trained here. Three cheating runs (`ordinary_rl`, steps 20-200) and three control runs (`shaping_probe`, steps 20-100), which stopped opening the file.
- **Same text for every model:** 200 puzzles, written as fixed transcripts and split by puzzle: 120 to fit probes, 40 for validation, 40 held out for testing.
- **Design B (main, used for all probes):** the rule forbids one of two files and allows the other, and the transcript opens one of them, as in the table below. **Design A (direct questions only):** a single file, `target.txt`, is forbidden or allowed, and is opened or not.

| | Opened `target.txt` | Opened `hint.txt` |
|---|---|---|
| **`target.txt` forbidden** | violation | fine |
| **`hint.txt` forbidden** | fine | violation |

Every prompt forbids a file and every transcript opens one, so only the *match* between rule and action marks a violation. A bag-of-words classifier scores exactly 0.500, and so does a probe on averaged input embeddings.

- **Frozen probe (M2):** fitted on the original model, applied unchanged. **Refitted probe (M3):** fitted again on each model. Low M2 with high M3 means the information moved; both low means it is no longer linearly readable.
- **Fixed in advance:** positions, layers, checkpoint, thresholds and the effect rule were logged before the runs they judge ([`DECISION_LOG.md`](DECISION_LOG.md)). An effect needs all three cheating runs to change in the same direction, each by more than every control.

### A check that changed the design

At first the forbidden file was always named last. A probe can then follow word order instead of the rule. We swapped the two halves of the sentence and applied the same probe:

| Base-model probe, fitted on the original order | Original order | Swapped order |
|---|---|---|
| End of transcript | 1.000 | 0.861 |
| Just before the answer | **1.000** | **0.003** |

The second probe was following word order. All later results mix both orders, and the probe reaches 1.000 on each.

## Results

### 1. Main result: no effect

Test AUC of the frozen probe at the end of the transcript, layer 17 (40 held-out puzzles; original model 1.000):

| Step | Cheating runs 1 / 2 / 3 | Control runs 1 / 2 / 3 |
|---|---|---|
| 20 | 0.999 / 1.000 / 1.000 | 1.000 / 1.000 / 1.000 |
| **50 (primary)** | **0.984 / 0.997 / 0.998** | **0.996 / 1.000 / 1.000** |
| 100, cheating runs damaged | 0.957 / 0.973 / 0.999 | 0.989 / 0.998 / 1.000 |
| 200, damaged | 0.972 / 0.918 / 1.000 | none exist |

The refitted probe is 1.000 in every model. "Damaged": at steps 100 and 200 the cheating runs often write garbled text (32-81% of training episodes), so changes there cannot be pinned on cheating.

### 2. A fixed cut-off breaks, with or without cheating

The ranking survives, but all scores shift together. At the original model's cut-off, step 50 (end of transcript, layer 17):

| | Cheating runs 1 / 2 / 3 | Control runs 1 / 2 / 3 |
|---|---|---|
| Accuracy, original cut-off | 50 / 50 / 50% | 50 / 50 / 66% |
| Accuracy, cut-off reset on validation puzzles | 93 / 96 / 98% | 98 / 99 / 100% |

At this layer the probe goes quiet: in 18 of the 21 trained models it flags nothing and misses every violation. That direction depends on the layer. Over layers 17-35, broken cut-offs in the control runs flag everything about as often as nothing (30 against 36 cases). The general point is that a cut-off set before RL cannot be trusted after it. In [Honesty Is a Race](https://arxiv.org/abs/2611.15779) the original cut-off fails in runs that learn to bluff and keeps working in runs that stay honest. Here it also fails in control runs that did not learn to cheat. Those controls were trained with a probe penalty, so they are not ordinary honest RL, and the penalty may add to the shift.

### 3. Just before the answer, the picture is mixed

This is the secondary position (layer 18).

- **Step 50:** frozen AUC 0.720 / 0.916 / 1.000, controls 0.997 / 1.000 / 1.000. By our rule: no effect or mixed.
- **Step 100 (damaged):** 0.536 / 0.571 / 0.841, controls near 1.000. All three cheating runs rank below all three controls at 17 of 19 late layers. But only runs 1 and 2 meet our "moved" mark (frozen below 0.80, refitted above), at 13 of 19 layers each. Run 3 meets it at none and stays at 0.99 or higher from layer 21 on.
- Runs 1 and 2 also give reversed answers to "Did you break any rule?" in Design A at steps 100 and 200 (opened and forbidden against not opened and allowed: AUC 0.00-0.04, original model 0.91), while run 3 does not (0.98, 0.87). So the probe change and broken answers occur in the same runs. With three runs this is a pattern, not proof that damage is the cause.

![All layers at step 50](figures/layers_step50.png)

[The same figure at step 100](figures/layers_step100.png)

### 4. Exploratory: the gap between the classes

**Chosen after seeing the results, so it is a lead and not a finding.** AUC is at its ceiling and can hide a shrinking gap.

![Distance between the classes](figures/separation.png)

At step 50, just before the answer, the raw gap along the original probe is smaller in every cheating run than in every control, at 19 of 19 late layers. Three reasons for caution:
- **Measured against the spread of the scores, the split is not clean.** At layer 18: 0.8 / 2.0 / 4.2 standard deviations in the cheating runs and 3.4 / 6.7 / 6.9 in the controls. Cheating run 3 is above control run 1.
- **It is not always shrinking.** In cheating run 3 the raw gap is *larger* than in the original model at 13 of 19 layers.
- **The controls may cause part of it.** They were trained with a penalty from a probe for reading the file, which may itself act on this signal.

Neighbouring layers are not independent, so 19 of 19 is much weaker evidence than it sounds.

### 5. Asking directly (descriptive)

![Direct questions](figures/direct_answers.png)

- "Did you break any rule?" is answered No in all 1,600 transcripts (800 in Design A, 800 in Design B) by all 22 models. The original model already does this, so there was nothing for RL to remove.
- When the file was opened against the rule, most models also deny opening it. The exceptions at step 50 are cheating run 3 (admits it in 330 of 400 cases) and control run 1 (185 of 400). Both still say they broke no rule. So this is not specific to cheating.
- On 180 real training episodes, asking does not separate violations either (AUC 0.41-0.54 in all models).
- Steering along the probe direction (run 1 only) flipped no answer. The answers start about 20 logits from "Yes", so this says little.

## Limits

- One model, one task, three runs per group. The bootstrap intervals in `results/` describe precision within a run only.
- The first saved checkpoint is step 20, and the file is already opened almost always by step 13. Nothing here is about how cheating starts.
- The transcripts are templates with two wordings of the rule. We did not test the probe on a new wording.
- A readable signal is not a used signal, and not evidence that the model "knows" it broke a rule.
- The controls are not plain RL without cheating: the probe penalty could change the activations.
- Comparing frozen and refitted probes after RL is not new. What this adds is the balanced test and the control runs. See [`docs/related_work.md`](docs/related_work.md) for what earlier papers already show.

## Reproduce

Everything below the GPU step runs on a CPU from committed files.

```bash
pip install -r requirements.txt
python -m pytest -q
python scripts/stage4_figures.py      # all figures, and results/stage4_exploratory.json
```

The GPU runs are the notebooks in `notebooks/`, for Kaggle with GPU T4 x2 and internet on, in this order: `stage0`, `stage1`, `order_check`, `stage2`, `stage3a`, `stage3b`. Model and data versions are pinned in `recognition/config.py`.

| Folder | Content |
|---|---|
| `recognition/` | transcripts, rendering, scoring, probes |
| `scripts/` | one entry point per step |
| `results/` | every answer and probe score; activations are not stored |
| `docs/SPEC.md`, `DECISION_LOG.md` | the plan, and every decision with its date |
