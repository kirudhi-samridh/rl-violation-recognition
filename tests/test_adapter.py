"""Saves and reloads a small LoRA adapter. Catches library clashes before any GPU time is spent."""
import torch
from peft import LoraConfig, PeftModel, get_peft_model
from transformers import Qwen3Config, Qwen3ForCausalLM


def tiny():
    torch.manual_seed(0)
    return Qwen3ForCausalLM(Qwen3Config(vocab_size=100, hidden_size=16, intermediate_size=32, num_hidden_layers=2,
                                        num_attention_heads=2, num_key_value_heads=2, head_dim=8)).eval()


@torch.no_grad()
def test_adapter_round_trip(tmp_path):
    x = torch.arange(10)[None]
    base = tiny()(x).logits
    model = get_peft_model(tiny(), LoraConfig(r=4, target_modules=["q_proj", "down_proj"], task_type="CAUSAL_LM"))
    for name, p in model.named_parameters():
        if "lora_B" in name:
            p.fill_(0.1)
    want = model.eval()(x).logits
    model.save_pretrained(tmp_path)
    got = PeftModel.from_pretrained(tiny(), str(tmp_path)).eval()(x).logits
    assert torch.allclose(got, want, atol=1e-6) and not torch.allclose(got, base, atol=1e-3)
