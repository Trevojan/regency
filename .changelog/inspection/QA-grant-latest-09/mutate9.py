"""mutate9.py <base dir> <work dir> [labels...]: attempt 9's mutations on hook-hazard.py, each in a fresh copy; the self-test tail and MISS lines."""
import os, shutil, subprocess, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
BASE, WORK = Path(sys.argv[1]), Path(sys.argv[2]); ONLY = sys.argv[3:]
H = "hook-hazard.py"
M = {
 "N26m backtracking bash reading restored (one [\\s\\S]* per '*', fullmatch)": ("        return bool((plain or dot) and bash_matches(bash, entry)) or",
     "        return bool((plain or dot) and re.fullmatch(r'[\\s\\S]*'.join(r[0].pattern for r in bash[0]), entry)) or"),
 "K13 bracket: a range not run (ends only)": ('members.append(f"{re.escape(low)}-{re.escape(high)}" if low <= high else "")', 'members.append(f"{re.escape(low)}{re.escape(high)}" if low <= high else "")'),
 "T1 picks: no deadline check per name": ("        in_time(deadline)\n        plain =", "        plain ="),
 "T2 picker: no deadline check before the read": ("    in_time(deadline)\n    if len(part) > PART_READ:", "    if len(part) > PART_READ:"),
 "T3 picker: no PART_READ cap": ("    if len(part) > PART_READ:\n        raise OutOfTime\n", ""),
 "T4 bracket: no dead-end memo": ("        if index > first and index in dead:\n            break", "        if False:\n            break"),
 "T5 own_git: out of time reads as not reaching (toward allow)": ("        except OutOfTime:\n            out.append(None)\n            continue", "        except OutOfTime:\n            continue"),
 "T6 reached: out of time reads as nothing found (toward allow)": ("        except OutOfTime:\n            found = None", "        except OutOfTime:\n            found = []"),
 "T7 bash_matches: middle run only at its start (narrower)": ("        found = pattern.search(entry, start, end)", "        found = pattern.match(entry, start, end)"),
 "T8 bash_matches: need >= len (narrower)": ("    if need > len(entry):", "    if need >= len(entry):"),
 "T9 bash_matches: head not checked (wider)": ("    if not head.match(entry):\n        return False\n", ""),
 "T10 bash_matches: tail anywhere after (wider)": ("    return bool(tail.match(entry, end))", "    return bool(tail.search(entry, start))"),
 "T11 bash_matches: tail at start (narrower)": ("    return bool(tail.match(entry, end))", "    return bool(tail.match(entry, start))"),
 "T12 bash_matches: always False (bash half gone)": ('    runs, need = reading\n', '    return False\n    runs, need = reading\n'),
 "T13 bash_matches: middle search unbounded on the right (wider)": ("        found = pattern.search(entry, start, end)", "        found = pattern.search(entry, start)"),
 "T14 bash_pattern: '?' read as nothing (narrower)": ('{"?": r"[\\s\\S]"}.get(', '{"?": r"(?!)"}.get('),
 "T15 in_time never raises": ("        raise OutOfTime\n\n\nPART_READ", "        pass\n\n\nPART_READ"),
}
env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
for k in ("CLAUDE_PROJECT_DIR", "CLAUDE_PLUGIN_DATA", "REGENCY_JD", "REGENCY_HOOK_STATE", "REGENCY_JUDGE_HOME"): env.pop(k, None)
env["PYTHONDONTWRITEBYTECODE"] = "1"
def one(item):
    label, (old, new) = item
    d = WORK / label.split()[0]
    if d.exists(): shutil.rmtree(d)
    shutil.copytree(BASE / "scripts", d / "scripts"); shutil.copytree(BASE / "library", d / "library")
    t = (d / "scripts" / H).read_text(encoding="utf-8")
    if t.count(old) != 1:
        return f"== {label}: PATTERN COUNT {t.count(old)}"
    (d / "scripts" / H).write_text(t.replace(old, new), encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, f"scripts/{H}", "--selftest"], cwd=d, capture_output=True, text=True, env=env, timeout=900)
        out = r.stdout
        miss = [l[6:] for l in out.splitlines() if l.startswith("MISS")]
        tail = (out.strip().splitlines() or [r.stderr.strip()[-200:]])[-1]
    except subprocess.TimeoutExpired:
        miss, tail = [], "TIMEOUT 900s"
    return "\n".join([f"== {label}", f"   {tail[:120]}"] + [f"      MISS {m[:170]}" for m in miss])
items = [(k, v) for k, v in M.items() if not ONLY or k.split()[0] in ONLY]
with ThreadPoolExecutor(6) as ex:
    for res in ex.map(one, items):
        print(res, flush=True)
