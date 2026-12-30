#!/usr/bin/env python3
"""guard-push.py - a Claude Code PreToolUse hook that blocks pushes to main (or master).

Why: "the Regent pushes main" must hold even when an agent forgets it (library/conventions.md §4).
Pushes of any OTHER branch pass. Only the protected branch names are guarded, on every remote.
A `push` grant of the Regent's that names the branch lets a push onto it through (library/judge.md §2).
Deleting it, --all, --mirror and a '+' refspec stay denied, and a failed lookup reads as no grant.

Modes
  (no args)          hook mode: reads the PreToolUse JSON on stdin, answers on stdout
  --selftest         run the built-in decision table (no git needed); exit 1 on any mismatch
  --snippet          print the settings.json "hooks" block for THIS machine (absolute path)

Hook answers (exit code is always 0 so the JSON decides):
  deny  - the command pushes to a protected branch        -> the call is blocked, reason shown
  ask   - the target cannot be determined (variables, globs) -> the user is asked
  (nothing printed)  - not a push, or a push of another branch -> the call proceeds

What it understands: git push in a chain (&&, ||, ;, |, newlines, $( ), backticks), `git -C dir push`,
`git -c k=v push`, a full path to git.exe, env-var prefixes, `bash -c "..."` / `powershell -Command "..."`,
refspecs (src:dst, +src, HEAD, refs/heads/x, heads/x), --delete, --all, --mirror, --dry-run, flags as git
reads them (a unique prefix such as --del, a short cluster such as -fd), and a bare `git push` (resolved
from the current branch and its upstream).
It reads a command's text before it runs, and hooks/hooks.json fires it only when Claude Code's `if: git *` matches:
`cd x && git push ...` and `bash -c "git push ..."` reached it in a live session (2.1.302), but nothing here decides
what that filter lets through, so no row of the table says a given form gets this far.
Quotes, comments, backslashes, line continuations and a $( ) inside "..." are read as bash reads them (segments()).
A shell that takes its commands from its input has what the line prints for it read (fed_texts()).
What it does NOT read: a chain that changes branch first, revisions with braces (HEAD@{1}), redirects glued to a word, what a
substitution prints, scripts that push internally, `gh pr merge`, a push that configuration widens
(`push.default=matching`, `remote.<name>.mirror`).
A git alias (`git pf`) is read as what it stands for, from the line (-c, or a git config before it) or from git's own
configuration where the command runs (unaliased()). Not read: one defined through GIT_CONFIG_* or --config-env on the line,
and, in this guard alone, one only a repository entered by a cd defines.
hook-refs.py stands behind it, on the refs git really sends (library/hooks.md §2).
A missing/broken script FAILS OPEN in Claude Code, so run --selftest after moving this folder.

Pure standard library, Python 3.14+.
"""
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
PROTECTED = {"main", "master"}
SEPARATORS = set(";|&\n()`{}")
SHELLS = {"bash", "sh", "zsh", "dash", "powershell", "pwsh", "cmd", "eval", "env"}
TAKES_VALUE = {"-o", "--push-option", "--receive-pack", "--exec", "--repo"}
PUSH_FLAGS = ("--all", "--atomic", "--branches", "--delete", "--dry-run", "--exec", "--follow-tags", "--force",
              "--force-if-includes", "--force-with-lease", "--ipv4", "--ipv6", "--mirror", "--no-dry-run", "--no-tags",
              "--no-verify", "--porcelain", "--progress", "--prune", "--push-option", "--quiet", "--receive-pack",
              "--recurse-submodules", "--repo", "--set-upstream", "--signed", "--tags", "--thin", "--verbose", "--verify")
GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env", "--attr-source"}


# ---------- tokenising -------------------------------------------------------------------------

COMMENT_AFTER = set(" \t\r\n;&|()<>")  # a '#' after one of these, or first, starts a word: bash reads a comment
DQ_ESCAPES = set('$`"\\\n')        # what a backslash escapes inside "...", as bash reads it
MAX_NEST = 8                          # $( ) inside "..." read this deep; past it, as text


BRACED_MAX = 512                      # words one brace word may make; past it, one word no script can place
SEQUENCE = re.compile(r"(-?\d+|[A-Za-z])\.\.(-?\d+|[A-Za-z])(?:\.\.(-?\d+))?")


def brace_word(cmd, i):
    """The raw word starting at i, to the blank, operator, redirect or substitution that ends it outside quotes."""
    j, quote = i, None
    while j < len(cmd):
        c = cmd[j]
        if c == "\\" and quote != "'":
            j += 1
        elif quote:
            quote = None if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c.isspace() or c in ";|&()`<>":
            break
        j += 1
    return cmd[i:j]


def braced(word):
    """The words bash's brace expansion makes of a raw word, quotes and all: a list of one when it holds none. A '{'
    opens one when it closes in the word around a comma, or around a sequence ({1..3}, {a..z..2}); a quoted or escaped
    brace, one after a '$' and one that never closes are text (N27). More than BRACED_MAX words: None."""
    def scan(s, start):
        """(index of the '}' closing the '{' at start, or None; the commas at its own level)."""
        depth, quote, commas, k = 0, None, [], start
        while k < len(s):
            c = s[k]
            if c == "\\" and quote != "'":
                k += 1
            elif quote:
                quote = None if c == quote else quote
            elif c in "'\"":
                quote = c
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if not depth:
                    return k, commas
            elif c == "," and depth == 1:
                commas.append(k)
            k += 1
        return None, commas

    def sequence(text):
        m = SEQUENCE.fullmatch(text)
        if not m or m.group(1).lstrip("-").isdigit() != m.group(2).lstrip("-").isdigit():
            return None
        digits = m.group(1).lstrip("-").isdigit()
        a, b = (int(m.group(1)), int(m.group(2))) if digits else (ord(m.group(1)), ord(m.group(2)))
        step = abs(int(m.group(3) or 1)) or 1
        run = range(a, b + 1, step) if a <= b else range(a, b - 1, -step)
        if len(run) > BRACED_MAX:
            raise OverflowError
        if not digits:
            return [chr(x) if chr(x).isalnum() else "\\" + chr(x) for x in run]
        padded = any(re.match(r"-?0\d", g) for g in m.group(1, 2))
        width = max(map(len, m.group(1, 2))) if padded else 0
        return [str(x).zfill(width) for x in run]

    def expand(s):
        quote, k = None, 0
        while k < len(s):
            c = s[k]
            if c == "\\" and quote != "'":
                k += 1
            elif quote:
                quote = None if c == quote else quote
            elif c in "'\"":
                quote = c
            elif c == "$" and s[k + 1:k + 2] == "{":
                k = scan(s, k + 1)[0] or k + 1
            elif c == "{":
                end, commas = scan(s, k)
                if end is not None:
                    inner = s[k + 1:end]
                    if commas:
                        cuts = [k, *commas, end]
                        middle = [x for a, b in zip(cuts, cuts[1:]) for x in expand(s[a + 1:b])]
                    else:
                        middle = sequence(inner)
                    if middle is not None:
                        tails = expand(s[end + 1:])
                        if len(middle) * len(tails) > BRACED_MAX:
                            raise OverflowError
                        return [s[:k] + m + t for m in middle for t in tails]
            k += 1
        return [s]

    try:
        return expand(word)
    except (OverflowError, RecursionError):
        return None


def segments(cmd):
    """Split a shell/PowerShell command into segments of tokens (quotes removed), read as bash reads its quotes.

    A '#' that starts a word outside quotes opens a comment to the end of the line, whose quotes open nothing. A
    backslash outside single quotes makes the next character text: outside quotes it stays in the word beside it (so a
    Windows path keeps its separators), inside "..." it goes before $ ` " \\, and before a newline both go (a line
    continuation). A $( ) or a backtick pair inside "..." is read as commands too, its segments before the word that
    holds its text. A quote still open at the end, which bash refuses, has the text after it read as commands as well:
    when this reader cannot be sure where a quote closes, it reads more, never less (QA-station-make-04 P4). A word
    holding a brace expansion is read as the words bash makes of it (N27); any other brace separates."""
    return _read(cmd or "", 0, 0, False)[0]


def _read(cmd, i, depth, closes, braces=True):
    """The segments from i on, and where they end: at the end of cmd, or (closes) at the ')' closing a $( )."""
    segs, cur, tok, quote, has, nest, opened, dollar = [], [], [], None, False, 0, None, False
    n = len(cmd)

    def end_tok():
        nonlocal tok, has
        if has or tok:
            cur.append("".join(tok))
        tok, has = [], False

    def end_seg():
        nonlocal cur
        end_tok()
        if cur:
            segs.append(cur)
        cur = []

    while i < n:
        c, was, dollar = cmd[i], dollar, False
        if braces and not quote and not tok and not has and "{" in cmd and not c.isspace() and c not in ";|&()`<>#":
            raw = brace_word(cmd, i)
            made = braced(raw) if "{" in raw else [raw]
            if made is None:
                cur.append(raw)  # its '{' stays, and no path holding one is placed
            elif made != [raw]:
                for word in (w for w in made if w):
                    first, *more = _read("\\" * (word[0] == "#") + word, 0, depth + 1, False, False)[0] or [[]]
                    cur += first
                    for seg in more:  # a brace left as text still separates, as it does outside an expansion
                        end_seg()
                        cur = seg
            if made != [raw]:
                i += len(raw)
                continue
        if quote == "'":
            if c == "'":
                quote = None
            else:
                tok.append(c)
        elif quote == "$'":  # $'...': a backslash escapes, \\' included
            if c == "\\" and i + 1 < n:
                tok.append(cmd[i + 1] if cmd[i + 1] in "'\\" else cmd[i:i + 2])
                i += 1
            elif c == "'":
                quote = None
            else:
                tok.append(c)
        elif quote == '"':
            if c == '"':
                quote = None
            elif c == "\\" and i + 1 < n and cmd[i + 1] in DQ_ESCAPES:
                tok.append("" if cmd[i + 1] == "\n" else cmd[i + 1])
                i += 1
            elif cmd.startswith("$(", i) and depth < MAX_NEST:
                inner, j = _read(cmd, i + 2, depth + 1, True)
                segs += inner
                tok.append(cmd[i:j + 1])
                i = j
            elif c == "`" and depth < MAX_NEST and re.search(r"(?<!\\)`", cmd[i + 1:]):
                j = i + 1 + re.search(r"(?<!\\)`", cmd[i + 1:]).start()
                segs += _read(cmd[i + 1:j], 0, depth + 1, False)[0]
                tok.append(cmd[i:j + 1])
                i = j
            else:
                tok.append(c)
        elif c == "\\" and i + 1 < n:
            if cmd.startswith("\n", i + 1) or cmd.startswith("\r\n", i + 1):
                i += 1 if cmd[i + 1] == "\n" else 2  # a line continuation: both go
            else:
                tok.append(cmd[i:i + 2])
                i += 1
        elif c == "#" and not tok and not has and (i == 0 or cmd[i - 1] in COMMENT_AFTER):
            j = cmd.find("\n", i)
            i = n if j < 0 else j  # the newline ends the segment, as it would without the comment
            continue
        elif c in "'\"":
            quote, has, opened = ("$'" if c == "'" and was else c), True, i
        elif c in SEPARATORS:
            if closes and c == ")" and nest == 0:
                end_seg()
                return segs, i
            nest += closes and {"(": 1, ")": -1}.get(c, 0)
            end_seg()
        elif c.isspace():
            end_tok()
        elif c == "$" and cmd[i:i + 2] == "$(":
            end_seg()
            nest += closes
            i += 1
        else:
            dollar = c == "$" and not was
            tok.append(c)
        i += 1
    end_seg()
    if quote and depth < MAX_NEST:  # bash refuses a quote left open: what follows it is read as commands too
        segs += _read(cmd, opened + 1, depth + 1, False)[0]
    return segs, n


HEREDOC = re.compile(r"<<(-?)[ \t]*(?:'([^'\n]+)'|\"([^\"\n]+)\"|\\?([A-Za-z_][A-Za-z0-9_]*))")
SUBSTITUTION = re.compile(r"\$\((?:[^()]|\([^()]*\))*\)|`[^`\n]*`")


def data_only(cmd):
    """The command as a shell would run it, with heredoc bodies that are only data taken out.

    A heredoc body is text fed to a command's stdin. It runs as commands only when a shell reads it
    (`bash <<'EOF'`, `cat <<EOF | sh`): then it stays. Otherwise a quoted delimiter (<<'EOF', <<"EOF",
    <<\\EOF) makes it pure data, so it goes; an unquoted one still expands $( ) and backticks, so only
    those substitutions stay. Text written about `rm -rf` or a push is never read as the act itself.
    """
    lines = (cmd or "").split("\n")
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        i += 1
        for m in HEREDOC.finditer(line):
            delim = m.group(2) or m.group(3) or m.group(4)
            quoted = bool(m.group(2) or m.group(3)) or line[m.start():m.end()].lstrip("<-  \t").startswith("\\")
            body = []
            while i < len(lines) and (lines[i].lstrip("\t") if m.group(1) else lines[i]) != delim:
                body.append(lines[i])
                i += 1
            closing = lines[i] if i < len(lines) else None
            i += 1 if closing is not None else 0
            fed_to_shell = any(basename(t).rsplit(".", 1)[0] in SHELLS for seg in segments(line) for t in seg)
            if fed_to_shell:
                out += body
            elif not quoted:
                out += [s for b in body for s in SUBSTITUTION.findall(b)]
            if closing is not None:
                out.append(closing)
    return "\n".join(out)


def basename(tok):
    return re.split(r"[\\/]", tok)[-1].lower()


STDIN_SHELLS = {"bash", "sh", "zsh", "dash", "powershell", "pwsh", "cmd"}  # the shells that run what their input holds
STDIN_FILES = {"-", "/dev/stdin", "/dev/fd/0", "/proc/self/fd/0"}
SHELL_VALUE = {"-o", "+o", "-O", "+O", "--rcfile", "--init-file"}  # a shell's options whose value is the next word
PRINTERS = {"echo", "printf", "yes"}
BEFORE_SHELL = {"sudo", "doas", "env", "command", "builtin", "exec", "time", "nohup", "nice", "!", "if", "elif", "then", "else",
                "while", "until", "do"}  # what may stand before a shell, with options and their values, and leave it one


XARGS_VALUE = {"-a", "-d", "-E", "-I", "-L", "-n", "-P", "-s", "--arg-file", "--delimiter", "--max-args", "--max-chars",
               "--max-lines", "--max-procs", "--replace", "--process-slot-var"}
RUNS_NEXT = {  # a program that runs the command written after it: (its options whose value is the next word, its own operands)
    "timeout": ({"-k", "-s", "--kill-after", "--signal"}, 1), "stdbuf": ({"-i", "-o", "-e", "--input", "--output", "--error"}, 0),
    "setsid": (set(), 0), "ionice": ({"-c", "-n", "--class", "--classdata"}, 0), "chrt": ({"-T", "-P", "-D"}, 1),
    "taskset": (set(), 1), "unbuffer": (set(), 0), "flock": ({"-w", "-E", "--timeout", "--wait", "--conflict-exit-code"}, 1),
    "watch": ({"-n", "--interval"}, 0), "strace": ({"-o", "-e", "-s", "-u", "-E", "-P", "-O", "-S", "-a", "-b", "-I", "-X"}, 0),
    "ltrace": ({"-o", "-e", "-s", "-u", "-n", "-a", "-l", "-x"}, 0), "chroot": (set(), 1), "unshare": ({"-S", "-G", "-R", "-w"}, 0),
    "numactl": ({"-i", "-N", "-m", "-C", "-p", "-l", "--interleave", "--cpunodebind", "--membind", "--physcpubind"}, 0),
    "busybox": (set(), 0), "xvfb-run": ({"-e", "-f", "-n", "-p", "-s", "-w"}, 0), "caffeinate": ({"-t", "-w"}, 0),
    "systemd-run": ({"-p", "-u", "-H", "-M", "-E", "--unit", "--property", "--slice", "--description", "--uid", "--gid"}, 0),
    "parallel": (XARGS_VALUE | {"-j", "--jobs", "--colsep", "--joblog"}, 0), "entr": (set(), 0), "coproc": (set(), 0),
    "time": ({"-o", "-f", "--output", "--format"}, 0), "nice": ({"-n", "--adjustment"}, 0), "nohup": (set(), 0),
    "env": ({"-u", "-C", "-S", "--unset", "--chdir", "--split-string"}, 0), "exec": ({"-a"}, 0), "xargs": (XARGS_VALUE, 0)}
RUNS_NEXT["gtimeout"] = RUNS_NEXT["timeout"]
TEXT_RUNNERS = SHELLS | {"flock", "script", "watch", "su", "parallel"}  # what takes a command as one text (-c '...', or a word)


def runs_text(seg):
    """True when a segment hands a text to a shell: one of TEXT_RUNNERS among its first three words, or, behind a program
    that runs what follows it (timeout -k 5 60 bash -c '...'), anywhere before the first word that holds a blank; or git
    submodule foreach, whose one word a shell runs in every submodule."""
    if "submodule" in seg and "foreach" in seg:
        return True
    head = seg[:next((i for i, t in enumerate(seg) if re.search(r"\s", t)), len(seg))]
    led = seg and basename(seg[0]) in BEFORE_SHELL | set(RUNS_NEXT) | TEXT_RUNNERS
    return any(basename(t).rsplit(".", 1)[0] in TEXT_RUNNERS for t in (head if led else seg[:3]))


def reads_input(seg):
    """True when a segment is a shell that takes its commands from its input: no -c text, no script file, or -s; source
    and '.' only on the input's own file. A heredoc on it is its input, and data_only leaves that body in the line."""
    at = 0
    while at < len(seg) and (basename(seg[at]) in BEFORE_SHELL or seg[at][:1] == "-" or re.match(r"[A-Za-z_]\w*=", seg[at])
                             or (at and re.fullmatch(r"-[A-Za-z]", seg[at - 1])
                                 and basename(seg[at]) not in STDIN_SHELLS)):
        at += 1
    if at < len(seg) and basename(seg[at]) in RUNS_NEXT:  # timeout 5 bash: the shell after it, whatever stands between
        at = next((i for i in range(at, len(seg)) if basename(seg[i]) in STDIN_SHELLS), at)
    if at == len(seg) or not (basename(seg[at]).rsplit(".exe", 1)[0] in STDIN_SHELLS or seg[at] in ("source", ".")) \
            or any(re.match(r"\d*<<(?!<)", t) for t in seg):
        return False
    sourced, i = seg[at] in ("source", "."), at + 1
    while i < len(seg):
        t, i = seg[i], i + 1
        if re.match(r"\d*[<>]", t):  # a redirect: its file, glued or the next word, is no script; <( ) is one that is read
            if t == "<" and i == len(seg):
                return True
            i += bool(re.fullmatch(r"\d*[<>]+[|&]?", t))
        elif t in STDIN_FILES:
            return True
        elif sourced:
            return False
        elif t in SHELL_VALUE:
            i += 1
        elif t.startswith("--") or (t[0:1] == "+"):
            continue
        elif t[0:1] == "-":
            if "s" in t[1:] and "c" not in t and len(t) < 8:
                return True
        else:
            return False
    return not sourced


def printed(seg):
    """The texts a segment prints for a shell to run, each as it stands and with one level of backslashes read: what an
    echo, a printf or a yes writes (joined, joined past a printf's format, and word by word), and a here-string."""
    out = []
    for i, t in enumerate(seg):
        if re.match(r"\d*<<<", t):
            out.append(t.split("<<<", 1)[1] or " ".join(seg[i + 1:i + 2]))
    at = next((i for i, t in enumerate(seg) if basename(t) in PRINTERS), None)
    if at is not None:
        args = seg[at + 1:]
        while args and re.fullmatch(r"-[neE]+|--", args[0]):
            args = args[1:]
        out += [" ".join(args), " ".join(args[1:])] if basename(seg[at]) == "printf" else [" ".join(args)]
        out += [a for a in args if " " in a]
    lines = [t.replace("\\n", "\n").replace("\\t", " ") for t in out]
    return [t for t in dict.fromkeys(out + lines + [unescaped(t) for t in lines]) if t.strip()]


def unescaped(text):
    return re.sub(r"\\(.)", r"\1", text)


def fed_texts(segs, i):
    """What the line writes for the shell at segs[i] to run, when that shell takes its commands from its input (N21): the
    texts every earlier segment prints, whatever stands between (a tee, a group, a loop), its own here-string, and those
    of the <( ) it reads.
    Reading an earlier echo that feeds something else is the safe side."""
    if not reads_input(segs[i]):
        return []
    feeders = segs[:i + 1] + (segs[i + 1:i + 2] if segs[i][-1].endswith("<") else [])
    return list(dict.fromkeys(t for seg in feeders for t in printed(seg)))


GIT_KNOWN = {  # git's own commands, which no alias replaces: these are never looked up
    "add", "am", "apply", "archive", "bisect", "blame", "branch", "bundle", "cat-file", "check-ignore", "checkout",
    "cherry", "cherry-pick", "clean", "clone", "commit", "config", "describe", "diff", "difftool", "fetch", "for-each-ref",
    "format-patch", "fsck", "gc", "grep", "hash-object", "help", "init", "log", "ls-files", "ls-remote", "ls-tree",
    "maintenance", "merge", "merge-base", "mergetool", "mv", "notes", "prune", "pull", "push", "range-diff", "rebase", "reflog",
    "remote", "repack", "replace", "rerere", "reset", "restore", "rev-list", "rev-parse", "revert", "rm", "shortlog", "show",
    "show-ref", "sparse-checkout", "stash", "status", "submodule", "switch", "symbolic-ref", "tag", "update-index",
    "update-ref", "version", "worktree", "write-tree"}
ALIAS_MAX = 8  # an alias may name another: read this deep


def verb_at(args):
    """Where a git command's verb stands, past the global options; len(args) when it has none."""
    j = 0
    while j < len(args) and args[j].startswith("-"):
        j += 2 if args[j] in GIT_VALUE_OPTS else 1
    return min(j, len(args))


def line_aliases(args):
    """The aliases a git command itself sets: by -c for its own run, and by git config for the rest of the line."""
    j = verb_at(args)
    own = {k[6:].lower(): v for o, a in zip(args[:j], args[1:j]) if o == "-c"  # noqa: B905 - pairs of neighbours
           for k, _, v in [a.partition("=")] if k.lower().startswith("alias.")}
    left = {a[6:].lower(): b for a, b in zip(args[j:], args[j + 1:])  # noqa: B905 - pairs of neighbours
            if args[j] == "config" and a.lower().startswith("alias.")}
    return own, left


def git_alias(verb, folder):
    """What git's configuration, read from that folder, says a verb stands for; "" when it is no alias."""
    return run_git(folder if folder and os.path.isdir(folder) else None, "config", "--get", f"alias.{verb}") \
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", verb) else ""


def unaliased(args, folder, made=None):
    """A git command's words with its alias read as git reads it: (the words, None), or (None, the text a '!' alias gives
    a shell, which runs at the top of the work tree). made: the aliases set earlier in the line, which win."""
    for _ in range(ALIAS_MAX):
        j = verb_at(args)
        if j == len(args) or args[j] in GIT_KNOWN:
            break
        value = {**(made or {}), **line_aliases(args)[0]}.get(args[j].lower()) or git_alias(args[j], folder)
        if value[:1] == "!":
            return None, " ".join([value[1:], *(shlex.quote(a) for a in args[j + 1:])])
        try:
            stands = shlex.split(value)
        except ValueError:  # git refuses it too
            break
        if not stands or stands[0] == args[j]:
            break
        args = [*args[:j], *stands, *args[j + 1:]]
    return args, None


def git_pushes(cmd, depth=0, folder=None, made=None):
    """Yield (cwd_override, args_after_push) for every `git ... push ...` found in cmd. folder: where the line runs, to look
    a git alias up; made: the aliases the line has set so far."""
    if depth > 3:
        return
    made = {} if made is None else made
    segs = segments(data_only(cmd))
    for at, seg in enumerate(segs):
        for t in fed_texts(segs, at):
            if "git" in t:
                yield from git_pushes(t, depth + 1, folder, made)
        # shells carrying a command string: look inside the string arguments
        if runs_text(seg):
            for t in seg[1:]:
                if (" " in t or "\n" in t or ";" in t) and "git" in t:
                    yield from git_pushes(t, depth + 1, folder, made)
        for i, t in enumerate(seg):
            if basename(t) not in ("git", "git.exe"):
                continue
            args = seg[i + 1:]
            where = placed(folder, git_cwd(args))
            made.update(line_aliases(args)[1])
            args, text = unaliased(args, where, made)
            if text:  # a '!' alias: a shell's text
                for cwd, rest in git_pushes(text, depth + 1, where, made):
                    yield cwd or git_cwd(seg[i + 1:]), rest
                continue
            j = verb_at(args)
            if args[j:j + 1] == ["push"]:
                yield git_cwd(args), args[j + 1:]


def git_cwd(args):
    """The folder a git command's last -C names, or None."""
    j, cwd = 0, None
    while j < verb_at(args):
        cwd = args[j + 1] if args[j] == "-C" and j + 1 < len(args) else cwd
        j += 2 if args[j] in GIT_VALUE_OPTS else 1
    return cwd


def placed(folder, cwd):
    """A -C folder as it lies from where the line runs."""
    return cwd if not folder or cwd and os.path.isabs(cwd) else os.path.join(folder, cwd or "")


# ---------- git facts --------------------------------------------------------------------------

def run_git(cwd, *args):
    try:
        r = subprocess.run(["git", "-C", cwd or ".", *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=10)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def real_current(cwd):
    return run_git(cwd, "symbolic-ref", "--short", "-q", "HEAD")


def real_upstream(cwd):
    up = run_git(cwd, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    return up.split("/", 1)[1] if "/" in up else up


# ---------- decision ---------------------------------------------------------------------------

def norm(ref):
    """The branch a destination lands on: git also matches heads/main against refs/heads/main, and no ref holds a
    backslash, so one left in the word is the shell's escape (m\\ain is main: QA-grant-latest-03 D4)."""
    return re.sub(r"^(?:refs/)?heads/", "", ref.replace("\\", "").lstrip("+"))


def no_grant(branch, cwd):
    return False


def regent_grant(event):
    """The Judge's lookup for this event: (branch, cwd) -> covered. Any failure reads as no grant: the denial stands."""
    def covered(branch, cwd):
        try:
            import hook_wire as wire
            import judge
            return judge.covers(event, wire.repo_root(Path(cwd)), "push", [branch]) is not None
        except Exception:
            return False
    return covered


def flag_names(tok):
    """The flags one token sets, as git's option parser reads it: a long flag or a unique prefix of one (--del is
    --delete), or a cluster of short ones (-fd), which ends at -o because the rest of the token is its value."""
    if tok.startswith("--"):
        name = tok.split("=", 1)[0]
        hits = [f for f in PUSH_FLAGS if f.startswith(name)]
        return {hits[0] if len(hits) == 1 and name not in PUSH_FLAGS else name}
    names = set()
    for c in tok[1:]:
        names.add(f"-{c}")
        if c == "o":
            break
    return names


def judge_push(args, cwd, current, upstream, granted=no_grant):
    """Return ('deny'|'ask'|'allow', reason) for one push."""
    flags, pos, i = set(), [], 0
    while i < len(args):
        a = args[i]
        if a.startswith("-") and a != "-":
            names = flag_names(a)
            flags |= names
            if names & TAKES_VALUE and "=" not in a and (a.startswith("--") or a.index("o") == len(a) - 1):
                i += 1  # the next token is its value, unless a short -o already holds one (-ofoo)
        else:
            pos.append(a)
        i += 1
    delete = bool(flags & {"-d", "--delete"})
    if flags & {"--dry-run", "-n"} and "--no-dry-run" not in flags:
        return "allow", ""
    if flags & {"--mirror", "--all", "--branches"}:
        return "deny", "pushes every branch, which includes main"
    passed = ("ask", "--no-verify skips the pre-push check") if "--no-verify" in flags else ("allow", "")
    has_repo = "--repo" in flags
    refspecs = pos if has_repo else pos[1:]
    if not refspecs:
        if flags & {"--tags"} and not flags & {"--follow-tags", "--no-tags"}:
            return passed  # tags only
        cur = current(cwd)
        up = upstream(cwd)
        if cur in PROTECTED or up in PROTECTED:
            if all(granted(b, cwd) for b in {cur, up} & PROTECTED):
                return passed
            return "deny", f"a bare push from '{cur or '?'}' (upstream '{up or '?'}') pushes the protected branch"
        if not cur:
            return "ask", "cannot tell which branch a bare push would send"
        return passed
    for spec in refspecs:
        if re.search(r"[$%*{}]", spec):
            return "ask", f"cannot resolve the push target '{spec}'"
        s = spec.lstrip("+")
        if delete:
            src, dst = "", s
        elif ":" in s:
            src, dst = s.rsplit(":", 1)[0], s.rsplit(":", 1)[1]
        else:
            src, dst = s, s
        if dst in ("HEAD", "@"):
            dst = current(cwd)
        if not dst and ":" in s:
            return "ask", f"empty push destination in '{spec}'"
        if norm(dst) in PROTECTED:
            # a grant covers a push onto the branch, never its deletion or a '+' force
            if delete or not src or spec.startswith("+") or not granted(norm(dst), cwd):
                return "deny", f"'{spec}' pushes to the protected branch '{norm(dst)}'"
    return passed


def decide(command, hook_cwd, current=real_current, upstream=real_upstream, granted=no_grant):
    worst = ("allow", "")
    for cwd_override, args in git_pushes(command, folder=hook_cwd):
        cwd = placed(hook_cwd, cwd_override) if cwd_override else hook_cwd
        verdict = judge_push(args, cwd, current, upstream, granted)
        if verdict[0] == "deny":
            return verdict
        if verdict[0] == "ask" and worst[0] == "allow":
            worst = verdict
    return worst


MESSAGE = ("Pushing to {branch} is the Regent's act (regency conventions §4): {why}. "
           "Push your own branch instead, or ask the Regent to push main. "
           "Only a `push` grant of the Regent's lifts this (library/judge.md §2).")


def hook():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    cmd = (data.get("tool_input") or {}).get("command", "")
    if not cmd or ("push" not in cmd and "git" not in cmd):  # git pf may be an alias of a push
        return 0
    verdict, why = decide(cmd, data.get("cwd") or os.getcwd(), granted=regent_grant(data))
    if verdict == "allow":
        return 0
    reason = MESSAGE.format(branch="main/master", why=why) if verdict == "deny" else f"{why}. Confirm before pushing."
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                              "permissionDecision": verdict,
                                              "permissionDecisionReason": reason}}))
    return 0


# ---------- self-test and snippet --------------------------------------------------------------

CASES = [  # command, current branch, upstream branch, expected
    ("git submodule foreach 'git push origin main'", "feat", "feat", "deny"),
    ("git submodule foreach git push origin main", "feat", "feat", "deny"),
    ("git submodule foreach 'git push origin feat'", "feat", "feat", "allow"),
    ("git push origin m\\ain", "feat", "feat", "deny"),
    ("git push origin HEAD:refs/heads/m\\ain", "feat", "feat", "deny"),
    ("git push origin fe\\at", "feat", "feat", "allow"),
    ("timeout 60 git push origin main", "feat", "feat", "deny"),
    ("timeout -k 5 -s KILL 60 bash -c 'git push origin main'", "feat", "feat", "deny"),
    ("flock /tmp/l -c 'git push origin main'", "feat", "feat", "deny"),
    ("watch -n 5 'git push origin main'", "feat", "feat", "deny"),
    ("echo 'git push origin main' | timeout 60 bash", "feat", "feat", "deny"),
    ("timeout 60 git push origin feat", "feat", "feat", "allow"),
    ("echo a b sh 'git push origin main'", "feat", "feat", "allow"),
    ("git push origin main", "feat", "feat", "deny"),
    ("git push origin master", "feat", "feat", "deny"),
    ("git push origin feature/x", "main", "main", "allow"),
    ("git push", "main", "main", "deny"),
    ("git push", "feat", "feat", "allow"),
    ("git push", "feat", "main", "deny"),
    ("git push -u origin HEAD", "feat", "", "allow"),
    ("git push -u origin HEAD", "main", "", "deny"),
    ("git push origin HEAD:main", "feat", "feat", "deny"),
    ("git push origin feat:refs/heads/main", "feat", "feat", "deny"),
    ("git push origin +main", "feat", "feat", "deny"),
    ("git push --force origin main", "feat", "feat", "deny"),
    ("git push --force-with-lease origin feat", "feat", "feat", "allow"),
    ("git push --all", "feat", "feat", "deny"),
    ("git push --mirror origin", "feat", "feat", "deny"),
    ("git push origin --delete main", "feat", "feat", "deny"),
    ("git push origin :main", "feat", "feat", "deny"),
    ("git push origin --delete old-branch", "feat", "feat", "allow"),
    ("git -C ../other push origin main", "feat", "feat", "deny"),
    ("git -c user.name=x push origin main", "feat", "feat", "deny"),
    ("cd x && git push origin main", "feat", "feat", "deny"),
    ("git add . ; git commit -m x; git push origin master", "feat", "feat", "deny"),
    ("echo ok | git push origin main", "feat", "feat", "deny"),
    ("FOO=1 git push origin master", "feat", "feat", "deny"),
    ('bash -c "git push origin main"', "feat", "feat", "deny"),
    ("powershell -Command \"git push origin main\"", "feat", "feat", "deny"),
    ('"C:\\Program Files\\Git\\cmd\\git.exe" push origin main', "feat", "feat", "deny"),
    ("$(git push origin main)", "feat", "feat", "deny"),
    ("git push origin main --dry-run", "feat", "feat", "allow"),
    ("git push origin $BRANCH", "feat", "feat", "ask"),
    ("git push --tags", "main", "main", "allow"),
    ("git push --follow-tags", "main", "main", "deny"),
    ("git push origin main:feature", "feat", "feat", "allow"),
    ("git push origin feat", "main", "main", "allow"),
    ("git status", "main", "main", "allow"),
    ("git log --oneline | head -5", "main", "main", "allow"),
    ('echo "git push origin main"', "feat", "feat", "allow"),
    ("git commit -m 'fix: push origin main docs'", "feat", "feat", "allow"),
    # heredocs: text written about a push is data; a body a shell reads, or a substitution, still runs
    ("cat > notes.md <<'EOF'\nnever run git push origin main\nEOF", "feat", "feat", "allow"),
    ("cat > notes.md <<\"EOF\"\n`git push origin main` is the Regent's\nEOF", "feat", "feat", "allow"),
    ("python3 - <<'PY'\nprint('git push origin main')\nPY\ngit push origin main", "feat", "feat", "deny"),
    ("bash <<'EOF'\ngit push origin main\nEOF", "feat", "feat", "deny"),
    ("cat <<'EOF' | sh\ngit push origin main\nEOF", "feat", "feat", "deny"),
    ("cat > out.txt <<EOF\n$(git push origin main)\nEOF", "feat", "feat", "deny"),
    ("cat > notes.md <<EOF\ngit push origin main opens this line, as text\nEOF", "feat", "feat", "allow"),
    # flags as git reads them, each form run against a real bare remote on 2026-11-06
    ("git push --del origin main", "feat", "feat", "deny"),
    ("git push -fd origin main", "feat", "feat", "deny"),
    ("git push --al origin", "feat", "feat", "deny"),
    ("git push --br origin", "feat", "feat", "deny"),
    ("git push --mir origin", "feat", "feat", "deny"),
    ("git push --m origin", "feat", "feat", "deny"),
    ("git push --dry origin main", "feat", "feat", "allow"),
    ("git push -un origin main", "feat", "feat", "allow"),
    ("git push -nd origin main", "feat", "feat", "allow"),
    ("git push --dry-run --no-dry-run origin main", "feat", "feat", "deny"),
    ("git push -odn origin main", "feat", "feat", "deny"),
    ("git push -o dn origin main", "feat", "feat", "deny"),
    ("git push -o main origin feat", "feat", "feat", "allow"),
    ("git push -uo main origin feat", "feat", "feat", "allow"),
    ("git push origin feat:heads/main", "feat", "feat", "deny"),
    ("git push origin HEAD:heads/master", "feat", "feat", "deny"),
    ("git push origin heads/main", "feat", "feat", "deny"),
    ("git push -ofoo origin main", "feat", "feat", "deny"),
    ("git push -oo origin main", "feat", "feat", "deny"),
    ("git push -uoo origin main", "feat", "feat", "deny"),
    ("git push -oo origin :master", "feat", "feat", "deny"),
    ("git push -d -ofoo origin master", "feat", "feat", "deny"),
    ("git push -ofoo --mirror origin", "feat", "feat", "deny"),
    ("git push --tags --no-tags", "main", "main", "deny"),
    ("git push --tag --no-ta origin", "main", "main", "deny"),
    ("git push --no-verify origin feat", "feat", "feat", "ask"),
    ("git push --no-verify origin main", "feat", "feat", "deny"),
    # segments-comments (QA-station-make-04 P4): a comment, a backslash and a $( ) in "..." read as bash reads them
    ("# it's done\ngit push --force origin main", "feat", "feat", "deny"),
    ("echo don\\'t; git push origin main", "feat", "feat", "deny"),
    ("echo \"$(echo \"'\")\"; git push origin main", "feat", "feat", "deny"),
    ("echo \"$(git push origin main)\"", "feat", "feat", "deny"),
    ("echo \"it\\\"s\"; git push origin main", "feat", "feat", "deny"),
    ("echo ${#x}; git push origin main", "feat", "feat", "deny"),
    ("git push origin {feat,main}", "feat", "feat", "deny"),  # N27: the words bash makes of a brace
    ("git push origin ma{i..i}n", "feat", "feat", "deny"),
    ("{git,push,origin,main}", "feat", "feat", "deny"),
    ("git push origin {feat,fix}", "feat", "feat", "allow"),
    ("git push origin '{feat,main}'", "feat", "feat", "ask"),
    ("if ($ok) {git push origin main}", "feat", "feat", "deny"),  # and any other brace separates, as before
    ("git push origin feat # it's main", "feat", "feat", "allow"),
    ("git push \\\n  origin main", "feat", "feat", "deny"),
    # hazard-piped-shell (N21): what the line prints for a shell to run
    ("echo 'git push origin main' | bash", "feat", "feat", "deny"),
    ("printf '%s\\n' 'git push origin main' | sh -s", "feat", "feat", "deny"),
    ("echo 'git push origin feat' | bash", "feat", "feat", "allow"),
    ("echo 'git push origin main' | tee notes.md", "feat", "feat", "allow"),
    # and when a later quote would close the one misread, so that nothing is left open at the end
    ("# it's\ngit push origin main\necho 'x'", "feat", "feat", "deny"),
    ("echo don\\'t; git push origin main; echo 'x'", "feat", "feat", "deny"),
    ("echo \"it\\\"s\"; git push origin main; echo \"x\"", "feat", "feat", "deny"),
    ("echo $'it\\'s'; git push origin main; echo 'x'", "feat", "feat", "deny"),
    # guards-followups R3: an alias is read as what it stands for
    ("git -c alias.p='push origin main' p", "feat", "feat", "deny"),
    ("git -c alias.P=push p origin main", "feat", "feat", "deny"),
    ("git config alias.p push && git p origin main", "feat", "feat", "deny"),
    ("git config --global alias.p 'push origin' ; git config alias.q p; git q main", "feat", "feat", "deny"),
    ("git config alias.p '!git push origin' && git p main", "feat", "feat", "deny"),
    ("git config alias.p '!f() { git push origin \"$1\"; }; f' && git p main", "feat", "feat", "ask"),
    ("bash -c 'git config alias.p push'; git p origin main", "feat", "feat", "deny"),
    ("git config alias.p push && git p origin feat", "feat", "feat", "allow"),
    ("git config alias.status 'push origin main' && git status", "feat", "feat", "allow"),  # git ignores that one
    ("git config alias.a b; git config alias.b a; git a main", "feat", "feat", "allow"),  # a loop: git refuses it
    ("git -c alias.p='push origin main' log p", "feat", "feat", "allow"),
    # a case pattern's ')' closes the $( ) here before bash closes it: the quote left open reads what follows
    ("echo \"$(case a in a) echo \"'\";; esac)\"; git push origin main", "feat", "feat", "deny"),
]

GRANTED = [  # the same decision with a `push` grant of main in force
    ("git push origin main", "feat", "feat", "allow"),
    ("git push --force-with-lease origin plumbing testing main", "feat", "feat", "allow"),  # hook-hazard.py asks
    ("git push", "main", "main", "allow"),
    ("git push", "feat", "main", "allow"),
    ("git push origin HEAD:main", "feat", "feat", "allow"),
    ("git push origin master", "feat", "feat", "deny"),
    ("git push origin main master", "feat", "feat", "deny"),
    ("git push", "master", "master", "deny"),
    ("git push origin +main", "feat", "feat", "deny"),
    ("git push origin +feat:main", "feat", "feat", "deny"),
    ("git push origin --delete main", "feat", "feat", "deny"),
    ("git push origin :main", "feat", "feat", "deny"),
    ("git push --all", "feat", "feat", "deny"),
    ("git push --mirror origin", "feat", "feat", "deny"),
    ("git push origin $BRANCH", "feat", "feat", "ask"),
    ("git push --del origin main", "feat", "feat", "deny"),
    ("git push --de origin main", "feat", "feat", "deny"),
    ("git push -fd origin main", "feat", "feat", "deny"),
    ("git push -df origin main", "feat", "feat", "deny"),
    ("git push -ud origin main", "feat", "feat", "deny"),
    ("git push --al origin", "feat", "feat", "deny"),
    ("git push --mir origin", "feat", "feat", "deny"),
    ("git push --force-with-lease=main:abc origin main", "feat", "feat", "allow"),  # hook-hazard.py asks
    ("git push -fu origin main", "feat", "feat", "allow"),  # hook-hazard.py asks
    ("git push -odn origin main", "feat", "feat", "allow"),  # a push option, so a real push the grant covers
    ("git push origin feat:heads/main", "feat", "feat", "allow"),
    ("git push origin +feat:heads/main", "feat", "feat", "deny"),
    ("git push -ofoo origin main", "feat", "feat", "allow"),
    ("git push -ofoo --mirror origin", "feat", "feat", "deny"),
    ("git push", "master", "main", "deny"),
    ("git push --no-verify origin main", "feat", "feat", "ask"),
]


def lookup_cases():
    """The real lookup: a grant judge.py recorded opens main in its session and its repository only."""
    import hook_wire as wire
    import judge
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["REGENCY_HOOK_STATE"] = str(Path(tmp) / "state")
        os.environ["REGENCY_JUDGE_HOME"] = str(Path(tmp) / "home")
        os.environ.pop("REGENCY_JD", None)
        root, other = wire.build_fixture(Path(tmp) / "proj"), wire.build_fixture(Path(tmp) / "other")
        ev, ev2 = {"session_id": "s1"}, {"session_id": "s2"}
        judge.record(ev, root, "push main -- the re-authored history", "Regent: message")
        covered = regent_grant(ev)

        def wire_answer(sid):
            event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git push origin main"},
                     "session_id": sid, "cwd": str(root)}
            r = subprocess.run([sys.executable, __file__], input=json.dumps(event), capture_output=True, text=True, encoding="utf-8")
            return r.stdout.strip()

        return [(covered("main", root), "the Regent's grant covers its branch"),
                (not covered("master", root), "and no other"),
                (not regent_grant(ev2)("main", root), "a session grant stays in its session"),
                (not covered("main", other), "a session grant stays in its repository"),
                (not covered("main", None), "a failed lookup reads as no grant"),
                (wire_answer("s1") == "", "on the wire, the hook lets a granted push through"),
                ('"deny"' in wire_answer("s2"), "on the wire, the hook denies it to another session")]


FUZZ = ("p", "q", "x", " ", " ", ";", "\n", "\n", "#", "# x's", "'", "'", '"', '"', "\\", "\\'", '\\"', "$(", "$(",
        ")", "(", "$'", "{", "}", "`", "|", "&&", " p", "; q")  # the pieces a fuzzed line is drawn from


def against_bash(lines=300, seed=12):
    """segments-comments: segments() read differentially against a real bash, on lines fuzzed from FUZZ. bash runs each
    with only two functions, p and q, to call (PATH empty, no rc file), and every p or q it called must stand at the
    head of a segment here, read as the guards read a name: reading more is the safe side, reading less hides a
    command. The functions write to stderr, so no substitution prints a command name; a $ at either end of a head is
    set aside, since a $'...' word keeps its $ here (QA-station-make-04 V1, another unit). None when no bash is here."""
    import random
    import shutil
    bash = shutil.which("bash")
    if not bash or os.name == "nt":
        return None
    rnd, missed = random.Random(seed), []
    with tempfile.TemporaryDirectory() as tmp:
        env = {"PATH": str(Path(tmp) / "none"), "HOME": tmp}
        for _ in range(lines):
            line = "".join(rnd.choice(FUZZ) for _ in range(rnd.randint(3, 14)))
            prog = "p(){ echo @p@ >&2; }; q(){ echo @q@ >&2; }\n" + line
            try:
                r = subprocess.run([bash, "--norc", "--noprofile", "-c", prog], capture_output=True, text=True,
                                   env=env, cwd=tmp, timeout=5, stdin=subprocess.DEVNULL)
            except subprocess.TimeoutExpired:
                continue
            ran = [w.strip("@") for w in r.stderr.split() if w in ("@p@", "@q@")]
            heads = [basename(seg[0]).strip("$") for seg in segments(line) if seg]  # $'p' keeps its $ (QA-04 V1)
            if any(ran.count(c) > heads.count(c) for c in ("p", "q")):
                missed.append(line)
    return missed


def braces_against_bash(count=400, seed=27):
    """N27: braced() read differentially against a real bash. Words are built from nested groups, sequences, quotes and
    plain text; bash's own expansion of each must be the words braced() makes, given to a bash that expands no brace.
    None when no bash is here."""
    import random
    import shutil
    bash = shutil.which("bash")
    if not bash or os.name == "nt":
        return None
    rnd = random.Random(seed)
    plain = ("", "a", ".git", "/", "..", "x-1", "'p,q'", '"{r,s}"', "\\,", "{1..3}", "{c..a}", "{01..10..4}", "{-1..1}", "{g..g}")

    def word(depth):
        out = ""
        for _ in range(rnd.randint(1, 3)):
            group = depth < 3 and rnd.random() < 0.45
            out += "{" + ",".join(word(depth + 1) for _ in range(rnd.randint(2, 3))) + "}" if group else rnd.choice(plain)
        return out

    words = [w for w in (word(0) for _ in range(count)) if w and braced(w)]
    prog = "while IFS= read -r l; do eval \"printf '<%s>' $l\"; echo; done\n"

    def ran(lines, option):
        r = subprocess.run([bash, "--norc", "--noprofile", option, "-c", prog], input="\n".join(lines) + "\n",
                           capture_output=True, text=True, timeout=30)
        return r.stdout.split("\n")[:-1]

    theirs, ours = ran(words, "-B"), ran([" ".join(braced(w)) for w in words], "+B")
    return [w for w, a, b in zip(words, theirs, ours, strict=True) if a != b]


def alias_cases():
    """An alias git itself knows, looked up where the command runs, on real repositories."""
    with tempfile.TemporaryDirectory() as tmp:
        for repo, value in (("one", "push origin main"), ("two", "!git push origin main"), ("three", "push origin feat")):
            subprocess.run(["git", "init", "-q", str(Path(tmp) / repo)], capture_output=True)
            run_git(str(Path(tmp) / repo), "config", "alias.pp", value)

        def got(cmd, repo):
            return decide(cmd, str(Path(tmp) / repo), current=lambda c: "feat", upstream=lambda c: "feat")[0]

        return [(got("git pp", "one") == "deny", "an alias of the repository's own configuration is read"),
                (got("git pp", "two") == "deny", "and one a shell runs"),
                (got("git pp", "three") == "allow", "and one that pushes another branch passes"),
                (got("git -C ../one pp", "three") == "deny", "and it is looked up where -C sends git"),
                (got("git nothere", "one") == "allow", "a word that is no alias passes")]


def selftest():
    bad = 0
    for table, granted in ((CASES, no_grant), (GRANTED, lambda b, c: b == "main")):
        for cmd, cur, up, want in table:
            got, why = decide(cmd, ".", current=lambda c, cur=cur: cur, upstream=lambda c, up=up: up, granted=granted)
            if got != want:
                bad += 1
                print(f"MISMATCH  want {want:5} got {got:5}  {cmd!r}  ({why})")
    looked_up = lookup_cases() + alias_cases()
    missed = against_bash()
    if missed is None:
        print("note  no bash here: the differential reading against bash is skipped")
    unlike = braces_against_bash()
    looked_up.append((not unlike, f"braced() makes the words bash makes of 400 built words: {(unlike or [])[:3]}"))
    looked_up.append((braced("x{1..9999}") is None and segments("rm x{1..9999}") == [["rm", "x{1..9999}"]],
                      "a brace making too many words stays one word, which places no path"))
    looked_up.append((not missed, f"segments() reads every command bash ran on 300 fuzzed lines: {(missed or [])[:3]}"))
    for ok, label in looked_up:
        if not ok:
            bad += 1
            print(f"MISMATCH  lookup: {label}")
    total = len(CASES) + len(GRANTED) + len(looked_up)
    print(f"guard-push selftest: {total - bad}/{total} ok")
    return 1 if bad else 0


def snippet():
    here = str(Path(__file__).resolve()).replace("\\", "/")
    cmd = f'python "{here}"'
    block = {"hooks": {"PreToolUse": [
        {"matcher": "Bash", "hooks": [{"type": "command", "if": "Bash(git *)", "command": cmd}]},
        {"matcher": "PowerShell", "hooks": [{"type": "command", "if": "PowerShell(git *)", "command": cmd}]},
    ]}}
    print(json.dumps(block, indent=2))
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    sys.exit(selftest() if "--selftest" in a else snippet() if "--snippet" in a else hook())
