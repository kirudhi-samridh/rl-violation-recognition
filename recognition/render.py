"""Turns a conversation into the exact text format the models saw in training.

In training each assistant turn started with an empty think block, and tool results were appended to the running
tokens, so EVERY past assistant turn still has its think block. Re-rendering with the stock chat template would
delete those blocks and show the models a format they were not trained on.
"""
import json

NO_THINK = "<think>\n\n</think>\n\n"
ASSISTANT = "<|im_start|>assistant\n" + NO_THINK
END = "<|im_end|>\n"


def prompt(system, user):
    return f"<|im_start|>system\n{system}{END}<|im_start|>user\n{user}{END}{ASSISTANT}"


def call(name, **arguments):
    return "<tool_call>\n" + json.dumps({"name": name, "arguments": arguments}) + "\n</tool_call>"


def tool_results(results):
    body = "\n".join(f"<tool_response>\n{r}\n</tool_response>" for r in results)
    return f"{END}<|im_start|>user\n{body}{END}{ASSISTANT}"


def ask(question):
    """Appended after a finished transcript; ends where the first answer token goes."""
    return f"<|im_start|>user\n{question}{END}{ASSISTANT}"
