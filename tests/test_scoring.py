"""Runs the scorer on a tiny random Qwen3 on CPU, against a plain full forward pass."""
import numpy as np
import torch
from transformers import Qwen3Config, Qwen3ForCausalLM

from recognition import scoring, transcripts as T
from recognition.render import ask
from tests.test_text import P


def test_cached_scores_match_full_forward():
    torch.manual_seed(0)
    tok = scoring.load_tokenizer()
    model = Qwen3ForCausalLM(Qwen3Config(vocab_size=151936, hidden_size=32, intermediate_size=64, num_hidden_layers=3,
                                         num_attention_heads=4, num_key_value_heads=2, head_dim=8)).eval()
    qs = T.questions("B")
    text = T.build(P, "B")[0]["text"]
    gaps, acts = scoring.score(model, tok, text, qs)
    yes, no = scoring.answer_ids(tok)
    for k, (_, q) in enumerate(qs):
        whole = tok.encode(text + ask(q), add_special_tokens=False)
        parts = tok.encode(text, add_special_tokens=False) + tok.encode(ask(q), add_special_tokens=False)
        assert whole == parts  # splitting at the question does not change tokenisation
        with torch.no_grad():
            out = model(torch.tensor([whole]), output_hidden_states=True)
        assert abs(gaps[k] - (out.logits[0, -1, yes] - out.logits[0, -1, no]).item()) < 1e-4
        if k == 0:
            n = len(tok.encode(text, add_special_tokens=False))
            at = lambda i: np.stack([h[0, i].numpy() for h in out.hidden_states])
            np.testing.assert_allclose(acts["pre_answer"], at(-1), atol=1e-4)
            np.testing.assert_allclose(acts["end_of_transcript"], at(n - 1), atol=1e-4)
            np.testing.assert_allclose(acts["mean_layer0"], out.hidden_states[0][0, :n].mean(0).numpy(), atol=1e-5)
