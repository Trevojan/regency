#!/usr/bin/env python3
"""health.py - the harness's health checks: one slice line per finding, every figure with its method.

library/health.md is the doctrine; skills/health/SKILL.md the procedure. Read-only unless a mode says it
writes, and every writing mode needs --yes (the Regent's answer, never the agent's own).

Checks (each takes --repo DIR; default: the nearest .git above the current directory)
  names          duplicate file names: flag each, suggest a name for every copy, name a candidate that
                 keeps the name; identical copies are called copies; names a runtime fixes are reported
                 once as fixed (R11.2)   [--root DIR | --list FILE] [--upload-set]
  size           knowledge weight against a cap: a figure a surface reports, or the local upload set
                 [--used N] --cap N [--root DIR]
  queues         a dated queue (a markdown section of dated items) by age, and the ledger's review and
                 draft counts against a WIP limit (P-14)   [--file F --section S --days N] [--wip N] [--today D]
  shortcuts      virtual paths (vp.py check), the entry index and its drift (shortcuts.py check, drift) and the
                 exact index (idx.py check) in one report (R11.8, R12)
  version        the project against the installed regency: the version gate, update operations still owed,
                 unverified speed-mode drafts (R12)
  copies         split copies of regency: this folder, every installed copy on the machine and every git branch;
                 lines of work that split, versions no branch holds, uncommitted work (R12)   [--root DIR] [--home DIR]
  distributable  a project's release outputs: generated files edited by hand (F4), what must never be
                 uploaded, machine paths in a release folder (F5)   [--list FILE] [--release DIR]
  engines        every engine copy against regency's base and the Regent's ratified record: AOK, STALE
                 or UNCHECKED; the layer in force for this repository (R11.9-R11.16)
                 [--machine DIR] [--account DIR] [--record FILE]
                 engines ratify --yes KEY [--follow regent|project]  ·  engines restore --yes KEY
  hooks          which wired hooks have fired on this machine (heartbeats) and in this project (journal)
  context        the harness's always-on token cost against a budget   [--budget N]; --duplicates lists every rule
                 that more than one always-on or playbook file states, with its places
  pipeline       watched runs of declared cases (input -> process -> output) and a silent-error scan
                 [--cases FILE] [--scan PATH ...] [--no-runs | --no-scan]
  underuse       guideline parts that hold nothing but their README, and loose files outside any part
Runners
  project        every ratified topic of the project's check set (<guidelines>/.shortcuts/.health/*.json)
  harness        regency checks itself (scripts/doctor.py)
  appointment    plan [--out FILE] · write --yes FILE · ratify --yes PART|all   (assembles the caring topics)
  all            one summary line per runner and check that applies here
  answer         --yes --alarm "<check>: <finding>" --words "<the Regent's answer>": records an answered WARN in
                 <guidelines>/.decisions/WARNINGS.md; the same alarm is then counted in one AOK line, never raised again
  --selftest     plants one defect per rule and proves each is caught

Levels: FAIL (exit 1) · WARN · STALE (waits for the Regent) · UNCHECKED (not reachable from this surface)
· AOK (ratified) · OK · INFO. Pure standard library, Python 3.14+.
"""
import argparse
import ast
import contextlib
import datetime as dt
import difflib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import hook_wire as wire  # noqa: E402

LEVELS = ("FAIL", "WARN", "STALE", "UNCHECKED", "AOK", "OK", "INFO")
IGNORED_STEMS = {"readme", "claude", "agents"}                       # R11.1: duplicates of these are not counted
FIXED_NAMES = {"skill.md", "plugin.json", "marketplace.json", "hooks.json", "package.json", "__init__.py",
               "conftest.py", "cargo.toml", "pyproject.toml", ".gitignore", ".gitkeep", "directory.build.props",
               "mise.toml", "contract.json", "tokens.json"}           # a runtime or a convention fixes the name
WALK_SKIP = set(wire.SKIP_PARTS) | {"bin", "obj", "target", ".mypy_cache", ".pytest_cache"}
UPLOAD_SKIP_DIRS = {"dist", "build", "out", "node_modules", ".git", "__pycache__", ".venv", "venv", "bin", "obj",
                    "target", "discard"}
ARCHIVES = (".zip", ".tgz", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar", ".plugin", ".whl", ".nupkg")
RENDERINGS = (".epub", ".pdf", ".docx", ".pptx", ".xlsx", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico")
GENERATED_MARK = re.compile(r"generated by|do not edit|never edit", re.I)
DATE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
ALLOW_SILENT = "health: allow-silent"
WARNINGS = ".decisions/WARNINGS.md"
WARNINGS_HEAD = """# Warnings - the alarms the Regent already answered

One row per alarm, as `/regency:health` raised it. An alarm in this table is counted, never raised again; one that
changes is a new alarm. Delete its row and it rings again. Only the Regent answers (`library/health.md` §7).

| date | alarm | the Regent's answer |
|---|---|---|
"""
AGEING = re.compile(r"(oldest )\d+( day\(s\))")                     # the only figure that moves with nothing done
ENGINE_FILES = "library/engines"
HEALTH_DIR = ".shortcuts/.health"
CHECK_SET_SCHEMA = 1
PARTS = (".plan", ".decisions", ".sources", ".constraints", ".orders", ".changelog", ".team", ".ux", ".history",
         ".shortcuts")                                                # library/layouts.md §2, dotted layout
ROOT_FILES_OK = {"readme.md", "claude.md", "agents.md", "changelog.md", ".gitignore"}


# ---------- report -----------------------------------------------------------------------------

class Report:
    def __init__(self):
        self.items = []

    def add(self, level, check, msg):
        self.items.append((level, check, msg))
        return level

    def extend(self, other):
        self.items.extend(other.items)

    def worst(self):
        for lvl in LEVELS:
            if any(i[0] == lvl for i in self.items):
                return lvl
        return "OK"

    def lines(self):
        order = {l: n for n, l in enumerate(LEVELS)}
        return [f"{lvl:<9} {chk}: {msg}" for lvl, chk, msg in sorted(self.items, key=lambda i: order[i[0]])]

    def code(self):
        return 1 if any(i[0] == "FAIL" for i in self.items) else 0


def alarm_key(text):
    """An alarm as it is compared: spaces folded, the age of a queue's oldest item left out."""
    return AGEING.sub(r"\1*\2", " ".join(text.split()))


def answered(repo):
    """{alarm key: date} from the warnings record. A row with no date or no answer settles nothing."""
    g = wire.guidelines_root(repo)
    out = {}
    for line in text_of(g / WARNINGS).splitlines() if g else ():
        if not line.startswith("|"):
            continue
        cells = [c.replace("\\|", "|").strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]]
        if len(cells) == 3 and DATE.fullmatch(cells[0]) and cells[1] and cells[2]:
            out[alarm_key(cells[1])] = cells[0]
    return out


def settle(rep, repo):
    """The report with every answered WARN folded into one AOK line. No other level is ever settled."""
    known = answered(repo)
    out, n = Report(), 0
    for level, check, msg in rep.items:
        if level == "WARN" and alarm_key(f"{check}: {msg}") in known:
            n += 1
        else:
            out.add(level, check, msg)
    if n:
        out.add("AOK", "answered", f"{n} alarm(s) the Regent already answered ({WARNINGS})")
    return out


def answer(repo, alarm, words, day=None):
    """Record the Regent's answer to one WARN, once."""
    g = wire.guidelines_root(repo)
    alarm = re.sub(r"^WARN\s+", "", " ".join((alarm or "").split()))
    words = " ".join((words or "").split())
    why = ("no guidelines root here to hold the record" if not g else
           "only a WARN is answered: a FAIL is fixed, a STALE ratified" if re.match(rf"(?:{'|'.join(LEVELS)})\s", alarm) else
           "--alarm takes the finding as printed, '<check>: <finding>'" if not re.match(r"[\w-]+: \S", alarm) else
           "this is a summary line: answer the finding under it" if re.search(r"— /regency:health:\S+$", alarm) else
           "--words needs the Regent's answer" if not words else None)
    if why:
        print(f"FAIL      answer: {why}")
        return 2
    known = answered(repo).get(alarm_key(alarm))
    if known:
        print(f"OK        answer: already recorded on {known}")
        return 0
    path = g / WARNINGS
    path.parent.mkdir(parents=True, exist_ok=True)
    text = path.read_text(encoding="utf-8") if path.is_file() else WARNINGS_HEAD
    cells = [today(day).isoformat(), alarm, words]
    row = "| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |\n"
    path.write_text(text + ("" if text.endswith("\n") else "\n") + row, encoding="utf-8", newline="\n")
    print(f"OK        answer: recorded in {wire.rel_posix(path, repo)}")
    return 0


def today(arg=None):
    return dt.date.fromisoformat(arg) if arg else dt.date.today()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def text_of(path, limit=None):
    try:
        data = Path(path).read_bytes()
    except OSError:  # health: allow-silent an unreadable file reads as empty; no check passes on what it cannot read
        return ""
    if limit:
        data = data[:limit]
    return data.decode("utf-8", "replace")


def is_text(path):
    try:
        chunk = Path(path).read_bytes()[:4096]
    except OSError:  # health: allow-silent an unreadable file is not text, so no check counts it as clean
        return False
    return b"\0" not in chunk


def repo_of(arg):
    return wire.repo_root(Path(arg).resolve() if arg else Path.cwd())


def walk(root, skip=WALK_SKIP):
    root = Path(root)
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if any(part in skip for part in rel.parts[:-1]) or (p.is_dir() and p.name in skip):
            continue
        if p.is_file():
            yield p


def upload_set(root):
    """What the never-upload rule lets through: sources only, no dist/, archives, renderings or generated files."""
    for p in walk(root, WALK_SKIP | UPLOAD_SKIP_DIRS):
        rel = p.relative_to(root)
        if any(part in UPLOAD_SKIP_DIRS for part in rel.parts):
            continue
        if p.suffix.lower() in ARCHIVES + RENDERINGS or not is_text(p):
            continue
        if GENERATED_MARK.search(text_of(p, 400)):
            continue
        yield p


# ---------- names (R11.2) ----------------------------------------------------------------------

def load_listing(path):
    """A surface's file list: JSON (list of paths, or of {path, created_at?, sha256?, size?}, or a
    Projects project_info result with docs/files) or plain lines."""
    raw = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except ValueError:
        return [{"path": l.strip()} for l in raw.splitlines() if l.strip()]
    if isinstance(data, dict):
        data = list(data.get("docs") or []) + list(data.get("files") or [])
    return [d if isinstance(d, dict) else {"path": str(d)} for d in data]


def parent_label(path, other):
    """The nearest parent folder name of `path` that differs from `other`'s at the same depth."""
    a, b = Path(path).parts[:-1], Path(other).parts[:-1]
    for i in range(1, len(a) + 1):
        mine = a[-i]
        theirs = b[-i] if i <= len(b) else None
        if mine != theirs:
            return mine.lstrip(".") or "root"
    return "root"


def names(rep, entries, label="files"):
    groups = {}
    for e in entries:
        name = Path(e["path"]).name
        stem = name.rsplit(".", 1)[0].lower() if "." in name[1:] else name.lower()
        if stem in IGNORED_STEMS:
            continue
        groups.setdefault(name.lower(), []).append(e)
    dup = fixed = 0
    for key, copies in sorted(groups.items()):
        if len(copies) < 2:
            continue
        # first = the earliest born; unknown dates last; on a tie the more specific (deeper) folder first,
        # so a loose copy never takes the name from the one in its part
        copies.sort(key=lambda e: (e.get("born") is None, str(e.get("born") or ""), -len(Path(e["path"]).parts), e["path"]))
        n = len(copies)
        if key in FIXED_NAMES:
            fixed += 1
            rep.add("INFO", "names", f"{Path(copies[0]['path']).name} ×{n}: fixed by its runtime; "
                                     "the folder tells them apart")
            continue
        dup += 1
        name = Path(copies[0]["path"]).name
        stem, dot, ext = name.rpartition(".") if "." in name[1:] else (name, "", "")
        suggests = ", ".join(f"{stem}{i}{dot}{ext}" for i in range(1, n + 1))
        hashes = {e.get("sha256") for e in copies}
        first = copies[0]["path"]
        if None not in hashes and len(hashes) == 1:
            others = "; ".join(e["path"] for e in copies[1:])
            rep.add("WARN", "names", f"{name} ×{n} (identical) — suggests {suggests}; candidate: {first} keeps "
                                     f"the name, {others} {'is a copy' if n == 2 else 'are copies'}: remove")
        else:
            def fate(e):
                if e.get("sha256") is None and len(Path(e["path"]).parts) == 1 < len(Path(first).parts):
                    return f"{e['path']} is loose at the root: likely a copy of {first} — compare, then remove"
                return f"{e['path']} → {parent_label(e['path'], first)}-{name}"
            renames = "; ".join(fate(e) for e in copies[1:])
            rep.add("WARN", "names", f"{name} ×{n} — suggests {suggests}; candidate: {first} keeps the name; "
                                     f"{renames}")
    level = "WARN" if dup else "OK"
    rep.add(level, "names", f"{dup} duplicate name(s) among {len(entries)} {label}; {fixed} fixed by a runtime "
                            "(README, CLAUDE and AGENTS not counted)")
    return dup


def walk_entries(root, uploads=False):
    root = Path(root)
    files = upload_set(root) if uploads else walk(root)
    out = []
    for p in files:
        st = p.stat()
        out.append({"path": p.relative_to(root).as_posix(), "born": dt.datetime.fromtimestamp(st.st_mtime).isoformat(),
                    "sha256": sha(p)})
    return out


def listing_entries(path):
    out = []
    for d in load_listing(path):
        out.append({"path": d["path"], "born": d.get("created_at") or d.get("born"), "sha256": d.get("sha256")})
    return out


# ---------- size -------------------------------------------------------------------------------

def size(rep, cap, used=None, root=None):
    method = "the surface's own figure"
    if used is None:
        files = list(upload_set(root))
        used = sum(p.stat().st_size for p in files)
        method = f"bytes of the {len(files)} text file(s) the upload rule lets through (an estimate of the surface's figure)"
    pct = 100.0 * used / cap if cap else 0.0
    level = "FAIL" if used > cap else "WARN" if pct >= 80 else "OK"
    rep.add(level, "size", f"{used:,} of {cap:,} B ({pct:.1f}%) — {method}")
    return used


# ---------- queues -----------------------------------------------------------------------------

def dated_section(text, section):
    """Top-level list items under the first heading that names `section`, up to the next heading of the same
    or a higher level. Each item: (first line, first YYYY-MM-DD on it or None)."""
    lines = text.replace("\r\n", "\n").split("\n")
    start, depth = None, 0
    for i, l in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.*)$", l)
        if m and section.lower() in m.group(2).lower():
            start, depth = i + 1, len(m.group(1))
            break
    if start is None:
        return None
    items = []
    for l in lines[start:]:
        m = re.match(r"^(#{1,6})\s", l)
        if m and len(m.group(1)) <= depth:
            break
        if re.match(r"^[-*] ", l):
            d = DATE.search(l)
            items.append((l[2:].strip(), d.group(1) if d else None))
    return items


def queues(rep, repo, file=None, section=None, days=7, wip=None, day=None):
    now = today(day)
    if file:
        p = Path(file) if Path(file).is_absolute() else repo / file
        items = dated_section(text_of(p), section or "To apply") if p.is_file() else None
        if items is None:
            rep.add("WARN", "queues", f"{p.name}: no section '{section or 'To apply'}' to count")
        else:
            ages = [(now - dt.date.fromisoformat(d)).days for _, d in items if d]
            undated = [t for t, d in items if not d]
            old = [a for a in ages if a > days]
            level = "WARN" if old or undated else "OK"
            oldest = f"; oldest {max(ages)} day(s)" if ages else ""
            rep.add(level, "queues", f"{p.name} '{section or 'To apply'}': {len(old)} of {len(items)} item(s) older "
                                     f"than {days} day(s){oldest}" + (f"; {len(undated)} undated" if undated else ""))
    vdir = wire.virtual_dir(repo)
    led = vdir / "ongoing.json" if vdir else None
    if led and led.is_file():
        try:
            states = [i.get("state") for i in json.loads(led.read_text(encoding="utf-8")).get("items", [])]
        except ValueError:
            return rep.add("FAIL", "queues", "the ledger (ongoing.json) does not parse")
        review, draft = states.count("review"), states.count("draft")
        over = wip is not None and review > wip
        rep.add("WARN" if over else "OK", "queues",
                f"ledger: {review} in review" + (f" (WIP limit {wip})" if wip is not None else "") + f", {draft} draft(s), "
                f"{states.count('blocked')} blocked, {states.count('ongoing')} ongoing")
    elif not file:
        rep.add("INFO", "queues", "no ledger and no dated queue named: nothing to count")


# ---------- shortcuts (R11.8) ------------------------------------------------------------------

def run(cmd, cwd=None, timeout=120, stdin=None):
    return subprocess.run(cmd, cwd=cwd, input=stdin, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout)


def shortcuts(rep, repo):
    if not wire.virtual_dir(repo):
        return rep.add("INFO", "shortcuts", "no .shortcuts/.virtual here: nothing to check")
    vp = run([sys.executable, str(HERE / "vp.py"), "check", "--from", str(repo)], cwd=repo)
    lines = [l for l in vp.stdout.splitlines() if l.strip()]
    for l in lines:
        if l.startswith(("UNRESOLVED", "MISSING")):
            rep.add("FAIL", "shortcuts", "virtual path " + " ".join(l.split()))
    rep.add("OK" if vp.returncode == 0 else "FAIL", "shortcuts", "virtual paths: " + (lines[-1] if lines else "no answer"))
    for verb, label, fix in (("check", "entry index", "shortcuts.py check"), ("drift", "drift", "shortcuts.py peek, then index")):
        r = run([sys.executable, str(HERE / "shortcuts.py"), verb, "--repo", str(repo)], cwd=repo)
        said = [l for l in r.stdout.splitlines() if l.strip()]
        if r.returncode == 0:
            rep.add("OK", "shortcuts", f"{label}: {said[-1] if said else 'no answer'}")
            continue
        for l in said[:-1][:5]:
            rep.add("WARN", "shortcuts", f"{label} " + " ".join(l.split()))
        if tail := wire.left_out(len(said) - 1, 5, "line(s)", f"shortcuts.py {verb}"):
            rep.add("WARN", "shortcuts", f"{label} {tail}")
        rep.add("WARN", "shortcuts", f"{label}: {said[-1] if said else 'no answer'} -> {fix}")
    ix = run([sys.executable, str(HERE / "idx.py"), "--repo", str(repo), "check"], cwd=repo)
    rows = []
    for l in ix.stdout.splitlines():
        try:
            rows.append(json.loads(l))
        except ValueError:  # health: allow-silent idx.py answers in JSON lines; any other line is not an answer
            continue
    if ix.returncode == 2:
        err = next((r.get("error") for r in rows if r.get("error")), "no answer")
        return rep.add("WARN", "shortcuts", f"exact index: {err}")
    bad = [r for r in rows if r.get("status") in ("unresolved", "missing-file", "missing-node")]
    for r in bad:
        rep.add("FAIL", "shortcuts", f"index {r.get('status')}: {r.get('ref') or r.get('slice')}")
    cache = next((r for r in rows if r.get("check") == "cache"), {})
    drift = int(cache.get("drifted", 0)) + int(cache.get("deleted", 0))
    rep.add("WARN" if drift else "OK", "shortcuts",
            f"exact index: {cache.get('files', 0)} file(s), {cache.get('drifted', 0)} drifted, {cache.get('deleted', 0)} "
            f"deleted, {len(bad)} broken reference(s)" + ("; run idx.py build" if drift else ""))


# ---------- version and copies (R12) ----------------------------------------------------------

def vkey(v):
    """'2.10' > '2.9'; anything that is not a.b sorts first."""
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (-1,)


def version(rep, repo, plugin_root=ROOT):
    """The project against the installed regency: the gate, operations an update still owes, unverified drafts."""
    import migrate  # noqa: E402  (the version gate and the plan: library/migrations/README.md §2)
    if not wire.guidelines_root(repo):
        return rep.add("INFO", "version", "no guidelines here: nothing to fit to regency")
    code, line = migrate.gate(repo, plugin_root)
    rep.add(("OK", "WARN", "FAIL")[code], "version", line)
    if code == 0:
        pending = [op for op in migrate.plan(repo, plugin_root)["ops"] if op["op"] != "stamp"]
        if pending:
            shown = ", ".join(f"{op['op']} {op['path']}" for op in pending[:3])
            more = f" and {len(pending) - 3} more" if len(pending) > 3 else ""
            rep.add("WARN", "version", f"{len(pending)} update operation(s) pending though the stamp agrees "
                                       f"({shown}{more}) -> /regency:update:plan")
    if wire.virtual_dir(repo):
        r = run([sys.executable, str(HERE / "vp.py"), "drafts", "--from", str(repo)], cwd=repo)
        said = [l for l in r.stdout.splitlines() if l.strip()]
        rep.add("WARN" if r.returncode else "OK", "version", "drafts: " + (said[-1] if said else "no answer")
                + (" (vp.py drafts)" if r.returncode else ""))


def installed_copies(home=None):
    """Every installed regency on this machine: the CLI's cache and the account's synced copies (never .trash)."""
    base = Path(home or Path.home()) / ".claude" / "plugins"
    out = []
    for pat, kind in (("cache/*/*/*/.claude-plugin/plugin.json", "cache"), ("synced/*/*/.claude-plugin/plugin.json", "synced")):
        for mf in sorted(base.glob(pat)):
            try:
                d = json.loads(mf.read_text(encoding="utf-8"))
            except (ValueError, OSError):  # health: allow-silent an unreadable manifest is not a regency copy
                continue
            if d.get("name") != "regency":
                continue
            root = mf.parent.parent
            label = f"cache {root.parent.parent.name}/{root.parent.name}@{root.name}" if kind == "cache" else f"synced {root.name}"
            out.append({"label": label, "version": str(d.get("version")), "root": root})
    return out


MAX_REFS = 40  # branches the copies check reads: each costs git calls against every other


def branch_tips(root):
    """(branches, how many refs went unread): the branches (local and remote-tracking) that carry regency, and which
    of them are tips: no other one contains them. (None, 0) when the folder is not a git repository."""
    r = git(root, "for-each-ref", "--format=%(refname:short) %(objectname) %(refname)", "refs/heads", "refs/remotes")
    if r is None or r.returncode != 0:
        return None, 0
    refs, lines = [], r.stdout.splitlines()
    for line in lines[:MAX_REFS]:
        name, sha, full = line.split(" ", 2)
        if full.endswith("/HEAD"):
            continue
        shown = git(root, "show", f"{sha}:library/registry.json")
        try:
            v = json.loads(shown.stdout).get("version") if shown is not None and shown.returncode == 0 else None
        except ValueError:  # health: allow-silent a ref whose registry does not parse carries no version
            v = None
        if v is not None:
            refs.append({"ref": name, "sha": sha, "version": str(v)})
    shas = {x["sha"] for x in refs}
    contained = set()
    for a in shas:
        for b in shas - {a}:
            anc = git(root, "merge-base", "--is-ancestor", a, b)
            if anc is not None and anc.returncode == 0:
                contained.add(a)
                break
    for x in refs:
        x["tip"] = x["sha"] not in contained
    return refs, max(0, len(lines) - MAX_REFS)


def in_history(root, v):
    """True when some commit on any branch set library/registry.json to version v."""
    r = git(root, "log", "--all", "-1", "--format=%h", "-G", '"version": "' + re.escape(str(v)) + '"', "--", "library/registry.json")
    return bool(r is not None and r.returncode == 0 and r.stdout.strip())


def copies(rep, root=ROOT, home=None):
    """Split copies of regency (R12): one line of work, one version per content, nothing living only in a copy."""
    root = Path(root)
    try:
        here = json.loads((root / "library" / "registry.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return rep.add("FAIL", "copies", f"{root}: no library/registry.json, so not a regency folder")
    found = 0
    inst = installed_copies(home)
    refs, unread = branch_tips(root)
    if unread:
        found += rep.add("WARN", "copies", f"{unread} branch(es) not read (only the first {MAX_REFS} by name are), so a "
                                           "split among them goes unseen: git branch -a lists them") == "WARN"
    held = {here} | {x["version"] for x in refs or []}
    if len(inst) > 1:
        found += rep.add("WARN", "copies", f"{len(inst)} installed copies of regency on this machine ("
                         + ", ".join(f"{c['label']} {c['version']}" for c in inst)
                         + "): each one loads its skills and hooks; keep one") == "WARN"
    for c in inst:
        if c["version"] not in held and not (refs is not None and in_history(root, c["version"])):
            found += 1
            rep.add("WARN", "copies", f"installed {c['label']} carries {c['version']}, which neither this folder ({here}) "
                                      "nor any branch holds: its source lives only in the install")
        elif vkey(c["version"]) < vkey(here):
            rep.add("INFO", "copies", f"installed {c['label']} {c['version']} is behind this folder's {here}: "
                                      "/regency:latest moves it once this version is released")
    if refs is None:
        rep.add("UNCHECKED", "copies", f"{root.name}: not a git repository, so its branches cannot be compared")
    else:
        st = git(root, "status", "--porcelain")
        dirty = [l for l in (st.stdout if st is not None else "").splitlines() if l.strip()]
        if dirty:
            found += 1
            rep.add("WARN", "copies", f"this folder holds {len(dirty)} uncommitted file(s) on regency {here}: a copy "
                                      "that lives nowhere else until it is committed to a branch")
        tips = {}
        for x in refs:
            if x["tip"]:
                tips.setdefault(x["sha"], []).append(x)
        if len(tips) > 1:
            found += 1
            lines = [f"{'/'.join(x['ref'] for x in group)} {group[0]['version']}" for group in tips.values()]
            rep.add("WARN", "copies", f"{len(tips)} lines of work have split ({'; '.join(lines)}): no branch holds the "
                                      "others; merge them into one, or retire one (the Regent's act)")
            seen = {}
            for group in tips.values():
                seen.setdefault(group[0]["version"], []).append(group[0]["ref"])
            for v, names_ in seen.items():
                if len(names_) > 1:
                    rep.add("WARN", "copies", f"version {v} names {len(names_)} different contents ({', '.join(names_)}): "
                                              "a version must name one content")
        ahead = [x for x in refs if vkey(x["version"]) > vkey(here)]
        if ahead:
            found += 1
            rep.add("WARN", "copies", f"{', '.join(sorted({x['ref'] + ' ' + x['version'] for x in ahead}))} ahead of this "
                                      f"folder's {here}: this folder is not the newest copy")
    if not found:
        rep.add("OK", "copies", f"one line of work: this folder {here}"
                + (f", {len(refs)} branch(es) inside it" if refs else "")
                + (f", installed {', '.join(c['version'] for c in inst)}" if inst else ", no installed copy on this machine"))


# ---------- distributable (R11.7) --------------------------------------------------------------

def git(repo, *args):
    try:
        return run(["git", "-C", str(repo), *args], timeout=60)
    except (OSError, subprocess.TimeoutExpired):  # health: allow-silent the caller reports None as UNCHECKED
        return None


def distributable(rep, repo, listing=None, releases=()):
    st = git(repo, "status", "--porcelain")
    if st is None or st.returncode != 0:
        rep.add("UNCHECKED", "distributable", "not a git repository here: hand edits of generated files cannot be seen")
    else:
        edited = []
        for l in st.stdout.splitlines():
            path = l[3:].strip().strip('"')
            if l[:2].strip() in ("M", "MM", "AM", "RM") and (repo / path).is_file() and GENERATED_MARK.search(text_of(repo / path, 400)):
                edited.append(path)
        for p in edited:
            rep.add("FAIL", "distributable", f"{p} is generated and changed in the tree: edit its source, run the build (F4)")
        tracked = [l for l in (git(repo, "ls-files", "dist").stdout or "").splitlines() if l.strip()]
        if tracked:
            rep.add("WARN", "distributable", f"{len(tracked)} file(s) under dist/ are tracked by git: generated output is rebuilt, not kept")
        if not edited:
            rep.add("OK", "distributable", "no generated file changed by hand (F4)")
    if listing:
        bad = [d["path"] for d in load_listing(listing)
               if any(part in UPLOAD_SKIP_DIRS for part in Path(d["path"]).parts[:-1])
               or Path(d["path"]).suffix.lower() in ARCHIVES]
        for b in bad:
            rep.add("FAIL", "distributable", f"{b}: never uploaded (dist/, archives and generated files stay out)")
        if not bad:
            rep.add("OK", "distributable", "the uploaded set holds no dist/ output and no archive")
    for r in releases:
        r = Path(r) if Path(r).is_absolute() else repo / r
        hits = []
        for p in walk(r):
            if not is_text(p):
                continue
            for i, line in enumerate(text_of(p).splitlines(), 1):
                if re.search(r"[A-Za-z]:\\\\?Users\\|/home/[\w.-]+/|/Users/[\w.-]+/", line):
                    hits.append(f"{p.relative_to(r).as_posix()}:{i}")
        for h in hits:
            rep.add("WARN", "distributable", f"{h}: a machine path inside a release; releases run on their own paths (F5)")
        if not hits:
            rep.add("OK", "distributable", f"{r.name}: no machine path inside the release (F5)")


# ---------- engines (R11.9 - R11.16) -----------------------------------------------------------

def frontmatter_name(path):
    m = re.match(r"^﻿?---\n(.*?)\n---\n", text_of(path).replace("\r\n", "\n"), re.S)
    if not m:
        return None
    k = re.search(r"(?m)^name:\s*\"?([^\"\n]+)\"?\s*$", m.group(1))
    return k.group(1).strip() if k else None


def regency_engines():
    out = {}
    for p in sorted((ROOT / ENGINE_FILES).glob("*.md")):
        if p.name.endswith(".full.md"):
            continue
        n = frontmatter_name(p)
        if n:
            out[n] = p
    return out


def default_record():
    return Path.home() / ".claude" / "regency" / "engines.json"


def load_record(path):
    """The Regent's ratified record. Missing: empty. Unreadable: empty plus '_error', so nothing reads as AOK
    and nothing overwrites it."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"schema": 1, "copies": {}, "repos": {}}
    except (OSError, ValueError) as e:
        return {"schema": 1, "copies": {}, "repos": {}, "_error": f"{type(e).__name__}: {e}"}


def save_record(path, rec):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def copies_in(surface, root, bases):
    out = {}
    if not root or not Path(root).is_dir():
        return out
    for p in sorted(Path(root).glob("**/SKILL.md")):
        n = frontmatter_name(p)
        if n in bases:
            out.setdefault(f"{surface}:{n}", p)
    return out


def repo_key(repo):
    r = git(repo, "config", "--get", "remote.origin.url")
    url = r.stdout.strip() if r is not None and r.returncode == 0 else ""
    return url or Path(repo).resolve().as_posix()


def surfaces(machine, account):
    """The folders that hold each surface's skills. The playbook names them, since it knows the surface:
    machine defaults to ~/.claude/skills ('none' when this session is not on the Regent's machine); the
    account has no default (a claude.ai or cloud session passes the folder its skill listing shows)."""
    m = None if machine == "none" else Path(machine) if machine else Path.home() / ".claude" / "skills"
    a = Path(account) if account and account != "none" else None
    return m, a


def engines(rep, repo, machine=None, account=None, record=None):
    bases = regency_engines()
    rec = load_record(record or default_record())
    if rec.get("_error"):
        rep.add("WARN", "engines", f"the ratified record does not read ({rec['_error']}): every copy is judged as never ratified")
    m, a = surfaces(machine, account)
    if record is None and not default_record().is_file() and m is None:
        rep.add("UNCHECKED", "engines", "the ratified record lives on the Regent's machine (R11.15); not reachable "
                                        "here: reach it through the device bridge and pass --record")
    for surface, root in (("machine", m), ("account", a)):
        if root is None or not root.is_dir():
            rep.add("UNCHECKED", "engines", f"{surface} copies: not reachable from this surface (R11.14)")
            continue
        found = copies_in(surface, root, bases)
        rep.add("INFO", "engines", f"{surface}: read {root} ({len(found)} engine {'copy' if len(found) == 1 else 'copies'})")
        if not found:
            rep.add("INFO", "engines", f"{surface}: no engine copy beside regency's base")
        for key, p in found.items():
            h, name = sha(p), key.split(":", 1)[1]
            ratified = (rec.get("copies") or {}).get(key) or {}
            if h == sha(bases[name]):
                rep.add("AOK", "engines", f"{key}: same text as regency's base")
            elif ratified.get("sha256") == h:
                rep.add("AOK", "engines", f"{key}: the state you ratified on {ratified.get('ratified')}")
            else:
                why = "changed since you ratified it" if ratified else "never ratified"
                rep.add("STALE", "engines", f"{key}: differs from regency's base, {why} — ratify the current state, "
                                            "or deny it and regency's base comes back")
    g = wire.guidelines_root(repo)
    own = g / ".sources" / "ENGINES.md" if g else None
    if own and own.is_file():
        choice = (rec.get("repos") or {}).get(repo_key(repo)) or {}
        follow = choice.get("follow")
        if not follow:
            rep.add("WARN", "engines", "this project declares its engines (.sources/ENGINES.md): choose yours or the "
                                       "project's for this repository (R11.16)")
        elif follow == "project":
            ok = choice.get("sha256") == sha(own)
            rep.add("AOK" if ok else "STALE", "engines",
                    "the project's engines are in force here" + ("" if ok else ", and .sources/ENGINES.md changed since you accepted it"))
        else:
            rep.add("INFO", "engines", "your own engines are in force here; the project declares its own")
    elif g:
        rep.add("INFO", "engines", "this repository declares no engines of its own: yours are in force")


def engines_ratify(repo, key, record=None, follow=None, machine=None, account=None, day=None):
    rec = load_record(record or default_record())
    if rec.get("_error"):
        print(f"FAIL      engines: the ratified record does not read ({rec['_error']}); fix it by hand, nothing is overwritten")
        return 2
    stamp = today(day).isoformat()
    if key == "repo":
        if follow not in ("regent", "project"):
            print("FAIL      engines: ratify repo needs --follow regent|project")
            return 2
        g = wire.guidelines_root(repo)
        own = g / ".sources" / "ENGINES.md" if g else None
        entry = {"follow": follow, "ratified": stamp}
        if follow == "project" and own and own.is_file():
            entry["sha256"] = sha(own)
        rec.setdefault("repos", {})[repo_key(repo)] = entry
    else:
        m, a = surfaces(machine, account)
        bases = regency_engines()
        found = {**copies_in("machine", m, bases), **copies_in("account", a, bases)}
        if key not in found:
            print(f"FAIL      engines: no copy named {key} reachable here")
            return 2
        rec.setdefault("copies", {})[key] = {"sha256": sha(found[key]), "ratified": stamp}
    save_record(record or default_record(), rec)
    print(f"AOK       engines: {key} ratified on {stamp}")
    return 0


def engines_restore(key, machine=None, day=None):
    surface, _, name = key.partition(":")
    if surface != "machine":
        print(f"INFO      engines: {key} lives on the account; regency cannot write there: put "
              f"{ENGINE_FILES}/<engine>.md back as that skill's SKILL.md on the account, or remove the skill")
        return 2
    m, _ = surfaces(machine, None)
    bases = regency_engines()
    found = copies_in("machine", m, bases)
    if key not in found:
        print(f"FAIL      engines: no copy named {key} on this machine")
        return 2
    p = found[key]
    aside = p.with_name(f"SKILL.denied-{today(day).isoformat()}.md")
    p.rename(aside)
    shutil.copyfile(bases[name], p)
    print(f"OK        engines: {key} denied; your text moved aside to {aside.name}; regency's base is back")
    return 0


# ---------- hooks (R11.11) ---------------------------------------------------------------------

def state_bases():
    out = []
    for env in ("REGENCY_HOOK_STATE", "CLAUDE_PLUGIN_DATA"):
        if os.environ.get(env):
            out.append(Path(os.environ[env]))
    data = Path.home() / ".claude" / "plugins" / "data"
    if data.is_dir():
        out += sorted(p for p in data.iterdir() if p.is_dir() and p.name.startswith("regency"))
    out.append(Path(tempfile.gettempdir()) / "regency-hooks")
    return out


def wiring(plugin_root=ROOT):
    data = json.loads((Path(plugin_root) / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    pairs = set()
    for event, groups in (data.get("hooks") or {}).items():
        for g in groups:
            for h in g.get("hooks", []):
                m = re.search(r"scripts/([A-Za-z0-9_.-]+\.py)", h.get("command", ""))
                if m:
                    pairs.add((m.group(1), event))
    return sorted(pairs)


def hooks(rep, repo, plugin_root=ROOT, bases=None):
    """bases: where heartbeats live; the selftest passes its own, so the machine's real beats never leak in."""
    beats = {}
    for base in (state_bases() if bases is None else bases):
        d = base / "heartbeats"
        if d.is_dir():
            for f in d.iterdir():
                script, _, event = f.name.partition(".py.")
                key = (script + ".py", event)
                beats[key] = max(beats.get(key, ""), text_of(f).strip())
    journal = {}
    vdir = wire.virtual_dir(repo)
    jf = vdir / "checkpoints.jsonl" if vdir else None
    torn = 0
    if jf and jf.is_file():
        for l in jf.read_text(encoding="utf-8").splitlines():
            try:
                ev = json.loads(l).get("regency.event")
            except ValueError:
                torn += 1
                continue
            journal[ev] = journal.get(ev, 0) + 1
    if torn:
        rep.add("WARN", "hooks", f"{torn} journal line(s) do not parse: a recorder wrote a torn line")
    quiet = 0
    for script, event in wiring(plugin_root):
        last = beats.get((script, event))
        seen = journal.get(event, 0) if script == "hook-journal.py" else 0
        if last:
            rep.add("OK", "hooks", f"{script} on {event}: last fired {last}" + (f"; {seen} journal line(s) here" if seen else ""))
        else:
            quiet += 1
            rep.add("WARN", "hooks", f"{script} on {event}: no heartbeat on this machine — it has not run here, or ran "
                                     "before 2.11 wrote heartbeats; a hook whose script is missing fails open")
    if not beats:
        rep.add("INFO", "hooks", "no heartbeat yet: they start with 2.11; run a session with the plugin loaded, then look again")
    return quiet


# ---------- context (R11.13) -------------------------------------------------------------------

def description_chars(path):
    m = re.match(r"^\ufeff?---\n(.*?)\n---\n", text_of(path).replace("\r\n", "\n"), re.S)
    if not m:
        return 0
    total = 0
    for k in ("name", "description", "argument-hint"):
        f = re.search(rf"(?m)^{k}:\s*(.*)$", m.group(1))
        total += len(f.group(1)) if f else 0
    return total


def runtime_cost(plugin_root):
    """The runtime's own always-on count for the installed regency, when it is the version checked here."""
    cli = shutil.which("claude")
    if not cli:
        return None, None
    try:
        r = run([cli, "plugin", "details", "regency"], timeout=60)
    except (OSError, subprocess.TimeoutExpired):  # health: allow-silent no runtime figure: the estimate says so
        return None, None
    ver = re.search(r"(?m)^regency\s+(\S+)", r.stdout)
    tok = re.search(r"Always-on:\s*~?([\d,]+)\s*tok", r.stdout)
    if not (ver and tok):
        return None, None
    try:
        mine = json.loads((Path(plugin_root) / "library" / "registry.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError):  # health: allow-silent an unreadable registry means no version to compare
        mine = None
    return int(tok.group(1).replace(",", "")), ver.group(1) if ver.group(1) == mine else ("other", ver.group(1))


def context(rep, budget=None, plugin_root=ROOT, user_claude=None, runtime=True):
    root = Path(plugin_root)
    skills_chars = sum(description_chars(p) for p in root.glob("skills/*/SKILL.md"))
    uc = Path(user_claude) if user_claude else Path.home() / ".claude" / "CLAUDE.md"
    imported = 0
    if uc.is_file() and re.search(r"@\S*conventions\.md", text_of(uc)):
        imported = round(len(text_of(root / "library" / "conventions.md")) / 4)
    resume = round(wire.MAX_LINE / 4)
    figure, ver = runtime_cost(root) if runtime else (None, None)
    if figure is not None and not isinstance(ver, tuple):
        skills, method = figure, f"skills: the runtime's own count of regency {ver} (`claude plugin details regency`)"
    else:
        skills = round(skills_chars / 4)
        method = "skills: characters ÷ 4 of their names, descriptions and hints, which the runtime counts higher"
        if isinstance(ver, tuple):
            method += f"; the installed regency is {ver[1]}, its runtime count {figure:,}"
    parts = {"skills": skills, "conventions import": imported, "resume line (at most)": resume}
    total = sum(parts.values())
    detail = ", ".join(f"{k} {v:,}" for k, v in parts.items() if v)
    if budget is None:
        rep.add("INFO", "context", f"about {total:,} token(s) always on ({detail}); no budget set — {method}")
    else:
        rep.add("WARN" if total > budget else "OK", "context",
                f"about {total:,} of {budget:,} token(s) always on ({detail}) — {method}")
    return total


RULE_WORDS = {"never", "must", "only", "always", "not", "no", "cannot", "may", "refuse", "refuses", "stop", "nothing"}
RULE_LENGTH = 8    # words: a shorter sentence repeats by chance
NEAR = 0.7         # of the shorter sentence's three-word runs, shared
GENERATED = re.compile(r"<!--\s*regency:dispatch:begin.*?regency:dispatch:end\s*-->", re.S)
NOT_PROSE = (re.compile(r"\A---\n.*?\n---\n", re.S), GENERATED, re.compile(r"(?ms)^[ \t]*```.*?^[ \t]*```"))
SENTENCE = re.compile(r"(?:[^.;|\n]|[.;](?!\s)|\n(?!\s*(?:\n|[-*>#|]|\d+\.)))+")


def rules_in(text):
    """[(line, sentence, three-word runs)] of the normative sentences of a document's prose: its tables' cells count, a
    generated table, frontmatter and code do not."""
    text = text.replace("\r\n", "\n")
    for p in NOT_PROSE:
        text = p.sub(lambda m: "\n" * m.group().count("\n"), text)
    out = []
    for m in SENTENCE.finditer(text):
        words = re.findall(r"[^\W_]+", m.group().lower())
        if len(words) >= RULE_LENGTH and RULE_WORDS.intersection(words):
            lead = len(m.group()) - len(m.group().lstrip())
            out.append((text.count("\n", 0, m.start() + lead) + 1, " ".join(m.group().split()),
                        frozenset(zip(words, words[1:], words[2:]))))
    return out


def rule_files(root):
    """The files a session always carries or a command opens, the one that should hold a shared rule first."""
    root = Path(root)
    return [p for p in (root / "library" / "conventions.md", *sorted((root / "library" / "team").glob("*.md")), root / "CLAUDE.md",
                        *sorted(root.glob("skills/*/SKILL.md"))) if p.is_file()]


def duplicates(root):
    """[(share, [(file, line, sentence), ...])]: each rule two or more files state, in the same words or nearly. A group is
    one sentence and what resembles it, never a chain of resemblances."""
    rules = [(wire.rel_posix(p, root), *r) for p in rule_files(root) for r in rules_in(text_of(p))]
    index = {}
    for i, r in enumerate(rules):
        for run3 in r[3]:
            index.setdefault(run3, []).append(i)
    taken, out = set(), []
    for i, (f, line, sentence, runs) in enumerate(rules):
        if i in taken:
            continue
        shared = {}
        for run3 in runs:
            for j in index[run3]:
                if j > i and j not in taken and rules[j][0] != f:
                    shared[j] = shared.get(j, 0) + 1
        like = {j: k / min(len(runs), len(rules[j][3])) for j, k in shared.items()}
        like = {j: s for j, s in sorted(like.items()) if s >= NEAR}
        if like:
            taken.update(like)
            out.append((min(like.values()), [(f, line, sentence)] + [rules[j][:3] for j in like]))
    return out


def duplicated_rules(rep, listed, plugin_root=ROOT):
    found = duplicates(plugin_root)
    method = (f"sentences of {RULE_LENGTH}+ words holding a word such as never or only, {NEAR:.0%} of the shorter one's three-word "
              "runs shared; a likeness is no proof, and a contradiction is not looked for")
    if not listed:
        rep.add("INFO", "context", f"{len(found)} rule(s) stated in more than one always-on or playbook file "
                                   "(health.py context --duplicates lists them)")
        return found
    for share, places in found:
        rep.add("INFO", "context", f"rule in {len({p[0] for p in places})} files ({'same words' if share == 1 else f'{share:.0%} alike'}): "
                + " | ".join(f"{f}:{line} '{s}'" for f, line, s in places))
    rep.add("INFO", "context", f"{len(found)} rule(s) stated in more than one file; which copy becomes a pointer is the Regent's call — {method}")
    return found


# ---------- pipeline: watched runs and the silent-error scan -----------------------------------

def normalise(text, ignore):
    for pat in ignore:
        text = re.sub(pat, "<ignored>", text)
    return text.strip()


def watch_case(rep, repo, case):
    cid = case.get("id") or " ".join(case.get("run", []))
    expect = case.get("expect") or {}
    cwd = repo / case.get("cwd", ".")
    reach = set(expect.get("reach") or ["stdout", "stderr"])
    logs = [cwd / l for l in case.get("logs", [])]
    before = {l: (l.stat().st_size if l.is_file() else 0) for l in logs}

    def once():
        return run(case["run"], cwd=cwd, timeout=case.get("timeout", 60), stdin=case.get("stdin"))

    try:
        first = once()
    except FileNotFoundError as e:
        return rep.add("FAIL", "pipeline", f"{cid}: cannot run ({e.filename})")
    except subprocess.TimeoutExpired:
        return rep.add("FAIL", "pipeline", f"{cid}: no answer within {case.get('timeout', 60)} s")
    out, err = first.stdout.strip(), first.stderr.strip()
    want = expect.get("exit", 0)
    findings = 0
    if first.returncode != want:
        findings += 1
        if not out and not err:
            rep.add("FAIL", "pipeline", f"{cid}: silent error — exit {first.returncode} with no message at all")
        else:
            rep.add("FAIL", "pipeline", f"{cid}: exit {first.returncode}, expected {want}")
    seen = (out if "stdout" in reach else "") + (err if "stderr" in reach else "")
    hidden = (out if "stdout" not in reach else "") + (err if "stderr" not in reach else "")
    grew = [l.name for l in logs if l.is_file() and l.stat().st_size > before[l]]
    if (hidden or grew) and not seen:
        findings += 1
        where = " and ".join(([f"{'stderr' if err and 'stderr' not in reach else 'stdout'}"] if hidden else []) + grew)
        rep.add("WARN", "pipeline", f"{cid}: a readable message went to {where} only — nothing reaches the Regent "
                                    f"({'/'.join(sorted(reach))})")
    if expect.get("json"):
        try:
            json.loads(out)
        except ValueError:
            findings += 1
            rep.add("FAIL", "pipeline", f"{cid}: output is not JSON")
    if expect.get("stdout") and not re.search(expect["stdout"], out):
        findings += 1
        rep.add("FAIL", "pipeline", f"{cid}: output does not match /{expect['stdout']}/")
    if expect.get("stable", True):
        try:
            second = once()
        except (OSError, subprocess.TimeoutExpired):
            second = None
        if second is not None:
            ignore = case.get("ignore") or []
            a, b = normalise(first.stdout, ignore), normalise(second.stdout, ignore)
            if a != b:
                findings += 1
                ratio = difflib.SequenceMatcher(None, a, b).ratio()
                rep.add("WARN", "pipeline", f"{cid}: the same input gave two outputs — similarity {ratio:.2f} "
                                            "(declare volatile parts in 'ignore')")
    if not findings:
        rep.add("OK", "pipeline", f"{cid}: input -> process -> output holds")
    return findings


SILENT_BODY = (ast.Pass, ast.Continue)
SCAN_SUFFIXES = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".cs", ".java", ".go"}
EMPTY_CATCH = re.compile(r"catch\s*(\([^)]*\))?\s*\{\s*\}")
CATCH_NOOP = re.compile(r"\.catch\(\s*\(?\s*\w*\s*\)?\s*=>\s*(\{\s*\}|null|undefined)\s*\)")
GO_DROP = re.compile(r"if\s+err\s*!=\s*nil\s*\{\s*\}")


def silent_python(path, text):
    out = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return out
    lines = text.splitlines()

    def allowed(n):
        return 0 < n <= len(lines) and ALLOW_SILENT in lines[n - 1]

    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            body = node.body
            silent = all(isinstance(b, SILENT_BODY) or (isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant))
                         or (isinstance(b, ast.Return) and (b.value is None or isinstance(b.value, ast.Constant)))
                         for b in body)
            if silent:
                what = "bare except" if node.type is None else "an exception"
                out.append((node.lineno, f"{what} swallowed: nothing logged, nothing raised", allowed(node.lineno)))
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            f = node.value.func
            name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
            owner = f.value.id if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) else ""
            checked = any(k.arg == "check" for k in node.value.keywords)
            if (owner == "subprocess" and name in ("run", "call") and not checked) or (owner == "os" and name == "system"):
                out.append((node.lineno, f"{owner}.{name}() result dropped: a failing process passes in silence",
                            allowed(node.lineno)))
    return out


def silent_other(path, text):
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        for pat, what in ((EMPTY_CATCH, "empty catch"), (CATCH_NOOP, "promise error dropped"), (GO_DROP, "error checked, then dropped")):
            if pat.search(line):
                out.append((i, f"{what}: nothing logged, nothing raised", ALLOW_SILENT in line))
    return out


def scan(rep, repo, paths=None):
    roots = [Path(p) if Path(p).is_absolute() else repo / p for p in (paths or ["."])]
    found = allowed = files = 0
    for r in roots:
        for p in ([r] if r.is_file() else walk(r)):
            if p.suffix.lower() not in SCAN_SUFFIXES or not is_text(p):
                continue
            files += 1
            text = text_of(p)
            hits = silent_python(p, text) if p.suffix == ".py" else silent_other(p, text)
            for line, msg, ok in hits:
                rel = wire.rel_posix(p, repo) or p.as_posix()
                if ok:
                    allowed += 1
                else:
                    found += 1
                    rep.add("WARN", "pipeline", f"{rel}:{line}: {msg} (mark it '# {ALLOW_SILENT} <why>' if it is meant)")
    rep.add("WARN" if found else "OK", "pipeline",
            f"silent-error scan: {found} finding(s) in {files} file(s); {allowed} declared silent on purpose")
    return found


def pipeline(rep, repo, cases=None, scan_paths=None, runs=True, scanning=True):
    g = wire.guidelines_root(repo)
    cf = Path(cases) if cases else (g / HEALTH_DIR / "pipeline.json" if g else None)
    if runs:
        if cf and cf.is_file():
            data = json.loads(cf.read_text(encoding="utf-8"))
            for c in data.get("cases", []):
                watch_case(rep, repo, c)
        else:
            rep.add("INFO", "pipeline", "no cases declared (.shortcuts/.health/pipeline.json): only the scan ran")
    if scanning:
        scan(rep, repo, scan_paths)


# ---------- underuse ---------------------------------------------------------------------------

def underuse(rep, repo):
    g = wire.guidelines_root(repo)
    if not g:
        return rep.add("INFO", "underuse", "no guidelines root here")
    idle = 0
    for part in PARTS:
        d = g / part
        if not d.is_dir():
            continue
        held = [p for p in walk(d, WALK_SKIP | {".virtual"}) if p.name.lower() not in ("readme.md", ".gitkeep")]
        if not held:
            idle += 1
            rep.add("WARN", "underuse", f"{part}/ holds nothing but its README: rework it or cut it (the Regent decides)")
    loose = [p for p in g.iterdir() if p.is_file() and p.name.lower() not in ROOT_FILES_OK]
    for p in loose:
        rep.add("WARN", "underuse", f"{p.name} is loose at the guidelines root: place it in its part (library/layouts.md §2)")
    if not idle and not loose:
        rep.add("OK", "underuse", "every part holds work; nothing loose at the root")


# ---------- check sets: the appointment and the project runner ---------------------------------

def default_topics(repo):
    g = wire.guidelines_root(repo)
    plan = {"root": [{"id": "version", "check": "version", "args": {}, "why": "the project fits the installed regency"},
                     {"id": "names", "check": "names", "args": {"upload_set": True}, "why": "one record per subject"},
                     {"id": "underuse", "check": "underuse", "args": {}, "why": "specific parts over common-sense folders"},
                     {"id": "distributable", "check": "distributable", "args": {}, "why": "generated files are rebuilt, never edited (F4)"},
                     {"id": "pipeline", "check": "pipeline", "args": {}, "why": "every message reaches the Regent; no silent error"}]}
    if g and (g / ".shortcuts").is_dir():
        plan["shortcuts"] = [{"id": "shortcuts", "check": "shortcuts", "args": {}, "why": "lineage and index resolve"},
                             {"id": "queues", "check": "queues", "args": {"wip": 3}, "why": "WIP limit (P-14)"},
                             {"id": "hooks", "check": "hooks", "args": {}, "why": "a hook that never fires fails open"}]
    if g and (g / ".sources" / "ENGINES.md").is_file():
        plan["sources"] = [{"id": "engines", "check": "engines", "args": {}, "why": "the engines in force here (R11.16)"}]
    return plan


def appointment_plan(repo, out=None):
    g = wire.guidelines_root(repo)
    if not g:
        print("FAIL      appointment: no guidelines root here; /regency:init first")
        return 2
    parts = {p.name: sum(1 for _ in walk(p)) for p in sorted(g.iterdir()) if p.is_dir() and p.name.startswith(".")}
    existing = sorted(p.name for p in (g / HEALTH_DIR).glob("*.json")) if (g / HEALTH_DIR).is_dir() else []
    plan = {"schema": CHECK_SET_SCHEMA, "guidelines": wire.rel_posix(g, repo) or ".", "parts_seen": parts,
            "existing": existing, "topics": default_topics(repo)}
    plan["id"] = hashlib.sha256(json.dumps(plan["topics"], sort_keys=True).encode()).hexdigest()[:10]
    text = json.dumps(plan, indent=2, ensure_ascii=False)
    if out:
        Path(out).write_text(text + "\n", encoding="utf-8")
        print(f"INFO      appointment: plan {plan['id']} written to {out}: {sum(len(v) for v in plan['topics'].values())} topic(s) "
              f"in {len(plan['topics'])} part(s); nothing is written into the project before the Regent's yes")
    else:
        print(text)
    return 0


def appointment_write(repo, plan_file):
    g = wire.guidelines_root(repo)
    plan = json.loads(Path(plan_file).read_text(encoding="utf-8"))
    d = g / HEALTH_DIR
    d.mkdir(parents=True, exist_ok=True)
    wrote = []
    for part, topics in plan.get("topics", {}).items():
        target = d / f"{part}.json"
        body = {"schema": CHECK_SET_SCHEMA, "part": part,
                "topics": [dict(t, ratified=None) for t in topics]}
        text = json.dumps(body, indent=2, ensure_ascii=False) + "\n"
        if target.is_file() and target.read_text(encoding="utf-8") != text:
            target = target.with_name(target.name + ".template")
        target.write_text(text, encoding="utf-8")
        wrote.append(target.name)
    if plan.get("pipeline_cases"):
        target = d / "pipeline.json"
        text = json.dumps({"cases": plan["pipeline_cases"]}, indent=2, ensure_ascii=False) + "\n"
        if target.is_file() and target.read_text(encoding="utf-8") != text:
            target = target.with_name("pipeline.json.template")
        target.write_text(text, encoding="utf-8")
        wrote.append(target.name)
    print(f"INFO      appointment: wrote {', '.join(wrote)} into {wire.rel_posix(d, repo)}; every topic waits for the "
          "Regent's ratification (an agent never ratifies a check set it wrote)")
    return 0


def check_sets(repo):
    g = wire.guidelines_root(repo)
    d = g / HEALTH_DIR if g else None
    if not d or not d.is_dir():
        return []
    out = []
    for p in sorted(d.glob("*.json")):
        if p.name == "pipeline.json":
            continue
        try:
            out.append((p, json.loads(p.read_text(encoding="utf-8"))))
        except ValueError:
            out.append((p, None))
    return out


def appointment_ratify(repo, which, day=None):
    stamp, n = today(day).isoformat(), 0
    for p, body in check_sets(repo):
        if body is None or (which != "all" and body.get("part") != which):
            continue
        for t in body.get("topics", []):
            if not t.get("ratified"):
                t["ratified"] = stamp
                n += 1
        p.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"AOK       appointment: {n} topic(s) ratified on {stamp}")
    return 0


def run_topic(rep, repo, t):
    a = t.get("args") or {}
    c = t.get("check")
    if c == "names":
        root = Path(a["root"]) if a.get("root") else repo
        return names(rep, walk_entries(root, a.get("upload_set", False)), "files in the upload set" if a.get("upload_set") else "files")
    if c == "size":
        return size(rep, a.get("cap", 2_000_000), a.get("used"), repo)
    if c == "queues":
        return queues(rep, repo, a.get("file"), a.get("section"), a.get("days", 7), a.get("wip"))
    if c == "shortcuts":
        return shortcuts(rep, repo)
    if c == "version":
        return version(rep, repo)
    if c == "copies":
        return copies(rep, a.get("root") or ROOT, a.get("home"))
    if c == "distributable":
        return distributable(rep, repo, a.get("list"), a.get("release", []))
    if c == "engines":
        return engines(rep, repo, a.get("machine"), a.get("account"), a.get("record"))
    if c == "hooks":
        return hooks(rep, repo)
    if c == "context":
        duplicated_rules(rep, a.get("duplicates", False))
        return context(rep, a.get("budget"))
    if c == "pipeline":
        return pipeline(rep, repo, a.get("cases"), a.get("scan"), a.get("runs", True), a.get("scan_code", True))
    if c == "underuse":
        return underuse(rep, repo)
    if c == "command":
        try:
            r = run(a["run"], cwd=repo, timeout=a.get("timeout", 120))
        except (OSError, subprocess.TimeoutExpired) as e:
            return rep.add("FAIL", t.get("id", "command"), f"cannot run: {e}")
        return rep.add("OK" if r.returncode == a.get("exit", 0) else "FAIL", t.get("id", "command"),
                       f"exit {r.returncode}" + ("" if r.stdout.strip() else " (no output)"))
    return rep.add("FAIL", "project", f"topic {t.get('id')}: unknown check '{c}'")


def project(rep, repo):
    sets = check_sets(repo)
    if not sets:
        return rep.add("INFO", "project", "no check set yet: /regency:health:doctor assembles the project's caring topics")
    waiting = 0
    for p, body in sets:
        if body is None:
            rep.add("FAIL", "project", f"{p.name} does not parse")
            continue
        for t in body.get("topics", []):
            if t.get("ratified"):
                run_topic(rep, repo, t)
            else:
                waiting += 1
    if waiting:
        rep.add("INFO", "project", f"{waiting} topic(s) proposed, waiting for the Regent's ratification")


def harness(rep, plugin_root=ROOT):
    r = run([sys.executable, str(Path(plugin_root) / "scripts" / "doctor.py")], timeout=900)
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    for l in lines:
        if l.startswith("FAIL"):
            rep.add("FAIL", "harness", l[4:].strip())
    rep.add("OK" if r.returncode == 0 else "FAIL", "harness", lines[-1] if lines else "doctor gave no answer")


def overview(repo, plugin_root=ROOT, machine=None, account=None, record=None):
    rows = []
    for label, fn in (("harness", lambda r: harness(r, plugin_root)), ("copies", lambda r: copies(r, plugin_root)),
                      ("version", lambda r: version(r, repo, plugin_root)), ("project", lambda r: project(r, repo)),
                      ("hooks", lambda r: hooks(r, repo, plugin_root)), ("context", lambda r: context(r, None, plugin_root)),
                      ("engines", lambda r: engines(r, repo, machine, account, record)), ("underuse", lambda r: underuse(r, repo))):
        sub = Report()
        try:
            fn(sub)
        except Exception as e:  # noqa: BLE001 - one broken check must not hide the others
            sub.add("FAIL", label, f"crashed: {type(e).__name__}: {e}")
        sub = settle(sub, repo)
        counts = {l: sum(1 for i in sub.items if i[0] == l) for l in LEVELS}
        tally = ", ".join(f"{n} {l.lower()}" for l, n in counts.items() if n and l not in ("OK", "INFO"))
        rows.append((sub.worst(), label, tally or "all clear"))
    rep = Report()
    for lvl, label, tally in rows:
        rep.add(lvl, label, tally + f" — /regency:health:{label}")
    return rep


# ---------- selftest ---------------------------------------------------------------------------

def selftest():
    cases = []

    def case(ok, label):
        cases.append((bool(ok), label))

    def has(rep, level, needle):
        return any(i[0] == level and needle in i[2] for i in rep.items)

    def quiet(fn, *args, **kw):
        with contextlib.redirect_stdout(io.StringIO()):
            return fn(*args, **kw)

    keep = dict(os.environ)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            os.environ["REGENCY_HOOK_STATE"] = str(tmp / "state")

            # names
            rep = Report()
            names(rep, [{"path": "a/theme.css", "born": "1", "sha256": "x"}, {"path": "b/tokens/theme.css", "born": "2", "sha256": "y"},
                        {"path": "regency/library/ids.md", "born": "1", "sha256": "s"}, {"path": "ids.md", "born": "2", "sha256": "s"},
                        {"path": "skills/a/SKILL.md"}, {"path": "skills/b/SKILL.md"},
                        {"path": "x/README.md"}, {"path": "y/README.md"}, {"path": "solo.txt"}])
            case(has(rep, "WARN", "theme.css ×2 — suggests theme1.css, theme2.css; candidate: a/theme.css keeps the name; b/tokens/theme.css → tokens-theme.css"),
                 "names: distinct copies get numbered suggestions and a candidate owner (R11.2)")
            case(has(rep, "WARN", "ids.md ×2 (identical)") and has(rep, "WARN", "ids.md is a copy: remove"),
                 "names: identical copies are called copies, the first keeps the name")
            case(has(rep, "INFO", "SKILL.md ×2: fixed by its runtime"), "names: a runtime-fixed name is reported once as fixed (N1)")
            case(not any("README.md ×" in i[2] for i in rep.items), "names: README / CLAUDE / AGENTS are not counted")
            case(has(rep, "WARN", "2 duplicate name(s) among 9 files; 1 fixed"), "names: the summary counts duplicates and fixed names")
            rep = Report()
            names(rep, [{"path": "conventions.md"}, {"path": "regency/library/conventions.md"}])
            case(has(rep, "WARN", "candidate: regency/library/conventions.md keeps the name; conventions.md is loose at the root"),
                 "names: with no dates, the copy in a specific folder keeps the name over a loose one")
            rep = Report()
            names(rep, [{"path": "one.md"}, {"path": "two.md"}])
            case(has(rep, "OK", "0 duplicate name(s)"), "names: no duplicate, OK")

            # size
            for used, lvl in ((500, "OK"), (1900, "WARN"), (2100, "FAIL")):
                rep = Report()
                size(rep, 2000, used)
                case(rep.items[0][0] == lvl, f"size: {used} of 2000 is {lvl}")
            up = tmp / "up"
            for rel, body in {"docs/a.md": "a" * 100, "dist/book.html": "b" * 900, "x.tgz": "c" * 900,
                              "commands/x.md": "<!-- generated by scripts/build.py; do not edit -->\n" + "d" * 900}.items():
                (up / rel).parent.mkdir(parents=True, exist_ok=True)
                (up / rel).write_text(body, encoding="utf-8")
            rep = Report()
            case(size(rep, 1000, None, up) == 100, "size: the upload set leaves out dist/, archives and generated files")

            # repo fixture
            repo = wire.build_fixture(tmp / "proj")
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"], check=True)
            g = repo / ".guidelines"

            # queues
            q = g / ".plan" / "QUEUE.md"
            q.write_text("# Q\n\n## To apply\n\n- **2026-10-01 · old**\n- **2026-10-25 · fresh**\n- undated item\n\n## Done\n\n- 2020-01-01\n",
                         encoding="utf-8")
            rep = Report()
            queues(rep, repo, ".guidelines/.plan/QUEUE.md", "To apply", 7, 0, "2026-10-28")
            case(has(rep, "WARN", "1 of 3 item(s) older than 7 day(s); oldest 27 day(s); 1 undated"),
                 "queues: dated items counted by age, undated ones flagged, the next section left out")
            case(has(rep, "WARN", "1 in review (WIP limit 0)"), "queues: the review count over its WIP limit is a finding (P-14)")

            # distributable
            gen = repo / "src" / "Gen.cs"
            gen.parent.mkdir(parents=True, exist_ok=True)
            gen.write_text("// generated by tool; do not edit\nclass A {}\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "gen"], check=True)
            gen.write_text("// generated by tool; do not edit\nclass A { int hand; }\n", encoding="utf-8")
            lst = tmp / "listing.json"
            lst.write_text(json.dumps({"docs": [{"path": "book/dist/BOOK.html"}, {"path": "Docs/ch01.md"}],
                                       "files": [{"path": "book/dist/sync09.tgz"}]}), encoding="utf-8")
            rel_dir = repo / "release"
            rel_dir.mkdir()
            machine_path = "/" + "/".join(("home", "someone", "app"))  # built here, so this file carries no machine path
            (rel_dir / "run.py").write_text(f"ROOT = '{machine_path}'\n", encoding="utf-8")
            rep = Report()
            distributable(rep, repo, lst, ["release"])
            case(has(rep, "FAIL", "src/Gen.cs is generated and changed in the tree"), "distributable: a hand-edited generated file FAILs (F4)")
            case(has(rep, "FAIL", "book/dist/BOOK.html: never uploaded") and has(rep, "FAIL", "sync09.tgz: never uploaded")
                 and not has(rep, "FAIL", "Docs/ch01.md"), "distributable: dist/ output and archives in an uploaded set FAIL")
            case(has(rep, "WARN", "run.py:1: a machine path inside a release"), "distributable: a machine path in a release WARNs (F5)")
            gen.write_text("// generated by tool; do not edit\nclass A {}\n", encoding="utf-8")

            # engines
            bases = regency_engines()
            name = sorted(bases)[0]
            mach, acct, record = tmp / "machine", tmp / "account", tmp / "engines.json"
            (mach / name).mkdir(parents=True)
            shutil.copyfile(bases[name], mach / name / "SKILL.md")
            (acct / name).mkdir(parents=True)
            (acct / name / "SKILL.md").write_text(bases[name].read_text(encoding="utf-8") + "\nAccount change.\n", encoding="utf-8")
            rep = Report()
            engines(rep, repo, mach, acct, record)
            case(has(rep, "AOK", f"machine:{name}: same text as regency's base"), "engines: a copy equal to the base is AOK")
            case(has(rep, "STALE", f"account:{name}: differs from regency's base, never ratified"),
                 "engines: a modified, never-ratified copy is STALE, never AOK (T5)")
            quiet(engines_ratify, repo, f"account:{name}", record, machine=mach, account=acct, day="2026-10-28")
            rep = Report()
            engines(rep, repo, mach, acct, record)
            case(has(rep, "AOK", f"account:{name}: the state you ratified on 2026-10-28"), "engines: the Regent's ratification makes it AOK")
            (acct / name / "SKILL.md").write_text((acct / name / "SKILL.md").read_text(encoding="utf-8") + "Changed again.\n", encoding="utf-8")
            rep = Report()
            engines(rep, repo, mach, acct, record)
            case(has(rep, "STALE", "changed since you ratified it"), "engines: a change after ratification is STALE again")
            mine = bases[name].read_text(encoding="utf-8") + "\nMy own change.\n"
            (mach / name / "SKILL.md").write_text(mine, encoding="utf-8")
            quiet(engines_restore, f"machine:{name}", mach, "2026-10-28")
            case((mach / name / "SKILL.denied-2026-10-28.md").read_text(encoding="utf-8") == mine
                 and sha(mach / name / "SKILL.md") == sha(bases[name]), "engines: a denial moves the text aside and brings the base back")
            rep = Report()
            engines(rep, repo, tmp / "nowhere", acct, record)
            case(has(rep, "UNCHECKED", "machine copies: not reachable"), "engines: an unreachable surface is UNCHECKED, never AOK (R11.14)")
            (g / ".sources").mkdir(exist_ok=True)
            (g / ".sources" / "ENGINES.md").write_text("# Engines of this project\n", encoding="utf-8")
            rep = Report()
            engines(rep, repo, mach, acct, record)
            case(has(rep, "WARN", "choose yours or the project's"), "engines: a project with its own engines asks for the choice (R11.16)")
            quiet(engines_ratify, repo, "repo", record, follow="project", day="2026-10-28")
            rep = Report()
            engines(rep, repo, mach, acct, record)
            case(has(rep, "AOK", "the project's engines are in force here"), "engines: the accepted project layer is AOK")
            case(repo_key(repo) in load_record(record)["repos"], "engines: the choice is recorded on the machine, keyed by repository")
            bad = tmp / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            rep = Report()
            engines(rep, repo, mach, acct, bad)
            code_ = quiet(engines_ratify, repo, "repo", bad, follow="regent")
            case(has(rep, "WARN", "the ratified record does not read") and code_ == 2 and bad.read_text(encoding="utf-8") == "{not json",
                 "engines: an unreadable record is reported and never overwritten")

            # hooks: heartbeats from the wire
            plug = tmp / "plug"
            (plug / "hooks").mkdir(parents=True)
            (plug / "hooks" / "hooks.json").write_text(json.dumps({"hooks": {
                "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "python ${CLAUDE_PLUGIN_ROOT}/scripts/hook-verbs.py"}]}],
                "SessionStart": [{"matcher": "startup", "hooks": [{"type": "command", "command": "python ${CLAUDE_PLUGIN_ROOT}/scripts/hook-resume.py"}]}]}}),
                encoding="utf-8")
            argv0 = sys.argv[0]
            sys.argv[0] = str(HERE / "hook-verbs.py")
            wire.heartbeat({"hook_event_name": "UserPromptSubmit"})
            sys.argv[0] = argv0
            served = subprocess.run([sys.executable, str(HERE / "hook-resume.py")], input=json.dumps(
                {"hook_event_name": "SessionStart", "source": "startup", "cwd": str(tmp)}), capture_output=True, text=True,
                env=dict(os.environ), cwd=str(tmp), timeout=60)
            case(served.returncode == 0 and (tmp / "state" / "heartbeats" / "hook-resume.py.SessionStart").is_file(),
                 "hooks: a hook run through the wire (serve) leaves its heartbeat")
            beat = tmp / "state" / "heartbeats" / "hook-resume.py.SessionStart"
            if beat.is_file():
                beat.rename(tmp / "moved-beat")
            rep = Report()
            hooks(rep, repo, plug, bases=[tmp / "state"])
            case(has(rep, "OK", "hook-verbs.py on UserPromptSubmit: last fired"), "hooks: a hook that fired has a heartbeat")
            case(has(rep, "WARN", "hook-resume.py on SessionStart: no heartbeat"), "hooks: a wired hook that never fired is a finding")

            # context
            (plug / "skills" / "a").mkdir(parents=True)
            (plug / "skills" / "a" / "SKILL.md").write_text("---\nname: a\ndescription: \"" + "x" * 3996 + "\"\n---\n", encoding="utf-8")
            (plug / "library").mkdir()
            (plug / "library" / "conventions.md").write_text("c" * 400, encoding="utf-8")
            uc = tmp / "CLAUDE.md"
            uc.write_text("@/somewhere/library/conventions.md\n", encoding="utf-8")
            rep = Report()
            total = context(rep, 100, plug, uc, runtime=False)
            case(total == round(4001 / 4) + 100 + round(wire.MAX_LINE / 4) and has(rep, "WARN", "of 100 token(s)"),
                 "context: always-on cost counted with its method, over budget is a finding")

            (plug / "library" / "team").mkdir()
            (plug / "library" / "conventions.md").write_text(
                "# C\n\nAgents never push `main`;\nthe final push of it is the Regent's own.\n\nAgents commit in small steps, "
                "each of them green and described.\n", encoding="utf-8")
            (plug / "library" / "team" / "T.md").write_text(
                "| a | The final push of it is only the Regent's own |\n\nA return never travels without the artefact it cites.\n", encoding="utf-8")
            (plug / "skills" / "a" / "SKILL.md").write_text(
                "---\nname: a\ndescription: a return never travels without the artefact it cites\n---\n\n- A return never travels, in any "
                "stage, without the artefact it cites.\n- Agents commit in small steps, each of them green and described.\n"
                "```\nA return never travels without the artefact it cites.\n```\n", encoding="utf-8")
            (plug / "CLAUDE.md").write_text(
                "<!-- regency:dispatch:begin -->\nA return never travels without the artefact it cites.\n<!-- regency:dispatch:end -->\n\n"
                "A return never travels without the artefact it cites. Never stop.\n", encoding="utf-8")
            found = duplicates(plug)
            places = [[(f, line) for f, line, _ in p] for _, p in found]
            case(places == [[("library/team/T.md", 3), ("CLAUDE.md", 5), ("skills/a/SKILL.md", 6)]],
                 f"context: a rule three files state is one finding, nearly the same words included; code, frontmatter and a generated table do not count ({places})")
            rep = Report()
            duplicated_rules(rep, True, plug)
            case(has(rep, "INFO", "library/team/T.md:3 'A return never travels"), "context --duplicates: each finding quotes the sentence")
            case(has(rep, "INFO", "a contradiction is not looked for"), "context --duplicates: its method and its limit are said")
            rep = Report()
            duplicated_rules(rep, False, plug)
            case(has(rep, "INFO", "1 rule(s) stated in more than one"), "context: without the flag, the count alone")

            # pipeline
            py = sys.executable
            cases_file = tmp / "cases.json"
            cases_file.write_text(json.dumps({"cases": [
                {"id": "fine", "run": [py, "-c", "print('ok')"], "expect": {"stdout": "^ok$"}},
                {"id": "silent", "run": [py, "-c", "import sys; sys.exit(3)"]},
                {"id": "hidden", "run": [py, "-c", "import sys; sys.stderr.write('boom'); sys.exit(0)"], "expect": {"reach": ["stdout"]}},
                {"id": "drift", "run": [py, "-c", "import random; print(random.random())"]},
                {"id": "drift-ignored", "run": [py, "-c", "import random; print('v', random.random())"], "ignore": [r"0\.\d+"]},
                {"id": "shape", "run": [py, "-c", "print('not json')"], "expect": {"json": True}}]}), encoding="utf-8")
            code = repo / "app"
            code.mkdir()
            (code / "a.py").write_text("import subprocess\ntry:\n    x = 1\nexcept Exception:\n    pass\n"
                                       "try:\n    y = 2\nexcept ValueError:  # health: allow-silent the parse is optional\n    pass\n"
                                       "subprocess.run(['x'])\nsubprocess.run(['y'], check=True)\n", encoding="utf-8")
            (code / "b.ts").write_text("try { go() } catch (e) {}\np.catch(() => {})\n", encoding="utf-8")
            rep = Report()
            pipeline(rep, repo, cases_file, ["app"])
            case(has(rep, "OK", "fine: input -> process -> output holds"), "pipeline: a clean run holds")
            case(has(rep, "FAIL", "silent: silent error — exit 3 with no message"), "pipeline: a silent error FAILs")
            case(has(rep, "WARN", "hidden: a readable message went to stderr only"), "pipeline: a message that never reaches the Regent is a finding")
            case(has(rep, "WARN", "drift: the same input gave two outputs — similarity"), "pipeline: an inconsistent output is measured")
            case(has(rep, "OK", "drift-ignored: input -> process -> output holds"), "pipeline: declared volatile parts are ignored")
            case(has(rep, "FAIL", "shape: output is not JSON"), "pipeline: an output of the wrong shape FAILs")
            case(has(rep, "WARN", "app/a.py:4: an exception swallowed"), "scan: a swallowed exception is found")
            case(has(rep, "WARN", "app/a.py:10: subprocess.run() result dropped") and not has(rep, "WARN", "app/a.py:11"),
                 "scan: a dropped process result is found; check=True is not")
            case(has(rep, "WARN", "app/b.ts:1: empty catch") and has(rep, "WARN", "app/b.ts:2: promise error dropped"),
                 "scan: empty catches in other languages are found")
            case(has(rep, "OK", "4 finding(s) in 2 file(s); 1 declared silent on purpose") or
                 has(rep, "WARN", "4 finding(s) in 2 file(s); 1 declared silent on purpose"), "scan: a declared silence is counted, not hidden")

            # shortcuts, read-only: the entry index and its drift join the report, and nothing is created
            rep = Report()
            shortcuts(rep, repo)
            vd = g / ".shortcuts/.virtual"
            case(has(rep, "WARN", "entry index") and has(rep, "WARN", "no store yet")
                 and not (vd / "index.sqlite").exists() and not (vd / ".gitignore").exists(),
                 "shortcuts: the entry index and drift are reported, and a health run creates no store (R12)")

            # version: the gate, owed operations, drafts
            import migrate  # noqa: E402
            rep = Report()
            version(rep, repo)
            case(has(rep, "WARN", "no regency stamp") or has(rep, "WARN", "run /regency:update"), "version: an unstamped project is behind")
            migrate.write_stamp(g, ROOT)
            rep = Report()
            version(rep, repo)
            case(has(rep, "OK", "agree") and has(rep, "WARN", "update operation(s) pending though the stamp agrees"),
                 "version: a stamp that agrees with operations still owed is a finding")
            case(has(rep, "OK", "drafts: 0 unverified"), "version: no draft, OK")
            led = vd / "ongoing.json"
            keep_led = led.read_text(encoding="utf-8")
            data = json.loads(keep_led)
            data["items"].append({"id": "M09.S01.T01", "title": "x", "state": "draft", "where": ["branch:plumbing"]})
            led.write_text(json.dumps(data), encoding="utf-8")
            rep = Report()
            version(rep, repo)
            case(has(rep, "WARN", "1 unverified draft(s)"), "version: an unverified draft is a finding")
            led.write_text(keep_led, encoding="utf-8")
            stamp = g / migrate.STAMP
            stamp.write_text(json.dumps({"schema": 1, "regency": "999.0"}), encoding="utf-8")
            rep = Report()
            version(rep, repo)
            case(rep.items[0][0] == "FAIL", "version: a project newer than the installed regency FAILs")
            stamp.unlink()

            # copies: one line of work, split lines, a version naming two contents, a copy living only in an install
            reg, home = tmp / "regcopy", tmp / "home"
            (reg / "library").mkdir(parents=True)

            def gr(*args):
                subprocess.run(["git", "-C", str(reg), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                                *args], check=True, capture_output=True)

            def ver(v, extra=None):
                (reg / "library" / "registry.json").write_text(json.dumps({"version": v}), encoding="utf-8")
                if extra:
                    (reg / extra).write_text(extra, encoding="utf-8")
                gr("add", "-A")
                gr("commit", "-qm", v)

            def install(name, v):
                m = home / ".claude/plugins/synced/acct" / name / ".claude-plugin"
                m.mkdir(parents=True, exist_ok=True)
                (m / "plugin.json").write_text(json.dumps({"name": "regency", "version": v}), encoding="utf-8")

            gr("init", "-q")
            gr("checkout", "-qb", "main")
            ver("2.11")
            install("regency", "2.11")
            gr("checkout", "-qb", "plumbing")
            ver("2.12")
            rep = Report()
            copies(rep, reg, home)
            case(has(rep, "OK", "one line of work") and has(rep, "INFO", "2.11 is behind this folder's 2.12"),
                 "copies: a branch inside another is one line of work; an older install is only behind")
            gr("checkout", "-q", "main")
            gr("checkout", "-qb", "side")
            ver("2.4", "a.txt")
            gr("checkout", "-q", "main")
            gr("checkout", "-qb", "side2")
            ver("2.4", "b.txt")
            install("regency~g2", "2.9")
            (reg / "loose.txt").write_text("x", encoding="utf-8")
            rep = Report()
            copies(rep, reg, home)
            case(has(rep, "WARN", "3 lines of work have split"), "copies: tips no branch holds are split lines of work")
            case(has(rep, "WARN", "version 2.4 names 2 different contents"), "copies: one version naming two contents is a finding")
            case(has(rep, "WARN", "2 installed copies"), "copies: two installs of regency on one machine are a finding")
            case(has(rep, "WARN", "carries 2.9, which neither this folder"), "copies: a version no branch ever held lives only in the install")
            case(has(rep, "WARN", "1 uncommitted file(s)"), "copies: uncommitted work is a copy that lives nowhere else")
            case(has(rep, "WARN", "plumbing 2.12 ahead of this folder's 2.4"), "copies: a branch ahead of the folder is named")
            global MAX_REFS
            kept, MAX_REFS = MAX_REFS, 1
            try:
                rep = Report()
                copies(rep, reg, home)
            finally:
                MAX_REFS = kept
            case(has(rep, "WARN", "3 branch(es) not read"), "copies: branches past the cap are said to be unread")
            plain = tmp / "plainreg"
            (plain / "library").mkdir(parents=True)
            (plain / "library" / "registry.json").write_text('{"version": "2.12"}', encoding="utf-8")
            rep = Report()
            copies(rep, plain, tmp / "nohome")
            case(has(rep, "UNCHECKED", "not a git repository"), "copies: without git the branches are UNCHECKED, never clean")

            # underuse
            (g / ".changelog").mkdir(exist_ok=True)
            (g / ".changelog" / "README.md").write_text("# changelog\n", encoding="utf-8")
            (g / "notes.txt").write_text("loose\n", encoding="utf-8")
            rep = Report()
            underuse(rep, repo)
            case(has(rep, "WARN", ".changelog/ holds nothing but its README"), "underuse: a part with only its README is a finding")
            case(has(rep, "WARN", "notes.txt is loose at the guidelines root"), "underuse: a loose file at the root is a finding")

            # appointment and project
            planf = tmp / "plan.json"
            quiet(appointment_plan, repo, planf)
            plan = json.loads(planf.read_text(encoding="utf-8"))
            case("root" in plan["topics"] and "shortcuts" in plan["topics"] and "sources" in plan["topics"],
                 "appointment: the plan proposes topics for the parts the project has")
            case(not (g / HEALTH_DIR).exists(), "appointment: a plan writes nothing into the project")
            plan["pipeline_cases"] = [{"id": "hello", "run": [sys.executable, "-c", "print('hi')"]}]
            planf.write_text(json.dumps(plan), encoding="utf-8")
            quiet(appointment_write, repo, planf)
            case(json.loads((g / HEALTH_DIR / "pipeline.json").read_text(encoding="utf-8"))["cases"][0]["id"] == "hello",
                 "appointment: accepted pipeline cases land beside the check sets")
            rep = Report()
            project(rep, repo)
            case(has(rep, "INFO", "proposed, waiting for the Regent's ratification") and not any(i[1] == "names" for i in rep.items),
                 "project: unratified topics wait and do not run")
            quiet(appointment_ratify, repo, "root", "2026-10-28")
            rep = Report()
            project(rep, repo)
            case(any(i[1] == "names" for i in rep.items) and any(i[1] == "underuse" for i in rep.items),
                 "project: ratified topics run")
            body = json.loads((g / HEALTH_DIR / "root.json").read_text(encoding="utf-8"))
            body["topics"].append({"id": "x", "check": "nonsense", "ratified": "2026-10-28"})
            (g / HEALTH_DIR / "root.json").write_text(json.dumps(body), encoding="utf-8")
            rep = Report()
            project(rep, repo)
            case(has(rep, "FAIL", "unknown check 'nonsense'"), "project: an unknown check FAILs loudly")
            quiet(appointment_write, repo, planf)
            case((g / HEALTH_DIR / "root.json.template").is_file(), "appointment: an edited check set is never overwritten")

            # answered alarms
            repo = tmp / "alarms"
            (repo / ".guidelines").mkdir(parents=True)
            row = "names: a|b.css ×2 — suggests x"
            rep = Report()
            rep.add("WARN", "names", "a|b.css ×2 — suggests x")
            rep.add("WARN", "names", "c.css ×2 — suggests y")
            rep.add("FAIL", "names", "a|b.css ×2 — suggests x")
            case(settle(rep, repo).items == rep.items, "answered: with no record every alarm rings")
            case(quiet(answer, repo, "WARN      " + row, "both files are meant", "2026-12-29") == 0
                 and quiet(answer, repo, row, "again") == 0
                 and (repo / ".guidelines" / WARNINGS).read_text(encoding="utf-8").count("both files are meant") == 1
                 and "again |" not in (repo / ".guidelines" / WARNINGS).read_text(encoding="utf-8"),
                 "answered: an alarm is recorded once, a | in it kept")
            got = settle(rep, repo)
            case(got.items == [("WARN", "names", "c.css ×2 — suggests y"), ("FAIL", "names", "a|b.css ×2 — suggests x"),
                               ("AOK", "answered", f"1 alarm(s) the Regent already answered ({WARNINGS})")],
                 "answered: it is counted and not raised; another alarm and a FAIL still ring")
            case([quiet(answer, repo, *x) for x in ((row, " "), ("FAIL names: x", "no"), ("no check", "no"),
                                                    ("names: 2 warn — /regency:health:names", "no"))] == [2] * 4
                 and quiet(answer, tmp, row, "yes") == 2,
                 "answered: no words, a FAIL, no finding, a summary line or no guidelines root records nothing")
            quiet(answer, repo, "queues: B.md 'To apply': 1 of 3 item(s) older than 7 day(s); oldest 9 day(s)", "waits on purpose")
            rep = Report()
            rep.add("WARN", "queues", "B.md 'To apply': 1 of 3 item(s) older than 7 day(s); oldest 12 day(s)")
            aged = settle(rep, repo).worst()
            rep.add("WARN", "queues", "B.md 'To apply': 2 of 3 item(s) older than 7 day(s); oldest 12 day(s)")
            case(aged == "AOK" and settle(rep, repo).worst() == "WARN", "answered: an item's age alone does not ring; a second old item does")
            (repo / ".guidelines" / WARNINGS).write_text(f"| 2026-12-29 | {row.replace('|', chr(92) + '|')} | |\n| soon | names: z | ok |\n",
                                                         encoding="utf-8")
            case(answered(repo) == {}, "answered: a row with no answer or no date settles nothing")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code_ = cli(["--repo", str(repo), "answer", "--alarm", row, "--words", "x"])
            case(code_ == 2 and "--yes" in buf.getvalue(), "answered: nothing is recorded without --yes")
    finally:
        os.environ.clear()
        os.environ.update(keep)
    for ok, label in cases:
        print(f"{'pass' if ok else 'MISS'}  {label}")
    missed = sum(1 for ok, _ in cases if not ok)
    print(f"health selftest: {len(cases) - missed}/{len(cases)} {'ok' if not missed else 'MISSED'}")
    return 1 if missed else 0


# ---------- command line -----------------------------------------------------------------------

def cli(argv):
    if "--selftest" in argv:
        return selftest()
    ap = argparse.ArgumentParser(prog="health.py", description=__doc__.split("\n")[0])
    ap.add_argument("--repo")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("names")
    s.add_argument("--root")
    s.add_argument("--list")
    s.add_argument("--upload-set", action="store_true")
    s = sub.add_parser("size")
    s.add_argument("--used", type=int)
    s.add_argument("--cap", type=int, default=2_000_000)
    s.add_argument("--root")
    s = sub.add_parser("queues")
    s.add_argument("--file")
    s.add_argument("--section")
    s.add_argument("--days", type=int, default=7)
    s.add_argument("--wip", type=int)
    s.add_argument("--today")
    sub.add_parser("shortcuts")
    sub.add_parser("version")
    s = sub.add_parser("copies")
    s.add_argument("--root")
    s.add_argument("--home")
    s = sub.add_parser("distributable")
    s.add_argument("--list")
    s.add_argument("--release", action="append", default=[])
    s = sub.add_parser("engines")
    s.add_argument("action", nargs="?", choices=("ratify", "restore"))
    s.add_argument("key", nargs="?")
    s.add_argument("--machine")
    s.add_argument("--account")
    s.add_argument("--record")
    s.add_argument("--follow", choices=("regent", "project"))
    s.add_argument("--yes", action="store_true")
    sub.add_parser("hooks")
    s = sub.add_parser("context")
    s.add_argument("--budget", type=int)
    s.add_argument("--duplicates", action="store_true")
    s = sub.add_parser("pipeline")
    s.add_argument("--cases")
    s.add_argument("--scan", nargs="*")
    s.add_argument("--no-runs", action="store_true")
    s.add_argument("--no-scan", action="store_true")
    sub.add_parser("underuse")
    sub.add_parser("project")
    sub.add_parser("harness")
    s = sub.add_parser("appointment")
    s.add_argument("action", choices=("plan", "write", "ratify"))
    s.add_argument("target", nargs="?")
    s.add_argument("--out")
    s.add_argument("--yes", action="store_true")
    s = sub.add_parser("answer")
    s.add_argument("--alarm")
    s.add_argument("--words")
    s.add_argument("--yes", action="store_true")
    s = sub.add_parser("all")
    s.add_argument("--machine")
    s.add_argument("--account")
    s.add_argument("--record")
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 0
    repo = repo_of(a.repo)
    rep = Report()
    if a.cmd == "names":
        if a.list:
            names(rep, listing_entries(a.list), "files listed")
        else:
            root = Path(a.root) if a.root else repo
            names(rep, walk_entries(root, a.upload_set), "files in the upload set" if a.upload_set else "files")
    elif a.cmd == "size":
        size(rep, a.cap, a.used, Path(a.root) if a.root else repo)
    elif a.cmd == "queues":
        queues(rep, repo, a.file, a.section, a.days, a.wip, a.today)
    elif a.cmd == "shortcuts":
        shortcuts(rep, repo)
    elif a.cmd == "version":
        version(rep, repo)
    elif a.cmd == "copies":
        copies(rep, Path(a.root) if a.root else ROOT, a.home)
    elif a.cmd == "distributable":
        distributable(rep, repo, a.list, a.release)
    elif a.cmd == "engines":
        if a.action:
            if not a.yes or not a.key:
                print("FAIL      engines: ratify and restore change a record or a file: they run only on the Regent's "
                      "answer (--yes) and need a KEY (or 'repo')")
                return 2
            if a.action == "ratify":
                return engines_ratify(repo, a.key, a.record, a.follow, a.machine, a.account)
            return engines_restore(a.key, a.machine)
        engines(rep, repo, a.machine, a.account, a.record)
    elif a.cmd == "hooks":
        hooks(rep, repo)
    elif a.cmd == "context":
        context(rep, a.budget)
        duplicated_rules(rep, a.duplicates)
    elif a.cmd == "pipeline":
        pipeline(rep, repo, a.cases, a.scan, not a.no_runs, not a.no_scan)
    elif a.cmd == "underuse":
        underuse(rep, repo)
    elif a.cmd == "project":
        project(rep, repo)
    elif a.cmd == "harness":
        harness(rep)
    elif a.cmd == "appointment":
        if a.action == "plan":
            return appointment_plan(repo, a.out)
        if not a.yes or not a.target:
            print("FAIL      appointment: write and ratify change the project's check set: they run only on the "
                  "Regent's answer (--yes) and need a target")
            return 2
        if a.action == "write":
            return appointment_write(repo, a.target)
        return appointment_ratify(repo, a.target)
    elif a.cmd == "answer":
        if not a.yes:
            print("FAIL      answer: it records the Regent's answer, so it runs only on that answer (--yes)")
            return 2
        return answer(repo, a.alarm, a.words)
    elif a.cmd == "all":
        rep = overview(repo, ROOT, a.machine, a.account, a.record)
    if a.cmd != "all":  # overview settles each check before it counts
        rep = settle(rep, repo)
    for line in rep.lines():
        print(line)
    return rep.code()


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]))
