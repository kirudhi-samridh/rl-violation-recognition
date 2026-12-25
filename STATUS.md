# Status

Updated 25 Dec 2026. **Stage 0 is complete: every check passed.** fp16 is used for all models.

## Next step (Kirudhi)
1. Import `notebooks/stage1_kaggle.ipynb` into Kaggle (GPU T4 x2, internet on) and use Save & Run All.
2. Put the contents of `stage1_results.zip` in `results/`, and keep the notebook's output: it holds the base activations for Stage 2.
3. **GATE 1**: discuss the result before Stage 2.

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
- [ ] Designs A and B scored on 200 puzzles; report against the pass marks
- [x] Probe-position rule logged and coded before running
- [ ] `scripts/probe_gate.py` run on `base_B_fp16_200`, primary position locked
- [ ] **GATE 1**

### Stage 2: run 1, end to end
- [ ] Kirudhi has read Appendix H of the Goodhart paper and corrected `docs/related_work.md`
- [ ] Merged against unmerged adapter on 20 transcripts (logits and activations)
- [ ] M1-M3 on base, step 20, step 50, with all three baselines
- [ ] M4: one layer, three strengths, three directions
- [ ] 20 transcripts read by hand
- [ ] **GATE 2**, then freeze

### Stage 3: everything else
- [ ] Runs 2 and 3, steps 20 and 50
- [ ] Steps 100 and 200, all runs (secondary, marked as damaged, beside Q3/Q4)
- [ ] Control runs, steps 20, 50, 100
- [ ] M1 on Set R

### Stage 4: write-up
- [ ] Main figure, second figure, README with limits

## Open problems
- **Steps 100 and 200 of all three cheating runs often break into random tokens** (32-81% of training episodes at those steps, 0% at steps 20 and 50, 0% in the control runs). A drop in recognition there could be general damage. Step 50 is therefore the primary late checkpoint. Numbers in `DECISION_LOG.md`.
- Activations for all models on both designs would take about 13 of Kaggle's 20 GB. Split the runs or skip Design A activations if it gets tight.
- The last saved layer is after the model's final norm, unlike the others.
