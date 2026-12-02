"""diff8.py <scripts dir> <work dir> <n>: random glob parts; bash's own expansion (no option, and dotglob) in a folder holding
.git .github gitx a ^x x ] - against picker(part) and picker(part, dot=True). Prints each part where bash picks an entry the
reader does not (a leak), and counts the reader's extra picks."""
import importlib.util, os, random, subprocess, sys
from pathlib import Path
S, W, N = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3])
os.environ.setdefault("REGENCY_HOOK_STATE", str(W / "st")); os.environ.setdefault("REGENCY_JUDGE_HOME", str(W / "jh"))
sys.path.insert(0, str(S))
spec = importlib.util.spec_from_file_location("hh", S / "hook-hazard.py"); hh = importlib.util.module_from_spec(spec); spec.loader.exec_module(hh)
box = W / "box"; box.mkdir(parents=True, exist_ok=True)
ENTRIES = [".git", ".github", "gitx", "a", "^x", "x", "]", "-", ".a", "G"]
for e in ENTRIES:
    (box / e).mkdir(exist_ok=True)
alpha = list("*?[]!^-.gitxa") + ["[:alpha:]", "[:punct:]", "[=g=]", "[.g.]", "[:lower:]", "[:upper:]"]
random.seed(int(os.environ.get("SEED", "8")))
parts = set()
while len(parts) < N:
    p = "".join(random.choice(alpha) for _ in range(random.randint(1, 7)))
    if hh.GLOB.search(p) and not p.startswith(("#", "-", "!")):
        parts.add(p)
parts = sorted(parts)
script = "cd " + str(box) + "\n" + "".join(f"printf '%s\\0' {p}; printf '\\1\\0'\n" for p in parts)
def run(opts):
    out = subprocess.run(["bash", "--norc", "--noprofile", *opts, "-s"], input=script, capture_output=True, text=True).stdout
    groups, cur = [], []
    for w in out.split("\0"):
        if w == "\1":
            groups.append(cur); cur = []
        elif w:
            cur.append(w)
    return groups
for opts, dot in (([], False), (["-O", "dotglob"], True)):
    got = run(opts); leaks = extra = 0
    assert len(got) == len(parts), (len(got), len(parts))
    for p, words in zip(parts, got):
        pick = hh.picker("d/" + p) if not dot else (lambda e, f=hh.picker("d/" + p): f(e) or (e == ".git" and False))
        bash = {w for w in words if w in ENTRIES} if words != [p] or p in ENTRIES else set()
        mine = {e for e in ENTRIES if pick(e)}
        if bash - mine:
            leaks += 1
            if leaks <= 15: print(f"LEAK {'dotglob' if dot else 'plain  '} {p!r}: bash picks {sorted(bash - mine)}")
        extra += bool(mine - bash)
    print(f"{'dotglob' if dot else 'plain'}: {len(parts)} parts, {leaks} where bash picks more, {extra} where the reader picks more")
