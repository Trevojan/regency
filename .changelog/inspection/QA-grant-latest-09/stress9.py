"""stress9.py <scripts dir>: for adversarial glob parts, the time of one part read (picker) and of the slowest single name
match (pick(name)) over adversarial names; parts capped by PART_READ. Prints the worst."""
import importlib.util, os, sys, time
from pathlib import Path
S = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(S))
os.environ.setdefault("REGENCY_HOOK_STATE", os.environ["TMPDIR"] + "/st"); os.environ.setdefault("REGENCY_JUDGE_HOME", os.environ["TMPDIR"] + "/jh")
spec = importlib.util.spec_from_file_location("hh", S / "hook-hazard.py"); hh = importlib.util.module_from_spec(spec); spec.loader.exec_module(hh)
N = getattr(hh, "PART_READ", 4096)
parts = {
 "[*4096": "[" * N, "[!*2048": "[!" * (N // 2), "[[:*1365": "[[:" * (N // 3), "[a-*1365": "[a-" * (N // 3),
 "*a*2048": "*a" * (N // 2), "*?*2048": "*?" * (N // 2), "*[a]*1024": "*[a]" * (N // 4), "a*b... 2048": "a*" * (N // 2),
 "*[!b]*1024": "*[!b]" * (N // 4), "?*4095": "?" * (N - 1) + "*", "*a*12 b": "*a" * 12 + "*b", "*a*30 b": "*a" * 30 + "*b",
 "*a*200 b": "*a" * 200 + "*b", "[[:alpha:]]*... 372": "*[[:alpha:]]" * (N // 12), "*[:*1365": "*[:" * (N // 3),
 "[]*2048": "[]" * (N // 2), "*.*.*1365": "*.*" * (N // 3), "[*[ mix": ("[*" * (N // 2)), "*[a-z]?*": "*[a-z]?" * (N // 7),
}
names = ["a" * 255, "a" * 254 + "b", "ab" * 127, ".git", "a" * 120, "[" * 255, "a" * 200 + "c" * 55]
worst = (0, "", "")
for label, p in ((k, v[:N]) for k, v in parts.items()):
    t = time.monotonic(); pick = hh.picker("v/" + p, dot=True); tr = time.monotonic() - t
    wm, wn = 0, ""
    for n in names:
        t = time.monotonic(); pick(n); d = time.monotonic() - t
        if d > wm: wm, wn = d, n[:12]
    print(f"{label:22} len={len(p):5} read={tr:7.3f}s worst-match={wm:7.3f}s ({wn}...)", flush=True)
