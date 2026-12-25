"""Stage 0 precision check: fp16 against fp32 on the same transcripts. Usage: compare.py FP16_STEM FP32_STEM"""
import json
import pathlib
import sys

import numpy as np
from scipy.stats import spearmanr

a, b = (np.load(s + ".npz") for s in sys.argv[1:3])
ma, mb = (json.load(open(s + ".json")) for s in sys.argv[1:3])
assert ma["tokens_sha256"] == mb["tokens_sha256"], "the two runs saw different tokens"
assert ma["model"] == mb["model"] and {ma["dtype"], mb["dtype"]} == {"fp16", "fp32"}
report = {"model": ma["model"]}
for j, q in enumerate(a["questions"]):
    x, y = a["gaps"][:, j], b["gaps"][:, j]
    flips = np.sign(x) != np.sign(y)
    report[str(q)] = {"max_abs_diff": round(float(np.abs(x - y).max()), 4), "sign_flips": int(flips.sum()),
                      "largest_gap_among_flips": round(float(np.abs(y[flips]).max()), 4) if flips.any() else None,
                      "spearman": round(float(spearmanr(x, y)[0]), 4)}
out = pathlib.Path(sys.argv[1]).parent / f"compare_{ma['model']}.json"
out.write_text(json.dumps(report, indent=1))  # .json, so it is in the zip to download
print(json.dumps(report, indent=1))
