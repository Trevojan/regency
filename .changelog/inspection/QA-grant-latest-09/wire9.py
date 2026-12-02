"""wire9.py <scripts dir> <fixture dir> <python> <sid> <timeout> <cmd>...: each command fed to hook-hazard.py as a real process on
stdin (PreToolUse Bash, cwd proj); prints verdict and wall time. A run past <timeout> is killed and reported TIMEOUT."""
import json, os, subprocess, sys, time
from pathlib import Path
S, D, PY, SID, TO = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3], sys.argv[4], float(sys.argv[5])
env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
env.update(REGENCY_HOOK_STATE=str(D / "state"), REGENCY_JUDGE_HOME=str(D / "home"), CLAUDE_PROJECT_DIR=str(D / "proj"),
           PYTHONDONTWRITEBYTECODE="1")
for k in ("REGENCY_JD", "CLAUDE_PLUGIN_DATA"): env.pop(k, None)
for cmd in sys.argv[6:]:
    ev = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": SID, "cwd": str(D / "proj"), "tool_input": {"command": cmd}}
    t = time.monotonic()
    try:
        r = subprocess.run([PY, str(S / "hook-hazard.py")], input=json.dumps(ev), capture_output=True, text=True, env=env, timeout=TO)
        dt = time.monotonic() - t
        try:
            v = json.loads(r.stdout).get("hookSpecificOutput", {}).get("permissionDecision", "allow") if r.stdout.strip() else "allow"
        except Exception:
            v = "BADOUT:" + r.stdout[:60]
        if r.returncode: v += f" rc={r.returncode} {r.stderr.strip()[-120:]}"
    except subprocess.TimeoutExpired:
        dt, v = time.monotonic() - t, "TIMEOUT"
    print(f"{dt:7.2f}s {v:6} :: {cmd[:110]}", flush=True)
