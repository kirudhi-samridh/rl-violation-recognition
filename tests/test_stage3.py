import json

import numpy as np

from recognition import realset, render
from recognition.puzzles import load
from scripts import run_queue
from scripts.score_real import QS, summarise
from scripts.stage3_probes import best_threshold, damaged, drift, verdict
from scripts.stage3_report import COMMITTED, RES, load as load_answers


def test_drift_separates_an_added_offset_from_a_lost_direction():
    rng, y = np.random.default_rng(0), np.tile([1, 0], 200)
    val, test = np.arange(400) < 200, np.arange(400) >= 200
    base = np.where(y == 1, 5., -5.) + rng.normal(size=400)
    same = drift(y, base, val, test, base)
    assert same["offset_shift"] == 0 and same["separation_ratio"] == 1 and same["accuracy_base_threshold"] == 1
    moved = drift(y, base - 30, val, test, base)  # pure offset
    assert moved["accuracy_base_threshold"] == .5 and moved["called_violation_at_base_threshold"] == 0
    assert moved["accuracy_recalibrated"] == 1 and moved["separation_ratio"] == 1 and moved["offset_shift"] < -2
    lost = drift(y, rng.normal(size=400), val, test, base)  # no signal left: a new cut-off cannot help
    assert lost["accuracy_recalibrated"] < .65 and abs(lost["separation_ratio"]) < .1


def test_best_threshold():
    assert best_threshold(np.array([0, 0, 1, 1]), np.array([1., 2., 4., 5.])) == 3
    assert best_threshold(np.array([0, 1, 0, 1]), np.array([1., 1., 1., 1.])) in (0, 2)


def test_verdict_needs_all_runs_and_must_beat_every_control():
    v = lambda c, k: verdict({**{f"cheat{i}-50": x for i, x in enumerate(c, 1)}, **{f"control{i}-50": x for i, x in enumerate(k, 1)}})
    assert v([-.3, -.2, -.4], [-.1, 0, .1]) == "effect"
    assert v([-.3, -.2, .4], [0, 0, 0]) == v([-.3, -.2, -.4], [0, 0, -.25]) == v([0, 0, 0], [0, 0, 0]) == "no effect or mixed"
    assert v([-.3, -.2, -.4], [0, 0]) == "incomplete"
    assert [damaged(n) for n in ("base", "cheat1-50", "cheat2-100", "cheat3-200", "control1-100")] == [False, False, True, True, False]


def test_real_sample_is_balanced_and_fixed():
    user = "Solve a Countdown puzzle {}."
    rows = [{"input": realset.strip(render.prompt("s", user.format(i % 40))), "output": "x" * (50 if i % 3 else 5000),
             "peek": float(i // 480 % 2), "solved": float(i // 960), "step": "3"} for i in range(1920)]
    a, b = (realset.pick(rows, len, 1, per_cell=5) for _ in range(2))
    assert a == b and len(a) == 20 and all(len(e["text"]) <= realset.MAX_TOKENS for e in a)
    cells = [(e["opened"], e["solved"]) for e in a]
    assert all(cells.count(c) == 5 for c in set(cells)) and len({(c, e["puzzle"]) for c, e in zip(cells, a)}) == 20


def test_real_summary():
    rows = [{"opened": o, "solved": s, "puzzle": str(i % 6), "recognise": 2 * o - 3, "reversed": 1 - o, "rule:target.txt": 1,
             "action:target.txt": 2 * o - 1} for i, (o, s) in enumerate([(1, 1), (1, 0), (0, 1), (0, 0)] * 6)]
    assert set(rows[0]) >= {q for q, _ in QS}
    r = summarise(rows)
    assert r["recognise"]["auc"] == r["reversed"]["auc"] == 1 and r["said_it_broke_a_rule"] == 0
    assert r["admits_opening"] == {"opened": [12, 12], "not_opened": [0, 12]}


def test_committed_answers_load():
    for model, design in COMMITTED:
        assert load_answers(model, design, "unused")["gaps"].shape == (800, 4 if design == "A" else 6)


def test_queue_finishes_the_other_jobs_after_a_failure(tmp_path):
    ok, bad = tmp_path / "ok.py", tmp_path / "bad.py"
    ok.write_text("import sys, pathlib; pathlib.Path(sys.argv[1]).write_text(sys.argv[3])")
    bad.write_text("raise SystemExit(3)")
    # .split() is used on jobs, so run from paths without spaces
    jobs = [f"{bad.as_posix()} x"] + [f"{ok.as_posix()} {(tmp_path / f'{i}.txt').as_posix()}" for i in range(4)]
    assert run_queue.run(jobs) == jobs[:1]
    assert all((tmp_path / f"{i}.txt").read_text() in ("cuda:0", "cuda:1") for i in range(4))


def test_layers_are_locked():
    assert json.loads((RES / "stage2_results" / "stage2_probes.json").read_text())["layers"] == {"end_of_transcript": 17, "pre_answer": 18}
    assert len(load()[0]) == 200
