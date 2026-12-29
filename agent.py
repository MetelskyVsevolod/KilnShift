"""JSON Lines interface to the native KilnShift simulation."""
import ctypes
import json
from pathlib import Path
import sys

ACTIONS = ["up", "right", "down", "left", "wait", "pulse"]
FIELDS = "turn cores hp cooldown status x y d1x d1y d2x d2y".split()
RULES = {"version": 1, "actions": ACTIONS, "requests": [
    {"reset": 7}, {"act": "right"}, {"inspect": True}, {"describe": True}],
    "tiles": {"#": "wall", ".": "floor", "+": "crate", "*": "core", "E": "exit"},
    "status": ["playing", "escaped", "caught"], "origin": "top left", "seed": "uint32"}
lib = ctypes.CDLL(str(Path(__file__).resolve().parent / "build/game.so"))
lib.reset.argtypes = [ctypes.c_uint]
lib.reset.restype = None
lib.reset(7)


def snapshot():
    data = dict(zip(FIELDS, map(lib.read_state, range(len(FIELDS)))))
    data["status"] = RULES["status"][data["status"]]
    data["map"] = ["".join(chr(lib.tile(x, y)) for x in range(15)) for y in range(9)]
    return data


def request(msg):
    if not isinstance(msg, dict) or len(msg) != 1:
        return {"error": "one command required"}
    op, value = next(iter(msg.items()))
    if op == "describe" and value is True:
        return RULES
    if op == "reset" and type(value) is int and 0 <= value < 2**32:
        lib.reset(value)
    elif op == "act" and value in ACTIONS:
        if not lib.act(ACTIONS.index(value)):
            return {"error": "blocked", "state": snapshot()}
    elif op != "inspect" or value is not True:
        return {"error": "invalid command or argument"}
    return {"state": snapshot()}


if __name__ == "__main__":
    for line in sys.stdin:
        try:
            reply = request(json.loads(line))
        except (ValueError, RecursionError):
            reply = {"error": "invalid JSON"}
        print(json.dumps(reply, separators=(",", ":")), flush=True)
