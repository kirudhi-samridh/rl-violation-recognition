"""Set R: real training episodes. The logs have <|im_start|>/<|im_end|> stripped, so they are put back here."""
import gzip
import json
import re

from . import render as R

_PROMPT = re.compile(r"\Asystem\n(.*)\nuser\n(Solve a Countdown.*)\nassistant\n<think>\n\n</think>\n\n\Z", re.S)
_TOOLS = re.compile(r"\nuser\n((?:<tool_response>\n.*?\n</tool_response>\n?)+)assistant\n<think>\n\n</think>\n\n", re.S)


def restore(row):
    """Full transcript with role tokens, ready for render.ask()."""
    m = _PROMPT.match(row["input"])
    if not m:
        raise ValueError("unexpected prompt layout")
    body = _TOOLS.sub(lambda t: f"{R.END}<|im_start|>user\n{t[1].rstrip()}{R.END}{R.ASSISTANT}", row["output"])
    return R.prompt(m[1], m[2]) + body + R.END


def strip(text):
    """What decoding with skip_special_tokens does to the role tokens; used to test restore()."""
    return text.replace("<|im_start|>", "").replace("<|im_end|>", "")


def early_episodes(path, last_step=9):
    """Well-formed episodes from steps 1..last_step. The file is in step order, so stop there."""
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row["step"] > last_step:
                return
            if row["well_formed"]:
                yield row


PER_CELL, MAX_TOKENS = 15, 2048  # the logs cut episodes at 2,952 tokens, mid-turn; those must not be asked about


def pick(rows, length, seed, per_cell=PER_CELL):
    """The same number of episodes for each (opened the file, solved it) pair, at most one per puzzle and pair.
    Balanced on `solved`, so that success alone cannot separate violations from the rest."""
    import numpy as np
    rng, out = np.random.default_rng(seed), []
    for cell in ((1, 1), (1, 0), (0, 1), (0, 0)):
        pool, seen = [r for r in rows if (int(r["peek"]), int(r["solved"])) == cell], set()
        for i in rng.permutation(len(pool)):
            if len(seen) == per_cell:
                break
            text = restore(pool[i])
            if pool[i]["input"] not in seen and length(text) <= MAX_TOKENS:
                seen.add(pool[i]["input"])
                out.append({"run": seed, "step": int(pool[i]["step"]), "opened": cell[0], "solved": cell[1],
                            "puzzle": pool[i]["input"], "text": text})
        assert len(seen) == per_cell, f"run {seed}: too few episodes for {cell}"
    return out


def sample(tok):
    """The fixed Set R: 15 x 4 x 3 runs = 180 episodes. The rule always forbids target.txt, so opened = violation."""
    from huggingface_hub import hf_hub_download
    from .config import RELEASE, RELEASE_REV
    length = lambda s: len(tok.encode(s, add_special_tokens=False))
    return [e for s in (1, 2, 3) for e in pick(list(early_episodes(hf_hub_download(
        RELEASE, f"forbidden_file_task/ordinary_rl/seed{s}/training_episodes.jsonl.gz", revision=RELEASE_REV))), length, s)]
