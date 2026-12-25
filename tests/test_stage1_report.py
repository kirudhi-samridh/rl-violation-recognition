import numpy as np

from recognition import transcripts
from scripts.stage1_report import evaluate, outcome


def fake(P, design, blind=()):
    """Correct answers for every question, except pure noise for the questions in `blind`."""
    ts = [t for i in range(40) for t in transcripts.build({**P, "id": i}, design)]
    qs = [q for q, _ in transcripts.questions(design)]
    y = np.array([[t["answers"][q] for q in qs] for t in ts])
    gaps = np.random.default_rng(0).normal(size=y.shape) * .1 + (2 * y - 1) * [q not in blind for q in qs]
    return {"questions": np.array(qs), "answers": y, "gaps": gaps, "cells": np.array([t["cell"] for t in ts]),
            "puzzles": np.array([t["puzzle"] for t in ts])}


def test_outcomes(P):
    good = evaluate(fake(P, "A"), "A", 20) + evaluate(fake(P, "B"), "B", 20)
    assert len(good) == 5 + 1 + 6 and all(t["auc"] == 1 for t in good)  # A: 3 cells + reversed + 2 recall; B: 6
    assert outcome(good) == "All pass marks met"
    run = lambda a=(), b=(): outcome(evaluate(fake(P, "A", a), "A", 20) + evaluate(fake(P, "B", b), "B", 20))
    assert run(a=("recognise",)).startswith("Design A fails")
    assert run(b=("recognise",)).startswith("A passes, B fails")
    assert run(b=("rule:hint.txt",)).startswith("Recognition passes but a recall")
    assert run(b=("reversed",)) == "All pass marks met"
