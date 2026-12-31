#!/usr/bin/env python3
"""hook_wire.py - the wire contract between Claude Code hook events and regency's hook scripts.

Every hook script imports this module and none of them parses stdin, walks for the project or prints
JSON by itself. One place owns:

  event      read the hook JSON from stdin (an unreadable event is an empty dict, never a crash)
  location   repository root, guidelines root (library/layouts.md §1), the .shortcuts/.virtual folder
  lineage    the virtual-path manifest and the slices that govern a file (library/virtualpath.md §2)
  state      session-scoped records kept outside the repository (cloud confirmations, session grants)
  verbs      the Regent's verb table, read from library/conventions.md §9 (the only copy)
  answers    PreToolUse permission decisions and additionalContext lines, one slice line each (R4.1)
  failure    guards fail toward the Regent (ask); recorders fail silent (stderr only)
  fixture    the throw-away project every hook self-test runs against

Adoption gate: hooks that WRITE (lineage, journal) act only when the project already has
<guidelines>/.shortcuts/.virtual/. They never create guideline folders (library/layouts.md §1).

Pure standard library, Python 3.14+. Importing it writes nothing.
"""
import contextlib
import datetime
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True  # an installed plugin runs from a cache that may be read-only
for _stream in (sys.stdin, sys.stdout, sys.stderr):  # Claude Code speaks UTF-8; a Windows pipe defaults to the code page
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

GUIDELINE_ROOTS = (".guidelines", "Docs/.guidelines", "docs/.guidelines")
WRITE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
SHELL_TOOLS = ("Bash", "PowerShell")
STALE_MARK = "warn'STALE"
STALE_LINE = "[" + STALE_MARK  # hook-lineage.py writes the warning as a line of its own, opening with this
MAX_LINE = 600            # one slice line; Claude Code caps any hook string at 10 000 characters
UNIT = re.compile(r"\bM\d{2}(?:\.S\d{2}(?:\.T\d{2})?)?\b")
SKIP_PARTS = {".git", "node_modules", ".venv", "__pycache__", ".history", "discard", ".obsidian"}


def is_stale_line(line):
    """A real STALE warning: a line that opens with the marker. A quoted example (in backticks, mid-sentence) is not."""
    return line.lstrip().startswith(STALE_LINE)


def stale_count(text):
    return sum(1 for line in text.split("\n") if is_stale_line(line))


# ---------- event ------------------------------------------------------------------------------

def read_event(stream=None):
    """The hook input as a dict; {} when stdin is empty or not JSON."""
    try:
        data = json.load(stream or sys.stdin)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def tool_input(event):
    ti = event.get("tool_input")
    return ti if isinstance(ti, dict) else {}


def target_path(event):
    """The file a write tool is about to touch (or touched), absolute; None for other tools."""
    ti = tool_input(event)
    raw = ti.get("file_path") or ti.get("notebook_path") or ti.get("path")
    if not raw:
        return None
    p = Path(raw)
    if not p.is_absolute():
        p = Path(event.get("cwd") or os.getcwd()) / p
    return Path(os.path.normpath(str(p)))


def session_key(event):
    sid = str(event.get("session_id") or "nosession")
    return re.sub(r"[^A-Za-z0-9_-]", "_", sid)[:64]


# ---------- location ---------------------------------------------------------------------------

def repo_root(start):
    """Nearest ancestor holding .git; else CLAUDE_PROJECT_DIR; else the start itself."""
    start = Path(start) if start else Path(os.getcwd())
    start = start if start.is_dir() else start.parent
    for p in [start] + list(start.parents):
        if (p / ".git").exists():
            return p
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    return Path(env) if env else start


def event_repo(event):
    p = target_path(event)
    return repo_root(p.parent if p else Path(event.get("cwd") or os.getcwd()))


def guidelines_root(repo):
    for rel in GUIDELINE_ROOTS:
        g = Path(repo) / rel
        if g.is_dir():
            return g
    return None


def virtual_dir(repo):
    g = guidelines_root(repo)
    v = g / ".shortcuts" / ".virtual" if g else None
    return v if v and v.is_dir() else None


def rel_posix(path, repo):
    try:
        return Path(path).resolve().relative_to(Path(repo).resolve()).as_posix()
    except (ValueError, OSError):
        return None


# ---------- lineage ----------------------------------------------------------------------------

def manifest_entries(vdir):
    if not vdir:
        return []
    for p in sorted(vdir.glob("manifest*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8-sig"))
            return [e for e in data.get("virtual_context", []) if isinstance(e, dict)]
        except (ValueError, OSError):
            return []
    return []


def ref_path(ref):
    """The file part of a refers_to entry: 'src/a.py' or 'src/a.py#n:<id>' (a node selector, idx.py)."""
    return (ref or "").partition("#")[0]


def governing(entries, rel):
    return [e for e in entries if any(ref_path(r) == rel for r in (e.get("refers_to") or []))]


# ---------- files ------------------------------------------------------------------------------

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


LOCK_WAIT, LOCK_STALE = 3.0, 10.0  # seconds: wait for a lock, then go on without it; older is a killed hook's


@contextlib.contextmanager
def holding(path):
    """Hold path's lock while a block reads and rewrites the file, so parallel hooks take turns: on Windows an append
    is a seek then a write, and a rewrite drops what landed after its read. The lock is a directory beside the file
    (mkdir is atomic on every platform, and git never shows an empty one). Yields False when it was not had within
    LOCK_WAIT: the block runs anyway, since a hook never waits for good (R4.5)."""
    lock, held = str(Path(path).parent / f".{Path(path).name}.lock"), False
    end = time.monotonic() + LOCK_WAIT
    while not held:
        try:
            os.mkdir(lock)
            held = True
        except (FileExistsError, PermissionError):  # Windows refuses mkdir while the last lock is being removed
            try:
                if time.time() - os.stat(lock).st_mtime > LOCK_STALE:
                    os.rmdir(lock)
                    continue
            except OSError:
                pass
            if time.monotonic() > end:
                break
            time.sleep(0.005)
        except OSError:
            break
    try:
        yield held
    finally:
        if held:
            try:
                os.rmdir(lock)
            except OSError:
                pass


def append_lines(path, lines, keep, slack=0):
    """Append lines to a log that parallel hooks write, trimmed to its latest keep lines once it is slack past them. Without
    the lock (holding) the lines are written anyway and the trim waits for a later write: a rewrite there would drop what
    another hook appended since it read (QA-grant-latest-03 R5)."""
    with holding(path) as held:
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write("".join(line + "\n" for line in lines))
        if held:
            whole = Path(path).read_text(encoding="utf-8").splitlines()
            if len(whole) > keep + slack:  # trim in batches, not on every write
                atomic_write(path, "\n".join(whole[-keep:]) + "\n")


def atomic_write(path, text):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.replace(tmp, str(path))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def today():
    return datetime.date.today().isoformat()


def units_in(*texts):
    for t in texts:
        m = UNIT.search(t or "")
        if m:
            return m.group(0)
    return None


# ---------- session state (outside the repository) --------------------------------------------

def state_dir():
    base = os.environ.get("REGENCY_HOOK_STATE") or os.environ.get("CLAUDE_PLUGIN_DATA") \
        or os.path.join(tempfile.gettempdir(), "regency-hooks")
    d = Path(base) / "sessions"
    d.mkdir(parents=True, exist_ok=True)
    return d


def state_file(event, name):
    return state_dir() / f"{session_key(event)}.{name}.json"


def load_state(event, name):
    p = state_file(event, name)
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
    except (ValueError, OSError):
        return None


def save_state(event, name, value):
    atomic_write(state_file(event, name), json.dumps(value))


def clear_state(event, name):
    p = state_file(event, name)
    if p.is_file():
        p.unlink()
        return True
    return False


# ---------- the Regent's verbs (library/conventions.md §9 is the only copy) ---------------------

CONVENTIONS = Path(__file__).resolve().parent.parent / "library" / "conventions.md"
RATIFY_COMMAND = "judge.py ratify"  # the §9 verb that ratifies changed grant stores (R15)
MAKEFILE_RATIFY = "station.py ratify"  # the §9 verb that ratifies this repository's Makefile (station, "Make")
MAX_ROUTED = 80  # characters: a longer message is prose, not an order


def verb_table(text):
    """[(phrase, meaning, command)] from the '## 9.' table, longest phrase first."""
    m = re.search(r"^## 9\..*?$(.*?)(?=^## \d+\.|\Z)", text, re.S | re.M)
    rows = []
    for line in (m.group(1) if m else "").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.lstrip().startswith("|") or len(cells) != 3 or cells[0] == "Says" or set(cells[0]) <= set("-: "):
            continue
        cmd = re.search(r"`([^`]+)`", cells[2])
        if not cmd:
            continue
        for phrase in cells[0].split(","):
            p = phrase.strip().lower()
            if p:
                rows.append((p, cells[1], cmd.group(1)))
    return sorted(rows, key=lambda r: -len(r[0]))


def regent_verbs():
    try:
        return verb_table(CONVENTIONS.read_text(encoding="utf-8"))
    except OSError:
        return []


HARNESS_TAG = (r"system[-_]reminder|agent-message|task-notification|teammate-message|user-prompt-submit-hook|"
               r"past(?:e|ed)[\w-]*|bash-[\w-]+|local-command-[\w-]+|command-[\w-]+|ide_\w+")
TAG_OPEN = re.compile(r"<([A-Za-z][\w:.-]*)(?:\s[^<>]*)?>")
HARNESS_OPEN = re.compile(rf"(?i)(?:{HARNESS_TAG})$")
HARNESS_CLOSE = re.compile(rf"(?i)</(?:{HARNESS_TAG})(?:\s[^<>]*)?>")


MACHINE_LINE = re.compile(r"(?m)^[ \t]*(?:\[SYSTEM NOTIFICATION\b|\[Subagent hand-back\]|Another Claude session sent a message:)")


def regent_text(prompt):
    """The Regent's own words. What a tag encloses is someone else's: a reminder, a paste, a command's output, a subagent's
    report (it reaches UserPromptSubmit as <agent-message>). So a block goes from its name's first opening to its last
    closing, which a planted closing tag cannot end early; text the Regent typed between two blocks of one name goes too.
    A harness tag left open takes the rest of the message, one closed with no opening takes what came before it, and any
    other tag left open stays, because '<why>' is how people write a placeholder. A line that opens as the harness opens a
    notice of its own, outside any tag (MACHINE_LINE), takes the rest of the message with it. Every doubt reads less as theirs: a verb,
    a confirmation or a grant is lost and asked for again, never gained."""
    text, typed, at, open_only = prompt or "", [], 0, set()
    while True:
        m = TAG_OPEN.search(text, at)
        if not m:
            typed.append(text[at:])
            break
        tag = m.group(1).lower()
        last = None
        if tag not in open_only:
            for last in re.finditer(rf"(?i)</{re.escape(tag)}(?:\s[^<>]*)?>", text[m.end():]):
                pass
        if last:
            typed.append(text[at:m.start()])
            at = m.end() + last.end()
        elif HARNESS_OPEN.match(tag):
            typed.append(text[at:m.start()])
            break
        else:
            open_only.add(tag)
            typed.append(text[at:m.end()])
            at = m.end()
    text = "".join(typed)
    orphans = list(HARNESS_CLOSE.finditer(text))
    text = text[orphans[-1].end():] if orphans else text
    machine = MACHINE_LINE.search(text)
    return (text[:machine.start()] if machine else text).strip()


def unattended():
    """True when nobody is at the prompt, so what it holds is material and no word of the Regent's: a run of headless.py, or
    one Claude Code itself marks so (`claude -p`, seen live on 2.1.302; an interactive session reads 1)."""
    return bool(os.environ.get("REGENCY_HEADLESS")) or os.environ.get("CLAUDE_CODE_SESSION_ATTENDED") == "0"


def opening_verb(prompt, table):
    """The (phrase, meaning, command) a short message opens with, or None. Slash commands never match."""
    p = re.sub(r"\s+", " ", (prompt or "").strip().lower())
    if not p or p.startswith("/") or len(p) > MAX_ROUTED:
        return None
    for row in table:
        if p == row[0] or re.match(rf"^{re.escape(row[0])}(?=$|[\s,.!:;?])", p):
            return row
    return None


def ratify_words(table=None):
    return [phrase for phrase, _, cmd in (regent_verbs() if table is None else table) if RATIFY_COMMAND in cmd]


# ---------- answers ----------------------------------------------------------------------------

def one_line(*parts):
    line = " · ".join(str(p) for p in parts if p)
    return line if len(line) <= MAX_LINE else line[: MAX_LINE - 1] + "…"


def left_out(total, shown, unit, where):
    """The tail of a list that was cut: how many entries are missing and what prints them all; '' when none is."""
    return f"+{total - shown} {unit} · {where}" if total > shown else ""


def result_text(resp):
    """The plain text of a tool_response, however the surface shaped it."""
    if isinstance(resp, str):
        return resp
    if isinstance(resp, dict):
        if isinstance(resp.get("content"), list):
            return " ".join(str(c.get("text", "")) for c in resp["content"] if isinstance(c, dict))
        return str(resp.get("content") or resp.get("result") or "")
    if isinstance(resp, list):
        return " ".join(result_text(x) for x in resp)
    return ""


def popup_answers(event, texts):
    """{question text: answer} for an AskUserQuestion event, wherever the surface put them: tool_input.answers,
    then tool_response.answers, then the '"question"="answer"' result text, split on the known question texts so a
    question or an answer holding quotes or commas is read whole."""
    for holder in (tool_input(event), event.get("tool_response")):
        if isinstance(holder, dict) and isinstance(holder.get("answers"), dict):
            return {str(k): str(v) for k, v in holder["answers"].items()}
    text = result_text(event.get("tool_response"))
    marks = sorted((text.find(f'"{t}"="'), t) for t in texts if t and f'"{t}"="' in text)
    out = {}
    for i, (pos, t) in enumerate(marks):
        start = pos + len(t) + 4
        chunk = text[start:marks[i + 1][0]] if i + 1 < len(marks) else text[start:]
        if i + 1 < len(marks):
            chunk = chunk.rstrip().rstrip(",").rstrip()
            chunk = chunk[:-1] if chunk.endswith('"') else chunk
        else:
            chunk = chunk[:chunk.rfind('"')] if '"' in chunk else chunk
        out[t] = chunk
    return out


def permission(verdict, reason):
    """PreToolUse answer: verdict is 'deny' or 'ask' (allow = print nothing)."""
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": verdict,
                                   "permissionDecisionReason": one_line(reason)}}


def context(event_name, line):
    return {"hookSpecificOutput": {"hookEventName": event_name, "additionalContext": one_line(line)}}


def emit(answer):
    if answer:
        sys.stdout.write(json.dumps(answer, ensure_ascii=False))
        sys.stdout.flush()


def heartbeat(event):
    """Prove the harness called this hook: one small file per (script, event) beside the session state, holding
    the last time it ran. scripts/health.py hooks reads them back (R11.11); a hook the surface never calls leaves
    none. Machine state, never inside a repository; a failure to write is ignored."""
    try:
        ev = re.sub(r"[^A-Za-z0-9_-]", "_", str(event.get("hook_event_name") or "unknown"))
        d = state_dir().parent / "heartbeats"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{Path(sys.argv[0]).name}.{ev}").write_text(now() + "\n", encoding="utf-8")
    except OSError:  # health: allow-silent a heartbeat must never disturb the hook it proves
        pass


def serve(respond, guard=False):
    """Run one hook: read, respond, emit. Exit code is always 0 so the JSON decides.

    guard=True  (policy hooks): an internal error becomes an 'ask' carrying the error, so a broken
                guard hands the call to the Regent instead of letting it pass silently.
    guard=False (recorders): an internal error goes to stderr only; the session is never disturbed.
    """
    event = read_event()
    heartbeat(event)
    try:
        emit(respond(event))
    except Exception as e:  # noqa: BLE001 - a hook must never crash the session
        if guard and event.get("hook_event_name") == "PreToolUse":
            emit(permission("ask", f"regency guard error ({type(e).__name__}: {e}); the Regent decides this call"))
        else:
            sys.stderr.write(f"regency hook error: {type(e).__name__}: {e}\n")
    return 0


# ---------- self-test fixture ------------------------------------------------------------------

FIXTURE = {
    ".guidelines/.shortcuts/.virtual/manifest.json": json.dumps({"virtual_context": [
        {"virtual_path": ".decisions/ARCHITECTURE.md#layout-stable", "refers_to": ["src/Page.razor"],
         "selector_type": "markdown_anchor", "on_mutation": "mark_stale"},
        {"virtual_path": ".constraints/README.md#frozen-schema", "refers_to": ["db/schema.sql"],
         "selector_type": "markdown_anchor", "on_mutation": "lock"},
        {"virtual_path": ".plan/BACKLOG.md#ledger-x", "refers_to": ["src/Ledger.cs"],
         "selector_type": "ledger_row", "on_mutation": "mark_stale"}]}),
    ".guidelines/.shortcuts/.virtual/ongoing.json": json.dumps({"schema": 1, "updated": "2026-10-09", "items": [
        {"id": "M01.S01.T01", "title": "a", "state": "ongoing", "where": ["src/Page.razor"]},
        {"id": "M01.S01.T02", "title": "b", "state": "review"},
        {"id": "M01.S02.T01", "title": "c", "state": "blocked", "blocked_by": "RGN"},
        {"id": "M02", "title": "d", "state": "backlog"},
        {"id": "M03", "title": "e", "state": "backlog"}]}),
    ".guidelines/.decisions/ARCHITECTURE.md": "# Architecture\n\n## §layout-stable — layout\n\nRule text.\n\n## Other\n\nx\n",
    ".guidelines/.constraints/README.md": "# Constraints\n\n## frozen-schema\n\nNo change.\n",
    ".guidelines/.plan/BACKLOG.md": "| item | state |\n|---|---|\n| **ledger-x** | open |\n",
    ".guidelines/.plan/GATE_M01.md": "gate\n",
    ".guidelines/.plan/LADDER_PLAN_PART_1.md": "ladder\n",
    ".guidelines/.plan/HANDOFF_2026-10-01.md": "handoff\n",
    ".guidelines/.plan/RESUMING.md": "state\n",
    ".guidelines/.orders/ORD-0001/ORD-0001.xml": "<order/>\n",
    ".scope/brief.txt": "raw\n",
    "src/Page.razor": "<p>page</p>\n",
    "src/Ledger.cs": "class Ledger {}\n",
    "db/schema.sql": "create table t (id int);\n",
}


def build_fixture(root, with_virtual=True):
    """A minimal adopted project at root: .git, guidelines, manifest, ledger, acts, .scope."""
    root = Path(root)
    (root / ".git").mkdir(parents=True, exist_ok=True)
    for rel, text in FIXTURE.items():
        if not with_virtual and "/.virtual/" in rel:
            continue
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


def check(cases):
    """Print one line per case and return the exit code: cases are (ok, label)."""
    bad = 0
    for ok, label in cases:
        if not ok:
            bad += 1
        print(f"{'pass' if ok else 'MISS'}  {label}")
    name = Path(sys.argv[0]).stem
    print(f"{name} selftest: {len(cases) - bad}/{len(cases)} ok")
    return 1 if bad else 0


if __name__ == "__main__":
    print(__doc__)
