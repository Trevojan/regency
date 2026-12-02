"""equiv9.py <new scripts> <old scripts> <n> <seed>: random glob parts; (1) the old regex's pattern text against the new runs joined
by [\s\S]* (the dead-end memo reads every bracket as before); (2) old fullmatch against new bash_matches over random names."""
import importlib.util, os, random, sys, re
from pathlib import Path
def load(d, name):
    d = Path(d).resolve(); sys.path.insert(0, str(d))
    spec = importlib.util.spec_from_file_location(name, d / "hook-hazard.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    sys.path.remove(str(d)); return m
os.environ.setdefault("REGENCY_HOOK_STATE", os.environ["TMPDIR"] + "/st"); os.environ.setdefault("REGENCY_JUDGE_HOME", os.environ["TMPDIR"] + "/jh")
new, old = load(sys.argv[1], "hnew"), load(sys.argv[2], "hold")
N, seed = int(sys.argv[3]), int(sys.argv[4]); random.seed(seed)
alpha = list("*?[]!^-.:=agit") + ["[:alpha:]", "[:", ":]", "[=g=]", "[.a.]", "\n", "]", "*", "*"]
ealpha = list("agit.-^]![*?:=") + ["\n", "b"]
text_diff = match_diff = 0; ex = {}
for n in range(N):
    part = "".join(random.choice(alpha) for _ in range(random.randint(1, 12)))
    try:
        o = old.bash_pattern(part); r = new.bash_pattern(part)
    except Exception as e:
        ex.setdefault(type(e).__name__ + str(e)[:50], part); continue
    joined = r"[\s\S]*".join(p.pattern for p, _ in r[0])
    if joined != o.pattern:
        text_diff += 1
        if text_diff <= 5: print("TEXT", repr(part), repr(o.pattern), repr(joined))
    for _ in range(25):
        e = "".join(random.choice(ealpha) for _ in range(random.randint(0, 10)))
        a, b = bool(o.fullmatch(e)), new.bash_matches(r, e)
        if a != b:
            match_diff += 1
            if match_diff <= 5: print("MATCH", repr(part), repr(e), "old", a, "new", b)
print(f"seed {seed}: {N} parts, {text_diff} pattern-text differences, {match_diff} match differences over {N*25} pairs; exceptions {ex}")
