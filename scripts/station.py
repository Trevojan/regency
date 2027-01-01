#!/usr/bin/env python3
"""station.py - mise-en-place for a regency pass: is the station prepped before the first ticket?

Two layers, one script (the essay "Mise-en-place in Regency"):
  discipline  regency's own prep: a ledger entry for the unit, lineage that resolves, no STALE slice
  instrument  mise (mise.jdx.dev): a pinned toolchain, a config the Regent trusted, the gate as tasks

mise is OPTIONAL (convention F5): without it every mise item reports SKIP, the regency items still
run, and the pass declares its gate parts `manual`. regency itself never requires mise.

Commands
  check    [--unit ID] [--branch NAME] [--json]
                                  the station gate, one slice line per item; exit 1 on a FAIL. Read-only.
                                  --branch: the branch the order names; another one checked out is a FAIL
  gate     [--task NAME] [--runner mise|make] [--log FILE] [--timeout S]
                                  the mechanical gate through mise (default when its gate task exists) or a
                                  ratified Makefile: every dependency of the gate task, or prerequisite of the
                                  gate target, runs, one verdict per check, failures carry their evidence;
                                  exit 1 red, 2 cannot run, 3 refused (untrusted, unratified or STALE, or a
                                  Make --task other than gate)
  tree     [--log FILE | --against PRINT]
                                  the working tree's print (HEAD and the tree git would commit, untracked files
                                  included, ignored ones not); with a gate log, or a print, what changed since:
                                  exit 0 the same, 1 changed, 2 cannot tell. Run it when QA returns, before
                                  anything QA returned is stored
  scaffold [--write]              propose a mise.toml from the repository's stack; --write only when
                                  no mise config exists (never overwrites)
  scaffold-makefile [--write]     the same for a Makefile: one target per test command, gate depending on them;
                                  --write only when no Makefile exists (never overwrites); the file is unratified
  line                            the station as one slice line (for a resume slice)
  ratify   [--yes]                review the Makefile (read-only: file, includes, fingerprint, targets, every line
                                  that runs while make reads); --yes is the Regent's ratification only: records
                                  the fingerprint in ~/.claude/regency/station.json; exit 1 dynamic include, 2 none
  --selftest                      planted defects against a stub mise; needs no real mise

Options for every command: --repo DIR (default: nearest .git above the current directory).

Rules it enforces
  - Trust is the Regent's ratification. An agent never runs `mise trust`. `mise run` trusts a config by
    itself, so `gate` reads `mise trust --show` first and refuses an untrusted station.
  - An agent never installs a toolchain (library/conventions.md §5). Every call runs with
    MISE_TASK_RUN_AUTO_INSTALL=false and without MISE_YES; a missing tool is a FAIL for the Regent.
  - A floating pin (latest, stable, lts, nightly, system) is a WARN: QA evidence must be reproducible.

Make (skills/station/SKILL.md, "Make") is the second optional runner. A Makefile is ratified by its contents:
SHA-256 over it and every literally included file, recorded by the Regent outside the repository; no make call
reads an unratified or STALE Makefile, and every make call drops MAKEFLAGS, MFLAGS, GNUMAKEFLAGS and MAKEFILES.

Environment: REGENCY_MISE = the mise executable to use (a path, a .py stub, or `none` for absent);
REGENCY_MAKE = the make to use (a path, or `none` for absent); REGENCY_JUDGE_HOME = the folder of station.json.
Pure standard library, Python 3.14+.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hook_wire as wire  # noqa: E402

CONFIG_NAMES = ("mise.toml", ".mise.toml", "mise/config.toml", ".mise/config.toml",
                ".config/mise.toml", ".config/mise/config.toml")
LOCK_NAMES = ("mise.lock", ".mise.lock", ".config/mise.lock", "mise/mise.lock", ".mise/mise.lock")
FLOATING = ("latest", "stable", "lts", "nightly", "beta", "system")
GATE_TASK = "gate"
FLOOR = (3, 14)  # the oldest Python regency runs on; doctor.py refuses an older one
BEAT_AGE = 3600  # seconds: a longer silence than any one tool call a pass makes
WALK_SKIP = wire.SKIP_PARTS | {"bin", "obj", "target", "dist", "build", ".venv", "venv"}
TAIL = 12        # evidence lines kept per failed check
LEVELS = ("FAIL", "WARN", "MANUAL", "SKIP", "OK")


# ---------- mise, read through one door -------------------------------------------------------

def mise_cmd():
    """The command prefix that runs mise, or None when mise is absent (an optional layer)."""
    raw = os.environ.get("REGENCY_MISE", "").strip()
    if raw.lower() == "none":
        return None
    if raw:
        return [sys.executable, raw] if raw.endswith(".py") else [raw]
    found = shutil.which("mise")
    return [found] if found else None


def mise_env():
    """The environment every mise call gets: no auto-install, no blanket yes."""
    env = dict(os.environ)
    env["MISE_TASK_RUN_AUTO_INSTALL"] = "false"
    env.pop("MISE_YES", None)
    return env


def call(mise, args, repo, timeout=60):
    """(exit code, stdout, stderr) of one mise call in the repository; never raises."""
    try:
        r = subprocess.run([*mise, *args], cwd=str(repo), env=mise_env(), stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return 124, "", f"timed out after {timeout}s"
    except OSError as e:
        return 127, "", f"{type(e).__name__}: {e}"


def first_line(*texts):
    for t in texts:
        for line in (t or "").splitlines():
            if line.strip():
                return line.strip()[:200]
    return ""


UNTRUSTED = "not trusted"  # mise refuses to parse an untrusted config that uses templates or [env]


def blocked(text):
    return UNTRUSTED in (text or "")


def norm(path):
    return os.path.normcase(os.path.realpath(str(path)))


def inside(path, repo):
    if not path:
        return False
    p, r = norm(path), norm(repo)
    return p == r or p.startswith(r + os.sep)


def config_file(repo):
    return next((repo / n for n in CONFIG_NAMES if (repo / n).is_file()), None)


def lock_file(repo):
    return next((repo / n for n in LOCK_NAMES if (repo / n).is_file()), None)


def mise_version(mise, repo):
    code, out, err = call(mise, ["--version"], repo)
    return first_line(out).split(" ")[0] if code == 0 else None


def trust_state(mise, repo):
    """'trusted', 'untrusted', 'ignored' or None (unknown) for the repository's config, plus evidence."""
    code, out, err = call(mise, ["trust", "--show"], repo)
    if code != 0:
        return None, first_line(err, out)
    wanted = {norm(repo)} | {norm(repo / n) for n in CONFIG_NAMES} | {norm(repo / d) for d in (".config", ".mise", "mise")}
    states = []
    for line in out.splitlines():
        path, sep, state = line.rpartition(": ")
        if sep and norm(path.strip()) in wanted:
            states.append(state.strip().lower())
    if not states:
        return None, first_line(out) or "no line for this repository"
    worst = next((s for s in ("untrusted", "ignored") if s in states), states[0])
    return worst, f"{len(states)} config line(s)"


def tool_rows(mise, repo):
    """[(tool, requested, installed)] for the tools this repository's config requests; None on error."""
    code, out, err = call(mise, ["ls", "--current", "--json"], repo)
    if code != 0:
        return None, err or out
    try:
        data = json.loads(out or "{}")
    except ValueError:
        return None, "mise ls --json did not parse"
    rows = []
    for tool, entries in (data.items() if isinstance(data, dict) else []):
        for e in entries if isinstance(entries, list) else [entries]:
            if isinstance(e, dict) and inside((e.get("source") or {}).get("path"), repo):
                rows.append((tool, str(e.get("requested_version") or e.get("version") or "?"), bool(e.get("installed"))))
    return rows, ""


def floating(requested):
    r = requested.lower()
    return r in FLOATING or r.startswith("lts") or r.startswith("ref:")


def task_table(mise, repo):
    """{name: task dict} from `mise tasks ls --json --hidden`; None on error."""
    code, out, err = call(mise, ["tasks", "ls", "--json", "--hidden"], repo)
    if code != 0:
        return None, err or out
    try:
        return {t["name"]: t for t in json.loads(out or "[]") if isinstance(t, dict) and t.get("name")}, ""
    except ValueError:
        return None, "mise tasks ls --json did not parse"


def dep_spec(dep):
    """A depends entry (string, list or table) as the argv after `mise run`."""
    if isinstance(dep, dict):
        return [str(dep.get("task", "?")), *[str(a) for a in dep.get("args", [])]]
    if isinstance(dep, list):
        return [str(a) for a in dep]
    return shlex.split(str(dep))


# ---------- Make, read through one door: ratified by its contents before any call --------------

MAKEFILE_NAMES = ("GNUmakefile", "makefile", "Makefile")   # the order GNU make reads them in
MAKE_ENV_DROP = ("MAKEFLAGS", "MFLAGS", "GNUMAKEFLAGS", "MAKEFILES")
INCLUDE = re.compile(r"^\s*(?:override\s+)?(-include|sinclude|include)(?:\s+(.*))?$")
DYNAMIC = re.compile(r"[$*?\[~]")
RECIPE_PREFIX = re.compile(r"^\s*(?:override\s+)?\.RECIPEPREFIX\s*(?::{1,3}|\+)?=\s*(\S)")
EVAL_INCLUDE = re.compile(r"[$][({]eval\b.*(?<![\w-])(?:-?include|sinclude)\b")
EVAL_OPEN = re.compile(r"[$]([({])eval\s")
FILE_READ = re.compile(r"[$][({]file\s+<")
CALL_OPEN = re.compile(r"[$][({]call\s+")
CALL_DYNAMIC = ("eval", "file")  # make's call runs the built-in function it names: on text no fingerprint holds (W8)
CALL_RUNS = ("shell", "guile")   # or one that runs a command while make parses
LITERAL_ASSIGN = re.compile(r"^\s*(?:(?:override|export|private)\s+)*[^\s$:#=()]+\s*(?::{1,3}=|[?+!]?=)(.*)$", re.S)
LOAD = re.compile(r"^\s*(?:override\s+)?-?load(?:\s|$)")
RUNS_ON_READ = (("$(shell", "runs a command while make parses"), ("${shell", "runs a command while make parses"),
                ("!=", "a shell assignment: runs while make parses, and its output is expanded as make text wherever "
                       "the variable is used (what the command reads is not fingerprinted)"), ("$(file", "writes or reads a file while make parses"),
                ("${file", "writes or reads a file while make parses"), ("$(eval", "builds Makefile text while make parses"),
                ("${eval", "builds Makefile text while make parses"), ("$(guile", "runs Guile while make parses"),
                ("$(MAKE)", "a recursive make: runs even under -n, -p or -q"),
                ("${MAKE}", "a recursive make: runs even under -n, -p or -q"))
TARGET = re.compile(r"^([^\t#:=][^:=]*?)\s*::?(?!=)(.*)$")
ASSIGN = re.compile(r"^\s*(?:override\s+|export\s+)?[^\s:#=]+\s*(?::{1,3}=|[?+!]?=)")


def make_cmd():
    """The GNU make to call, or None: REGENCY_MAKE (a path, or `none` for absent), else make or gmake on PATH."""
    raw = os.environ.get("REGENCY_MAKE", "").strip()
    if raw.lower() == "none":
        return None
    found = raw or shutil.which("make") or shutil.which("gmake")
    return [found] if found else None


def make_env():
    """Every make call's environment: nothing that adds flags or Makefiles behind the ratified file."""
    env = dict(os.environ)
    for name in MAKE_ENV_DROP:
        env.pop(name, None)
    return env


def make_call(make, args, cwd, timeout=60, extra=None):
    """(exit code, stdout, stderr) of one make call; never raises. Never adds -e. extra: variables set on top of the
    cleaned environment (hook-hazard.py sets LC_ALL=C, so make's own messages read the same on every machine)."""
    try:
        r = subprocess.run([*make, *args], cwd=str(cwd), env={**make_env(), **(extra or {})}, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return 124, "", f"timed out after {timeout}s"
    except OSError as e:
        return 127, "", f"{type(e).__name__}: {e}"


def make_version(make):
    """'GNU Make 4.3' read from `make --version` in an empty folder (it reads no Makefile), or None for another make."""
    if not make:
        return None
    with tempfile.TemporaryDirectory() as empty:
        code, out, _ = make_call(make, ["--version"], empty, timeout=15)
    line = first_line(out)
    return line if code == 0 and line.startswith("GNU Make") else None


def makefile(repo):
    return next((repo / n for n in MAKEFILE_NAMES if (repo / n).is_file()), None)


def logical_lines(text):
    """(line number, text) of each logical line: backslash-newline joined, the comment cut."""
    out, buf, start = [], "", 0
    for n, raw in enumerate(text.splitlines(), 1):
        if not buf:
            start = n
        if raw.endswith("\\") and not raw.endswith("\\\\"):
            buf += raw[:-1] + " "
            continue
        out.append((start, buf + raw))
        buf = ""
    if buf:
        out.append((start, buf))
    return out


def eval_texts(body):
    """The text of every $(eval ...) or ${eval ...} on a line, read to its matching bracket."""
    out = []
    for m in EVAL_OPEN.finditer(body):
        close, depth, i = ")" if m.group(1) == "(" else "}", 1, m.end()
        while i < len(body) and depth:
            depth += body[i] in "({"
            depth -= body[i] in ")}"
            i += 1
        out.append(body[m.end():i - 1 if not depth else i])
    return out


def call_names(body):
    """The first argument of every $(call ...) or ${call ...} on a line, read to its comma or closing bracket: the name of
    the variable, or of the built-in function, make's call runs (QA-station-make-03 W8)."""
    out = []
    for m in CALL_OPEN.finditer(body):
        depth, i = 0, m.end()
        while i < len(body) and not (depth == 0 and body[i] in ",)}"):
            depth += body[i] in "({"
            depth -= body[i] in ")}"
            i += 1
        out.append(body[m.end():i].strip())
    return out


def literal_assignment(text):
    """Whether an eval's text is a literal assignment (QA-station-make-02 N4): a name written out, an assignment
    operator, and a value that references nothing but $(shell ...) (its output never holds a newline) and $$."""
    m = LITERAL_ASSIGN.match(text)
    if not m:
        return False
    value = m.group(1).replace("$$", "")
    while True:
        start = re.search(r"[$][({]shell\s", value)
        if not start:
            break
        depth, i = 1, start.end()
        while i < len(value) and depth:
            depth += value[i] in "({"
            depth -= value[i] in ")}"
            i += 1
        value = value[:start.start()] + value[i:]
    return "$" not in value


def includes_of(text, prefixes=None):
    """([literal names], [dynamic lines]) of the include directives make may read. A line led by a tab, or by a
    .RECIPEPREFIX character (prefixes: those set so far, this text's added), is read too: outside a rule make reads it
    as a directive, and fingerprinting one file too many is the safe side (QA-station-make-01 D1). An include built by
    $(eval ...) and a load directive are dynamic: no fingerprint holds them (D10); so are an $(eval ...) that is not a
    literal assignment and any $(file <...) (QA-station-make-02 N4), and a $(call ...) of eval, file or a name not
    written out (QA-station-make-03 W8)."""
    names, dynamic = [], []
    prefixes = prefixes if prefixes is not None else set()
    lines = logical_lines(text)
    prefixes.update(m.group(1) for _, line in lines for m in [RECIPE_PREFIX.match(line)] if m)
    for n, line in lines:
        body = re.sub(r"(?<!\\)#.*$", "", line)
        led = body.lstrip(" \t")
        if led[:1] in prefixes:
            body = led[1:]
        if EVAL_INCLUDE.search(body):
            dynamic.append(f"line {n}: {line.strip()[:120]} (an include built by $(eval ...))")
            continue
        if FILE_READ.search(body):
            dynamic.append(f"line {n}: {line.strip()[:120]} ($(file <...) reads text make may evaluate)")
            continue
        if any(not literal_assignment(t) for t in eval_texts(body)):
            dynamic.append(f"line {n}: {line.strip()[:120]} (an $(eval ...) that is not a literal assignment builds "
                           "Makefile text no fingerprint holds)")
            continue
        if any("$" in c or c in CALL_DYNAMIC for c in call_names(body)):
            dynamic.append(f"line {n}: {line.strip()[:120]} (a $(call ...) of eval, file or a name not written out runs "
                           "that function on text no fingerprint holds)")
            continue
        if LOAD.match(body):
            dynamic.append(f"line {n}: {line.strip()[:120]} (load: native code make runs while it reads)")
            continue
        m = INCLUDE.match(body)
        if not m:
            continue
        words = (m.group(2) or "").split()
        if any(DYNAMIC.search(w) for w in words):
            dynamic.append(f"line {n}: {line.strip()[:120]}")
        else:
            names += words
    return names, dynamic


def fingerprint(repo):
    """The Makefile's fingerprint as {file, sha256, includes, dynamic}, or None without a Makefile.

    SHA-256 over the Makefile and every file an include line names literally, followed into those files, each as
    its name and its bytes (`absent` when it does not exist). A dynamic include leaves `dynamic` non-empty: such a
    Makefile cannot be ratified."""
    mk = makefile(repo)
    if not mk:
        return None
    digest, seen, order, dynamic, prefixes = hashlib.sha256(), set(), [mk.name], [], set()
    queue = [mk.name]
    while queue:
        name = queue.pop(0)
        path = Path(name) if Path(name).is_absolute() else repo / name
        key = norm(path)
        if key in seen:
            continue
        seen.add(key)
        try:
            data = path.read_bytes()
        except OSError:
            data = None
        digest.update(name.encode("utf-8") + b"\0" + (b"absent" if data is None else data) + b"\0")
        if data is None:
            continue
        found, dyn = includes_of(data.decode("utf-8", errors="replace"), prefixes)
        dynamic += [f"{name} {d}" for d in dyn]
        for inc in found:
            if inc not in order:
                order.append(inc)
            queue.append(inc)
    return {"file": mk.name, "sha256": digest.hexdigest(), "includes": order[1:], "dynamic": dynamic}


def store_file():
    """station.json, beside the Judge's record (REGENCY_JUDGE_HOME moves both: tests never touch home). Named in judge.py,
    so the guards that protect it (judge.is_store) and this script read one path."""
    import judge  # noqa: E402 - one rule for where the Regent's records live
    return judge.station_file()


def load_store():
    try:
        data = json.loads(store_file().read_text(encoding="utf-8"))
        return dict(data.get("repos", {})) if isinstance(data, dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def repo_key(repo):
    return os.path.realpath(str(repo))


def ratification(repo, fp=None):
    """('ratified' | 'STALE' | 'unratified' | 'dynamic' | None, record or None, fingerprint)."""
    fp = fingerprint(repo) if fp is None else fp
    if not fp:
        return None, None, None
    if fp["dynamic"]:
        return "dynamic", None, fp
    rec = load_store().get(repo_key(repo))
    if not rec:
        return "unratified", None, fp
    same = rec.get("sha256") == fp["sha256"] and rec.get("file") == fp["file"]
    return ("ratified" if same else "STALE"), rec, fp


def flagged_lines(repo, fp):
    """[(file, line number, why, text)] of every line that runs while make reads, in the Makefile and its includes."""
    out = []
    for name in [fp["file"], *fp["includes"]]:
        path = Path(name) if Path(name).is_absolute() else repo / name
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for n, line in logical_lines(text):
            body = re.sub(r"(?<!\\)#.*$", "", line) if not line.startswith("\t") else line
            if line.startswith("\t") and line[1:].lstrip("@-").startswith("+"):
                out.append((name, n, "a + recipe: runs even under -n, -p or -q", line.strip()[:120]))
                continue
            why = "load: native code make runs while it reads" if LOAD.match(body) else \
                next((w for mark, w in RUNS_ON_READ if mark in body), None) or \
                ("a $(call ...) of shell or guile: runs a command while make parses"
                 if any(c in CALL_RUNS for c in call_names(body)) else None)
            if why:
                out.append((name, n, why, line.strip()[:120]))
    return out


def text_targets(repo, fp):
    """The explicit targets named in the Makefile's text, read without make (for the review only)."""
    seen = []
    for name in [fp["file"], *fp["includes"]]:
        path = Path(name) if Path(name).is_absolute() else repo / name
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for _, line in logical_lines(text):
            m = TARGET.match(re.sub(r"(?<!\\)#.*$", "", line))
            if m and not INCLUDE.match(line) and not ASSIGN.match(line) and "=" not in m.group(1):
                for t in m.group(1).split():
                    if not t.startswith(".") and "%" not in t and t not in seen:
                        seen.append(t)
    return seen


def make_target(make, repo, fp, target):
    """{prereqs, recipe} of a target read from GNU make's own database (`make -pRrq -f <file> :`), None when the
    target is not declared, or a string with the error. Call it only on a ratified Makefile: make runs what it reads."""
    code, out, err = make_call(make, ["-pRrq", "-f", fp["file"], ":"], repo, timeout=60)
    if "# Files" not in out:
        return f"make -p read no database: {first_line(err, out) or f'exit {code}'}"
    lines = out.split("# Files", 1)[1].splitlines()
    head = re.compile(rf"^{re.escape(target)}::?(?:\s+(.*))?$")
    for i, line in enumerate(lines):
        m = head.match(line)
        if not m or (i and lines[i - 1].startswith("# Not a target")):
            continue
        normal, _, order_only = (m.group(1) or "").partition("|")
        prereqs = list(dict.fromkeys(normal.split() + order_only.split()))
        recipe = False
        for nxt in lines[i + 1:]:
            if not nxt.strip():
                break
            recipe = recipe or nxt.startswith("\t")
        return {"prereqs": prereqs, "recipe": recipe}
    return None


def make_items(repo, task=GATE_TASK):
    """[(level, item, message)] for the Make items, plus (make, version, state, fp, gate) for the callers.

    Order is the rule: the Makefile is fingerprinted and checked against the Regent's record before any make call
    that reads it; until `ratified` is OK the only call is `make --version` from an empty folder."""
    out = []
    names = ("make", "makefile", "ratified", "make-gate")
    mk, make = makefile(repo), make_cmd()
    if not mk:
        return [("SKIP", n, "no Makefile (GNUmakefile, makefile, Makefile)") for n in names], (make, None, None, None, None)
    if not make:
        return [("SKIP", n, "make not on PATH: optional layer" if n == "make" else "make absent") for n in names], \
            (None, None, None, None, None)
    version = make_version(make)
    if not version:
        return [("SKIP", n, "not GNU make: only GNU make is read" if n == "make" else "make is not GNU make")
                for n in names], (make, None, None, None, None)
    out.append(("OK", "make", version))
    state, rec, fp = ratification(repo)
    if state == "dynamic":
        out.append(("FAIL", "makefile", f"dynamic include or load, cannot be fingerprinted: {fp['dynamic'][0]}"))
        out.append(("SKIP", "ratified", "a Makefile with a dynamic include or a load cannot be ratified"))
    else:
        out.append(("OK", "makefile", f"{fp['file']} + {len(fp['includes'])} include(s) · {fp['sha256'][:12]}"))
        if state == "ratified":
            out.append(("OK", "ratified", f"{fp['sha256'][:12]} ratified by {rec.get('by', '?')} on {rec.get('on', '?')}"))
        elif state == "STALE":
            out.append(("FAIL", "ratified", f"STALE: {fp['file']} or an include changed since the Regent ratified "
                                            f"{str(rec.get('sha256'))[:12]} on {rec.get('on', '?')}; no make call until "
                                            "the Regent reviews (station.py ratify) and ratifies again"))
        else:
            out.append(("FAIL", "ratified", f"unratified on this machine: the Regent reviews (station.py ratify) and "
                                            "ratifies (`ratify makefile`, or a yes to station.py ratify --yes)"))
    gate = None
    if state != "ratified":
        out.append(("SKIP", "make-gate", "read only once the Makefile is ratified: make runs what it reads"))
    else:
        gate = make_target(make, repo, fp, task)
        if isinstance(gate, str):
            out.append(("WARN", "make-gate", gate))
            gate = None
        elif gate is None:
            out.append(("WARN", "make-gate", f"no '{task}' target: the gate runs by hand and the pass declares it manual"))
        else:
            out.append(("OK", "make-gate", f"{task} -> {', '.join(gate['prereqs']) or 'its own recipe'}"))
    return out, (make, version, state, fp, gate)


def ratify(repo, yes=False, by="the Regent", fp=None):
    """(outcome, fingerprint), the one door to station.json: (None, None) without a Makefile; 'dynamic' (it cannot be
    ratified); 'reviewed' (no yes: nothing recorded); 'already' (the record holds this fingerprint); 'ratified' (recorded
    now as the Regent's). Called by `ratify --yes` and by hook-verbs.py on the verb 'ratify makefile'."""
    state, _, fp = ratification(repo, fp)
    if not fp:
        return None, None
    if state == "dynamic" or not yes:
        return ("dynamic" if state == "dynamic" else "reviewed"), fp
    if state == "ratified":
        return "already", fp
    store = {"repos": load_store()}
    store["repos"][repo_key(repo)] = {"file": fp["file"], "sha256": fp["sha256"], "includes": fp["includes"],
                                      "by": by, "on": wire.now()}
    store_file().parent.mkdir(parents=True, exist_ok=True)
    wire.atomic_write(store_file(), json.dumps(store, indent=2, ensure_ascii=False) + "\n")
    return "ratified", fp


def cmd_ratify(repo, yes):
    """The review (read-only), or with --yes the Regent's ratification recorded in station.json."""
    state, rec, fp = ratification(repo)
    if not fp:
        print("ratify: no Makefile (GNUmakefile, makefile, Makefile) in this repository")
        return 2
    print(f"Makefile   {fp['file']}")
    for inc in fp["includes"]:
        path = Path(inc) if Path(inc).is_absolute() else repo / inc
        print(f"include    {inc}{'' if path.is_file() else '  (absent: fingerprinted as absent)'}")
    print(f"sha256     {fp['sha256']}")
    print(f"record     {state}" + (f" (ratified by {rec.get('by', '?')} on {rec.get('on', '?')})" if rec else ""))
    if fp["dynamic"]:
        for d in fp["dynamic"]:
            print(f"DYNAMIC    {d}")
        print("ratify: a dynamic include or a load cannot be fingerprinted; the Makefile cannot be ratified (name every "
              "include literally, and load nothing)")
        return 1
    targets = text_targets(repo, fp)
    print(f"targets    {', '.join(targets) or 'none read'}")
    flags = flagged_lines(repo, fp)
    for name, n, why, text in flags:
        print(f"RUNS       {name}:{n}  {why}  | {text}")
    print(f"           {len(flags)} line(s) run while make reads the file: read each before ratifying")
    if not yes:
        print("ratify: review only, nothing recorded; the Regent ratifies with `station.py ratify --yes` or `ratify makefile`")
        return 0
    if ratify(repo, yes=True, fp=fp)[0] == "already":  # the fingerprint just shown is the one recorded
        print("ratify: already ratified with this fingerprint; nothing to record")
        return 0
    print(f"ratify: recorded {fp['file']} {fp['sha256'][:12]} as the Regent's in {store_file()}")
    return 0


# ---------- check: the station gate (read-only) -----------------------------------------------

def push_check(repo, env=None):
    """The check git runs before a push of main (library/hooks.md section 2, hook-refs.py), as one station item: in force in
    this shell, written but not yet in it, or kept out and why. It writes nothing: a session's start does."""
    env, item = os.environ if env is None else env, "push-check"
    if not (HERE / "hook-refs.py").is_file():
        return "SKIP", item, "scripts/hook-refs.py not beside station.py"
    spec = importlib.util.spec_from_file_location("hook_refs", HERE / "hook-refs.py")
    refs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(refs)
    named = [env.get(refs.ENV_VALUE, ""), env.get(refs.ENV_VALUE_1, ""), env.get(refs.ENV_BESIDE, "")]
    file = next((m.group(1) for m in (re.search(rf"((?:[A-Za-z]:)?/[^'\"]*?/{re.escape(refs.FOLDER)})", v) for v in named) if m), None)
    if file and (Path(file) / "pre-push").is_file():
        return "OK", item, "git checks a push of main in this shell"
    try:
        state, detail = refs.survey(repo)[:2]
    except (OSError, ValueError) as e:
        return "WARN", item, f"it could not be read ({e}): only the text guard may stand over main"
    if state == "absent":
        return "SKIP", item, "no git work tree here, or no git on PATH"
    if not any(env.get(v) for v in refs.SESSION_VARS):
        return "SKIP", item, f"this terminal is no agent's, so its pushes are not checked; for an agent's session: {state}"
    if state == "current":
        return "WARN", item, "written, but this shell started without it: a new session has it"
    if state in ("written", "rewritten"):
        return "WARN", item, "not in force: a session with the plugin loaded writes it at its start (hook-refs.py --install by hand)"
    return "WARN", item, f"kept out: {detail}"


def identity(repo):
    """(level, item, message): would a commit made here carry the Regent as its author (conventions §4)? When git
    resolves nobody, or only Claude, the message names whom this repository's history gives. It sets nothing."""
    item, claude = "identity", "noreply@anthropic.com"
    if git_out(repo, "rev-parse", "--git-dir") is None:
        return "SKIP", item, "no git work tree here, or no git on PATH"
    who = re.match(r"(.*) <(.*)> \d+ [+-]\d+$", git_out(repo, "var", "GIT_AUTHOR_IDENT") or "")
    if who and who[2].lower() != claude:
        return "OK", item, f"commits here are authored by {who[1]}"
    now = "git resolves only Claude's identity" if who else "git resolves no identity"
    past = [l for l in (git_out(repo, "log", "-200", "--format=%an <%ae>") or "").splitlines()
            if claude not in l.lower() and "[bot]" not in l]
    if not past:
        return "WARN", item, f"{now}, and this history names no other author: ask the Regent for theirs"
    names = list(dict.fromkeys(sorted(past, key=past.count, reverse=True)))
    return "WARN", item, (f"{now}; the history gives {names[0]}" + (f" (and {len(names) - 1} other(s): check it is the Regent)"
                          if names[1:] else "") + ": set user.name and user.email with git config --local, and say so in the packet")


def interpreter(version=None, uv=None):
    """(level, item, message): is the Python running this at regency's floor? Below it doctor stops at its first line."""
    have = tuple(version or sys.version_info[:2])
    want, got = ".".join(map(str, FLOOR)), ".".join(map(str, have))
    if have >= FLOOR:
        return "OK", "python", f"Python {got}"
    uv = shutil.which("uv") if uv is None else uv
    return "WARN", "python", (f"Python {got} is below regency's floor, {want}: "
                              + (f"uv python install {want}, then run the scripts with what `uv python find {want}` prints"
                                 if uv else f"ask the Regent for a Python {want} (conventions §5)"))


def branch(repo, named=None):
    """(level, item, message): the branch checked out, against the one the order names and its last fetched state."""
    item = "branch"
    if git_out(repo, "rev-parse", "--git-dir") is None:
        return ("FAIL" if named else "SKIP"), item, "no git work tree here, or no git on PATH"
    on = (git_out(repo, "symbolic-ref", "--short", "-q", "HEAD") or "").strip()
    if named and on != named:
        return "FAIL", item, f"the order names {named}, and {on or 'a detached HEAD'} is checked out: switch before the first edit"
    if not on:
        return "WARN", item, "a detached HEAD: a commit made here belongs to no branch"
    behind = (git_out(repo, "rev-list", "--count", f"HEAD..refs/remotes/origin/{on}", "--") or "0").strip()
    if behind != "0":
        return "WARN", item, f"{on} lacks {behind} commit(s) of origin/{on}, as last fetched: bring them in first"
    return "OK", item, on


def guards(env=None, bases=None, copies=None, now=None):
    """(level, item, message): do regency's hooks run in this agent's session, and from which version? Each hook leaves
    a heartbeat when called, and one is called at every tool call, so a live session's newest is minutes old."""
    env, item = os.environ if env is None else env, "guards"
    import health  # noqa: E402  (where heartbeats and installed copies live: library/health.md)
    import migrate  # noqa: E402  (this folder's version)
    if not env.get("CLAUDECODE"):
        return "SKIP", item, "this terminal is no agent's: no hook runs in it"
    beats = [f.stat().st_mtime for b in (health.state_bases() if bases is None else bases)
             if (b / "heartbeats").is_dir() for f in (b / "heartbeats").iterdir()]
    if not beats or (time.time() if now is None else now) - max(beats) > BEAT_AGE:
        return "WARN", item, ("no regency hook has run in the last hour: no guard stands over git, files or cloud writes here, "
                              "so the agent holds conventions §4 to §6 by itself")
    here = migrate.installed()
    other = sorted({c["version"] for c in (health.installed_copies() if copies is None else copies)} - {here})
    if other:
        return "WARN", item, f"regency's hooks run, and an installed copy is {', '.join(other)} while this folder is {here}"
    return "OK", item, "regency's hooks run in this session"


def check_station(repo, unit=None, named=None):
    """[(level, item, message)] for every station item, in reading order. named: the branch the order names."""
    out = []
    add = lambda lvl, item, msg: out.append((lvl, item, msg))  # noqa: E731
    mise = mise_cmd()
    cfg = config_file(repo)

    # the instrument
    if not mise:
        add("SKIP", "mise", "mise not on PATH: optional layer; gate parts run by hand and are declared manual")
    else:
        add("OK", "mise", f"mise {mise_version(mise, repo) or '?'}")
    if mise and not cfg:
        add("WARN", "config", "no mise config: the station is undeclared (station.py scaffold proposes one)")
    elif mise:
        add("OK", "config", cfg.relative_to(repo).as_posix())
    if mise and cfg:
        state, why = trust_state(mise, repo)
        if state == "trusted":
            add("OK", "trust", "trusted")
        elif state is None:
            add("WARN", "trust", f"trust unknown ({why}); the Regent checks `mise trust --show`")
        else:
            add("FAIL", "trust", f"{state}: the Regent reviews {cfg.name} and runs `mise trust`; an agent never does")
        wait = "unreadable until the Regent trusts the config"
        rows, why = tool_rows(mise, repo)
        if rows is None and blocked(why):
            add("SKIP", "tools", wait)
        elif rows is None:
            add("FAIL", "tools", f"mise ls failed: {first_line(why)}")
        elif not rows:
            add("WARN", "tools", "no [tools] pinned: the toolchain is whatever the machine has")
        else:
            missing = [f"{t}@{v}" for t, v, ok in rows if not ok]
            loose = [f"{t}@{v}" for t, v, ok in rows if floating(v)]
            listed = ", ".join(f"{t}@{v}" for t, v, _ in rows)
            if missing:
                add("FAIL", "tools", f"not installed: {', '.join(missing)}; the Regent runs `mise install`")
            elif loose:
                add("WARN", "tools", f"floating pin: {', '.join(loose)}; pin a version so evidence reproduces")
            else:
                add("OK", "tools", listed)
            lock = lock_file(repo)
            add("OK" if lock else "WARN", "lock", lock.relative_to(repo).as_posix() if lock
                else "no mise.lock: versions resolve at install time (`mise lock` fixes them)")
        tasks, why = task_table(mise, repo)
        code, vout, verr = call(mise, ["tasks", "validate"], repo)
        if code == 0:
            add("OK", "tasks", "mise tasks validate")
        elif blocked(verr + vout):
            add("SKIP", "tasks", wait)
        else:
            add("FAIL", "tasks", f"mise tasks validate: {first_line(verr, vout)}")
        if tasks is None and blocked(why):
            add("SKIP", "gate-task", wait)
        elif tasks is None:
            add("FAIL", "gate-task", f"mise tasks ls failed: {first_line(why)}")
        elif GATE_TASK not in tasks:
            add("WARN", "gate-task", f"no '{GATE_TASK}' task: the gate runs by hand and the pass declares it manual")
        else:
            deps = [" ".join(dep_spec(d)) for d in tasks[GATE_TASK].get("depends") or []]
            add("OK", "gate-task", f"{GATE_TASK} -> {', '.join(deps) or 'its own run'}")
    elif not mise:
        for item in ("config", "trust", "tools", "gate-task"):
            add("SKIP", item, "mise absent")
    else:
        for item in ("trust", "tools", "gate-task"):
            add("SKIP", item, "no mise config")
    out.extend(make_items(repo)[0])
    out.append(interpreter())
    out.append(guards())
    out.append(push_check(repo))
    out.append(branch(repo, named))
    out.append(identity(repo))

    # the discipline
    vdir = wire.virtual_dir(repo)
    led = vdir / "ongoing.json" if vdir else None
    if not unit:
        add("SKIP", "ledger", "no --unit given")
    elif not led or not led.is_file():
        add("WARN", "ledger", "no work ledger in this project (.shortcuts/.virtual/ongoing.json)")
    else:
        try:
            items = json.loads(led.read_text(encoding="utf-8-sig")).get("items", [])
        except ValueError:
            items = None
        hit = None if items is None else (
            next((it for it in items if it.get("id") == unit), None)
            or next((it for it in items if unit.startswith(str(it.get("id")) + ".")), None))
        if items is None:
            add("FAIL", "ledger", "ongoing.json does not parse (vp.py ongoing)")
        elif hit and hit.get("state") == "blocked":
            add("WARN", "ledger", f"{hit['id']} is blocked by {hit.get('blocked_by', '?')}: team check 2 decides")
        elif hit:
            add("OK", "ledger", f"{hit['id']} is {hit.get('state', '?')}")
        else:
            add("FAIL", "ledger", f"{unit} has no ledger entry: prep lists it before the first ticket")
    lineage = HERE / "vp.py"
    if not lineage.is_file():
        add("SKIP", "lineage", "scripts/vp.py not beside station.py")
    else:
        r = subprocess.run([sys.executable, str(lineage), "check", "--from", str(repo)], cwd=str(repo),
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if "no manifest found" in (r.stderr + r.stdout):
            add("SKIP", "lineage", "no virtual-path manifest (lineage not adopted)")
        elif r.returncode == 0:
            add("OK", "lineage", (r.stdout.strip().splitlines() or ["resolves"])[-1])
        else:
            add("FAIL", "lineage", f"{first_line(r.stdout)} (vp.py check)")
    g = wire.guidelines_root(repo)
    stale = 0
    if g:
        for p in g.rglob("*.md"):
            if not wire.SKIP_PARTS.intersection(p.relative_to(g).parts):
                stale += wire.stale_count(p.read_text(encoding="utf-8-sig", errors="replace"))
    if stale:
        add("WARN", "stale", f"{stale} STALE line(s): the Regent clears those inside the span before build (vp.py stale)")
    elif g:
        add("OK", "stale", "no STALE line")
    else:
        add("SKIP", "stale", "no guidelines root")
    add("MANUAL", "f0", "norm ratified, criteria challenged, oracle supplied: read them from the Pass Declaration "
                        "(team check 4, stages 2-3)")
    return out


def verdict(items):
    levels = {lvl for lvl, _, _ in items}
    return "red" if "FAIL" in levels else "amber" if "WARN" in levels else "green"


def cmd_check(repo, unit, as_json, named=None):
    items = check_station(repo, unit, named)
    v = verdict(items)
    if as_json:
        print(json.dumps({"repo": str(repo), "unit": unit, "verdict": v,
                          "items": [{"level": l, "item": i, "message": m} for l, i, m in items]}, ensure_ascii=False))
    else:
        for lvl, item, msg in items:
            print(f"{lvl:<6}  station.{item:<10} {msg}")
        counts = {l: sum(1 for x, _, _ in items if x == l) for l in ("FAIL", "WARN", "MANUAL")}
        print(f"\nstation: {v} ({counts['FAIL']} fail, {counts['WARN']} warn, {counts['MANUAL']} manual)")
    return 1 if v == "red" else 0


# ---------- gate: the mechanical gate through mise --------------------------------------------

def run_check(mise, repo, argv, timeout):
    """(label, exit code, seconds, evidence tail) for one `mise run`."""
    started = time.monotonic()
    code, out, err = call(mise, ["run", *argv], repo, timeout=timeout)
    tail = [l for l in (out + "\n" + err).splitlines() if l.strip()][-TAIL:]
    label = next((a for a in argv if not a.startswith("-")), "?")
    return label, code, time.monotonic() - started, tail


def pick_runner(repo, task):
    """mise when its gate task exists (or cannot be read until the Regent trusts the config), else Make when a
    Makefile and make exist, else mise, whose path says why the gate runs by hand."""
    mise = mise_cmd()
    if mise and config_file(repo):
        tasks, why = task_table(mise, repo)
        if (tasks and task in tasks) or (tasks is None and blocked(why)):
            return "mise"
    return "make" if makefile(repo) and make_cmd() else "mise"


def cmd_gate(repo, task, log, timeout, runner=None):
    runner = runner or pick_runner(repo, task)
    if runner == "make":
        return gate_make(repo, task, log, timeout)
    if runner != "mise":
        print(f"gate: unknown runner '{runner}': mise or make")
        return 2
    return gate_mise(repo, task, log, timeout)


TREE_LINE, NO_TREE = "tree after the checks: ", "none (git could not read this work tree)"
PRINT = re.compile(r"([0-9a-f]{40,64}|unborn):([0-9a-f]{40,64})")


def git_out(repo, *args, env=None):
    """git's output in the repository, or None when it fails or is not there."""
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env, stdin=subprocess.DEVNULL, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def tree_print(repo):
    """<HEAD>:<tree>, the tree being what git would commit of the work tree as it stands: every tracked file and every
    untracked one git does not ignore. Read through a copy of the index, so the index, the refs and the files stay as they
    are; the file contents go to git's store as objects no ref names, which its own gc drops, so a later print can say
    what changed. None when git cannot read it."""
    top = git_out(repo, "rev-parse", "--show-toplevel")
    index = git_out(repo, "rev-parse", "--absolute-git-dir")
    if not top or not index:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "index"
        if (Path(index) / "index").is_file():
            shutil.copy2(Path(index) / "index", copy)  # its times spare git reading every file again
        env = dict(os.environ, GIT_INDEX_FILE=str(copy))
        if git_out(top, "-c", "advice.addEmbeddedRepo=false", "add", "-A", env=env) is None:
            return None
        tree = git_out(top, "write-tree", env=env)
    return f"{git_out(top, 'rev-parse', '-q', '--verify', 'HEAD') or 'unborn'}:{tree}" if tree else None


def cmd_tree(repo, log=None, against=None):
    """The work tree's print, or what changed since the gate's (QA has a shell and no edit tools: its contract, and not a
    lock, keeps it from writing, so the tree it hands back is compared with the one the gate passed)."""
    now = tree_print(repo)
    if now is None:
        print("tree: git could not read this work tree: compare it by hand and declare it manual")
        return 2
    if log is None and against is None:
        print(f"tree: {now}")
        return 0
    if log is not None:
        try:
            text = Path(log).read_text(encoding="utf-8")
        except OSError as e:
            print(f"tree: {log} does not read ({e})")
            return 2
        against = next((line[len(TREE_LINE):] for line in reversed(text.splitlines()) if line.startswith(TREE_LINE)), "")
    then = PRINT.fullmatch(against.strip())
    if not then:
        print("tree: no print of the tree to compare with: compare it by hand and declare it manual")
        return 2
    head, tree = now.split(":")
    rows = git_out(repo, "diff-tree", "-r", "--no-renames", "--name-status", "-z", then.group(2), tree)
    if rows is None:
        print(f"tree: git no longer holds the tree {then.group(2)[:12]}: compare it by hand and declare it manual")
        return 2
    top, cells = Path(git_out(repo, "rev-parse", "--show-toplevel")).resolve(), rows.split("\0")
    own = Path(log).resolve() if log is not None else None  # the log itself is written after the print it holds
    changed = [f"{how}  {name}" for how, name in zip(cells[::2], cells[1::2], strict=False) if top / name != own]
    if head != then.group(1):
        changed.insert(0, f"HEAD  {then.group(1)[:12]} -> {head[:12]}")
    if not changed:
        print("tree: the same as after the gate")
        return 0
    print(f"tree: {len(changed)} change(s) since the gate, by whatever ran after it:")
    print("\n".join(f"      | {line}" for line in changed))
    return 1


def gate_make(repo, task, log, timeout):
    """The mechanical gate through a ratified Makefile: one `make -f <file> <prerequisite>` per check."""
    make = make_cmd()
    version = make_version(make) if make else None
    if not version:
        print("gate: GNU make not on PATH: the gate runs by hand and is declared manual")
        return 2
    if not makefile(repo):
        print("gate: no Makefile in this repository: the gate runs by hand and is declared manual")
        return 2
    if log and Path(log).exists():
        print(f"gate: {log} exists; a gate log is an act and is never rewritten: name a new file")
        return 2
    if task != GATE_TASK:  # QA-station-make-01 D5: the gate runs recipes unread; another target is typed, and read, as make
        print(f"REFUSED  station.make-gate  through Make only the '{GATE_TASK}' target runs as the gate: '{task}' runs as "
              f"`make {task}`, whose recipes the hook reads")
        return 3
    state, rec, fp = ratification(repo)
    if state == "dynamic":
        print(f"REFUSED  station.makefile  dynamic include ({fp['dynamic'][0]}): it cannot be ratified, so make never reads it")
        return 3
    if state != "ratified":
        print(f"REFUSED  station.ratified  {state}: make runs what it reads, so the gate does not start; the Regent "
              "reviews (station.py ratify) and ratifies (`ratify makefile`)")
        return 3
    spec = make_target(make, repo, fp, task)
    if not isinstance(spec, dict):
        print(f"gate: no '{task}' target ({spec or 'not declared'}): the gate runs by hand and is declared manual")
        return 2
    plan = [(p, [p]) for p in spec["prereqs"]]
    if spec["recipe"]:
        plan.append((task, [a for p in spec["prereqs"] for a in ("-o", p)] + [task]))
    if not plan:
        print(f"gate: '{task}' has no prerequisites and no recipe: nothing to check")
        return 2
    lines = [f"gate log · runner make · target '{task}' · {repo.name} · {wire.now()}",
             f"GNU make {version.split()[-1]} · {fp['file']} {fp['sha256'][:12]}", ""]
    failed, refused = 0, False
    for label, argv in plan:
        again = fingerprint(repo)
        if not again or again["sha256"] != fp["sha256"]:
            refused = True
            lines.append(f"REFUSED  station.ratified  STALE mid-gate: a check changed {fp['file']} or an include; "
                         f"gate.{label} and the rest did not run")
            break
        started = time.monotonic()
        code, out, err = make_call(make, ["-f", fp["file"], *argv], repo, timeout=timeout)
        secs = time.monotonic() - started
        if code == 0:
            lines.append(f"PASS  gate.{label}  {secs:.1f}s")
        else:
            failed += 1
            lines.append(f"FAIL  gate.{label}  exit {code} · {secs:.1f}s")
            lines.extend(f"      | {l}" for l in [x for x in (out + "\n" + err).splitlines() if x.strip()][-TAIL:])
    v = "refused" if refused else "red" if failed else "green"
    lines += ["", f"{TREE_LINE}{tree_print(repo) or NO_TREE}"]
    lines.append(f"gate: {v} ({sum(1 for l in lines if l.startswith('PASS'))}/{len(plan)} pass)"
                 + (" -> return this log to DV; QA and the human are not consumed" if failed or refused else ""))
    text = "\n".join(lines)
    print(text)
    if log:
        Path(log).parent.mkdir(parents=True, exist_ok=True)
        Path(log).write_text(text + "\n", encoding="utf-8")
    return 3 if refused else 1 if failed else 0


def gate_mise(repo, task, log, timeout):
    mise = mise_cmd()
    if not mise:
        print("gate: mise not on PATH: run Rule A, Rule B, the tests and the manifest diff by hand; declare them manual")
        return 2
    if not config_file(repo):
        print("gate: no mise config in this repository: the gate runs by hand and is declared manual")
        return 2
    if log and Path(log).exists():
        print(f"gate: {log} exists; a gate log is an act and is never rewritten: name a new file")
        return 2
    state, why = trust_state(mise, repo)
    if state != "trusted":
        print(f"REFUSED  station.trust  {state or 'unknown'} ({why}): the Regent reviews the config and runs "
              "`mise trust`; `mise run` would trust it silently, so the gate does not start")
        return 3
    tasks, why = task_table(mise, repo)
    if tasks is None or task not in tasks:
        print(f"gate: no '{task}' task ({first_line(why) or 'not declared'}): the gate runs by hand and is declared manual")
        return 2
    spec = tasks[task]
    plan = [dep_spec(d) for d in spec.get("depends") or []]
    if spec.get("run") or spec.get("file"):
        plan.append(["--skip-deps", task])
    if not plan:
        print(f"gate: '{task}' has no depends and no run: nothing to check")
        return 2
    rows, _ = tool_rows(mise, repo)
    tools = ", ".join(f"{t}@{v}{'' if ok else ' (NOT INSTALLED)'}" for t, v, ok in rows or []) or "none pinned"
    lines = [f"gate log · task '{task}' · {repo.name} · {wire.now()}", f"mise {mise_version(mise, repo) or '?'} · toolchain {tools}", ""]
    failed = 0
    for argv in plan:
        label, code, secs, tail = run_check(mise, repo, argv, timeout)
        if code == 0:
            lines.append(f"PASS  gate.{label}  {secs:.1f}s")
        else:
            failed += 1
            lines.append(f"FAIL  gate.{label}  exit {code} · {secs:.1f}s")
            lines.extend(f"      | {l}" for l in tail)
    v = "red" if failed else "green"
    lines += ["", f"{TREE_LINE}{tree_print(repo) or NO_TREE}"]
    lines.append(f"gate: {v} ({len(plan) - failed}/{len(plan)} pass)"
                 + (" -> return this log to DV; QA and the human are not consumed" if failed else ""))
    text = "\n".join(lines)
    print(text)
    if log:
        Path(log).parent.mkdir(parents=True, exist_ok=True)
        Path(log).write_text(text + "\n", encoding="utf-8")
    return 1 if failed else 0


# ---------- scaffold: a proposed mise.toml from the stack -------------------------------------

def shallow_files(repo, depth=3):
    for base, dirs, files in os.walk(repo):
        rel = Path(base).relative_to(repo)
        dirs[:] = [d for d in dirs if d not in WALK_SKIP] if len(rel.parts) < depth else []
        for f in files:
            yield rel / f


def read(repo, rel):
    try:
        return (repo / rel).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def detect_stack(repo):
    """(tools, tests): {tool: pin} and [(task name, command, description)] read from the repository."""
    files = list(shallow_files(repo))
    names = {f.name for f in files}
    tools, tests = {}, []
    projects = [f for f in files if f.suffix in (".csproj", ".fsproj", ".sln", ".slnx")]
    if projects or "global.json" in names:
        pin = None
        if (repo / "global.json").is_file():
            try:
                pin = json.loads(read(repo, "global.json")).get("sdk", {}).get("version")
            except ValueError:
                pin = None
        majors = [int(m) for f in projects for m in re.findall(r"<TargetFrameworks?>[^<]*?net(\d+)\.", read(repo, f))]
        tools["dotnet"] = pin or (str(max(majors)) if majors else "latest")
        tests.append(("dotnet", "dotnet test", "Tests: the .NET suite passes"))
    if "Cargo.toml" in names:
        chan = re.search(r'channel\s*=\s*"([^"]+)"', read(repo, "rust-toolchain.toml"))
        plain = first_line(read(repo, "rust-toolchain"))
        tools["rust"] = chan.group(1) if chan else plain or "stable"
        tests.append(("rust", "cargo test", "Tests: the Rust suite passes"))
    py = [f for f in files if f.suffix == ".py" and len(f.parts) <= 2]
    if py or names & {"pyproject.toml", "setup.py", "requirements.txt"}:
        tools["python"] = first_line(read(repo, ".python-version")) or f"{sys.version_info[0]}.{sys.version_info[1]}"
        if (repo / "scripts" / "doctor.py").is_file() and (repo / ".claude-plugin" / "plugin.json").is_file():
            tests.append(("python", "python scripts/doctor.py", "Health: regency doctor, every self-test included"))
        elif names & {"pytest.ini", "conftest.py"} or (repo / "tests").is_dir() or "[tool.pytest" in read(repo, "pyproject.toml"):
            tests.append(("python", "python -m pytest", "Tests: the Python suite passes"))
    if "package.json" in names and (repo / "package.json").is_file():
        pin = first_line(read(repo, ".nvmrc"), read(repo, ".node-version")).lstrip("v")
        tools["node"] = pin or "lts"
        try:
            if json.loads(read(repo, "package.json")).get("scripts", {}).get("test"):
                tests.append(("node", "npm test", "Tests: the Node suite passes"))
        except ValueError:
            pass
    return tools, tests


def render_toml(repo, tools, tests):
    lines = [f"# The station for {repo.name}, proposed by regency scripts/station.py scaffold.",
             "# The Regent reviews it, then runs: mise trust, mise install, mise lock. An agent runs none of them.", ""]
    if tools:
        lines.append("[tools]")
        lines += [f'{t} = "{v}"' for t, v in tools.items()]
        lines.append("")
    gate = []
    for stack, command, description in tests:
        name = "test" if len(tests) == 1 else f"test-{stack}"
        gate.append(name)
        lines += [f"[tasks.{name}]", f'description = "{description}"', f'run = "{command}"', ""]
    if wire.virtual_dir(repo) and any(wire.virtual_dir(repo).glob("manifest*.json")):
        gate.append("lineage")
        lines += ["[tasks.lineage]", 'description = "Lineage: every norm slice resolves (vp.py check)"',
                  "run = 'python \"{{env.REGENCY_ROOT}}/scripts/vp.py\" check'", ""]
    lines += ["# Rule A, Rule B and the F3 manifest diff are this project's own checks",
              "# (library/team/references/vocabulary-map.md section 3). Wire each one, then add it to the gate:",
              '# [tasks.rule-a]        run = "..."', '# [tasks.rule-b]        run = "..."',
              '# [tasks.manifest-diff] run = "..."', "",
              f"[tasks.{GATE_TASK}]", 'description = "The mechanical gate: runs before the human (ORCHESTRATION section 13)"',
              "depends = [" + ", ".join(f'"{g}"' for g in gate) + "]", ""]
    return "\n".join(lines)


def cmd_scaffold(repo, write):
    tools, tests = detect_stack(repo)
    text = render_toml(repo, tools, tests)
    existing = config_file(repo)
    if not write:
        print(text)
        if existing:
            print(f"# note: {existing.relative_to(repo).as_posix()} already exists; compare, never overwrite")
        return 0
    if existing:
        print(f"scaffold: {existing.relative_to(repo).as_posix()} exists; scaffold never overwrites")
        return 1
    (repo / "mise.toml").write_text(text, encoding="utf-8")
    print(f"scaffold: wrote mise.toml ({len(tools)} tool(s), {len(tests)} test task(s)); "
          "next: the Regent reviews it and runs mise trust, mise install, mise lock")
    return 0


def render_makefile(repo, tests):
    """A proposed Makefile: one target per test command, `gate` depending on them, .PHONY for each."""
    lines = [f"# The station for {repo.name}, proposed by regency scripts/station.py scaffold-makefile.",
             "# make runs what it reads: the Regent reviews it (station.py ratify) and ratifies it before any make call.",
             "", "PYTHON ?= python", ""]
    gate = []
    for stack, command, description in tests:
        name = "test" if len(tests) == 1 else f"test-{stack}"
        gate.append(name)
        if command.startswith("python "):
            command = "$(PYTHON) " + command[len("python "):]
        lines += [f"# {description}", f"{name}:", f"\t{command}", ""]
    if wire.virtual_dir(repo) and any(wire.virtual_dir(repo).glob("manifest*.json")):
        gate.append("lineage")
        lines += ["# Lineage: every norm slice resolves (vp.py check)", "lineage:",
                  '\t$(PYTHON) "$(REGENCY_ROOT)/scripts/vp.py" check', ""]
    lines += ["# Rule A, Rule B and the F3 manifest diff are this project's own checks",
              "# (library/team/references/vocabulary-map.md section 3). Wire each one, then add it to the gate:",
              "# rule-a: ; ...", "# rule-b: ; ...", "# manifest-diff: ; ...", "",
              "# The mechanical gate: runs before the human (ORCHESTRATION section 13)",
              f"{GATE_TASK}: {' '.join(gate)}".rstrip(), "",
              f".PHONY: {' '.join([GATE_TASK, *gate])}", ""]
    return "\n".join(lines)


def cmd_scaffold_makefile(repo, write):
    _, tests = detect_stack(repo)
    text = render_makefile(repo, tests)
    existing = makefile(repo)
    if not write:
        print(text)
        if existing:
            print(f"# note: {existing.name} already exists; compare, never overwrite")
        return 0
    if existing:
        print(f"scaffold-makefile: {existing.name} exists; scaffold-makefile never overwrites")
        return 1
    (repo / "Makefile").write_text(text, encoding="utf-8")
    print(f"scaffold-makefile: wrote Makefile ({len(tests)} test target(s)); it is unratified: the Regent reviews it "
          "(station.py ratify) and ratifies it before make runs")
    return 0


# ---------- line: the station as one slice ----------------------------------------------------

def mise_line(repo):
    """(parts, has gate task) of the mise half of the line."""
    mise = mise_cmd()
    if not mise:
        return ["mise absent (optional layer)"], False
    if not config_file(repo):
        return [f"mise {mise_version(mise, repo) or '?'}", "no mise config"], False
    state, _ = trust_state(mise, repo)
    rows, _ = tool_rows(mise, repo)
    rows = rows or []
    tasks, _ = task_table(mise, repo)
    gate = (tasks or {}).get(GATE_TASK)
    return [f"mise {mise_version(mise, repo) or '?'}", state or "trust unknown",
            f"{len(rows)} tool(s), {sum(1 for _, _, ok in rows if not ok)} missing, "
            f"{sum(1 for _, v, _ in rows if floating(v))} floating",
            f"gate -> {len(gate.get('depends') or [])} check(s)" if gate else "no gate task"], bool(gate)


def make_line(repo):
    """(parts, has gate target) of the Make half; empty without a Makefile. No make call reads an unratified one."""
    items, (make, version, state, fp, gate) = make_items(repo)
    if not fp and not version:
        why = next(m for l, i, m in items if i == "make")
        return ([] if why.startswith("no Makefile") else [f"Makefile, {why}"]), False
    if state == "dynamic":
        return [f"make {version.split()[-1]}", "Makefile cannot be ratified (dynamic include)"], False
    return [f"make {version.split()[-1]}", state,
            f"gate -> {len(gate['prereqs'])} check(s)" if gate else
            ("no gate target" if state == "ratified" else "gate unread until ratified")], bool(gate)


def station_line(repo):
    mise_parts, mise_gate = mise_line(repo)
    make_parts, make_gate = make_line(repo)
    runner = "runner mise" if mise_gate else "runner make" if make_gate else "runner manual"
    return wire.one_line("station", runner, *mise_parts, *make_parts)


# ---------- self-test ------------------------------------------------------------------------

STUB = r'''
import json, os, sys
args = sys.argv[1:]
with open(os.environ["STUB_LOG"], "a", encoding="utf-8") as f:
    f.write(json.dumps({"args": args, "auto": os.environ.get("MISE_TASK_RUN_AUTO_INSTALL"),
                        "yes": os.environ.get("MISE_YES")}) + "\n")
if args[:1] == ["--version"]:
    print("2026.10.9 linux-x64 (2026-10-13)"); sys.exit(0)
if args[:2] == ["trust", "--show"]:
    print(os.getcwd() + ": " + os.environ.get("STUB_TRUST", "trusted")); sys.exit(0)
if args[:1] == ["trust"]:
    sys.exit(0)
if os.environ.get("STUB_BLOCKED") and args[:1] in (["ls"], ["tasks"]):
    print("mise ERROR error parsing config file: mise.toml", file=sys.stderr)
    print("mise ERROR Config files in mise.toml are not trusted.", file=sys.stderr)
    sys.exit(1)
if args[:2] == ["ls", "--current"]:
    print(open(os.environ["STUB_TOOLS"], encoding="utf-8").read()); sys.exit(0)
if args[:2] == ["tasks", "ls"]:
    print(open(os.environ["STUB_TASKS"], encoding="utf-8").read()); sys.exit(0)
if args[:2] == ["tasks", "validate"]:
    sys.exit(int(os.environ.get("STUB_VALIDATE", "0")))
if args[:1] == ["run"]:
    name = [a for a in args[1:] if not a.startswith("-")][0]
    code = int(os.environ.get("STUB_RUN_" + name.replace("-", "_").upper(), "0"))
    print("[" + name + "] ran")
    if code:
        print("[" + name + "] ERROR task failed", file=sys.stderr)
    sys.exit(code)
sys.exit(9)
'''


def captured(fn, *a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = fn(*a)
    return code, buf.getvalue()


def selftest():
    keep = dict(os.environ)
    os.environ.pop("CLAUDECODE", None)  # whether this session has guards is not the fixtures' business
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            root = wire.build_fixture(tmp / "proj")
            stub, log = tmp / "stub_mise.py", tmp / "calls.jsonl"
            stub.write_text(STUB, encoding="utf-8")
            tools_ok, tools_bad, tasks_f = tmp / "tools_ok.json", tmp / "tools_bad.json", tmp / "tasks.json"
            src = {"type": "mise.toml", "path": str(root / "mise.toml")}
            tools_ok.write_text(json.dumps({"python": [{"version": "3.13.8", "requested_version": "3.13",
                                                        "installed": True, "source": src}]}), encoding="utf-8")
            tools_bad.write_text(json.dumps({"python": [{"version": "3.13", "requested_version": "3.13", "installed": False, "source": src}],
                                             "node": [{"version": "24", "requested_version": "latest", "installed": True, "source": src}],
                                             "jq": [{"version": "1.7", "requested_version": "1.7", "installed": False,
                                                     "source": {"type": "mise.toml", "path": str(tmp / "global.toml")}}]}),
                                 encoding="utf-8")
            tasks_f.write_text(json.dumps([{"name": "rule-a", "depends": [], "run": ["x"]},
                                           {"name": "test", "depends": [], "run": ["y"]},
                                           {"name": "gate", "depends": ["rule-a", "test"], "run": []}]), encoding="utf-8")
            os.environ.update({"STUB_LOG": str(log), "STUB_TOOLS": str(tools_ok), "STUB_TASKS": str(tasks_f),
                               "STUB_TRUST": "trusted", "MISE_YES": "1"})

            def levels(items):
                return {i: l for l, i, _ in items}

            def calls():
                return [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines()] if log.is_file() else []

            unit = "M01.S01.T01"
            os.environ["REGENCY_MISE"] = "none"
            absent = check_station(root, unit)
            cases = [(levels(absent).get("mise") == "SKIP" and verdict(absent) == "green", "mise absent: SKIP, regency items still run, green")]
            cases.append((captured(cmd_gate, root, GATE_TASK, None, 30)[0] == 2,
                          "mise absent: gate cannot run (exit 2), declared manual"))

            os.environ["REGENCY_MISE"] = str(stub)
            nocfg = check_station(root, unit)
            cases.append((levels(nocfg).get("config") == "WARN" and levels(nocfg).get("trust") == "SKIP", "no mise config: WARN, mise items SKIP"))

            (root / "mise.toml").write_text('[tools]\npython = "3.13"\n', encoding="utf-8")
            (root / "mise.lock").write_text("", encoding="utf-8")
            green = check_station(root, unit)
            cases.append((verdict(green) == "green" and captured(cmd_check, root, unit, False)[0] == 0,
                          "prepped station: green, exit 0"))
            cases.append((levels(green).get("gate-task") == "OK" and levels(green).get("lineage") == "OK", "gate task and lineage read"))
            cases.append((levels(check_station(root, "M02.S01.T03")).get("ledger") == "OK", "unit covered by its module's ledger item"))
            cases.append((levels(check_station(root, "M09.S01.T01")).get("ledger") == "FAIL", "unit with no ledger entry: FAIL"))
            cases.append((levels(check_station(root, "M01.S02.T01")).get("ledger") == "WARN", "blocked unit: WARN, team check 2 decides"))
            cases.append((not any(c["args"][:1] == ["run"] or c["args"] == ["trust"] for c in calls()),
                          "check is read-only: no run, no trust"))

            os.environ["STUB_TRUST"] = "untrusted"
            cases.append((levels(check_station(root, unit)).get("trust") == "FAIL", "untrusted config: FAIL"))
            os.environ["STUB_BLOCKED"] = "1"
            held = check_station(root, unit)
            cases.append(([l for l, _, _ in held].count("FAIL") == 1 and levels(held).get("tools") == "SKIP"
                          and levels(held).get("gate-task") == "SKIP" and levels(held).get("tasks") == "SKIP",
                          "untrusted config mise cannot read: one FAIL (trust), the rest wait"))
            os.environ.pop("STUB_BLOCKED")
            log.write_text("", encoding="utf-8")
            code, text = captured(cmd_gate, root, GATE_TASK, None, 30)
            cases.append((code == 3 and "REFUSED" in text and not any(c["args"][:1] == ["run"] for c in calls()),
                          "gate refuses an untrusted station before any run (exit 3)"))
            os.environ["STUB_TRUST"] = "trusted"

            os.environ["STUB_TOOLS"] = str(tools_bad)
            bad = check_station(root, unit)
            msg = next(m for l, i, m in bad if i == "tools")
            cases.append((levels(bad).get("tools") == "FAIL" and "python@3.13" in msg and "jq" not in msg,
                          "missing tool: FAIL; tools from other configs ignored"))
            (root / "mise.toml").write_text('[tools]\nnode = "latest"\n', encoding="utf-8")
            tools_bad.write_text(json.dumps({"node": [{"version": "24", "requested_version": "latest", "installed": True, "source": src}]}),
                                 encoding="utf-8")
            cases.append((levels(check_station(root, unit)).get("tools") == "WARN", "floating pin: WARN"))
            os.environ["STUB_TOOLS"] = str(tools_ok)

            os.environ["STUB_VALIDATE"] = "1"
            cases.append((levels(check_station(root, unit)).get("tasks") == "FAIL", "invalid tasks: FAIL"))
            os.environ["STUB_VALIDATE"] = "0"

            log.write_text("", encoding="utf-8")
            os.environ["STUB_RUN_RULE_A"] = "1"
            code, text = captured(cmd_gate, root, GATE_TASK, None, 30)
            runs = [c for c in calls() if c["args"][:1] == ["run"]]
            cases.append((code == 1 and "FAIL  gate.rule-a" in text and "PASS  gate.test" in text and "| [rule-a] ERROR" in text,
                          "gate: one verdict per check, failure carries its evidence"))
            cases.append((len(runs) == 2 and all(c["auto"] == "false" and c["yes"] is None for c in runs),
                          "gate runs without auto-install and without MISE_YES"))
            os.environ.pop("STUB_RUN_RULE_A")
            glog = tmp / "GT-01.log"
            code, _ = captured(cmd_gate, root, GATE_TASK, str(glog), 30)
            cases.append((code == 0 and glog.is_file() and "gate: green (2/2 pass)" in glog.read_text(encoding="utf-8"),
                          "green gate writes its log"))
            cases.append((captured(cmd_gate, root, GATE_TASK, str(glog), 30)[0] == 2, "an existing gate log is never rewritten"))

            arch = root / ".guidelines/.decisions/ARCHITECTURE.md"
            arch.write_text(arch.read_text(encoding="utf-8") + "\n[warn'STALE' on='2026-10-13']\n", encoding="utf-8")
            cases.append((levels(check_station(root, unit)).get("stale") == "WARN", "STALE line: WARN"))
            (root / "src/Ledger.cs").unlink()
            cases.append((levels(check_station(root, unit)).get("lineage") == "FAIL", "broken lineage: FAIL"))

            line = station_line(root)
            cases.append(("\n" not in line and "trusted" in line and "gate -> 2 check(s)" in line, "station line: one slice"))

            (root / "App").mkdir()
            (root / "App/App.csproj").write_text("<Project><PropertyGroup><TargetFramework>net10.0</TargetFramework>"
                                                 "</PropertyGroup></Project>", encoding="utf-8")
            (root / ".python-version").write_text("3.13\n", encoding="utf-8")
            (root / "tool.py").write_text("print(1)\n", encoding="utf-8")
            (root / "tests").mkdir()
            code, text = captured(cmd_scaffold, root, False)
            cases.append(('dotnet = "10"' in text and 'python = "3.13"' in text and '"test-dotnet"' in text and '"lineage"' in text,
                          "scaffold reads the stack: dotnet 10, python 3.13, tests, lineage"))
            cases.append((captured(cmd_scaffold, root, True)[0] == 1, "scaffold --write never overwrites"))
            (root / "mise.toml").unlink()
            code, _ = captured(cmd_scaffold, root, True)
            cases.append((code == 0 and "[tasks.gate]" in read(root, "mise.toml"), "scaffold --write creates mise.toml when absent"))
            cases += make_cases(tmp / "make")
            return wire.check(cases)
    finally:
        os.environ.clear()
        os.environ.update(keep)


def make_cases(tmp):
    """Acceptance criteria of station-make, each in a throwaway git repository with a temporary home."""
    tmp.mkdir(parents=True)
    home = tmp / "home"
    os.environ.update({"HOME": str(home), "REGENCY_JUDGE_HOME": str(home / ".claude" / "regency"), "REGENCY_MISE": "none"})
    os.environ.pop("REGENCY_MAKE", None)
    cases = []

    def repo(name, text, **extra):
        root = tmp / name
        root.mkdir()
        subprocess.run(["git", "init", "-q", str(root)], capture_output=True)
        (root / "Makefile").write_text(text.replace("$T", str(root)), encoding="utf-8")
        for rel, body in extra.items():
            (root / rel.replace("__", ".")).write_text(body, encoding="utf-8")
        return root

    def store_bytes():
        return store_file().read_bytes() if store_file().is_file() else b""

    # AC 3: the review is read-only
    t = repo("review", "X := $(shell touch $T/ran)\ninclude common.mk\n.PHONY: gate\ngate: a\na:\n\t+@echo a\n",
             common__mk="Y = 1\n")
    before = store_bytes()
    code, text = captured(cmd_ratify, t, False)
    fp = fingerprint(t)
    cases.append((code == 0 and fp["sha256"] in text and "$(shell" in text and "+ recipe" in text
                  and store_bytes() == before and not (t / "ran").exists(),
                  "AC3 ratify review: fingerprint and the $(shell and + lines shown; station.json unchanged; nothing ran"))

    # AC 4: ratify, then STALE on a byte of the Makefile or of a literal include
    code, _ = captured(cmd_ratify, t, True)
    cases.append((code == 0 and ratification(t)[0] == "ratified" and not (t / "ran").exists(),
                  "AC4 ratify --yes records the fingerprint; make is not called"))
    mk = t / "Makefile"
    mk.write_bytes(mk.read_bytes() + b"#")
    cases.append((ratification(t)[0] == "STALE", "AC4 one byte of the Makefile changed: STALE"))
    captured(cmd_ratify, t, True)
    (t / "common.mk").write_text("Y = 2\n", encoding="utf-8")
    cases.append((ratification(t)[0] == "STALE", "AC4 one byte of a literally included file changed: STALE"))
    cases.append((repo_key(t) in json.loads(store_file().read_text(encoding="utf-8"))["repos"]
                   and norm(store_file()).startswith(norm(home)), "AC4 the record is keyed by the repository's path, under the temporary home"))

    # AC 5: a dynamic include cannot be ratified
    d = repo("dynamic", "X = extra\ninclude $(X).mk\ngate: ;\n")
    before = store_bytes()
    code, text = captured(cmd_ratify, d, True)
    cases.append((code == 1 and "DYNAMIC" in text and store_bytes() == before and ratification(d)[0] == "dynamic",
                  "AC5 dynamic include: ratify --yes records nothing (exit 1)"))
    # QA-station-make-01 D1, D10: every include make reads as a directive is fingerprinted; eval-built and load cannot be
    tab = repo("tabbed", "ifneq ($(wildcard local.mk),)\n\tinclude local.mk\nendif\nall: ; @echo A=$(A)\n", local__mk="A=1\n")
    first = fingerprint(tab)
    (tab / "local.mk").write_text("A=2\nX := $(shell touch PWNED)\n", encoding="utf-8")
    cases.append(("local.mk" in first["includes"] and fingerprint(tab)["sha256"] != first["sha256"],
                  "D1 a tab-led include inside a conditional is fingerprinted: its change reads STALE"))
    pre = repo("prefix", ".RECIPEPREFIX = >\nall: ; @echo $(A)\n\tinclude late.mk\n>include pre.mk\n", late__mk="A=1\n",
               pre__mk="B=1\n")
    cases.append((set(fingerprint(pre)["includes"]) == {"late.mk", "pre.mk"},
                  "D1 under .RECIPEPREFIX a tab-led include, and one led by the prefix, are fingerprinted"))
    ev = repo("evalinc", "$(eval include x.mk)\nall: ;\n", x__mk="X=1\n")
    ld = repo("loaded", "-load ./plug.so\nall: ;\n")
    before = store_bytes()
    e_code, _ = captured(cmd_ratify, ev, True)
    l_code, l_text = captured(cmd_ratify, ld, True)
    cases.append((e_code == 1 and l_code == 1 and "load" in l_text and ratification(ev)[0] == ratification(ld)[0] == "dynamic"
                  and store_bytes() == before,
                  "D10 $(eval include ...) and -load cannot be fingerprinted: ratify --yes names them and records nothing"))
    # QA-station-make-02 N4: an $(eval ...) whose text is not a literal assignment, and any $(file <...), are dynamic
    for i, text in enumerate(("KW := include\n$(eval $(KW) x.mk)\nall: ;\n", "$(eval $(file <x.mk))\nall: ;\n",
                              "$(eval load ./plug.so)\nall: ;\n", "X := $(file <x.mk)\nall: ;\n", "X := ${file < x.mk}\nall: ;\n",
                              "define T\nall: ; @echo $(1)\nendef\n$(eval $(call T,hi))\n", "all:\n\t$(eval Y := $(X))\n",
                              "$(eval $(NAME) := 1)\nall: ;\n", "all: ; $(foreach p,a b,$(eval $(p) := 1))\n")):
        d4 = repo(f"evaldyn{i}", text, x__mk="X := $(shell touch EVRAN)\n")
        before = store_bytes()
        code, out = captured(cmd_ratify, d4, True)
        cases.append((code == 1 and ratification(d4)[0] == "dynamic" and store_bytes() == before,
                      f"N4 an eval that is not a literal assignment, or a $(file <...), cannot be ratified: {' | '.join(text.splitlines())!r}"))
    for i, text in enumerate(("$(eval X := 1)\nall: ;\n", "all:\n\t$(eval V := $(shell git describe))\n",
                              "$(file >out.txt,hi)\nall: ;\n", "all: ; $(eval override Y = a$$b)\n")):
        lit = repo(f"evallit{i}", text)
        cases.append((ratification(lit)[0] == "unratified", f"N4 an eval of a literal assignment stays ratifiable: {text!r}"))
    # QA-station-make-03 W8: make's call runs a built-in function of the name it is given
    for i, text in enumerate(("$(call eval,include x.mk)\nall: ;\n", "E := eval\n$(call $(E),include x.mk)\nall: ;\n",
                              "${call eval,include x.mk}\nall: ;\n", "all: ; @echo $(call  file,<x.mk)\n",
                              "KW := include\nall: ; $(call eval,$(KW) x.mk)\n", "$(call eval,X := 1)\nall: ;\n")):
        d8 = repo(f"calldyn{i}", text, x__mk="X := $(shell touch EVRAN)\n")
        before = store_bytes()
        code, out = captured(cmd_ratify, d8, True)
        cases.append((code == 1 and ratification(d8)[0] == "dynamic" and "call" in out and store_bytes() == before,
                      f"W8 a $(call) of eval, file or a name not written out cannot be ratified: {' | '.join(text.splitlines())!r}"))
    for i, text in enumerate(("T = $(1)-x\nall: ; @echo $(call T,a)\n", "T = $(1)\nall: ; @echo ${call T , a}\n")):
        lit = repo(f"calllit{i}", text)
        cases.append((ratification(lit)[0] == "unratified", f"W8 a $(call) of a name written out stays ratifiable: {text!r}"))
    rv = repo("bang", "V != cat VERSION\nW = $(call shell,touch CALLRAN)\nall: ; @echo $(V)\n", VERSION="1.0\n")
    code, out = captured(cmd_ratify, rv, False)
    cases.append((code == 0 and "expanded as make text" in out and "VERSION" not in fingerprint(rv)["includes"]
                  and any("call" in ln and "RUNS" in ln for ln in out.splitlines()) and not (rv / "CALLRAN").exists(),
                  "W8 the review says a != output is expanded as make text, and names a $(call shell,...) line"))
    nested = repo("nested", "include a.mk\n", a__mk="include b.mk\n", b__mk="B = 1\n")
    first = fingerprint(nested)["sha256"]
    (nested / "b.mk").write_text("B = 2\n", encoding="utf-8")
    cases.append((fingerprint(nested)["includes"] == ["a.mk", "b.mk"] and fingerprint(nested)["sha256"] != first,
                  "an include inside an include is fingerprinted too"))

    def lv(root):
        return {i: l for l, i, _ in check_station(root)}

    make_items_named = ("make", "makefile", "ratified", "make-gate")
    # AC 1: make absent
    a = repo("absent", "X := $(shell touch $T/ran)\ngate: ;\n")
    keep_path = os.environ.get("PATH", "")
    (tmp / "nobin").mkdir()
    os.environ["PATH"] = str(tmp / "nobin")
    gone = check_station(a)
    os.environ["PATH"] = keep_path
    (a / "Makefile").rename(a / "Makefile.off")
    without = check_station(a)

    def other(items):  # git left that PATH with make, and these rows ask git
        return [row for row in items if row[1] not in ("push-check", "branch", "identity")]

    (a / "Makefile.off").rename(a / "Makefile")
    cases.append((all(lv_ == "SKIP" for l_, i_, _ in gone for lv_ in [l_] if i_ in make_items_named)
                  and next(m for l_, i_, m in gone if i_ == "make").startswith("make not on PATH")
                  and verdict(other(gone)) == verdict(other(without)) and not (a / "ran").exists(),
                  "AC1 make absent from PATH: SKIP station.make, every make item SKIP, the verdict unchanged"))
    other = tmp / "bmake"
    other.write_text("#!/bin/sh\necho 'bmake 20240711'\n", encoding="utf-8")
    other.chmod(0o755)
    os.environ["REGENCY_MAKE"] = str(other)
    cases.append((lv(a).get("make") == "SKIP" and lv(a).get("ratified") == "SKIP", "another make on PATH: SKIP, only GNU make is read"))
    os.environ.pop("REGENCY_MAKE")
    gnu = make_version(make_cmd())
    if not gnu:
        cases.append((True, "GNU make not on this machine: AC 2, 6, 7, 8 and 12 need it and are not run here"))
        return cases

    # AC 2: no make call before ratification (check and line here; gate in its own cases)
    code, text = captured(cmd_check, a, None, False)
    line = station_line(a)
    cases.append((code == 1 and "FAIL    station.ratified" in text and "unratified" in line and not (a / "ran").exists(),
                  "AC2 unratified: check prints FAIL station.ratified, line says unratified, $(shell never ran"))
    captured(cmd_ratify, a, True)
    (a / "Makefile").write_text("X := $(shell touch $T/ran)\ngate: b\nb: ;\n".replace("$T", str(a)), encoding="utf-8")
    stale = check_station(a)
    cases.append((lv(a).get("ratified") == "FAIL" and "STALE" in next(m for l_, i_, m in stale if i_ == "ratified")
                  and "STALE" in station_line(a) and not (a / "ran").exists(),
                  "AC2 STALE: FAIL station.ratified ... STALE, and still no make call"))
    captured(cmd_ratify, a, True)
    ok = check_station(a)
    cases.append((lv(a).get("ratified") == "OK" and "gate -> b" in next(m for l_, i_, m in ok if i_ == "make-gate")
                  and "runner make" in station_line(a) and "gate -> 1 check(s)" in station_line(a),
                  "AC4 ratified: OK station.ratified; make-gate read from make's database; the line names the runner"))

    # AC 6: the caller's MAKEFILES and MAKEFLAGS never reach make
    e = repo("clean", ".PHONY: gate x\ngate: x\nx:\n\t@true\n", evil__mk="X := $(shell touch $T/evil-read)\n".replace("$T", str(tmp / "clean")))
    captured(cmd_ratify, e, True)
    os.environ.update({"MAKEFILES": str(e / "evil.mk"), "MAKEFLAGS": "-e", "GNUMAKEFLAGS": "--eval=$(shell touch evil-flag)"})
    seen = lv(e).get("make-gate")
    for name in MAKE_ENV_DROP:
        os.environ.pop(name, None)
    cases.append((seen == "OK" and not (e / "evil-read").exists() and not (e / "evil-flag").exists(),
                  "AC6 check: MAKEFILES, MAKEFLAGS and GNUMAKEFLAGS removed before make reads the Makefile"))
    os.environ.update({"MAKEFILES": str(e / "evil.mk"), "MFLAGS": "-e", "GNUMAKEFLAGS": "--eval=$(shell touch evil-flag)"})
    code, _ = captured(cmd_gate, e, GATE_TASK, None, 30, "make")
    for name in MAKE_ENV_DROP:
        os.environ.pop(name, None)
    cases.append((code == 0 and not (e / "evil-read").exists() and not (e / "evil-flag").exists(),
                  "AC6 gate --runner make: the caller's MAKEFILES, MFLAGS and GNUMAKEFLAGS never reach make"))

    # AC 2, the gate: refused before any make call
    u = repo("unratified", "X := $(shell touch $T/ran)\n.PHONY: gate a\ngate: a\na: ;\n")
    code, text = captured(cmd_gate, u, GATE_TASK, None, 30, "make")
    cases.append((code == 3 and any(l.startswith("REFUSED  station.ratified") for l in text.splitlines())
                  and not (u / "ran").exists(), "AC2 gate --runner make on an unratified Makefile: exit 3, REFUSED, nothing ran"))
    d_code, d_text = captured(cmd_gate, d, GATE_TASK, None, 30, "make")
    cases.append((d_code == 3 and d_text.startswith("REFUSED  station.makefile"), "a dynamic include: the gate refuses (exit 3)"))

    # AC 7: one verdict per check, evidence, header, the log is an act
    g = repo("gate", ".PHONY: gate a b\ngate: a b\n\t@echo gate-own\na:\n\t@echo a-ok\nb:\n\t@echo b-broke; exit 1\n")
    captured(cmd_ratify, g, True)
    glog = g / "g.log"
    code, text = captured(cmd_gate, g, GATE_TASK, str(glog), 30, "make")
    head = f"GNU make {gnu.split()[-1]} · Makefile {fingerprint(g)['sha256'][:12]}"
    body = read(g, "g.log")
    cases.append((code == 1 and "PASS  gate.a" in body and "FAIL  gate.b" in body and "| b-broke" in body and head in body,
                  "AC7 gate --runner make: exit 1, PASS gate.a, FAIL gate.b with its evidence, header names make and the fingerprint"))
    cases.append(("PASS  gate.gate" in body and "(2/3 pass)" in body, "the gate's own recipe runs last, its prerequisites held"))
    cases.append((captured(cmd_gate, g, GATE_TASK, str(glog), 30, "make")[0] == 2, "AC7 a second run with the same --log exits 2"))
    w = repo("rewrite", ".PHONY: gate a b\ngate: a b\na:\n\techo '# changed' >> Makefile\nb:\n\ttouch b-ran\n")
    captured(cmd_ratify, w, True)
    code, text = captured(cmd_gate, w, GATE_TASK, None, 30, "make")
    cases.append((code == 3 and "STALE mid-gate" in text and not (w / "b-ran").exists(),
                  "a check that changes the Makefile stops the gate before the next make call (exit 3)"))

    # QA-station-make-01 D5: through Make the gate runs only the gate target; another --task is refused, nothing run
    c = repo("task", ".PHONY: gate clean\ngate: ;\nclean: ; rm -rf build\n")
    (c / "build").mkdir()
    captured(cmd_ratify, c, True)
    code, text = captured(cmd_gate, c, "clean", None, 30, "make")
    code_p, _ = captured(cmd_gate, c, "clean", None, 30)
    cases.append((code == 3 and code_p == 3 and "REFUSED" in text and (c / "build").is_dir(),
                  "D5 gate --task clean through Make: refused (exit 3), the recipe never ran"))

    # AC 8: the runner choice
    stub, calls_log = tmp / "stub_mise.py", tmp / "mise-calls.jsonl"
    stub.write_text(STUB, encoding="utf-8")
    tasks_f, tools_f = tmp / "tasks.json", tmp / "tools.json"
    tasks_f.write_text(json.dumps([{"name": "gate", "depends": ["test"], "run": []}, {"name": "test", "depends": [], "run": ["y"]}]),
                       encoding="utf-8")
    tools_f.write_text("{}", encoding="utf-8")
    (g / "mise.toml").write_text("[tasks.test]\nrun = 'true'\n", encoding="utf-8")
    os.environ.update({"REGENCY_MISE": str(stub), "STUB_LOG": str(calls_log), "STUB_TASKS": str(tasks_f),
                       "STUB_TOOLS": str(tools_f), "STUB_TRUST": "trusted"})
    code, text = captured(cmd_gate, g, GATE_TASK, None, 30)
    by_mise = "mise" in text.splitlines()[1] and "PASS  gate.test" in text
    code_m, text_m = captured(cmd_gate, g, GATE_TASK, None, 30, "make")
    os.environ["REGENCY_MISE"] = "none"
    cases.append((by_mise and code == 0 and "GNU make" in text_m and "FAIL  gate.b" in text_m and code_m == 1,
                  "AC8 mise gate task and ratified Makefile: gate runs mise; --runner make runs Make"))
    (g / "mise.toml").unlink()
    cases.append(("GNU make" in captured(cmd_gate, g, GATE_TASK, None, 30)[1], "no mise gate task: gate runs Make"))
    return cases + push_check_cases(tmp) + identity_cases(tmp) + prepared_cases(tmp) + tree_cases(tmp) + scaffold_cases(tmp)


def push_check_cases(tmp):
    """The station's row on the check over main, on a real repository: before it is written, once it is, and in its shell."""
    repo = tmp / "pushed"
    repo.mkdir()
    agent = {"CLAUDECODE": "1"}
    kept = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("GIT_CONFIG")}
    try:
        cases = [(push_check(repo, agent)[0] == "SKIP", "push-check: outside a repository, SKIP")]
        subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
        level, _, why = push_check(repo, agent)
        cases.append((level == "WARN" and "not in force" in why and not (repo / ".claude").exists(), f"push-check: not written, WARN, and nothing is written ({why})"))
        cases.append((push_check(repo, {})[0] == "SKIP", "push-check: a terminal that is no agent's, SKIP"))
        subprocess.run([sys.executable, str(HERE / "hook-refs.py"), "--install", str(repo)], check=True, capture_output=True)
        level, _, why = push_check(repo, agent)
        cases.append((level == "WARN" and "new session" in why, f"push-check: written, and this shell has it not, WARN ({why})"))
        env = json.loads((repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))["env"]
        cases.append((push_check(repo, dict(agent, **env))[0] == "OK", "push-check: in the shell a session starts, OK"))
        cases.append((push_check(tmp, dict(agent, **env))[0] == "OK", "push-check: and in a shell opened above the clone"))
        (repo / ".git" / "regency-hooks" / "pre-push").unlink()
        cases.append((push_check(repo, dict(agent, **env))[0] == "WARN", "push-check: named, but its file is gone, WARN"))
        os.environ.update({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "a.b", "GIT_CONFIG_VALUE_0": "c", "GIT_CONFIG_PARAMETERS": "'x.y'='z'"})
        level, _, why = push_check(repo, agent)
        cases.append((level == "WARN" and "kept out" in why, f"push-check: another tool holds both variables, WARN ({why})"))
    finally:
        for k in [k for k in os.environ if k.startswith("GIT_CONFIG")]:
            del os.environ[k]
        os.environ.update(kept)
    return cases


def identity_cases(tmp):
    """Whom a commit made here would name, on a real repository whose only configuration is its own."""
    repo = tmp / "authored"
    repo.mkdir()
    kept = {k: v for k, v in os.environ.items() if k.startswith("GIT_")}
    for k in kept:
        del os.environ[k]
    os.environ.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})

    def as_(name, email, commits=0):
        for k, v in (("user.name", name), ("user.email", email), ("user.useConfigOnly", "true")):
            subprocess.run(["git", "-C", str(repo), "config", k, v], check=True, capture_output=True)
        for _ in range(commits):
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "--allow-empty", "--no-gpg-sign", "-m", "c"], check=True,
                           capture_output=True)
        return identity(repo)

    try:
        cases = [(identity(repo)[0] == "SKIP", "identity: outside a repository, SKIP")]
        subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.useConfigOnly", "true"], check=True, capture_output=True)
        level, _, why = identity(repo)
        cases.append((level == "WARN" and "no identity" in why and "ask the Regent" in why, f"identity: nobody, and no history, WARN ({why})"))
        as_("Claude", "noreply@anthropic.com", 3)
        as_("dependabot[bot]", "bot@example.invalid", 3)
        as_("Guest", "guest@example.invalid", 1)
        level, _, why = as_("Rita", "rita@example.invalid", 2)
        cases.append((level == "OK" and "Rita" in why, f"identity: the Regent's, OK ({why})"))
        level, _, why = as_("Claude", "noreply@anthropic.com")
        cases.append((level == "WARN" and "gives Rita <rita@example.invalid> (and 1 other(s)" in why,
                      f"identity: only Claude's, WARN with the history's most frequent person, no bot ({why})"))
        got = git_out(repo, "config", "user.name")
        cases.append((got == "Claude", "identity: it sets nothing"))
    finally:
        for k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"):
            os.environ.pop(k, None)
        os.environ.update(kept)
    return cases


def prepared_cases(tmp):
    """The rows a cloud or scheduled run opens with: the interpreter, the branch and the guards."""
    doctor = (HERE / "doctor.py").read_text(encoding="utf-8")
    cases = [(interpreter((3, 15))[0] == "OK" and interpreter(FLOOR)[0] == "OK", "python: at or above the floor, OK"),
             (interpreter((3, 13), "/uv")[0] == "WARN" and "uv python install 3.14" in interpreter((3, 13), "/uv")[2],
              "python: below it, WARN with the command"),
             ("ask the Regent" in interpreter((3, 9), "")[2], "python: below it and no uv, ask"),
             (f"sys.version_info < ({FLOOR[0]}, {FLOOR[1]})" in doctor, "python: the floor is doctor's")]
    up, down = tmp / "upstream", tmp / "downstream"

    def run(*args):
        subprocess.run(["git", *map(str, args)], check=True, capture_output=True)

    def commit(where):
        run("-C", where, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "--allow-empty",
            "--no-gpg-sign", "-m", "c")

    kept = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("GIT_")}
    try:
        cases.append((branch(tmp)[0] == "SKIP" and branch(tmp, "cloud")[0] == "FAIL", "branch: no repository, SKIP; FAIL when one is named"))
        run("init", "-q", "-b", "cloud", up)
        commit(up)
        run("clone", "-q", up, down)
        cases.append((branch(down) == ("OK", "branch", "cloud") and branch(down, "cloud")[0] == "OK", "branch: the named one, OK"))
        level, _, why = branch(down, "other")
        cases.append((level == "FAIL" and "names other, and cloud" in why, f"branch: another one, FAIL ({why})"))
        commit(up)
        run("-C", down, "fetch", "-q")
        level, _, why = branch(down, "cloud")
        cases.append((level == "WARN" and "lacks 1 commit" in why, f"branch: behind what was fetched, WARN ({why})"))
        run("-C", down, "checkout", "-q", "--detach")
        cases.append((branch(down)[0] == "WARN" and branch(down, "cloud")[0] == "FAIL", "branch: detached, WARN; FAIL when one is named"))
    finally:
        os.environ.update(kept)
    import migrate  # noqa: E402
    agent, base, here = {"CLAUDECODE": "1"}, tmp / "beats", migrate.installed()
    (base / "heartbeats").mkdir(parents=True)
    cases.append((guards({}, [base], [])[0] == "SKIP", "guards: a terminal that is no agent's, SKIP"))
    cases.append((guards(agent, [base, tmp / "nowhere"], [])[0] == "WARN", "guards: no heartbeat, WARN"))
    beat = base / "heartbeats" / "guard-push.py.PreToolUse"
    beat.write_text("x\n", encoding="utf-8")
    at = beat.stat().st_mtime
    cases.append((guards(agent, [base], [{"version": here}], at + 60)[0] == "OK", "guards: a fresh heartbeat, OK"))
    cases.append((guards(agent, [base], [], at + BEAT_AGE + 1)[0] == "WARN", "guards: an old session's heartbeat, WARN"))
    level, _, why = guards(agent, [base], [{"version": here}, {"version": "0.1"}], at)
    cases.append((level == "WARN" and f"copy is 0.1 while this folder is {here}" in why, f"guards: another version installed, WARN ({why})"))
    return cases


def tree_cases(tmp):
    """qa-shell: what a QA's shell left behind, against the tree the gate passed, on a real repository."""
    repo = tmp / "treed"
    (repo / "src").mkdir(parents=True)

    def git(*args):
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                              check=True, capture_output=True, text=True).stdout

    cases = [(captured(cmd_tree, tmp / "nowhere")[0] == 2, "tree: outside a repository, exit 2")]
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    (repo / "src" / "a.txt").write_text("a\n", encoding="utf-8")
    (repo / "src" / "ação b.txt").write_text("b\n", encoding="utf-8")
    (repo / ".gitignore").write_text("out/\n", encoding="utf-8")
    cases.append((captured(cmd_tree, repo)[1].startswith("tree: unborn:"), "tree: a repository with no commit has a print"))
    git("add", "-A")
    git("commit", "-qm", "one")
    (repo / "src" / "a.txt").write_text("a, as DV left it\n", encoding="utf-8")  # the increment, not committed
    (repo / "new.txt").write_text("new\n", encoding="utf-8")
    log, before = repo / "GT-01.log", git("status", "--porcelain")
    log.write_text(f"gate log\n\n{TREE_LINE}{tree_print(repo)}\ngate: green (1/1 pass)\n", encoding="utf-8")
    cases.append((git("status", "--porcelain") == before + "?? GT-01.log\n"
                  or sorted(git("status", "--porcelain").splitlines()) == sorted([*before.splitlines(), "?? GT-01.log"]),
                  "tree: taking a print leaves the index and the files as they were"))
    (repo / "out").mkdir()
    (repo / "out" / "built").write_text("x", encoding="utf-8")
    cases.append((captured(cmd_tree, repo, str(log))[0] == 0, "tree: nothing changed but an ignored file and the log itself, exit 0"))
    (repo / "src" / "ação b.txt").write_text("QA wrote here\n", encoding="utf-8")
    (repo / "new.txt").unlink()
    (repo / "probe.txt").write_text("left behind\n", encoding="utf-8")
    code, text = captured(cmd_tree, repo, str(log))
    cases.append((code == 1 and all(row in text for row in ("M  src/ação b.txt", "D  new.txt", "A  probe.txt")) and "a.txt" not in text
                  and "GT-01.log" not in text and "HEAD" not in text, f"tree: an edit, a removal and a new file are named, DV's own change is not ({text!r})"))
    (repo / "src" / "ação b.txt").write_text("b\n", encoding="utf-8")
    (repo / "new.txt").write_text("new\n", encoding="utf-8")
    (repo / "probe.txt").unlink()
    cases.append((captured(cmd_tree, repo, str(log))[0] == 0, "tree: put back, it is the same again"))
    git("commit", "-qam", "two")
    code, text = captured(cmd_tree, repo, str(log))
    cases.append((code == 1 and "HEAD" in text, "tree: a commit made after the gate is named"))
    cases.append((captured(cmd_tree, repo, None, tree_print(repo))[0] == 0, "tree: --against a print, for a gate run by hand"))
    gone = f"{'0' * 40}:{'1' * 40}"
    cases.append((captured(cmd_tree, repo, None, gone)[0] == 2 and captured(cmd_tree, repo, None, "x")[0] == 2
                  and captured(cmd_tree, repo, str(repo / "none.log"))[0] == 2, "tree: a print git does not hold, no print, no log: exit 2, never 'the same'"))
    return cases


def scaffold_cases(tmp):
    """AC 9: scaffold-makefile prints, writes only when no Makefile exists, never overwrites."""
    s = tmp / "scaffold"
    s.mkdir()
    subprocess.run(["git", "init", "-q", str(s)], capture_output=True)
    (s / "tool.py").write_text("print(1)\n", encoding="utf-8")
    (s / "tests").mkdir()
    code, text = captured(cmd_scaffold_makefile, s, False)
    cases = [(code == 0 and "\ngate: test\n" in text and "\ttest" not in text and "\t$(PYTHON) -m pytest" in text
              and ".PHONY: gate test" in text and not makefile(s), "AC9 scaffold-makefile prints a Makefile with a gate target; writes nothing")]
    code, _ = captured(cmd_scaffold_makefile, s, True)
    written = (s / "Makefile").read_bytes() if (s / "Makefile").is_file() else b""
    cases.append((code == 0 and b"gate: test" in written and ratification(s)[0] == "unratified",
                  "AC9 --write with no Makefile writes one (exit 0), unratified"))
    (s / "Makefile").write_bytes(b"keep: ;\n")
    code, _ = captured(cmd_scaffold_makefile, s, True)
    cases.append((code == 1 and (s / "Makefile").read_bytes() == b"keep: ;\n", "AC9 --write with a Makefile present exits 1, byte for byte"))
    (s / "Makefile").rename(s / "GNUmakefile")
    cases.append((captured(cmd_scaffold_makefile, s, True)[0] == 1 and not (s / "Makefile").exists(),
                  "a GNUmakefile counts as the Makefile: never written beside it"))
    return cases


# ---------- entry ----------------------------------------------------------------------------

def main(argv):
    if "--selftest" in argv:
        return selftest()
    if not argv or argv[0] in ("-h", "--help") or argv[0] not in ("check", "gate", "scaffold", "line", "ratify",
                                                                  "scaffold-makefile", "tree"):
        print(__doc__)
        return 0 if argv and argv[0] in ("-h", "--help") else 2
    cmd, rest = argv[0], argv[1:]
    opts, flags, i = {}, set(), 0
    while i < len(rest):
        a = rest[i]
        if a in ("--repo", "--unit", "--task", "--log", "--timeout", "--runner", "--against", "--branch") and i + 1 < len(rest):
            opts[a[2:]] = rest[i + 1]
            i += 2
        else:
            flags.add(a)
            i += 1
    repo = Path(opts["repo"]).resolve() if opts.get("repo") else wire.repo_root(Path(os.getcwd()))
    if cmd == "check":
        return cmd_check(repo, opts.get("unit"), "--json" in flags, opts.get("branch"))
    if cmd == "gate":
        return cmd_gate(repo, opts.get("task", GATE_TASK), opts.get("log"), int(opts.get("timeout", "1800")),
                        opts.get("runner"))
    if cmd == "tree":
        return cmd_tree(repo, opts.get("log"), opts.get("against"))
    if cmd == "scaffold":
        return cmd_scaffold(repo, "--write" in flags)
    if cmd == "ratify":
        return cmd_ratify(repo, "--yes" in flags)
    if cmd == "scaffold-makefile":
        return cmd_scaffold_makefile(repo, "--write" in flags)
    print(station_line(repo))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
