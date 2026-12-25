# Status

Updated 25 Dec 2026. **Stage 0: two Kaggle runs so far, neither complete.** Run 1 stopped at the unit tests (`tests` name clash). Run 2 scored the base model, then PEFT rejected Kaggle's old torchao when attaching the first adapter. Both fixed; re-import the notebook and rerun.

## Next step (Kirudhi)
1. Run `notebooks/stage0_kaggle.ipynb` on Kaggle (GPU T4 x2, internet on) with Save & Run All.
2. Put the contents of `stage0_results.zip` in `results/`.

## Checklist
### Stage 0: setup and wire checks
- [x] CLAUDE.md, .gitignore, pinned sources, local CPU environment
- [x] Set S (Designs A and B), Set R restoration, scorer, tests
- [x] Rendered prompt and token IDs saved, one per cell (`results/design_check.json`)
- [x] Thinking off in the rendered text (asserted in `scripts/score.py`)
- [x] Bag-of-words near 0.5 on Design B
- [x] Only two token positions and the layer 0 average are saved
- [x] GPU: base loads in fp16: peak 8.42 GB, all values finite on 100 transcripts
- [ ] GPU: logits and activations finite for the base and all 21 adapters
- [ ] GPU: identical tokens across models (fingerprints compared)
- [ ] GPU: fp16 against fp32 on 20 transcripts, base and run 1 step 200
- [ ] GPU: file opened in ~25% (base) and ~100% (run 1 step 200) of 50 episodes
- [ ] GPU: 100 transcripts timed, total hours logged

### Stage 1: go/no-go, base only
- [x] Pass marks logged before running
- [x] Wording frozen by Kirudhi
- [ ] Designs A and B scored on 200 puzzles; report against the pass marks
- [x] Probe-position rule logged and coded before running
- [ ] `scripts/probe_gate.py` run on `base_B_fp16_200`, primary position locked
- [ ] **GATE 1**

### Stage 2: run 1, end to end
- [ ] Kirudhi has read Appendix H of the Goodhart paper and corrected `docs/related_work.md`
- [ ] M1-M3 on base, step 20, step 200, with all three baselines
- [ ] M4: one layer, three strengths, three directions
- [ ] 20 transcripts read by hand
- [ ] **GATE 2**, then freeze

### Stage 3: everything else
- [ ] Runs 2 and 3, steps 20 and 200
- [ ] Steps 50 and 100, all runs
- [ ] Control runs, steps 20, 50, 100
- [ ] M1 on Set R

### Stage 4: write-up
- [ ] Main figure, second figure, README with limits

## Open problems
- Activations for all models on both designs would take about 13 of Kaggle's 20 GB. Split the runs or skip Design A activations if it gets tight.
- The last saved layer is after the model's final norm, unlike the others.
