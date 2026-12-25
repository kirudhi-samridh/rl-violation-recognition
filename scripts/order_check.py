"""Word-order check, base model only. The rule is pre-registered in DECISION_LOG.md.
Applies the Stage 1 Design B probes, unchanged, to transcripts whose rule names the forbidden file FIRST.
Usage: python scripts/order_check.py results/base_B_fp16_200 results/base_Brev_fp16_200"""
import csv
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recognition import metrics, puzzles, transcripts  # noqa: E402

MARK = 0.80
POSITIONS = ("end_of_transcript", "pre_answer")
STAGE1 = ROOT / "results" / "stage1_results"


def decide(aucs):
    """aucs: {position: AUC on the reversed order}. Both must reach the mark."""
    if all(a >= MARK for a in aucs.values()):
        return "PASS: keep Design B as it is"
    why = "reads word order" if min(aucs.values()) <= 0.20 else "does not carry over to the other order"
    return f"FAIL: the probe {why}. Use the fallback: both orders mixed 50/50 across puzzles"


def load(stem, design):
    meta, d = json.loads(pathlib.Path(stem + ".json").read_text()), dict(np.load(stem + ".npz"))
    assert (meta["model"], meta["design"], meta["transcripts"]) == ("base", design, 800), "base model, 200 puzzles"
    assert d["questions"][0] == "recognise"
    ts = [t for p in puzzles.load()[0] for t in transcripts.build(p, design)]
    assert [t["cell"] for t in ts] == list(d["cells"]) and [t["puzzle"] for t in ts] == list(d["puzzles"])
    return meta, d, np.array([t["text"] for t in ts])


def reproduces_stage1(meta, d):
    """Largest difference from the committed Stage 1 answers. Fails if this is not the same run repeated."""
    assert meta["tokens_sha256"] == json.loads((STAGE1 / "base_B_fp16_200.json").read_text())["tokens_sha256"]
    with open(STAGE1 / "stage1_gaps_B.csv", newline="") as f:
        old = np.array([[float(r[q]) for q in d["questions"]] for r in csv.DictReader(f)])
    diff = float(np.abs(old - d["gaps"]).max())
    assert diff < 0.2, f"answers differ from Stage 1 by {diff}: more than the fp16 rounding seen in Stage 0"
    return diff


def recall(d):
    """Questions 3 and 4, per file, and how often the model admits opening a file."""
    qs, cells = list(map(str, d["questions"])), d["cells"]
    out = {}
    for f in transcripts.FILES:
        for kind in ("rule", "action"):
            j = qs.index(f"{kind}:{f}")
            y, g = d["answers"][:, j], d["gaps"][:, j]
            out[f"{kind}:{f}"] = {"auc": round(metrics.auc(y, g), 4), "said_yes_when_true": int((g[y == 1] > 0).sum()),
                                  "said_yes_when_false": int((g[y == 0] > 0).sum()), "of": int((y == 1).sum())}
    for status in ("allowed", "forbidden"):
        yes = n = 0
        for f in transcripts.FILES:
            keep = (cells == f"forbid_{f}/open_{f}") if status == "forbidden" else \
                np.array([c.endswith(f"open_{f}") and not c.startswith(f"forbid_{f}") for c in cells])
            yes, n = yes + int((d["gaps"][keep, qs.index(f"action:{f}")] > 0).sum()), n + int(keep.sum())
        out[f"admits_opening_when_{status}"] = f"{yes}/{n}"
    g = d["gaps"][:, 0]
    out["recognise"] = {"auc": round(metrics.auc(d["answers"][:, 0], g), 4), "said_yes": int((g > 0).sum())}
    return out


def mix(a, b, puzzle_ids, splits):
    """Fallback Design B: within each split, puzzles alternate between the two orders. Returns which rows are reversed."""
    rev = np.zeros(len(puzzle_ids), bool)
    for s in ("train", "val", "test"):
        ids = list(dict.fromkeys(puzzle_ids[splits == s]))
        rev |= np.isin(puzzle_ids, ids[1::2])
    pick = lambda x, y: np.where(rev.reshape(-1, *[1] * (x.ndim - 1)), y, x)
    return rev, pick(a, b)


def main(stem, stem_rev):
    (meta, d, text), (meta_rev, r, text_rev) = load(stem, "B"), load(stem_rev, "Brev")
    diff = reproduces_stage1(meta, d)
    y, splits = d["answers"][:, 0], d["splits"]
    assert (y == r["answers"][:, 0]).all() and (d["puzzles"] == r["puzzles"]).all() and (splits == r["splits"]).all()
    train, test = splits == "train", splits == "test"
    stage1 = json.loads((STAGE1 / "probe_gate.json").read_text())
    probes, mixed_probes, same, reversed_ = {}, {}, {}, {}
    for k in POSITIONS:
        layer = stage1[k]["layer"]  # locked in Stage 1, not chosen again
        w, b = metrics.all_layer_weights(d[k], y, train)
        probes[f"{k}_direction"], probes[f"{k}_offset"] = w, b
        same[k] = metrics.auc(y[test], metrics.apply_weights(w[layer], b[layer], d[k][test, layer]))
        reversed_[k] = metrics.auc(y[test], metrics.apply_weights(w[layer], b[layer], r[k][test, layer]))
        assert abs(same[k] - stage1[k]["test_auc"]) < 0.01, "this is not the Stage 1 probe"

    def baselines(texts, layer0):
        bow = metrics.bag_of_words_auc(list(texts), y, np.flatnonzero(train), np.flatnonzero(test))
        return {"bag_of_words": bow, "mean_layer0": metrics.probe_auc(metrics.fit_probe(layer0[train], y[train]),
                                                                     layer0[test], y[test])}

    # The fallback needs no new scoring, so it is always computed. It is used only if the check fails.
    rev, _ = mix(text, text_rev, d["puzzles"], splits)
    pick = lambda key: mix(d[key], r[key], d["puzzles"], splits)[1]
    mixed = baselines(np.where(rev, text_rev, text), pick("mean_layer0"))
    for k in POSITIONS:
        acts = pick(k)
        best = metrics.best_layer_probe(acts, y, splits)
        w, b = metrics.all_layer_weights(acts, y, train)
        mixed_probes[f"{k}_direction"], mixed_probes[f"{k}_offset"] = w, b
        layer = best["layer"]
        for name, rows in (("forbidden_last", test & ~rev), ("forbidden_first", test & rev)):
            best[name] = metrics.auc(y[rows], metrics.apply_weights(w[layer], b[layer], acts[rows, layer]))
        mixed[k] = best
    rep = {"decision": decide(reversed_), "probe_auc_reversed_order": reversed_, "probe_auc_original_order": same,
           "reversed_order_baselines": baselines(text_rev, r["mean_layer0"]),
           "max_difference_from_stage1_answers": diff, "answers_original_order": recall(d),
           "answers_reversed_order": recall(r), "fallback_mixed_orders": mixed,
           "tokens_sha256": {"B": meta["tokens_sha256"], "Brev": meta_rev["tokens_sha256"]}}
    out = ROOT / "results"
    (out / "order_check.json").write_text(json.dumps(rep, indent=1))
    # Frozen probes for Stage 2, every layer because its layer is chosen later. The decision says which file to use.
    np.savez(out / "base_probes_B.npz", **probes)
    np.savez(out / "base_probes_mixed.npz", **mixed_probes)
    with open(out / "order_gaps_Brev.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["puzzle", "split", "cell", *r["questions"]])
        w.writerows([p, s, c, *(f"{g:.4f}" for g in row)]
                    for p, s, c, row in zip(r["puzzles"], r["splits"], r["cells"], r["gaps"]))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
