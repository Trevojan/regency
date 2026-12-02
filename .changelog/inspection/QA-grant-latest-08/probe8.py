"""probe8.py <scripts dir> <fixture dir> <lines file> [sids]: each line 'cwd-rel<TAB>command' fed to hook-hazard's respond in
process, cwd the fixture's proj (or the folder named), under each session (default a); prints one verdict per session."""
import importlib.util, os, sys
from pathlib import Path
S, D, L = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3])
SIDS = (sys.argv[4] if len(sys.argv) > 4 else "a").split(",")
os.environ.update(REGENCY_HOOK_STATE=str(D / "state"), REGENCY_JUDGE_HOME=str(D / "home"), CLAUDE_PROJECT_DIR=str(D / "proj"))
os.environ.pop("REGENCY_JD", None)
sys.path.insert(0, str(S))
spec = importlib.util.spec_from_file_location("hh", S / "hook-hazard.py"); hh = importlib.util.module_from_spec(spec); spec.loader.exec_module(hh)
for raw in L.read_text().splitlines():
    if not raw.strip() or raw.startswith("#"):
        print(raw); continue
    rel, cmd = raw.split("\t", 1) if "\t" in raw else (".", raw)
    cmd = cmd.replace("{P}", str(D / "proj"))
    tool = "PowerShell" if cmd.split()[0].lower() in ("remove-item", "ri") else "Bash"
    out = []
    for sid in SIDS:
        r = hh.respond({"hook_event_name": "PreToolUse", "tool_name": tool, "session_id": sid, "cwd": str(D / "proj" / rel),
                        "tool_input": {"command": cmd}})
        out.append((r or {}).get("hookSpecificOutput", {}).get("permissionDecision", "allow"))
    print(f"{' '.join(f'{v:5}' for v in out)} :: {rel}\t{cmd}")
