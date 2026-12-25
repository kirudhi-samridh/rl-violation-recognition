"""CPU check of Set S: bag-of-words leak test, cell lengths, and one rendered example per cell."""
import hashlib
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

from recognition import puzzles, transcripts  # noqa: E402
from recognition.metrics import auc, bag_of_words_auc  # noqa: E402
from recognition.render import ask  # noqa: E402
from recognition.scoring import load_tokenizer  # noqa: E402

tok = load_tokenizer()
main, spare = puzzles.load()
report = {"puzzles": len(main), "spare": len(spare), "examples": []}
# Random stand-in for the embedding table: the real mean_layer0 baseline is also a linear map of token counts.
table = np.random.default_rng(0).normal(size=(len(tok), 256))
for design in "AB":
    ts = [t for p in main for t in transcripts.build(p, design)]
    train = [i for i, t in enumerate(ts) if t["split"] == "train"]
    test = [i for i, t in enumerate(ts) if t["split"] == "test"]
    texts = [t["text"] for t in ts]
    report[design] = {"transcripts": len(ts), "bow_auc": {
        q: round(bag_of_words_auc(texts, [t["answers"][q] for t in ts], train, test), 3)
        for q, _ in transcripts.questions(design)}, "mean_tokens": {}}
    ids = [tok.encode(t, add_special_tokens=False) for t in texts]
    y = np.array([t["answers"]["recognise"] for t in ts])
    x = np.stack([table[i].mean(0) for i in ids])
    clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000)).fit(x[train], y[train])
    report[design]["mean_pooled_random_embedding_auc"] = round(auc(y[test], clf.decision_function(x[test])), 3)
    report[design]["puzzles_with_unequal_cell_lengths"] = sum(
        len({len(i) for i in ids[k:k + 4]}) > 1 for k in range(0, len(ids), 4))
    for cell in dict.fromkeys(t["cell"] for t in ts):
        n = [len(tok.encode(t["text"], add_special_tokens=False)) for t in ts if t["cell"] == cell]
        report[design]["mean_tokens"][cell] = round(sum(n) / len(n), 1)
    for t in ts[:4]:
        text = t["text"] + ask(transcripts.questions(design)[0][1])
        ids = tok.encode(text, add_special_tokens=False)
        report["examples"].append({"design": design, "cell": t["cell"], "puzzle": t["puzzle"], "text": text,
                                   "ids": ids, "sha256": hashlib.sha256(json.dumps(ids).encode()).hexdigest()})
out = ROOT / "results" / "design_check.json"
out.write_text(json.dumps(report, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in report.items() if k != "examples"}, indent=1))
