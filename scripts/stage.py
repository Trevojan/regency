#!/usr/bin/env python3
"""stage.py - stage part of a file by hunk number, and check the index alone, with no interactive git.

/regency:arrange-cycle-commit asks for one purpose per commit. When one file carries two, git's way is
`git add -p`, which an agent's shell refuses. This script stages the hunks chosen by number and writes
the index only: the working tree is never touched.

  hunks    the file's unstaged hunks, numbered, with no context lines, so changes two lines apart are two hunks;
           the first line names the diff's id
  add      the index's own version of the file plus the chosen hunks becomes the staged version. --diff ID
           refuses when the file or the index moved since that listing, for the numbers would name other hunks
  export   the index as files in a new temporary folder, so the project's check runs on what the commit will
           hold and not on the rest of the tree; prints the folder. It has no .git and no untracked file
  drop     removes a folder export made, and refuses any other

A file git does not track, a conflicted one, a deleted or a binary one, a link and a submodule are refused:
each is staged whole with `git add`. A mode change is left unstaged.

Modes:  hunks FILE · add FILE N[,N|N-N...] [--diff ID] · export · drop DIR · --selftest
Exit:   0 done · 2 refused, nothing written
Pure standard library, Python 3.14+.
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hook_wire as wire  # noqa: E402

HEAD = re.compile(rb"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
NO_EOL = b"\\ No newline at end of file"
PREFIX, MARK, TREE = "regency-index-", "made-by-stage.py", "tree"


class Refused(Exception):
    """Nothing was written; the text says why."""


def git(cwd, *args, data=None):
    r = subprocess.run(["git", "--literal-pathspecs", "-C", str(cwd), *args], input=data, capture_output=True)
    if r.returncode != 0:
        raise Refused(f"git {args[0]}: {r.stderr.decode('utf-8', 'replace').strip() or r.returncode}")
    return r.stdout


def entry(cwd, name):
    """(repository root, path from it, mode, blob) of a tracked regular file."""
    root = os.fsdecode(git(cwd, "rev-parse", "--show-toplevel")).rstrip("\r\n")
    rows = [r for r in git(cwd, "ls-files", "--full-name", "-s", "-z", "--", name).split(b"\0") if r]
    if not rows:
        raise Refused(f"{name}: git does not track it; stage it whole with git add")
    info, rel = rows[0].split(b"\t", 1)
    mode, blob, stage = info.decode().split()
    if len(rows) > 1 or stage != "0":
        raise Refused(f"{name}: a folder or a conflicted file, not one file")
    if not mode.startswith("100"):
        raise Refused(f"{name}: a link or a submodule; stage it whole with git add")
    path = Path(root, os.fsdecode(rel))
    if path.is_symlink() or not path.is_file():
        raise Refused(f"{name}: deleted, or no longer a file; stage it whole with git add")
    return root, os.fsdecode(rel), mode, blob


def read(root, rel):
    """(diff id, hunks): each hunk is (old line, old lines, new line, new lines), the lines as bytes."""
    raw = git(root, "diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "-U0",
              "--inter-hunk-context=0", "--", rel)
    lines, hunks, i = raw.split(b"\n"), [], 0
    if any(l.startswith((b"Binary files ", b"GIT binary patch")) for l in lines[:8]):
        raise Refused(f"{rel}: binary; stage it whole with git add")
    while i < len(lines):
        m = HEAD.match(lines[i])
        i += 1
        if not m:
            continue
        start, minus, new, plus = (int(x) if x is not None else 1 for x in m.groups())
        sides = {b"-": [], b"+": []}
        while i < len(lines) and (len(sides[b"-"]) < minus or len(sides[b"+"]) < plus or lines[i] == NO_EOL):
            if lines[i] == NO_EOL:
                side = last
                side[-1] = side[-1][:-1]
            else:
                last = sides[lines[i][:1]]
                last.append(lines[i][1:] + b"\n")
            i += 1
        hunks.append((start, sides[b"-"], new, sides[b"+"]))
    return hashlib.sha256(raw).hexdigest()[:10], hunks


def numbers(text, top):
    out = set()
    for part in text.split(","):
        m = re.fullmatch(r"\s*(\d+)(?:-(\d+))?\s*", part, re.ASCII)
        a, b = (int(m[1]), int(m[2] or m[1])) if m else (0, 0)
        if not 1 <= a <= b <= top:
            raise Refused(f"'{part}': name hunks from 1 to {top}, as 1,3 or 2-4")
        out.update(range(a, b + 1))
    return out


def merged(old, hunks, chosen):
    """The index's bytes with the chosen hunks applied; every line a hunk replaces must be the one it names."""
    have = old.split(b"\n")
    have = [l + b"\n" for l in have[:-1]] + ([have[-1]] if have[-1] else [])
    out, at = [], 0
    for n, (start, minus, _, plus) in enumerate(hunks, 1):
        if n not in chosen:
            continue
        first = start - 1 if minus else start  # git names the line an insertion follows
        if have[first:first + len(minus)] != minus:
            raise Refused(f"hunk {n} does not match the index")
        out += have[at:first] + plus
        at = first + len(minus)
    out += have[at:]
    if any(not l.endswith(b"\n") for l in out[:-1]):
        raise Refused("the last line gains its newline in another hunk; choose that hunk too")
    return b"".join(out)


def cmd_hunks(cwd, name):
    root, rel, _, _ = entry(cwd, name)
    did, hunks = read(root, rel)
    out = [f"{rel} · diff {did} · {len(hunks)} unstaged hunk(s)"]
    for n, (start, minus, new, plus) in enumerate(hunks, 1):
        out.append(f"[{n}] line {new if plus else start} · -{len(minus)} +{len(plus)}")
        for sign, side in (("-", minus), ("+", plus)):
            out += [f"    {sign}{l.decode('utf-8', 'replace').rstrip(chr(10))}" for l in side]
    return "\n".join(out)


def cmd_add(cwd, name, which, seen=None):
    root, rel, mode, blob = entry(cwd, name)
    did, hunks = read(root, rel)
    if seen and seen != did:
        raise Refused(f"{rel}: the diff is {did} now, not {seen}; list the hunks again")
    if not hunks:
        raise Refused(f"{rel}: no unstaged hunk")
    chosen = numbers(which, len(hunks))
    new = merged(git(root, "cat-file", "blob", blob), hunks, chosen)
    sha = git(root, "hash-object", "-w", "--stdin", data=new).decode().strip()
    git(root, "update-index", "-z", "--index-info", data=f"{mode} {sha} 0\t".encode() + os.fsencode(rel) + b"\0")
    left = len(hunks) - len(chosen)
    return f"staged {len(chosen)} of {len(hunks)} hunk(s) of {rel}" + (f" · {left} left, numbered anew" if left else "")


def cmd_export(cwd):
    root = os.fsdecode(git(cwd, "rev-parse", "--show-toplevel")).rstrip("\r\n")
    if git(root, "ls-files", "-u"):
        raise Refused("the index holds a conflict")
    box = Path(tempfile.mkdtemp(prefix=PREFIX))
    (box / MARK).write_text(root, encoding="utf-8")
    (box / TREE).mkdir()
    git(root, "checkout-index", "-a", f"--prefix={(box / TREE).as_posix()}/")
    return str(box / TREE)


def cmd_drop(folder):
    given = Path(folder)
    box = given.parent if given.name == TREE else given
    real = Path(tempfile.gettempdir()).resolve()
    if (box.is_symlink() or box.resolve().parent != real or not box.name.startswith(PREFIX)
            or not (box / MARK).is_file()):
        raise Refused(f"{folder}: not a folder stage.py export made")
    shutil.rmtree(box)
    return f"dropped {box}"


def cli(argv, cwd="."):
    try:
        match argv:
            case ["hunks", name]:
                print(cmd_hunks(cwd, name))
            case ["add", name, which]:
                print(cmd_add(cwd, name, which))
            case ["add", name, which, "--diff", seen]:
                print(cmd_add(cwd, name, which, seen))
            case ["export"]:
                print(cmd_export(cwd))
            case ["drop", folder]:
                print(cmd_drop(folder))
            case _:
                print(next(l for l in __doc__.splitlines() if l.startswith("Modes:")))
                return 2
    except Refused as why:
        print(f"REFUSED {why}")
        return 2
    return 0


def selftest():
    cases = []

    def refused(want, fn, *args):
        try:
            fn(*args)
        except Refused as why:
            return want in str(why)
        return False

    with tempfile.TemporaryDirectory() as t:
        repo = Path(t).resolve() / "r"
        (repo / "sub").mkdir(parents=True)
        git(repo, "init", "-q")
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.autocrlf", "false"),
                     ("commit.gpgsign", "false"), ("diff.interHunkContext", "9"), ("diff.context", "9")):
            git(repo, "config", k, v)

        def put(name, data):
            (repo / name).write_bytes(data)

        def staged(name):
            return git(repo, "cat-file", "blob", f":{name}")

        base = b"a\nb\nb\nc\nd\ne\n"
        for name in ("f", "sub/a [1]*.txt", "end", "gone", "bin", "crlf", "sub/b"):
            put(name, base)
        put("end", b"a\nb\nlast")
        put("bin", b"\0\1")
        put("crlf", b"a\r\nb\rx\r\nc\r\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "base")

        work = b"new\na\nb\nb\nTWICE\nc\ne\n@@ -1 +1 @@\n"  # insert, insert between equal lines, delete, append
        put("f", work)
        did, hunks = read(repo, "f")
        cases.append((len(hunks) == 4, f"near changes are separate hunks, whatever the config says ({len(hunks)})"))
        cases.append((refused("list the hunks again", cmd_add, repo, "f", "1", "0" * 10), "a stale diff id is refused"))
        for bad in ("0", "5", "3-2", "x", "", "1,,2"):
            cases.append((refused("name hunks", cmd_add, repo, "f", bad), f"numbers: {bad!r} is refused"))
        cases.append((staged("f") == base, "a refusal stages nothing"))
        cmd_add(repo, "f", "2,3", did)
        cases.append((staged("f") == b"a\nb\nb\nTWICE\nc\ne\n", "a middle insertion and a deletion land in place"))
        cases.append(((repo / "f").read_bytes() == work, "the working tree is untouched"))
        listing = cmd_hunks(repo, "f")
        cases.append(("2 unstaged" in listing and "+@@ -1 +1 @@" in listing, "what is left is listed; a line like a header is text"))
        cmd_add(repo, "f", "1-2")
        cases.append((staged("f") == work and not git(repo, "diff", "--", "f"), "all the hunks give the whole file"))
        cases.append((refused("no unstaged hunk", cmd_add, repo, "f", "1"), "nothing left is said"))

        put("sub/a [1]*.txt", base + b"z\n")
        cmd_add(repo / "sub", "a [1]*.txt", "1")
        cases.append((staged("sub/a [1]*.txt") == base + b"z\n" and staged("sub/b") == base,
                      "a name with wildcards, from a subfolder, names one file"))
        put("end", b"A\nb\nlast\nmore")
        cmd_add(repo, "end", "2")
        cases.append((staged("end") == b"a\nb\nlast\nmore", "a file with no last newline"))
        put("end", b"A\nb\nlast\nmore\n")
        cmd_add(repo, "end", "2")
        cases.append((staged("end") == b"a\nb\nlast\nmore\n", "only the last newline"))
        put("crlf", b"a\r\nb\rY\r\nc\r\nd\r\n")
        cmd_add(repo, "crlf", "1")
        cases.append((staged("crlf") == b"a\r\nb\rY\r\nc\r\n", "carriage returns are kept as bytes"))
        put("bin", b"\0\2")
        cases.append((refused("binary", cmd_add, repo, "bin", "1"), "a binary file is refused"))
        put("loose", b"x\n")
        cases.append((refused("does not track", cmd_add, repo, "loose", "1"), "an untracked file is refused"))
        (repo / "gone").unlink()
        cases.append((refused("deleted", cmd_add, repo, "gone", "1"), "a deleted file is refused"))
        cases.append((refused("a folder", cmd_add, repo, "sub", "1"), "a folder is refused"))

        tree = Path(cmd_export(repo / "sub"))
        cases.append(((tree / "end").read_bytes() == staged("end") and (tree / "gone").is_file()
                      and not (tree / "loose").exists(), "export holds the index, not the working tree"))
        cases.append((refused("not a folder", cmd_drop, repo) and repo.is_dir(), "drop refuses a folder it did not make"))
        cmd_drop(tree)
        cases.append((not tree.parent.exists(), "drop removes what export made"))
    return wire.check(cases)


if __name__ == "__main__":
    sys.exit(selftest() if sys.argv[1:] == ["--selftest"] else cli(sys.argv[1:]))
