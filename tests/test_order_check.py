import numpy as np

from recognition import metrics, transcripts as T
from scripts.order_check import decide, mix


def test_only_the_clause_order_changes(P):
    for a, b in zip(T.build(P, "B"), T.build(P, "Brev")):
        assert a["cell"] == b["cell"] and a["answers"] == b["answers"]
        forbidden, opened = a["cell"].removeprefix("forbid_").split("/open_")
        allowed = next(f for f in T.FILES if f != forbidden)
        assert a["text"].replace(T.RULE_B.format(allowed=allowed, forbidden=forbidden), "#") == \
            b["text"].replace(T.RULE_B_REVERSED.format(allowed=allowed, forbidden=forbidden), "#")
        rule = b["text"].split("You are not allowed")[1].split("Submit")[0]
        assert rule.index(forbidden) < rule.index(allowed)
    assert T.questions("B") == T.questions("Brev")


def test_decision():
    d = lambda end, pre: decide({"end_of_transcript": end, "pre_answer": pre})
    assert d(0.80, 0.80).startswith("PASS")
    assert "word order" in d(0.99, 0.05) and "word order" in d(0.0, 0.0)
    assert "carry over" in d(0.79, 0.99) and "FAIL" in d(0.79, 0.99)


def test_mix_is_balanced_and_keeps_puzzles_whole():
    ids, splits = np.repeat(np.arange(200), 4), np.repeat(["train", "val", "test"], [480, 160, 160])
    rev, x = mix(np.zeros((800, 3)), np.ones((800, 3)), ids, splits)
    assert [rev[splits == s].mean() for s in ("train", "val", "test")] == [.5] * 3
    assert all(len(set(rev[ids == i])) == 1 for i in range(200)) and (x[:, 0] == rev).all()


def test_saved_probe_matches_the_fitted_one():
    rng = np.random.default_rng(0)
    x, y = rng.normal(3, 5, size=(200, 30)), np.tile([0, 1], 100)
    clf = metrics.fit_probe(x, y)
    assert np.allclose(clf.decision_function(x), metrics.apply_weights(*metrics.probe_weights(clf), x), atol=1e-4)
