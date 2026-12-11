"""Run one Premiere build step through the bridge, in batches.

Usage: run_premiere.py <step> [batch]
  <step>  premiere/<step>.jsx; its rows come from premiere/data/<step>.json (key "rows", optional)
  batch   rows per bridge call (default: all rows in one call)
Each call runs lib.jsx + "var D=<data>, LO, HI" + the step body; the step returns a JSON string.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
P = os.path.join(W, "premiere")


def call(code, timeout=600):
    r = subprocess.run(["node", os.path.join(HERE, "pp.cjs"), "eval", code, str(timeout)], capture_output=True, text=True)
    try:
        res = json.loads(r.stdout)
    except ValueError:
        raise SystemExit(f"bridge error: {r.stdout[-400:]} {r.stderr[-400:]}")
    if not res.get("success"):
        raise SystemExit(f"step failed: {res.get('error') or res}")
    out = res["result"]["result"] if isinstance(res.get("result"), dict) else res.get("result")
    return json.loads(out) if isinstance(out, str) and out[:1] in "{[" else out


def main():
    step = sys.argv[1]
    batch = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    lib = open(os.path.join(P, "lib.jsx"), encoding="utf-8").read()
    body = open(os.path.join(P, step + ".jsx"), encoding="utf-8").read()
    data = os.path.join(P, "data", step + ".json")
    n = len(json.load(open(data, encoding="utf-8")).get("rows", [])) if os.path.exists(data) else 0
    lo = 0
    while True:
        hi = n if not batch else min(n, lo + batch)
        head = f'var D=loadJSON("{data}");var LO={lo},HI={hi};\n' if os.path.exists(data) else "var D={};var LO=0,HI=0;\n"
        res = call(lib + "\n" + head + "(function(){\n" + body + "\n})();")
        print(f"{step} [{lo}:{hi}] {json.dumps(res, ensure_ascii=False)[:300]}", flush=True)
        if not batch or hi >= n:
            break
        lo = hi


if __name__ == "__main__":
    main()
