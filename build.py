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
Path("build").mkdir(exist_ok=True)
floor = Path("floor.txt").read_bytes()
compiler = os.environ.get("CXX", "c++")
common = ["-std=c++20", "-Wall", "-Wextra", "-Werror", "-I"+str(engine/"include")]
subprocess.run([compiler, *common, "validate_floor.cpp", "-o", "build/validate_floor"], check=True)
if subprocess.run(["build/validate_floor"], input=floor).returncode:
    sys.exit(1)
rows = floor.decode("ascii").splitlines()
Path("build/floor.inc").write_text("\n".join(map(json.dumps, rows)))
flags = [*common, "-O2", "-g0", "-Ibuild", "game.cpp"]
subprocess.run([compiler, *flags, "-fPIC", "-shared", "-o", "build/game.so"], check=True)
if "--web" in sys.argv:
    subprocess.run([os.environ.get("ZIG","zig"), "c++", "-target", "wasm32-freestanding", "-nostdlib", "-s",
                    "-fno-exceptions", "-fno-rtti", "-Wl,--no-entry", "-Wl,--export=act", "-Wl,--export=block_reason", "-Wl,--export=reset", "-Wl,--export=read_state", "-Wl,--export=tile", *flags,
                    "-o", "build/game.wasm"], check=True)
    blob = base64.b64encode(Path("build/game.wasm").read_bytes()).decode()
    adapter = (engine / "web/presentation.js").read_text()
    page = Path("view.html").read_text().replace("WASM_BYTES", blob)
    Path("build/play.html").write_text(page.replace("RIVET_PRESENTATION", adapter))
