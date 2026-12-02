"""one9.py <scripts dir> <part> <name>: one picker read and one match, timed."""
import importlib.util, os, sys, time
from pathlib import Path
S = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(S))
os.environ.setdefault("REGENCY_HOOK_STATE", os.environ["TMPDIR"] + "/st"); os.environ.setdefault("REGENCY_JUDGE_HOME", os.environ["TMPDIR"] + "/jh")
spec = importlib.util.spec_from_file_location("hh", S / "hook-hazard.py"); hh = importlib.util.module_from_spec(spec); spec.loader.exec_module(hh)
t = time.monotonic(); pick = hh.picker("v/" + sys.argv[2], dot=True); r = time.monotonic() - t
t = time.monotonic(); m = pick(sys.argv[3]); d = time.monotonic() - t
print(f"read={r:.3f}s match={d:.3f}s -> {m}")
