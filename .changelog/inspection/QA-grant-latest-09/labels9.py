"""labels9.py <scripts dir> <script>: run its --selftest in process with hook_wire.check wrapped; print every label (ok/MISS)."""
import importlib.util, os, sys
from pathlib import Path
S = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(S))
import hook_wire
orig = hook_wire.check
def check(cases, *a, **k):
    for ok, label in cases:
        print(("ok   " if ok else "MISS ") + label, file=sys.stderr)
    return orig(cases, *a, **k)
hook_wire.check = check
spec = importlib.util.spec_from_file_location("m", S / sys.argv[2]); m = importlib.util.module_from_spec(spec)
sys.argv = [str(S / sys.argv[2]), "--selftest"]; spec.loader.exec_module(m)
m.selftest()
