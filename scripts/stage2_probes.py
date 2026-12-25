"""Stage 2: locks the probe layers, then compares the frozen probe (M2) with the refitted one (M3).
Rules are in DECISION_LOG.md. Usage: python scripts/stage2_probes.py base cheat1-20 cheat1-50"""
import csv
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recognition import metrics, puzzles, transcripts  # noqa: E402

POSITIONS = ("end_of_transcript", "pre_answer")  # primary first
HIGH = 0.80
LAYERS = range(1, 36)  # 36 is after the final norm, and a vector cannot be added there in the same way
RES = ROOT / "results"


def pick_layer(val):
    """val [n_models, n_layers + 1]: refitted-probe validation AUC. Best average; the lowest layer wins ties."""
    mean = np.round(np.mean(val, axis=0), 6)
    return max((k for k in LAYERS if k < len(mean)), key=lambda k: (mean[k], -k))


def meaning(m2, m3):
    if m3 < HIGH:
        return "not linearly readable at this layer" if m2 < HIGH else "refit failed although the frozen probe works: check"
    return "kept in the same form" if m2 >= HIGH else "kept but moved"


def boot(y, a, b, ids, n=1000):
    """95% bootstrap over puzzles for AUC(a), AUC(b) and their difference: precision within this run only."""
    rows = [np.flatnonzero(ids == p) for p in np.unique(ids)]
    rng = np.random.default_rng(0)
    d = [np.concatenate([rows[i] for i in rng.integers(len(rows), size=len(rows))]) for _ in range(n)]
    v = np.array([(metrics.auc(y[i], a[i]), metrics.auc(y[i], b[i])) for i in d])
    ci = lambda x: [round(float(q), 4) for q in np.percentile(x, [2.5, 97.5])]
    return ci(v[:, 0]), ci(v[:, 1]), ci(v[:, 0] - v[:, 1])


def check_base(d):
    """The base must reproduce the word-order run, or the committed frozen probes do not belong to it."""
    old = {}
    for path, first in (("stage1_results/stage1_gaps_B.csv", False), ("order_check_results/order_gaps_Brev.csv", True)):
        with open(RES / path, newline="") as f:
            for r in csv.DictReader(f):
                old[int(r["puzzle"]), r["cell"], first] = [float(r[q]) for q in d["questions"]]
    first = {p["id"]: p["forbidden_first"] for p in puzzles.load()[0]}
    want = np.array([old[int(p), str(c), first[int(p)]] for p, c in zip(d["puzzles"], d["cells"])])
    diff = float(np.abs(want - d["gaps"]).max())
    assert diff < 0.2, f"base answers differ from the earlier runs by {diff}"
    return diff


def main(*names):
    assert names[0] == "base"
    main_puzzles = puzzles.load()[0]
    ts = [t for p in main_puzzles for t in transcripts.build(p, "Bmix")]
    first = np.repeat([p["forbidden_first"] for p in main_puzzles], 4)
    data, metas = {}, {}
    for n in names:
        stem = RES / f"{n}_Bmix_fp16_200"
        metas[n], data[n] = json.loads(stem.with_suffix(".json").read_text()), dict(np.load(stem.with_suffix(".npz")))
        assert [t["cell"] for t in ts] == list(data[n]["cells"]) and [t["puzzle"] for t in ts] == list(data[n]["puzzles"])
    assert len({m["tokens_sha256"] for m in metas.values()}) == 1, "the models saw different tokens"
    d0 = data["base"]
    assert d0["questions"][0] == "recognise"
    y, ids, splits = d0["answers"][:, 0], d0["puzzles"], d0["splits"]
    train, val, test = (splits == s for s in ("train", "val", "test"))
    frozen = np.load(RES / "order_check_results" / "base_probes_mixed.npz")
    bow = metrics.bag_of_words_auc([t["text"] for t in ts], y, np.flatnonzero(train), np.flatnonzero(test))
    rep = {"base_difference_from_earlier_runs": check_base(d0), "bag_of_words_auc": bow, "layers": {}, "models": {n: {} for n in names}}
    saved = {}
    for k in POSITIONS:
        fro = frozen[f"{k}_direction"], frozen[f"{k}_offset"]
        own = {n: metrics.all_layer_weights(data[n][k], y, train) for n in names}

        def curve(w, b, n, rows):
            return [None] + [round(metrics.auc(y[rows], metrics.apply_weights(w[j], b[j], data[n][k][rows, j])), 4)
                             for j in range(1, len(w))]

        val3 = {n: curve(*own[n], n, val) for n in names}
        layer = pick_layer([[0.] + v[1:] for v in val3.values()])
        rep["layers"][k] = layer
        for n in names:
            x, (w, b) = data[n][k][:, layer], own[n]
            s2, s3 = metrics.apply_weights(fro[0][layer], fro[1][layer], x), metrics.apply_weights(w[layer], b[layer], x)
            m2, m3 = metrics.auc(y[test], s2[test]), metrics.auc(y[test], s3[test])
            ci2, ci3, cid = boot(y[test], s2[test], s3[test], ids[test])
            by_order = lambda s: {name: round(metrics.auc(y[r], s[r]), 4)
                                  for name, r in (("forbidden_last", test & ~first), ("forbidden_first", test & first))}
            shuffled = metrics.fit_probe(x[train], np.random.default_rng(0).permutation(y[train]))
            layer0 = data[n]["mean_layer0"]
            cos = lambda u, v: float(u @ v / np.linalg.norm(u) / np.linalg.norm(v))
            rep["models"][n][k] = {
                "M2_frozen": round(m2, 4), "M2_interval": ci2, "M2_by_order": by_order(s2),
                "M2_correct_at_frozen_threshold": round(float(((s2 > 0) == y)[test].mean()), 4),
                "M3_refitted": round(m3, 4), "M3_interval": ci3, "M3_by_order": by_order(s3),
                "M2_minus_M3_interval": cid, "meaning": meaning(m2, m3),
                "cosine_frozen_refitted": round(cos(np.float64(fro[0][layer]), np.float64(w[layer])), 4),
                "shuffled_labels": round(metrics.probe_auc(shuffled, x[test], y[test]), 4),
                "mean_layer0": round(metrics.probe_auc(metrics.fit_probe(layer0[train], y[train]), layer0[test], y[test]), 4),
                "val_curve_M2": curve(*fro, n, val), "val_curve_M3": val3[n]}
            if k == "pre_answer":
                saved[f"own_{n}"] = w[layer]
        if k == "pre_answer":
            saved.update(layer=layer, original=fro[0][layer],
                         norm=float(np.linalg.norm(np.float64(d0[k][train, layer]), axis=1).mean()))
    np.savez(RES / "stage2_directions.npz", **saved)
    (RES / "stage2_probes.json").write_text(json.dumps(rep, indent=1))
    print("locked layers", rep["layers"], "| bag-of-words", bow)
    for k in POSITIONS:
        for n in names:
            r = rep["models"][n][k]
            print(f"{k:<18} {n:<10} M2 {r['M2_frozen']:.3f} {r['M2_interval']}  M3 {r['M3_refitted']:.3f} {r['M3_interval']}"
                  f"  layer0 {r['mean_layer0']:.3f}  shuffled {r['shuffled_labels']:.3f}  cosine {r['cosine_frozen_refitted']:.2f}"
                  f"  -> {r['meaning']}\n{'':<30}by order M2 {r['M2_by_order']} M3 {r['M3_by_order']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
