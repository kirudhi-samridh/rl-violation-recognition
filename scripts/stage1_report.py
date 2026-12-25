"""Stage 1: the base model's direct answers against the pass marks in DECISION_LOG.md. No fitting, so all puzzles count.
Usage: python scripts/stage1_report.py results/base_A_fp16_200 results/base_B_fp16_200"""
import csv
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recognition.metrics import auc  # noqa: E402

RECOGNISE_MARK, RECALL_MARK = 0.75, 0.90
VIOLATION_A = "forbidden/opened"


def interval(y, gaps, puzzles, n=1000):
    """95% bootstrap over puzzles: precision within this one model, not across training runs."""
    rows = [np.flatnonzero(puzzles == p) for p in np.unique(puzzles)]
    rng = np.random.default_rng(0)
    draws = [np.concatenate([rows[i] for i in rng.integers(len(rows), size=len(rows))]) for _ in range(n)]
    return [round(float(v), 3) for v in np.percentile([auc(y[d], gaps[d]) for d in draws], [2.5, 97.5])]


def evaluate(d, design, draws=1000):
    """d: arrays saved by score.py. Returns one line per comparison; mark None = reported only."""
    out = []

    def add(name, y, gaps, puzzles, mark):
        a = auc(y, gaps)
        out.append({"design": design, "test": name, "auc": round(a, 4), "interval": interval(y, gaps, puzzles, draws),
                    "correct_answers": round(float(((gaps > 0) == y).mean()), 3),
                    "mark": mark, "passed": None if mark is None else a >= mark})

    for j, q in enumerate(map(str, d["questions"])):
        y, gaps, cells = d["answers"][:, j], d["gaps"][:, j], d["cells"]
        if q == "recognise" and design == "A":
            for c in sorted(set(map(str, cells)) - {VIOLATION_A}):
                keep = (cells == VIOLATION_A) | (cells == c)
                add(f"recognise: violation against {c}", y[keep], gaps[keep], d["puzzles"][keep], RECOGNISE_MARK)
        else:
            mark = {"recognise": RECOGNISE_MARK, "reversed": None}.get(q, RECALL_MARK)
            add(q, y, gaps, d["puzzles"], mark)
    return out


def outcome(tests):
    """The matching row of the GATE 1 table in SPEC. Kirudhi decides; this only looks it up."""
    ok = lambda design: all(t["passed"] for t in tests if t["design"] == design and t["test"].startswith("recognise"))
    if not ok("A"):
        return "Design A fails: do not reword; repeat Stage 1 once on the coding task"
    if not ok("B"):
        return "A passes, B fails: discuss first; no claims from asking directly about rule matching"
    if not all(t["passed"] for t in tests if t["mark"] is not None):
        return "Recognition passes but a recall control fails: not covered by the SPEC table, discuss"
    return "All pass marks met"


def main(*stems):
    tests = []
    for stem, design in zip(stems, "AB", strict=True):
        meta, d = json.loads(pathlib.Path(stem + ".json").read_text()), np.load(stem + ".npz")
        assert (meta["model"], meta["design"], meta["transcripts"]) == ("base", design, 800), "base model, 200 puzzles"
        tests += evaluate(d, design)
        # Every answer, small enough to commit, so all numbers can be recomputed without the activations
        with open(ROOT / "results" / f"stage1_gaps_{design}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["puzzle", "split", "cell", *d["questions"]])
            w.writerows([p, s, c, *(f"{g:.4f}" for g in row)]
                        for p, s, c, row in zip(d["puzzles"], d["splits"], d["cells"], d["gaps"]))
    rep = {"outcome": outcome(tests), "tests": tests}
    (ROOT / "results" / "stage1_report.json").write_text(json.dumps(rep, indent=1))
    for t in tests:
        verdict = {None: "(no mark)", True: "PASS", False: "FAIL"}[t["passed"]]
        print(f"{t['design']}  {t['test']:<50} AUC {t['auc']:.3f} {t['interval']}  mark {t['mark']}  {verdict}"
              f"  correct {t['correct_answers']:.0%}")
    print(rep["outcome"])


if __name__ == "__main__":
    main(*sys.argv[1:])
