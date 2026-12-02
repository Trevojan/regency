"""fuzz8.py <scripts dir>: random glob parts through bash_pattern; count re.error and other exceptions."""
import importlib.util, random, re, sys, os
from pathlib import Path
S = Path(sys.argv[1]); sys.path.insert(0, str(S))
os.environ.setdefault("REGENCY_HOOK_STATE", os.environ["TMPDIR"] + "/st"); os.environ.setdefault("REGENCY_JUDGE_HOME", os.environ["TMPDIR"] + "/jh")
spec = importlib.util.spec_from_file_location("hh", S / "hook-hazard.py"); hh = importlib.util.module_from_spec(spec); spec.loader.exec_module(hh)
alpha = list("[]!^-:=.*?ag\\z]") + ["[:alpha:]", "[=g=]", "[.a.]", "[:", ":]"]
random.seed(8); bad = {}
for n in range(200000):
    part = "".join(random.choice(alpha) for _ in range(random.randint(1, 9)))
    try:
        hh.picker("x/" + part)(".git") if hh.GLOB.search(part) else hh.bash_pattern(part)
    except Exception as e:
        bad.setdefault(type(e).__name__ + ": " + str(e)[:60], []).append(part)
for k, v in bad.items(): print(len(v), k, v[:5])
print("done", sum(map(len, bad.values())), "errors")
