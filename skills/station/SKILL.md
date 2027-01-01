---
name: station
description: "Regency station: mise-en-place before a pass. Check that the station is prepped before the first ticket (toolchain pinned and installed, mise config trusted by the Regent, a Makefile the Regent ratified by its contents, gate declared as tasks or targets, ledger entry for the unit, lineage resolving, no STALE slice), run the mechanical gate through mise or Make with one verdict per check, or propose a mise.toml or a Makefile from the repository's stack. mise and Make are optional: without them the regency items still run. Use for /regency:station[:check|gate|scaffold|scaffold-makefile|ratify|line], before a team pass, or when asked 'is the station ready', 'prep the station', 'run the gate', 'set up mise', 'add a Makefile'."
argument-hint: "[check [unit] | gate [task] [runner] | scaffold [write] | scaffold-makefile [write] | ratify [yes] | line]"
---

# station — prep before service

> **Root.** This file is `skills/station/SKILL.md`; the regency root is two directories above it.
> `scripts/…` and `library/…` paths are relative to that root. Read `library/conventions.md` once per
> session. The idea behind it is the essay *Mise-en-place in Regency*; this file is only the procedure.

A kitchen splits its day into prep and service. A pass is service. This command checks the prep, so no
pass opens on a station that is not ready, and it runs the gate the same way on every machine.

Two layers, one script, `scripts/station.py`:

| Layer | Items | Needs |
|---|---|---|
| discipline (regency) | `python`, `guards`, `push-check`, `branch`, `identity`, `ledger`, `lineage`, `stale`, `f0` | nothing beyond regency |
| instrument (mise) | `mise`, `config`, `trust`, `tools`, `lock`, `tasks`, `gate-task` | mise on PATH; optional |
| instrument (Make) | `make`, `makefile`, `ratified`, `make-gate` | GNU make on PATH and a Makefile; optional |

## Commands

```bash
python <regency-root>/scripts/station.py check --unit M03.S02.T04   # the station gate; read-only
python <regency-root>/scripts/station.py check --branch cloud         # the order names a branch: another one is a FAIL
python <regency-root>/scripts/station.py gate [--task gate] [--runner mise|make] [--log FILE]
python <regency-root>/scripts/station.py tree --log <gate log>   # what changed in the work tree since that gate
python <regency-root>/scripts/station.py scaffold            # print a proposed mise.toml
python <regency-root>/scripts/station.py scaffold --write    # write it, only when no mise config exists
python <regency-root>/scripts/station.py scaffold-makefile [--write]   # the same for a Makefile
python <regency-root>/scripts/station.py ratify              # review the Makefile; read-only
python <regency-root>/scripts/station.py ratify --yes        # the Regent's ratification only
python <regency-root>/scripts/station.py line                # the station as one slice line
python <regency-root>/scripts/station.py --selftest
```

Add `--repo DIR` when the current directory is not inside the project. `check --json` gives the same
items as JSON.

## Reading `check`

One line per item: `OK`, `WARN`, `FAIL`, `SKIP` or `MANUAL`, then `station: green | amber | red`.

| Verdict | Meaning | The pass |
|---|---|---|
| green | prepped | may open |
| amber | prepped with gaps (no lock, floating pin, STALE lines, no gate task, no push check) | may open; each WARN goes into the declaration's `defects` |
| red | a FAIL | does not open: `HOLD`, routed to whoever owns the item |

Who owns a FAIL:

| Item | Owner | What releases it |
|---|---|---|
| `trust` | Regent | the Regent reviews the config and runs `mise trust` |
| `tools` | Regent | the Regent runs `mise install` |
| `tasks` | DV, by a returned task | a config that `mise tasks validate` accepts |
| `makefile` | DV, by a returned task | every include named literally |
| `ratified` | Regent | the Regent reviews (`station.py ratify`) and ratifies |
| `branch` | the agent | the branch the order names checked out, before the first edit |
| `ledger` | PO | the unit listed in `.shortcuts/.virtual/ongoing.json` |
| `lineage` | Regent | `vp.py check` clean (never "fix" the manifest unasked) |

`station.push-check` says whether git checks a push of `main` in this shell (`library/hooks.md` §2): `OK` in force, `WARN`
not written, written but started without, or kept out by another tool's setting. It never fails and writes nothing.

`station.identity` says whether a commit made here names the Regent as its author (conventions §4). `WARN` when git
resolves nobody or only Claude, as a cloud container does: the line names whom the history gives. It sets nothing.

`station.python` is `WARN` below the Python regency needs. `station.guards` says whether regency's hooks run in this agent's
session: `WARN` when none left a heartbeat in the last hour, or when an installed copy is another version than this folder.
`station.branch` names the branch checked out: `WARN` on a detached `HEAD` or behind its fetched `origin` branch, `FAIL` only
against `--branch`. A cloud or scheduled run opens with these (`library/automation.md` §4).

`MANUAL station.f0` is the part no script can see: norm ratified, criteria challenged, oracle supplied.
Read it from the Pass Declaration (team check 4, stages 2–3); do not restate it.

## Where it plugs into a team pass

1. **Step 0, after `vp.py ongoing` and `vp.py trace`:** run `station.py check --unit <unit>`. Paste the
   FAIL and WARN lines into `defects`. A red station decides the pass as `HOLD`, by its first FAIL.
2. **Step 5, the gate:** when `check` reports `gate-task OK` or `make-gate OK`, run `station.py gate --log
   <new file>` instead of the checks by hand. Every dependency of the gate task (or prerequisite of the `gate`
   target) is one check with its own verdict; a red gate returns the log to DV and consumes neither QA nor the
   human. Without either, the parts run by hand and are declared `manual`, as before.
3. **When QA returns, before its artefacts are stored:** run `station.py tree --log <gate log>`. The gate's log ends with
   a print of the work tree as its checks left it; the command names every file, and a moved `HEAD`, that changed since.
   Exit 1 is a finding for the packet, never repaired in silence. After a gate run by hand, take the print with
   `station.py tree` and compare with `--against <print>`. Files git ignores are not compared.
4. **The review packet, item 2 (the gate result):** the gate log. Its header records the mise version and
   the toolchain, or GNU make's version and the Makefile's fingerprint, so QA's evidence names what it ran on.

## Rules

- **Trust is ratification.** An agent never runs `mise trust`, `mise trust --all` or `mise untrust`.
  `mise run` trusts a config by itself, so `gate` reads `mise trust --show` first and refuses (exit 3) an
  untrusted station. Normal trust is bound to the path, not the contents. If the Regent wants trust
  bound to the contents, that is mise's paranoid mode, the Regent's setting to turn on.
- **No silent installs.** Every mise call runs with `MISE_TASK_RUN_AUTO_INSTALL=false` and without
  `MISE_YES`. An agent never runs `mise install`, `mise use` or `mise lock`: those change the toolchain,
  and `library/conventions.md` §5 asks first.
- **mise is optional.** Without mise every mise item is `SKIP` and regency works as before. Never make a
  regency script depend on mise.
- **The config is a norm.** `scaffold` prints a proposal. `scaffold --write` only when the Regent asked,
  and never over an existing config. After it: the Regent reviews, trusts, installs, locks.
- **A gate log is an act.** `gate --log` refuses an existing file; name a new one.

## Make

**Runner-neutral.** The instrument layer has two runners, mise and Make, each optional. Without either, the regency
items still run and the gate is declared `manual`. regency never requires make; installing it is installing system
software and is never granted (conventions §5).

**Detection.** The Makefile is the file GNU make would read in the repository root: `GNUmakefile`, `makefile`,
`Makefile`, the first that exists. Only GNU make is read; another make on PATH is `SKIP make`.

**Ratified by its contents.** Reading a Makefile with make runs it: `$(shell …)` and `!=` run while make parses, and
recipe lines marked `+` or holding `$(MAKE)` run even under `-n`, `-p` or `-q`. So `station.py` fingerprints the
Makefile before any make call that reads it: SHA-256 over its bytes and over every file an `include`, `-include` or
`sinclude` line names literally, followed into those files. A line led by a tab or by the `.RECIPEPREFIX` character
counts too: outside a rule make reads it as a directive, and one file fingerprinted too many is the safe side. An
include whose name holds `$`, a glob or `~`; an `$(eval …)` whose text is not a literal assignment (a variable's name
written out, an assignment operator, and a value that references nothing but `$(shell …)` and `$$`), since what it
builds no fingerprint holds; any `$(file <…)`, which reads text make may then evaluate; a `$(call …)` whose first
argument is not a name written out, or names `eval` or `file`, since make's `call` runs a built-in function of that name
on text no fingerprint holds; and a `load` or `-load` (native code make loads while it reads) cannot be fingerprinted:
the Makefile cannot be ratified and reads `FAIL makefile`.

- The record lives outside the repository, beside the Judge's: `~/.claude/regency/station.json`, one entry per
  repository's absolute path: `{file, sha256, includes, by, on}`. A fresh machine or a cloud session has no entry, so
  the Makefile reads unratified until the Regent ratifies it there.
- Any change to a fingerprinted file makes it **STALE**: no make call, by the station or by an agent, until the Regent
  ratifies it again. `hook-hazard.py` asks before an agent's `make` on an unratified or STALE Makefile, as `consent`,
  never granted.
- Only the Regent ratifies: the verb `ratify makefile` (conventions §9), or the Regent's yes to `station.py ratify
  --yes`, which `hook-hazard.py` asks for as `consent` and no grant covers. `station.py ratify` without `--yes` is the
  review: the file, its includes, the fingerprint, the targets, and every line that runs while make reads
  (`$(shell`, `!=`, `$(file`, `$(eval`, a `$(call` of `shell` or `guile`, `load`, a `+` recipe, `$(MAKE)`), read as
  text without calling make. A `!=` line is named with what it does: its command runs while make parses, and its output
  is kept as make text, expanded wherever the variable is used, so a `$(shell …)` in a file it reads runs then.
- The store is protected as the grant stores are (`library/judge.md` §6).

**Every make call** runs with `MAKEFLAGS`, `MFLAGS`, `GNUMAKEFLAGS` and `MAKEFILES` removed from the environment, with
`-f <the fingerprinted file>`, and without `-e`, so what runs is what was ratified. Before ratification the one call is
`make --version`, from an empty folder: it reads no Makefile.

**`check`.** `SKIP` while make is absent or no Makefile exists:

| Item | OK | WARN | FAIL |
|---|---|---|---|
| `make` | GNU make on PATH, its version | — | — |
| `makefile` | found, every include literal | — | a dynamic include, an `$(eval`, `$(file <` or `$(call` it cannot hold, or a `load` |
| `ratified` | fingerprint equals the record | — | unratified or STALE: the Regent ratifies |
| `make-gate` | a `gate` target with prerequisites | no `gate` target | — |

`make-gate` is read from `make -pRrq -f <file> :` only once `ratified` is OK; otherwise it is `SKIP`.

**`gate`.** `--runner mise|make`; without it, mise when its gate task exists, else Make. Through Make: refuse (exit 3)
an unratified or STALE Makefile; then each prerequisite of `gate` runs as `make -f <file> <prerequisite>`, one verdict
each, and the gate's own recipe last when it has one (its prerequisites held with `-o`). The fingerprint is read
again before every call: a Makefile a recipe changed stops the gate (exit 3). Through Make only the `gate` target's
chain runs: `--task` naming another target is refused (exit 3), since the hook reads an agent's `make <target>` recipe
by recipe and the gate runs its recipes unread. Log header: `GNU make <version> · Makefile <sha256[:12]>`.

**`scaffold-makefile [--write]`.** Proposes a Makefile from the stack `scaffold` reads: one target per test command,
`gate` depending on them, `.PHONY` for each. `--write` only when the Regent asked and no Makefile exists; it never
overwrites. The written file is unratified: the Regent reviews it and ratifies it.

**`line`.** Names the runner: `make <version> · ratified|STALE|unratified · gate -> n check(s)`.

**Targets and the Judge.** `hook-hazard.py` reads every agent `make` and `gmake` (after `sudo`, `env`, `timeout` and the like (`library/hooks.md` §2), a `cd`, inside
`sh -c` or `bash -c` however short its text and after a `--`, with `-C`, `-f`, `--directory`, `--file` and targets;
under `find -exec`, directly or after `env`, `sudo` or a shell's `-c`, or under `xargs`, it asks as `consent`, `--version`
included, since what it runs with is no script's to know, and the find's own `-delete` or other `-exec` is still read as
it would be without the make):

- No Makefile to read (none in its folder and no `-f`; `--version`, `--help`; never under `find -exec`): it passes, as
  before.
- A Makefile unratified or STALE, or a file that is not the one ratified: it asks as `consent`, which no grant covers,
  naming `station.py ratify`; `make -n` too, since make runs `$(shell …)` while it parses. So does a make that runs
  anywhere but the repository's root (`-C`, a `cd`, `-f ../Makefile` from a subfolder): a relative include resolves
  where make runs, and the fingerprint read every include from the root. So does a make that would read past what was
  ratified: `-e`, `--eval`, `-I`, a variable set on its command line or before it (`V=1`, `FOO=1 make`),
  `MAKEFLAGS`, `MFLAGS`, `GNUMAKEFLAGS` or `MAKEFILES` in the hook's environment, a folder or word no script can know
  (the folder after a `cd` that may have failed, or that `CDPATH` may send elsewhere, included: `cd nope; make`), a
  target holding a character the shell reads as its own (`;`, `>`, a blank, a quote, a glob: a recipe that hands its
  target on would run it),
  or a make that is not the GNU make on `PATH`. Under `sudo` it also asks as `install`.
- The hook fingerprints the Makefile before the line runs, so a make whose line could first change a fingerprinted file
  (the Makefile or an include) asks as `consent` too, and so does one whose line could first write a file named
  `GNUmakefile`, `makefile` or `Makefile`: make looks for them in that order, so a new one is read in place of the one
  ratified. Below, a *protected file* is a fingerprinted file or a file of one of those three names, and a word names
  one when it does once its backslashes are taken out, as bash takes them (`Make\file`); an option is read the same way
  (`\-i`, `--pr\e`). That is read by rule, not by
  a list of writers: beside the make, every other command on the line, at any depth of `sh -c` or `eval`
  (whose words are read as the line they join into), must be one of these, and anything else asks.
  - A known reader: `cat`, `less`, `head`, `tail`, `grep`, `rg` without `--pre` or `--hostname-bin`, `ls`, `wc`, `diff`,
    `cmp`, `stat`, the checksums, `echo`, `printf`, `test`, `[`, `true`, `pwd`, `cut`, `tr`, `jq` and the like; the
    shell's own grammar and settings (`if`, `for`, `fi`, `done`, `exit`, `set` without `-a`); `find` with no action that
    runs or writes (`-exec`, `-ok`, `-delete`, `-fprint`, `-fls`); git with a verb that reads or records (`status`,
    `diff`, `log`, `show`, `blame`, `ls-files`, `grep`, `add`, `commit`) and no option that names a program for it to
    run or a file to write: no global `-c`, `--config-env` or `--exec-path`, no `-O` or `--open-files-in-pager`, no
    `--ext-diff`, no `--output`; `sed` with only its reading options (`-n`, `-E`, `-r`, `-s`, `-u`, `-z`, `-e`,
    `--sandbox`; so no `-i` in any cluster and no `--in-place`) and a script that names no protected file and, read
    command by command as sed reads it (a label ends at a blank, and the next command follows), writes or runs
    nothing: no `w`, `W` or `e` command after any address (a number, `first~step`, `$`, a regex in any delimiter) and
    no `w` or `e` flag on an `s` in any delimiter, a script sed would not read asking too (under `--sandbox` sed
    refuses them, so it stays a reader); `awk` with only `-F` and `-v` and a program with no `>`, `|`, `system` or
    `@load`. A `find`, `git` or `rg` word, or a `sed` or `awk` option, script, program or file, holding a `$` the
    shell expands asks: it may be any of these. Here and below a `$` inside single quotes or after a backslash is
    text, not a variable: `sed -n '$p'` and `awk '{print $1}'` read, `sed "$S"` and `awk $P` ask. In a word past an
    expansion that holds a quote of its own (`"$(echo "a")"`, `${x:-"a"}`) every `$` is read as a variable. A `find`,
    `git`, `rg`, `sed` or `awk` that `xargs` hands its words to asks: one of them may be any of these options.
    So does any command behind a program that may write a file of its own or run it again (`strace`, `script`, `flock`,
    `watch`, `time -o`, ...); `timeout`, `nice`, `setsid` and `stdbuf` leave it the command it is.
  - A writer of only the files it names (`mkdir`, `touch`, `tee`, `cp` without `-r`, `mv`, `ln`, `install`, `rm`,
    `rmdir`), when no word names a protected file or a folder on a fingerprinted file's path, no glob matches one, no
    word holds `$`, no `xargs` hands it words, and no backup option (`-b`, `--backup`, `-S`, `--suffix`) on `cp`, `mv`,
    `install` or `ln` names a file the line does not write out.
  - A make, or a `cd` (the root rule above reads it).

  So an interpreter given code (`python -c`, `node -e`, `perl`), a command none of these names (`npm test`,
  `./configure`, `cmake`, `source`, `curl`), a git verb that rewrites the work tree (`checkout`, `pull`, `stash`, ...),
  an archive (`tar`, `unzip`, `cpio`) or a recursive copy asks; so does `env -S`, whose command line is one word; so
  does a redirect that writes (`<>` too, and each of several in one word) into a protected file, or into a word
  holding `$`; and so does a make on a line that exports a variable (`export`, `declare -x`, `typeset -x`, `set -a`,
  `set -o allexport`, an `eval` whose text does any of these included), as a variable set before it does, or that
  assigns `PATH` or another variable the environment already exports (`PATH=…;`, `declare`, `typeset`, `local` or
  `readonly` with `PATH=…`, `printf -v PATH`, `for PATH in …`) or unsets one, which reaches make and every command
  after it as an export would, or that makes a name reference (`declare -n`), which may point at one: each as a
  variable set before make does. A reader or a writer with a variable set before it (`PATH=… cat`,
  `GIT_EXTERNAL_DIFF=… git diff`, `LESSOPEN=… less`) asks too: the variable can make it run a program. A reader may
  name a protected file; a writer may not.
- A ratified Makefile: the hook runs `make -n -B -k -f <file> MAKE=<a no-op> <targets>` in the cleaned environment above
  (plus `LC_ALL=C`) inside the line's 3 seconds, and reads every printed line as if typed in the folder make runs in,
  make's own messages too (they name nothing a shell runs, and nothing a recipe prints moves where lines are read).
  `MAKE` stands for a no-op, so the hook's reading starts no sub-make: a `$(MAKE)` line is read as the `make` it types,
  through this same door, where it would run, and a sub-make on a Makefile nobody ratified asks as `consent`. A recipe's
  `delete`, `discard`, `history` or `layout` act asks and an ordinary grant covers it; a cloud write, an install and a
  write to a grant store keep their own verdicts. A reading that runs out of time asks and says so. `make -n` still runs
  `+` lines, `$(shell …)` and every recipe line holding `$(MAKE)`, whole, with only the `$(MAKE)` word made a no-op:
  that is why the hook calls it only on a ratified Makefile, whose review names each of them. And when a recipe line of
  the ratified Makefile or an include holds `$(MAKE)` beside a redirect or any command but a make, a `cd` or the shell's
  grammar (`for`, `if`, `[`, `true`), or beside a backtick, a `$$(` or any make reference but `$(MAKE)` and an automatic
  variable (`$@`, `$<`, ...), quoted or not, since make expands it and the shell runs a substitution before the line's
  make; or when, under `.ONESHELL` (named on any line, in a list of targets or in a variable), a recipe
  holds `$(MAKE)` and any other line, one across an `ifeq` or `endif` included, since make runs the whole recipe as one
  line: the hook does not call `make -n` there at all. Every make on that Makefile asks as `consent`, naming the line,
  since reading it would run the rest of the line.
- When the same target asks a second time in a session, the ask carries the Judge's proposal for the grant that would
  cover it, as an ask for a typed act does (the first ask says it will); the Regent records it with a `grant:` line or
  the Judge's pop-up, or says No. The grant kinds stay as they are.

Limits of the reading, stated: a file is protected by name only, as the line writes it, wherever it lands, so a link or
alias an earlier act made (`notes.txt` pointing at `Makefile`) is not followed and a write through it passes; `-B` reads
every recipe of the chain, up to date or not (more asks, never fewer); a variable the agent's shell exported in an
earlier command, or that a file read by `source` or `.` exports, is not seen; with `.ONESHELL`, a recipe line holding a
`cd` asks instead of being read; a line holding `$(MAKE)` (under `.ONESHELL`, a recipe holding one) runs whole under the
hook's `make -n`, so one that carries another command makes the whole Makefile ask, whichever target is named (the hook
does not work out which recipes a target's chain holds); a `+` line or a `$(shell …)` that calls make by name, not
through `$(MAKE)`, still starts it while the hook reads, as the review shows. git's reading verbs run the repository's
hooks, filters and configured programs (`commit` its hooks, `add` a clean filter, `diff`, `log` and `show` a textconv or
an external diff, `status` an fsmonitor) as the repository's configuration names them: the hook reads the line, not that
configuration, so a program an earlier act configured runs unread beside a make. Whether `add`, `commit`, `status`,
`diff` and `log` stay readers is the Regent's open question (QA-station-make-03 W3).

**regency's own Makefile** (repository root, never shipped): `PYTHON ?= python`; `gate`, whose prerequisites are CI's
checks (`build-check`, `conventions`, `doctor`); and `resume`, the return inputs of conventions §10 in order. It is
ratified like any other.

Limits, stated: the ratification stops at the Makefile and its literal includes, as mise trust stops at its config;
what a recipe calls is not fingerprinted. A rule that remakes an included file and restarts make is not followed.
A relative include is read from the repository root; make's search of its include directories is not. What a `!=`
command reads (a `VERSION` file, git's output) is not fingerprinted, though its output is expanded as make text: the
review names the line and says so, and the Regent reads what that command reads before ratifying.

## Exit codes

| Command | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| `check` | green or amber | red | — | — |
| `gate` | green | red | cannot run (no runner, no config or Makefile, no gate task or target, log exists) | refused: untrusted, a Makefile unratified, STALE or dynamic, or a Make `--task` other than `gate` |
| `scaffold`, `scaffold-makefile` | printed or written | a config or Makefile already exists (`--write`) | — | — |
| `ratify` | reviewed or ratified | cannot be ratified (a dynamic include) | no Makefile | — |
