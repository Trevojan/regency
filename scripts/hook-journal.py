#!/usr/bin/env python3
"""hook-journal.py - the checkpoint journal: the latest actions, one JSON line each.

Writes <virtual>/checkpoints.jsonl in an adopted project (one with .shortcuts/.virtual/), keeping only
the latest KEEP lines ("latest actions only", method step generate-shortcuts). hook-resume.py reads the
last line back at SessionStart, so a fresh or compacted context resumes from a trace, not from memory.

Events recorded (all async except SessionEnd, none can block anything; R4.5: no Stop gate):
  PostToolUse        file writes inside the repository; shell commands only when they change git state or
                     are hazardous
  SubagentStart/Stop role agents entering and leaving
  TaskCreated/Completed  the task list moving
  PreCompact         the context is about to be compacted
  SessionEnd         the session closed

Line shape follows the OpenTelemetry GenAI semantic conventions (Development status), so the journal
can be shipped to any OTel backend unchanged:
  gen_ai.operation.name  execute_tool | invoke_agent
  gen_ai.conversation.id session id      gen_ai.agent.name  agent type, or "main"
  gen_ai.tool.name / gen_ai.tool.call.id
plus regency.event, regency.target (file or command head), regency.unit (M##.S##.T## when present).

Stages (issue #2, Sleepy Runs): every SubagentStart and SubagentStop also goes to <virtual>/stages.jsonl, trimmed
only past STAGES_KEEP lines, so a whole pass keeps where its time went. At SubagentStop the line carries the unit
named in the subagent's prompt and the tokens its own transcript reports (agent_transcript_path), each message
counted once; a transcript that cannot be read leaves the tokens out, never a zero.

Modes:  (no args) hook · --selftest · --tail [N] (print the last N lines of this project's journal)
        --stages [UNIT] (per subagent: role, unit, start, minutes, tokens; then per role; a unit prefix filters)
Pure standard library, Python 3.14+.
"""
import importlib.util
import datetime
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hook_wire as wire  # noqa: E402

_spec = importlib.util.spec_from_file_location("hook_hazard", HERE / "hook-hazard.py")
hazard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hazard)

JOURNAL = "checkpoints.jsonl"
KEEP = 200
STAGES = "stages.jsonl"
STAGES_KEEP = 5000
TRANSCRIPT_CAP = 64 * 1024 * 1024  # a larger transcript is not read: its tokens are left out
USAGE = (("input_tokens", "gen_ai.usage.input_tokens"), ("output_tokens", "gen_ai.usage.output_tokens"),
         ("cache_read_input_tokens", "gen_ai.usage.cache_read.input_tokens"),
         ("cache_creation_input_tokens", "gen_ai.usage.cache_creation.input_tokens"))
GIT_STATE = {"commit", "merge", "checkout", "switch", "branch", "tag", "stash", "reset", "rebase", "revert",
             "cherry-pick", "push", "pull", "am", "apply", "restore", "clean", "worktree"}


def git_verb(command):
    for seg in hazard.guard_push.segments(hazard.guard_push.data_only(command)):
        w = hazard.words(seg)
        if w and hazard.name(w[0]) == "git":
            j = 1
            while j < len(w) and w[j].startswith("-"):
                j += 2 if w[j] in hazard.guard_push.GIT_VALUE_OPTS else 1
            if j < len(w) and w[j] in GIT_STATE:
                return f"git {w[j]}"
    return None


def record(event, repo):
    """The journal line for this event, or None when the event is not worth a checkpoint."""
    name = event.get("hook_event_name")
    line = {"ts": wire.now(), "regency.event": name, "gen_ai.conversation.id": wire.session_key(event),
            "gen_ai.agent.name": event.get("agent_type") or "main"}
    if name == "PostToolUse":
        tool = event.get("tool_name")
        line.update({"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": tool,
                     "gen_ai.tool.call.id": event.get("tool_use_id")})
        if tool in wire.WRITE_TOOLS:
            p = wire.target_path(event)
            rel = wire.rel_posix(p, repo) if p else None
            if p and not rel:
                return None  # a file outside the repository (a commit message, memory, scratch) is not its work
            line["regency.target"] = rel
        elif tool in wire.SHELL_TOOLS:
            cmd = wire.tool_input(event).get("command", "")
            found = hazard.classify(cmd)
            verb = git_verb(cmd)
            if not (found or verb):
                return None
            line["regency.target"] = cmd.strip().splitlines()[0][:160] if cmd.strip() else None
            if found:
                line["regency.hazard"] = found[0]
        else:
            return None
    elif name in ("SubagentStart", "SubagentStop"):
        line.update({"gen_ai.operation.name": "invoke_agent", "regency.phase": name[8:].lower(),
                     "gen_ai.agent.id": event.get("agent_id")})
    elif name in ("TaskCreated", "TaskCompleted"):
        task = event.get("task") if isinstance(event.get("task"), dict) else event
        line["regency.target"] = str(task.get("subject") or task.get("task_subject") or task.get("title") or "")[:160]
    elif name == "PreCompact":
        line["regency.target"] = event.get("trigger") or "auto"
    elif name == "SessionEnd":
        line["regency.target"] = event.get("reason") or "other"
    else:
        return None
    unit = wire.units_in(line.get("regency.target"), json.dumps(wire.tool_input(event))[:2000])
    if unit:
        line["regency.unit"] = unit
    return {k: v for k, v in line.items() if v not in (None, "")}


def text_of(content):
    """The text of a transcript message's content: a string, or the text blocks of a list."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def transcript_reading(path):
    """(the unit named in the subagent's first prompt, its token totals, {} when it reports none) from its own
    transcript; (None, None) when the
    file cannot be read. Claude Code writes one line per content block, each repeating its message's usage, so a
    message id is counted once."""
    try:
        p = Path(os.path.expanduser(str(path)))
        if not p.is_file() or p.stat().st_size > TRANSCRIPT_CAP:
            return None, None
        raw = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except (OSError, ValueError):
        return None, None
    unit, seen, totals = None, set(), {}
    for text in raw:
        try:
            entry = json.loads(text)
        except ValueError:
            continue
        msg = entry.get("message") if isinstance(entry, dict) else None
        if not isinstance(msg, dict):
            continue
        if unit is None and entry.get("type") == "user":
            unit = wire.units_in(text_of(msg.get("content"))) or ""
        usage = msg.get("usage")
        if entry.get("type") != "assistant" or not isinstance(usage, dict):
            continue
        key = msg.get("id") or entry.get("uuid") or len(seen)
        if key in seen:
            continue
        seen.add(key)
        for src, dst in USAGE:
            if isinstance(usage.get(src), int):
                totals[dst] = totals.get(dst, 0) + usage[src]
    return unit or None, totals


def stage(event):
    """The stages line for a SubagentStart or SubagentStop, or None for any other event."""
    name = event.get("hook_event_name")
    if name not in ("SubagentStart", "SubagentStop"):
        return None
    line = {"ts": wire.now(), "regency.event": name, "regency.phase": name[8:].lower(),
            "gen_ai.conversation.id": wire.session_key(event), "gen_ai.agent.id": event.get("agent_id"),
            "gen_ai.agent.name": event.get("agent_type") or "main"}
    if name == "SubagentStop" and event.get("agent_transcript_path"):
        unit, totals = transcript_reading(event["agent_transcript_path"])
        line["regency.unit"] = unit
        line.update(totals or {})
    return {k: v for k, v in line.items() if v not in (None, "")}


def append(vdir, line, file=JOURNAL, keep=None):
    """Parallel async hooks append at once; the journal's lock orders them (hook_wire.holding). Without it the line
    is written anyway and the trim waits for a later write."""
    keep = KEEP if keep is None else keep
    j = vdir / file
    with wire.holding(j) as held:
        with open(j, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
        if held:
            lines = j.read_text(encoding="utf-8").splitlines()
            if len(lines) > keep + keep // 4:  # trim in batches, not on every write
                wire.atomic_write(j, "\n".join(lines[-keep:]) + "\n")


def last(vdir):
    j = vdir / JOURNAL if vdir else None
    if not j or not j.is_file():
        return None
    for raw in reversed(j.read_text(encoding="utf-8").splitlines()):
        try:
            return json.loads(raw)
        except ValueError:
            continue
    return None


def respond(event):
    repo = wire.event_repo(event)
    vdir = wire.virtual_dir(repo)
    if not vdir:
        return None
    line = record(event, repo)
    if line:
        append(vdir, line)
    line = stage(event)
    if line:
        append(vdir, line, STAGES, STAGES_KEEP)
    return None


def stage_rows(vdir, unit=None):
    """One row per subagent seen starting or stopping: its start and stop paired by agent id (a stop with no start,
    an id seen again, or a missing id each make a row of their own), filtered by a unit prefix when one is given."""
    j = vdir / STAGES if vdir else None
    rows, open_ = [], {}
    if not j or not j.is_file():
        return rows
    for raw in j.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(raw)
        except ValueError:
            continue
        aid = e.get("gen_ai.agent.id")
        if e.get("regency.phase") == "start":
            row = {"role": e.get("gen_ai.agent.name"), "id": aid, "start": e.get("ts"), "stop": None, "unit": None}
            rows.append(row)
            if aid:
                open_[aid] = row
        elif e.get("regency.phase") == "stop":
            row = open_.pop(aid, None) if aid else None
            if row is None:
                row = {"role": e.get("gen_ai.agent.name"), "id": aid, "start": None, "unit": None}
                rows.append(row)
            row["stop"] = e.get("ts")
            row["unit"] = e.get("regency.unit")
            for _, key in USAGE:
                if key in e:
                    row[key] = e[key]
    if unit:
        rows = [r for r in rows if r.get("unit") and (r["unit"] == unit or r["unit"].startswith(unit + "."))]
    return rows


def minutes(row):
    try:
        a, b = (datetime.datetime.fromisoformat(row[k]) for k in ("start", "stop"))
    except (TypeError, ValueError):
        return None
    return (b - a).total_seconds() / 60


def stages(unit=None):
    vdir = wire.virtual_dir(wire.repo_root(Path(os.getcwd())))
    rows = stage_rows(vdir, unit)
    if not rows:
        print(f"no subagent stages recorded in this project{' for ' + unit if unit else ''}")
        return 0
    io = USAGE[0][1], USAGE[1][1]

    def tok(r, k):
        return str(r[k]) if k in r else "-"

    print(f"{'role':<10} {'unit':<12} {'start':<25} {'min':>7} {'in':>10} {'out':>9}")
    per = {}
    for r in rows:
        m = minutes(r)
        shown = "open" if r.get("stop") is None else ("?" if m is None else f"{m:.1f}")
        print(f"{str(r.get('role'))[:10]:<10} {str(r.get('unit') or '-'):<12} {str(r.get('start') or '-'):<25} "
              f"{shown:>7} {tok(r, io[0]):>10} {tok(r, io[1]):>9}")
        t = per.setdefault(r.get("role"), {"n": 0, "min": 0.0, "timed": 0, io[0]: 0, io[1]: 0, "counted": 0})
        t["n"] += 1
        if m is not None:
            t["min"] += m
            t["timed"] += 1
        if io[0] in r or io[1] in r:
            t["counted"] += 1
            t[io[0]] += r.get(io[0], 0)
            t[io[1]] += r.get(io[1], 0)
    print("\nper role (minutes over timed runs; tokens over counted runs)")
    for role, t in per.items():
        print(f"{str(role)[:10]:<10} runs {t['n']:>3}  timed {t['timed']:>3}  {t['min']:>8.1f} min  "
              f"counted {t['counted']:>3}  in {t[io[0]]:>10}  out {t[io[1]]:>9}")
    return 0


def tail(n):
    vdir = wire.virtual_dir(wire.repo_root(Path(os.getcwd())))
    j = vdir / JOURNAL if vdir else None
    if not j or not j.is_file():
        print("no checkpoint journal in this project")
        return 0
    for raw in j.read_text(encoding="utf-8").splitlines()[-n:]:
        print(raw)
    return 0


def selftest():
    global KEEP
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["REGENCY_HOOK_STATE"] = str(Path(tmp) / "state")
        root = wire.build_fixture(Path(tmp) / "proj")
        bare = wire.build_fixture(Path(tmp) / "bare", with_virtual=False)
        vdir = root / ".guidelines/.shortcuts/.virtual"
        base = {"session_id": "s1", "cwd": str(root)}

        def post(tool, **ti):
            return dict(base, hook_event_name="PostToolUse", tool_name=tool, tool_use_id="toolu_1", tool_input=ti)

        cases = []
        respond(post("Edit", file_path=str(root / "src/Page.razor")))
        got = last(vdir)
        cases.append((got and got.get("regency.target") == "src/Page.razor"
                      and got.get("gen_ai.operation.name") == "execute_tool", "file write recorded, OTel keys"))
        n = len((vdir / JOURNAL).read_text(encoding="utf-8").splitlines())
        respond(post("Bash", command="ls -la"))
        respond(post("Read", file_path=str(root / "src/Page.razor")))
        cases.append((len((vdir / JOURNAL).read_text(encoding="utf-8").splitlines()) == n,
                      "harmless shell and reads are not recorded"))
        respond(post("Bash", command="git commit -m 'feat: M03.S02.T04 layout'"))
        got = last(vdir)
        cases.append((got.get("regency.unit") == "M03.S02.T04", "git commit recorded with its unit"))
        respond(post("Bash", command="rm -rf build"))
        cases.append((last(vdir).get("regency.hazard") == "delete", "hazardous command tagged"))
        respond(post("Bash", command="# it's the layout\ngit commit -m 'feat: M03.S02.T05 layout'"))
        got = last(vdir)
        cases.append((got.get("regency.unit") == "M03.S02.T05" and git_verb("echo don\\'t; git push origin feat") == "git push",
                      "segments-comments: a commit behind a comment holding an apostrophe, a push behind a \\', are read"))
        respond(dict(base, hook_event_name="SubagentStart", agent_type="qa", agent_id="a1"))
        cases.append((last(vdir).get("gen_ai.operation.name") == "invoke_agent"
                      and last(vdir).get("gen_ai.agent.name") == "qa", "subagent start recorded"))
        tr = Path(tmp) / "agent-dv.jsonl"
        tr.write_text("\n".join(json.dumps(x) for x in (
            {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": "Build M02.S01.T03 now"}]}},
            {"type": "assistant", "message": {"id": "m1", "usage": {"input_tokens": 100, "output_tokens": 7,
                                                                     "cache_read_input_tokens": 50}}},
            {"type": "assistant", "message": {"id": "m1", "usage": {"input_tokens": 100, "output_tokens": 7,
                                                                     "cache_read_input_tokens": 50}}},
            {"type": "user", "message": {"role": "user", "content": "M09.S09.T09 is a later message"}},
            {"type": "assistant", "message": {"id": "m2", "usage": {"input_tokens": 20, "output_tokens": 3}}},
        )) + "\nnot json\n", encoding="utf-8")
        respond(dict(base, hook_event_name="SubagentStart", agent_type="dv", agent_id="d1"))
        respond(dict(base, hook_event_name="SubagentStop", agent_type="dv", agent_id="d1", agent_transcript_path=str(tr)))
        rows = stage_rows(vdir, "M02")
        cases.append((len(rows) == 1 and rows[0]["role"] == "dv" and rows[0]["unit"] == "M02.S01.T03"
                      and rows[0].get("gen_ai.usage.input_tokens") == 120 and rows[0].get("gen_ai.usage.output_tokens") == 10
                      and rows[0].get("gen_ai.usage.cache_read.input_tokens") == 50 and minutes(rows[0]) is not None,
                      "sleepy-runs: a stage pairs start and stop, names the prompt's unit, counts each message's tokens once"))
        cases.append((not stage_rows(vdir, "M03") and not stage_rows(vdir, "M02.S0") and len(stage_rows(vdir, "M02.S01")) == 1,
                      "sleepy-runs: a unit filters by whole id levels"))
        respond(dict(base, hook_event_name="SubagentStop", agent_type="qa", agent_id="a1",
                     agent_transcript_path=str(Path(tmp) / "missing.jsonl")))
        qa = [r for r in stage_rows(vdir) if r["id"] == "a1"]
        cases.append((len(qa) == 1 and qa[0]["stop"] and not any(k.startswith("gen_ai.usage") for k in qa[0]),
                      "sleepy-runs: an unreadable transcript leaves the tokens out, never a zero"))
        respond(dict(base, hook_event_name="SubagentStop", agent_type="da", agent_id="x9"))
        cases.append((any(r["id"] == "x9" and r["start"] is None for r in stage_rows(vdir)),
                      "sleepy-runs: a stop with no start is a row of its own"))
        respond(dict(base, hook_event_name="TaskCompleted", task_subject="M01.S01.T02 parser"))
        cases.append((last(vdir).get("regency.unit") == "M01.S01.T02", "task completion recorded"))
        respond(dict(base, hook_event_name="PreCompact", trigger="auto"))
        cases.append((last(vdir).get("regency.event") == "PreCompact", "compaction checkpoint"))
        KEEP = 10
        for i in range(30):
            respond(post("Write", file_path=str(root / f"src/F{i}.cs")))
        size = len((vdir / JOURNAL).read_text(encoding="utf-8").splitlines())
        cases.append((size <= KEEP + KEEP // 4 and last(vdir).get("regency.target") == "src/F29.cs",
                      f"journal trimmed to the latest actions ({size} lines)"))
        cases.append((len(stage_rows(vdir, "M02")) == 1, "sleepy-runs: the stages outlive the journal's trim"))
        while len((vdir / JOURNAL).read_text(encoding="utf-8").splitlines()) < KEEP + KEEP // 4:
            respond(post("Write", file_path=str(root / "src/Fill.cs")))
        real, others = wire.atomic_write, []

        def between(path, text):  # a parallel async hook appends after the trim read the file, before it replaces it
            wire.atomic_write = real
            others.append(threading.Thread(target=append, args=(vdir, {"regency.event": "parallel"})))
            others[-1].start()
            time.sleep(0.1)
            real(path, text)

        wire.atomic_write = between
        try:
            respond(post("Write", file_path=str(root / "src/Trim.cs")))
        finally:
            wire.atomic_write = real
            for t in others:
                t.join()
        kept = [json.loads(l).get("regency.event") for l in (vdir / JOURNAL).read_text(encoding="utf-8").splitlines()]
        cases.append((others and "parallel" in kept and not list(vdir.glob(".*.lock")), "a line written during a trim survives it"))
        env = os.environ.get("CLAUDE_PROJECT_DIR")
        os.environ["CLAUDE_PROJECT_DIR"] = str(root)  # where a file outside every repository falls back to
        n = len((vdir / JOURNAL).read_text(encoding="utf-8").splitlines())
        respond(post("Write", file_path=str(Path(tmp) / "jobs/msg.txt")))
        cases.append((len((vdir / JOURNAL).read_text(encoding="utf-8").splitlines()) == n,
                      "a write outside the repository is not recorded"))
        os.environ.pop("CLAUDE_PROJECT_DIR") if env is None else os.environ.update(CLAUDE_PROJECT_DIR=env)
        respond(dict(base, cwd=str(bare), hook_event_name="SessionEnd", reason="other"))
        cases.append((not (bare / ".guidelines/.shortcuts/.virtual").exists(), "adoption gate holds"))
        return wire.check(cases)


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--selftest" in a:
        sys.exit(selftest())
    if "--stages" in a:
        i = a.index("--stages")
        sys.exit(stages(a[i + 1] if i + 1 < len(a) else None))
    if "--tail" in a:
        i = a.index("--tail")
        sys.exit(tail(int(a[i + 1]) if i + 1 < len(a) and a[i + 1].isdigit() else 10))
    sys.exit(wire.serve(respond))
