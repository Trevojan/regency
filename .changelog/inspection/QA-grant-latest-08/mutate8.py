"""mutate8.py <base dir with scripts/ and library/> <work dir> [label prefix...]: QA-07's mutations (mutate7.py's table, read
from the inspection folder) plus attempt 8's, each in a fresh copy; report the hook-hazard, judge and hook-judge tails and MISS lines."""
import os, shutil, subprocess, sys, runpy
from pathlib import Path
BASE, WORK = Path(sys.argv[1]), Path(sys.argv[2]); ONLY = sys.argv[3:]
H, J = "hook-hazard.py", "judge.py"
src = Path("/home/user/regency/.changelog/inspection/QA-grant-latest-07/mutate7.py").read_text()
M7 = {}
exec(src[src.index("M = {"):src.index("env = {")].replace("M = {", "M7 = {", 1), {"H": H, "J": J}, ns := {})
M = dict(ns["M7"])
M["G7 picker: dot names matched by any wildcard"] = (H, '        plain = part[:1] == "." or entry[:1] != "."', "        plain = True")
M.update({
 "K1 own_git: no glob option read (dot=False)": (H, "p, pick = resolve(a, here), picker(a, dot=True)", "p, pick = resolve(a, here), picker(a)"),
 "K2 picker: dot ignored": (H, "return bool((plain or dot) and bash.fullmatch(entry))", "return bool(plain and bash.fullmatch(entry))"),
 "K3 picker: no bash reading (fnmatch only)": (H, "return bool((plain or dot) and bash.fullmatch(entry)) or (plain and fnmatch.fnmatchcase(entry, part))", "return bool((plain or dot) and fnmatch.fnmatchcase(entry, part))"),
 "K4 picker: no fnmatch reading (bash only)": (H, " or (plain and fnmatch.fnmatchcase(entry, part))", ""),
 "K5 bracket: '^' does not negate": (H, 'negate = part[start + 1:start + 2] in ("!", "^")', 'negate = part[start + 1:start + 2] in ("!",)'),
 "K6 bracket: nothing negates": (H, 'negate = part[start + 1:start + 2] in ("!", "^")', 'negate = False'),
 "K7 bracket: a class is no wider": (H, '        if close != -1:\n            wide, index = True, close + 2', '        if False:\n            wide, index = True, close + 2'),
 "K8 bracket: a reversed range is not wide": (H, "            wide = wide or low > high", "            wide = wide"),
 "K9 bracket: a ']' first closes it": (H, 'if part[index] == "]" and index > first:', 'if part[index] == "]" and index >= first:'),
 "K10 bash_pattern: no bracket read": (H, 'found = bracket(part, index) if part[index] == "[" else None', "found = None"),
 "K11 bash_pattern: '*' does not cross a dot": (H, '{"*": r"[\\s\\S]*", "?": r"[\\s\\S]"}', '{"*": r"[^.]*", "?": r"[\\s\\S]"}'),
 "K12 bash_pattern: '?' matches nothing": (H, '{"*": r"[\\s\\S]*", "?": r"[\\s\\S]"}', '{"*": r"[\\s\\S]*", "?": r"(?!)"}'),
 "K13 bracket: a range not run (ends only)": (H, 'members.append(f"{re.escape(low)}-{re.escape(high)}" if low <= high else "")', 'members.append(f"{re.escape(low)}{re.escape(high)}" if low <= high else "")'),
})
env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
for k in ("CLAUDE_PROJECT_DIR", "CLAUDE_PLUGIN_DATA", "REGENCY_JD", "REGENCY_HOOK_STATE", "REGENCY_JUDGE_HOME"):
    env.pop(k, None)
for label, (f, old, new) in M.items():
    if ONLY and not any(label.startswith(o + " ") for o in ONLY):
        continue
    d = WORK / label.split()[0]
    if d.exists(): shutil.rmtree(d)
    shutil.copytree(BASE / "scripts", d / "scripts"); shutil.copytree(BASE / "library", d / "library")
    t = (d / "scripts" / f).read_text(encoding="utf-8")
    if t.count(old) != 1:
        print(f"== {label}: PATTERN COUNT {t.count(old)}", flush=True); continue
    (d / "scripts" / f).write_text(t.replace(old, new), encoding="utf-8")
    print(f"== {label}", flush=True)
    for s in ("hook-hazard", "judge", "hook-judge"):
        r = subprocess.run([sys.executable, f"scripts/{s}.py", "--selftest"], cwd=d, capture_output=True, text=True, env=env, timeout=900)
        miss = [l[6:] for l in r.stdout.splitlines() if l.startswith("MISS")]
        tail = (r.stdout.strip().splitlines() or [r.stderr.strip()[-150:]])[-1]
        print(f"   {s}: {tail[:90]}", flush=True)
        for m in miss: print(f"      MISS {m[:170]}", flush=True)
