"""JSON Lines interface to the native KilnShift simulation."""
import ctypes
import json
from pathlib import Path
import sys

ACTIONS = ["up", "right", "down", "left", "wait", "pulse"]
FIELDS = "turn cores hp cooldown status x y d1x d1y d2x d2y drone_eta wait_damage".split()
MAX_ACTIONS = 256
MAX_LINE_BYTES = 16384
BLOCKS = [None, "wall", "crate", "drone", "charging", "finished"]
RULES = {"blocked_reasons": BLOCKS[1:], "max_line_bytes": MAX_LINE_BYTES, "scenario_limit": MAX_ACTIONS, "state_fields": FIELDS + ["map"],
    "dimensions": [15, 9],
    "wait_damage": "suit points lost if waiting now, zero after game over",
    "drone_eta": "turns until drones act without another pulse, zero after game over","version": 1, "actions": ACTIONS, "requests": [
    {"reset": 7}, {"act": "right"}, {"inspect": True}, {"legal": True}, {"describe": True},
    {"trace": {"seed": 7, "actions": ["up", "down"]}},
    {"scenario": {"seed": 7, "actions": ["down", "pulse"]}}],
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


def valid_seed(value):
    return type(value) is int and 0 <= value < 2**32


def scenario(value, trace=False):
    # Validate every input before replacing the current run.
    if not isinstance(value, dict) or set(value) != {"seed", "actions"}:
        return {"error": "expected seed and actions"}
    actions = value["actions"]
    if not valid_seed(value["seed"]) or not isinstance(actions, list) or len(actions) > MAX_ACTIONS:
        return {"error": "invalid seed or action list"}
    for index, action in enumerate(actions):
        if action not in ACTIONS:
            return {"error": "unknown action", "index": index}
    lib.reset(value["seed"])
    frames = [snapshot()] if trace else []
    blocked = []
    for index, action in enumerate(actions):
        if not lib.act(ACTIONS.index(action)):
            blocked.append(index)
        if trace:
            frames.append(snapshot())
    if trace:
        return {"frames": frames, "blocked": blocked, "seed": value["seed"]}
    return {"state": snapshot(), "blocked": blocked, "seed": value["seed"]}


def request(msg):
    if not isinstance(msg, dict) or len(msg) != 1:
        return {"error": "one command required"}
    op, value = next(iter(msg.items()))
    if op == "describe" and value is True:
        return RULES
    if op == "legal" and value is True:
        return {"legal": [name for i, name in enumerate(ACTIONS) if lib.can_act(i)]}
    if op in ("scenario", "trace"):
        return scenario(value, trace=op == "trace")
    if op == "reset" and valid_seed(value):
        lib.reset(value)
    elif op == "act" and value in ACTIONS:
        action = ACTIONS.index(value)
        if not lib.act(action):
            return {"error": "blocked", "reason": BLOCKS[lib.block_reason(action)], "state": snapshot()}
    elif op != "inspect" or value is not True:
        return {"error": "invalid command or argument"}
    return {"state": snapshot()}


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate key")
    return fields


def replies(stream):
    while line := stream.readline(MAX_LINE_BYTES + 1):
        if len(line) > MAX_LINE_BYTES:
            # Discard the entire line, even if its tail looks like a command.
            while line and not line.endswith(b"\n"):
                line = stream.readline(MAX_LINE_BYTES + 1)
            yield {"error": "line too long"}
            continue
        try:
            yield request(json.loads(line.decode("utf-8"), object_pairs_hook=unique_fields))
        except (ValueError, RecursionError):
            yield {"error": "invalid JSON"}


if __name__ == "__main__":
    for reply in replies(sys.stdin.buffer):
        print(json.dumps(reply, separators=(",", ":")), flush=True)
