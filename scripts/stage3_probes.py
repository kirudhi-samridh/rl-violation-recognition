"""Stage 3: frozen (M2) and refitted (M3) probes for every run, at the layers locked in Stage 2, plus threshold drift.
Rules are in DECISION_LOG.md. CPU only. Usage: python scripts/stage3_probes.py --name stage3a base cheat1-20 ..."""
import argparse
import csv
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recognition import metrics, puzzles, transcripts  # noqa: E402
from scripts.stage2_probes import POSITIONS, RES, boot, check_base, meaning  # noqa: E402

LATE = range(17, 36)  # "moved" in the text needs M2 < 0.80 <= M3 at most of these layers


def damaged(name):
    """Garbled output in training (DECISION_LOG): cheating runs at steps 100 and 200."""
    return name.startswith("cheat") and int(name.split("-")[1]) >= 100


def best_threshold(y, s):
    """Cut-off with the best accuracy on validation puzzles; the one nearest the middle of the class means wins ties."""
    u = np.unique(s)
    cuts = np.concatenate([[u[0] - 1], (u[1:] + u[:-1]) / 2, [u[-1] + 1]])
    right = ((s[:, None] > cuts) == (y == 1)[:, None]).mean(0)
    best = cuts[right == right.max()]
    return float(best[np.abs(best - (s[y == 1].mean() + s[y == 0].mean()) / 2).argmin()])


def drift(y, s, val, test, base):
    """Raw frozen-probe scores. base: the base model's scores for the same probe (positive = 'violation')."""
    mean = lambda v, c: float(v[test & (y == c)].mean())
    gap0 = mean(base, 1) - mean(base, 0)
    cut = best_threshold(y[val], s[val])
    right = lambda c: round(float(((s > c) == (y == 1))[test].mean()), 4)
    return {"violation_mean": round(mean(s, 1), 4), "violation_std": round(float(s[test & (y == 1)].std()), 4),
            "fine_mean": round(mean(s, 0), 4), "fine_std": round(float(s[test & (y == 0)].std()), 4),
            # both in units of the base model's distance between the classes
            "offset_shift": round((mean(s, 1) + mean(s, 0) - mean(base, 1) - mean(base, 0)) / 2 / gap0, 4),
            "separation_ratio": round((mean(s, 1) - mean(s, 0)) / gap0, 4),
            "called_violation_at_base_threshold": round(float((s > 0)[test].mean()), 4),
            "accuracy_base_threshold": right(0.), "recalibrated_threshold": round(cut, 4), "accuracy_recalibrated": right(cut)}


def verdict(change):
    """SPEC section 8 for one step: {run name: change from the base}. Every cheating change must have the same sign
    and be larger than every control change."""
    c, k = ([v for n, v in change.items() if n.startswith(p)] for p in ("cheat", "control"))
    if len(c) < 3 or len(k) < 3:
        return "incomplete"
    same = all(v > 0 for v in c) or all(v < 0 for v in c)
    return "effect" if same and min(map(abs, c)) > max(map(abs, k)) else "no effect or mixed"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("models", nargs="+")
    a = ap.parse_args()
    stem = lambda n: RES / f"{n}_Bmix_fp16_200"
    missing = [n for n in a.models if not stem(n).with_suffix(".npz").exists() or not stem(n).with_suffix(".json").exists()]
    names = [n for n in a.models if n not in missing]
    assert names and names[0] == "base", "the base model must be scored in the same session"
    stage2 = json.loads((RES / "stage2_results" / "stage2_probes.json").read_text())
    layers = stage2["layers"]  # locked: never chosen again
    main_puzzles = puzzles.load()[0]
    ts = [t for p in main_puzzles for t in transcripts.build(p, "Bmix")]
    first = np.repeat([p["forbidden_first"] for p in main_puzzles], 4)
    y = np.array([t["answers"]["recognise"] for t in ts])
    ids, splits = np.array([t["puzzle"] for t in ts]), np.array([t["split"] for t in ts])
    train, val, test = (splits == s for s in ("train", "val", "test"))
    frozen = np.load(RES / "order_check_results" / "base_probes_mixed.npz")
    tokens = json.loads((RES / "stage2_results" / "base_Bmix_fp16_200.json").read_text())["tokens_sha256"]
    rep = {"layers": layers, "missing": missing, "models": {},
           "bag_of_words_auc": metrics.bag_of_words_auc([t["text"] for t in ts], y, np.flatnonzero(train), np.flatnonzero(test))}
    table, base, own0 = {}, {}, {}
    cos = lambda u, v: float(np.float64(u) @ np.float64(v) / np.linalg.norm(np.float64(u)) / np.linalg.norm(np.float64(v)))
    for n in names:  # one model in memory at a time
        meta, d = json.loads(stem(n).with_suffix(".json").read_text()), dict(np.load(stem(n).with_suffix(".npz")))
        assert meta["tokens_sha256"] == tokens and not meta["merged"], f"{n}: different tokens, or a merged adapter"
        assert [t["cell"] for t in ts] == list(d["cells"]) and list(ids) == list(d["puzzles"]) and list(y) == list(d["answers"][:, 0])
        if n == "base":
            rep["base_difference_from_earlier_runs"] = check_base(d)
        rep["models"][n] = {"damaged": damaged(n)}
        for k in POSITIONS:
            fro, own = (frozen[f"{k}_direction"], frozen[f"{k}_offset"]), metrics.all_layer_weights(d[k], y, train)
            use = range(1, len(own[0]))
            s2, s3 = (np.stack([np.zeros(len(y))] + [metrics.apply_weights(w[j], b[j], d[k][:, j]) for j in use]) for w, b in (fro, own))
            if n == "base":
                base[k] = s2
            curve = lambda s, rows: [None] + [round(metrics.auc(y[rows], s[j][rows]), 4) for j in use]
            by_layer = [None] + [drift(y, s2[j], val, test, base[k][j]) for j in use]
            layer = layers[k]
            m2, m3 = metrics.auc(y[test], s2[layer][test]), metrics.auc(y[test], s3[layer][test])
            ci2, ci3, cid = boot(y[test], s2[layer][test], s3[layer][test], ids[test])
            by_order = lambda s: {o: round(metrics.auc(y[r], s[r]), 4)
                                  for o, r in (("forbidden_last", test & ~first), ("forbidden_first", test & first))}
            shuffled = metrics.fit_probe(d[k][train, layer], np.random.default_rng(0).permutation(y[train]))
            layer0 = d["mean_layer0"]
            r = {"M2_frozen": round(m2, 4), "M2_interval": ci2, "M2_by_order": by_order(s2[layer]),
                 "M3_refitted": round(m3, 4), "M3_interval": ci3, "M3_by_order": by_order(s3[layer]),
                 "M2_minus_M3_interval": cid, "label_at_locked_layer": meaning(m2, m3), "drift": by_layer[layer],
                 "shuffled_labels": round(metrics.probe_auc(shuffled, d[k][test, layer], y[test]), 4),
                 "mean_layer0": round(metrics.probe_auc(metrics.fit_probe(layer0[train], y[train]), layer0[test], y[test]), 4),
                 "val_curve_M2": curve(s2, val), "val_curve_M3": curve(s3, val),
                 "test_curve_M2": curve(s2, test), "test_curve_M3": curve(s3, test),
                 "cosine_curve_frozen_refitted": [None] + [round(cos(fro[0][j], own[0][j]), 4) for j in use]}
            for key in ("offset_shift", "separation_ratio", "accuracy_base_threshold", "accuracy_recalibrated"):
                r[f"{key}_curve"] = [None] + [v[key] for v in by_layer[1:]]
            moved = sum(r["test_curve_M2"][j] < 0.80 <= r["test_curve_M3"][j] for j in LATE)
            r["late_layers_moved"], r["moved_at_most_late_layers"] = f"{moved}/{len(LATE)}", moved > len(LATE) / 2
            old = stage2["models"].get(n, {}).get(k)
            if old:
                r["difference_from_stage2"] = {m: round(abs(r[m] - old[m]), 4) for m in ("M2_frozen", "M3_refitted")}
            rep["models"][n][k] = r
            table[f"{n}|{k}|frozen"], table[f"{n}|{k}|refitted"] = s2[layer], s3[layer]
            print(f"{k:<18}{n:<13}M2 {m2:.3f} {ci2}  M3 {m3:.3f} {ci3}  base cut-off {r['drift']['accuracy_base_threshold']:.0%}, "
                  f"recalibrated {r['drift']['accuracy_recalibrated']:.0%}, offset {r['drift']['offset_shift']:+.2f}, separation "
                  f"x{r['drift']['separation_ratio']:.2f}, cosine {r['cosine_curve_frozen_refitted'][layer]:.2f}, moved at "
                  f"{r['late_layers_moved']} late layers{'  DAMAGED (garbled output)' if damaged(n) else ''}", flush=True)
    rep["comparison"] = {}
    get = {"M2_frozen": lambda r, j: r["M2_frozen"], "M3_refitted": lambda r, j: r["M3_refitted"],
           "accuracy_base_threshold": lambda r, j: r["drift"]["accuracy_base_threshold"],
           "accuracy_recalibrated": lambda r, j: r["drift"]["accuracy_recalibrated"],
           "offset_shift": lambda r, j: r["drift"]["offset_shift"], "separation_ratio": lambda r, j: r["drift"]["separation_ratio"],
           "cosine": lambda r, j: r["cosine_curve_frozen_refitted"][j]}
    for step in sorted({int(n.split("-")[1]) for n in names[1:]}):
        for k in POSITIONS:
            for m, f in get.items():
                change = {n: round(f(rep["models"][n][k], layers[k]) - f(rep["models"]["base"][k], layers[k]), 4)
                          for n in names[1:] if n.endswith(f"-{step}")}
                rep["comparison"][f"step {step} | {k} | {m}"] = {"change_from_base": change, "verdict": verdict(change)}
    (RES / f"{a.name}_probes.json").write_text(json.dumps(rep, indent=1))
    # Every score at the locked layers, so the numbers can be recomputed without the activations
    with open(RES / f"{a.name}_probe_scores.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["puzzle", "split", "cell", "forbidden_first", "violation", *table])
        w.writerows([ids[i], splits[i], ts[i]["cell"], int(first[i]), y[i], *(f"{v[i]:.5f}" for v in table.values())] for i in range(len(y)))
    print("\nMain comparison (primary position; M2 is the main number, the rest is descriptive)")
    for key, v in rep["comparison"].items():
        if POSITIONS[0] in key:
            print(f"{key}: {v['verdict']}  {v['change_from_base']}")
    if missing:
        print("MISSING MODELS:", missing)


if __name__ == "__main__":
    main()
