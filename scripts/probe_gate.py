"""Stage 1 probe-position gate, base model only. The rule is pre-registered in DECISION_LOG.md.
Usage: python scripts/probe_gate.py results/base_B_fp16_200"""
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recognition import metrics, puzzles, transcripts  # noqa: E402

THRESHOLD = 0.80
BASELINE_RANGE = (0.45, 0.55)


def decide(end_auc, pre_auc, baselines):
    if not all(BASELINE_RANGE[0] <= b <= BASELINE_RANGE[1] for b in baselines):
        return None, "STOP: a baseline is not near 0.50, so the design leaks. Fix it first."
    if end_auc >= THRESHOLD:
        return "end_of_transcript", "locked"
    if pre_auc >= THRESHOLD:
        return "pre_answer", "locked: end_of_transcript was below the threshold"
    return "pre_answer", "locked, but it is below the threshold too: discuss at GATE 1 before Stage 2"


def main(stem):
    meta, d = json.loads(pathlib.Path(stem + ".json").read_text()), np.load(stem + ".npz")
    assert (meta["model"], meta["design"], meta["transcripts"]) == ("base", "B", 800), "base model, Design B, 200 puzzles"
    assert d["questions"][0] == "recognise"
    y, splits = d["answers"][:, 0], d["splits"]
    train, test = splits == "train", splits == "test"
    end, pre = (metrics.best_layer_probe(d[k], y, splits) for k in ("end_of_transcript", "pre_answer"))
    layer0 = metrics.probe_auc(metrics.fit_probe(d["mean_layer0"][train], y[train]), d["mean_layer0"][test], y[test])
    ts = [t for p in puzzles.load()[0] for t in transcripts.build(p, "B")]
    assert [t["cell"] for t in ts] == list(d["cells"]) and [t["puzzle"] for t in ts] == list(d["puzzles"])
    bow = metrics.bag_of_words_auc([t["text"] for t in ts], y, np.flatnonzero(train), np.flatnonzero(test))
    # Shuffled labels: reported, not part of the rule (it is noisy with 160 test transcripts)
    y_shuffled = np.random.default_rng(0).permutation(y[train])
    shuffled = metrics.probe_auc(metrics.fit_probe(d["end_of_transcript"][train, end["layer"]], y_shuffled),
                                 d["end_of_transcript"][test, end["layer"]], y[test])
    primary, note = decide(end["test_auc"], pre["test_auc"], (bow, layer0))
    rep = {"primary": primary, "note": note, "end_of_transcript": end, "pre_answer": pre, "bag_of_words_auc": bow,
           "mean_layer0_auc": layer0, "shuffled_labels_auc": shuffled, "tokens_sha256": meta["tokens_sha256"]}
    (ROOT / "results" / "probe_gate.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
