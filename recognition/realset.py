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
