"""Build the native simulation and optionally the offline browser edition."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent
os.chdir(root)
engine = Path(os.environ.get("RIVET_ROOT", "../RivetStep"))
if not (engine / "include/rivet/grid.hpp").is_file():
    sys.exit("Missing RivetStep. Set RIVET_ROOT or clone it beside KilnShift.")
rows = Path("floor.txt").read_text().splitlines()
tiles = "".join(rows)
if (len(rows) != 9 or any(len(r) != 15 for r in rows) or set(tiles) - set("#.@*+DE")
        or [tiles.count(c) for c in "@*DE"] != [1, 3, 2, 1]):
    sys.exit("Invalid floor.txt. Expected 15x9, one @, three *, two D and one E.")
Path("build").mkdir(exist_ok=True)
Path("build/floor.inc").write_text("\n".join(map(json.dumps, rows)))
flags = ["-std=c++20", "-Wall", "-Wextra", "-Werror", "-O2", "-g0", "-Ibuild", "-I"+str(engine/"include"), "game.cpp"]
subprocess.run([os.environ.get("CXX","c++"), *flags, "-fPIC", "-shared", "-o", "build/game.so"], check=True)
if "--web" in sys.argv:
    subprocess.run([os.environ.get("ZIG","zig"), "c++", "-target", "wasm32-freestanding", "-nostdlib", "-s",
                    "-fno-exceptions", "-fno-rtti", "-Wl,--no-entry", "-Wl,--export=act", "-Wl,--export=reset", "-Wl,--export=read_state", "-Wl,--export=tile", *flags,
                    "-o", "build/game.wasm"], check=True)
    blob = base64.b64encode(Path("build/game.wasm").read_bytes()).decode()
    adapter = (engine / "web/presentation.js").read_text()
    page = Path("view.html").read_text().replace("WASM_BYTES", blob)
    Path("build/play.html").write_text(page.replace("RIVET_PRESENTATION", adapter))
