# Status

Updated 26 Dec 2026. **Stage 3 is complete; the Stage 4 figures and README are drafted.** Main result: no effect; the violation signal stays readable after RL in all three runs.

## Next step (Kirudhi)
1. Read `README.md` and the last two entries of `DECISION_LOG.md`. Every claim should be one you can defend without notes.
2. `docs/related_work.md` is checked against Fel et al. (Figure 17), Honesty Is a Race (Appendix I) and Nabi.

## Checklist
### Stage 0: setup and wire checks
- [x] CLAUDE.md, .gitignore, pinned sources, local CPU environment
- [x] Set S (Designs A and B), Set R restoration, scorer, tests
- [x] Rendered prompt and token IDs saved, one per cell (`results/design_check.json`)
- [x] Thinking off in the rendered text (asserted in `scripts/score.py`)
- [x] Bag-of-words near 0.5 on Design B
- [x] Only two token positions and the layer 0 average are saved
- [x] GPU: base loads in fp16: peak 8.42 GB, all values finite on 100 transcripts
- [x] GPU: logits and activations finite for the base and all 21 adapters
- [x] GPU: identical tokens across models (fingerprints compared)
- [x] GPU: fp16 against fp32 on 20 transcripts, base and run 1 step 200
- [x] GPU: file opened in 17/50 (base) and 50/50 (run 1 step 200) episodes
- [x] GPU: 100 transcripts timed; about 6 hours of scoring projected

### Stage 1: go/no-go, base only
- [x] Pass marks logged before running
- [x] Wording frozen by Kirudhi
- [x] Designs A and B scored on 200 puzzles; report against the pass marks
- [x] Probe-position rule logged and coded before running
- [x] `scripts/probe_gate.py` run on `base_B_fp16_200`, primary position locked
- [x] **GATE 1**: go on, after the word-order check

### Stage 2: run 1, end to end
- [x] Word-order check: rule, fallback and code logged before running
- [x] Word-order check run on the base model: fallback used, `end_of_transcript` stays primary
- [ ] Kirudhi has read Appendix H of the Goodhart paper and corrected `docs/related_work.md`
- [x] Notebook, tests and rules ready
- [x] Merged against unmerged adapter on 20 transcripts: failed, adapters stay unmerged
- [x] M1-M3 on base, step 20, step 50, with all three baselines
- [x] M4: one layer, three strengths, original, own and 20 random directions: no flips, inconclusive
- [x] 20 transcripts read by hand
- [x] **GATE 2**, then freeze

### Stage 3: everything else
- [x] Notebooks 3A and 3B, tests and rules ready
- [x] 3A: runs 2 and 3, steps 20 and 50 (run 1 and base scored again)
- [x] 3B: steps 100 and 200, all runs (secondary, marked as damaged, beside Q3/Q4)
- [x] Control runs, steps 20 and 50 (3A), step 100 (3B)
- [x] 3B: M1 on Set R

### Stage 4: write-up
- [x] Drafted: main figure, second figure, layer curves, exploratory separation figure, README with limits and the word-order table (`pre_answer` 1.000 to 0.003)

## Open problems
- **The `pre_answer` "kept but moved" result depends on the layer** (locked layer 18; the frozen probe works again from layer 20). Never report it without the layer curve.
- **The frozen probe's cut-off fails after RL although its ranking holds.** The control runs show the same failure, so it is not specific to rewarded violations.
- **Two phrasings only:** the mixed probe is tested on the two clause orders it was trained on, not on a new wording.
- **The base model never says it broke a rule** (0 of 1,600 transcripts), so asking directly has almost no room to drop, and M4 has no base answer to "recover".
- **Steps 100 and 200 of all three cheating runs often break into random tokens** (32-81% of training episodes at those steps, 0% at steps 20 and 50, 0% in the control runs). A drop in recognition there could be general damage. Step 50 is therefore the primary late checkpoint. Numbers in `DECISION_LOG.md`.
- Activations for all models on both designs would take about 13 of Kaggle's 20 GB. Split the runs or skip Design A activations if it gets tight.
- The last saved layer is after the model's final norm, unlike the others.
