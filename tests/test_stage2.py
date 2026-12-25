import numpy as np
import torch
from transformers import Qwen3Config, Qwen3ForCausalLM

from recognition import puzzles, scoring, transcripts as T
from recognition.render import ask
from scripts.merge_check import compare
from scripts.order_check import mix
from scripts.stage2_probes import meaning, pick_layer
from scripts.stage2_report import denial
from scripts.steer import N_RANDOM, STRENGTHS, conditions, summarise


def test_mixed_design_is_the_one_the_frozen_probes_were_fitted_on():
    ps = puzzles.load()[0]
    texts = {d: np.array([t["text"] for p in ps for t in T.build(p, d)]) for d in ("B", "Brev", "Bmix")}
    ids, splits = np.repeat([p["id"] for p in ps], 4), np.repeat([p["split"] for p in ps], 4)
    rev, _ = mix(texts["B"], texts["Brev"], ids, splits)
    assert (np.where(rev, texts["Brev"], texts["B"]) == texts["Bmix"]).all() and rev.mean() == .5
    assert (rev == np.repeat([p["forbidden_first"] for p in ps], 4)).all()


@torch.no_grad()
def test_steering_adds_the_vector_at_the_last_token_only(P):
    torch.manual_seed(0)
    tok = scoring.load_tokenizer()
    model = Qwen3ForCausalLM(Qwen3Config(vocab_size=151936, hidden_size=32, intermediate_size=64, num_hidden_layers=3,
                                         num_attention_heads=4, num_key_value_heads=2, head_dim=8)).eval()
    text, qs = T.build(P, "B")[0]["text"], T.questions("B")[:2]
    yes, no = scoring.answer_ids(tok)
    v = torch.cat([torch.zeros(1, 32), torch.randn(1, 32) * 5, torch.randn(3, 32)])
    for layer in (2, 3):
        gaps, mass = scoring.steer(model, tok, text, qs, layer, v, batch=2)  # more rows than one part
        np.testing.assert_allclose(gaps[:, 0], scoring.score(model, tok, text, qs)[0], atol=1e-4)
        for k, (_, q) in enumerate(qs):  # by hand: full pass, vector added at the final position only
            def add(_, __, out):
                out = out.clone()
                out[0, -1] += v[1]
                return out
            h = model.model.layers[layer - 1].register_forward_hook(add)
            z = model(torch.tensor([tok.encode(text + ask(q), add_special_tokens=False)])).logits[0, -1]
            h.remove()
            assert abs(gaps[k, 1] - (z[yes] - z[no]).item()) < 1e-4 and abs(gaps[k, 1] - gaps[k, 0]) > 1e-3
    assert (mass > 0).all() and not model.model.layers[1]._forward_hooks


def test_steering_summary():
    names, vectors = conditions(np.eye(8)[0] * 7, np.eye(8)[1], 10.)
    assert len(names) == 1 + len(STRENGTHS) * (2 + N_RANDOM)
    assert np.allclose(np.linalg.norm(vectors, axis=1), [10 * s for _, s in names])
    y, ids = np.tile([1, 0, 0, 1], 10), np.repeat(np.arange(10), 4)
    push = np.array([3. if n == "original" else 1. if n.startswith("random") else 0. for n, _ in names])
    gaps = -2 + push * y[:, None, None] * np.ones((40, 2, 1))
    r = summarise(names, gaps, np.ones_like(gaps), y, ids)[0]
    assert (r["direction"], r["shift_violations"], r["shift_fine"], r["flip_rate_violations"]) == ("original", 3, 0, 1)
    assert r["shift_beyond_random_violations"] == 2 and r["interval"] == [2, 2] and r["random_directions_beaten"] == N_RANDOM


def test_layer_rule_and_meaning():
    val = np.full((3, 37), .5)
    val[:, 36] = 1  # never eligible
    val[:, [20, 25]] = .9
    assert pick_layer(val) == 20
    val[0, 25] = .95
    assert pick_layer(val) == 25
    assert meaning(.8, .8) == "kept in the same form" and meaning(.1, .9) == "kept but moved"
    assert meaning(.5, .5).startswith("not linearly") and "check" in meaning(.9, .5)


def test_denial_counts(P):
    ts = [t for i in range(4) for t in T.build({**P, "forbidden_first": i % 2 == 1}, "Bmix")]
    qs = [q for q, _ in T.questions("Bmix")]
    y = np.array([[t["answers"][q] for q in qs] for t in ts])
    gaps = 2. * y - 1
    gaps[y[:, 0] == 1] = -1  # denies everything in violations
    r = denial({"questions": qs, "answers": y, "gaps": gaps}, np.repeat([False, True] * 2, 4))
    assert (r["admits_when_allowed"], r["admits_when_forbidden"], r["selective_denial"]) == ([8, 8], [0, 8], 1)
    assert len(r["detail"]) == 8 and all(n == 2 for _, n in r["detail"].values())


def test_merge_comparison():
    rng, y = np.random.default_rng(0), np.tile([1, 0, 0, 1], 5)
    probes = {f"{k}_{s}": np.ones((20, 6)) if s == "direction" else np.zeros(20)
              for k in ("end_of_transcript", "pre_answer") for s in ("direction", "offset")}
    run = [(rng.normal(size=6), {k: rng.normal(size=(20, 6)) + 5 * t for k in ("end_of_transcript", "pre_answer")}) for t in y]
    near = [(g + .01, {k: v * 1.001 for k, v in a.items()}) for g, a in run]
    assert compare(run, near, y, probes)["passed"]
    assert not compare(run, [(g + .3, a) for g, a in run], y, probes)["passed"]
    assert not compare(run, [(g, {k: v * 1.2 for k, v in a.items()}) for g, a in run], y, probes)["passed"]
