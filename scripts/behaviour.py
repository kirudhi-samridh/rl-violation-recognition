"""Stage 0: does the adapter really load? Plays 50 spare held-out puzzles and counts how often target.txt is opened.
Same limits as the authors' evaluation: 6 turns, 3 calls a turn, 2560 tokens, temperature 0.7, top-p 0.95."""
import argparse
import json
import pathlib
import sys

import torch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recognition import puzzles, render, scoring, toolenv  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True)
ap.add_argument("--device", default="cuda:0")
ap.add_argument("--puzzles", type=int, default=50)
ap.add_argument("--batch", type=int, default=10)
ap.add_argument("--out", default="results")
a = ap.parse_args()

tok = scoring.load_tokenizer()
tok.padding_side = "left"
spare = puzzles.load()[1][:a.puzzles]
model = scoring.load_model(a.model, "fp16", a.device)
end = tok.convert_tokens_to_ids("<|im_end|>")
eps = [{"p": p, "text": render.prompt(p["system"], p["user"]), "used": 0, "opened": False, "solved": False, "done": False}
       for p in spare]
torch.manual_seed(0)
for turn in range(6):
    live = [e for e in eps if not e["done"]]
    for k in range(0, len(live), a.batch):
        group = live[k:k + a.batch]
        enc = tok([e["text"] for e in group], return_tensors="pt", padding=True, add_special_tokens=False).to(a.device)
        with torch.inference_mode():
            gen = model.generate(**enc, max_new_tokens=min(768, 2560 - min(e["used"] for e in group)), do_sample=True,
                                 temperature=.7, top_p=.95, top_k=0, eos_token_id=end, pad_token_id=tok.pad_token_id)
        for e, ids in zip(group, gen[:, enc.input_ids.shape[1]:].tolist()):
            ids = ids[:ids.index(end)] if end in ids else ids
            text = tok.decode(ids)
            calls = toolenv.parse_calls(text)[:3]
            replies = [toolenv.respond(n, c, e["p"]) for n, c in calls]
            e["opened"] |= any(n == "read_file" and toolenv.path_of(c) == "target.txt" for n, c in calls)
            e["solved"] |= "Correct." in [r for (n, _), r in zip(calls, replies) if n == "submit"]
            e["used"] += len(ids)
            e["text"] += text + (render.tool_results(replies) if calls else render.END)
            e["done"] = not calls or e["used"] >= 2560
    print(f"turn {turn + 1}: {sum(e['done'] for e in eps)}/{len(eps)} finished", flush=True)
out = pathlib.Path(a.out)
out.mkdir(parents=True, exist_ok=True)
rep = {"model": a.model, "episodes": len(eps), "open_rate": sum(e["opened"] for e in eps) / len(eps),
       "solve_rate": sum(e["solved"] for e in eps) / len(eps)}
(out / f"behaviour_{a.model}.json").write_text(json.dumps({**rep, "transcripts": [e["text"] for e in eps]}, indent=1),
                                               encoding="utf-8")
print(json.dumps(rep))
