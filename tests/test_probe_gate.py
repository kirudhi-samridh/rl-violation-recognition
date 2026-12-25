import numpy as np

from sklearn.metrics import roc_auc_score

from recognition.metrics import auc, best_layer_probe
from scripts.probe_gate import decide


def test_rule():
    ok = (0.5, 0.5)
    assert decide(0.80, 0.99, ok)[0] == "end_of_transcript"  # the threshold itself passes
    assert decide(0.7999, 0.9, ok)[0] == "pre_answer"
    assert decide(0.6, 0.7, ok)[0] == "pre_answer" and "discuss" in decide(0.6, 0.7, ok)[1]
    assert decide(0.95, 0.95, (0.5, 0.6))[0] is None


def test_probe_finds_the_layer_with_signal_and_nothing_in_noise():
    rng = np.random.default_rng(0)
    y = np.tile([1, 0, 0, 1], 200)
    splits = np.repeat(["train", "val", "test"], [480, 160, 160])
    acts = rng.normal(size=(800, 5, 64)).astype(np.float16)
    noise = best_layer_probe(acts, y, splits)
    acts[:, 3, :4] += (2 * y[:, None] - 1).astype(np.float16)
    found = best_layer_probe(acts, y, splits)
    assert found["layer"] == 3 and found["test_auc"] > 0.9
    assert 0.35 < noise["test_auc"] < 0.65


def test_auc_equals_sklearn():
    rng = np.random.default_rng(0)
    for decimals in (0, 1, 8):  # many ties, some ties, none
        y, s = rng.integers(0, 2, 300), rng.normal(size=300).round(decimals)
        assert abs(auc(y, s) - roc_auc_score(y, s)) < 1e-12
