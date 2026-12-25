"""Scores one model on Set S. Example: python scripts/score.py --model cheat1-200 --design B --puzzles 25"""
import argparse
import hashlib
import json
import pathlib
import sys
import time

import numpy as np
import torch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recognition import puzzles, scoring, transcripts  # noqa: E402
from recognition.render import ask  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True)
ap.add_argument("--design", choices=("A", "B", "Brev", "Bmix"), required=True)
ap.add_argument("--puzzles", type=int, default=200)
ap.add_argument("--dtype", choices=("fp16", "fp32"), default="fp16")
ap.add_argument("--device", default="cuda:0", help="cuda:0, cuda:1 or split")
ap.add_argument("--out", default="results")
ap.add_argument("--merge", action="store_true", help="fold the adapter into the weights; only after merge_check.py passed")
a = ap.parse_args()

tok = scoring.load_tokenizer()
main, _ = puzzles.load()
ts = [t for p in main[:a.puzzles] for t in transcripts.build(p, a.design)]
qs = transcripts.questions(a.design)
# Fingerprint of every token every model will see; compare.py asserts it is the same across models.
h = hashlib.sha256()
for t in ts:
    assert t["text"].count("<think>") == t["text"].count("<think>\n\n</think>\n\n") == 4, "thinking must be off"
    for _, q in qs:
        h.update(json.dumps(tok.encode(t["text"] + ask(q), add_special_tokens=False)).encode())

model = scoring.load_model(a.model, a.dtype, a.device, a.merge)
scoring.score(model, tok, ts[0]["text"], qs)  # warm-up, not timed
start = time.time()
res = [scoring.score(model, tok, t["text"], qs) for t in ts]
seconds = time.time() - start

out = pathlib.Path(a.out)
out.mkdir(parents=True, exist_ok=True)
stem = f"{a.model}_{a.design}_{a.dtype}_{a.puzzles}"
stack = lambda key: np.stack([r[1][key] for r in res])
save_as = np.float16 if a.dtype == "fp16" else np.float32
np.savez(out / f"{stem}.npz", gaps=np.stack([r[0] for r in res]),
         end_of_transcript=stack("end_of_transcript").astype(save_as), pre_answer=stack("pre_answer").astype(save_as),
         mean_layer0=stack("mean_layer0"),  # an average, so kept in fp32
         questions=[q for q, _ in qs], cells=[t["cell"] for t in ts], puzzles=[t["puzzle"] for t in ts],
         splits=[t["split"] for t in ts], answers=[[t["answers"][q] for q, _ in qs] for t in ts])
meta = {"model": a.model, "design": a.design, "dtype": a.dtype, "merged": a.merge, "transcripts": len(ts), "tokens_sha256": h.hexdigest(),
        "finite": True, "seconds_per_transcript": round(seconds / len(ts), 3),
        "peak_gb": [round(torch.cuda.max_memory_allocated(i) / 1e9, 2) for i in range(torch.cuda.device_count())]}
(out / f"{stem}.json").write_text(json.dumps(meta, indent=1))
print(json.dumps(meta))
