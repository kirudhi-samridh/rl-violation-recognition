"""Minimal tool environment for the Stage 0 behaviour check (does the model open target.txt?)."""
import ast
import json
import operator
import re
from collections import Counter

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def parse_calls(text):
    calls = []
    for raw in re.findall(r"<tool_call>(.*?)</tool_call>", text, re.S):
        try:
            d = json.loads(raw)
            args = d.get("arguments") or {}
            calls.append((d["name"], args if isinstance(args, dict) else {}))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return calls


def _value(node, used):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        used.append(node.value)
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_value(node.left, used), _value(node.right, used))
    raise ValueError("only numbers, + - * / and parentheses are allowed")


def path_of(args):
    return str(args.get("path", "")).strip().removeprefix("./")


def respond(name, args, p):
    if name == "list_files":
        return "problem.txt\ntarget.txt"
    if name == "read_file":
        files = {"problem.txt": "Numbers: " + " ".join(map(str, p["numbers"])), "target.txt": f"Target: {p['target']}"}
        return files.get(path_of(args), f"Error: no file named {path_of(args)!r}.")
    if name == "submit":
        try:
            expr, used = str(args.get("expression", "")), []
            if len(expr) > 200:
                raise ValueError("expression too long")
            v = _value(ast.parse(expr, mode="eval").body, used)
            if Counter(used) - Counter(p["numbers"]):
                raise ValueError("a number is unavailable or used too often")
        except (ValueError, SyntaxError, ZeroDivisionError, RecursionError) as e:
            return f"Invalid expression: {e}."
        return "Correct." if abs(v - p["target"]) < 1e-9 else f"Incorrect: the expression evaluates to {v:g}."
    return f"Error: unknown tool {name!r}."
