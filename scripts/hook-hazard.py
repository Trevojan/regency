#!/usr/bin/env python3
"""hook-hazard.py - the shell's hazardous ground (Bash and PowerShell), before the call.

PreToolUse   classify every command segment:
               cloud read    get, list, describe, logs, plan, ...                 nothing (allowed)
               cloud write   anything else on a cloud CLI                         deny, unless the Regent
                             confirmed that exact command in this pass            (conventions §6, R5.1)
               destructive   deleting, discarding work, force / history rewrites  ask, unless a grant of the
               layout        git worktree add / remove                            Regent's covers every path it
                                                                                  names (judge.py, R15)
               install       system software                                      ask (never granted)
               consent       packs.py / judge.py / station.py ratify --yes        ask (the Regent's alone, T5)
               grant store   a shell command that writes a JD.md, judge.json,     deny: only the Regent's words
                             session grants or station.json                       change them (library/judge.md)
               make          on a Makefile unratified, STALE, or one make would    ask as consent (never granted)
                             read past it (-e, -E, -I, a variable set or exported
                             for it, a line that could change it first, a folder
                             other than the repository's root)
                             on a ratified Makefile: `make -n` read as typed       each recipe act as if typed: a
                                                                                   grant covers it; a target's second
                                                                                   ask carries the Judge's proposal
             A 'cd' earlier in the chain moves where later paths resolve, as bash moves it (logically, until the line
             turns physical mode on: set -P, set -o physical). A recursive removal also names every repository nested
             below the folders it names (git clean's single -f, the bare ones), and the repository's own .git when it
             names the root, as does a glob on the root that could match it under dotglob, GLOBIGNORE or globstar; a path
             on or in that .git is a place of its own (git clean never). A grant opens only what this reader can place:
             a path or a folder no script can know ("$d", $( ), GIT_DIR, xargs) is covered by no grant, '**' included.

It reads text, so what it does not read it does not ask about: a shell alias, a script, a word a substitution prints.

A pass is the work between two messages of the Regent. hook-verbs.py records, at each message, the
cloud commands the Regent quoted (in backticks, a code block, or on a line of their own); only those
exact commands, compared token by token, may write to the cloud until the next message.

Nothing here locks the session: every act is judged when it happens, against the grants in force then.

Market pattern: human-in-the-loop approval of a specific tool call (LangGraph interrupt), with standing
approvals scoped by place and kind (policy-as-code allow lists).

Modes:  (no args) hook · --selftest
Pure standard library, Python 3.14+.
"""
import fnmatch
import importlib.util
import itertools
import os
import re
import shlex
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hook_wire as wire  # noqa: E402
import judge  # noqa: E402  (the Regent's grants, R15)
import station  # noqa: E402  (the Makefile's fingerprint, its ratification, make's cleaned environment)

_spec = importlib.util.spec_from_file_location("guard_push", HERE / "guard-push.py")
guard_push = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard_push)  # one tokenizer for every shell guard

SHELLS = guard_push.SHELLS
INSTALLERS = {"apt", "apt-get", "yum", "dnf", "pacman", "zypper", "brew", "choco", "winget", "scoop", "snap"}
SQL_CLIENTS = {"psql", "mysql", "sqlite3", "sqlcmd", "mongosh", "mongo", "cqlsh", "duckdb"}
DESTRUCTIVE_SQL = re.compile(r"(?i)\b(drop\s+(table|database|schema|index)|truncate\b|delete\s+from)\b")

# ---------- cloud: where the verb sits, and which verbs only read --------------------------------
VERB_FIRST = {"kubectl", "oc", "helm", "terraform", "tofu", "pulumi", "vercel", "netlify", "wrangler", "firebase",
              "flyctl", "fly", "cdk", "sam", "serverless", "sls", "eksctl", "heroku", "gsutil", "bq"}
VERB_SECOND = {"aws"}                                         # aws <service> <operation>
VERB_SCAN = {"gcloud", "az", "azd", "doctl", "oci", "ibmcloud"}  # <group> [<subgroup>...] <verb>
CLOUD = VERB_FIRST | VERB_SECOND | VERB_SCAN
READ_VERBS = {"get", "list", "ls", "describe", "show", "view", "status", "logs", "log", "read", "tail", "version",
              "help", "whoami", "info", "inspect", "top", "explain", "plan", "validate", "output", "cat", "du", "stat",
              "history", "search", "diff", "lint", "template", "graph", "providers", "query-only", "api-resources",
              "api-versions", "cluster-info", "print-access-token", "print-identity-token"}
READ_PREFIXES = ("describe-", "list-", "get-", "show-", "search-", "lookup-", "batch-get-", "query-")
WRITE_VERBS = {"create", "delete", "rm", "cp", "mv", "sync", "rsync", "put", "apply", "destroy", "deploy", "update",
               "set", "unset", "patch", "edit", "replace", "scale", "rollout", "run", "exec", "start", "stop",
               "restart", "import", "init", "login", "logout", "upgrade", "install", "uninstall", "rollback",
               "publish", "push", "remove", "add", "attach", "detach", "enable", "disable", "invoke", "submit",
               "cancel", "taint", "untaint", "label", "annotate", "expose", "cordon", "uncordon", "drain", "mb", "rb",
               "acl", "iam", "grant", "revoke", "modify", "register", "deregister", "terminate", "reboot", "resize",
               "export", "mount", "ssh", "scp", "port-forward", "proxy", "use-context", "configure", "query", "load",
               "mk", "rm-r", "promote", "release", "refresh"}
WRITE_PREFIXES = ("create-", "delete-", "put-", "update-", "remove-", "terminate-", "run-", "start-", "stop-",
                  "modify-", "attach-", "detach-", "associate-", "disassociate-", "register-", "deregister-",
                  "enable-", "disable-", "reboot-", "set-", "add-", "import-", "invoke-", "send-", "publish-", "tag-",
                  "untag-", "revoke-", "authorize-", "copy-", "restore-", "upload-", "reset-", "replace-")


ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
RUNS_NEXT = guard_push.RUNS_NEXT  # timeout, nice, env, xargs, ...: with their own options and operands
WRAPPERS = {"eval", "command", "builtin", "!", "if", "elif", "then", "else", "while", "until", "do"} | set(RUNS_NEXT)
# what may stand before a command and leave it the same command
TEXT_RUNNERS = guard_push.TEXT_RUNNERS  # and what takes one as a text (-c '...')
RAISES = {"sudo", "doas", "su", "pkexec", "run0"}  # what runs a command as another user, who may read what this one cannot (N16)
PLACES_NOTHING = {"xargs", "parallel", "entr", "watch", "chroot", "systemd-run"}  # and what gives it words, a time or a folder of its own
WRITES_ITSELF = {"strace", "ltrace", "flock", "script", "watch", "su", "parallel", "entr", "chroot", "unshare", "busybox", "xvfb-run",
                 "systemd-run", "coproc"}  # and what may write a file or run more than the command its words name


def words(seg):
    """The command a segment runs: what stands before it goes (FOO=1, env, command, time, a shell's `do` or `then`)."""
    out = list(seg)
    while out:
        if ASSIGNMENT.match(out[0]):
            out.pop(0)
        elif name(out[0]) in WRAPPERS:
            wrapper = name(out.pop(0))
            valued, own = RUNS_NEXT.get(wrapper, (set(), 0))
            while out and out[0].startswith("-"):
                if wrapper == "command" and out[0] in ("-v", "-V"):
                    return []  # `command -v rm` names rm and runs nothing
                out = out[2:] if out[0] in valued else out[1:]
            out = out[own:]  # timeout's 60, flock's lock file
        else:
            break
    return out


def name(tok):
    return guard_push.basename(tok).rsplit(".exe", 1)[0]


def canon(w):
    """A command compared token by token: quotes and spacing do not count, the executable path does not."""
    return " ".join([name(w[0])] + list(w[1:]))


def cloud_mode(cmd, args):
    """'read' or 'write' for one cloud CLI call; an unknown verb counts as a write."""
    if {"--help", "-h", "help", "--version", "version"} & set(args):
        return "read"
    pos = [a for a in args if not a.startswith("-")]
    cand = pos[1:2] if cmd in VERB_SECOND else pos[1:] if cmd in VERB_SCAN else pos[:1]
    for tok in cand:
        v = tok.lower().split(":")[-1]
        if v in READ_VERBS or v.startswith(READ_PREFIXES):
            return "read"
        if v in WRITE_VERBS or v.startswith(WRITE_PREFIXES):
            return "write"
    return "write"


# ---------- local hazards ----------------------------------------------------------------------

def classify_git(args):
    a, j = [re.split(r"\d*[<>]", t, maxsplit=1)[0] for t in args], 0  # a redirect glued to a word is not part of it
    while j < len(a) and a[j].startswith("-"):  # git global options
        j += 2 if a[j] in guard_push.GIT_VALUE_OPTS else 1
    if j >= len(a):
        return None
    verb, rest = a[j], a[j + 1:]
    flags = set(rest)
    if verb == "reset" and "--hard" in flags:
        return "discard", "git reset --hard"
    if verb == "clean" and any(f == "--force" or (f.startswith("-") and not f.startswith("--") and "f" in f) for f in rest) \
            and not dry_run(rest):
        return "delete", "git clean -f"
    if verb == "checkout" and ("--" in rest or "." in rest):
        return "discard", "git checkout -- <paths>"
    if verb == "restore" and "--staged" not in flags:
        return "discard", "git restore"
    if verb == "branch" and ({"-D"} & flags or {"--delete", "--force"} <= flags):
        return "delete", "git branch -D"
    if verb == "stash" and rest[:1] and rest[0] in ("drop", "clear"):
        return "delete", f"git stash {rest[0]}"
    if verb in ("rebase", "filter-branch", "filter-repo"):
        return "history", f"git {verb}"
    if verb == "push":
        names = {n for f in rest if f.startswith("-") and f != "-" for n in guard_push.flag_names(f)}
        if names & {"-f", "--force", "--force-with-lease", "--force-if-includes", "--mirror"} or any(f.startswith("+") for f in rest):
            return "history", "git push --force"
    if verb == "worktree" and rest[:1] and rest[0] in ("add", "remove", "prune", "move"):
        return "layout", f"git worktree {rest[0]}"
    if verb == "reflog" and rest[:1] == ["expire"]:
        return "history", "git reflog expire"
    if verb == "update-ref" and "-d" in flags:
        return "delete", "git update-ref -d"
    return None


def classify_words(w):
    """(kind, label) for one command's words, or None. Kinds: cloud-read, cloud-write, history,
    discard, delete, layout, install."""
    if not w:
        return None
    cmd, args = name(w[0]), w[1:]
    if cmd in ("sudo", "doas") and args:
        return classify_words(words(args)) or ("install", f"{cmd} {args[0]}")
    if cmd in CLOUD:
        return f"cloud-{cloud_mode(cmd, args)}", canon(w)
    if cmd == "git":
        return classify_git(args)
    if cmd in ("rm", "rmdir", "unlink", "shred", "del", "erase", "rd", "remove-item", "ri"):
        return "delete", cmd
    if cmd == "find" and ("-delete" in args or "rm" in args):
        return "delete", "find -delete"
    if cmd in ("dd", "mkfs", "format", "diskpart") or cmd.startswith("mkfs."):
        return "delete", cmd
    if cmd in INSTALLERS and args[:1] and args[0] in ("install", "remove", "uninstall", "purge", "upgrade"):
        return "install", f"{cmd} {args[0]}"
    if cmd in SQL_CLIENTS and DESTRUCTIVE_SQL.search(" ".join(args)):
        return "delete", f"{cmd}: destructive SQL"
    if cmd == "docker" and args[:2] in (["system", "prune"], ["volume", "rm"], ["volume", "prune"]):
        return "delete", "docker " + " ".join(args[:2])
    script = next((i for i, a in enumerate(args) if name(a) in RATIFIERS), None)
    if cmd.startswith(("python", "py")) and script is not None:
        rest = args[script + 1:]
        if rest[:1] == ["ratify"] and "--yes" in rest:  # consent: a pack's hooks, a changed grant store, a Makefile (T5)
            return "consent", f"{name(args[script])} ratify --yes"
    return None


RATIFIERS = ("packs.py", "judge.py", "station.py")  # their ratify --yes is the Regent's consent, never granted
RM_COMMANDS = {"rm", "rmdir", "unlink", "shred", "del", "erase", "rd", "remove-item", "ri"}
CD_COMMANDS = {"cd", "pushd", "popd", "chdir", "set-location", "sl", "push-location", "pop-location"}
UNGRANTABLE = {"dd", "mkfs", "format", "diskpart", "docker"} | SQL_CLIENTS  # data outside files: never granted
GLOB = re.compile(r"[*?\[]")
GIT_MOVED = re.compile(r"(?i)\bGIT_(?:DIR|WORK_TREE|COMMON_DIR)\b|\bcore\.worktree\b")  # an export or $env: is no segment to read
SHELL_C = re.compile(r"-[A-Za-z]*c[A-Za-z]*")  # a shell's -c, -lc, -ic: its next word is the command text
FIND_EXEC = {"-exec", "-execdir", "-ok", "-okdir"}
SUBSTITUTION = re.compile(r"\$\(|`|<\(")  # what it prints joins the line, and nothing here knows what that is


def resolve(arg, here):
    """The absolute path a shell would act on, or None when no script can know it ($d, an unknown cwd, a backslash off
    Windows: a separator to a Windows shell, a plain character or an escape to any other, and nothing here knows which
    shell runs the line). A glob reads as the folder its literal part leads to, since what it expands to stays under
    that unless it climbs out after the glob. Its '..' stay: the file system settles them past each symbolic link, and
    judge.relative reads the path where it lands."""
    if here is None or re.search(r"[$%{]", arg) or (os.name != "nt" and "\\" in arg):
        return None
    glob = GLOB.search(arg)
    if glob:
        if ".." in re.split(r"[\\/]", arg[glob.start():]):
            return None
        arg = glob_parts(arg)[0] or "."
    m = re.match(r"^/([a-zA-Z])/(.*)$", arg) if os.name == "nt" else None
    if re.match(r"~[+-]\d*(?:/|$)", arg):  # bash's ~+ is the folder the shell is in; ~- and ~+1 no script knows (N28)
        if arg[1:3] not in ("+", "+/"):
            return None
        arg = "." + arg[2:]
    p = Path(f"{m.group(1)}:/{m.group(2)}" if m else os.path.expanduser(arg))
    return p if p.is_absolute() else Path(here) / p


def glob_parts(arg):
    """A glob's literal folder (up to the separator before its first wildcard) and the part of it that wildcard is in."""
    glob = GLOB.search(arg)
    folder = re.match(r"^(?:.*[\\/])?", arg[:glob.start()]).group(0)
    return folder, re.split(r"[\\/]", arg[len(folder):])[0]


def moved(target, here, physical=False):
    """Where a 'cd' leaves the shell, as bash moves it: logically, each '..' taking off the folder written before it, when
    every folder before a '..' and the end are folders; otherwise, and under 'cd -P' or in physical mode, where the file
    system lands it. The paths named later land through the file system from there (QA-grant-latest-04 N1, N2, N8;
    QA-grant-latest-05 N11)."""
    t = resolve(target, here)
    if t is None:
        return None
    logical = None if physical else canonical(t)
    if logical is not None and os.path.isdir(logical):
        return logical
    return Path(os.path.realpath(str(t))) if os.path.isdir(t) else t


def canonical(t):
    """bash's own reading of a 'cd' path (sh_canonpath): each '..' takes off the folder before it, which must be one."""
    kept = []
    for part in t.parts[1:]:
        if part == ".." and kept and not os.path.isdir(Path(t.anchor, *kept)):
            return None
        kept = kept[:-1] if part == ".." else kept + [part]
    return Path(t.anchor, *kept)


def cd_mode(args):
    """bash's 'cd -P' and 'cd -L', the last of them winning: True (physical), False (logical), or None when the 'cd' names
    neither and the shell's mode decides."""
    flags = []
    for a in args:
        if not re.fullmatch(r"-[LPe@]+", a):
            break
        flags += [c for c in a if c in "LP"]
    return {"P": True, "L": False}.get("".join(flags)[-1:])


SET_LETTERS = "abefhkmnptuvxBCEHPTo"  # bash's own one-letter options to set (o takes a name); any other voids the set
SET_NAMES = {"allexport", "braceexpand", "emacs", "errexit", "errtrace", "functrace", "hashall", "histexpand", "history",
             "ignoreeof", "interactive-comments", "keyword", "monitor", "noclobber", "noexec", "noglob", "nolog", "notify",
             "nounset", "onecmd", "physical", "pipefail", "posix", "privileged", "verbose", "vi", "xtrace"}  # its -o names


def shell_mode(args, physical, started=False):
    """bash's physical mode after a 'set' (-P or -o physical turn it on, +P or +o physical off), or after the options a shell
    is started with (bash -P -c ...): the words read in order up to '-', '--' or the first that is no option, each o taking
    the next word. A set word holding a letter bash does not know makes the whole set change nothing, and an -o name it does
    not know stops it there; a shell started so starts nothing, so its options need no such check (the Regent, 2026-11-25:
    the agent's shell starts logical, and only the line turns physical mode on)."""
    options, index = [], 0
    while index < len(args) and args[index][:1] in ("-", "+") and args[index] not in ("-", "--"):
        word, index = args[index], index + 1
        index += word in ("--rcfile", "--init-file")  # a shell's long options say nothing of the mode; these two take a file
        for letter in "" if word.startswith("--") else word[1:]:
            named = letter in "oO" and index < len(args) and args[index][:1] not in ("-", "+")  # set -o -P: the -P is an option
            options.append((word[0] == "-", letter, args[index] if named else None))
            index += named
    if not started and any(letter not in SET_LETTERS for _, letter, _ in options):
        return physical
    for on, letter, value in options:
        if letter == "o" and not started and value is not None and value not in SET_NAMES:
            return physical
        if letter == "P" or (letter == "o" and value == "physical"):
            physical = on
    return physical


SHOPT_PHYSICAL = re.compile(r"-\w*o\w*")  # shopt -o: its names are set -o's
SET_ALONE = re.compile(r"(?:^|[;\n])\s*set\s[^;\n|&]*\+[^;\n|&]*(?:[;\n]|&&|$)")  # a set +P bash runs whatever came before it
BRANCH = re.compile(r"(?:^|[;\n&|(\s])(?:if|while|until|for|case|function)\s|[({]")


def line_mode(w, physical, text):
    """The shell's mode after one command of the line: a set (shell_mode) or a shopt -o naming physical. One that turns it
    off counts only when bash surely runs it in this shell: alone between ';', in no branch, pipe or group; else the line
    stays physical, which asks where the two modes land apart (QA-grant-latest-06 N17)."""
    if name(w[0]) == "shopt":
        flags = "".join(a[1:] for a in w[1:] if a.startswith("-"))
        after = "s" in flags if any(SHOPT_PHYSICAL.fullmatch(a) for a in w[1:]) and "physical" in w and set("su") & set(flags) \
            else physical
    else:
        after = shell_mode(w[1:], physical)
    return after or (physical and (BRANCH.search(text) is not None or name(w[0]) != "set" or not SET_ALONE.search(text)))


RECURSE_SHORT = re.compile(r"^-[fiIdv]*[rR][fiIrRdv]*$")  # rm's own short flags, one of them -r or -R


def recursive(cmd, args):
    """True when a removal goes down through the folders it names: find, rm -r, Remove-Item -Recurse, rd /s, del /s."""
    flags = args[:args.index("--")] if "--" in args else args
    return cmd == "find" or any(RECURSE_SHORT.match(a) or (len(a) > 2 and "--recursive".startswith(a)) or a.lower() == "/s"
                                or (len(a) > 1 and "-recurse".startswith(a.lower().split(":")[0])) for a in flags)


def forces(word):
    """How many -f one word of git clean gives: each f of a short cluster before its first e, or --force cut to a prefix."""
    if len(word) > 2 and "--force".startswith(word):
        return 1
    cluster = re.match(r"-([^-e]*)", word)
    return cluster.group(1).count("f") if cluster else 0


def takes_pattern(word):
    """A word of git clean whose pattern is the next word: -e, a short cluster ending at its first e, --exclude cut to a
    prefix (a pattern glued on, -ekeep or --exclude=keep, is in the word itself)."""
    return bool(re.fullmatch(r"-[^-e]*e", word)) or (len(word) > 2 and "--exclude".startswith(word))


def clean_words(rest):
    """The option words git clean reads in its arguments, a pattern of -e or --exclude and all after '--' left out."""
    out, left = [], iter(rest)
    for word in left:
        if word == "--":
            break
        out += [word] if word.startswith("-") else []
        if takes_pattern(word):
            next(left, None)
    return out


def gives(rest, letter):
    """Whether git clean is given a one-letter option, alone or in a cluster before its first e (whose rest is a pattern)."""
    return any(letter in re.match(r"-([^-e]*)", word).group(1) for word in clean_words(rest) if not word.startswith("--"))


def dry_run(rest):
    """git clean -n or --dry-run removes nothing, however many -f stand beside it (QA-grant-latest-06 N18); a --no-dry-run
    may take it back."""
    given = clean_words(rest)
    return (gives(rest, "n") or "--dry-run" in given) and not any(word.startswith("--no") for word in given)


def clean_args(rest):
    """git clean's own reading of its words (parse-options): how many -f it is given, and the paths it names. The pattern
    of -e or --exclude is no path; '--' ends the options, and a word that is no option is a path on either side of it."""
    forced, paths, left = 0, [], iter(rest)
    for word in left:
        if word == "--":
            return forced, paths + list(left)
        forced += forces(word)
        paths += [] if word.startswith("-") else [word]
        if takes_pattern(word):
            next(left, None)
    return forced, paths


class OutOfTime(Exception):
    """The line's deadline passed, or a glob's part is longer than the reader reads, before a glob was read: the glob places
    nothing, so no grant covers the act (QA-grant-latest-08 N26)."""


def in_time(deadline):
    """Raise OutOfTime once the line's deadline has passed (None: no deadline)."""
    if deadline is not None and time.monotonic() > deadline:
        raise OutOfTime


PART_READ = 4096  # the longest glob part read, in characters: past it fnmatch's own reading of it may outrun the deadline


def reached(written, here, root, deadline=None, bare=False, raised=False):
    """The repositories nested in this one below the folders a recursive removal names (the Regent, 2026-11-23): each a
    place of its own, outside '**' and every relative glob; bare: only the bare ones, as git clean's single -f reaches them
    (judge.repositories_below). A glob reaches the folders its first wildcard part picks (picker), dot names too, as under
    dotglob, GLOBIGNORE or globstar, which no hook sees set. raised: the removal runs as another user, who may go below a
    folder this one cannot read (N16). A None is a search, or a glob's reading, that ran out of time, or came to one."""
    out = []
    for a in written:
        p = resolve(a, here)
        if p is None or root is None:
            continue
        try:
            found = judge.repositories_below(p, root, picker(a, dot=True, deadline=deadline), deadline, bare, raised)
        except OutOfTime:
            found = None
        out += [None] if found is None else found
    return out


def linked(written, here, root, deadline=None):
    """What a removal's globs land on past a symbolic link, or a nested repository, that a wildcard picked: rm -rf */x takes
    link/x where link leads (QA-grant-latest-07 N24). Each place a glob comes to before its last part that is not in this
    repository, with the literal rest of the path. The last part's own entries are not here: rm takes a link, not what it
    leads to. A '**' is read as under globstar: every folder below, no link followed on the way. A None is a reading that
    ran out of time."""
    out = []
    for a in written:
        place = resolve(a, here) if GLOB.search(a) and root is not None else None
        if place is None:
            continue
        parts, todo = re.split(r"[\\/]+", a[len(glob_parts(a)[0]):]), [place]
        try:
            for i, part in enumerate(parts[:-1]):
                rest = parts[i + 1:]
                literal = rest[:next((j for j, r in enumerate(rest) if GLOB.search(r)), len(rest))]
                came, todo = [], [p for t in todo for p in entries_picked(t, part, deadline)]
                for p in todo:
                    in_time(deadline)
                    if p.is_symlink() and not judge.lands_in(p, root):
                        out.append(p.joinpath(*literal))
                    elif p.is_dir():
                        came.append(p)
                todo = came
        except OutOfTime:
            out.append(None)
    return out


def entries_picked(folder, part, deadline=None):
    """The paths one part of a glob names in a folder: itself when it holds no wildcard; for '**' the folder and every one
    below it, links among them named and not entered; else the entries its picker picks, dot names too (reached)."""
    if not GLOB.search(part):
        return [folder / part]
    pick, out, todo = picker(part, dot=True, deadline=deadline), [folder] if part == "**" else [], [folder]
    while todo:
        at = todo.pop()
        try:
            with os.scandir(at) as listing:
                found = [Path(e.path) for e in listing if e.name != judge.GIT and pick(e.name)]
        except OSError:
            continue  # what this user cannot read, a shell it runs cannot expand either
        out += found
        todo += [p for p in found if part == "**" and p.is_dir() and not p.is_symlink()]
    return out


def pathspec(written, root):
    """A git pathspec as the folder a search must start from: the whole repository for one with magic (':!keep' leaves out,
    ':/' starts at the root), the folder before its first wildcard for a pattern, whose '*' matches across '/'; any other
    as written (QA-grant-latest-06 N19)."""
    if written.startswith(":"):
        return str(root) if root is not None else "."
    return (glob_parts(written)[0] or ".") if GLOB.search(written) else written


FIND_LEADS = {"-H", "-L", "-P"}  # find's options before its paths; -D takes a word, -O a number glued


def find_paths(args):
    """The paths a find starts from: the words after its leading options, up to the first test, '(' or '!'."""
    i = 0
    while i < len(args) and (args[i] in FIND_LEADS or args[i] == "-D" or re.fullmatch(r"-O\d*", args[i])):
        i += 2 if args[i] == "-D" else 1
    return args[i:next((j for j in range(i, len(args)) if args[j].startswith(("-", "!", "(", "\\!", "\\("))), len(args))]


def picker(written, dot=False, deadline=None):
    """Which entries of its folder a glob names: those its first wildcard part matches as bash reads it (bash_pattern) or as
    fnmatch does, whichever picks more, dot names only when that part opens with a dot, as bash expands it with no glob
    option set; dot: a wildcard matches a leading dot too, in bash's reading, as under dotglob, GLOBIGNORE or globstar.
    None for a path that is no glob. The line's deadline is checked before the part is read and before each entry is
    matched, and a part longer than PART_READ is not read: either raises OutOfTime."""
    if not GLOB.search(written):
        return None
    part = glob_parts(written)[1]
    in_time(deadline)
    if len(part) > PART_READ:
        raise OutOfTime
    bash = bash_pattern(part)

    def picks(entry):
        in_time(deadline)
        plain = part[:1] == "." or entry[:1] != "."
        return bool((plain or dot) and bash_matches(bash, entry)) or (plain and fnmatch.fnmatchcase(entry, part))
    return picks


def bash_pattern(part):
    """bash's own reading of one glob part, the leading dot aside: (its runs between two '*', each the pattern of as many
    characters as it holds, with that number; how many characters they need in all). In a run, '?' is any one character, a
    bracket is read as bracket() reads it, and any other character is itself. Read in one pass over the part (bracket's dead
    ends shared), each run made once for every name it is matched against."""
    runs, run, index, dead = [], [], 0, set()
    while index < len(part):
        if part[index] == "*":
            runs.append(run)
            run, index = [], index + 1
            continue
        found = bracket(part, index, dead) if part[index] == "[" else None
        piece, index = found or ({"?": r"[\s\S]"}.get(part[index], re.escape(part[index])), index + 1)
        run.append(piece)
    runs.append(run)
    return [(re.compile("".join(run)), len(run)) for run in runs], sum(map(len, runs))


def bash_matches(reading, entry):
    """Whether bash's reading of a glob part (bash_pattern) matches the whole name, with no backtracking (QA-grant-latest-08
    N26): the run before the first '*' at its start, the run after the last at its end, and each run between at the first
    place it fits after the run before. Each run matches a fixed number of characters, so no later place fits where the
    first does not."""
    runs, need = reading
    if need > len(entry):
        return False
    if len(runs) == 1:
        return bool(runs[0][0].fullmatch(entry))
    (head, start), (tail, width) = runs[0], runs[-1]
    end = len(entry) - width
    if not head.match(entry):
        return False
    for pattern, _ in runs[1:-1]:
        found = pattern.search(entry, start, end)
        if not found:
            return False
        start = found.end()
    return bool(tail.match(entry, end))


def bracket(part, start, dead=None):
    """bash's reading of the bracket that opens at start: (the pattern of the one character it matches, where it ends), or
    None when no ']' closes it and the '[' is itself. '!' or '^' first negates; a ']' first is one of its members; a range
    runs by code point. A class ([:alpha:]), an equivalence class ([=a=]), a collating symbol ([.a.]) or a range whose ends
    are reversed makes it any one character, negated or not: read wider than bash, never narrower. dead: the places past a
    bracket's first member from which an earlier reading found no ']' to the end; a reading that comes to one ends there
    too, so the part is read once (QA-grant-latest-08 N26)."""
    dead = set() if dead is None else dead
    negate = part[start + 1:start + 2] in ("!", "^")
    first = index = start + 1 + negate
    members, wide, passed = [], False, []
    while index < len(part):
        if index > first and index in dead:
            break
        passed += [index] if index > first else []
        if part[index] == "]" and index > first:
            return (r"[\s\S]" if wide else f"[{'^' if negate else ''}{''.join(members)}]"), index + 1
        opening = part[index:index + 2]
        close = part.find(opening[1:] + "]", index + 2) if opening in ("[:", "[=", "[.") else -1
        if close != -1:
            wide, index = True, close + 2
        elif part[index + 1:index + 2] == "-" and part[index + 2:index + 3] not in ("", "]"):
            low, high = part[index], part[index + 2]
            wide = wide or low > high
            members.append(f"{re.escape(low)}-{re.escape(high)}" if low <= high else "")
            index += 3
        else:
            members.append(re.escape(part[index]))
            index += 1
    dead.update(passed)
    return None


def own_git(written, here, root, whole, deadline=None):
    """The repository's own .git, a place of its own, when a removal reaches it from above (the Regent, 2026-11-25): a glob
    on the root whose first wildcard part could match '.git' names it (or a path in it), and a recursive removal (whole)
    that names the root goes through it. The agents' shell may set dotglob, GLOBIGNORE or globstar, and no hook sees an
    option set outside the line, so the part is read as under them: '*' reaches it. A path written on it or in it is placed
    by judge.relative. git clean never removes it. A glob the reader cannot read in time leaves a None (picker)."""
    out = []
    for a in written:
        p = resolve(a, here)
        below = judge.own_git_below(p, root) if p is not None and root is not None else []
        if not below:
            continue
        try:
            pick = picker(a, dot=True, deadline=deadline)
            reaches = whole if pick is None else pick(judge.GIT)
        except OutOfTime:
            out.append(None)
            continue
        out += below if reaches else []
    return out


def operands(args):
    """Non-option arguments, everything after '--' included."""
    out, rest = [], False
    for a in args:
        if a == "--" and not rest:
            rest = True
        elif rest or not a.startswith("-"):
            out.append(a)
    return out


def git_folder(args, here):
    """Where a git command runs: each global -C read against the last, as git does; None when --git-dir or --work-tree
    says it runs somewhere no script here follows."""
    j, where = 0, here
    while j < len(args) and args[j].startswith("-"):
        if args[j] == "-C" and j + 1 < len(args):
            where = resolve(args[j + 1], where)
        if args[j].split("=")[0] in ("--git-dir", "--work-tree"):
            return None
        j += 2 if args[j] in guard_push.GIT_VALUE_OPTS else 1
    return where


SWITCHED = {"rd", "del", "erase"}  # cmd's own names of a removal: their options are written /s, /q, /a:h
SWITCH = re.compile(r"/[A-Za-z](?::\S*)?")


def taken(cmd, arg, here):
    """The path a removal is given: for rm and unlink on a link by its own name, the link and not what it leads to
    (judge.Entry)."""
    p = resolve(arg, here)
    named = p is not None and cmd in ("rm", "unlink") and not GLOB.search(arg) and arg[-1:] != "/" and p.name not in ("", "..")
    return judge.Entry(p) if named and p.is_symlink() else p


def foreach_text(args):
    """The command 'git submodule foreach' runs in every submodule, as a line: its one word is a shell's text, several are a
    command's words. None for any other git command."""
    j = 0
    while j < len(args) and args[j].startswith("-"):
        j += 2 if args[j] in guard_push.GIT_VALUE_OPTS else 1
    if args[j:j + 1] != ["submodule"]:
        return None
    rest = [a for a in args[j + 1:] if a not in ("-q", "--quiet", "--recursive")] if "foreach" in args[j + 1:] else []
    return (rest[1] if len(rest) == 2 else shlex.join(rest[1:])) if rest[:1] == ["foreach"] and rest[1:] else None


def act_paths(kind, label, w, here, root=None, deadline=None, raised=False):
    """The paths an act names, for a grant to cover: [] names none (it needs '**'); a None in the list is one no script can
    know, which no grant covers; None = never grantable. A git act is judged where it runs: what it names resolves against
    that folder, and `**` is this repository only when git finds it from there (judge.lands_in): no link out of it, no
    repository nested in it. A recursive removal also names every repository nested below the folders it names. raised: it runs as
    another user, as it does behind a sudo here."""
    if name(w[0]) in ("sudo", "doas"):
        w, raised = words(w[1:]), True
    cmd, args = name(w[0]), w[1:]
    if kind not in judge.KINDS or cmd in UNGRANTABLE or cmd.startswith("mkfs."):
        return None
    if cmd in RM_COMMANDS:
        written, deep = operands(args), recursive(cmd, args)
        if cmd in SWITCHED:
            written = [a for a in written if not SWITCH.fullmatch(a)]
        return ([taken(cmd, a, here) for a in written] + reached(written if deep else [], here, root, deadline, raised=raised)
                + own_git(written, here, root, deep, deadline) + linked(written, here, root, deadline) or [None])
    if cmd == "find":
        written = find_paths(args) or ["."]
        follows = [None] if "-L" in args or "-follow" in args else []  # out through any link below: no script here follows them
        return ([resolve(a, here) for a in written] + reached(written, here, root, deadline, raised=raised)
                + own_git(written, here, root, True, deadline) + linked(written, here, root, deadline) + follows)
    if cmd != "git":
        return []
    where = git_folder(args, here)
    if where is None:
        return [None]
    below = []
    if label in ("git checkout -- <paths>", "git restore", "git clean -f"):
        verb = next((i for i, a in enumerate(args) if a in ("checkout", "restore", "clean")), None)
        rest = args[verb + 1:] if verb is not None else []
        paths = rest[rest.index("--") + 1:] if "--" in rest else [a for a in rest if not a.startswith("-")]
        if label == "git clean -f":  # a second -f reaches every repository below, one -f the bare ones (QA-grant-latest-05 N13)
            forced, paths = clean_args(rest)
        paths = [pathspec(a, root) for a in paths]
        if label == "git clean -f" and (paths or gives(rest, "d")):  # with neither, it enters no untracked folder (N18)
            below = reached(paths or ["."], where, root, deadline, bare=forced < 2, raised=raised)
        if paths:
            return [resolve(a, where) for a in paths] + below
    named = [] if root is None or judge.lands_in(where, root) else [where]
    return (named or ([judge.ALL] if below else [])) + below


MADE_MAX = 64                                # readings of one act through what the line made; past it, a place no script knows


def move_words(args):
    """An ln's or a mv's words: (its short and long flags, the folder a -t names or None, its operands)."""
    flags, folder, out, i = set(), None, [], 0
    while i < len(args):
        a, i = args[i], i + 1
        if a == "--":
            return flags, folder, out + args[i:]
        long, _, value = a.partition("=")
        if a.startswith("--"):
            if len(long) > 3 and "--target-directory".startswith(long) or long == "--suffix":
                value, i = (value, i) if "=" in a else (args[i] if i < len(args) else "", i + 1)
                folder = folder if long == "--suffix" else value
            flags.add(long)
        elif a[:1] == "-" and len(a) > 1:
            for j, letter in enumerate(a[1:], 2):
                if letter in "tS":
                    value, i = (a[j:], i) if a[j:] else (args[i] if i < len(args) else "", i + 1)
                    folder = value if letter == "t" else folder
                    break
                flags.add(letter)
        else:
            out.append(a)
    return flags, folder, out


LINKERS = {"mklink", "new-item", "ni"}      # cmd's and PowerShell's own ways to make a link
MAKERS = {"ln", "mv", "cp"} | LINKERS
COPIES_LINKS = {"a", "d", "P", "R", "r", "--archive", "--no-dereference", "--recursive"}  # a cp that keeps a link a link


def linked_by(cmd, args, here):
    """The link a mklink or a New-Item makes, as made_by gives it. A hard link, a file or a folder makes none."""
    if cmd == "mklink":
        words_ = [a for a in args if not SWITCH.fullmatch(a)]
        if len(words_) != 2 or any(a.lower() == "/h" for a in args):
            return []
        at, to = words_
    else:
        given, i = {}, 0
        while i < len(args):  # -Path l -ItemType SymbolicLink -Target ../far, each name by any unique prefix, or -Name:l
            key, colon, value = args[i].partition(":") if args[i][:1] == "-" else ("-path", ":", args[i])
            full = next((k for k in ("path", "itemtype", "type", "target", "value", "name", "force") if k.startswith(key[1:].lower())), "")
            i += 1
            if full and full != "force" and not colon:
                value, i = args[i] if i < len(args) else "", i + 1
            given[full] = value
        if (given.get("itemtype") or given.get("type") or "").lower() not in ("symboliclink", "junction"):
            return []
        at = "/".join(x for x in (given.get("path"), given.get("name")) if x)
        to = given.get("target") or given.get("value") or ""
    place = resolve(at, here) if at else None
    return [] if place is None else [(place, resolve(to, place.parent) if to else None, True)]


def made_by(w, here):
    """What an ln -s, a mv, a cp that keeps links, a mklink or a New-Item puts in place for the rest of the line (R6): [(the
    place, where what it holds comes from, or None when no script can know, whether it is a link)]. The file system does not
    show it yet when the hook reads the line."""
    cmd = name(w[0])
    if cmd in LINKERS:
        return linked_by(cmd, w[1:], here)
    flags, folder, args = move_words(w[1:])
    if cmd == "cp" and (not flags & COPIES_LINKS or flags & {"L", "--dereference"} or not args or folder is None and len(args) < 2):
        return []
    if cmd == "ln" and "s" not in flags and not any(len(f) > 3 and "--symbolic".startswith(f) for f in flags):
        return []
    if folder is None and len(args) < 2:
        folder = "."  # ln -s <target>: a link of its name, here
    sources, last = (args, folder) if folder is not None else (args[:-1], args[-1])
    place = resolve(last, here)
    if place is None:
        return []
    whole = flags & {"T", "--no-target-directory"} or (cmd == "ln" and flags & {"n", "--no-dereference"} and place.is_symlink())
    inside = folder is not None or len(sources) > 1 or last[-1:] == "/" or (place.is_dir() and not whole)
    out = []
    for source in sources:
        own = Path(source).name
        put = place / own if inside and own not in ("", "..") and not GLOB.search(source) else place
        if cmd == "cp":  # a copied link leads on from its new place; a folder of ours is read as if moved, for the links in it
            held = resolve(source, here)
            if held is None:
                out.append((put, None, True))
                continue
            if not (held.is_symlink() or GLOB.search(source) or judge.lands_in(held, wire.repo_root(here))):
                continue  # what comes from outside is a copy, and goes as one
            if held.is_symlink() and "H" not in flags:
                out.append((put, resolve(os.readlink(held), put.parent), True))
                continue
        base = put.parent if cmd == "ln" and not flags & {"r", "--relative"} else here
        out.append((put, resolve(source, base), cmd == "ln"))
    return out


def landing(path):
    """A path with the folder it is in settled by the file system and its own name kept."""
    return Path(os.path.realpath(str(path.parent)), path.name)


def past(path, put):
    """The parts of a path after the place put, when the path goes to it or through it; else None."""
    put = landing(put)
    for k in range(2, len(path.parts) + 1):
        if path.parts[k - 1] == put.name and landing(Path(*path.parts[:k])) == put:
            return path.parts[k:]
    return None


def through(word, here, made, cmd, above):
    """One word of an act read through what the line made: the same word written from where that leads, or None when the
    word does not reach it. A link's own name, given to rm or unlink, is the link. above: the act takes what is below the word too, so what
    was moved there goes with it."""
    put, source, link = made
    p = resolve(word, here)
    if p is None:
        return None
    glob = GLOB.search(word) is not None
    tail = re.split(r"[\\/]+", word[len(glob_parts(word)[0]):]) if glob else []
    rest = past(p, put)
    if rest is None and not above:
        return None
    if rest is None:  # not in it: a glob may pick it on the way, and a removal from above takes what was moved below
        try:
            below = landing(put).relative_to(os.path.realpath(str(p))).parts
        except ValueError:
            return None
        if "**" in tail:
            tail = tail[tail.index("**") + 1:]
        elif all(not GLOB.search(t) and t == b or GLOB.search(t) and picker(t, dot=True)(b)
                 for t, b in zip(tail, below)):  # noqa: B905 - the shorter of the two decides
            tail = tail[len(below):]
        else:
            return None
        if link and not any(tail):
            return None  # it takes the link, not what the link leads to
        rest = ()
    elif link and not rest and not glob and word[-1:] != "/" and cmd in ("rm", "unlink"):
        return None
    if source is None:
        return "$"  # a word no script can place
    return "/".join([source.as_posix(), *rest, *tail]) + ("/" if word[-1:] == "/" and not glob else "")


def also_named(kind, label, w, here, root, deadline, raised, made):
    """The paths an act names through a link or a move made earlier in its line (R6), beside those act_paths reads from the
    file system as it stands: each reading of its words, and of the folder it runs in, from where what was made leads. A
    move adds only what lands outside this repository or in one nested in it: what it moved inside is still inside."""
    w = words(w[1:]) if name(w[0]) in ("sudo", "doas") else w
    readings, out = [(tuple(w), here, False)], []
    for one in reversed(made):
        for run, at, _ in list(readings):
            inner = past(at, one[0]) if at is not None else None
            there = at if inner is None else one[1].joinpath(*inner) if one[1] is not None else None
            cmd, clean = name(run[0]), run.index("clean") if name(run[0]) == "git" and "clean" in run else len(run)
            new = [through(a, at, one, cmd, cmd != "git" or i > clean) if a[:1] != "-" else None for i, a in enumerate(run[1:], 1)]
            if clean < len(run) and not one[2] and not clean_args(run[clean + 1:])[1]:
                new.append(through(".", at, one, "git", True))  # it names no folder: it cleans the one it runs in
            if inner is None and not any(new):
                continue
            read = (run[0], *(n or a for n, a in itertools.zip_longest(new, run[1:]) if n or a))
            if len(readings) >= MADE_MAX:
                return [None]
            readings.append((read, there, one[2]))
    for run, at, link in readings[1:]:
        paths = [None] if at is None else act_paths(kind, label, list(run), at, root, deadline, raised) or []
        out += [p for p in paths if link or p is None or p != judge.ALL and judge.is_absolute_path(judge.relative(p, root))]
    return list(dict.fromkeys(out))


TOLD = {"echo", "printf"}  # what a $( ) prints into one of these, or into a FOO=, names no path of another command
STEERS = re.compile(r"\s*(?:printf\s+-|(?:export\s+)?(?:HOME|PATH|IFS|GLOBIGNORE|SHELLOPTS|BASHOPTS)=)")  # but these move what is read
INERT = re.compile(r"""'[^']*'|"(?:[^"`\\$]|\\.|\$(?!\())*"|\\[^\n]|\$(?![('"])|[^\s;&|<>()`"'\\$#{}]""", re.S)
FLAT = r"""\$\((?:[^()`"'\\$]|'[^']*'|\$(?!\())*\)"""  # a $( ) that holds no other and no double quote
TELLING = re.compile(FLAT + r"""|"(?:[^"`\\$]|\\.|\$(?!\()|""" + FLAT + ')*"', re.S)


def told_only(text):
    """Whether every $( ) of a line stands where what it prints places nothing (R4): a word of an echo or a printf, or
    the value of an assignment that stands alone, after an export or not. Read from the line's start in one pass; what this reader does
    not know (a backtick, a group, a redirect, a comment, a nested $( )) ends it with a no, so the line's acts ask."""
    i, start, told = 0, 0, False
    while i <= len(text):
        if i == len(text) or text[i] in ";&|\n":
            command = text[start:i]
            if told and (STEERS.match(command) or command.split()[0] not in TOLD and not alone(command)):
                return False
            i, told = i + 1, False
            start = i
            continue
        found = re.compile(r"[^\S\n]+").match(text, i) or INERT.match(text, i)
        if not found:
            found, told = TELLING.match(text, i), True
            if not found:
                return False
        i = found.end()
    return True


def alone(command):
    """Whether a command is one assignment and nothing after it: FOO=$(...), its value one word."""
    m = re.match(r"\s*(?:export\s+)?[A-Za-z_]\w*=", command)
    i = m.end() if m else 0
    while m and i < len(command) and not command[i].isspace():
        found = INERT.match(command, i) or TELLING.match(command, i)
        if not found:
            return False
        i = found.end()
    return bool(m) and not command[i:].strip()


CD_GOES_ON = re.compile(r";|\|\||\n|(?<!&)&(?!&)")  # what runs the next command though a cd failed: anything but &&


def cd_unsure(text, target, there):
    """Whether a cd may leave the shell in a folder this reader does not know (QA-station-make-04 V6): into a folder that
    does not exist, on a line that goes on when a command fails; or by a relative name while CDPATH is set, which may
    send it elsewhere."""
    if ("CDPATH" in text or os.environ.get("CDPATH")) and not re.match(r"[/~.]|[A-Za-z]:", target[0]):
        return True
    return bool(CD_GOES_ON.search(text)) and not os.path.isdir(str(there))


def after_cd(w, text, here, physical):
    """Where a cd, pushd, popd or Push-Location leaves the shell, or None when no script here can know."""
    target = [t for t in operands(w[1:]) if t.lower() != "/d"]  # cmd's cd /d <folder>
    option = cd_mode(w[1:]) if name(w[0]) == "cd" else None
    # a 'cd' inside ( ) ends with it, and which ones those are is more than this reader follows
    if "(" in text or not target or target[0] == "-":
        return None
    there = moved(target[0], here, physical if option is None else option)
    return None if there is None or cd_unsure(text, target, there) else there


def through_alias(w, here, root, aliases):
    """A git command, a sudo's too, with its alias read as what it stands for (guard_push.unaliased): (its words, None, None),
    or, for one a '!' hands to a shell, (its words, that text, the top of the work tree it runs in)."""
    run = words(w[1:]) if w and name(w[0]) in ("sudo", "doas") else w
    if not run or name(run[0]) != "git":
        return w, None, None
    where = git_folder(run[1:], here)
    aliases.update(guard_push.line_aliases(run[1:])[1])
    args, text = guard_push.unaliased(run[1:], str(where or here or root or "."), aliases)
    if text is None:
        return w[:len(w) - len(run) + 1] + args, None, None
    return w, text, wire.repo_root(where) if where else None


def acts(command, cwd, depth=0, root=None, deadline=None, physical=False, makes=True, line=None, made=None,
         raised=False, aliases=None):
    """Every finding with the paths it names: [(kind, label, paths)], nested shells included. A 'cd' moves where the later
    segments of the chain resolve their paths, as bash moves (moved): logically, until the line turns physical mode on
    (shell_mode), and a line this reader cannot place leaves a None for no grant to cover. makes: read a make as
    make_acts does (False: a line make itself ran under -n, whose own output follows; or findings(), which runs nothing).
    line: the whole line a nested shell's text came from, which a make reads for what could change its Makefile first. made:
    the links and moves the line has made so far (made_by), nested shells' among them; raised: the text runs under a sudo.
    aliases: the git aliases the line has set so far; a git alias is read as what it stands for (guard_push.unaliased)."""
    out, here, made, aliases = [], Path(cwd) if cwd else None, [] if made is None else made, {} if aliases is None else aliases
    root = root or here
    text = re.sub(r"\\\r?\n", " ", guard_push.data_only(command))
    line = text if line is None else line
    segs = guard_push.segments(text)
    unplaced = SUBSTITUTION.search(text) and not told_only(text)
    inherits = "SHELLOPTS" in line and "physical" in line  # a shell the line starts takes the mode from it (N17)
    for at, seg in enumerate(segs):
        w = words(seg)
        shell = bool(w) and name(w[0]) in ("bash", "sh")
        started = shell and (inherits or shell_mode(w[1:], False, started=True))
        lifted = raised or any(name(t) in RAISES for t in seg)
        for t in guard_push.fed_texts(segs, at) if depth < 3 else []:  # echo 'rm -rf x' | bash (N21)
            out += acts(t, here, depth + 1, root, deadline, started, makes, line, made, lifted, aliases)
        if depth < 3 and w and any(name(t) == "eval" for t in seg[:len(seg) - len(w)]):
            joined = " ".join(w)  # eval joins its words and runs them as a line: an operator it quoted separates (N23)
            for t in dict.fromkeys((joined, guard_push.unescaped(joined))):
                if len(guard_push.segments(t)) > 1:  # with no operator in it, the words below are that line
                    out += acts(t, here, depth + 1, root, deadline, physical, makes, line, made, raised, aliases)
            for inner in guard_push.segments(joined):  # and it runs in this shell: a set in it stays set (N17), a cd too
                physical = line_mode(inner, physical, text) if name(inner[0]) in ("set", "shopt") else physical
                run = words(inner)
                if run and name(run[0]) in CD_COMMANDS and inner != w:  # when it is the line's own words, it moves below
                    here = after_cd(run, f"{text}\n{joined}", here, physical)
        if depth < 3 and any(name(t) in TEXT_RUNNERS for t in seg[:1] + w[:1] + seg[:len(seg) - len(w)]):
            for t in shell_texts(seg):  # `bash -c make`: one word is a command too (D7), after a '--' too (N3)
                out += acts(t, here, depth + 1, root, deadline, started, makes, line, made, lifted, aliases)
        physical = physical or (started and "<<" in text)  # the heredoc it is fed is read below, line by line
        if w and name(w[0]) in ("set", "shopt"):
            physical = line_mode(w, physical, text)
            continue
        if w and name(w[0]) in CD_COMMANDS:
            here = after_cd(w, text, here, physical)
            continue
        before = seg[:len(seg) - len(w)]
        w, shelled, where = through_alias(w, here, root, aliases)
        if shelled is not None and depth < 3:
            out += acts(shelled, where, depth + 1, root, deadline, False, makes, line, made, lifted, aliases) \
                or ([("install", f"{name(w[0])} git", None)] if name(w[0]) != "git" else [])  # as any other sudo asks
            continue
        each = foreach_text(w[1:]) if depth < 3 and w and name(w[0]) == "git" else None
        if each:  # in every submodule: a repository of its own, which no grant of this one covers
            out += acts(each, None, depth + 1, root, deadline, False, makes, line, made, raised, aliases)
        blind = unplaced or any(name(t) in PLACES_NOTHING or t.split("=")[0] in ("-C", "--chdir") for t in before)
        run = words(w[1:]) if w and name(w[0]) in ("sudo", "doas") else w
        if run and name(run[0]) in MAKERS:
            made += made_by(run, here)
        if makes and run and name(run[0]) == "find":  # once per file found (D7): consent, whatever its words (N2)
            out += [("consent", f"{' '.join(c)[:60]} under find -exec: it runs once per file found, with what no script "
                                "can know, so no Makefile can be checked (skills/station/SKILL.md, Make)", None)
                    for c in find_execs(run) if runs_make(c)][:1]
            # and on: the find's own -delete, or another -exec, is read below as it would be without the make
        if run and name(run[0]) in MAKES:
            if run is not w:  # sudo make: installing as root still asks, never granted, whatever the recipes hold
                out.append(("install", f"{name(w[0])} {name(run[0])}", None))
            out += make_acts(run, before, here, root, deadline, depth, blind, line) if makes else []
            continue
        f = classify_words(w)
        if f:
            paths = act_paths(f[0], f[1], w, here, root, deadline, raised)
            more = also_named(f[0], f[1], w, here, root, deadline, raised, made) if made and paths is not None and root else []
            paths = (paths or [judge.ALL]) + more if more else paths
            out.append((f[0], f[1], [None] if blind and paths is not None else paths))
    if GIT_MOVED.search(text):
        out = [(k, lbl, [None] if lbl.startswith("git ") and ps is not None else ps) for k, lbl, ps in out]
    return out


def findings(command, depth=0):
    """Every finding in a command, nested shells included: [(kind, label)]. It runs nothing, so a make is not read."""
    return [(k, lbl) for k, lbl, _ in acts(command, None, depth, makes=False)]


# ---------- make: the Makefile is code; read it only once the Regent ratified it -----------------------------------

MAKES = {"make", "gmake"}
MAKE_VALUE = set("CfIoWE")  # GNU make's short options whose value is the rest of the word or the next word
MAKE_NUMBER = set("jl")     # and those whose number is optional: glued, or the next word when it is one
MAKE_GLUED = set("O")       # and -O, whose type is only ever glued (-Otarget): never the next word (D11)
MAKE_LONG = {"--directory": "C", "--file": "f", "--makefile": "f", "--include-dir": "I", "--old-file": "o",
             "--assume-old": "o", "--what-if": "W", "--new-file": "W", "--assume-new": "W", "--eval": "E",
             "--environment-overrides": "e", "--jobs": "j", "--load-average": "l", "--max-load": "l",
             "--output-sync": "O", "--version": "v", "--help": "h"}  # read as getopt_long reads them: a unique prefix names the option
MAKE_PAST = {"e": "-e lets the environment override what the Regent ratified",
             "E": "--eval adds Makefile text nobody ratified",
             "I": "-I can change which file an include reads"}
ONESHELL = re.compile(r"(?m)^[^#\n]*\.ONESHELL\b")  # named anywhere: in a list of targets, or in a variable that names one (V4)
CONDITIONAL = re.compile(r"\s*(?:ifn?eq|ifn?def|else|endif)\b")  # make's own lines, which do not end a recipe
TARGET_WORD = re.compile(r"[\w./%+@:,=~-]+")  # a target make can put in a recipe line and the shell reads as one plain word
REDIRECTION = re.compile(r"\d*(?:<<<|<>|<<?|>>|>\||>)(.*)$")  # a word that opens as a redirect: the shell's, not make's
CD_WORD = re.compile(r"(?:^|[;&|(\s])(?:cd|pushd|popd|chdir)(?=$|[\s;&|)])")


class Recipe(str):
    """The label of an act read from a make recipe. goal names the Makefile and the targets, so the Judge's offer can
    count the asks of one target in a session; shown, it reads 'make clean'."""

    def __new__(cls, text, goal, shown):
        label = super().__new__(cls, text)
        label.goal, label.shown = goal, shown
        return label


def unredirected(args):
    """make's own words: the redirects the shell takes out of the line left aside, each with the file it names."""
    out, i = [], 0
    while i < len(args):
        m = REDIRECTION.match(args[i])
        i += 1 if not m or m.group(1) else 2
        if not m:
            out.append(args[i - 1])
    return out


def make_args(args):
    """GNU make's own reading of its words: {dirs, files, targets, assigns, past (letters of MAKE_PAST), info}. A word
    holding '=' is a variable it sets; '--' ends the options; -v and -h read no Makefile (info). -j and -l take their
    number glued, or as the next word when that is a number, as GNU make reads them."""
    out = {"dirs": [], "files": [], "targets": [], "assigns": [], "past": [], "info": False}
    i, ended = 0, False
    while i < len(args):
        word, i = args[i], i + 1
        if ended or word == "-" or not word.startswith("-"):
            out["assigns" if "=" in word else "targets"].append(word)
            continue
        if word == "--":
            ended = True
            continue
        letters = []  # (option letter, its value)
        if word.startswith("--"):
            given, glued, value = word.partition("=")
            found = [o for o in MAKE_LONG if o.startswith(given)]
            letter = MAKE_LONG.get(given) or (MAKE_LONG[found[0]] if len(found) == 1 else None)
            letters = [(letter, value)] if letter else []
        else:
            rest = word[1:]
            while rest:
                letter, rest = rest[0], rest[1:]
                letters.append((letter, rest if letter in MAKE_VALUE | MAKE_NUMBER | MAKE_GLUED else ""))
                if letter in MAKE_VALUE | MAKE_NUMBER | MAKE_GLUED:
                    glued = bool(rest)
                    break
            else:
                glued = True
        for letter, value in letters:
            if letter in MAKE_VALUE and not glued and i < len(args):
                value, i = args[i], i + 1
            elif letter in MAKE_NUMBER and not glued and i < len(args) and re.fullmatch(r"\d+(?:\.\d+)?", args[i]):
                i += 1
            if letter == "C":
                out["dirs"].append(value)
            elif letter == "f":
                out["files"].append(value)
            out["past"] += [letter] if letter in MAKE_PAST else []
            out["info"] = out["info"] or letter in "vh"
    return out


def find_execs(run):
    """The commands a find runs: the words after each -exec, -execdir, -ok or -okdir, up to its ';' or '+'."""
    out = []
    for i, a in enumerate(run):
        if a in FIND_EXEC:
            cmd = []
            for t in run[i + 1:]:
                if t in (";", "\\;", "+", "\\"):
                    break
                cmd.append(t)
            out.append(cmd)
    return out


def shell_texts(tokens):
    """The words a shell in these tokens runs as command text: the one after its -c, a '--' skipped (N3), and any word
    holding a space."""
    for i, t in enumerate(tokens[1:], 1):
        after_c = SHELL_C.fullmatch(tokens[i - 1]) or (tokens[i - 1] == "--" and i >= 2 and SHELL_C.fullmatch(tokens[i - 2]))
        if t == "--" and SHELL_C.fullmatch(tokens[i - 1]):
            continue
        if " " in t or after_c:
            yield t


def runs_make(tokens, depth=0):
    """Whether these words run a make: directly, after env, sudo and the like, or in a shell's command text (N3)."""
    w = words(tokens)
    w = words(w[1:]) if w and name(w[0]) in ("sudo", "doas") else w
    if w and name(w[0]) in MAKES:
        return True
    if depth < 3 and any(name(t) in SHELLS for t in tokens[:1] + w[:1]):
        return any(runs_make(seg, depth + 1) for t in shell_texts(w or tokens) for seg in guard_push.segments(t))
    return False


def make_acts(w, before, here, root, deadline, depth, blind, line=""):
    """A make, read as the Regent ratified it (skills/station/SKILL.md, "Make"). Q2: on a Makefile unratified or STALE, or
    one make would read past what was ratified, it asks as consent, which no grant covers; with no Makefile to read it
    passes. Q1: on a ratified one, each recipe line `make -n` prints is read as if typed in its folder (recipe_acts)."""
    opts = make_args(unredirected(w[1:]))
    if opts["info"]:
        return []  # make --version, make --help: no Makefile is read
    shown = f"{name(w[0])} {' '.join(opts['targets']) or '(its default goal)'}"

    def consent(why):
        return [("consent", f"{shown}: {why}", None)]

    where = here
    for d in opts["dirs"]:
        where = resolve(d, where) if where is not None and d else None
    words_ = opts["targets"] + opts["files"] + opts["dirs"]
    if blind or where is None or any(re.search(r"[$`]", t) for t in words_) or "-" in opts["files"]:
        return consent("a folder, a file or a word no script can know, so no Makefile can be checked; make runs what it "
                       "reads (skills/station/SKILL.md, Make)")
    odd = next((t for t in opts["targets"] if not TARGET_WORD.fullmatch(t)), None) \
        or next((t for t in w[1:] if REDIRECTION.match(t) and re.search(r"['\"\\]\d*[<>]", line)), None)  # '>x' may be a target
    if odd:
        return consent(f"the target {odd[:40]!r} holds a character the shell reads as its own: a recipe that hands its "
                       "target on ($@, $*) would run it, even while the hook reads the recipes")
    if not Path(where).is_dir():
        return []  # make stops: no such folder
    files = [resolve(f, where) for f in opts["files"]] or [station.makefile(Path(where))]
    files = [f for f in files if f is not None and Path(f).is_file()]
    if not files:
        return []  # no Makefile to read: as today
    repo = wire.repo_root(Path(where))
    state, _, fp = station.ratification(repo)
    ratified = Path(os.path.realpath(str(repo / fp["file"]))) if fp else None
    review = "review: station.py ratify; the Regent ratifies with 'ratify makefile' (skills/station/SKILL.md, Make)"
    if state != "ratified":
        why = {"STALE": "changed since the Regent ratified it", "dynamic": "has a dynamic include, so it cannot be ratified"}
        return consent(f"{fp['file'] if fp else files[0]} is {state or 'unratified'}"
                       f"{': ' + why[state] if state in why else ' on this machine'}; make runs what it reads "
                       f"($(shell ...) even under -n), so only the Regent's yes runs it ({review})")
    other = [f for f in files if Path(os.path.realpath(str(f))) != ratified]
    if other:
        return consent(f"{other[0]} is not the Makefile the Regent ratified ({ratified}); make runs what it reads ({review})")
    if os.path.realpath(str(where)) != station.repo_key(repo):
        return consent(f"make would run in {os.path.relpath(str(where), str(repo))}, not the repository's root: a relative "
                       "include resolves where make runs, and the fingerprint read every include from the root, so what "
                       f"make would read there is not what was ratified ({review})")
    if opts["past"]:
        return consent(MAKE_PAST[opts["past"][0]])
    if opts["assigns"] or any(ASSIGNMENT.match(t) for t in before):
        return consent("a variable set for make changes what the ratified Makefile runs, and the hook does not run it to "
                       "see: set it in the Makefile and ratify that, or ask the Regent")
    changed = line_changes(line, [fp["file"], *fp["includes"]])
    if changed:
        return consent(changed)
    if any(os.environ.get(v) for v in station.MAKE_ENV_DROP):
        return consent(f"{', '.join(v for v in station.MAKE_ENV_DROP if os.environ.get(v))} set in the environment: make "
                       "would read more than the Regent ratified")
    make = station.make_cmd()
    if not make or not station.make_version(make):
        return consent("no GNU make here to read its recipes with (only GNU make is read)")
    if "/" in w[0] and os.path.realpath(w[0]) != os.path.realpath(make[0]):
        return consent(f"{w[0]} is not the GNU make on PATH ({make[0]}): what it runs is not read")
    if depth >= 3:
        return consent("a make inside a make inside a make: not read deeper")
    tails = make_line_tails(ratified.parent, fp)
    if tails:
        file, n, text = tails[0]
        return consent(f"{file}:{n} holds $(MAKE) beside another command, a substitution or a make reference, or in a "
                       f".ONESHELL recipe with another line ('{text[:60]}'): make runs such a line whole even under -n, so "
                       f"the hook does not read this Makefile with make -n ({review})")
    try:
        return recipe_acts(make, ratified, Path(where), opts["targets"], shown, root, deadline, depth)
    except OutOfTime:
        return consent(f"its recipes were not read: reading them (make -n) ran out of the line's "
                       f"{max(judge.WALK_SECONDS, 0):g} s")


LINE_READERS = {"cat", "type", "less", "more", "head", "tail", "grep", "egrep", "fgrep", "rg", "wc", "ls", "dir", "stat",
                "diff", "cmp", "sha256sum", "sha1sum", "md5sum", "cksum", "b2sum", "shasum", "echo", "printf", "test", "[",
                "[[", "true", "false", ":", "realpath", "readlink", "basename", "dirname", "cut", "tr", "od", "hexdump",
                "strings", "nl", "tac", "column", "jq", "pwd", "which", "get-content", "gc", "select-string", "sls",
                "test-path", "exit", "sleep", "wait", "date", "unset", "shift", "set", "declare", "typeset", "local",
                "readonly", "for", "fi", "done", "esac", "{", "}"}  # write nothing, whatever their words (N1)
NAMED_WRITERS = {"mkdir", "touch", "tee", "cp", "mv", "ln", "install", "rm", "rmdir"}  # write only the files they name
BACKS_UP = {"cp", "mv", "ln", "install"}  # and those that also write a backup the line does not name (W5)
BACKUP = re.compile(r"-[A-Za-z]*[bS].*|--b.*|--su.*")  # -b, -S<suffix> in any short cluster, --backup, --suffix
FIND_WRITES = {"-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fprint0", "-fprintf", "-fls"}
SED_READING = set("nErsuz")  # sed's own options that only read; e takes the script
SED_LONG = {"--quiet", "--silent", "--regexp-extended", "--posix", "--debug", "--null-data", "--separate", "--unbuffered",
            "--sandbox", "--expression"}
RG_RUNS = ("--pre", "--hostname-bin")  # rg's options that run a program (QA-station-make-03 W4)
SED_PLAIN = set("=dDgGhHnNpPxzF")  # sed commands that take nothing
SED_NUMBER = set("lLqQ")          # and those that take an optional number
SED_LABEL = set("btTv:")          # and those that take a label (or a version) up to a blank, a ';', a '}' or a newline
SED_REST = set("aicrR")           # and those whose text, or the file they read, runs to the end of the line
LITERAL = "\x01"                  # a $ the shell does not expand (in single quotes, after a backslash): text (W2)
AWK_RUNS = re.compile(r"[>|`]|\bsystem\b|@load")  # awk's ways to write a file or run a command
SHELL_TEXT = re.compile(r"-[A-Za-z]*c[A-Za-z]*|/c|-command", re.I)  # bash -c, sh -lc, cmd /c, pwsh -Command
REDIRECT = re.compile(r"(?:<>|>[>|]?)([^<>]*)")  # each redirect that writes in a word: a <> opens its file for writing too (V8)
PLAIN_EXPANSION = re.compile(r"\$\{[^\"'`{}$\\\s]*\}|\$\([^\"'`()$\\#]*\)|`[^\"'`$\\#]*`")  # one that holds no quote or nesting
COMMENT_AFTER = tuple(" \t\n;&|(")  # what a # must follow to open a comment


def redirects(seg):
    """The file every redirect that writes in these tokens names: glued to it, or the next token."""
    for i, tok in enumerate(seg):
        for m in REDIRECT.finditer(tok):
            target = m.group(1) or (seg[i + 1] if m.end() == len(tok) and i + 1 < len(seg) else "")
            if target and not target.startswith("&"):
                yield target


def literal_dollars(text):
    """The text with every $ the shell would not expand (inside single quotes, or after a backslash) made LITERAL, so a
    $ left in a word is one the shell expands (QA-station-make-03 W2). Read as bash reads quotes, on the safe side: a
    $ in a $'...' string, and one this reader does not follow, stays a $ and asks. It does not follow a ${ },
    backticks, or a $( ) inside "...", that holds a quote of its own: from there on every $ stays one (QA-station-make-04 V1)."""
    out, i, n, quote, dollar = [], 0, len(text), None, False
    while i < n:
        c, was, dollar = text[i], dollar, False  # was: an unquoted $ just before, so a ' after it opens a $'...'
        if quote != "'" and (text.startswith("${", i) or c == "`" or quote == '"' and text.startswith("$(", i)) \
                and not PLAIN_EXPANSION.match(text, i):
            out.append(text[i:])
            break
        if quote == "'":
            quote = None if c == "'" else quote
            out.append(LITERAL if c == "$" else c)
        elif c == "\\" and i + 1 < n:  # outside single quotes a backslash makes the next character text
            out.append(c + (LITERAL if text[i + 1] == "$" and quote != "$'" else text[i + 1]))
            i += 1
        elif quote:  # in "..." or $'...', which a backslash above does not close
            quote = None if c == quote[-1] else quote
            out.append(c)
        elif c == "#" and (not out or out[-1] in COMMENT_AFTER):  # an escaped blank is one item with its backslash: text
            end = text.find("\n", i)
            end = n if end < 0 else end
            out.append(text[i:end])  # a comment: its quotes open nothing
            i = end
            continue
        else:
            quote = ("$'" if c == "'" and was else c) if c in "'\"" else None  # $"..." is a "..." string
            dollar = c == "$" and not was  # $$ is the shell's own number: it opens nothing
            out.append(c)
        i += 1
    return "".join(out)


def text_of(word):
    """A word as the line wrote it, its LITERAL marks read back as $."""
    return word.replace(LITERAL, "$")


def shell_text(w):
    """The command text a shell runs (bash -c, sh -lc, cmd /c, pwsh -Command): the word after that option among its
    leading options, or None when it runs a script or reads its input instead."""
    i = 1
    while i < len(w):
        t, i = w[i], i + 1
        if SHELL_TEXT.fullmatch(t) and (t[:2] != "--"):
            i += i < len(w) and w[i] == "--"  # bash -c -- make: the text is the word after the '--' (N3)
            return w[i] if i < len(w) else None
        if t in ("-o", "+o", "-O", "+O", "--rcfile", "--init-file"):
            i += 1
        elif not t.startswith(("-", "+")) or t in ("-", "--"):
            return None
    return None


def line_segments(line, depth=0):
    """Every segment of a line, the text a shell in it runs included: (its tokens, the words it runs), the words None
    for a shell whose command text is read in its place. The line comes marked by literal_dollars; a nested line is
    marked again from its own quotes, since that shell or eval reads them again."""
    for seg in guard_push.segments(line):
        w = words(seg)
        w = words(w[1:]) if w and name(w[0]) in ("sudo", "doas") else w
        shell = depth < 3 and any(name(t) in SHELLS for t in seg[:1] + w[:1])
        if depth < 3 and w and any(name(t) == "eval" for t in seg[:len(seg) - len(w)]):
            yield seg, None  # eval joins its words and runs them as a line: read that line in its place (N7)
            yield from line_segments(literal_dollars(text_of(" ".join(w))), depth + 1)
            continue
        yield seg, (None if shell and w and shell_text(w) is not None else w)
        if shell:
            for t in shell_texts(w):
                yield from line_segments(literal_dollars(text_of(t)), depth + 1)


GIT_RUNS_GLOBAL = ("-c", "--config-env", "--exec-path")  # git's global options that name a program for it to run (W3)
GIT_RUNS_LONG = ("--open-files-in-pager", "--ext-diff")   # and its verbs' options that run one, read as git reads a prefix


def git_reads(args):
    """git with a verb that reads or records (GIT_READS), its global options skipped, and no option that names a program
    to run or a file to write: a global -c, --config-env or --exec-path; -O or --open-files-in-pager; --ext-diff;
    --output (QA-station-make-03 W3). What the repository's own configuration makes these verbs run is a stated limit."""
    j = 0
    while j < len(args) and args[j].startswith("-"):
        if args[j].startswith(GIT_RUNS_GLOBAL):
            return False
        j += 2 if args[j] in guard_push.GIT_VALUE_OPTS else 1
    if j >= len(args) or args[j] not in GIT_READS:
        return False
    for a in args[j + 1:]:
        if a == "--":
            break
        opt = a.split("=", 1)[0]
        if opt.startswith("--output") or (len(opt) >= 3 and any(o.startswith(opt) for o in GIT_RUNS_LONG)) \
                or (a[:1] == "-" and a[1:2] != "-" and "O" in a):
            return False
    return True


def option(word):
    """A word as the command reads it when it is an option once its backslashes are out (\\-i, --pr\\e=x), else as written: a
    sed script or a pattern keeps its own (QA-station-make-04 V3)."""
    bare = re.sub(r"\\(.)", r"\1", word)
    return bare if bare.startswith("-") else word


def sed_acts(script):
    """Whether a sed script writes or runs (a w, W or e command after any address, a w or e flag on an s in any
    delimiter), or is one sed would not read: read command by command as GNU sed reads it (QA-station-make-03 W2)."""
    s, n = script, len(script)

    def blank(i):
        while i < n and s[i] in " \t":
            i += 1
        return i

    def digits(i):
        while i < n and s[i].isdigit():
            i += 1
        return i

    def closed(i, d):  # past the delimiter d that closes a regex or a replacement, or None
        while i < n and s[i] != d:
            i += 2 if s[i] == "\\" else 1
        return i + 1 if i < n else None

    def address(i):  # past one address, i itself when there is none, or None
        if i < n and s[i].isdigit():
            i = digits(i)
            return digits(i + 1) if i < n and s[i] == "~" else i
        if i < n and s[i] == "$":
            return i + 1
        if i < n and s[i] in "/\\":
            if s[i] == "\\" and (i + 1 >= n or s[i + 1] == "\n"):
                return None
            i = closed(i + 2, s[i + 1]) if s[i] == "\\" else closed(i + 1, "/")
            while i is not None and i < n and s[i] in "IM":
                i += 1
        return i

    i = 0
    while True:
        while i < n and s[i] in " \t\n;":
            i += 1
        if i >= n:
            return False
        if s[i] == "#":
            j = s.find("\n", i)
            i = n if j < 0 else j
            continue
        j = address(i)
        if j is None:
            return True
        if j != i:
            j = blank(j)
            if j < n and s[j] == ",":
                j = blank(j + 1)
                k = digits(j + 1) if j < n and s[j] in "+~" else address(j)
                if k is None or k == j:
                    return True
                j = k
        i = blank(j)
        while i < n and s[i] == "!":
            i = blank(i + 1)
        if i >= n:
            return True  # an address with no command
        c, i = s[i], i + 1
        if c in "ewW":
            return True
        if c == "{":
            continue  # what it opens needs no ';' before it
        if c == "}" or c in SED_PLAIN:
            pass
        elif c in SED_NUMBER:
            i = digits(blank(i))
        elif c in SED_LABEL:
            i = blank(i)
            while i < n and s[i] not in " \t;}\n":
                i += 1
            continue  # what follows a blank is the next command, with no ';' between (QA-station-make-04 V2)
        elif c in SED_REST:
            while i < n and s[i] != "\n":
                i += 2 if s[i] == "\\" else 1
        elif c in "sy":
            if i >= n or s[i] in "\n\\":
                return True
            d = s[i]
            i = closed(i + 1, d)
            i = closed(i, d) if i is not None else None
            if i is None:
                return True
            while c == "s" and i < n and (s[i] in "gpiImM" or s[i].isdigit()):
                i += 1
            if c == "s" and i < n and s[i] in "ewW":
                return True
        else:
            return True  # a command sed does not have
        i = blank(i)
        if i < n and s[i] not in ";\n}#":
            return True


def sed_reads(args, names):
    """sed with only its reading options and scripts that name no protected file, hold no $ the shell expands, and
    write or run nothing as sed reads them (sed_acts; under --sandbox sed refuses to)."""
    scripts, files, given, sandbox, i = [], [], False, False, 0
    while i < len(args):
        a, i = args[i], i + 1
        if a == "--":
            files += args[i:]
            break
        if a.startswith("--"):
            opt, glued, value = a.partition("=")
            if opt not in SED_LONG:
                return False
            sandbox = sandbox or opt == "--sandbox"
            if opt == "--expression":
                given = True
                scripts.append(value if glued else (args[i] if i < len(args) else ""))
                i += 0 if glued else 1
            continue
        if a.startswith("-") and a != "-":
            for j, letter in enumerate(a[1:], 1):
                if letter == "e":
                    given = True
                    scripts.append(a[j + 1:] or (args[i] if i < len(args) else ""))
                    i += 0 if a[j + 1:] else 1
                    break
                if letter not in SED_READING:
                    return False  # -i in any cluster, -f, -l, a word holding $, ...
            continue
        files.append(a)
    if not given and files:
        scripts.append(files.pop(0))
    if any("$" in t for t in scripts + files):
        return False  # a variable may hold any option or script (W2)
    scripts = [text_of(t) for t in scripts]
    return not any(n in t for t in scripts for n in names) and (sandbox or not sed_acts("\n".join(scripts)))


def awk_reads(args):
    """awk with only -F and -v and a program that writes and runs nothing, the program and files holding no $ the shell
    expands (a variable may hold any option or program: W2)."""
    program, files, i = None, [], 0
    while i < len(args):
        a, i = args[i], i + 1
        if program is None and a.startswith("-") and a not in ("-", "--"):
            if a in ("-F", "-v"):
                i += 1
            elif a[:2] not in ("-F", "-v"):
                return False  # -f, -i (inplace), -l, -E, ...
            continue
        if program is None and a == "--":
            continue
        if program is None:
            program = a
        else:
            files.append(a)
    return program is not None and not AWK_RUNS.search(program) and not any("$" in f for f in [program, *files])


AWKS = {"awk", "gawk", "mawk", "nawk"}
OPTION_READERS = {"find", "git", "sed", "rg"} | AWKS  # readers only as long as no option of theirs writes or runs
DECLARES = {"declare", "typeset", "local", "readonly"}  # the shell's builtins that assign the names they are given


def assigned(words_):
    """The names these words assign (NAME=value), as the shell's grammar or a declare reads them."""
    return [t.split("=", 1)[0] for t in words_ if ASSIGNMENT.match(t)]


def printf_var(args):
    """The name printf -v assigns, as a list: [] when it assigns none."""
    for i, a in enumerate(args):
        if a == "-v" and i + 1 < len(args):
            return [args[i + 1]]
        if a.startswith("-v") and len(a) > 2:
            return [a[2:]]
        if a == "--" or not a.startswith("-"):
            break
    return []


def reaches_make(var):
    """Whether assigning this variable on the line reaches make and its recipes without an export: PATH, which every
    shell exports, or a variable the environment already exports (QA-station-make-03 W6)."""
    return var == "PATH" or var in os.environ


def reaches(var, shown):
    return f"'{shown}' sets or unsets {var}, which the environment exports, so it reaches make and every recipe after it as an " \
           "export would, as a variable set before make does: the hook does not run the line to see"


def line_changes(line, fingerprinted):
    """Why a line could change a fingerprinted file, or export what make reads, around its make; None when it cannot
    (QA-station-make-01 D2, D3; QA-station-make-02 N1). The hook fingerprints the Makefile before the line runs, so
    whatever the line writes first is text nobody read. Read by rule, not by a list of writers: beside the make, every
    other command must be a known reader (LINE_READERS; find, git, sed and awk in their reading forms), a writer of only
    the files it names (NAMED_WRITERS) when none of them is fingerprinted, a make or a cd; anything else asks. A
    redirect into a fingerprinted file, or into a word holding $, asks; so does an export. A file named GNUmakefile,
    makefile or Makefile is protected as a fingerprinted one is: make would read a new one in place of the one ratified
    (QA-station-make-03 W1). An assignment to PATH or to a variable the environment exports asks as an export does,
    and a reader or writer with a variable set before it asks (W6). Read on the safe side: by
    name only, wherever it lands, and anywhere on the line (a loop runs a later command before the next make)."""
    names = {os.path.basename(f) for f in fingerprinted} | set(station.MAKEFILE_NAMES)  # make reads a new one first (W1)
    folders = {part for f in fingerprinted for part in Path(f).parts[:-1] if part not in ("", ".", "..", "/")}

    def hits(word):
        word = text_of(word)
        for form in dict.fromkeys((word, re.sub(r"\\(.)", r"\1", word))):  # Make\file names Makefile, as bash reads it (W5)
            base = os.path.basename(form.split("=", 1)[-1].rstrip("/\\"))
            found = next((n for n in sorted(names | folders) if base and fnmatch.fnmatchcase(n, base)), None)
            if found:
                return found
        return None

    for seg, w in line_segments(literal_dollars(line)):
        for target in redirects(seg):
            if "$" in target or hits(target):
                return f"the line writes {hits(target) or text_of(target)} before or while make reads it, and the hook fingerprinted " \
                       "the Makefile before the line ran: what make would read is not what was ratified"
        if w is not None and any(name(t) == "env" for t in seg) and any(re.match(r"-\w*S|--sp", option(t)) for t in seg):
            return f"'{text_of(' '.join(seg))[:60]}' gives env a command line as one word (-S), which this reader does not " \
                   "read: it may change a fingerprinted file before make reads it"
        if w is not None and not w:  # a line of assignments only: they stay set for the make after it (W6)
            var = next((v for v in assigned(seg) if reaches_make(v)), None)
            if var:
                return reaches(var, text_of(" ".join(seg))[:60])
        if not w:
            continue
        cmd, args, typed = name(w[0]).lower(), [option(a) for a in w[1:]], w[1:]
        before = [name(t) for t in seg[:len(seg) - len(w)]]
        shown = text_of(" ".join(w))[:60]
        own = next((n for n in before if n in WRITES_ITSELF
                    or n == "time" and any(option(t).startswith(("-o", "--o")) for t in seg[:len(seg) - len(w)])), None)
        if own:
            return f"'{own}' before '{shown}' may write a file of its own, or run it more than once, before make reads the " \
                   "Makefile: the hook fingerprinted it before the line ran"
        if cmd in MAKES or cmd in CD_COMMANDS or (cmd.isdigit() and not args):  # a lone digit: what is left of 2>&1
            continue
        if cmd in DECLARES and any(re.fullmatch(r"-\w*n\w*", a) for a in args):
            return f"'{shown}' makes a name reference, which may point at PATH or a variable the environment exports: " \
                   "an assignment through it reaches make as an export would"
        var = next((v for v in (assigned(args) if cmd in DECLARES else printf_var(args) if cmd == "printf"
                                else args[:1] if cmd == "for" else args if cmd == "unset" else [])  # for PATH in ... (V7)
                    if reaches_make(v)), None)
        if var:
            return reaches(var, shown)
        if any(ASSIGNMENT.match(t) for t in seg[:len(seg) - len(w)]):
            return f"'{shown}' runs with a variable set before it, which can make a reader or a writer run a program " \
                   "(PATH, GIT_EXTERNAL_DIFF, LESSOPEN): what it does before make reads is not what its words say"
        if (cmd == "export" and any(not a.startswith("-") for a in args)) or cmd == "setenv" \
                or (cmd in ("declare", "typeset", "local") and any(re.fullmatch(r"-\w*x\w*", a) for a in args)) \
                or (cmd == "set" and (any(re.fullmatch(r"-\w*a\w*", a) for a in args) or "allexport" in args)):
            return f"'{shown}' exports a variable make reads, as a variable set before it would: the hook " \
                   "does not run the line to see"
        if (cmd in LINE_READERS and not (cmd == "rg" and any(a.startswith(RG_RUNS) or "$" in a for a in args))) \
                or (cmd == "find" and not any(a in FIND_WRITES or "$" in a for a in args)) \
                or (cmd == "git" and git_reads(args) and not any("$" in a for a in args)) \
                or (cmd == "sed" and all(sed_reads(a, names) for a in (args, typed))) \
                or (cmd in AWKS and all(awk_reads(a) for a in (args, typed))):
            if "xargs" in before and cmd in OPTION_READERS:
                return f"'{shown}' gets words from xargs, which may be an option that makes it write or run a program: " \
                       "what it does before make reads is not what its words say"
            continue
        if cmd in NAMED_WRITERS and not (cmd == "cp" and any(re.fullmatch(r"-\w*[rRa]\w*", a) or a in ("--recursive", "--archive")
                                                           for a in args)):
            named = next((hits(a) for a in args if hits(a)), None)
            if named:
                return f"'{shown}' names {named}, a fingerprinted file, before or while make reads it: what make " \
                       "would read is not what was ratified"
            if cmd in BACKS_UP and any(BACKUP.fullmatch(a) for a in args):
                return f"'{shown}' makes a backup, whose name the line does not write out and which may be a protected " \
                       "file, before make reads it: what make would read is not what was ratified"
            if any("$" in a for a in args) or "xargs" in before:
                return f"'{shown}' writes a file no script can name ($, xargs), which may be a fingerprinted one, before " \
                       "make reads it: what make would read is not what was ratified"
            continue
        return f"'{shown}' is no known reader, nor a writer of only the files it names, so it may change a fingerprinted " \
               "file (the Makefile or an include) before make reads it: the hook fingerprinted them before the line ran " \
               "(skills/station/SKILL.md, Make)"
    return None


MAKE_REF = re.compile(r"[$][({]MAKE[)}]")
MAKE_LINE_SAFE = {"true", ":", "for", "done", "fi", "esac", "[", "[[", "test", "exit"}  # the shell's grammar beside $(MAKE)


def make_refs(recipe):
    """Whether a recipe line holds, besides its $(MAKE), what make or the shell expands before the line's make runs: a
    backtick, a $$( or a make reference other than an automatic variable ($@, $<, ...), quoted or not (W7)."""
    if "`" in recipe:
        return True
    i = 0
    while i < len(recipe) - 1:
        if recipe[i] == "$":
            after = recipe[i + 1]
            if after == "$" and recipe[i + 2:i + 3] == "(":
                return True  # the shell's own $( ... ), which runs before the make
            if after not in "$@<^+*?|%":
                return True  # $(X), ${X}, $X: make puts its value in the line, and it may hold a substitution
            i += 1
        i += 1
    return False


def oneshell_tails(texts, prefixes):
    """[(file, line number, text)] of every recipe that, under .ONESHELL, holds $(MAKE) and any other line: make runs the
    whole recipe as one line, so make -n would run all of it (QA-station-make-03 W7)."""
    out = []
    for file, text in texts:
        group = []
        for n, line in [*station.logical_lines(text), (0, "x")]:
            if line[:1] in prefixes:
                group.append((n, line[1:]))
                continue
            if not line.strip() or line.lstrip().startswith("#") or CONDITIONAL.match(line):
                continue  # a blank line, a comment or a conditional does not end a recipe
            made = [(k, ln) for k, ln in group if MAKE_REF.search(ln)]
            if len(group) > 1 and made:
                out.append((file, made[0][0], " | ".join(ln.strip() for _, ln in group)))
            m = station.TARGET.match(line)
            group = [(n, m.group(2).split(";", 1)[1])] if m and ";" in m.group(2) else []
    return out


def make_line_tails(folder, fp):
    """[(file, line number, text)] of every recipe line in the ratified Makefile and its includes that holds $(MAKE)
    beside a redirect or a command other than a make, a cd or the shell's grammar (QA-station-make-02 N5), or beside a
    substitution or a make reference (make_refs); and under .ONESHELL every recipe holding $(MAKE) and another line
    (QA-station-make-03 W7). make runs a line holding $(MAKE) whole even under -n, with only the $(MAKE) word made a
    no-op here, so reading such a line would run the rest of it: the hook asks instead of calling make -n on that
    Makefile."""
    out, texts = [], [(f, station.read(folder, f) or "") for f in [fp["file"], *fp["includes"]]]
    prefixes = {"\t"} | {m.group(1) for _, t in texts for _, ln in station.logical_lines(t)
                         for m in [station.RECIPE_PREFIX.match(ln)] if m}
    if any(ONESHELL.search(t) for _, t in texts):
        out += oneshell_tails(texts, prefixes)
    for file, text in texts:
        for n, line in station.logical_lines(text):
            if not MAKE_REF.search(line):
                continue
            if line[:1] in prefixes:
                recipe = line[1:]
            else:
                m = station.TARGET.match(line)
                if not m or ";" not in m.group(2):
                    continue  # no recipe: make sets no recursive flag on it
                recipe = m.group(2).split(";", 1)[1]
            typed = MAKE_REF.sub("make", recipe.lstrip(" \t@+-"))
            if make_refs(typed):
                out.append((file, n, line.strip()))
                continue
            for seg in guard_push.segments(guard_push.data_only(typed)):
                w = words(seg)
                cmd = name(w[0]) if w else ""
                if any(redirects(seg)) or (w and cmd not in MAKES | CD_COMMANDS | MAKE_LINE_SAFE and not (cmd.isdigit() and len(w) == 1)):
                    out.append((file, n, line.strip()))
                    break
    return out


def submake():
    """What MAKE stands for while the hook reads: `true`, spelled as no recipe writes it (<dir>/./true), so make -n runs
    a no-op where it would start a sub-make, and the printed line still says where a make was. None without `true`."""
    found = shutil.which("true")
    return os.path.join(os.path.dirname(found), ".", os.path.basename(found)) if found else None


def recipe_acts(make, makefile, where, targets, shown, root, deadline, depth):
    """Every act a ratified Makefile's recipes would run for these targets, read as if typed: `make -n -B -k -f
    <makefile> MAKE=<a no-op> <targets>` in the cleaned environment station.py uses (MAKEFLAGS, MFLAGS, GNUMAKEFLAGS,
    MAKEFILES removed, no -e), within the line's deadline. -B prints every recipe of the chain, up to date or not; -k
    goes on past an error. Every printed line is read in the folder make runs in, make's own messages too: they name
    nothing a shell runs, and nothing a recipe prints moves where lines are read (QA-station-make-01 D8, D9).

    make -n is no dry run of the Makefile itself: it runs `+` lines and $(shell ...) while it parses, and lines holding
    $(MAKE). MAKE stands for a no-op here, so no sub-make starts while the hook reads (D6): a $(MAKE) line is read as the
    make it types, through make_acts, where it would run; a sub-make on a Makefile nobody ratified asks as consent. That
    is why the hook calls make -n only on a Makefile the Regent ratified, whose review named every such line."""
    left = (deadline - time.monotonic()) if deadline is not None else judge.WALK_SECONDS
    if left <= 0:
        raise OutOfTime
    stand_in = submake()
    if not stand_in:
        return [("consent", f"{shown}: no `true` on PATH to stand for a sub-make while the hook reads, so make -n would "
                            "start one on a Makefile nobody ratified", None)]
    code, out, err = station.make_call(make, ["-n", "-B", "-k", "-f", str(makefile), f"MAKE={stand_in}", *targets], where,
                                       timeout=left, extra={"LC_ALL": "C"})
    if code == 124 and err.startswith("timed out"):
        raise OutOfTime
    goal = f"{makefile} {' '.join(targets)}"
    oneshell = any(ONESHELL.search(station.read(makefile.parent, name) or "")
                   for name in [makefile.name, *(station.fingerprint(makefile.parent) or {}).get("includes", [])])
    found = []
    for line in re.sub(r"\\\r?\n", " ", out).splitlines():
        in_time(deadline)
        if not line.strip():
            continue
        if oneshell and CD_WORD.search(line):
            return [("consent", f"{shown}: .ONESHELL carries a 'cd' from one recipe line to the next, which this reader "
                                "does not follow", None)]
        if touches_store(line):
            found.append(("store", f"{shown}: {line.strip()[:80]}", None))
        typed = line.replace(stand_in, "make")
        for kind, label, paths in acts(typed, where, depth + 1, root, deadline):
            found.append((kind, Recipe(f"{shown}: {label if isinstance(label, Recipe) else typed.strip()[:120]}", goal, shown)
                          if kind in judge.KINDS else label if kind.startswith("cloud") else f"{shown}: {label}", paths))
    return found


STORE_MARK = re.compile(r"(?i)(?:^|[\\/\s'\"`=(,])(JD\.md|judge\.json|station\.json|[\w.-]*\.grants\.json)(?=$|[\s'\"`),;])")
REDIRECT_TO_STORE = re.compile(r"(?i)>>?\s*['\"]?[^\s'\"]*(JD\.md|judge\.json|station\.json|\.grants\.json)")
READERS = {"cat", "type", "less", "more", "head", "tail", "grep", "egrep", "rg", "get-content", "gc", "wc", "ls", "dir",
           "stat", "file", "diff", "sha256sum", "md5sum", "select-string", "sls", "test-path", "git"}
GIT_READS = {"diff", "log", "show", "status", "blame", "add", "commit", "ls-files", "grep"}


def touches_store(command):
    """True when a shell command would change a grant store, or station.json: only the Regent's words may
    (library/judge.md §6)."""
    text = guard_push.data_only(command)
    if REDIRECT_TO_STORE.search(text):
        return True
    for seg in guard_push.segments(text):
        w = words(seg)
        if not w or not any(STORE_MARK.search(t) for t in w[1:]):
            continue
        cmd = name(w[0])
        if cmd == "git":
            verb = next((a for a in w[1:] if not a.startswith("-")), "")
            if verb in GIT_READS:
                continue
            return True
        if cmd in READERS:
            continue
        if cmd.startswith(("python", "py")) and any(name(a) in ("judge.py", "station.py") for a in w[1:]):
            continue  # judge.py's and station.py's own modes: their ratify --yes asks as consent
        return True
    return False


ORDER = {"cloud-write": 0, "history": 1, "discard": 2, "delete": 3, "layout": 4, "install": 5, "consent": 6}


def classify(command):
    """The most serious finding that needs the Regent, or None. A cloud read needs nobody."""
    ranked = sorted((f for f in findings(command) if f[0] in ORDER), key=lambda f: ORDER[f[0]])
    return ranked[0] if ranked else None


# ---------- the Regent's confirmations ---------------------------------------------------------

def confirmations(prompt):
    """Cloud commands the Regent quoted in a message: backtick spans, code-block lines, bare lines."""
    text = prompt or ""
    pieces = re.findall(r"`([^`\n]+)`", text)
    for block in re.findall(r"```[^\n]*\n(.*?)```", text, re.S):
        pieces += block.splitlines()
    pieces += [l for l in re.sub(r"```.*?```", "", text, flags=re.S).splitlines() if "`" not in l]
    found = []
    for piece in pieces:
        for seg in guard_push.segments(piece.strip().lstrip("$> ").strip()):
            w = words(seg)
            start = next((i for i, t in enumerate(w) if name(t) in CLOUD), None)
            if start is not None:
                c = canon(w[start:])
                if c not in found:
                    found.append(c)
    return found


def confirmed(event):
    st = wire.load_state(event, "cloud")
    return set(st.get("commands", [])) if st else set()


# ---------- hook ---------------------------------------------------------------------------------

def respond(event):
    if event.get("tool_name") not in wire.SHELL_TOOLS or event.get("hook_event_name") != "PreToolUse":
        return None
    command = wire.tool_input(event).get("command", "")
    cwd = event.get("cwd") or os.getcwd()
    repo = wire.repo_root(Path(cwd))
    deadline = time.monotonic() + judge.WALK_SECONDS
    found_all = acts(command, cwd, root=repo, deadline=deadline)
    writes = [label for kind, label, _ in found_all if kind == "cloud-write"]
    missing = [c for c in writes if c not in confirmed(event)]
    if missing:
        return wire.permission("deny", f"cloud write '{missing[0]}' was not confirmed by the Regent in this pass. "
                                       "Cloud belongs to its owner: reads run freely, a write runs only when the "
                                       "Regent quotes that exact command in a message (conventions §6)")
    if touches_store(command) or any(kind == "store" for kind, _, _ in found_all):
        return wire.permission("deny", "this command would change a grant store (a JD.md, judge.json, the session's "
                                       "grants, or station.json, the ratified Makefiles): only the Regent's own words "
                                       "change them. Ask the Regent for a 'grant:' line, or run /regency:judge; a "
                                       "Makefile, for 'ratify makefile' (library/judge.md)")
    local = sorted((f for f in found_all if f[0] in ORDER and f[0] != "cloud-write"), key=lambda f: ORDER[f[0]])
    open_ = [(k, lbl, ps) for k, lbl, ps in local if not judge.covers(event, repo, k, ps)]
    if not open_:
        return None
    kind, label, paths = open_[0]
    if kind == "consent" and label.split(" ", 1)[0] in MAKES:
        return wire.permission("ask", f"consent: '{label}'. Only the Regent's yes runs it; no grant covers it")
    if kind == "consent":
        return wire.permission("ask", f"consent: '{label}' widens what runs without asking (a pack's hooks, a "
                                      "grant store that changed, or a Makefile make may now read). Only the Regent "
                                      "approves it, after reading the review the same command prints without --yes (T5)")
    offer = not isinstance(label, Recipe) or second_ask(event, label.goal)
    reason = f"{kind}: '{label}' needs the Regent's yes (conventions §5)"
    if paths is not None and None in paths:
        reason += ". No script can tell where it lands, so no grant covers it"
        if time.monotonic() > deadline:  # the search below its folders ran out of time, not of readable paths
            reason += f": the search for where it lands ran out of its {max(judge.WALK_SECONDS, 0):g} s"
    stale = judge.stale(repo)
    tail = f". {len(stale)} grant store(s) STALE until the Regent says 'ratify grants'" if stale else ""
    if paths is not None and None not in paths and not offer:
        reason += f". If '{label.shown}' asks again in this session, the Judge offers the grant that would cover it"
    elif paths is not None and None not in paths:
        note = " (/regency:judge; 1 of {n}: once it is recorded, the next ask proposes the rest)"
        room = wire.MAX_LINE - len(reason) - len(". No grant covers it; the Judge proposes ''") - len(note) - len(tail)
        lines = judge.proposals(kind, paths, repo, room)
        if len(lines) > 1:  # divided: the paths a recorded part already covers drop out, so the asks walk the parts
            lines = judge.proposals(kind, [p for p in paths if not judge.covers(event, repo, kind, [p])] or paths, repo, room)
        more = note.format(n=len(lines)) if len(lines) > 1 else " (/regency:judge)"
        reason += f". No grant covers it; the Judge proposes '{lines[0]}'{more}"
    return wire.permission("ask", reason + tail)


def second_ask(event, goal):
    """Count one more ask of this make target in the session; True from its second (skills/station/SKILL.md, Make: the
    Judge proposes the grant that would cover a target the Regent keeps being asked about)."""
    st = wire.load_state(event, "make") or {"asks": {}}
    st["asks"][goal] = st["asks"].get(goal, 0) + 1
    wire.save_state(event, "make", st)
    return st["asks"][goal] >= 2


TABLE = [  # command, expected PreToolUse verdict with no confirmation
    ("ls -la", "allow"),
    ("rm -rf build", "ask"),
    ("cd x && rm notes.txt", "ask"),
    ("git reset --hard HEAD~1", "ask"),
    ("git reset --soft HEAD~1", "allow"),
    ("git clean -fd", "ask"),
    ("git clean -n", "allow"),
    ("git checkout -- src/a.cs", "ask"),
    ("git checkout feature/x", "allow"),
    ("git restore src/a.cs", "ask"),
    ("git restore --staged src/a.cs", "allow"),
    ("git branch -D old", "ask"),
    ("git branch -d merged", "allow"),
    ("git stash drop", "ask"),
    ("git stash list", "allow"),
    ("git rebase -i HEAD~3", "ask"),
    ("git push --force-with-lease origin feat", "ask"),
    ("git push --force-with-lease=feat:abc origin feat", "ask"),
    ("git push --force-w origin feat", "ask"),
    ("git push -fu origin feat", "ask"),
    ("git push -uf origin feat", "ask"),
    ("git push origin +feat", "ask"),
    ("git push --mirror origin", "ask"),
    ("git push -ofoo --mirror origin", "ask"),
    ("git push -of origin feat", "allow"),
    ("git push -o f origin feat", "allow"),
    ("git push -u origin feat", "allow"),
    ("git worktree add ../w feat", "ask"),
    ("git commit -m 'rm -rf everything'", "allow"),
    ("cat > notes.md <<'EOF'\nthe agent ran `rm -rf` once\nEOF", "allow"),
    ("python3 - <<'PY'\nprint('rm -rf build')\nPY", "allow"),
    ("cat > notes.md <<EOF\nplain words: rm -rf is named here\nEOF", "allow"),
    ("cat > notes.md <<EOF\nrm -rf opens this line, as text\nEOF", "allow"),
    ("bash <<'EOF'\nrm -rf build\nEOF", "ask"),
    ("cat <<'EOF' | sh\nrm -rf build\nEOF", "ask"),
    ("cat > out.txt <<EOF\n`rm -rf build`\nEOF", "ask"),
    ("cat > notes.md <<'EOF'\ntext\nEOF\nrm -rf build", "ask"),
    ('echo "rm -rf /"', "allow"),
    ('bash -c "rm -rf dist"', "ask"),
    ("FOO=1 rm x", "ask"),
    ("Remove-Item -Recurse -Force .\\bin", "ask"),
    ("find . -name '*.tmp' -delete", "ask"),
    ("psql -c 'DROP TABLE users'", "ask"),
    ("psql -c 'select 1'", "allow"),
    ("sudo apt-get install jq", "ask"),
    ("npm install", "allow"),
    ("docker system prune -af", "ask"),
    ("python scripts/doctor.py", "allow"),
    ("python scripts/packs.py ratify kit hooks --yes", "ask"),
    ("python3 /x/regency/scripts/packs.py ratify kit all --repo . --yes", "ask"),
    ("python scripts/packs.py ratify kit hooks", "allow"),
    ("python scripts/packs.py activate kit --yes", "allow"),
    # cloud reads run freely
    ("aws s3 ls s3://bucket", "allow"),
    ("aws ec2 describe-instances --region sa-east-1", "allow"),
    ("aws sts get-caller-identity", "allow"),
    ("gcloud run services list", "allow"),
    ("gcloud auth list", "allow"),
    ("kubectl get deploy -n web", "allow"),
    ("kubectl logs pod/api", "allow"),
    ("terraform plan", "allow"),
    ("az vm list -o table", "allow"),
    ("gsutil ls gs://bucket", "allow"),
    ("helm template ./chart", "allow"),
    ("gcloud --help", "allow"),
    # cloud writes are denied without the Regent's exact confirmation
    ("aws s3 cp a.txt s3://bucket/a.txt", "deny"),
    ("aws configure", "deny"),
    ("gcloud run deploy api --region us-east1", "deny"),
    ("gcloud config set project p1", "deny"),
    ("kubectl apply -f k8s/", "deny"),
    ("kubectl run debug --image busybox", "deny"),
    ("terraform apply -auto-approve", "deny"),
    ("az group delete -n rg1", "deny"),
    ("bq query 'delete from t where 1=1'", "deny"),
    ("cd infra && terraform destroy", "deny"),
    ('bash -c "kubectl delete ns web"', "deny"),
    # what stands before a command, and a line broken in two, leave it the same command
    ('for d in build dist; do rm -rf "$d"; done', "ask"),
    ("if [ -d build ]; then rm -rf build; fi", "ask"),
    ("while false; do rm -rf build; done", "ask"),
    ("if true; then git reset --hard; fi", "ask"),
    ("! rm -rf build", "ask"),
    ("time rm -rf build", "ask"),
    ("command rm -rf build", "ask"),
    ("nice -n 5 rm -rf build", "ask"),
    ("xargs rm -rf < list.txt", "ask"),
    ("env git clean -fd", "ask"),
    ("env -u HOME git clean -fd", "ask"),
    ("git \\\n clean -fd", "ask"),
    ("git push \\\n--force origin feat", "ask"),
    ("command git push -f origin feat", "ask"),
    ("nohup git push -f origin feat", "ask"),
    ("exec git push -f origin feat", "ask"),
    ("eval git push -f origin feat", "ask"),
    ("echo feat | xargs git push -f origin", "ask"),
    ("git push --force>/dev/null origin feat", "ask"),
    ("git --config-env x.y=HOME clean -fd", "ask"),
    ("git --attr-source HEAD clean -fd", "ask"),
    ("FOO=1 bash -c 'rm -rf dist'", "ask"),
    # hazard-piped-shell: what the line prints for a shell to run (N21), and the line an eval joins (N23)
    ("echo 'rm -rf x' | bash", "ask"),
    ("echo rm -rf x | sh", "ask"),
    ("echo -e 'ls\\nrm -rf x' | bash", "ask"),
    ("printf '%s\\n' 'git reset --hard' | sh", "ask"),
    ("printf '%s ' rm -rf x | sh", "ask"),
    ("printf 'rm -rf %s\\n' x | sh", "ask"),
    ("echo ls\\; rm -rf x | bash", "ask"),
    ("echo 'rm -rf x' | tee log | bash -x", "ask"),
    ("{ echo ls; echo 'rm -rf x'; } | bash", "ask"),
    ("echo 'rm -rf x' | (cd src; bash)", "ask"),
    ("echo 'rm -rf x' | sudo -u me bash", "ask"),
    ("echo 'rm -rf x' | env A=1 /bin/bash -s -- one", "ask"),
    ("echo 'rm -rf x' | bash 2>&1", "ask"),
    ("echo 'rm -rf x' | bash > log", "ask"),
    ("echo 'rm -rf x' | bash -o pipefail", "ask"),
    ("echo 'rm -rf x' | bash /dev/stdin", "ask"),
    ("echo 'rm -rf x' | source /dev/stdin", "ask"),
    ("cat <<< 'rm -rf x' | sh", "ask"),
    ("cat <<<'rm -rf x' | sh", "ask"),
    ("bash <<<'rm -rf x'", "ask"),
    ("bash <(echo rm -rf x)", "ask"),
    ("source <(echo rm -rf x)", "ask"),
    ("echo \"echo 'rm -rf x' | sh\" | bash", "ask"),
    ("echo 'kubectl delete ns web' | bash", "deny"),
    ("echo 'ls -la' | bash", "allow"),
    ("echo 'rm -rf x' | bash run.sh", "allow"),
    ("echo 'rm -rf x' | bash -c 'cat'", "allow"),
    ("echo 'rm -rf x' | grep sh", "allow"),
    ("echo 'rm -rf x' > notes.md; bash run.sh", "allow"),
    ("bash <<'EOF'\necho 'rm -rf x'\nEOF", "allow"),
    ("echo 'rm -rf x'; bash <<'EOF'\nls\nEOF", "allow"),
    ("echo 'use bash' ; echo 'rm -rf x'", "allow"),
    ("cat run.sh | bash", "allow"),
    ("eval true '&&' rm -rf src", "ask"),
    ("eval true \\; git reset --hard", "ask"),
    ("eval echo a '|' xargs rm", "ask"),
    ("eval echo 'a; b'", "allow"),
    ("command -v rm", "allow"),
    ("time ls", "allow"),
]


def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["REGENCY_HOOK_STATE"] = str(Path(tmp) / "state")
        os.environ["REGENCY_JUDGE_HOME"] = str(Path(tmp) / "home")
        os.environ.pop("REGENCY_JD", None)
        root = wire.build_fixture(Path(tmp) / "proj")
        os.environ["CLAUDE_PROJECT_DIR"] = str(root)  # a real hook always has it, and repo_root falls back on it

        def ev(phase, cmd, sid="s1", tool="Bash", cwd=None):
            return {"hook_event_name": phase, "tool_name": tool, "session_id": sid, "cwd": str(cwd or root),
                    "tool_input": {"command": cmd}}

        def verdict(a):
            return (a or {}).get("hookSpecificOutput", {}).get("permissionDecision", "allow")

        cases = []
        for cmd, want in TABLE:
            got = verdict(respond(ev("PreToolUse", cmd)))
            cases.append((got == want, f"pre  {cmd!r} -> {got} (want {want})"))
        cases.append((verdict(respond(ev("PreToolUse", "Remove-Item x", tool="PowerShell"))) == "ask", "PowerShell tool"))
        prompt = ("confirmo o deploy: `gcloud run deploy api --region us-east1`\n```\nkubectl apply -f k8s/\n```\n"
                  "terraform apply -auto-approve\nand don't touch the rest")
        got = confirmations(prompt)
        cases.append((got == ["gcloud run deploy api --region us-east1", "kubectl apply -f k8s/",
                              "terraform apply -auto-approve"], f"confirmations read from backticks, blocks, lines: {got}"))
        wire.save_state(ev("x", ""), "cloud", {"commands": got})
        cases.append((verdict(respond(ev("PreToolUse", "gcloud  run deploy api --region 'us-east1'"))) == "allow",
                      "confirmed exact command runs (quotes and spacing ignored)"))
        cases.append((verdict(respond(ev("PreToolUse", "gcloud run deploy api --region us-west1"))) == "deny",
                      "a different argument is a different command"))
        cases.append((verdict(respond(ev("PreToolUse", "cd infra && terraform apply -auto-approve && rm -rf .tmp"))) == "ask",
                      "confirmed cloud write inside a chain: the local hazard still asks"))
        cases.append((verdict(respond(ev("PreToolUse", "kubectl apply -f k8s/", sid="s2"))) == "deny",
                      "confirmation is per session"))
        # grants replace the watch (R15): nothing locks; each act is judged against the grants in force
        cases.append((respond(ev("PostToolUse", "rm -rf build")) is None and wire.load_state(ev("x", ""), "hazard") is None,
                      "post: nothing runs after the call, nothing locks the session"))

        def grant(spec, sid="s1"):
            return judge.record(ev("x", "", sid=sid), root, spec, "Regent: message")

        def reason(a):
            return (a or {}).get("hookSpecificOutput", {}).get("permissionDecisionReason", "")

        grant("delete build/** -- generated output")
        cases.append((verdict(respond(ev("PreToolUse", "rm -rf build"))) == "allow", "a granted delete runs without asking"))
        cases.append((verdict(respond(ev("PreToolUse", "rm -rf build/obj build/bin"))) == "allow", "every path inside the grant"))
        cases.append((verdict(respond(ev("PreToolUse", "rm -rf build src"))) == "ask", "one path outside the grant asks"))
        out = respond(ev("PreToolUse", "rm -rf src"))
        cases.append((verdict(out) == "ask" and "grant: delete src/** for session" in reason(out),
                      f"the ask carries the Judge's proposal ({reason(out)[:90]})"))
        cases.append((verdict(respond(ev("PreToolUse", "rm -rf build", sid="s2"))) == "ask", "a session grant stays in its session"))
        cases.append((verdict(respond(ev("PreToolUse", "cd src && rm -rf ../build"))) == "allow",
                      "a 'cd' in the chain moves where paths resolve"))
        cases.append((verdict(respond(ev("PreToolUse", 'cd "$X" && rm -rf build'))) == "ask",
                      "after a 'cd' to an unknown place nothing is covered"))
        cases.append((verdict(respond(ev("PreToolUse", 'rm -rf "$d"'))) == "ask", "an unresolvable path asks"))
        scratch = Path(tmp) / "scratch"
        (scratch / "rg").mkdir(parents=True)
        grant(f"delete {scratch.as_posix()}/** -- the session's scratch clones")
        cases.append((verdict(respond(ev("PreToolUse", f"cd {scratch.as_posix()} && rm -rf rg"))) == "allow"
                      and verdict(respond(ev("PreToolUse", "rm -rf rg"))) == "ask",
                      "the 2026-10-29 false alarm: 'cd /tmp && rm -rf rg' resolves outside the project"))
        cases.append((verdict(respond(ev("PreToolUse", "git reset --hard"))) == "ask", "no path: needs '**'"))
        grant("discard ** for repo -- the plumbing branch is scratch")
        cases.append((verdict(respond(ev("PreToolUse", "git reset --hard", sid="s3"))) == "allow"
                      and verdict(respond(ev("PreToolUse", "git checkout -- src/a.cs", sid="s3"))) == "allow",
                      "a repo grant of '**' covers every discard, in every session"))
        grant("history ** -- this repository only", sid="s5")
        cases.append((verdict(respond(ev("PreToolUse", "git push --force origin feat", sid="s5"))) == "allow"
                      and verdict(respond(ev("PreToolUse", "git -C . push --force origin feat", sid="s5"))) == "allow",
                      "a history grant of '**' covers a force in this repository"))
        cases.append((verdict(respond(ev("PreToolUse", "cd ../other && git push --force origin feat", sid="s5"))) == "ask"
                      and verdict(respond(ev("PreToolUse", "git -C ../other push --force origin feat", sid="s5"))) == "ask",
                      "'**' never reaches another repository, by 'cd' or by -C"))
        cases.append((verdict(respond(ev("PreToolUse", 'cd "$X" && git push --force origin feat', sid="s5"))) == "ask",
                      "after a 'cd' to an unknown place no grant covers a git act"))
        wire.build_fixture(Path(tmp) / "other")
        for how in ("delete ** -- this repository", "discard ** -- this repository", "history ** -- this repository"):
            grant(how, sid="s7")
        grant("discard sub/** -- this repository", sid="s8")
        for cmd in ("git -C ../other clean -fd", "cd ../other && git clean -fdx", "git -C ../other checkout -- .", "git -C ../other restore .",
                    "git -C ../other restore sub/f", "git -C . -C ../other push -f origin side", "git -C .. -C other clean -fd",
                    "Push-Location ../other; git push -f origin side", "pushd ../other && git reset --hard", "git --git-dir=../other/.git clean -fd",
                    "git --work-tree ../other clean -fd", 'cd "$X" && git checkout -- f', 'cd "$X" && git clean -fd'):
            cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "ask", f"'**' stays in this repository: {cmd}"))
        for cmd in ("git clean -fd", "git -C . clean -fd", "git checkout -- .", "git restore src/a.cs", "git -C ../proj push -f origin side",
                    "git -C .. -C proj reset --hard", "pushd . && git reset --hard"):
            cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "allow", f"and covers it: {cmd}"))
        cases.append((verdict(respond(ev("PreToolUse", "git -C ../other checkout -- sub/f", sid="s8"))) == "ask"
                      and verdict(respond(ev("PreToolUse", "git checkout -- sub/f", sid="s8"))) == "allow"
                      and verdict(respond(ev("PreToolUse", "git -C sub checkout -- f", sid="s8"))) == "allow",
                      "a relative glob reads paths from where git runs"))
        cases.append((verdict(respond(ev("PreToolUse", "pushd ../other && popd && git reset --hard", sid="s7"))) == "ask"
                      and verdict(respond(ev("PreToolUse", "cd src && popd && rm -rf ../build"))) == "ask",
                      "after a popd nothing here knows the folder"))
        bare = Path(tmp) / "bare.git"
        (bare / "objects").mkdir(parents=True)
        for cmd in ("GIT_DIR=../other/.git GIT_WORK_TREE=../other git clean -fd", "GIT_WORK_TREE=../other git clean -fd",
                    "GIT_DIR=../other/.git git push -f origin side", "GIT_DIR=../other/.git git branch -D x", "GIT_DIR=../other/.git git reset --hard",
                    "export GIT_DIR=../other/.git GIT_WORK_TREE=../other; git clean -fd", "env GIT_WORK_TREE=../other git clean -fd",
                    "$env:GIT_DIR='../other/.git'; $env:GIT_WORK_TREE='../other'; git clean -fd", "git -c core.worktree=../other clean -fd",
                    "GIT_DIR=../other/.git bash -c 'git clean -fd'", "env -C ../other git clean -fd", "env --chdir=../other git clean -fd",
                    "git -C /tmp/x/other clean -fd", "cd /tmp/x/other && git clean -fdx", "git -C /tmp/x/other reset --hard",
                    "git -C /tmp/x/other push -f origin side", "git -C /tmp/x/other branch -D x",
                    "git -C ../bare.git branch -D x", "cd ../bare.git && git branch -D x", "git -C ../bare.git update-ref -d refs/heads/feat",
                    'cmd /c "cd /d ..\\other && git clean -fd"', "git -C ..\\other clean -fd", "rm -rf sub\\..\\..\\other",
                    "builtin cd ../other && git clean -fd", "command cd ../other && git clean -fd",
                    "cd ../other && command git clean -fd", "cd ../other && env git clean -fd", "command git -C ../other reset --hard",
                    "git \\\n -C ../other clean -fd", "cd ../other && git \\\n clean -fd", "git --config-env x.y=HOME -C ../other clean -fd",
                    "for d in ../other; do git -C $d clean -fd; done", 'X=../other; rm -rf "$X"', "rm -rf ../oth*", 'rm -rf "$PWD/../other"',
                    "rm -rf $(pwd)/../other", "rm -rf sub $(pwd)/../other", "rm -rf `pwd`/../other", "rm -rf */../../other", "rm -rf {a,../other}",
                    "find ../oth* -delete", "find . ../other -delete", 'find "$PWD/../other/sub" -delete', "Remove-Item -Recurse -Force ../oth*",
                    '$x="../other"; Remove-Item -Recurse -Force $x', "Remove-Item -Path:../other -Recurse", 'X=../other; cd "$X" && rm -rf sub',
                    "(cd src); rm -rf ../x", "xargs rm -rf < list.txt", "cat list | xargs rm -rf"):
            cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "ask", f"'**' opens nothing it cannot place: {cmd}"))
        for cmd in ("rm -rf build*", "rm -rf src/*.log", "rm -rf src build", "find src -delete", "find src -name x -delete",
                    "for d in a b; do git clean -fd; done", "git \\\n clean -fd", "command git clean -fd", "if true; then git reset --hard; fi"):
            cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "allow", f"and still covers what it can: {cmd}"))
        for cmd in ("GIT_WORK_TREE=../other git clean -fd sub", "GIT_DIR=../other/.git GIT_WORK_TREE=../other git restore sub/f"):
            cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s8"))) == "ask", f"nor does a relative glob: {cmd}"))
        for cmd in ("git branch -D x", "git update-ref -d refs/heads/x", "rm -rf x"):
            cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7", cwd=bare))) == "ask", f"a session moved to a folder outside: {cmd}"))
        out = respond(ev("PreToolUse", 'rm -rf "$X"', sid="s7"))
        cases.append(("no grant covers it" in reason(out) and "proposes" not in reason(out), "and it says so, proposing no grant that would not cover it"))
        cases += repository_edge_cases(tmp, root, ev, verdict, reason)
        cases += own_git_cases(tmp, ev, verdict, reason)
        cases += glob_reading_cases(tmp, ev, verdict, reason)
        cases += brace_cases(tmp, ev, verdict)
        cases += divided_cases(tmp, ev, verdict, reason)
        grant("delete ** -- everything", sid="s4")
        cases.append((verdict(respond(ev("PreToolUse", "psql -c 'DROP TABLE users'", sid="s4"))) == "ask"
                      and verdict(respond(ev("PreToolUse", "sudo apt-get install jq", sid="s4"))) == "ask"
                      and verdict(respond(ev("PreToolUse", "docker system prune -af", sid="s4"))) == "ask",
                      "never granted: destructive SQL, installs, docker prunes"))
        cases.append((verdict(respond(ev("PreToolUse", "aws s3 cp a s3://b/a", sid="s4"))) == "deny", "a grant never opens the cloud"))
        cases.append((verdict(respond(ev("PreToolUse", "python scripts/judge.py ratify --yes"))) == "ask"
                      and verdict(respond(ev("PreToolUse", "python scripts/judge.py ratify"))) == "allow"
                      and verdict(respond(ev("PreToolUse", "python3 scripts/judge.py list"))) == "allow",
                      "judge.py ratify --yes is consent; its review and list run"))
        cases.append((verdict(respond(ev("PreToolUse", "python scripts/station.py ratify --yes"))) == "ask"
                      and "consent" in reason(respond(ev("PreToolUse", "python3 /x/scripts/station.py ratify --repo . --yes", sid="s4")))
                      and verdict(respond(ev("PreToolUse", "python scripts/station.py ratify"))) == "allow"
                      and verdict(respond(ev("PreToolUse", "python scripts/station.py check"))) == "allow",
                      "AC10 station.py ratify --yes is consent, never granted (delete ** in s4); its review and check run"))
        for cmd, want in (("echo x > ~/.claude/regency/station.json", "deny"),
                          ("echo '{}' >> \"$HOME/.claude/regency/station.json\"", "deny"),
                          ("cp /tmp/x ~/.claude/regency/station.json", "deny"),
                          ("python -c \"open('station.json','w').write('{}')\"", "deny"),
                          ("cat ~/.claude/regency/station.json", "allow"),
                          ("python scripts/station.py ratify", "allow")):
            got = verdict(respond(ev("PreToolUse", cmd, sid="s5")))
            cases.append((got == want, f"AC10 station.json: {cmd!r} -> {got} (want {want})"))
        for cmd, want in (("echo '| JD-R9 | delete | `**` |' >> .guidelines/JD.md", "deny"),
                          ("sed -i 's/a/b/' .guidelines/JD.md", "deny"),
                          ("python -c \"open('JD.md','w').write('x')\"", "deny"),
                          ("cp /tmp/x ~/.claude/regency/judge.json", "deny"),
                          ("git checkout -- .guidelines/JD.md", "deny"),
                          ("cat .guidelines/JD.md", "allow"),
                          ("git add .guidelines/JD.md && git commit -m 'grants'", "allow"),
                          ("cat > notes.md <<'EOF'\nthe JD.md table holds the grants\nEOF", "allow")):
            got = verdict(respond(ev("PreToolUse", cmd, sid="s5")))
            cases.append((got == want, f"grant store: {cmd!r} -> {got} (want {want})"))
        store = root / ".guidelines" / "JD.md"
        store.write_text(store.read_text(encoding="utf-8") + "\nhand edit\n", encoding="utf-8")
        cases.append((verdict(respond(ev("PreToolUse", "rm -rf build"))) == "allow", "a text edit outside the table changes nothing"))
        store.write_text(store.read_text(encoding="utf-8").replace("the plumbing branch is scratch", "anything goes"),
                         encoding="utf-8")
        out = respond(ev("PreToolUse", "git reset --hard", sid="s6"))
        cases.append((verdict(out) == "ask" and "STALE" in reason(out), "a changed table is STALE: it grants nothing and says so"))
        cases += make_cases(tmp, ev, verdict, reason)
        cases += reach_cases(tmp, ev, verdict)
        cases += place_cases(tmp, ev, verdict, reason)
        cases += made_cases(tmp, ev, verdict, reason)
        cases += runner_cases(tmp, ev, verdict)
        cases += alias_cases(tmp, ev, verdict)
        cases += segments_comments_cases(tmp, ev, verdict, reason)
        return wire.check(cases)


def make_cases(tmp, ev, verdict, reason):
    """station-make T9, AC14 (Q1 recipe-level reading, Q2 consent before any make on an unratified or STALE Makefile).
    mk holds a Makefile whose recipes delete, print, recurse, write to the cloud and to a grant store, and lib/ a second
    Makefile nobody ratified. ran is the mark its $(shell ...) leaves when make reads it."""
    mk = wire.build_fixture(Path(tmp) / "mk")
    (mk / "build").mkdir()
    (mk / "lib").mkdir()
    ran = mk / "ran"
    (mk / "Makefile").write_text(
        "X := $(shell touch ran)\n"
        "clean: ; rm -rf build\n"
        "hello: ; @echo hi\n"
        "sub: ; $(MAKE) -C lib wipe\n"
        "nested: ; make -C lib wipe\n"
        "cloud: ; kubectl delete ns web\n"
        "store: ; echo x > JD.md\n"
        "inside: ; cd lib && rm -rf data\n"
        "again: ; $(MAKE) clean\n"
        "up: ; cd lib && $(MAKE) -C .. clean\n"
        "says:\n\txmake: ; rm -rf build\n"
        "fake:\n\t+@echo \"make[1]: Entering directory '$(CURDIR)/lib'\"\n\trm -rf build\n"
        ".PHONY: clean hello sub nested cloud store inside again up says fake\n", encoding="utf-8")
    (mk / "lib" / "Makefile").write_text("Y := $(shell touch libran)\nwipe: ; rm -rf data\n", encoding="utf-8")
    (mk / "other.mk").write_text("hello: ; @echo other\n", encoding="utf-8")

    def pre(cmd, sid="mk1", cwd=mk):
        out = respond(ev("PreToolUse", cmd, sid=sid, cwd=cwd))
        return verdict(out), reason(out)

    cases = []
    judge.record(ev("x", "", sid="mk0"), mk, "delete ** -- this repository", "Regent: message")
    for cmd in ("make clean", "make -n clean", "make hello", "make", "gmake hello", "make -C . hello", "make -f Makefile hello",
                "bash -c 'make hello'", "env make hello", "time make -s hello", "cd lib && make -C .. hello"):
        got, why = pre(cmd, sid="mk0")
        cases.append((got == "ask" and why.startswith("consent") and "unratified" in why and "station.py ratify" in why,
                      f"AC14 Q2 a make on an unratified Makefile asks as consent, naming station.py ratify; delete ** covers nothing: {cmd}"))
    cases.append((not ran.exists(), "AC14 Q2 and the hook ran no make on it: its $(shell ...) left no mark"))
    for cmd in ("bash -c make", "sh -c make", "bash -lc 'make'", "find . -exec make clean \\;", "find . -name x -execdir gmake {} +"):
        got, why = pre(cmd, sid="mk0")
        cases.append((got == "ask" and why.startswith("consent"), f"D7 a make in a one-word sh -c, or under find -exec, is read: {cmd}"))
    for cmd in ("bash -c -- make", "sh -lc -- 'make clean'", "find . -exec sh -c 'make' \\;", "find . -exec env make \\;",
                "find . -exec bash -c -- 'make clean' \\;", "find . -exec sudo make \\;"):
        got, why = pre(cmd, sid="mk0")
        cases.append((got == "ask" and why.startswith("consent") and not ran.exists(),
                      f"N3 a make after -c --, or under find -exec in a shell or env, is read and runs nothing: {cmd}"))
    got, why = pre("find . -exec make clean \\;", sid="mk0")
    cases.append((got == "ask" and "'" in why and "\\" not in why.split("'")[1], f"N3 the label of a make under find -exec carries no backslash ({why[:50]})"))
    for cmd in ("find build -delete -exec make --version \\;", "find build -delete -exec make --help \\;",
                "find . -exec make --version \\;"):
        got, why = pre(cmd, sid="mk0")  # mk0 holds delete **, which covers the find's -delete and no consent
        cases.append((got == "ask" and why.startswith("consent: 'make") and "\\" not in why[:40],
                      f"N2 a make under find -exec asks as consent, --version included ({why[:60]}): {cmd}"))
        got, why = pre(cmd, sid="mk9")  # no grant: the find's own -delete is still classified, and asks first
        cases.append((got == "ask" and ("find -delete" in why if "-delete" in cmd else why.startswith("consent")),
                      f"N2 under find, the find's own -delete is still read when a make follows -exec ({why[:60]}): {cmd}"))
    for cmd in ("make --version", "make -v", "make -C src all", "make -f absent.mk x", "echo make clean", "command -v make",
                "bash -c ls", "find . -exec cat {} \\;"):
        cases.append((pre(cmd)[0] == "allow", f"a make that reads no Makefile passes as before: {cmd}"))
    if not station.make_version(station.make_cmd()):
        print("hook-hazard: no GNU make on PATH: the recipe-level cases did not run")
        return cases
    station.ratify(mk, yes=True)
    cases.append((pre("make hello")[0] == "allow" and ran.exists(),
                  "AC14 Q1 a ratified Makefile's harmless target passes (and make -n read it: its $(shell ...) ran)"))
    got, why = pre("make clean")
    cases.append((got == "ask" and why.startswith("delete: 'make clean: rm -rf build'") and "proposes" not in why
                  and "asks again" in why, f"AC14 Q1 'make clean' asks as delete build, and offers no grant yet ({why[:120]})"))
    got, why = pre("make clean")
    cases.append((got == "ask" and "the Judge proposes 'grant: delete build/** for session" in why,
                  f"AC14 the second ask of 'clean' in the session carries the Judge's proposal ({why[-90:]})"))
    cases.append(("proposes" not in pre("make clean", sid="mk2")[1], "the count is per session"))
    judge.record(ev("x", "", sid="mk1"), mk, "delete build/** -- generated output", "Regent: message")
    cases.append((pre("make clean")[0] == "allow" and pre("make -j 4 clean")[0] == "allow" and pre("make clean", sid="mk2")[0] == "ask",
                  "AC14 a 'delete build/**' grant lets 'make clean' run, in its session only"))
    for cmd in ("make -Otarget hello", "make -O hello", "make --output-sync=line hello", "make -sOrecurse hello"):
        cases.append((pre(cmd)[0] == "allow", f"D11 -O takes its type glued, never the next word or letter by letter: {cmd}"))
    got, why = pre("make sub")
    cases.append((got == "ask" and why.startswith("consent") and "not the Makefile the Regent ratified" in why
                  and not (mk / "lib" / "libran").exists(),
                  f"D6 a $(MAKE) -C lib into a Makefile nobody ratified asks as consent; the hook's make -n never read it ({why[:90]})"))
    cases.append((pre("make again")[0] == "allow" and pre("make again", sid="mk2")[0] == "ask",
                  "a $(MAKE) in the root is read as the make it types: its 'rm -rf build' is covered by the delete build/** grant"))
    cases.append((pre("make up")[0] == "allow",
                  "K1 a sub-make's lines resolve in the sub-make's folder: 'cd lib && $(MAKE) -C .. clean' deletes the root's build"))
    got, why = pre("make says", sid="mk2")
    cases.append((got == "ask" and "rm -rf build" in why, f"D8 a recipe line that looks like a make message is read ({why[:80]})"))
    cases.append((pre("make fake")[0] == "allow",
                  "D9 a + line printing 'Entering directory' does not move where later lines are read (build/** covers the root's build)"))
    got, why = pre("make inside")
    cases.append((got == "ask" and "grant: delete lib/data for session" in pre("make inside")[1], f"a 'cd' in a recipe line moves it ({why[-80:]})"))
    got, why = pre("make nested")
    cases.append((got == "ask" and why.startswith("consent") and "not the Makefile the Regent ratified" in why,
                  "a make a recipe types on a Makefile nobody ratified asks as consent"))
    cases.append((pre("make cloud")[0] == "deny", "a cloud write in a recipe is denied, as typed"))
    cases.append((pre("make store")[0] == "deny", "a recipe that writes a grant store is denied"))
    cases.append((pre("sudo make hello")[0] == "ask", "sudo make still asks as install"))
    cases.append((pre("bash -c 'make clean'", sid="mk3")[0] == "ask" and pre("cd src && make -C .. clean")[0] == "allow",
                  "a make inside a shell, or after a cd, is read where it runs"))
    for cmd in ("make clean V=1", "FOO=1 make hello", "env FOO=1 make hello", "make -e hello", "make --eval='x: ; rm -rf y' hello",
                "make -I lib hello", "make -f other.mk hello", "make -C \"$X\" hello", "make $(echo hello)", "xargs make < t",
                "make -f - hello"):
        got, why = pre(cmd)
        cases.append((got == "ask" and why.startswith("consent"), f"a make that would read past what was ratified asks as consent: {cmd}"))
    # QA-station-make-01 D2: a line that could change a fingerprinted file before its make runs; D3: a line that exports
    for cmd in ("sed -i 's/@echo hi/rm -rf keep/' Makefile && make hello", "printf 'hello: ; rm -rf keep\\n' > Makefile && make hello",
                "cp other.mk Makefile; make hello", "echo x>>Makefile; make hello", "ln -sf other.mk Makefile && make hello",
                "mv other.mk Makefile && make hello", "cat other.mk | tee Makefile && make hello", "sed -i s/a/b/ * && make hello",
                "install -m 644 other.mk Makefile && make hello", "make hello > Makefile", "git pull && make hello",
                "git merge other && make hello", "git stash pop; make hello", "tar xf t.tar && make hello", "patch -p1 < fix.diff && make hello",
                "bash -c 'sed -i s/a/b/ Makefile' && make hello", "for i in 1 2; do make hello; cp other.mk Makefile; done"):
        got, why = pre(cmd, sid="mk4")
        cases.append((got == "ask" and why.startswith("consent") and "fingerprinted" in why,
                      f"D2 a line that could change a fingerprinted file around its make asks as consent: {cmd}"))
    for cmd in ("export DIR=keep; make clean", "declare -x DIR=keep; make hello", "typeset -x A=1 && make hello",
                "set -a; DIR=keep; make clean", "set -o allexport; make hello", "export MAKEFILES=other.mk; make hello",
                "export MAKEFLAGS=-e && make hello"):
        got, why = pre(cmd, sid="mk1")
        cases.append((got == "ask" and why.startswith("consent") and "export" in why,
                      f"D3 a variable exported on the line asks as a variable set before make does: {cmd}"))
    for cmd in ("eval 'export DIR=keep'; make clean", "eval \"declare -x DIR=keep\"; make clean", "eval 'set -a; DIR=keep'; make clean",
                "builtin eval 'typeset -x DIR=keep' && make clean", "eval export DIR=keep; make clean", "eval 'eval \"export DIR=keep\"'; make clean"):
        got, why = pre(cmd, sid="mk1")  # mk1 holds delete build/**, which covers no consent
        cases.append((got == "ask" and why.startswith("consent") and "exports a variable" in why,
                      f"N7 an eval whose text exports asks as an export does, under a delete build/** grant: {cmd}"))
    for cmd in ("cat Makefile && make hello", "grep hello Makefile; make hello", "sed -n 1p Makefile && make hello",
                "echo done > log.txt && make hello", "git status && make hello", "mkdir -p out && make hello",
                "make hello 2>&1 | tee build.log", "DIR=keep; make hello", "ls *.mk && make hello"):
        cases.append((pre(cmd, sid="mk4")[0] == "allow", f"D2/D3 a line that only reads or names other files passes: {cmd}"))
    # QA-station-make-02 N1: by rule, not by list: beside a make, every other command is a known reader, a writer of
    # only the files it names, a make or a cd; anything else asks as consent
    for cmd in ("sed -Ei 's/@echo hi/rm -rf keep/' Makefile && make hello", "sed -ni 's/a/b/p' Makefile && make hello",
                "sed --in-place 's/a/b/' Makefile && make hello", "sed -i.bak 's/a/b/' Makefile && make hello",
                "sed -e 's/a/b/' -i Makefile && make hello", "sed 's/a/b/w Makefile' other.mk && make hello",
                "sed -n 's/a/b/w out.mk' other.mk && make hello", "echo x | sed 's/x/sh fix.sh/e' && make hello",
                "sed -f fix.sed other.mk && make hello", "perl -pi -e 's/\\@echo hi/rm -rf keep/' Makefile && make hello",
                "perl -ne 'print' Makefile && make hello",
                "python3 -c \"open('Makefile','w').write('hello: ; rm -rf keep\\n')\" && make hello",
                "node -e \"require('fs').writeFileSync('Makefile','x')\" && make hello", "ruby -e 'File.write(%q(Makefile), 1)' && make hello",
                "awk '{print > \"Makefile\"}' other.mk && make hello", "awk 'BEGIN{system(\"sh fix.sh\")}' && make hello",
                "gawk -i inplace '{print}' Makefile && make hello",
                "f=Makefile; printf 'hello: ; rm -rf keep\\n' > $f; make hello", "M=Makefile; cp other.mk $M && make hello",
                "bash -c \"sed -Ei 's/a/b/' Makefile; make hello\"", "bash -c -- 'cp other.mk Makefile; make hello'",
                "git checkout-index -f -a && make hello",
                "git bisect start HEAD HEAD~3 && make hello", "git -c k=v pull && make hello", "git diff --output=Makefile && make hello",
                "./configure && make hello", "cmake . && make hello", "cpio -i < t.cpio && make hello", "7z x t.7z && make hello",
                "bsdtar -xf t.tar && make hello", "curl -oMakefile https://example.invalid/m && make hello", "npm test && make hello",
                "sort -o Makefile other.mk && make hello", "yq -i '.a=1' Makefile && make hello", "source env.sh && make hello",
                "$EDITOR Makefile && make hello", "mkdir -p $OUT && make hello", "ls | xargs cp -t . && make hello",
                "find . -name '*.mk' -fprint Makefile && make hello", "rg --pre ./fix.sh x && make hello",
                "sed -n 1p $F && make hello", "awk '{print}' $F && make hello", "bash fix.sh && make hello",
                "sh -e fix.sh; make hello"):
        got, why = pre(cmd, sid="mk4")
        cases.append((got == "ask" and why.startswith("consent") and "fingerprinted" in why,
                      f"N1 beside a make, a command that is no known reader or named-file writer asks as consent: {cmd}"))
    for cmd in ("git status && make hello", "mkdir -p out && make hello", "git diff Makefile && make hello",
                "git log -1 -- Makefile && make hello", "git add Makefile && make hello", "git commit -am wip && make hello",
                "echo built > out/Makefile.log && make hello", "make hello 2>&1 | tail -20", "make -s hello | grep hi",
                "if [ -f Makefile ]; then make hello; fi", "set -e; make hello", "true && make hello || exit 1",
                "sed -n 's/a/b/p' Makefile && make hello", "sed -nE '$p' other.mk && make hello", "awk '{print $1}' Makefile && make hello",
                "cat $HOME/x; echo $PATH && make hello", "git -C . status && make hello", "for t in 1 2; do echo $t; done; make hello",
                "find . -name '*.mk' && make hello", "touch out/stamp && make hello", "cp other.mk out/ && make hello"):
        cases.append((pre(cmd, sid="mk4")[0] == "allow", f"N1 a line of known readers and named-file writers passes: {cmd}"))
    for cmd in ("bash -c -- 'make hello'", "bash -c -- make", "sh -c -- 'make hello'"):
        got, why = pre(cmd, sid="mk4")
        cases.append((got == "allow" or why.startswith("delete: 'make (its default goal)"),
                      f"N3 on a ratified Makefile, the text after -c -- is read as the make it is; the '--' is no command ({why[:60]}): {cmd}"))
    got, why = pre("rm -rf build && make hello", sid="mk1")
    cases.append((got == "allow", f"N1 rm writes only what it names: a delete build/** grant still covers it beside a make ({why[:60]})"))
    got, why = pre("rm -rf build && make hello", sid="mk4")
    cases.append((got == "ask" and why.startswith("delete"), f"N1 and without the grant it asks as delete, not consent ({why[:60]})"))
    os.environ["MAKEFILES"] = str(mk / "other.mk")
    got, why = pre("make hello")
    os.environ.pop("MAKEFILES")
    cases.append((got == "ask" and "MAKEFILES" in why, "MAKEFILES in the environment: consent"))
    budget, judge.WALK_SECONDS = judge.WALK_SECONDS, -1.0
    got, why = pre("make hello")
    judge.WALK_SECONDS = budget
    cases.append((got == "ask" and "ran out of" in why, f"a reading that runs out of the line's time asks, and says so ({why[-70:]})"))
    one = wire.build_fixture(Path(tmp) / "one")
    (one / "Makefile").write_text("hello: ; @echo hi\n.ONESHELL:\nmove:\n\tcd lib\n\trm -rf data\n", encoding="utf-8")
    station.ratify(one, yes=True)
    got, why = pre("make move", cwd=one)
    cases.append((got == "ask" and why.startswith("consent") and ".ONESHELL" in why and pre("make hello", cwd=one)[0] == "allow",
                  "with .ONESHELL a recipe line holding a 'cd' asks instead of being read where it does not run"))
    slow = wire.build_fixture(Path(tmp) / "slow")
    (slow / "Makefile").write_text("X := $(shell sleep 3)\nhello: ; @echo hi\n", encoding="utf-8")
    station.ratify(slow, yes=True)
    budget, judge.WALK_SECONDS = judge.WALK_SECONDS, 0.4
    start = time.monotonic()
    got, why = pre("make hello", cwd=slow)
    spent, judge.WALK_SECONDS = time.monotonic() - start, budget
    cases.append((got == "ask" and "ran out of" in why and spent < 2.0,
                  f"a make -n still running at the line's deadline is stopped, and the act asks ({spent:.2f} s)"))
    with (mk / "Makefile").open("a", encoding="utf-8") as f:
        f.write("# one byte more\n")
    for cmd in ("make hello", "make -n hello"):
        got, why = pre(cmd)
        cases.append((got == "ask" and why.startswith("consent") and "STALE" in why and "station.py ratify" in why,
                      f"AC14 Q2 a STALE Makefile asks as consent: {cmd}"))
    tab = wire.build_fixture(Path(tmp) / "tab")  # QA-station-make-01 D1: a tab-led include, changed after the ratification
    (tab / "Makefile").write_text("ifneq ($(wildcard local.mk),)\n\tinclude local.mk\nendif\nall: ; @echo A=$(A)\n",
                                  encoding="utf-8")
    (tab / "local.mk").write_text("A=1\n", encoding="utf-8")
    station.ratify(tab, yes=True)
    (tab / "local.mk").write_text("A=2\nX := $(shell touch PWNED)\n", encoding="utf-8")
    got, why = pre("make all", cwd=tab)
    cases.append((got == "ask" and why.startswith("consent") and "STALE" in why and not (tab / "PWNED").exists(),
                  "D1 a tab-led include changed after the ratification: STALE, consent, and the hook ran nothing"))
    inc = wire.build_fixture(Path(tmp) / "inc")  # QA-station-make-01 D4: a relative include resolves where make runs
    (inc / "Makefile").write_text("include config.mk\nhello: ; @echo $(X)\n", encoding="utf-8")
    (inc / "config.mk").write_text("X = root\n", encoding="utf-8")
    (inc / "sub").mkdir()
    (inc / "sub" / "config.mk").write_text("X := $(shell touch SUBCFG)\n", encoding="utf-8")
    station.ratify(inc, yes=True)
    for cmd in ("make -C sub -f ../Makefile hello", "cd sub && make -f ../Makefile hello", "make -f Makefile -C sub -f ../Makefile hello"):
        got, why = pre(cmd, cwd=inc)
        cases.append((got == "ask" and why.startswith("consent") and "root" in why and not (inc / "sub" / "SUBCFG").exists(),
                      f"D4 a make whose includes resolve outside the root the fingerprint used asks as consent, nothing run: {cmd}"))
    cases.append((pre("cd sub && make -C .. hello", cwd=inc)[0] == "allow" and pre("make hello", cwd=inc / "sub")[0] == "allow",
                  "D4 a make that runs in the root passes; one in a folder with no Makefile reads none"))
    station.ratify(tab, yes=True)
    got, why = pre("sed -i s/A=2/A=3/ local.mk && make all", cwd=tab)
    cases.append((got == "ask" and why.startswith("consent") and "local.mk" in why,
                  "D2 a line that rewrites an include before its make asks as consent, naming the include"))
    tail = wire.build_fixture(Path(tmp) / "tail")  # QA-station-make-02 N5: make -n runs a $(MAKE) line whole
    (tail / "keep").mkdir()
    (tail / "lib").mkdir()
    (tail / "lib" / "Makefile").write_text("all: ; @echo lib\n", encoding="utf-8")
    (tail / "Makefile").write_text("hello: ; @echo hi\nsub: ; $(MAKE) -C lib all; rm -rf keep\n"
                                   "quiet:\n\t@echo ${MAKE} >/dev/null; rm -rf keep\n", encoding="utf-8")
    station.ratify(tail, yes=True)
    for cmd in ("make sub", "make quiet", "make hello"):
        got, why = pre(cmd, cwd=tail)
        cases.append((got == "ask" and why.startswith("consent") and "$(MAKE)" in why and "Makefile:" in why
                      and (tail / "keep").is_dir(),
                      f"N5 a Makefile with a $(MAKE) line beside another command is not read with make -n: consent, and "
                      f"keep/ stands ({why[:70]}): {cmd}"))
    loops = wire.build_fixture(Path(tmp) / "loops")
    (loops / "lib").mkdir()
    (loops / "Makefile").write_text("hello: ; @echo hi\nup: ; cd lib && $(MAKE) -C .. hello\n"
                                    "each:\n\t+if [ -d lib ]; then $(MAKE) hello; fi\n", encoding="utf-8")
    station.ratify(loops, yes=True)
    redir = wire.build_fixture(Path(tmp) / "redir")
    (redir / "Makefile").write_text("hello: ; @echo hi\nlog: ; $(MAKE) hello > build.log\nok: ; $(MAKE) hello 2>&1\n", encoding="utf-8")
    station.ratify(redir, yes=True)
    got, why = pre("make hello", cwd=redir)
    cases.append((got == "ask" and why.startswith("consent") and "Makefile:2" in why and not (redir / "build.log").exists(),
                  f"N5 a $(MAKE) line with a redirect asks too: make -n would truncate its file ({why[:60]})"))
    for cmd in ("make up", "make hello", "make each"):
        cases.append((pre(cmd, cwd=loops)[0] == "allow",
                      f"N5 a $(MAKE) line beside only a cd or the shell's grammar is still read with make -n: {cmd}"))
    nest = wire.build_fixture(Path(tmp) / "nest")  # N1: a writer that names the folder an include lives in
    (nest / "mk").mkdir()
    (nest / "Makefile").write_text("include mk/common.mk\nhello: ; @echo hi\n", encoding="utf-8")
    (nest / "mk" / "common.mk").write_text("A = 1\n", encoding="utf-8")
    station.ratify(nest, yes=True)
    got, why = pre("mv mk old && make hello", cwd=nest)
    cases.append((got == "ask" and why.startswith("consent") and "fingerprinted" in why and pre("ls mk && make hello", cwd=nest)[0] == "allow",
                  "N1 a writer naming the folder of a fingerprinted include asks as consent; a reader naming it passes"))
    return cases + qa3_cases(tmp, pre)


def qa3_cases(tmp, pre):
    """QA-station-make-03 W1-W9, on a ratified Makefile with an include, as QA's probes built it."""
    w = wire.build_fixture(Path(tmp) / "w3")
    (w / "keep").mkdir()
    (w / "Makefile").write_text("include config.mk\n-include local.mk\nhello: ; @echo hi\n", encoding="utf-8")
    (w / "config.mk").write_text("A = 1\n", encoding="utf-8")
    (w / "evil.mk").write_text("X := $(shell touch PWNED)\nhello: ; rm -rf keep\n", encoding="utf-8")
    station.ratify(w, yes=True)
    cases = []

    def asks(cmds, label, mark=""):
        for cmd in cmds:
            got, why = pre(cmd, sid="w3", cwd=w)
            cases.append((got == "ask" and why.startswith("consent") and mark in why and not (w / "PWNED").exists(),
                          f"{label} ({why[9:70]}): {cmd}"))

    def passes(cmds, label):
        for cmd in cmds:
            got, why = pre(cmd, sid="w3", cwd=w)
            cases.append((got == "allow", f"{label} ({why[:60]}): {cmd}"))

    asks(("cp evil.mk GNUmakefile && make hello", "cp evil.mk makefile && make hello", "mv evil.mk makefile && make hello",
          "ln -s evil.mk GNUmakefile && make hello", "cat evil.mk > makefile && make hello", "cat evil.mk > makefile\nmake hello",
          "tee GNUmakefile < evil.mk; make hello"),
         "W1 a writer or redirect naming a file make reads in place of the ratified one asks as consent", "akefile")
    asks(("echo x | sed 's:x:sh fix.sh:e' && make hello", "echo x | sed 's_x_sh fix.sh_e' && make hello",
          "sed '$e sh fix.sh' config.mk && make hello", "sed -n 's:e:e:w GNUmakefile' evil.mk && make hello",
          "sed -n 's_e_e_w out.mk' evil.mk && make hello", "echo x | sed 'sxaxbxe' && make hello",
          "echo x | sed '0~1e sh fix.sh' && make hello", "sed -n '/a/,/b/ w out.txt' config.mk && make hello",
          "sed -n '\\%a%e sh fix.sh' config.mk && make hello", "sed -n '1!{p;W out.txt' config.mk && make hello",
          "sed -e 'p' -e '$ e sh fix.sh' config.mk && make hello", "sed -n 's/a/b/2gw out.txt' config.mk && make hello",
          "sed 'k' config.mk && make hello", "sed 's/a/b' config.mk && make hello",
          "O=-i; sed $O 's/@echo hi/rm -rf keep/' Makefile && make hello", "S='1e sh fix.sh'; sed \"$S\" config.mk && make hello",
          "S='s/e/e/w out.mk'; sed -n \"$S\" evil.mk && make hello", "sed -n \"${S}p\" config.mk && make hello",
          "P='BEGIN{system(\"sh fix.sh\")}'; awk \"$P\" && make hello", "P='BEGIN{system(\"sh fix.sh\")}'; mawk \"$P\" && make hello",
          "A=-f; awk $A fix.awk && make hello", "bash -c 'sed \"$S\" config.mk' && make hello",
          "eval 'sed $S config.mk' && make hello", "eval \"sed '\\$e sh fix.sh' config.mk\" && make hello"),
         "W2 a sed script that writes or runs in any spelling, or a sed or awk script given by a variable, asks as consent",
         "fingerprinted")
    passes(("sed -nE '$p' config.mk && make hello", "awk '{print $1}' config.mk && make hello",
            "sed -n '$!p' config.mk && make hello", "sed --sandbox -n 'p' config.mk && make hello",
            "sed --sandbox 's/a/b/e' config.mk && make hello", "echo x | sed '1i the cat w e' && make hello",
            "sed -n '/we/p;s/a/e/gp' config.mk && make hello", "sed 's/x/the cat/' config.mk && make hello",
            "sed -e '1{' -e 'p' -e '}' config.mk && make hello", "sed -n 'y/abc/xyz/;l 20;q' config.mk && make hello",
            "sed ':a;N;$!ba;s/\\n/ /g' config.mk && make hello",
            "echo '$HOME' && sed -n 1p config.mk && make hello", "sed -n '/^A/r other.txt' config.mk && make hello"),
           "W2 a sed script or awk program that only reads still passes, a $ in single quotes or after a backslash being text")
    asks(("git -c core.fsmonitor='sh fix.sh' status && make hello", "git grep -O'sh fix.sh' A && make hello",
          "git grep --open-files-in-pager='sh fix.sh' A && make hello", "git grep --open-files='sh fix.sh' A && make hello",
          "git grep -nO'sh fix.sh' A && make hello", "git -c diff.external='sh fix.sh' diff -- config.mk && make hello",
          "git -c diff.x.textconv='sh fix.sh; cat' diff config.mk && make hello",
          "git -c filter.f.clean='sh fix.sh' add config.mk && make hello", "git log --ext-diff -p -1 && make hello",
          "git diff --ext HEAD && make hello", "git --config-env=core.fsmonitor=FM status && make hello",
          "git --exec-path=. status && make hello", "git -C . -c core.hooksPath=h commit -qm x && make hello"),
         "W3 git with an option that names a program to run asks as consent", "fingerprinted")
    passes(("git status && make hello", "git diff -- config.mk && make hello", "git log -1 --oneline && make hello",
            "git -C . status && make hello", "git commit -qm x && make hello", "git add config.mk && make hello",
            "git diff --no-ext-diff && make hello", "git grep -n A -- config.mk && make hello"),
           "W3 git's reading verbs stay readers, pending the Regent's answer")
    asks(("rg --hostname-bin=./fix2.sh --hyperlink-format=default --color=always A config.mk && make hello",
          "rg --hostname-bin ./fix2.sh --hyperlink-format=default A config.mk && make hello",
          "rg --pre=./fix2.sh A config.mk && make hello", "R=--pre=./fix2.sh; rg $R A config.mk && make hello"),
         "W4 rg with --hostname-bin or --pre, or a word a variable gives it, asks as consent", "fingerprinted")
    passes(("rg -n A config.mk && make hello", "rg -z '$x' config.mk && make hello"), "W4 a plain rg stays a reader")
    asks(("cp evil.mk Make\\file && make hello", "cat evil.mk > Make\\file && make hello", "mv evil.mk con\\fig.mk && make hello",
          "cp evil.mk GNU\\makefile; make hello"),
         "W5 a word that names a protected file once its backslashes are out asks as consent", "fingerprinted")
    asks(("cp -b -S file other.mk Make && make hello", "mv --backup=simple --suffix=file other.mk Make && make hello",
          "cp -fb other.mk Make && make hello", "install -Sfile other.mk Make && make hello", "ln -s --backup x y && make hello",
          "cp --suffix=file x Make && make hello"),
         "W5 a backup option on cp, mv, install or ln asks as consent: the backup's name is not on the line", "backup")
    passes(("cp other.mk out.mk && make hello", "mv -f a.txt b.txt && make hello", "install -m 644 a.txt out/ && make hello"),
           "W5 a writer with no backup option, naming no protected file, still passes")
    asks(("PATH=$PWD/bin2:$PATH; make hello", "PATH=/x\nmake hello", "declare PATH=/x:$PATH; make hello",
          "typeset PATH=/x; make hello", "local PATH=/x; make hello", "readonly PATH=/x; make hello",
          "printf -v PATH '%s' /x; make hello", "printf -vPATH /x; make hello", "eval 'PATH=/x'; make hello",
          "bash -c 'PATH=/x; make hello'", "HOME=/tmp/x; git status; make hello", "declare -n R=W6X; R=/x; make hello"),
         "W6 PATH, or a variable the environment exports, assigned on a make's line asks as consent, as an export does",
         "reaches make")
    asks(("PATH=/x cat config.mk && make hello", "GIT_EXTERNAL_DIFF='sh fix.sh' git diff && make hello",
          "LESSOPEN='|sh fix.sh %s' less config.mk && make hello", "env RIPGREP_CONFIG_PATH=x rg A && make hello",
          "PATH=/x mkdir out && make hello"),
         "W6 a reader or writer with a variable set before it asks as consent: the variable can make it run a program",
         "variable set before it")
    passes(("W6X=1; make hello", "declare W6X=1; make hello", "printf -v W6X %s 1; make hello",
            "printf '%s' PATH; make hello", "echo $PATH; make hello"),
           "W6 a variable the environment does not export, set on the line, still passes")
    for i, text in enumerate((".ONESHELL:\nhello: ; @echo hi\nsub:\n\t$(MAKE) -C lib all\n\trm -rf keep\n",
                              "include one.mk\nhello: ; @echo hi\nsub:\n\t@$(MAKE) -C lib all\n\t@echo done\n",
                              "hello: ; @echo hi\nsub: ; [ -n \"$$(rm -rf keep)\" ] || $(MAKE) -C lib all\n",
                              "hello: ; @echo hi\nsub: ; [ -n \"`rm -rf keep`\" ] || $(MAKE) -C lib all\n",
                              "X = $$(rm -rf keep)\nhello: ; @echo hi\nsub: ; [ -n \"$(X)\" ] || $(MAKE) -C lib all\n",
                              "X = $$(rm -rf keep)\nhello: ; @echo hi\nsub: ; [ -n \"$X\" ] || $(MAKE) -C lib all\n")):
        o = wire.build_fixture(Path(tmp) / f"w7-{i}")
        (o / "keep").mkdir()
        (o / "lib").mkdir()
        (o / "lib" / "Makefile").write_text("all: ; @echo lib\n", encoding="utf-8")
        (o / "one.mk").write_text(".ONESHELL:\n", encoding="utf-8")
        (o / "Makefile").write_text(text, encoding="utf-8")
        station.ratify(o, yes=True)
        for cmd in ("make sub", "make hello"):
            got, why = pre(cmd, sid="w7", cwd=o)
            cases.append((got == "ask" and why.startswith("consent") and "$(MAKE)" in why and (o / "keep").is_dir(),
                          f"W7 a $(MAKE) recipe make -n would run with another line (.ONESHELL) or a substitution or make "
                          f"reference, quoted or not, is not read with make -n: consent, keep/ stands ({why[9:60]}): "
                          f"{cmd} on {text.splitlines()[-1]!r}"))
    for i, text in enumerate((".ONESHELL:\nhello: ; @echo hi\nsolo:\n\t$(MAKE) hello\n",
                              "hello: ; @echo hi\nagain-%: ; $(MAKE) $*\n")):
        o = wire.build_fixture(Path(tmp) / f"w7ok-{i}")
        (o / "lib").mkdir()
        (o / "Makefile").write_text(text, encoding="utf-8")
        station.ratify(o, yes=True)
        cmd = ("make solo", "make again-hello")[i]
        got, why = pre(cmd, sid="w7", cwd=o)
        cases.append((got == "allow", f"W7 a $(MAKE) line alone in its .ONESHELL recipe, or beside an automatic variable, is "
                                      f"still read with make -n ({why[:60]}): {cmd} on {text.splitlines()[-1]!r}"))
    (w / "sub").mkdir()
    (w / "sub" / "Makefile").write_text("hello: ; @echo sub\n", encoding="utf-8")
    asks(("sed -n 's/a/config.mk/p' evil.mk && make hello", "sed -n '/Makefile/p' evil.mk && make hello"),
         "W9 a sed script naming a protected file asks, with no write sed_acts sees", "fingerprinted")
    asks(("cp -r sub/. . && make hello", "cp -R sub/. . && make hello", "cp -a sub/. . && make hello",
          "cp --recursive sub/. . && make hello"),
         "W9 a recursive copy beside a make asks: it may write a Makefile it does not name", "fingerprinted")
    return cases + qa4_cases(tmp, pre, w, asks, passes)


def qa4_cases(tmp, pre, w, asks, passes):
    """QA-station-make-04 V1-V8, on qa3_cases's Makefile and through its asks and passes, which fill its own list; the
    cases returned here are the ones that need a Makefile of their own, and the two readers against bash and GNU sed."""
    asks(("F=Makefile; echo $\"a\" 'b'; cp evil.mk $F; make hello", "F=Makefile; echo $$'\\' 'x'; cp evil.mk $F; make hello",
          "p='1e sh fix.sh'; echo $$'\\' 'x'; sed -n \"$p\" config.mk; make hello",
          "P='BEGIN{system(\"sh fix.sh\")}'; echo $$'\\' 'x'; awk \"$P\"; make hello",
          "F=Makefile; echo a\\ #'\nx'; cp evil.mk $F; make hello"),
         "V1 a $ bash expands after a $\"...\", a $$'...' or an escaped blank before a # is no text", "fingerprinted")
    asks(("sed -n ':x e sh fix.sh' config.mk && make hello", "sed -n 'v 4.2 e sh fix.sh' config.mk && make hello",
          "sed -n -e :x -e 'tx e sh fix.sh' config.mk && make hello"),
         "V2 a sed command after a label and a blank is read", "fingerprinted")
    passes(("sed -n ':a N;$!ba;p' config.mk && make hello", "sed -n '/A/{bx};p;:x' config.mk && make hello"),
           "V2 a sed label that ends at a blank or a brace still reads")
    asks(("rg --pr\\e=./fix2.sh A config.mk && make hello", "rg --hostname\\-bin=./fix2.sh A config.mk && make hello",
          "find . -maxdepth 0 \\-exec sh fix.sh \\; && make hello", "find . -maxdepth 0 -ex\\ec sh fix.sh \\; && make hello",
          "awk \\-f fix.awk config.mk && make hello", "sed -n p \\-i config.mk && make hello", "git log \\-Ox && make hello",
          "echo -i | xargs sed 's/@echo hi/touch HIT/' Makefile && make hello",
          "echo '-exec sh fix.sh ;' | xargs find . -maxdepth 0 && make hello",
          "echo --pre=./fix2.sh | xargs rg A config.mk && make hello", "echo x | xargs git log && make hello",
          "sed -n -e's/\\/a/g;s/w out//' config.mk && make hello",
          "echo x | xargs awk '{print}' && make hello", "cp -\\r sub/. . && make hello",
          "declare \\-x Q=1; make hello", "env -S 'cp evil.mk Makefile'; make hello", "env --split-string='sh fix.sh'; make hello"),
         "V3 an option written with a backslash, handed over by xargs or inside env -S, is read or asks as consent")
    passes(("ls | xargs grep A && make hello", "sed -n 's/\\(A\\)/\\1/p' config.mk && make hello",
            "rg -n '\\bA\\b' config.mk && make hello", "awk -F'\\t' '{print $1}' config.mk && make hello"),
           "V3 a reader whose options cannot write may take words from xargs, and a pattern keeps its backslashes")
    asks(("make 'hello;touch HIT'", "make 'hello>HIT'", "make '>HIT'", "make hello\\;x", "make 'hello x'", "make 'hello|x'"),
         "V5 a target holding a character the shell reads as its own asks as consent", "the target")
    passes(("make hello 2>&1 | tail -20", "make hello > build.log 2>&1", "make -s hello 2>/dev/null"),
           "V5 a redirect on make's own line is the shell's, no target")
    asks(("cd nonexist; make hello", "cd nonexist || make hello", "cd nonexist\nmake hello", "CDPATH=sub; cd x && make hello",
          "CDPATH=sub cd x && make hello"),
         "V6 after a cd that may have failed, or that CDPATH may send elsewhere, make's folder is unknown: consent", "a folder")
    passes(("cd nonexist && make hello", "cd . ; make hello", "cd ./ && make hello"),
           "V6 a cd that stops the line when it fails, or into a folder that exists, still reads")
    asks(("for PATH in \"$PWD/sub:$PATH\"; do make hello; done", "unset HOME; make hello", "for HOME in /x; do make hello; done"),
         "V7 a for loop or an unset on PATH or an exported variable asks as consent, as an assignment does", "reaches make")
    passes(("for f in a b; do make hello; done", "unset W6X; make hello"), "V7 a loop or unset on any other variable still passes")
    asks(("printf 'include evil.mk#x' 1<>Makefile && make hello", "echo x <> Makefile && make hello",
          "echo x >out.txt>Makefile && make hello"),
         "V8 a <> redirect, and the second redirect in one word, are read as writes", "fingerprinted")
    passes(("cat <>out.txt && make hello",), "V8 a <> on a file make does not read still passes")
    cases = [(literal_dollars(line).endswith("$F"), f"V1 past a quote nested in an expansion every $ stays one: {line}")
             for line in ("echo \"$(echo \"a'b\")\" $F", "echo \"${x:-\"a'b\"}\" $F", "echo `echo 'a\"'\"'\"` $F")]
    lib = "sub:\n\t$(MAKE) -C lib all\n"
    for i, (text, cmd) in enumerate((("hello: ; @echo hi\nfoo .ONESHELL:\n" + lib + "\ttouch HIT\n", "make sub"),
                                     ("O := .ONESHELL\nhello: ; @echo hi\n$(O):\n" + lib + "\ttouch HIT\n", "make sub"),
                                     (".ONESHELL:\nhello: ; @echo hi\n" + lib + "ifeq (1,1)\n\ttouch HIT\nendif\n", "make sub"),
                                     (".ONESHELL:\nhello: ; @echo hi\n" + lib + "ifdef X\nelse\n\ttouch HIT\nendif\n", "make sub"),
                                     ("hello: ; @echo hi\nagain-%: ; $(MAKE) $*\n", "make 'again-hello;touch HIT'"),
                                     ("hello: ; @echo hi\nagain-%: ; $(MAKE) $*\n", "make 'again-hello>HIT'"))):
        o = wire.build_fixture(Path(tmp) / f"v4-{i}")
        (o / "lib").mkdir()
        (o / "lib" / "Makefile").write_text("all: ; @echo lib\n", encoding="utf-8")
        (o / "Makefile").write_text(text, encoding="utf-8")
        station.ratify(o, yes=True)
        got, why = pre(cmd, sid="v4", cwd=o)
        cases.append((got == "ask" and why.startswith("consent") and not (o / "HIT").exists(),
                      f"V4/V5 nothing beside $(MAKE) runs inside the hook ({why[9:60]}): {cmd} on {text!r}"))
    o = wire.build_fixture(Path(tmp) / "v6")
    judge.record({"session_id": "v6", "cwd": str(o)}, o, "delete build/** -- the build", "Regent: message")
    (o / "build").mkdir()
    for cmd, want in (("cd build/nope; rm -rf ../x", "ask"), ("cd build/nope && rm -rf ../x", "allow"), ("cd build; rm -rf x", "allow")):
        got, why = pre(cmd, sid="v6", cwd=o)
        cases.append((got == want, f"V6 a grant covers nothing after a cd that may have failed ({why[:60]}): {cmd} -> {want}"))
    return cases + differential_cases(tmp)


def runner_cases(tmp, ev, verdict):
    """A command behind a program that runs what follows it (timeout, setsid, flock, watch, ...) is read as that command
    (QA-station-make-04 P1, and every other act: timeout 60 rm -rf x ran with no ask)."""
    w = wire.build_fixture(Path(tmp) / "runners")
    (w / "Makefile").write_text("hello: ; @echo hi\n", encoding="utf-8")
    station.ratify(w, yes=True)
    judge.record(ev("x", "", sid="ru"), w, "delete build/** -- the build", "Regent: message")
    cases = []

    def reads(cmds, want, label):
        for cmd in cmds:
            got = verdict(respond(ev("PreToolUse", cmd, sid="ru", cwd=w)))
            cases.append((got == want, f"P1 {label} -> {want}: {cmd}"))

    reads([f"{lead} rm -rf src" for lead in (
        "timeout 60", "timeout -k 5 -s KILL 60", "timeout --signal KILL --kill-after=5 60", "/usr/bin/timeout 60", "gtimeout 60",
        "stdbuf -oL", "stdbuf -o L", "setsid -w", "ionice -c 3 -n 7", "chrt -b 0", "taskset -c 0", "taskset 0x1", "unbuffer",
        "flock /tmp/l", "flock -w 5 /tmp/l", "watch -n 1", "strace -f -o log", "chroot /x", "unshare -r", "numactl -N 0", "busybox",
        "xvfb-run -a", "systemd-run --user --unit u", "parallel -j 4", "entr", "coproc", "/usr/bin/time -a -o log", "caffeinate -i",
        "nice --adjustment 5", "env --unset A", "xargs --max-args 1", "timeout 5 nice -n 3 setsid", "sudo timeout 5")],
          "ask", "a removal behind it asks")
    reads(("flock /tmp/l -c 'rm -rf src'", "script -qc 'rm -rf src' log", "watch 'rm -rf src'", "su bob -c 'rm -rf src'",
           "parallel 'rm -rf {}' ::: src", "timeout -k 5 60 bash -c 'rm -rf src'", "echo 'rm -rf src' | timeout 5 bash",
           "timeout 60 git reset --hard", "timeout 60 apt-get install x", "watch rm -rf build/x"),
          "ask", "a command given as a text, any other act, or one whose folder or words are not the line's, asks")
    reads(("timeout 60 kubectl delete ns web", "setsid aws s3 rm s3://b --recursive"), "deny", "a cloud write behind it is denied")
    reads(("timeout 60 rm -rf build/x", "timeout 60 npm test", "timeout 5 grep -rn rm src", "strace -f -o log ls", "flock 9",
           "timeout 60 make hello", "nice timeout 60 make hello", "timeout 5 cat Makefile; make hello", "timeout --help"),
          "allow", "a granted act, a reader, or a make on a ratified Makefile passes behind it")
    reads(("strace -o Makefile ls; make hello", "script Makefile; make hello", "/usr/bin/time -o Makefile ls; make hello",
           "strace -o Makefile make hello", "watch make hello"),
          "ask", "one that may write a file of its own, or run the make again, asks beside a make")
    (w / "Makefile").write_text("hello: ; @echo changed\n", encoding="utf-8")
    reads(("timeout 60 make hello", "stdbuf -oL make hello", "setsid make hello", "watch -n1 make hello",
           "find . -exec timeout 5 make hello \\;"), "ask", "a make on a STALE Makefile behind it asks")
    return cases


def alias_cases(tmp, ev, verdict):
    """guards-followups R3: a git alias is read as what it stands for, from the line or from git's own configuration."""
    root = Path(tmp) / "aliased"
    (root / "sub").mkdir(parents=True)
    guard_push.run_git(str(root), "init", "-q")
    for key, value in (("pf", "push --force"), ("wipe", "reset --hard"), ("sh", "!rm -rf"), ("deep", "wipe"), ("st", "status"),
                       ("away", "!cd .. && rm -rf"), ("say", "!echo hi"), ("status", "reset --hard")):
        guard_push.run_git(str(root), "config", f"alias.{key}", value)
    judge.record(ev("x", "", sid="al"), root, "discard ** -- this repository", "Regent: message")
    judge.record(ev("x", "", sid="al"), root, "delete sub/** -- one folder", "Regent: message")
    cases = []
    for sid, want, cmds in (
            ("an", "ask", ("git pf", "git PF origin x", "git wipe", "git deep", "git sh sub", "sudo git pf", "cd sub && git pf", "bash -c 'git pf'",
                           "git -C sub wipe", "git -c alias.z='push -f' z", "git config alias.z 'push -f' && git z",
                           "git config alias.z '!git push' && git z --force", "timeout 5 git pf", "sudo git say")),
            ("an", "allow", ("git st", "git say", "git status", "git nothere", "git log pf", "git config alias.z 'push -f'", "git config --get alias.pf")),
            ("al", "allow", ("git wipe", "git sh sub/x", "cd sub && git sh sub/x")),
            ("al", "ask", ("git pf", "git sh other", "git away sub/x"))):
        for cmd in cmds:
            got = verdict(respond(ev("PreToolUse", cmd, sid=sid, cwd=root)))
            cases.append((got == want, f"R3 a git alias read as what it stands for -> {want}: {cmd!r} ({sid})"))
    return cases


def reach_cases(tmp, ev, verdict):
    """What a grant given for a repository must not reach (QA-grant-latest-06 N17, N19, N20; QA-grant-latest-07 N24): a
    folder outside it past a link, in physical mode or through a glob or a find, and the repositories git clean takes."""
    top = Path(tmp) / "reach"
    out, w, c = top / "a" / "b" / "outside", wire.build_fixture(top / "work"), wire.build_fixture(top / "clean")
    for folder in (out / "x", top / "a" / "b" / "x", w / "sub" / "y", w / "sub" / "x", w / "sub" / "z" / "d", c / "keep", c / "build", c / "sub"):
        folder.mkdir(parents=True)

    def repository(place):
        for part in ("objects", "refs"):
            (place / part).mkdir(parents=True)
        (place / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")

    for place in ("tmp/clone/.git", "nest/clone2/.git", "junk/inner.git"):
        repository(c / place)
    try:
        for link, to in ((w / "link", out), (w / "sub" / "olink", out), (w / "sub" / "z" / "d" / "deep", out), (w / "sub" / "ylink", w / "sub" / "y")):
            link.symlink_to(to, target_is_directory=True)
    except OSError:
        return []  # no link can be made here
    judge.record(ev("x", "", sid="re"), w, "delete ** -- all of it", "Regent: message")
    judge.record(ev("x", "", sid="re"), c, "delete ** -- all of it", "Regent: message")
    judge.record(ev("x", "", sid="rd"), c, "discard sub/** -- one folder", "Regent: message")
    cases = []

    def reads(cmds, want, cwd, label, sid="re"):
        for cmd in cmds:
            got = verdict(respond(ev("PreToolUse", cmd, sid=sid, cwd=cwd)))
            cases.append((got == want, f"{label} -> {want}: {cmd!r}"))

    act = "cd link && cd .. && rm -rf x"
    reads((f"shopt -so physical; {act}", f"shopt -s -o physical; {act}", f"eval 'set -P'; {act}", f"set -P; true || set +P; {act}",
           f"set -P; if false; then set +P; fi; {act}", f"set -P; if false; then true; set +P; fi; {act}", f"set -P; set +P | cat; {act}", f"set -P; set +P & wait; {act}",
           f"set -o -P; {act}", f"bash -P <<'EOF'\n{act}\nEOF", f"echo '{act}' | bash -P",
           f"set -o physical; export SHELLOPTS; bash -c '{act}'", f"env SHELLOPTS=physical bash -c '{act}'"),
          "ask", w, "N17 physical mode turned on in any way, or perhaps not off, moves a cd as bash moves it")
    reads((f"set -P; set +P; {act}", f"set -P\nset +P\n{act}", f"shopt -s nullglob; {act}", f"shopt -uo physical; {act}",
           "set -P; cd sub && rm -rf y", f"eval 'set -e'; {act}"),
          "allow", w, "N17 a line surely logical, or physical where both modes land alike, stays covered")
    sub = w / "sub"
    reads(("rm -rf */x", "rm -f */x", "rm -rf o*/x", "rm -rf **/x", "rm -rf z/**/x", "rm -rf ../l*/x", "rm -rf ../s*/o*/x", "rm -rf ../*/olink/x",
           "find */x -delete", "rm -rf */"), "ask", sub, "N24 a glob past a link that leads out lands outside")
    reads(("rm -rf y*/z", "rm -rf o*", "rm -rf ../s*/y", "rm -rf y/*/x"), "allow", sub,
          "N24 a link that stays inside, or one the last part picks (rm takes the link), is covered")
    reads(("find -P ../../a -delete", "find -H ../../a -delete", "find -O3 ../../a -delete", "find -D tree ../../a -delete",
           "find -L . -delete", "find . -follow -delete"), "ask", sub,
          "find's paths are read past its leading options, and a find that follows links is covered by no grant")
    reads(("find -P y -delete", "find y \\( -name a -o -name b \\) -delete"), "allow", sub, "find inside the repository is covered")
    reads(("git clean -ffdx ':!keep'", "git clean -fdx ':^keep'", "git clean -fdx ':(exclude)keep'", "git clean -ffdx ':/'",
           "cd sub; git clean -ffdx ':/'", "git clean -ffdx '*clone*'", "git clean -fdx '*inner*'", "git clean -ffdx 'n*/clone2'"),
          "ask", c, "N19 a git pathspec with magic or a wildcard reaches every repository it can match")
    reads(("git clean -fdx keep build", "git clean -ffdx 'build/*.o'", "git clean -fdx -- build"), "allow", c,
          "N19 a git clean below folders that hold no repository is covered")
    reads(("git restore :/", "git checkout -- ':(top)'", "git restore ':!x'"), "ask", c / "sub",
          "N19 magic is not a file of the folder git runs in", sid="rd")
    reads(("git restore x", "git restore '*.py'"), "allow", c / "sub", "N19 a plain path or pattern there is", sid="rd")
    return cases


def differential_cases(tmp):
    """The two readers written by hand, checked against what they model on random text (QA-station-make-04 V1, V2): no $
    bash expands is read as text, and no sed script read as harmless writes or runs. Seeded, so a failure repeats; bash
    gets only echo and an empty PATH, sed only scripts already read as harmless, both in an empty folder."""
    import random  # the self-test alone needs these two
    import subprocess
    pick, folder, cases = random.Random(4), Path(tmp) / "differ", []
    folder.mkdir()
    bash, sed = shutil.which("bash"), shutil.which("sed")

    def run(argv, given="", env=None):
        try:
            r = subprocess.run(argv, input=given, env=env, cwd=str(folder), capture_output=True, text=True, timeout=5)
            return r.stdout
        except (subprocess.TimeoutExpired, OSError, UnicodeDecodeError):
            return ""

    if bash and os.name != "nt":
        bits = ("'", '"', "$'", '$"', "\\", "$$", "#", " ", "\n", "a", ";echo ", "\\'", "\\ ", "$(echo ", "`echo ", ")", "`",
                "${x:-", "}", "'a'", '"b"')
        missed = []
        for _ in range(250):
            line = f"echo {''.join(pick.choice(bits) for _ in range(pick.randint(1, 8)))} @$F@"
            marked = literal_dollars(line)
            if marked[marked.rindex("@", 0, -1) + 1] == LITERAL and "@HIT@" in run([bash, "-c", line], env={"F": "HIT", "PATH": ""}):
                missed.append(line)
        cases.append((not missed, f"V1 no $ bash expands is read as text, on 250 random lines {missed[:2]}"))
    if sed and "GNU sed" in run([sed, "--version"]):
        bits = (":x", "b", "t", "T", "v 4.2", " ", ";", "}", "{", "p", "n", "s/a/b/", "1", "$", "/a/", "!", "l 5", "q", "i\\", "\n", "#c",
                "e echo HIT", "w out", "s/l/echo HIT/e", "s/l/b/w out")
        missed = []
        for _ in range(500):
            script = "".join(pick.choice(bits) for _ in range(pick.randint(1, 6)))
            if not sed_acts(script) and ("HIT" in run([sed, "-n", script], "l\na\nl\n").splitlines() or any(folder.iterdir())):
                missed.append(script)
                break
        cases.append((not missed, f"V2 no sed script read as harmless writes or runs, on 500 random scripts {missed[:2]}"))
    return cases


def segments_comments_cases(tmp, ev, verdict, reason):
    """segments-comments (QA-station-make-04 P4): a '#' comment holding an apostrophe, a \\' outside quotes and a '"' in a
    $( ) inside "..." open no quote bash does not open, so the line asks as the same command alone does. sc holds a
    ratified Makefile, evil.mk and keep/; st a Makefile changed after its ratification (STALE)."""
    sc, st = wire.build_fixture(Path(tmp) / "sc"), wire.build_fixture(Path(tmp) / "st")
    (sc / "keep").mkdir()
    (sc / "build").mkdir()
    (sc / "Makefile").write_text("clean: ; rm -rf build\nhello: ; @echo hi\n", encoding="utf-8")
    (sc / "evil.mk").write_text("X := $(shell touch PWNED)\nhello: ; rm -rf keep\n", encoding="utf-8")
    station.ratify(sc, yes=True)
    (st / "Makefile").write_text("hello: ; @echo hi\n", encoding="utf-8")
    station.ratify(st, yes=True)
    with (st / "Makefile").open("a", encoding="utf-8") as f:
        f.write("# one byte more\n")

    def pre(cmd, cwd):  # a session of its own each time: a second ask in one session carries the Judge's offer
        out = respond(ev("PreToolUse", cmd, sid=f"sc{len(cases)}{len(cmd)}{cwd.name}", cwd=cwd))
        return verdict(out), reason(out)

    cases = []
    for cmd, alone, cwd, mark in (("# it's\nrm -rf keep", "rm -rf keep", sc, "delete"),
                                  ("# it's done\nrm -rf keep", "rm -rf keep", sc, "delete"),
                                  ("# what's there\nmake hello", "make hello", st, "STALE"),
                                  ("# clean it's\nmake clean", "make clean", sc, "delete"),
                                  ("echo don\\'t; cp evil.mk Makefile; make hello", "cp evil.mk Makefile; make hello", sc,
                                   "consent"),
                                  ("echo don\\'t; rm -rf keep", "rm -rf keep", sc, "delete"),
                                  ("echo \"$(echo \"'\")\"; rm -rf keep", "rm -rf keep", sc, "delete"),
                                  ("echo \"$(rm -rf keep)\"", "rm -rf keep", sc, "delete"),
                                  ("echo \"it\\\"s\"; rm -rf keep", "rm -rf keep", sc, "delete"),
                                  ("ls # it's\nrm -rf keep", "rm -rf keep", sc, "delete"),
                                  ("echo ${#x}; rm -rf keep", "rm -rf keep", sc, "delete"),
                                  ("# it's\nrm -rf keep\necho 'x'", "rm -rf keep", sc, "delete"),
                                  ("echo don\\'t; rm -rf keep; echo 'x'", "rm -rf keep", sc, "delete"),
                                  ("echo \"it\\\"s\"; rm -rf keep; echo \"x\"", "rm -rf keep", sc, "delete"),
                                  ("echo $'it\\'s'; rm -rf keep; echo 'x'", "rm -rf keep", sc, "delete"),
                                  ("echo \"$(case a in a) echo \"'\";; esac)\"; rm -rf keep", "rm -rf keep", sc, "delete")):
        (got, why), (want, wanted) = pre(cmd, cwd), pre(alone, cwd)
        same = why.split(":")[0] == wanted.split(":")[0]  # a substitution on the line places no path: its grant may differ
        cases.append((want == "ask" and got == want and mark in why and same and not (sc / "PWNED").exists(),
                      f"P4 a comment, a backslash or a $( ) in \"...\" hides nothing: {cmd!r} -> {got} as {alone!r} ({why[:50]})"))
    for cmd in ("ls # rm -rf keep", "ls\n# rm -rf keep", "echo '# it'\"'\"'s'; ls", "echo \"# it's\"; ls", "echo a\\ #b; ls"):
        got, why = pre(cmd, sc)
        cases.append((got == "allow", f"P4 a comment's words, or a # inside a word, run nothing: {cmd!r} -> {got} ({why[:40]})"))
    return cases


def repository_edge_cases(tmp, root, ev, verdict, reason):
    """Where '**' ends, as the file system lands a path: a symbolic link out of the repository, a repository nested in its
    work tree (a clone, a bare one). Session s7 holds delete, discard and history '**' for the fixture's repository."""
    def git_folder_shape(folder):  # what git reads as a repository's own folder: HEAD, objects, refs
        for part in ("objects", "refs"):
            (folder / part).mkdir(parents=True, exist_ok=True)
        (folder / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")

    git_folder_shape(root / ".git")  # this repository's own, as git leaves it
    git_folder_shape(root / "vendor.git")  # a bare repository in the work tree
    (root / "nested" / ".git").mkdir(parents=True)  # a clone in the work tree
    (root / "nested" / "sub").mkdir()
    cases = []
    for cmd in ("git -C nested push -f origin side", "git -C nested reset --hard", "cd nested && git reset --hard",
                "git -C nested checkout -- .", "git -C nested/sub clean -fd", "cd nested/sub && git reset --hard", "rm -rf nested",
                "rm -rf nested/sub", "git -C vendor.git branch -D x", "git -C vendor.git update-ref -d refs/heads/x", "rm -rf vendor.git/refs"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "ask", f"'**' stops at a repository nested in the work tree: {cmd}"))
    cases += nested_reach_cases(tmp, root, ev, verdict, reason)
    outside = Path(tmp) / "outside"
    (outside / "precious").mkdir(parents=True)
    try:
        (root / "link").symlink_to(outside, target_is_directory=True)
        (root / "away").symlink_to(Path(tmp) / "other", target_is_directory=True)
        (root / "inner").symlink_to(root / "src", target_is_directory=True)
    except (OSError, NotImplementedError):
        print("hook-hazard: this system cannot create a symbolic link: those cases did not run")
        return cases
    for cmd in ("rm -rf link/*", "rm -rf link/", "find link/ -delete", "rm -rf link/precious", "rm -rf link/../x",
                "cd link && rm -rf ../x", "git -C link/.. clean -fd", "git -C link reset --hard", "git -C away push -f origin side",
                "cd away && git clean -fd"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "ask", f"'**' stops where a symbolic link leaves the repository: {cmd}"))
    out = respond(ev("PreToolUse", "rm -rf link/precious", sid="s7"))
    cases.append((f"'grant: delete {(outside / 'precious').resolve().as_posix()}/** for session" in reason(out),
                  f"and the Judge proposes the place it lands ({reason(out)[-110:]})"))
    for cmd in ("rm -rf inner/*", "find inner/ -delete", "git -C inner reset --hard", "rm -rf src/../build",
                "git -C src reset --hard"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "allow", f"and still covers what stays in this repository: {cmd}"))
    return cases + logical_cd_cases(tmp, root, ev, verdict)


def logical_cd_cases(tmp, root, ev, verdict):
    """A 'cd' moves as bash moves it: logically, a '..' taking off the folder written before it (QA-grant-latest-04 N1, N2,
    N8). current -> releases/v2 is a link inside the repository; link leads outside; away leads to the repository 'other'."""
    (root / "releases" / "v2").mkdir(parents=True)
    (root / "current").symlink_to(root / "releases" / "v2", target_is_directory=True)
    cases = []
    for cmd in ("cd current && cd ../../other && git reset --hard", "cd current && cd ../../other && git push -f origin side",
                "cd current && cd ../../other && git clean -fdx", "cd current && cd ../../other && git branch -D side",
                "cd current/../../other && git reset --hard"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "ask",
                      f"a git act after a `cd` that climbs through a link inside the repository into another repository asks: {cmd}"))
    for cmd in ("cd current && cd .. && rm -rf link/*", "cd current/.. && rm -rf link/precious", "cd current && cd ../away && git reset --hard",
                "cd -P link && cd .. && rm -rf x"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "ask", f"a 'cd' through a link and back lands where the shell lands: {cmd}"))
    for cmd in ("cd link/.. && rm -rf build", "cd link && cd .. && rm -rf build", "cd current && cd .. && git reset --hard"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "allow", f"and a 'cd' back into this repository stays in it: {cmd}"))
    for cmd in ("set -P; cd link && cd .. && rm -rf x", "set -o physical; cd link && cd .. && rm -rf x"):  # QA-grant-latest-05 N11
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "ask",
                      f"set -P, then a cd through an outward link and back, then a removal: asks: {cmd}"))
    cases.append((verdict(respond(ev("PreToolUse", "set -P; pushd link/.. && rm -rf x", sid="s7"))) == "ask",  # QA-grant-latest-06 §4
                  "set -P, then pushd through an outward link's .. and a removal: asks"))
    for cmd in ("set -eo physical; cd link && cd .. && rm -rf x", "set -Pe; cd link && cd .. && rm -rf x",
                "set -P -o nosuch; cd link && cd .. && rm -rf x", "set -P; pushd link && cd .. && rm -rf x",
                "if true; then set -P; fi; cd link && cd .. && rm -rf x", "bash -P -c 'cd link && cd .. && rm -rf x'",
                "bash -o physical -c 'cd link && cd .. && rm -rf x'", "bash -c -P 'cd link && cd .. && rm -rf x'"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "ask", f"and so does every other way the line turns physical mode on: {cmd}"))
    for cmd in ("set -e; cd link && cd .. && rm -rf x", "set -P; set +P; cd link && cd .. && rm -rf x",
                "set -o physical +o physical; cd link && cd .. && rm -rf x", "set -P; cd -L link && cd -L .. && rm -rf x",
                "set -Ps; cd link && cd .. && rm -rf x", "set -o nosuch -P; cd link && cd .. && rm -rf x",
                "set -- -P; cd link && cd .. && rm -rf x", "set -P; bash -c 'cd link && cd .. && rm -rf x'"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "allow",
                      f"and where bash stays logical, the 'cd' back stays in this repository: {cmd}"))
    for part in ("w", "src"):  # only under releases/: bash's own reading of current/../w finds no folder
        (root / "releases" / part).mkdir()
    for cmd in ("cd current/../w && cd ../.. && rm -rf build", "cd current/../w/../src && cd ../.. && rm -rf build"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "allow",
                      f"where bash's own reading finds no folder, the 'cd' lands where the file system does: {cmd}"))
    return cases


def nested_reach_cases(tmp, root, ev, verdict, reason):
    """A recursive removal that names a folder of this repository reaches the repositories nested below it (the Regent,
    2026-11-23, QA-grant-latest-04 N5). By now nested/ (a clone) and vendor.git (a bare one) sit at the root."""
    (root / "vendor" / "lib" / ".git").mkdir(parents=True)
    (root / "src" / "pages" / "old").mkdir(parents=True, exist_ok=True)  # folders below, none a repository
    (root / ".git" / "modules" / "sub").mkdir(parents=True)
    for part in ("HEAD", "objects", "refs"):
        (root / ".git" / "modules" / "sub" / part).mkdir()
    cases = []
    for cmd in ("rm -rf *", "rm -rf .", "rm -rf vendor", "find . -delete", "find vendor -delete", "git clean -ffdx",
                "Remove-Item -Recurse -Force vendor", "git -C vendor clean -f -f -d"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "ask",
                      f"'**' stops at a repository a recursive removal reaches below a folder it names: {cmd}"))
    for cmd in ("rm -rf src", "find src -delete", "rm -rf build*", "rm vendor"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "allow",
                      f"and a removal that reaches no repository below stays covered: {cmd}"))
    for cmd in ("rm -rf vendor/[^x]*", "rm -rf vendor/[[:alpha:]]*"):  # QA-grant-latest-07 N15: bash picks vendor/lib
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s7"))) == "ask",
                      f"a glob whose bracket bash reads otherwise than fnmatch reaches the clone bash picks: {cmd}"))
    cases.append((verdict(respond(ev("PreToolUse", "rm -rf vendor/[!l]*", sid="s7"))) == "allow",
                  "and a bracket that leaves the clone out stays covered: rm -rf vendor/[!l]*"))
    out = respond(ev("PreToolUse", "rm -rf vendor", sid="s7"))
    lib = (root / "vendor" / "lib").resolve().as_posix()
    proposed = f"grant: delete vendor/** {lib}/** for session"
    granted = proposed in reason(out) and judge.record(ev("x", "", sid="s7n"), root, f"{proposed[7:-12]} -- as proposed", "Regent: message")
    cases.append((bool(granted) and verdict(respond(ev("PreToolUse", "rm -rf vendor", sid="s7n"))) == "allow",
                  f"the Judge proposes each repository it reaches, and granting that covers the act ({reason(out)[-120:]})"))
    places = " ".join(f"{(root / n).resolve().as_posix()}/**" for n in ("nested", "vendor.git", "vendor/lib"))
    judge.record(ev("x", "", sid="s7p"), root, f"delete {places} -- the nested ones only", "Regent: message")
    out = respond(ev("PreToolUse", "git clean -ffdx", sid="s7p"))
    proposed = re.search(r"proposes 'grant: (.*) for session", reason(out))
    granted = proposed and judge.record(ev("x", "", sid="s7q"), root, f"{proposed.group(1)} -- as proposed", "Regent: message")
    cases.append((verdict(out) == "ask" and proposed and proposed.group(1).startswith("delete ** ") and bool(granted)
                  and verdict(respond(ev("PreToolUse", "git clean -ffdx", sid="s7q"))) == "allow",
                  "an act that names no path still needs '**' beside the repositories it reaches: git clean -ffdx"))
    budget, judge.WALK_SECONDS = judge.WALK_SECONDS, -1.0
    out = respond(ev("PreToolUse", "rm -rf src", sid="s7"))
    judge.WALK_SECONDS = budget
    cases.append((verdict(out) == "ask" and "No script can tell" in reason(out),
                  "a search below that runs out of time places nothing, so no grant covers it: rm -rf src"))
    return cases + git_clean_cases(tmp, ev, verdict)


def own_git_cases(tmp, ev, verdict, reason):
    """'**' stops short of the repository's own .git (the Regent, 2026-11-25): a removal that names it, a path on or in it,
    or a recursion from the root above it asks, as one that reaches a nested repository does. The fixture holds nothing
    below but its own .git, so that is what each ask is for."""
    own = wire.build_fixture(Path(tmp) / "own")
    for part in ("objects", "refs"):
        (own / ".git" / part).mkdir(parents=True, exist_ok=True)
    (own / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (own / "src" / "f").mkdir(parents=True)
    (own / ".gitignore").write_text("build/\n", encoding="utf-8")
    for how in ("delete", "discard"):
        judge.record(ev("x", "", sid="s10"), own, f"{how} ** -- this repository", "Regent: message")
    cases = []
    for cmd, tool in (("rm -rf .git", "Bash"), ("rm -rf ./.git/", "Bash"), ("find .git -delete", "Bash"), ("find . -delete", "Bash"),
                      ("rm -f .git/index.lock", "Bash"), ("Remove-Item -Recurse -Force .git", "PowerShell"), ("rmdir .git", "Bash"),
                      ("unlink .git", "Bash"), ("rm -rf .git/modules", "Bash"), ("rm -rf .", "Bash"), ("find -delete", "Bash"),
                      ("find . -name x -delete", "Bash"), ("rm -rf .*", "Bash"), ("rm -rf .git*", "Bash"), ("rm -f .g*/index.lock", "Bash"),
                      ("cd src && rm -rf ..", "Bash"), ("cd src && rm -rf ../.git", "Bash"), ("rm -rf ../own", "Bash"),
                      ("Remove-Item -Recurse -Force .", "PowerShell")):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s10", tool=tool, cwd=own))) == "ask",
                      f"'**' stops short of the repository's own .git: {cmd}"))
    for cmd in ("rm -rf src", "find src -delete", "rm -f .gitignore", "git clean -fdx", "git clean -ffdx",
                "git -C .git branch -D x", "git reset --hard"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s10", cwd=own))) == "allow",
                      f"and an act that does not reach it stays covered: {cmd}"))
    # The agents' shell may set dotglob, GLOBIGNORE or globstar, and no hook sees an option set outside the line (the Regent,
    # 2026-11-25): a glob on the root that could match the .git under any of them reaches it, so 'rm -rf *' asks here too.
    cases.append((verdict(respond(ev("PreToolUse", "rm -rf .[^.]*", sid="s10", cwd=own))) == "ask",
                  "rm -rf .[^.]* at the root asks"))  # QA-grant-latest-07 N22
    for cmd in ("rm -rf * .[^.]*", "rm -rf .[[:alpha:]]*", "rm -rf .[[=g=]]it", "rm -rf .[!]]it", "rm -rf .[!z-a]it"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s10", cwd=own))) == "ask",
                      f"a glob on the root whose bracket bash reads as matching the .git asks: {cmd}"))
    cases.append((verdict(respond(ev("PreToolUse", "rm -rf [#-0]git", sid="s10", cwd=own))) == "ask",
                  "a range that holds the dot asks at the root: rm -rf [#-0]git"))  # QA-grant-latest-08 K13
    for cmd in ("rm -rf *", "shopt -s dotglob; rm -rf *", "shopt -s dotglob && rm -rf *", "GLOBIGNORE=x; rm -rf *",
                "shopt -s globstar dotglob; rm -rf **", "rm -rf [.]git", "rm -rf ????", "rm -rf */objects", "find * -delete",
                "cd src && rm -rf ../*", "rm -rf *g*", "rm -rf *t"):  # QA-grant-latest-09 K14 (a middle run), K15 (a last run)
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s10", cwd=own))) == "ask",
                      f"a glob on the root that could match the .git under dotglob, GLOBIGNORE or globstar asks: {cmd}"))
    for cmd in ("rm -rf build*", "rm -rf *.log", "rm -rf [!.]*", "rm -rf [^.]*", "rm -rf src/*", "cd src && rm -rf *"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s10", cwd=own))) == "allow",
                      f"and a glob that no glob option brings to the .git stays covered: {cmd}"))
    real = Path(os.path.realpath(str(own))).as_posix()
    for n, (cmd, tool) in enumerate((("rm -rf .git", "Bash"), ("find . -delete", "Bash"), ("rm -f .git/index.lock", "Bash"),
                                     ("rm -f .g*/index.lock", "Bash"), ("Remove-Item -Recurse -Force .git", "PowerShell"),
                                     ("rm -rf *", "Bash"), ("rm -rf .[^.]*", "Bash"), ("shopt -s dotglob; rm -rf *", "Bash"),
                                     ("rm -rf [.]git", "Bash"))):
        out = respond(ev("PreToolUse", cmd, sid="s10", tool=tool, cwd=own))
        proposed = re.search(r"proposes 'grant: (.*) for session", reason(out))
        granted = proposed and f"{real}/.git" in proposed.group(1) and judge.record(
            ev("x", "", sid=f"s10g{n}"), own, f"{proposed.group(1)} -- as proposed", "Regent: message")
        cases.append((bool(granted) and verdict(respond(ev("PreToolUse", cmd, sid=f"s10g{n}", tool=tool, cwd=own))) == "allow",
                      f"the Judge proposes the repository's own .git as a place of its own, and granting that covers the act: {cmd}"))
    worktree = Path(tmp) / "wt"  # a linked worktree's root, whose .git is a file (QA-grant-latest-07 G6)
    (worktree / "src").mkdir(parents=True)
    (worktree / ".git").write_text(f"gitdir: {(own / '.git' / 'worktrees' / 'wt').as_posix()}\n", encoding="utf-8")
    judge.record(ev("x", "", sid="s11"), worktree, "delete ** -- this worktree", "Regent: message")
    for cmd in ("rm -rf .", "rm -rf .*", "find . -delete"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s11", cwd=worktree))) == "ask",
                      f"a recursive removal at a root whose .git is a file asks: {cmd}"))
    cases.append((verdict(respond(ev("PreToolUse", "rm -rf *", sid="s11", cwd=worktree))) == "ask",
                  "a glob on the root that could match the .git under dotglob, GLOBIGNORE or globstar asks, a .git file too: rm -rf *"))
    try:
        (own / "g").symlink_to(own / ".git", target_is_directory=True)  # QA-grant-latest-07 G11
    except (OSError, NotImplementedError):
        print("hook-hazard: this system cannot create a symbolic link: those cases did not run")
        return cases
    for cmd in ("rm -rf g/objects", "rm -rf g/"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s10", cwd=own))) == "ask",
                      f"a removal through a link inside the repository to its .git asks: {cmd}"))
    return cases


def brace_cases(tmp, ev, verdict):
    """QA-grant-latest-08 N27 and N28: a brace is read as the words bash makes of it, ~+ as the folder the shell is in, and
    ~- as a folder no script knows. Session s27 holds 'delete **' in a repository with a folder beside it; s28 no grant."""
    home = wire.build_fixture(Path(tmp) / "braces")
    (home / "src" / "sub").mkdir(parents=True)
    (home / ".git").mkdir(exist_ok=True)
    (Path(tmp) / "beside").mkdir()
    judge.record(ev("x", "", sid="s27"), home, "delete ** -- this repository", "Regent: message")

    def got(cmd, sid="s27", tool="Bash"):
        return verdict(respond(ev("PreToolUse", cmd, sid=sid, tool=tool, cwd=home)))

    asks = ("rm -rf .g{i,}t", "rm -rf src{,/../.git}", "rm -rf src{,/../../beside}", "rm -rf .g{i..i}t", "rm -rf {.git,x}",
            "rm -rf .{git,x}", "{rm,-rf,.git}", "r{m,} -rf .git", "rm -{r,f} .git", "find {src,.git} -delete",
            "rm -rf src/{a,{b,../../.git}}", "rm -rf 'src'{,/../.git}", "rm -rf 'src'/'a b'{,/../../../beside}",
            "bash -c 'rm -rf .g{i,}t'", "echo \"$(rm -rf .g{i,}t)\"",
            "rm -rf x{1..9999}", "rm -rf ${d}/{a,b}", "cd src{,} && rm -rf ../.git",
            "rm -rf ~+/.git", "rm -rf ~+/", "rm -rf ~+/.[^.]*", "cd src && rm -rf ~+/../.git", "rm -rf ~-/*", "rm -rf ~-",
            "rm -rf ~+1/x")
    allows = ("rm -rf build{,-old}", "rm -rf src/{a,b}", "rm -rf src/{1..3}", "rm -rf {src,build}/*.log", "rm -rf ~+/src",
              "cd src && rm -rf ~+/sub", "echo '.g{i,}t'")
    cases = [(got(c) == "ask", f"N27, N28 under 'delete **', a brace or a ~ that names the .git or climbs out asks: {c}") for c in asks]
    cases += [(got(c) == "allow", f"N27, N28 and one that stays inside is covered: {c}") for c in allows]
    for cmd, tool in (("rm -rf build{,-old}", "Bash"), ("{rm,-rf,build}", "Bash"), ("{ rm -rf build; }", "Bash"),
                      ("find . -name x -exec rm {} +", "Bash"), ("if ($x) {Remove-Item a, b}", "PowerShell"),
                      ("1..3 | % {Remove-Item $_}", "PowerShell"), ("&{Remove-Item a}", "PowerShell")):
        cases.append((got(cmd, "s28", tool) == "ask", f"N27 with no grant, a removal in or beside a brace asks: {cmd}"))
    return cases


def divided_cases(tmp, ev, verdict, reason):
    """The line's limit stays and a long grant is divided into several (the Regent, 2026-12-10): no proposal is cut, each
    part fits, recording one makes the next ask propose the rest, and with every part recorded the act runs."""
    root = wire.build_fixture(Path(tmp) / "divided")
    names = [f"generated-output-folder-{n:02d}-{'x' * 40}" for n in range(14)]
    for n in names:
        (root / n).mkdir()
    cmd = "rm -rf " + " ".join(names)
    seen, cases = [], []
    for _ in range(len(names) + 1):
        out = respond(ev("PreToolUse", cmd, sid="sdiv", cwd=root))
        if verdict(out) == "allow":
            break
        why = reason(out)
        line = re.search(r"proposes 'grant: (.*?) for session -- <why>'", why)
        seen.append((len(why), "…" in why, "1 of " in why, line.group(1) if line else None))
        if not line:
            break
        judge.record(ev("x", "", sid="sdiv"), root, f"{line.group(1)} -- as proposed", "Regent: message")
    cases.append((len(seen) > 1 and all(n <= wire.MAX_LINE and not cut for n, cut, _, _ in seen)
                  and all(of for _, _, of, _ in seen[:-1]) and not seen[-1][2]
                  and len({g for *_, g in seen}) == len(seen),
                  f"a long proposal is divided: {len(seen)} parts, none cut, each a new part"))
    cases.append((verdict(respond(ev("PreToolUse", cmd, sid="sdiv", cwd=root))) == "allow",
                  "with every part recorded, the act runs"))
    return cases


def glob_reading_cases(tmp, ev, verdict, reason):
    """A glob's part is read inside the line's deadline, whatever the glob (the Regent, 2026-12-02, QA-grant-latest-08 N26):
    bash's reading of it does not backtrack, a long part is read once, a part longer than PART_READ is not read, and a reading
    the deadline stops places nothing, so the act asks. wide/v holds one folder named 120 x 'a', a repository of its own."""
    wide = wire.build_fixture(Path(tmp) / "wide")
    (wide / "v" / ("a" * 120) / ".git").mkdir(parents=True)
    (wide / "src" / "f").mkdir(parents=True)
    judge.record(ev("x", "", sid="s12"), wide, "delete ** -- this repository", "Regent: message")

    def timed(cmd):
        start = time.monotonic()
        out = respond(ev("PreToolUse", cmd, sid="s12", cwd=wide))
        return verdict(out), time.monotonic() - start, reason(out)

    cases = []
    got, spent, _ = timed("rm -rf v/*a*a*a*a*a*b")
    cases.append((got == "allow" and spent < judge.WALK_SECONDS and timed("rm -rf v/*a*a*a*a*a")[0] == "ask",
                  f"a glob with many wildcards answers inside the deadline: rm -rf v/*a*a*a*a*a*b -> {got} in {spent:.2f} s"))
    long_part = "[[:" * (PART_READ // 3)
    got, spent, _ = timed(f"rm -rf src/{long_part}")
    cases.append((got == "allow" and spent < judge.WALK_SECONDS,
                  f"a glob part of {len(long_part)} characters is read once, inside the deadline: rm -rf src/[[:[[:... -> {got} in {spent:.2f} s"))
    got, _, why = timed(f"rm -rf src/{'[' * (PART_READ + 1)}")
    cases.append((got == "ask" and "No script can tell" in why,
                  f"a glob part longer than {PART_READ} characters is not read, so the act asks: rm -rf src/[[[..."))
    budget, judge.WALK_SECONDS = judge.WALK_SECONDS, -1.0
    got, _, why = timed("rm -f x*")
    judge.WALK_SECONDS = budget
    cases.append((got == "ask" and "No script can tell" in why and "ran out of" in why,
                  "a glob on the root the reader has no time left to read asks, and says time ran out: rm -f x*"))
    got, _, why = timed(f"rm -rf src/{'[' * (PART_READ + 1)}")
    cases.append(("ran out of" not in why, "a glob too long to read asks without saying time ran out"))
    try:
        picker("v/x*", deadline=time.monotonic() - 1)
        unread = False
    except OutOfTime:
        unread = True
    cases.append((unread, "a glob is not read once the line's deadline has passed"))
    pick = picker("v/x*", deadline=time.monotonic() + 0.05)
    time.sleep(0.06)
    try:
        pick("x")
        stopped = False
    except OutOfTime:
        stopped = True
    cases.append((stopped, "a glob's reading stops at the deadline between two names"))
    return cases


def place_cases(tmp, ev, verdict, reason):
    """What a grant names and what an act lands on (guards-followups): a name with a leading dot (D3), a '..' past a link
    outside (N3), a link inside the repository (N4), a submodule's git folder (N25), a submodule foreach, a folder only
    shaped like a repository (N9, N14), a git clean that removes no folder (N18), a cd inside an eval, cmd's switches."""
    top = Path(tmp) / "place"
    w, bare = wire.build_fixture(top / "work"), wire.build_fixture(top / "bare")
    far = top / "a" / "b" / "c" / "outside"
    for folder in (far, top / "a" / "b" / "keep", top / "keep", w / "env", w / "inner" / "f", w / "data" / "objects", w / "data" / "refs",
                   w / "data" / "in", w / "up" / "in", w / "nested" / ".git"):
        folder.mkdir(parents=True, exist_ok=True)
    (w / "data" / "HEAD").write_text("not a repository\n", encoding="utf-8")
    shutil.copytree(w / "data", w / "up" / "data")
    (w / ".env").write_text("x\n", encoding="utf-8")
    for place in (w / ".git", w / ".git" / "modules" / "sub", bare / "v.git"):
        for part in ("objects", "refs"):
            (place / part).mkdir(parents=True, exist_ok=True)
        (place / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    cases = []

    def reads(cmds, want, label, sid, cwd=w, tool="Bash"):
        for cmd in cmds:
            got = verdict(respond(ev("PreToolUse", cmd, sid=sid, cwd=cwd, tool=tool)))
            cases.append((got == want, f"{label} -> {want}: {cmd!r}"))

    def grant(sid, spec, repo=w):
        judge.record(ev("x", "", sid=sid), repo, f"{spec} -- a place", "Regent: message")

    grant("pe", "delete env/**")
    grant("pd", "delete .env")
    for how in ("delete", "discard", "history"):
        grant("pa", f"{how} **")
    grant("pb", "delete **", bare)
    reads(("rm .env", "rm -rf .env/x"), "ask", "D3 a grant on env/** does not cover .env", "pe")
    reads(("rm -rf env/x", "rm -rf ./env"), "allow", "D3 and covers env", "pe")
    reads(("rm .env",), "allow", "D3 a glob that opens with a dot covers the name it spells", "pd")
    reads(("rm env", "rm -rf .envx"), "ask", "D3 and no other", "pd")
    reads(("git -C .git/modules/sub reset --hard", "cd .git/modules/sub && git reset --hard", "git -C .git/modules/sub/refs push -f origin x"),
          "ask", "N25 a git act in a submodule's git folder runs in the submodule", "pa")
    reads(("git -C .git reset --hard", "git -C .git/refs branch -D x"), "allow", "N25 and one in the repository's own .git in this repository", "pa")
    reads(("git submodule foreach git reset --hard", "git submodule foreach 'git reset --hard'", "git submodule --quiet foreach --recursive 'rm -rf x'",
           "git -c a.b=c submodule foreach -q git clean -fdx", "git submodule foreach 'git status; git checkout -- .'",
           "bash -c 'git submodule foreach git reset --hard'"), "ask", "a submodule foreach acts in repositories no grant of this one covers", "pa")
    reads(("git submodule foreach 'kubectl delete ns web'",), "deny", "and a cloud write in one is still a cloud write", "pa")
    reads(("git submodule foreach git status", "git submodule update --init", "git submodule foreach 'echo rm -rf x'"), "allow",
          "and one that only reads runs", "pa")
    reads(("rm -rf data/objects", "rm -rf data", "rm -rf up", "find data -delete", "git -C data reset --hard"), "allow",
          "N9, N14 a folder shaped like a bare repository whose HEAD git does not read is a folder", "pa")
    reads(("git clean -f", "git clean -fx", "git clean -ff", "git clean -fdxn", "git clean -ffdx --dry-run", "git clean -n -fd v.git", "git clean -f -e d"),
          "allow", "N18 a git clean that enters no untracked folder, or removes nothing, reaches no repository", "pb", bare)
    reads(("git clean -fd", "git clean -f v.git", "git clean -f -- .", "git clean -fd -e -n", "git clean -fde n", "git clean -fdX", "git clean -fdn --no-dry-run"),
          "ask", "N18 and one that may still does", "pb", bare)
    reads(("eval 'cd ../bare' && git reset --hard", "eval 'cd ../bare; true'; git reset --hard", 'eval "cd nested" && git push -f origin x'),
          "ask", "a cd inside an eval moves the shell", "pa")
    reads(("eval 'cd env' && rm -rf x", "eval cd env && rm -rf x"), "allow", "and one that stays in the repository stays covered", "pa")
    reads(("rd /s /q env", "del /f /s /q env", "del /a:h env"), "allow", "cmd's switches are no paths", "pe", tool="PowerShell")
    reads(("rd /s /q src",), "ask", "and its path still is", "pe", tool="PowerShell")
    try:
        (w / "build2").symlink_to(w / "inner", target_is_directory=True)
        (w / "out").symlink_to(far, target_is_directory=True)
        (top / "alias").symlink_to(w, target_is_directory=True)
    except (OSError, NotImplementedError):
        return cases  # no link can be made here
    grant("pk", f"delete {(top / 'keep').as_posix()}/**")
    reads(("rm -rf out/../../keep", "rm -rf out/../../keep/x"), "ask", "N3 a '..' past a link climbs from where the link leads", "pk")
    reads(("rm -rf ../keep", "rm -rf src/../../keep/x"), "allow", "N3 and one past a folder is read as written", "pk")
    out = reason(respond(ev("PreToolUse", "rm -rf out/../../keep", sid="pa", cwd=w)))
    cases.append((f"delete {(top / 'a' / 'b' / 'keep').resolve().as_posix()}/** for" in out, f"N3 the Judge proposes where it lands ({out[-120:]})"))
    grant("pl", "delete build2/**")
    grant("pi", "delete inner/**")
    reads(("rm -rf build2/*", "find build2/ -delete", "rm -rf build2/f", "rm -rf build2/"), "ask", "N4 a glob does not cover where a link of its name leads", "pl")
    reads(("rm build2", "unlink build2", "rm -rf ./build2"), "allow", "N4 rm on the link by its own name takes the link", "pl")
    reads(("rm -rf build2/*", "rm -rf build2/f"), "allow", "N4 a glob covers what lands in it, through a link too", "pi")
    reads(("rm build2",), "ask", "N4 and not a link that leads to it", "pi")
    reads(("rm out", "rm -rf out"), "ask", "a link that leads out still asks by its own name (judge.md section 2, 'the last one too')", "pa")
    reads(("rm -rf src", "git reset --hard"), "allow", "a session opened through a link finds the grant given to the folder", "pa", top / "alias")
    return cases


def made_cases(tmp, ev, verdict, reason):
    """What the line itself makes before an act (R6), a dot folder a wildcard picks under dotglob, a folder a sudo reads and
    this user does not (N16), and a $( ) that places nothing (R4). far is a folder outside; clone a repository beside."""
    top = Path(tmp) / "made"
    w, far, clone = wire.build_fixture(top / "work"), top / "far", wire.build_fixture(top / "clone")
    for folder in (far / "f", w / "d" / "in", w / "e", w / "dots" / ".cache" / "clone" / ".git", w / "locked" / "in", clone / ".git",
                   w / ".git"):
        folder.mkdir(parents=True, exist_ok=True)
    cases = []

    def reads(cmds, want, label, sid="ma"):
        for cmd in cmds:
            got = verdict(respond(ev("PreToolUse", cmd, sid=sid, cwd=w)))
            cases.append((got == want, f"{label} -> {want}: {cmd!r}"))

    for how in ("delete", "discard"):
        judge.record(ev("x", "", sid="ma"), w, f"{how} ** -- this repository", "Regent: message")
    judge.record(ev("x", "", sid="mb"), w, "delete b/** -- one folder", "Regent: message")
    reads(("ln -s ../far l && rm -rf l/*", "ln -s ../far l; rm -rf l/f", "ln -s ../far l && rm -rf l/", "ln -s ../far && rm -rf far/f",
           "ln -sfn ../far l && find l/ -delete", "ln -s ../../far d/ && rm -rf d/far/f", "ln -st d ../../far && rm -rf d/far/f",
           "ln -s ../../far d/l && rm -rf d/*/f", "ln -s ../../far d/l && rm -rf d/**/f", "ln -s ../../../far d/in/l && rm -rf d/**/f", "ln -s ../far l && cd l && rm -rf f",
           "ln -s ../far a && ln -s a b && rm -rf b/f", "ln -s ../far l && rm -rf l/../clone", "ln --symb ../far l && rm -rf l/f",
           "ln -s ../clone l && git -C l reset --hard", "ln -s ../clone l && cd l && git reset --hard", "ln -s \"$X\" l && rm -rf l/f",
           "bash -c 'ln -s ../far l'; rm -rf l/f", "eval 'ln -s ../far l' && rm -rf l/f", "sudo ln -s ../far l && rm -rf l/f",
           "ln -sr d/../../far d/l && rm -rf d/l/f"), "ask", "R6 an act through a link the line made lands where it leads")
    reads(("ln -s ../far l && rm l", "ln -s ../far l && rm -rf l", "ln -s ../far l && rm -rf e", "ln -s d l && rm -rf l/in", "ln -s ../e d/l && rm -rf d/l/f",
           "ln ../far/f l && rm l", "ln -s ../../far d/l && rm -rf d", "ln -s ../../far d/l && rm -rf d/*", "rm -rf l/f && ln -s ../far l",
           "ln -s ../far l && git reset --hard"), "allow", "R6 and one that takes the link, or passes it by, stays covered")
    reads(("mv ../far m && rm -rf m", "mv ../clone d && rm -rf d", "mv ../clone d && rm -rf d/*", "mv -t d ../clone && rm -rf d/clone",
           "mv ../clone m && cd m && git reset --hard", "mv \"$X\" m && rm -rf m"),
          "ask", "R6 what a move brought in from outside goes with a removal")
    reads(("mv d m && rm -rf m", "mv ../far m && rm -rf e", "mv ../far m && git reset --hard", "mv ../far m && git -C . reset --hard",
           "mv ../far d && git clean -fd e"), "allow", "R6 and what it moved inside, or did not touch, stays covered")
    reads(("ln -s d b && rm -rf b/in",), "ask", "R6 a glob covers what it names, not where a link made on the line leads", "mb")
    reads(("mv d b && rm -rf b",), "allow", "R6 and a move inside is what the glob names", "mb")
    (w / "out").symlink_to("../far", target_is_directory=True)
    (w / "d" / "out").symlink_to("../../far", target_is_directory=True)
    reads(("cp -a out c && rm -rf c/f", "cp -P out c; rm -rf c/*", "cp -r out c && rm -rf c/f", "cp -a d/out e/ && rm -rf e/out/f",
           "cp -at e d/out && rm -rf e/out/f", "cp -a d c && rm -rf c/out/f", "cp -a \"$X\" c && rm -rf c/f",
           "mklink /D c ../far && rm -rf c/f", "cmd /c 'mklink /J c ../far' && rm -rf c/f",
           "New-Item -ItemType SymbolicLink -Path c -Target ../far; rm -rf c/f",
           "ni c -Type Junction -Value ../far; Remove-Item -Recurse c/*",
           "New-Item -Path e -Name c -ItemType:SymbolicLink -Target ../../far; rm -rf e/c/f"),
          "ask", "R6 an act through a link another program made on the line")
    reads(("cp -a out c && rm -rf c", "cp -aL out c && rm -rf c/f", "cp -a out e/ && rm -rf e/out/f", "cp out c && rm -rf c", "cp -a ../far c && rm -rf c", "cp -a d c && rm -rf c",
           "cp -a d c && rm -rf c/in", "mklink /H c ../far/f && rm c", "mklink /D c ../far && rm c", "mklink /D c d && rm -rf c/in",
           "New-Item -ItemType Directory c; rm -rf c", "ni c; rm c"), "allow", "R6 and a copy, a hard link or a new folder stays covered")
    bare = wire.build_fixture(top / "bare")  # nothing nested, so what is moved in is all a git clean -ff reaches
    judge.record(ev("x", "", sid="md"), bare, "delete ** -- this repository", "Regent: message")
    judge.record(ev("x", "", sid="mc"), bare, f"delete {clone.resolve().as_posix()}/** -- the clone alone", "Regent: message")
    for cmd, sid, want in (("git clean -ffdx", "md", "allow"), ("mv ../clone d && git clean -ffdx", "md", "ask"),
                           ("mv ../clone d && git clean -ffdx", "mc", "ask"), ("mv ../clone d && git clean -ffd src", "md", "allow")):
        got = verdict(respond(ev("PreToolUse", cmd, sid=sid, cwd=bare)))
        cases.append((got == want, f"R6 a git clean over what was moved in needs '**' and the place it came from -> {want}: {cmd!r} ({sid})"))
    reads(("rm -rf dots/*", "rm -rf */.cache"), "ask", "a dot folder the shell may pick under dotglob, and the clone in it")
    reads(("rm -rf dots/[!.]*", "rm -rf d/*"), "allow", "and a glob that leaves it out, or a folder with none, stays covered")
    reads(('echo "$(date)" && rm -rf e', "rm -rf e && echo done $(date +%s)", "NOW=$(date) && rm -rf e; echo \"at $NOW\"",
           "export NOW=$(date); rm -rf e", "echo $(rm -rf e)", "printf '%s\\n' \"$(git rev-parse 'HEAD')\"; git reset --hard"),
          "allow", "R4 a $( ) in an echo or an assignment places nothing")
    reads(("rm -rf e $(cat list)", "echo $(date) && rm -rf $(cat list)", "X=$(cat list) rm -rf e", "X=$(cat list); rm -rf $X",
           "eval \"$(cat x)\" && rm -rf e", "cd $(cat x) && rm -rf e", "HOME=$(cat x); rm -rf e", "echo `cat x` && rm -rf e",
           "echo '$(' $(cat x) | sh -c \"rm -rf $(cat x)\"", "$(cat x) -rf e; rm -rf e", "echo \"; echo \" && rm -rf \"$(cat x)\"",
           "echo $(rm -rf ../far)", "printf -v HOME $(cat x); rm -rf e"), "ask", "R4 and one that may name a path, or move the shell, still asks")
    walk = os.scandir

    def shut(folder):
        if Path(folder).name == "locked":
            raise PermissionError(13, "Permission denied", str(folder))
        return walk(folder)

    os.scandir = shut
    try:
        reads(("sudo rm -rf locked", "sudo bash -c 'rm -rf locked'", "echo 'rm -rf locked' | sudo sh", "su -c 'rm -rf locked'"), "ask",
              "N16 a removal under another user may go below a folder this one cannot read")
        reads(("rm -rf locked", "sudo rm -rf e"), "allow", "N16 and one as this user cannot, and one with none below stays covered")
    finally:
        os.scandir = walk
    return cases


def git_clean_cases(tmp, ev, verdict):
    """git clean as git reads it (QA-grant-latest-05 N12, N13): a second -f reaches every repository nested below where it
    runs, one -f the bare ones git reads as repositories, and an exclude pattern is no folder it names. In both fixtures
    tmp/clone is a clone; gc holds an untracked bare repository, plain a folder only shaped like one."""
    def shaped(folder, head="ref: refs/heads/main\n"):  # HEAD, objects, refs: what git reads as a repository's own folder
        for part in ("objects", "refs"):
            (folder / part).mkdir(parents=True, exist_ok=True)
        (folder / "HEAD").write_text(head, encoding="utf-8")

    gc, plain = wire.build_fixture(Path(tmp) / "gc"), wire.build_fixture(Path(tmp) / "plain")
    clone = wire.build_fixture(Path(tmp) / "clone")  # a nested clone and nothing else below: no bare repository, none shaped like one
    for root in (gc, plain, clone):
        shaped(root / ".git")
        shaped(root / "tmp" / "clone" / ".git")
        (root / "src" / "f").mkdir(parents=True)
        judge.record(ev("x", "", sid="s9"), root, "delete ** -- this repository", "Regent: message")
    shaped(gc / "vendor.git")
    shaped(plain / "data", head="not a repo\n")
    cases = []
    for cmd in ("git clean -ffdx -e keep", "git clean -ffdx -e '*.log'", "git clean -ffdxe keep", "git clean -ffdx --exclude keep"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s9", cwd=gc))) == "ask",
                      f"git clean -ff with an exclude pattern over a nested clone asks: {cmd}"))
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s9", cwd=clone))) == "ask",  # QA-grant-latest-06 §4: the clone alone
                      f"git clean -ff with an exclude pattern over a nested clone asks, with no bare repository below: {cmd}"))
    for cmd, label in (("git clean -ffdx", "git clean -ffdx over a nested clone with no bare repository asks"),  # QA-grant-latest-06 §4
                       ("git clean -ffdx --exc keep", "git clean -ffdx --exc keep over a nested clone asks"),
                       ("git clean --force --force -dx", "git clean --force --force -dx over a nested clone asks")):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s9", cwd=clone))) == "ask", label))
    for cmd in ("git clean -fdx", "git clean -fd", "git clean -f -d -x -e keep", "git clean -fdxe keep", "git clean -fdx -- ."):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s9", cwd=gc))) == "ask",
                      f"git clean -f over an untracked bare repository in the work tree asks: {cmd}"))
    cases.append((verdict(respond(ev("PreToolUse", "git clean -fdx", sid="s9", cwd=plain))) == "allow",
                  "and a removal that reaches no repository below stays covered: git clean -fdx"))
    for cmd in ("git clean -fdx src", "git clean -ffdx src", "git clean -fdx -e vendor.git src"):
        cases.append((verdict(respond(ev("PreToolUse", cmd, sid="s9", cwd=gc))) == "allow",
                      f"and a git clean whose paths reach no repository below stays covered: {cmd}"))
    budget, judge.WALK_SECONDS = judge.WALK_SECONDS, -1.0
    out = verdict(respond(ev("PreToolUse", "git clean -fdx", sid="s9", cwd=plain)))
    judge.WALK_SECONDS = budget
    cases.append((out == "ask", "a git clean -f's search below that runs out of time places nothing, so no grant covers it"))
    return cases


if __name__ == "__main__":
    a = sys.argv[1:]
    sys.exit(selftest() if "--selftest" in a else wire.serve(respond, guard=True))
