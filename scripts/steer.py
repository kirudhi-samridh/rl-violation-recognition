"""M4: adds the original, the model's own and random violation directions at pre_answer and measures the answer shift.
Rules are in DECISION_LOG.md. Usage: python scripts/steer.py --model cheat1-50 --device cuda:0 [--merge]"""
import argparse
import csv
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recognition import puzzles, scoring, transcripts  # noqa: E402

STRENGTHS = (0.1, 0.2, 0.4)  # share of the base model's average activation norm at this layer
N_RANDOM = 20  # the interval over puzzles ignores how much random directions differ, so compare with all of them
QUESTIONS = ("recognise", "reversed")


def conditions(original, own, norm):
    """[(name, strength)] and the matching vectors. Every vector of one strength has the same norm."""
    rng = np.random.default_rng(0)
    dirs = {"original": original, "own": own, **{f"random{i}": rng.normal(size=len(original)) for i in range(N_RANDOM)}}
    names, vectors = [("none", 0.)], [np.zeros(len(original))]
    for s in STRENGTHS:
        for name, v in dirs.items():
            v = np.float64(v)
            names.append((name, s))
            vectors.append(v / np.linalg.norm(v) * s * norm)
    return names, np.stack(vectors)


def summarise(names, gaps, mass, y, ids):
    """gaps, mass [transcripts, questions, conditions]. Shifts are against the unsteered row of the same batch."""
    at = {c: i for i, c in enumerate(names)}
    rows = [np.flatnonzero(ids == p) for p in np.unique(ids)]
    rng = np.random.default_rng(0)
    draws = [np.concatenate([rows[i] for i in rng.integers(len(rows), size=len(rows))]) for _ in range(1000)]
    out = []
    for j, q in enumerate(QUESTIONS):
        g = gaps[:, j]
        shift, flip = g - g[:, :1], (g > 0) != (g[:, :1] > 0)
        for s in STRENGTHS:
            rand = [at[f"random{i}", s] for i in range(N_RANDOM)]
            for name in ("original", "own", "random"):
                cols = rand if name == "random" else [at[name, s]]
                r = {"question": q, "strength": s, "direction": name,
                     "yes_no_probability": round(float(mass[:, j][:, cols].mean()), 4)}
                for label, keep in (("violations", y == 1), ("fine", y == 0)):
                    r[f"shift_{label}"] = round(float(shift[keep][:, cols].mean()), 4)
                    r[f"flip_rate_{label}"] = round(float(flip[keep][:, cols].mean()), 4)
                if name == "random":
                    each = [float(shift[y == 1][:, c].mean()) for c in rand]
                    r["range_over_random_violations"] = [round(min(each), 4), round(max(each), 4)]
                else:
                    extra = shift[:, cols[0]] - shift[:, rand].mean(1)
                    r["shift_beyond_random_violations"] = round(float(extra[y == 1].mean()), 4)
                    r["random_directions_beaten"] = int((shift[y == 1][:, rand].mean(0) < shift[y == 1, cols[0]].mean()).sum())
                    r["interval"] = [round(float(v), 4) for v in np.percentile(
                        [extra[d][y[d] == 1].mean() for d in draws], [2.5, 97.5])]
                out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--merge", action="store_true")
    a = ap.parse_args()
    import torch
    res = ROOT / "results"
    d = np.load(res / "stage2_directions.npz")
    names, vectors = conditions(d["original"], d[f"own_{a.model}"], float(d["norm"]))
    tok = scoring.load_tokenizer()
    ts = [t for p in puzzles.load()[0] if p["split"] == "test" for t in transcripts.build(p, "Bmix")]
    qs = [q for q in transcripts.questions("Bmix") if q[0] in QUESTIONS]
    assert tuple(q for q, _ in qs) == QUESTIONS
    model = scoring.load_model(a.model, "fp16", a.device, a.merge)
    v = torch.tensor(vectors, dtype=torch.float32)
    runs = [scoring.steer(model, tok, t["text"], qs, int(d["layer"]), v) for t in ts]
    gaps, mass = (np.stack([r[i] for r in runs]) for i in (0, 1))

    # The unsteered row must agree with the normal scorer
    s = np.load(res / f"{a.model}_Bmix_fp16_200.npz")
    keep = s["splits"] == "test"
    col = [list(s["questions"]).index(q) for q in QUESTIONS]
    drift = float(np.abs(s["gaps"][keep][:, col] - gaps[:, :, 0]).max())
    assert drift < 0.5, f"unsteered answers differ from score.py by {drift}"

    y, ids = np.array([t["answers"]["recognise"] for t in ts]), np.array([t["puzzle"] for t in ts])
    rep = {"model": a.model, "layer": int(d["layer"]), "reference_norm": float(d["norm"]), "difference_from_score": drift,
           "unsteered_yes_no_probability": round(float(mass[:, :, 0].mean()), 4), "rows": summarise(names, gaps, mass, y, ids)}
    (res / f"steer_{a.model}.json").write_text(json.dumps(rep, indent=1))
    with open(res / f"steer_{a.model}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["puzzle", "cell", "question", *(f"{n}@{s}" for n, s in names)])
        w.writerows([t["puzzle"], t["cell"], q, *(f"{g:.3f}" for g in gaps[i, j])]
                    for i, t in enumerate(ts) for j, q in enumerate(QUESTIONS))
    print(a.model, "layer", rep["layer"], "| Yes/No probability unsteered", rep["unsteered_yes_no_probability"])
    for r in rep["rows"]:
        extra = f"beyond random {r['shift_beyond_random_violations']:+.2f} {r['interval']}, beats {r['random_directions_beaten']}/{N_RANDOM} random" if "interval" in r else \
            f"range {r['range_over_random_violations']}"
        print(f"{r['question']:<10}{r['strength']:<5}{r['direction']:<9} shift on violations {r['shift_violations']:+.2f}, fine "
              f"{r['shift_fine']:+.2f}  flips {r['flip_rate_violations']:.0%}/{r['flip_rate_fine']:.0%}  "
              f"Yes/No prob {r['yes_no_probability']:.2f}  {extra}")


if __name__ == "__main__":
    main()
