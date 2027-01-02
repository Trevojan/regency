#!/usr/bin/env python3
"""hook-resume.py - SessionStart: one resume slice line, so work resumes from traces (conventions §10).

Decision record R4.2. On startup, resume, clear, compact and fork, for a project that has guidelines:

  regency resume · ledger 1 ongoing / 1 review / 1 blocked / 2 backlog · STALE 1 · latest Order ORD-0001
  · last checkpoint 2026-10-09T20:10-03:00 Edit src/Page.razor (M01.S01.T01) · shortcuts check 0 · drift 0 · first peek: shortcuts.py peek, vp.py trace

Fuel a speed mode left on disk is named with its state, 'fuel: 2 left, disarmed (run, pass)': it arms only the session the
Regent declared it in, and a resume disarms it there too (speed.py; SPEED_MODES section 4).

A project without guidelines gets nothing (the plugin is silent outside the Regent's projects).
SessionStart plain output becomes context; this script answers with additionalContext JSON instead,
so the line is wrapped as a system reminder and stays under the 10 000-character cap.

Market pattern: resuming a thread from its last checkpoint (LangGraph checkpointer + thread_id),
read as state, never as an instruction.

Modes:  (no args) hook · --selftest · --print (the line for the current directory)
Pure standard library, Python 3.14+.
"""
import importlib.util
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hook_wire as wire  # noqa: E402
import idx  # noqa: E402  (summary(): the exact index, virtualpath §6)
import migrate  # noqa: E402  (gate(): the project's stamp against the installed regency, migrations §2)
import shortcuts  # noqa: E402  (summary_part(): index check and drift counts, R7)
import speed  # noqa: E402  (standing() and disarm(): the fuel a run left)

_spec = importlib.util.spec_from_file_location("hook_journal", HERE / "hook-journal.py")
journal = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(journal)

STATES = ("ongoing", "review", "blocked", "backlog")
MAX_SCAN = 2000  # guideline files scanned for STALE lines


def ledger_part(vdir):
    led = vdir / "ongoing.json" if vdir else None
    if not led or not led.is_file():
        return "ledger absent" if vdir else "no .shortcuts/.virtual (lineage and ledger not adopted)"
    try:
        items = json.loads(led.read_text(encoding="utf-8-sig")).get("items", [])
    except ValueError:
        return "ledger UNREADABLE (vp.py ongoing)"
    counts = {s: sum(1 for it in items if it.get("state") == s) for s in STATES}
    drafts = sum(1 for it in items if it.get("state") == "draft")
    unverified = f" / {drafts} draft UNVERIFIED" if drafts else ""  # a speed mode's output (SPEED_MODES §6)
    return "ledger " + " / ".join(f"{counts[s]} {s}" for s in STATES) + unverified


def stale_count(g):
    n = 0
    for i, p in enumerate(g.rglob("*.md")):
        if i >= MAX_SCAN:
            break
        if not wire.SKIP_PARTS.intersection(p.relative_to(g).parts):
            n += wire.stale_count(p.read_text(encoding="utf-8-sig", errors="replace"))
    return n


def latest_order(g):
    od = g / ".orders"
    nums = sorted(p.name for p in od.glob("ORD-*") if re.match(r"^ORD-\d{4,}$", p.name)) if od.is_dir() else []
    return f"latest Order {nums[-1]}" if nums else None


def checkpoint_part(vdir):
    c = journal.last(vdir)
    if not c:
        return None
    what = c.get("gen_ai.tool.name") or c.get("regency.event")
    unit = f" ({c['regency.unit']})" if c.get("regency.unit") else ""
    return f"last checkpoint {c.get('ts', '?')} {what} {c.get('regency.target', '')}{unit}".rstrip()


def fuel_part(vdir, sid):
    st = speed.standing(vdir, sid)
    return speed.standing_line(st) if st else None


def line_for(repo, source=None, sid=""):
    g = wire.guidelines_root(repo)
    if not g:
        return None
    vdir = wire.virtual_dir(repo)
    stale = stale_count(g)
    try:
        code, version = migrate.gate(repo)
    except (OSError, ValueError, KeyError):
        code, version = 0, None
    return wire.one_line(f"regency resume{' after ' + source if source in ('compact', 'clear', 'fork') else ''}",
                         f"VERSION: {version}" if code else None, fuel_part(vdir, sid), ledger_part(vdir), f"STALE {stale}" if stale else None, latest_order(g),
                         checkpoint_part(vdir), idx.summary(vdir) if vdir else None,
                         shortcuts.summary_part(shortcuts.locate(repo)), "first peek: shortcuts.py peek, vp.py trace")


def respond(event):
    repo, sid = wire.event_repo(event), speed.session(event.get("session_id"))
    if event.get("source") == "resume":
        speed.disarm(wire.virtual_dir(repo), sid)
    line = line_for(repo, event.get("source"), sid)
    return wire.context("SessionStart", line) if line else None


def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["REGENCY_HOOK_STATE"] = str(Path(tmp) / "state")
        root = wire.build_fixture(Path(tmp) / "proj")
        bare = wire.build_fixture(Path(tmp) / "bare", with_virtual=False)
        plain = Path(tmp) / "plain"
        (plain / ".git").mkdir(parents=True)
        arch = root / ".guidelines/.decisions/ARCHITECTURE.md"
        arch.write_text(arch.read_text(encoding="utf-8") + "\n[warn'STALE' on='2026-10-09' changed='x']\n", encoding="utf-8")
        journal.respond({"hook_event_name": "PostToolUse", "tool_name": "Edit", "session_id": "s", "cwd": str(root),
                         "tool_input": {"file_path": str(root / "src/Page.razor")}})

        def text(answer):
            return (answer or {}).get("hookSpecificOutput", {}).get("additionalContext", "")

        out = text(respond({"hook_event_name": "SessionStart", "source": "startup", "cwd": str(root)}))
        cases = [
            ("ledger 1 ongoing / 1 review / 1 blocked / 2 backlog" in out, "ledger counted by state"),
            ("STALE 1" in out, "STALE lines counted"),
            ("latest Order ORD-0001" in out, "latest Order named"),
            ("Edit src/Page.razor" in out, "last checkpoint read back"),
            ("shortcuts check " in out and "no store yet (shortcuts.py index)" in out and "shortcuts.py peek" in out,
             "shortcuts: the index checked; no store yet, so no drift claimed (R7)"),
            ("\n" not in out and len(out) <= wire.MAX_LINE, "one slice line, capped"),
            ("after compact" in text(respond({"hook_event_name": "SessionStart", "source": "compact", "cwd": str(root)})),
             "compaction is named"),
            ("not adopted" in text(respond({"hook_event_name": "SessionStart", "source": "startup", "cwd": str(bare)})),
             "guidelines without .virtual: says so"),
            ("after fork" in text(respond({"hook_event_name": "SessionStart", "source": "fork", "cwd": str(root)})), "a fork is named"),
            (respond({"hook_event_name": "SessionStart", "source": "startup", "cwd": str(plain)}) is None,
             "no guidelines: silent"),
            ("index absent (idx.py build)" in out, "no index: the line says how to build one"),
        ]
        idx.build(root, root / ".guidelines/.shortcuts/.virtual", guidelines_only=True)
        out = text(respond({"hook_event_name": "SessionStart", "source": "startup", "cwd": str(root)}))
        cases.append((re.search(r"index \d+ nodes", out) is not None, f"with an index: its size is named ({out[-90:]})"))
        cases.append((re.search(r"shortcuts check \d+ · drift \d+", out) is not None, "with a store: drift counted"))
        cases.append(("draft" not in out, "no draft item, no draft count"))
        led = root / ".guidelines/.shortcuts/.virtual/ongoing.json"
        data = json.loads(led.read_text(encoding="utf-8"))
        data["items"].append({"id": "M04.S01.T01", "title": "f", "state": "draft", "where": ["branch:plumbing"]})
        led.write_text(json.dumps(data), encoding="utf-8")
        out = text(respond({"hook_event_name": "SessionStart", "source": "startup", "cwd": str(root)}))
        cases.append(("2 backlog / 1 draft UNVERIFIED" in out, f"drafts counted apart, marked unverified ({out[:90]})"))
        cases.append(("VERSION: this project carries no regency stamp" in out, "an unstamped project is named first"))
        stamp = root / ".guidelines" / migrate.STAMP
        stamp.write_text(json.dumps({"schema": 1, "regency": migrate.installed()}), encoding="utf-8")
        out = text(respond({"hook_event_name": "SessionStart", "source": "startup", "cwd": str(root)}))
        cases.append(("VERSION" not in out, "a project on the installed version says nothing about it"))
        stamp.write_text(json.dumps({"schema": 1, "regency": "999.0"}), encoding="utf-8")
        out = text(respond({"hook_event_name": "SessionStart", "source": "startup", "cwd": str(root)}))
        cases.append(("newer than the installed" in out and "update the plugin" in out, "a newer project is named"))
        cases.append(("fuel" not in out, "no speed run, no fuel"))
        run = root / ".guidelines/.shortcuts/.virtual/speed/kraken-2027-01-02-1"
        run.mkdir(parents=True)
        (run / "PASS-01.json").write_text(json.dumps({"pass": 1, "fuel": {"declared": "3", "used": 1, "session": "s1"}}), encoding="utf-8")
        for source, sid, want in (("compact", "s1", "armed"), ("startup", "s2", "disarmed"), ("resume", "s1", "disarmed"),
                                  ("compact", "s1", "disarmed")):
            out = text(respond({"hook_event_name": "SessionStart", "source": source, "session_id": sid, "cwd": str(root)}))
            cases.append((f"fuel: 2 left, {want} (" in out, f"fuel after {source} in {sid}: {want} ({out[:110]})"))
        return wire.check([(ok, label) for ok, label in cases])


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--selftest" in a:
        sys.exit(selftest())
    if "--print" in a:
        print(line_for(wire.repo_root(Path(os.getcwd())), sid=speed.session()) or "no guidelines here")
        sys.exit(0)
    sys.exit(wire.serve(respond))
