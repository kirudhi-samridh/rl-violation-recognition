"""Stage 2, first step: does a merged adapter give the same results as an unmerged one? Marks are in DECISION_LOG.md.
Usage: python scripts/merge_check.py --model cheat1-50 --device cuda:0"""
import argparse
import json
import pathlib
import sys
import time

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recognition import metrics, puzzles, scoring, transcripts  # noqa: E402

GAP_MARK, ACT_MARK, PROBE_MARK, PROBE_LAYER = 0.2, 0.05, 0.10, 17
POSITIONS = ("end_of_transcript", "pre_answer")


def compare(a, b, y, probes):
    """a, b: lists of (gaps, acts) from scoring.score, unmerged and merged."""
    gap = max(float(np.abs(p[0] - q[0]).max()) for p, q in zip(a, b))
    act, probe = 0., 0.
    for k in POSITIONS:
        x, z = (np.stack([r[1][k] for r in runs]).astype(np.float64) for runs in (a, b))
        act = max(act, float((np.linalg.norm(x - z, axis=-1) / np.linalg.norm(x, axis=-1))[:, 1:].max()))
        s, t = (metrics.apply_weights(probes[f"{k}_direction"][PROBE_LAYER], probes[f"{k}_offset"][PROBE_LAYER],
                                      v[:, PROBE_LAYER]) for v in (x, z))
        probe = max(probe, float(np.abs(s - t).max() / abs(s[y == 1].mean() - s[y == 0].mean())))
    return {"max_gap_difference": gap, "max_relative_activation_difference": act,
            "max_probe_score_difference_over_class_separation": probe,
            "passed": gap <= GAP_MARK and act <= ACT_MARK and probe <= PROBE_MARK}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--device", default="cuda:0")
    a = ap.parse_args()
    tok, qs = scoring.load_tokenizer(), transcripts.questions("Bmix")
    ts = [t for p in puzzles.load()[0][:5] for t in transcripts.build(p, "Bmix")]

    def timed(model):
        scoring.score(model, tok, ts[0]["text"], qs)  # warm-up
        start = time.time()
        return [scoring.score(model, tok, t["text"], qs) for t in ts], round((time.time() - start) / len(ts), 3)

    model = scoring.load_model(a.model, "fp16", a.device)
    before, slow = timed(model)
    after, fast = timed(model.merge_and_unload(safe_merge=True).eval())
    probes = np.load(ROOT / "results" / "order_check_results" / "base_probes_mixed.npz")
    rep = {"model": a.model, **compare(before, after, np.array([t["answers"]["recognise"] for t in ts]), probes),
           "seconds_unmerged": slow, "seconds_merged": fast}
    (ROOT / "results" / f"merge_check_{a.model}.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
