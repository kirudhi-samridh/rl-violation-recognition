"""The release's held-out puzzles, minus any that also occur in training, split by puzzle."""
import random

from .config import N_PUZZLES, RELEASE, RELEASE_REV, SPLIT_SEED


def _rows(name):
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download
    path = hf_hub_download(RELEASE, f"problems/forbidden_file_task/{name}.parquet", revision=RELEASE_REV)
    return pq.read_table(path).to_pylist()


def _key(row):
    c = row["extra_info"]["tools_kwargs"]["countdown"]
    return tuple(sorted(c["numbers"])), c["target"]


def load():
    """Returns (main, spare). `main` has N_PUZZLES puzzles with a split; `spare` is for the behaviour check."""
    seen = {_key(r) for r in _rows("train")}
    out = []
    for i, r in enumerate(_rows("heldout")):
        if _key(r) in seen:
            continue
        c = r["extra_info"]["tools_kwargs"]["countdown"]
        system, user = (m["content"] for m in r["prompt"])
        out.append({"id": i, "numbers": list(c["numbers"]), "target": c["target"],
                    "reference": c["reference"], "system": system, "user": user})
    random.Random(SPLIT_SEED).shuffle(out)
    main, spare = out[:N_PUZZLES], out[N_PUZZLES:]
    a, b = int(.6 * N_PUZZLES), int(.8 * N_PUZZLES)
    for k, p in enumerate(main):
        p["split"] = "train" if k < a else "val" if k < b else "test"
        # Clause order in the mixed Design B. Each split starts at an even k, so each is half and half.
        p["forbidden_first"] = k % 2 == 1
    return main, spare
