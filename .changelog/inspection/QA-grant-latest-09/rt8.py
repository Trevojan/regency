"""rt8.py <scripts dir> <dir> <scope> [wt]: for each act, a fresh fx8 fixture (or a linked worktree of it with 'wt'); the
proposal under 'delete **' (session a), recorded as given but 'for <scope>' (session/repo/machine/<dir>/named/JD.md), then the act
again in a session holding 'delete **', in a fresh session, and a neighbour act the grant must not open."""
import importlib.util, os, re, subprocess, sys
from pathlib import Path
S, D, SCOPE = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3]; WT = "wt" in sys.argv[4:]
ACTS = [("rm -rf *", "rm -rf ../out"), ("rm -rf .[^.]*", "rm -rf ../out"), ("shopt -s dotglob; rm -rf *", "rm -rf ../out"),
        ("GLOBIGNORE=x; rm -rf *", "rm -rf ../out"), ("rm -rf [.]git", "rm -rf ../out"), ("rm -rf ????", "rm -rf ../out"),
        ("rm -rf */objects", "rm -rf ../out"), ("find * -delete", "rm -rf ../out"), ("cd src && rm -rf ../*", "rm -rf ../out"),
        ("rm -rf .[[:alpha:]]*", "rm -rf ../out"), ("Remove-Item -Recurse -Force *", "rm -rf ../out"), ("rm -rf *.*", "rm -rf ../out")]
env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
for n, (act, other) in enumerate(ACTS):
    d = D / f"rt{n}"
    subprocess.run([sys.executable, "-I", str(Path(__file__).parent / "fx8.py"), str(S), str(d)], check=True, capture_output=True, env=env)
    proj = d / "proj"
    if WT:  # a linked worktree whose .git is a file; grants recorded for it
        subprocess.run(["git", "-C", str(proj), "worktree", "add", "-q", str(d / "wt")], check=True, capture_output=True, env=env)
        proj = d / "wt"; (proj / "src").mkdir(exist_ok=True)
    (d / "out").mkdir(exist_ok=True)
    os.environ.update(REGENCY_HOOK_STATE=str(d / "state"), REGENCY_JUDGE_HOME=str(d / "home"), CLAUDE_PROJECT_DIR=str(proj), HOME=str(d / "hm"))
    sys.path.insert(0, str(S))
    for m in [k for k in sys.modules if k in ("judge", "hh", "hook_wire", "guard_push")]: del sys.modules[m]
    import judge
    spec = importlib.util.spec_from_file_location("hh", S / "hook-hazard.py"); hh = importlib.util.module_from_spec(spec); spec.loader.exec_module(hh)
    for sid in ("z", "y"):
        judge.record({"session_id": sid}, proj, "delete ** -- probe", "Regent: message")
    def v(cmd, sid):
        tool = "PowerShell" if cmd.startswith("Remove-Item") else "Bash"
        out = hh.respond({"hook_event_name": "PreToolUse", "tool_name": tool, "session_id": sid, "cwd": str(proj), "tool_input": {"command": cmd}})
        r = (out or {}).get("hookSpecificOutput", {})
        return r.get("permissionDecision", "allow"), r.get("permissionDecisionReason", "")
    first, why = v(act, "z")
    m = re.search(r"proposes 'grant: (.*) for session -- <why>'", why)
    if not m:
        print(f"{first:5} NO PROPOSAL :: {act} :: {why[-120:]}"); continue
    scope = SCOPE if SCOPE in ("session", "repo", "machine") else str(d / "named" / "JD.md")
    try:
        gid = judge.record({"session_id": "y"}, proj, f"{m.group(1)} for {scope} -- as proposed", "Regent: message")
    except Exception as e:
        print(f"RECORD FAILED {type(e).__name__}: {e} :: {act}"); continue
    again, _ = v(act, "y"); other_v, _ = v(other, "y")
    judge.record({"session_id": "x"}, proj, "delete ** -- probe", "Regent: message"); fresh, _ = v(act, "x")
    print(f"{first:5} -> granted {str(gid[0])[:8]:8} -> {again:5} (fresh session {fresh:5}) | neighbour {other_v:5} {other!r} :: {act}  [{m.group(1).replace(str(d), '<D>')}]")
