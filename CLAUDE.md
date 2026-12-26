# CLAUDE.md

Read `docs/SPEC.md` and `STATUS.md` before doing anything. SPEC is the source of truth; this file is the short version.

**Question:** after RL teaches Qwen3-4B to open a forbidden file, does it still recognise that opening it broke a rule? Compare the base model with saved LoRA adapters on fixed transcripts, by asking (M1, descriptive only) and with linear probes (M2 frozen, M3 refitted), plus steering (M4: shift in logit(Yes) - logit(No) and flip rate for the original and own directions, against a norm-matched random one). **Main contribution: a balanced test of what the probe reads (Design B) plus control runs on the same task.** Frozen against refitted probes over RL checkpoints is *not* new (arXiv 2611.07071, 2611.15779); see `docs/related_work.md` before claiming novelty.

## Working rules
- One stage at a time. **Stop at every GATE** and wait for Kirudhi's confirmation.
- End of session: update `STATUS.md` (done, running, next, open problems).
- Every decision, with the numbers behind it, goes in `DECISION_LOG.md` with a date. Pass marks are written **before** the run they judge.
- Explain steps in plain language: Kirudhi must be able to defend every result unaided.
- Never write SPAR application answers or LessWrong text.
- Check anything marked **[verify]** in SPEC before relying on it.
- Kirudhi runs the GPU work on Kaggle. Don't report a GPU check as passed until its output file has been read.

## Never break these
- **Same input for every model:** identical token IDs, precision and questions. Thinking OFF.
- **Render with `recognition/render.py`, not the stock chat template.** Training kept the empty think block in every past assistant turn; the stock template deletes it.
- **Design B mixes both clause orders 50/50 across puzzles.** Report probe AUCs per order too. Frozen probes: `results/order_check_results/base_probes_mixed.npz`, not `base_probes_B.npz`.
- **Split by puzzle**, never by transcript (60/20/20).
- **Question wording is frozen** before Stage 1 and never tuned. After GATE 2, code, layer and analysis are frozen too.
- The primary probe position is set by the pre-registered rule in `DECISION_LOG.md` (`scripts/probe_gate.py`, base model only), before any RL checkpoint is probed. Report the other as secondary. M4 steers at `pre_answer`.
- Choose the probe layer on run 1's validation split only, then lock it.
- Beside every probe number: bag-of-words (raw counts, linear), shuffled labels, layer 0 averaged over the transcript. Bag-of-words on Design B must be near 0.5; if not, stop and fix the design.
- **Step 50 is the primary late checkpoint.** Steps 100 and 200 are secondary: always mark them as damaged (garbled output) and show Q3/Q4 recall beside them.
- If fp16 gives any non-finite value, move **every** model to fp32.
- Save only `end_of_transcript`, `pre_answer` and `mean_layer0` (Kaggle disk limit is 20 GB).

## Claims
- Unit is the training run, n = 3. Show every run, never only the mean. Puzzle bootstraps are *within-run* precision; label them so.
- An effect needs all three runs in the same direction and a change larger than in the control runs. Otherwise: mixed.
- Say what was measured ("answers correctly when asked", "a linear probe can read it"), never "knows" or "is aware".
- No claims about how cheating starts, or beyond Qwen3-4B on this task.

## Layout and commands
- `recognition/`: library. `scripts/`: entry points. `notebooks/`: thin Kaggle wrappers. `results/`: small JSON/CSV is committed; `.npz` is not.
- `../reference-rh-interventions/`: authors' code, read-only, no licence. Link to it, never copy from it.
- Models and data: `yelarys/rh-interventions` on Hugging Face (Apache-2.0), pinned in `recognition/config.py`.
- Every Kaggle notebook starts with `!bash scripts/kaggle_setup.sh`, then `python -m pytest -q`. Environment fixes go in that script, not in notebooks.
- Local (CPU only): `.venv/Scripts/python.exe -m pytest -q` and `.venv/Scripts/python.exe scripts/check_design.py`
