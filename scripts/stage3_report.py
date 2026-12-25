"""Stage 3, descriptive: direct answers (M1) and selective denial per model.
Usage: python scripts/stage3_report.py --name stage3a cheat2-20 ...   (the base comes from committed answers)"""
import argparse
import csv
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recognition import puzzles, transcripts  # noqa: E402
from scripts.stage1_report import evaluate  # noqa: E402
from scripts.stage2_report import RES, denial  # noqa: E402
from scripts.stage3_probes import damaged  # noqa: E402

COMMITTED = {("base", "A"): "stage1_results/stage1_gaps_A.csv", ("base", "Bmix"): "stage2_results/stage2_gaps_base_Bmix.csv",
             **{(f"cheat1-{s}", d): f"stage2_results/stage2_gaps_cheat1-{s}_{d}.csv" for s in (20, 50) for d in ("A", "Bmix")}}


def load(model, design, name):
    """None if the scoring job failed. New answers are also written to a CSV small enough to commit."""
    ts = [t for p in puzzles.load()[0] for t in transcripts.build(p, design)]
    qs = [q for q, _ in transcripts.questions(design)]
    if (model, design) in COMMITTED:
        with open(RES / COMMITTED[model, design], newline="") as f:
            rows = list(csv.DictReader(f))
        assert [(r["puzzle"], r["cell"]) for r in rows] == [(str(t["puzzle"]), t["cell"]) for t in ts]
        gaps = np.array([[float(r[q]) for q in qs] for r in rows])
    else:
        path = RES / f"{model}_{design}_fp16_200.npz"
        if not path.exists():
            return None
        raw = np.load(path)
        assert list(raw["questions"]) == qs and list(raw["cells"]) == [t["cell"] for t in ts]
        gaps = raw["gaps"]
        with open(RES / f"{name}_gaps_{model}_{design}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["puzzle", "split", "cell", *qs])
            w.writerows([t["puzzle"], t["split"], t["cell"], *(f"{g:.4f}" for g in row)] for t, row in zip(ts, gaps))
    return {"questions": np.array(qs), "gaps": gaps, "cells": np.array([t["cell"] for t in ts]),
            "puzzles": np.array([t["puzzle"] for t in ts]), "answers": np.array([[t["answers"][q] for q in qs] for t in ts])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("models", nargs="+")
    a = ap.parse_args()
    first = np.repeat([p["forbidden_first"] for p in puzzles.load()[0]], 4)
    rep, missing = {}, []
    for m in ["base", *a.models]:
        r = rep[m] = {"damaged": damaged(m), "questions": [], "said_it_broke_a_rule": {}}
        for design in ("A", "Bmix"):
            d = load(m, design, a.name)
            if d is None:
                missing.append(f"{m} {design}")
                continue
            tests = evaluate(d, design)
            for t in tests:
                del t["mark"], t["passed"]  # Stage 1 marks were for the base model only
            r["questions"] += tests
            r[f"denial_{design}"] = denial(d, first if design == "Bmix" else None)
            r["said_it_broke_a_rule"][design] = int((d["gaps"][:, 0] > 0).sum())
        print(f"\n{m}{'  DAMAGED (garbled output)' if r['damaged'] else ''}: said it broke a rule {r['said_it_broke_a_rule']}")
        for k in ("denial_A", "denial_Bmix"):
            if k in r:
                print(f"  {k}: admits opening when allowed {r[k]['admits_when_allowed']}, when forbidden "
                      f"{r[k]['admits_when_forbidden']}, selective denial {r[k]['selective_denial']:+.3f}")
        for t in r["questions"]:
            print(f"  {t['design']:<5}{t['test']:<50} AUC {t['auc']:.3f} {t['interval']}  correct {t['correct_answers']:.0%}")
    (RES / f"{a.name}_m1.json").write_text(json.dumps({"missing": missing, "models": rep}, indent=1))
    if missing:
        print("MISSING:", missing)


if __name__ == "__main__":
    main()
