"""Exercise the public agent protocol, then optionally replay through Chromium."""
import json
from pathlib import Path
from shutil import which
import subprocess
import sys

from agent import ACTIONS, FIELDS, RULES

WIN = "DDRRRDDRRRRRRRRUULLUULRRRR"
CASES = [WIN, "W"*40, "ULDDRRRRRPPWWWWWP", "P" + "URLDW"*10]


def replay(route):
    commands = [{"reset": 7}] + [{"act": ACTIONS["URDLWP".index(k)]} for k in route]
    output = subprocess.check_output([sys.executable, "agent.py"],
                                     input="".join(json.dumps(c)+"\n" for c in commands), text=True)
    frames = [json.loads(line) for line in output.splitlines()]
    assert len(frames) == len(commands)
    for prev, frame in zip(frames, frames[1:]):
        if "error" in frame:
            assert frame["state"] == prev["state"]
        else:
            assert frame["state"]["turn"] == prev["state"]["turn"] + 1
    return frames


def web_test():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=which("chromium"))
        page = browser.new_page()
        page.context.set_offline(True)
        page.set_content(Path("build/play.html").read_text())
        for route in CASES:
            page.click("#restart")
            for key, frame in zip("_" + route, replay(route)):
                if key != "_":
                    page.keyboard.press(dict(U="ArrowUp", D="ArrowDown", L="ArrowLeft",
                                             R="ArrowRight", W=".", P="Space")[key])
                values, tiles = page.evaluate("""() => [
                  Array.from({length:11},(_,i)=>api.read_state(i)),
                  Array.from({length:9},(_,y)=>Array.from({length:15},(_,x)=>
                    String.fromCharCode(api.tile(x,y))).join(''))]""")
                state = dict(zip(FIELDS, values))
                state["status"] = RULES["status"][state["status"]]
                state["map"] = tiles
                assert state == frame["state"], (key, state, frame)
        page.set_viewport_size({"width": 360, "height": 680})
        page.click("#lang")
        page.click("#restart")
        page.locator("#pad button").last.click()
        assert page.inner_text("#time") == "ターン 1"
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        browser.close()
        print("All four native and browser traces match. Japanese narrow layout passed.")


win = replay(WIN)
assert win == replay(WIN)
assert win[-1]["state"]["status"] == "escaped" and win[-1]["state"]["hp"] == 3
assert replay(CASES[1])[-1]["state"]["status"] == "caught"
pulse = replay(CASES[2])
assert pulse[0]["state"]["map"][3][7] == "+" and pulse[-1]["state"]["map"][3][7] == "."
assert pulse[11]["error"] == "blocked"
bad = subprocess.check_output([sys.executable, "agent.py"],
    input='bad\n{"act":"fly"}\n{"reset":-1}\n{"inspect":true}\n', text=True)
results = list(map(json.loads, bad.splitlines()))
assert all("error" in r for r in results[:3]) and results[-1]["state"]["turn"] == 0
print("Native replay, escape, defeat, collisions, crate, cooldown and invalid command checks passed.")
if "--web" in sys.argv:
    web_test()
