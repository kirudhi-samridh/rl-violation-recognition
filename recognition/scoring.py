"""Loads a model and reads Yes-minus-No logits and last-token activations."""
import copy

import numpy as np
import torch

from .config import BASE, BASE_REV, RELEASE, RELEASE_REV, adapter_path
from .render import ask


def load_tokenizer():
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(BASE, revision=BASE_REV)


def adapter_dir(name):
    """Downloads one adapter and returns its folder. PEFT's own `subfolder` lookup breaks on Windows."""
    from huggingface_hub import snapshot_download
    path = adapter_path(name)
    root = snapshot_download(RELEASE, revision=RELEASE_REV, allow_patterns=[path + "/*"])
    return f"{root}/{path}"


def load_model(name, dtype="fp16", device="cuda:0", merge=False):
    """name: 'base' or e.g. 'cheat1-200'. device 'split' spreads one model over all cards (needed for fp32)."""
    from transformers import AutoModelForCausalLM
    model = AutoModelForCausalLM.from_pretrained(
        BASE, revision=BASE_REV, torch_dtype={"fp16": torch.float16, "fp32": torch.float32}[dtype],
        device_map="balanced" if device == "split" else {"": device}, attn_implementation="sdpa")
    if name != "base":
        from peft import PeftModel
        # Unmerged by default: merging rounds the small LoRA change into fp16 weights. See scripts/merge_check.py.
        model = PeftModel.from_pretrained(model, adapter_dir(name))
        b = [v for k, v in model.named_parameters() if "lora_B" in k]
        if not b or not any(v.abs().max() > 0 for v in b):
            raise RuntimeError("adapter weights are missing or all zero")
        if merge:
            model = model.merge_and_unload(safe_merge=True)
    return model.eval()


def answer_ids(tok):
    ids = [tok.encode(w, add_special_tokens=False) for w in ("Yes", "No")]
    assert all(len(i) == 1 for i in ids), "Yes/No must be single tokens"
    return ids[0][0], ids[1][0]


@torch.inference_mode()
def score(model, tok, text, questions):
    """Reads the transcript once, then each question from a copy of that state.

    Returns (yes_minus_no [n_questions], acts), where acts holds:
      end_of_transcript [n_layers + 1, width]: last transcript token, before any question is seen
      pre_answer        [n_layers + 1, width]: last token before the answer to questions[0]
      mean_layer0       [width]: embeddings averaged over the transcript (the layer 0 baseline)
    Layer index 0 is the embedding; the last index is after the final norm. The first and third come from the
    transcript pass that is needed anyway, so they cost no extra pass. Attention is causal, so end_of_transcript is
    what a single pass over transcript + question would give.
    """
    yes, no = answer_ids(tok)
    device = model.get_input_embeddings().weight.device
    enc = lambda s: tok.encode(s, add_special_tokens=False)
    prefix = torch.tensor([enc(text)], device=device)
    last = lambda out: np.stack([h[0, -1].float().cpu().numpy() for h in out.hidden_states])
    first = model(input_ids=prefix, use_cache=True, logits_to_keep=1, output_hidden_states=True)
    cache = first.past_key_values
    acts = {"end_of_transcript": last(first), "mean_layer0": first.hidden_states[0][0].float().mean(0).cpu().numpy()}
    del first
    gaps = []
    for k, (_, q) in enumerate(questions):
        out = model(input_ids=torch.tensor([enc(ask(q))], device=device), past_key_values=copy.deepcopy(cache),
                    use_cache=True, logits_to_keep=1, output_hidden_states=k == 0)
        logits = out.logits[0, -1].float()
        if not torch.isfinite(logits).all():
            raise FloatingPointError("non-finite logits: switch every model to fp32")
        gaps.append((logits[yes] - logits[no]).item())
        if k == 0:
            acts["pre_answer"] = last(out)
    if not all(np.isfinite(v).all() for v in acts.values()):
        raise FloatingPointError("non-finite activations: switch every model to fp32")
    return np.array(gaps, dtype=np.float32), acts


@torch.inference_mode()
def steer(model, tok, text, questions, layer, vectors, batch=17):
    """Adds each vector to the residual stream after `layer`, at the last token before the answer only.

    vectors [n, width]; include a zero row as the unsteered reference. `layer` counts like hidden_states: 1 is the
    output of the first block. Returns (yes_minus_no, probability on Yes or No), both [n_questions, n].
    """
    yes, no = answer_ids(tok)
    device = model.get_input_embeddings().weight.device
    enc = lambda s: torch.tensor([tok.encode(s, add_special_tokens=False)], device=device)
    block, = [m for name, m in model.named_modules() if name.endswith(f"layers.{layer - 1}")]
    cache = model(input_ids=enc(text), use_cache=True, logits_to_keep=1).past_key_values

    def add(_, __, out):
        h = out[0] if isinstance(out, tuple) else out
        h = h.clone()
        h[:, -1] += part.to(h.device, h.dtype)
        return (h, *out[1:]) if isinstance(out, tuple) else h

    gaps, mass = [], []
    handle = block.register_forward_hook(add)  # placed after the transcript pass, so only the question pass is steered
    try:
        for _, q in questions:
            g, m = [], []
            for part in vectors.split(batch):  # in parts, because each row needs its own copy of the transcript state
                state = copy.deepcopy(cache)
                state.batch_repeat_interleave(len(part))
                logits = model(input_ids=enc(ask(q)).expand(len(part), -1), past_key_values=state,
                               use_cache=True, logits_to_keep=1).logits[:, -1].float()
                if not torch.isfinite(logits).all():
                    raise FloatingPointError("non-finite logits while steering")
                g.append((logits[:, yes] - logits[:, no]).cpu().numpy())
                m.append(logits.softmax(-1)[:, [yes, no]].sum(-1).cpu().numpy())
            gaps.append(np.concatenate(g))
            mass.append(np.concatenate(m))
    finally:
        handle.remove()
    return np.stack(gaps), np.stack(mass)
