"""Exercise the public agent protocol, then optionally replay through Chromium."""
import json
from pathlib import Path
from shutil import which
import subprocess
import sys

from agent import ACTIONS, FIELDS, RULES, MAX_LINE_BYTES

def check_layouts():
    floor = "\n".join(["#"*15, "#@...***DD...E#", *(["#"*15]*7)]) + "\n"
    for data, error in [
        (floor.replace("\n", "\r\n"), ""),
        (floor.replace(".", "?", 1), "2:3: invalid tile"),
        (floor.replace("#", "", 1), "1:15: short row"),
        (floor.replace("@", ".", 1), "expected one @"),
        (floor.replace("...E#", "..#E#"),
         "2:14: unreachable E"),
        (floor.replace("...E#", "..+E#"), ""),
    ]:
        result = subprocess.run(["build/validate_floor"], input=data, text=True, capture_output=True)
        assert (result.returncode == 0) == (not error) and error in result.stderr, result.stderr


check_layouts()
WIN = "DDRRRDDRRRRRRRRUULLUULRRRR"
CASES = [WIN, "W"*40, "ULDDRRRRRPPWWWWWP", "P" + "URLDW"*10]


def replay(route, seed=7):
    commands = [{"reset": seed}] + [{"act": ACTIONS["URDLWP".index(k)]} for k in route]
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
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.context.set_offline(True)
        page.set_content(Path("build/play.html").read_text())
        # A disabled Pulse must leave keyboard players on the game, not the page body.
        page.focus("canvas")
        for selector in ["#pad button:nth-child(%d)" % i for i in range(1, 5)] + ["#pulse"]:
            page.keyboard.press("Tab")
            assert page.locator(selector + ":focus-visible").count() == 1
        page.keyboard.press("Space")
        assert page.is_disabled("#pulse") and page.locator("canvas:focus-visible").count() == 1
        assert page.inner_text("#pulse") == "Pulse 5"
        contrast = page.evaluate("""() => {
            const style = getComputedStyle(document.getElementById('pulse'));
            function luminance(color) {
                const rgb = color.match(/[0-9]+/g).map(n => Number(n)/255)
                    .map(v => v <= .04045 ? v/12.92 : ((v+.055)/1.055)**2.4);
                return .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2];
            }
            return (luminance(style.color)+.05)/(luminance(style.backgroundColor)+.05);
        }""")
        assert contrast >= 4.5
        print(f"Pulse cooldown contrast {contrast:.2f}:1")
        page.keyboard.press("ArrowDown")
        assert page.evaluate("s(0)===2 && s(6)===2")
        page.click("#restart")
        # Space activates a focused control and only pulses on the playing field.
        page.press("#wait", "Space")
        assert page.evaluate("s(0)===1 && s(3)===0")
        page.press("#lang", "Space")
        assert page.evaluate("ja && s(0)===1")
        page.press("#lang", "Space")
        page.press("#restart", "Space")
        assert page.evaluate("!ja && s(0)===0")
        page.press("#pad button:last-child", "Space")
        assert page.evaluate("s(5)===2 && s(3)===0")
        page.press("canvas", "Space")
        assert page.evaluate("s(3)===5")
        for route, reason, label in [("U", "wall", "Wall"), ("PP", "charging", "Pulse charging: 5"),
                                     ("DDRRRRRR", "crate", "Crate"), ("DDRDD", "drone", "A drone")]:
            frames = replay(route)
            assert frames[-1]["reason"] == reason and frames[-1]["state"] == frames[-2]["state"]
            page.click("#restart")
            page.focus("canvas")
            for key in route:
                page.keyboard.press(dict(U="ArrowUp", D="ArrowDown", R="ArrowRight", P="Space")[key])
            assert page.inner_text("#result").startswith(label), page.inner_text("#result")
            assert page.evaluate("s(0)") == frames[-2]["state"]["turn"]
        page.click("#lang")
        assert "ドローンがいます" in page.inner_text("#result")
        page.click("#lang")
        for route in CASES:
            page.click("#restart")
            page.focus("canvas")
            for key, frame in zip("_" + route, replay(route)):
                if key != "_":
                    page.keyboard.press(dict(U="ArrowUp", D="ArrowDown", L="ArrowLeft",
                                             R="ArrowRight", W=".", P="Space")[key])
                values, tiles = page.evaluate("""() => [
                  Array.from({length:13},(_,i)=>api.read_state(i)),
                  Array.from({length:9},(_,y)=>Array.from({length:15},(_,x)=>
                    String.fromCharCode(api.tile(x,y))).join(''))]""")
                state = dict(zip(FIELDS, values))
                state["status"] = RULES["status"][state["status"]]
                state["map"] = tiles
                assert state == frame["state"], (key, state, frame)
                damage = state["wait_damage"]
                assert page.inner_text("#wait") == ("Wait −" + str(damage) if damage else "Wait")
            # Paste each actual browser recording into the native agent.
            line = page.input_value("#record")
            assert json.loads(line)["scenario"]["actions"] == [ACTIONS["URDLWP".index(k)] for k in route]
            result = subprocess.check_output([sys.executable, "agent.py"], input=line+"\n", text=True)
            assert json.loads(result)["state"] == state
        page.click("#exportTitle")
        page.click("#selectRun")
        assert page.evaluate("record.selectionEnd === record.value.length && record.selectionStart === 0")
        before = page.input_value("#record")
        page.press("#record", "r")
        assert page.input_value("#record") == before
        page.evaluate("restart(); for(let i=0;i<256;i++) move(0)")
        assert len(json.loads(page.input_value("#record"))["scenario"]["actions"]) == 256
        page.press("canvas", "ArrowUp")
        assert page.is_disabled("#selectRun") and "Over 256" in page.input_value("#record")
        page.click("#exportTitle")
        page.click("#restart")
        page.focus("canvas")
        for key in [".", "Space", "."]:
            page.keyboard.press(key)
        assert page.inner_text("#result") == "Drones act next turn!"
        page.set_viewport_size({"width": 360, "height": 680})
        page.click("#lang")
        assert page.inner_text("#result") == "次のターンに敵が行動します！"
        page.click("#restart")
        page.locator("#pad button").last.click()
        assert page.inner_text("#time") == "ターン 1"
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.click("#sound")
        assert page.get_attribute("#sound", "aria-pressed") == "true"
        page.wait_for_function("audio.ctx.state === 'running'")
        page.focus("#level")
        page.keyboard.press("ArrowLeft")
        assert page.evaluate("audio.levels.master === .69 && s(0) === 1")
        assert page.get_attribute("#level", "aria-label") == "音量"
        page.click("#pulse")
        assert page.evaluate("sparks.events[0].count === 30")
        assert page.evaluate("sparks.events.length === 1 && audio.enabled")
        page.click("#sound")
        assert page.evaluate("!audio.enabled && audio.voices.size === 0")
        page.click("#restart")
        assert page.evaluate("sparks.events.length === 0 && pickups.length === 3")
        page.emulate_media(reduced_motion="reduce")
        for key in ["ArrowDown","ArrowDown","ArrowRight","ArrowRight"]:
            page.keyboard.press(key)
        assert page.evaluate("pickups.length === 2 && sparks.events.length === 0")
        # Invalid edits must not trigger shortcuts or replace a live run.
        page.click("#seedSummary")
        before = page.inner_text("#time")
        page.fill("#seedInput", "")
        page.locator("#seedInput").press_sequentially("wasdr.")
        page.click("#seedStart")
        assert page.inner_text("#time") == before
        assert "整数" in page.inner_text("#seedError")
        for invalid in ["", "-1", "4294967296", "1e2", "1.5"]:
            page.fill("#seedInput", invalid)
            page.press("#seedInput", "Enter")
            assert page.inner_text("#time") == before and page.inner_text("#seedError")
        for seed in [0, 4294967295, 7]:
            if not page.locator("#scenario").evaluate("node => node.open"):
                page.click("#seedSummary")
            page.fill("#seedInput", str(seed))
            page.click("#seedStart")
            assert json.loads(page.input_value("#record")) == {"scenario": {"seed": seed, "actions": []}}
            assert page.inner_text("#seedSummary") == "シード値 · " + str(seed)
            for key in ["Space", "ArrowDown"]:
                assert page.inner_text("#time") == "ターン 0"
                rows = page.evaluate("""Array.from({length:9},(_,y)=>Array.from({length:15},
                    (_,x)=>String.fromCharCode(api.tile(x,y))).join(''))""")
                assert rows == replay("", seed)[0]["state"]["map"]
                page.keyboard.press(key)
                assert page.inner_text("#time") == "ターン 1"
                page.click("#restart")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.click("#reportTitle")
        page.locator("#surroundings").filter(has_text="2列 2行").wait_for()
        assert "左 壁" in page.inner_text("#surroundings")
        assert page.inner_text("#targets").count("電池") == 3
        page.click("#lang")
        assert "Left wall" in page.inner_text("#surroundings")
        assert "locked exit" in page.inner_text("#targets")
        page.get_by_role("button", name="Down", exact=True).click()
        for key in ["ArrowDown", "ArrowRight", "ArrowRight"]:
            page.keyboard.press(key)
        assert "column 4 row 4" in page.inner_text("#surroundings")
        assert page.inner_text("#targets").count("cell") == 2
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        # A local routed origin provides storage while the browser stays offline.
        page.route("https://kiln.test/", lambda route: route.fulfill(
            body=Path("build/play.html").read_text(), content_type="text/html"))
        page.goto("https://kiln.test/")
        page.click("#lang")
        page.click("#sound")
        page.press("#level", "ArrowLeft")
        page.reload()
        assert page.evaluate("ja && audio.levels.master===.69 && !audio.enabled")
        page.evaluate("localStorage.setItem('kilnshift.v1.volume','999')")
        page.reload()
        assert page.evaluate("ja && audio.levels.master===.7")
        page.evaluate("() => {Storage.prototype.setItem=()=>{throw Error('quota')}}")
        page.click("#lang")
        page.press("#level", "ArrowRight")
        assert page.evaluate("!ja && audio.levels.master===.71")
        assert not errors, errors
        browser.close()
        print("All four native and browser traces match. Japanese narrow layout passed.")


def scenario_test():
    commands = [{"describe": True}]
    for route in CASES:
        actions = [ACTIONS["URDLWP".index(k)] for k in route]
        commands.append({"scenario": {"seed": 7, "actions": actions}})
    commands.append({"scenario": {"seed": 2**32-1, "actions": ["down"]}})
    for seed, actions in [(False, []), (2**32, []), (1, ["wait"]*257), (7, ["up", "fly"])]:
        commands.extend([{"scenario": {"seed": seed, "actions": actions}}, {"inspect": True}])
    commands.extend([{"reset": 2**32-1}, {"act": "down"}])
    output = subprocess.check_output([sys.executable, "agent.py"], text=True,
        input="".join(json.dumps(c)+"\n" for c in commands))
    replies = iter(map(json.loads, output.splitlines()))
    info = next(replies)
    assert info["scenario_limit"] == 256 and info["state_fields"] == FIELDS + ["map"]
    for route in CASES:
        frames = replay(route)
        blocked = [i for i, f in enumerate(frames[1:]) if "error" in f]
        assert next(replies) == {"state": frames[-1]["state"], "blocked": blocked, "seed": 7}
    saved = next(replies)["state"]
    for _ in range(4):
        assert "error" in next(replies) and next(replies)["state"] == saved
    assert next(replies)["state"]["turn"] == 0
    assert next(replies)["state"] == saved
    print("Seeded scenarios match individual actions and invalid requests preserve state.")


def check_trace():
    for seed, route in [(7, WIN + "W"), (7, "W"*40), (0, ""), (2**32-1, "PULD"*64)]:
        actions = [ACTIONS["URDLWP".index(k)] for k in route]
        commands = [{"trace": {"seed": seed, "actions": actions}},
                    {"trace": {"seed": 1, "actions": ["right", "bad"]}}, {"inspect": True}]
        lines = subprocess.check_output([sys.executable, "agent.py"], text=True,
            input="".join(json.dumps(c)+"\n" for c in commands))
        trace, error, current = map(json.loads, lines.splitlines())
        frames = replay(route, seed)
        assert trace["seed"] == seed and trace["frames"] == [f["state"] for f in frames]
        assert trace["blocked"] == [i for i, f in enumerate(frames[1:]) if "error" in f]
        assert error["index"] == 1 and current["state"] == frames[-1]["state"]


check_trace()


def check_legal():
    commands = []
    prefixes = ["", "P", "DDRRR", "W"*40, WIN]
    for route in prefixes:
        setup = {"scenario": {"seed": 7, "actions": [ACTIONS["URDLWP".index(k)] for k in route]}}
        commands.extend([setup, {"legal": True}, {"inspect": True}])
        for action in ACTIONS:
            commands.extend([setup, {"act": action}])
    output = subprocess.check_output([sys.executable, "agent.py"], text=True,
        input="".join(json.dumps(c)+"\n" for c in commands))
    replies = iter(map(json.loads, output.splitlines()))
    for route in prefixes:
        state = next(replies)["state"]
        legal = next(replies)["legal"]
        assert next(replies)["state"] == state
        if not route:
            assert legal == ["right", "down", "wait", "pulse"]
        if state["status"] != "playing":
            assert legal == []
        for action in ACTIONS:
            assert next(replies)["state"] == state
            assert ("error" not in next(replies)) == (action in legal)


check_legal()
# Forecast against actual wait inputs, including lethal hits and terminal frames.
for prefix in ("", "DDRRR", "DDRRRP"):
    states = [f["state"] for f in replay(prefix + "W"*45)][len(prefix):]
    assert any(s["wait_damage"] for s in states)
    for before, after in zip(states, states[1:]):
        assert before["wait_damage"] == before["hp"] - after["hp"]
    assert states[-1]["status"] == "caught" and states[-1]["wait_damage"] == 0

# A pulse on an even turn skips that phase. On an odd turn it skips the next.
for route, expected in [("WPUWW", [2,1,2,2,1,2]), ("PWWW", [2,3,2,1,2])]:
    states = [frame["state"] for frame in replay(route)]
    assert [s["drone_eta"] for s in states] == expected
    positions = [(s["d1x"], s["d1y"], s["d2x"], s["d2y"]) for s in states]
    assert len(set(positions[:-1])) == 1 and positions[-1] != positions[0]
assert all(replay(route)[-1]["state"]["drone_eta"] == 0 for route in CASES[:2])
scenario_test()
win = replay(WIN)
assert win == replay(WIN)
assert win[-1]["state"]["status"] == "escaped" and win[-1]["state"]["hp"] == 3
assert replay(CASES[1])[-1]["state"]["status"] == "caught"
pulse = replay(CASES[2])
assert pulse[0]["state"]["map"][3][7] == "+" and pulse[-1]["state"]["map"][3][7] == "."
assert pulse[11]["error"] == "blocked" and pulse[11]["reason"] == "charging"
assert replay(WIN+"W")[-1]["reason"] == "finished"
# Reject duplicate operations and nested parameters without consuming a turn.
malformed = [
    b'{"act":"down","act":"wait"}',
    b'{"scenario":{"seed":0,"seed":7,"actions":[]}}',
    b'\xff',
    b' ' * (MAX_LINE_BYTES * 3) + b'{"act":"down"}',
]
stream = b"\n".join([b'{"act":"down"}', *malformed, b'{"inspect":true}'])
responses = subprocess.check_output([sys.executable, "agent.py"], input=stream).splitlines()
first, *errors, last = map(json.loads, responses)
assert first == last and first["state"]["turn"] == 1
assert [x["error"] for x in errors] == ["invalid JSON"]*3 + ["line too long"]
bad = subprocess.check_output([sys.executable, "agent.py"],
    input='bad\n{"act":"fly"}\n{"reset":-1}\n{"inspect":true}\n', text=True)
results = list(map(json.loads, bad.splitlines()))
assert all("error" in r for r in results[:3]) and results[-1]["state"]["turn"] == 0
print("Native replay, escape, defeat, collisions, crate, cooldown and invalid command checks passed.")
if "--web" in sys.argv:
    web_test()
