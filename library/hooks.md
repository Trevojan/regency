# Hooks — triggers that call scripts

Decision records R4, R5 and R15 (`REGENCY_CUSTOMIZATION.md`). Wiring: `hooks/hooks.json`. Health: `scripts/doctor.py`
checks 12 and 15. Every script here is Python standard library and imports `scripts/hook_wire.py`.

## 0. The rule

**Hooks are triggers, scripts are engines (R4.1).** A hook entry holds no logic: it runs one script from
`scripts/` through `${CLAUDE_PLUGIN_ROOT}`. The script answers with at most **one slice line** of context
or one permission decision. Every script has a `--selftest` that plants one defect per rule, and doctor
also feeds each script a real event on stdin, because a broken hook fails open.

Two kinds:

| Kind | Does | On its own error |
|---|---|---|
| **guard** | decides a tool call: `deny`, `ask`, or nothing (allow) | answers `ask` with the error: the Regent decides, nothing passes silently; `onFailure: block` covers a script that cannot start |
| **recorder** | writes a trace or adds one context line; never blocks | stderr only; the session is never disturbed |

**Adoption gate.** Recorders write only in a project that already has `<guidelines>/.shortcuts/.virtual/`.
They never create guideline folders (`library/layouts.md` §1). Outside the Regent's projects the plugin
is silent. The one write that is not a recorder's: `hook-refs.py` writes `<git folder>/regency-hooks/` and its
`GIT_CONFIG_*` keys in `.claude/settings.local.json`, never in the guidelines, in the repository a session opens in, or
for a session opened above several clones, the setting in that folder and the check in the first of them.

**No Stop hook (R4.5).** The next-step line lives in each playbook. `SubagentStop` is wired only to the
journal, which records and never blocks. Doctor fails if a `Stop` hook appears.

## 1. What runs, when

| Event | Matcher | Script | Kind | Answer |
|---|---|---|---|---|
| `SessionStart` | `startup\|resume\|clear\|compact\|fork` | `hook-resume.py` | recorder | one resume line (R4.2) |
| `SessionStart` | `startup\|resume\|clear\|compact\|fork` | `hook-refs.py` | guard's setup | writes `<git folder>/regency-hooks/` and the `GIT_CONFIG_*` that put it in force in the `env` of `.claude/settings.local.json`, or rewrites them; one context line when it wrote them, or when a tracked or unreadable file, or another tool's hold on both of git's variables, keeps them out |
| git's `pre-push` | an agent's shell | `hook-refs.py --pre-push` | guard | refuses the refs git is sending: `main`/`master` with no `push` grant, any deletion of them, a forced update with no `history` grant of `**` |
| `UserPromptSubmit` | — | `hook-verbs.py` | recorder | opens a pass: records the cloud writes the Regent quoted and the Regent's `grant:` lines; a ratify verb ratifies changed grant stores; routes a Regent verb |
| `PreToolUse` | `Bash`, `PowerShell` (`if: git *`) | `guard-push.py` | guard | `deny` a push to main/master, unless a `push` grant names it |
| `PreToolUse` | `Bash`, `PowerShell` | `hook-hazard.py` | guard | `deny` an unconfirmed cloud write and a shell write to a grant store; `ask` destructive and layout unless a grant covers every path (`library/judge.md`), install, consent |
| `PreToolUse` | `Edit\|Write\|MultiEdit\|NotebookEdit` | `hook-acts-guard.py` | guard | `deny` `.scope/`, acts, a hand edit of the shortcuts state block (R7), lock slices, banned names, a grant store (`JD.md`, `judge.json`; R15) |
| `PostToolUse` | `Edit\|Write\|MultiEdit\|NotebookEdit` | `hook-lineage.py` | recorder | fingerprint into the one store (`shortcuts.record`); re-index the file (`scripts/idx.py`); STALE under the slices whose governed nodes changed (R4.3, R12) |
| `PreToolUse` | `AskUserQuestion` | `hook-judge.py` | guard | `deny` a Judge question (`JD grant`) that arrives with its answers filled in |
| `PostToolUse` | `AskUserQuestion` | `hook-judge.py` | recorder | records the grant of each Judge question the Regent answered with a scope (R15) |
| `PreToolUse` | `AskUserQuestion` | `hook-elicit.py` | guard | `deny` an elicitation question (its header with the engine's current wording, or with only labels of its options) already answered under unchanged upstream values, blocked, not applicable, worded, optioned or multi-selected otherwise than the engine renders it, or sent with its answers filled in (`library/elicitation.md` §5) |
| `PostToolUse` | `AskUserQuestion` | `hook-elicit.py` | recorder | each answer to an elicitation question that reaches the hook goes to `elicit.record_answer`, the one way a value becomes confirmed; one context line |
| `PostToolUse`, `SubagentStart`, `SubagentStop`, `TaskCreated`, `TaskCompleted`, `PreCompact`, `SessionEnd` | as wired | `hook-journal.py` | recorder (async) | none: appends one checkpoint line; a subagent's start or stop also appends one stage line |
| `SubagentStart` | — | `hook-gov.py` | recorder | one governance slice line for a regency role or `suba-` (§3) |
| `PostToolUse` | `Agent\|Task` | `hook-gov.py` | recorder | routes the returned packet: G1 → ledger, G2/G3 → Regent; a role packet dispatched with a `Stage:` line is also checked against its return shape, and every suba envelope in it against its contract (`scripts/returns.py`); one context line |
| `SessionEnd` | — | `hook-shortcuts.py` | recorder | none: rewrites the generated state block of `.shortcuts/README.md` when the state moved (R7.3) |
| `PostToolUse` | `Read` | `hook-reads.py` | recorder (async) | none: one row per file read into the one store, for the reconstruction measure (`library/shortcuts.md` §8) |
| `SessionStart`, `UserPromptSubmit`, `PreToolUse` (`*`), `PostToolUse` (`*`), `PreCompact`, `SessionEnd` | as wired | `hook-packs.py` | dispatcher | the merged answer of the hooks of the packs active in this project and ratified by the Regent; none when no pack is active (`library/packs.md` §6) |

## 2. Guards

### Push to main — `guard-push.py`, then `hook-refs.py`

The Regent pushes `main` (conventions §4). Two guards hold that, and together they stop an agent that forgets; neither
stops one set on evading them with the Regent's credentials (the Regent, 2026-11-06).

`guard-push.py` reads the command's text before it runs and answers at once: denied, unless a `push` grant of the
Regent's names the branch (`library/judge.md` §2). A grant never covers deleting it, `--all`, `--mirror` or a `+`
refspec, and a failed lookup reads as no grant. Flags and branches are read as git reads them: a unique prefix
(`--del`), a short cluster (`-fd`), `heads/main`; `--no-verify` asks. A git alias is read as what it stands for, set
on the line or known to git where the command runs; both shell guards read it so, a force or a `reset --hard` behind
one included. 165-case table, one case of which reads it against a real bash. It fires when Claude Code's `if: git *`
matches, which `cd x && git push` and `bash -c "git push"` did in a live session, and it reads text, so a chain that
changes branch first, a shell alias, a git alias given through `GIT_CONFIG_*`, or what a substitution prints go past
it.

`hook-refs.py` stands behind it, on git's own `pre-push` event, which is told the refs being sent once all of that is
resolved. It lives in the repository, nothing machine-wide (the Regent, 2026-11-06): `SessionStart` writes
`<git folder>/regency-hooks/pre-push`, and `GIT_CONFIG_*` variables that name it as a hook in git's configuration
(`hook.regency.event`, `hook.regency.command`), in the `env` of the session folder's `.claude/settings.local.json`, which
`.git/info/exclude` keeps out of git.

- **Only what Claude Code starts sees it.** The Regent's terminal and GitHub Desktop read neither file, and nothing goes in
  `.git/hooks`, where Git LFS needs the one `pre-push` slot.
- **It follows the shell, not the repository.** A `cd`, a `-C`, `--git-dir`, a clone made in the same line, an alias or a
  script all reach the same hook, in whichever repository the push runs. A new session has it from its first command.
- **Another tool's `GIT_CONFIG_COUNT` stays as it is** (cloud-main-guard, R1). Where the session or the settings file
  already carries one, as a cloud session's git proxy does, the check goes in `GIT_CONFIG_PARAMETERS`, the variable
  `git -c` hands its children, which git reads beside the count. Nothing of the other tool's is copied into the file, and
  `hook-refs.py` first asks this git whether it reads both.
- **A session opened in the folder above its clones is covered too** (the Regent, 2026-12-24, N33), as a cloud thread
  with several repositories is. The setting goes in that folder's `.claude/settings.local.json`, the one file written
  outside a repository, and the check in the git folder of the first clone directly below it, by name; every clone that
  session's shells push from meets it.
- **The repository's own hooks run as they always did.** git runs a hook in its configuration beside `.git/hooks` and a
  repository's `core.hooksPath`, each with git's lines on stdin; if any fails, the push stops. `git lfs install` works in an
  agent's shell, and a commit costs what it cost.
- **A git with no such hooks would ignore them in silence**, so `hook-refs.py` asks git first (`git hook list`). The answer
  no gets `core.hooksPath` instead, with a forwarder per other hook that runs the repository's own, from its
  `core.hooksPath`, the Regent's `~/.gitconfig` or `.git/hooks`, and a `pre-push` that hands git's lines on, or to
  `git lfs pre-push` when `.gitattributes` names LFS and no hook does. That way costs: on Windows a commit went from 80 to
  520 ms and a rebase of 20 commits from 0.6 to 8.9 s. Under it `git lfs install` exits 2 (other installers that check
  `core.hooksPath`, such as `pre-commit`, may refuse too: run them in your own terminal), and `reference-transaction`,
  `post-index-change`, `push-to-checkout` and `proc-receive` are not forwarded.
- **The check.** Landing on `main` or `master` needs a `push` grant, deleting one never passes, a forced update also needs
  a `history` grant of `**`, and any failure refuses. A grant counts in the repository git is pushing from, so `--git-dir`
  does not carry it elsewhere. A shell with neither `CLAUDE_CODE_SESSION_ID` nor `CLAUDECODE` is no agent's and passes.
  With its script or Python gone, the hook refuses `main` and `master` in an agent's shell and nothing else, and says how
  out: a new session rewrites it, and with regency removed the `GIT_CONFIG_*` keys come out by hand.
  `python scripts/hook-refs.py --uninstall` takes out what it wrote, and only that; `--check` says what is owed.

Its self-test runs real git on a throwaway remote.

What stays out, named so nobody reads more into this:

- What skips any hook: `--no-verify` (the text guard asks on the forms it can read), `git send-pack`,
  `env -u` on the variable that names it, `env -i`. What overrides this one by name: `-c hook.regency.enabled=false` and the other
  `-c hook.regency.*`; on the `core.hooksPath` way, `-c core.hooksPath=`. What is no `git push`: `gh pr merge`, the API.
- Where the setting is not: a session opened outside a repository with no clone directly in its folder, or in the home
  folder, whose `.claude` is the machine's, where nothing is written and nothing is said; a session opened above clones,
  once the clone that holds the check is deleted, until the next session writes it again; and, with one context line at the session's start, a
  settings file that is tracked or unreadable, or a session or file where another tool holds both `GIT_CONFIG_COUNT` and
  `GIT_CONFIG_PARAMETERS`.
- A terminal started from an agent's shell inherits the setting and the session variables, so it reads as an agent's.
  Whether a `!` command's shell carries them is not yet seen; if it does, a `!` push of `main` needs a grant too.

**What a guard reads.** Both shell guards scan the command a shell would run: `guard_push.data_only` takes
out heredoc bodies that are only data before splitting. A body stays when a shell reads it (`bash <<'EOF'`,
`cat <<EOF | sh`); a quoted delimiter (`<<'EOF'`) otherwise makes it data; an unquoted one keeps only its
`$( )` and backtick substitutions, which a shell would run. Text written about a delete or a push is never
read as the act itself. `hook-journal.py` reads git verbs the same way.
`guard_push.segments` then reads quotes as bash reads them (segments-comments, QA-station-make-04 P4): a `#` that
starts a word outside quotes is a comment to the end of its line, whose quotes open nothing; a backslash outside single
quotes makes the next character text, and before a newline joins the lines; a `$( )` or a backtick pair inside `"..."`
is read as commands too. When it cannot be sure where a quote closes, it reads more, never less: a quote still open at
the end has the text after it read as commands as well, so the line asks rather than hides one. A word holding a brace
expansion is read as the words bash makes of it (`guard_push.braced`, N27): `rm -rf .g{i,}t` names the `.git`,
`{rm,-rf,x}` is an `rm`, and `src/{a,b}` is two paths a grant can cover. One that makes more than 512 words, or holds a
`${…}`, places no path, so the act asks; any other brace separates commands, as PowerShell's blocks and bash's groups
do. Its self-test checks both against a real bash: every command bash ran on fuzzed lines must stand at the head of a
segment, and the words made of built braces must be bash's. Not read: a brace whose list bash finds only past a first
`}` or inside an unlisted brace (`{},x}`, `{..{a,b}}`), and one holding a `$( )` or a backtick.

### Hazardous shell — `hook-hazard.py`

| Kind | Examples | PreToolUse | A grant may cover it |
|---|---|---|---|
| `cloud-read` | `kubectl get`, `aws s3 ls`, `aws ec2 describe-*`, `gcloud … list`, `terraform plan`, `--help` | nothing: runs | — |
| `cloud-write` | every other cloud CLI call, an unknown verb included | **deny**, unless the Regent quoted that exact command in this pass (conventions §6, R5.1) | never |
| `history` | `git rebase`, `git push --force`, `git filter-repo` | ask | yes, with `**` |
| `discard` | `git reset --hard`, `git checkout -- <paths>`, `git restore` | ask | yes |
| `delete` | `rm`, `Remove-Item`, `git clean -f`, `git branch -D`, `find -delete`, `DROP TABLE` | ask | file paths yes; SQL, docker, disk tools never |
| `layout` | `git worktree add/remove` | ask | yes, with `**` |
| `install` | `sudo …`, `apt-get install`, `brew install`, `winget install` | ask | never |
| `consent` | `packs.py ratify --yes`, `judge.py ratify --yes`, `station.py ratify --yes`; a `make` on a Makefile unratified, STALE or read past what was ratified | ask | never |
| `make` recipe | on a ratified Makefile, each line `make -n` prints, read as typed (`skills/station/SKILL.md`, "Make") | the line's own verdict | as for that act |
| grant store | a redirect into, or a non-reading command naming, a `JD.md`, `judge.json`, session grants or `station.json` | **deny** | never |

**Reading `make`.** A Makefile is code, so `make` is read only as the Regent ratified it (`station.json`, read through
`station.ratification`): on a Makefile unratified or STALE it asks as consent, and on a ratified one the hook runs
`make -n -B -k` with `MAKE` standing for a no-op, in station.py's cleaned environment, inside the line's deadline, and
reads every printed line in the folder make runs in, a `$(MAKE)` line as the `make` it types; make runs such a line
whole even under `-n` (under `.ONESHELL`, the whole recipe), so on a Makefile with a `$(MAKE)` line beside another
command, a substitution or a make reference it calls no `make -n` and asks as consent. A make under `find -exec`
(directly, after `env`, or in a shell's `-c` text, a `--` skipped) or `xargs` asks as consent whatever its words, and
the find's own acts are still read. Beside a make, every other command on the line, an `eval`'s text read as the line it
joins into, must be a known reader, a writer of only the files it names (none of them fingerprinted, nor a
`GNUmakefile`, `makefile` or `Makefile`, which make would read in place of the one ratified), a make or a `cd`; anything
else asks as consent, since the hook fingerprints before the line runs. A target that asks a second time in a
session carries the Judge's proposal (session state `make`). Which words
make it ask, and the limits, are in `skills/station/SKILL.md`, "Make".

Commands are tokenised by `guard-push.py`'s quote-aware splitter: text inside a commit message or an
`echo` is not a command; `bash -c "…"` is read inside. Every segment of a chain is judged: a confirmed
cloud write chained with `rm` still asks for the `rm`. A command behind a program that runs what follows it is read as
that command (`guard_push.RUNS_NEXT`, with each one's options and operands: `timeout 60 rm -rf x`, `nice`, `setsid`,
`stdbuf`, `flock`, `strace`, `xargs`, ...), and so is one handed over as a text (`flock <file> -c '…'`, `script -c '…'`,
`watch '…'`, `su -c '…'`); where the program gives it words, a time or a folder of its own (`xargs`, `parallel`, `entr`,
`watch`, `chroot`, `systemd-run`) no grant covers it. A program the table does not name hides the command (`mytool rm x`).
An `eval`'s words are read as the line they join into, so an
operator it quotes separates commands (`eval true '&&' rm -rf x`, N23), and a `cd` in it moves the shell. What
`git submodule foreach` runs is read as a command in every submodule, which no grant covers. A shell that takes its
commands from its input
(`… | bash`, `sh -s`, `source /dev/stdin`, `bash <(…)`) has the text the line itself writes for it read as commands
(`guard_push.fed_texts`, N21; both shell guards): what every `echo`, `printf`, `yes` and here-string before it on the
line prints, and an `echo` in the `<( )` it reads. Not read, so the act runs with no ask: what a file, a download or
another program sends it (`cat x.sh | bash`, `curl … | sh`, `base64 -d`), as `bash x.sh` is not; an octal or hex escape
in the printed text; and what a `$( )` prints into a `-c` or an `eval`.

**Where an act lands.** Each `cd`, `pushd` and `Push-Location` moves the shell as bash moves it, logically unless the
line turns physical mode on, and git's global `-C` moves as git does, where the file system lands it. From there every
path is placed where the file system lands it (bash's `~+` is the folder the shell is in; `~-`, `~+1` and `~-1` are
folders no script knows: N28; so is where a `cd` leaves the shell when its folder does not exist and the line goes on, or
when `CDPATH` may send it elsewhere), and a git act runs in the repository git finds. `**` and every relative
glob stop short of a place a link leads out to, of a repository nested in the work tree (a folder holding its own
`.git`, or a bare one as git reads it) and of the repository's own `.git`. A recursive removal (`rm -r`, `find`,
`Remove-Item -Recurse`, `rd /s`, `del /s`, `git clean -ff`) also reaches every repository nested below a folder it names
(the Regent, 2026-11-23), and the `.git` when it names the root (the Regent, 2026-11-25); `git clean -f`, given a `-d`
or a path, reaches every
bare repository there, and git clean never the `.git`. The agents' shell may set `dotglob`,
`GLOBIGNORE` or `globstar`, and a hook cannot see an option set outside the line, so every removal whose glob on the root
could reach the `.git` under any of them reaches it too, `rm -rf *` included (the Regent, 2026-11-25). Such a place asks
unless an absolute glob names it; a folder no script can know (`cd "$X"`, a `popd`, `--git-dir`, `--work-tree`) is
covered by no grant. The rule, and the places known where this reader reads less or more than bash and git do, are in
`library/judge.md` §2: a line read as physical where bash may be logical (N17); a git pathspec with magic or a wildcard
read as all it could match (N19); a glob's first wildcard
part read wider than bash (a bracket holding a class, `fnmatch`'s `[^…]`) and the rest of it not read; a dot folder a
glob's wildcard picks, read as picked whether or not `dotglob` is set; a link that leads out, removed by its own name,
read as the place it leads to (N7); a link the line makes with a program this reader does not know (`tar`, `rsync`),
and a repository it makes (R6). Not read either: the glob options `nocaseglob` (`.G*` reaches the `.git` under it) and
`extglob` (`!(…)` and `@(…)` are cut at the parenthesis), PowerShell's own reading of a `..` in a path, and git's
`--recurse-submodules`, which reaches nested repositories with no removal.

The search below a folder follows no link and enters no `.git`. It and the reading of a glob's part share one deadline
for the whole line, 3 seconds from when the hook starts on the line, checked before each folder is listed, before each
part is read and before each name is matched against it; what runs between two checks (listing one folder, reading one
part, matching one name) runs on past it. bash's reading of a part does not backtrack, and a part longer than 4,096
characters is not read. A search or a reading that runs out, and a part too long to read, place nothing, so the act
asks. Measured, not promised (QA-grant-latest-06, end to end on one Linux machine with a warm cache): 0.62–0.70 s over
26,064 folders and 208,512 files, 0.80–0.88 s over one folder of 1,000,000 files, and past 3 seconds over 150,000
folders and 1,500,000 files, where `git clean -fdx` at the root asks under `delete **`. A slower machine, a cold cache or
a network file system reaches the deadline on a smaller tree: more prompts, no act let through.

**Where the cloud verb sits.** `kubectl`, `helm`, `terraform`, `gsutil`, `bq` and the other single-verb
CLIs: the first word after the command. `aws`: the second (`aws <service> <operation>`, where
`describe-`, `list-`, `get-` read). `gcloud`, `az`, `doctl`, `oci`: the first known verb after the group.
A verb that is neither a known read nor a known write counts as a write.

**Confirming a cloud write.** A *pass* is the work between two messages of the Regent. At each message,
`hook-verbs.py` collects the cloud commands the Regent quoted (in backticks, in a code block, or alone on
a line) and they replace the previous list. A cloud write runs only when it equals one of them token by
token: quotes and spacing do not count, any other difference does (`--region us-east1` is not
`--region us-west1`).

### Writes — `hook-acts-guard.py`

First match wins:

1. **`.scope/`** anywhere in the path → deny. The Regent's raw material is read-only (R4.6).
2. **An existing act** → deny; writing a *new* one passes. Acts by file name: `ORD-####…`, `GT-##…`,
   `GATE_…`, `LADDER_…`, `…opinion…`, `…handoff…YYYY-MM-DD…` (conventions §7).
3. **A lock slice** cites the file in the manifest → deny; the Regent changes the norm first.
4. **A new name** (file or missing folder) carries `Base`, `Abs`, `Mgr`, `Helper`, `Common`, `Utils`
   → deny (conventions §14). Existing files keep their names.
5. **A grant store** (any `JD.md`, `~/.claude/regency/judge.json`, a grant file the Regent named,
   `~/.claude/regency/station.json`) → deny: only the Regent's words change it, through the hooks or the Regent's yes
   to a `ratify --yes` (`library/judge.md` §6).

### Grants (R15)

Each `ask` above is judged when it happens, and nothing locks the session after it: a `delete`,
`discard`, `history` or `layout` act runs without asking when **the Regent's grants cover every path it names**, one
grant or the parts of a divided one (`judge.covers`); otherwise it asks, and the ask carries the grant line the Judge
would propose, divided into parts that each fit the line, one per ask (`library/judge.md` §2). A `cd`
earlier in the chain moves where the later paths resolve. Installs, destructive SQL, docker prunes, disk tools,
cloud writes and consent are never granted. `guard-push.py` and `hook-refs.py` read one more kind, `push`. Grants come from the Regent: a `grant:` line in a message
(`hook-verbs.py`) or an answer to the Judge's pop-up (`hook-judge.py`). Where they live, STALE stores and
ratification: `library/judge.md`.

**Consent** (3.0). `python scripts/packs.py ratify ... --yes` lets a pack's hooks run code on the machine in one
project; so does `judge.py ratify --yes`, which records a changed grant store. `hook-hazard.py` classifies both as `consent` and asks: only the Regent approves it, after reading the review
that the same command prints without `--yes` (T5; `library/packs.md` §5).

### Elicitation — `hook-elicit.py` (engine: `scripts/elicit.py`)

A pop-up entry is an engine question when an open elicitation session's schema has a question with its header and
the entry carries, together with that header, either the wording the engine renders for the question now (every run
of whitespace counted as one space) or only labels of the question's options; an entry that shares the header alone
is another question, and so is one reworded and re-optioned at once. To recognise an entry the hook reads the open
sessions of the store; every other question passes untouched and nothing is recorded for it, and a project without an
open elicitation session is never written to. A denial is of the whole pop-up, the other questions in it included. A
session whose stored schema no longer matches its hash holds back only its own questions. Before the pop-up shows, the guard denies an engine question that arrives
with answers filled in, is already answered under unchanged upstream values and not reopened on the Regent's word
(counted as `repeat_denied`), is still blocked, does not apply, or is worded, optioned or multi-selected otherwise
than the engine renders it (recorded as `presentation_refused`, the denial carrying the rendering to use). After it,
each answer found under the entry's question text exactly as the entry carries it goes to `elicit.record_answer`, the
one way a value becomes confirmed, and only the transitive dependents of a changed value are invalidated; an answer
refused or not found confirms nothing, and a failure to record is said in the context line. A question asked in chat reaches no hook. Which session an entry belongs to,
and the limits: `library/elicitation.md` §5.

### Pack dispatcher — `hook-packs.py`

Runs the hooks of the packs active in the project (`<guidelines>/.packs/active.json`), each only when the Regent
ratified it at the pack's current tree fingerprint, and merges their answers: deny beats ask; allow and a rewritten
tool input are dropped, so a pack adds guards and never removes one; exit 2 blocks as Claude Code reads it; a crash or
a timeout is one `systemMessage` line. No `onFailure: block`: a broken pack is reported, never a stop. Its fast path
stats `active.json` and exits when no pack is active (+7.8 ms over a bare Python start, measured on Linux). Writes
nothing in the repository; its fingerprint cache and each pack's data folder live in the plugin's state folder.
Doctrine: `library/packs.md` §6.

## 3. Recorders

### Lineage — `hook-lineage.py`

After a file write in an adopted project:

- `shortcuts.record()` → the `prints` table of `<virtual>/index.sqlite`: the file's sha256, bytes, mtime, the
  hash it replaced, when, which session (`library/shortcuts.md` §3)
- with a built index (`scripts/idx.py build` set `meta.built`): the file is re-indexed and its nodes
  diffed against the index's last record — modified, added, removed, or only reformatted
- each `mark_stale` slice governing the file — by `refers_to` (the whole file, or a `#n:<id>` node) or
  because a changed node cites its anchor — gets, once per changed file, right under its anchor:
  `[warn'STALE' on='YYYY-MM-DD' changed='<rel>' nodes='<ids>' by='hook-lineage'] check this slice against the code; only a human removes this line`
  only when a governed node changed beyond whitespace; with no index, or a file the index never saw,
  every write counts (virtualpath §2)
- a `ledger_row` slice is never written inside its table: the context line names it instead
- one context line lists the slices now out of date

The slice resolver is `scripts/vp.py` (`resolve`); `vp.py stale` lists what the hook wrote. After writing
a STALE line the hook re-indexes that norm file and records its print (`source = lineage`), so the index
stays exact and the hook's own write never reads as drift.

### Journal — `hook-journal.py`

`<virtual>/checkpoints.jsonl`, append-only, trimmed to the latest 200 lines. One line per file write
inside the repository, git state change, hazardous command, subagent start/stop, task created/completed,
compaction and session end. Harmless shell commands, reads and writes outside the repository (a commit
message, memory, scratch) are not recorded.

Parallel async hooks append at once, and on Windows an append is a seek then a write, so two of them
overwrite each other. Each append and trim takes the file's lock, `hook_wire.holding`: an empty directory
beside it (`.checkpoints.jsonl.lock`), invisible to git. After 3 s without it the line is written anyway and the
trim waits (R4.5). `gov-queue.jsonl` and `returns.jsonl` are written the same way
(`hook_wire.append_lines`); `gov-keys.json` is one value rewritten whole, so without the lock the
packet is not counted and stderr says so, rather than drop what another writer counted.

```json
{"ts": "2026-10-09T20:28:20-03:00", "regency.event": "PostToolUse",
 "gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "Edit", "gen_ai.tool.call.id": "toolu_…",
 "gen_ai.conversation.id": "<session>", "gen_ai.agent.name": "main",
 "regency.target": "src/Page.razor", "regency.unit": "M03.S02.T04"}
```

Keys follow the OpenTelemetry GenAI semantic conventions so the file can be shipped to an OTel backend
as is. `python scripts/hook-journal.py --tail 20` prints the last lines.

**Stages** (issue #2, Sleepy Runs). Each `SubagentStart` and `SubagentStop` also goes to `<virtual>/stages.jsonl`,
trimmed only past 5000 lines, so a whole pass keeps where its time went after the journal has trimmed it away. At
`SubagentStop` the line carries the unit its prompt names (the first unit id in the subagent's first message) and the
tokens its own transcript (`agent_transcript_path`) reports: `gen_ai.usage.input_tokens`, `output_tokens`,
`cache_read.input_tokens`, `cache_creation.input_tokens`, each message counted once. A transcript that cannot be read,
or one over 64 MiB, leaves the tokens out; no figure is ever a guessed zero. `python scripts/hook-journal.py --stages
[unit]` pairs each start with its stop by agent id and prints one row per subagent (role, unit, start, minutes,
tokens in and out), then the totals per role; a unit filters by whole id levels (`M03` takes `M03.S02.T04`). The main
session's own turns are not subagents and are not timed here.

### Governance — `hook-gov.py` (engine: `scripts/gov.py`)

After Jan Kooiman (*Modern Governance*, 1993, ed.; *Governing as Governance*, 2003). Every packet a role or
`suba-` returns opens with two lines:

```text
gov: order=G2 · mode=co · element=image · from=QA · to=RGN · unit=M03.S02.T04
ask: approve SPEC v3 (criterion C-04 untestable)
```

| Field | Values |
|---|---|
| `order` | `G1` solving problems · `G2` institutions (SPEC vN+1, gates, ladder, escalation) · `G3` norms (conventions, maxims) |
| `mode` | `hier` down the tree (and PO → QA dispatch) · `co` between managers, or a manager and the Regent · `self` inside the span |
| `element` | `image` (spec, criterion, intent) · `instrument` (hook, gate, lint, template) · `action` (test, build, defect) |

G1 stays in the ledger; G2 and G3 reach the Regent. A missing, malformed or under-declared header routes up (E2):
a G1 whose text names a spec version or escalation climbs to G2, one that names a convention to G3. DA ↔ DV,
`hier` upward, `co` from an operator, G3 to anyone but the Regent and G2 to an operator are refused.
Tags are G1/G2/G3, never O#: regency's levels already use O4–O1.

`key=<slug>` (optional) names a finding's class; `gov.py recur` counts keys across passes and prints
the ones that keep coming back (the flywheel's sensor; aggregate in `<virtual>/gov-keys.json`).

**Return gate** (engine: `scripts/returns.py`). When a role agent was dispatched with the prompt
skeleton's `Stage:` line (`library/team/references/packets.md` §1) and that stage has a fixed shape
(§4 there), the returned packet is checked for presence and shape — never truth. The context line ends
`shape <role>.<stage> holds`, or names the misses and says `RETURN to <role>`; each miss is counted as
`key=return-<stage>-<field>` without counting a packet, so `recur` shows which field keeps going
missing.

**Suba envelopes.** Every JSON envelope in the returned message — one per suba the role wore
(`library/subagents/ALIGNMENT.md` §4) — is checked against `envelope.schema.json` and its suba's
`contract.json`. Each is logged to `<virtual>/returns.jsonl` (metadata — suba, unit, terminal, ask,
keys, misses — never the body); its keys are counted for `recur`, each miss as
`key=return-<suba>-<field>`. A suba returned by a role that does not own it is a miss, and a ledger
line that disagrees with `ongoing.json` is named, never written. Routing reads the message without
its envelopes, so a suba's hand-up never raises the role's own order. The context line adds
`subas: <name> ok` or the misses and `RETURN to <role>`.

### Resume — `hook-resume.py`

```text
regency resume · ledger 1 ongoing / 1 review / 1 blocked / 2 backlog · STALE 1 · latest Order ORD-0001
· last checkpoint 2026-10-09T20:28:20-03:00 Edit src/Page.razor · shortcuts check 0 · drift 0
· first peek: shortcuts.py peek, vp.py trace
```

`shortcuts check N · drift N` comes from `shortcuts.summary_part()` (R7). After compaction it reads `regency resume after compact`. When the project's stamp disagrees with the
installed regency, the line opens with `VERSION: …` — the version gate's own words
(`library/migrations/README.md` §2). When a speed mode's run left fuel, the line says so with its state,
`fuel: 2 left, disarmed (kraken-2026-10-28-1, pass 1)`; on `resume` the hook first disarms fuel this session had armed, with one
mark in the run's folder (`library/team/SPEED_MODES.md` §4). `--print` shows the line for the current folder.

### Verbs — `hook-verbs.py`

Every message of the Regent opens a pass. The hook:

1. records the cloud commands quoted in the message as the pass's confirmed writes (replacing the last
   list; a message with none clears it);
2. records every line that opens with `grant:` as the Regent's grant (`judge.record`), and ratifies every
   changed grant store when the message opens with a ratify verb (conventions §9), naming the rows it
   ratified, any `push` row first; a message that opens with `ratify makefile` records the Makefile fingerprint of
   the event's repository instead (`station.ratify`), naming the file, its includes, the fingerprint's first 12
   characters and how many lines run while make reads it; a dynamic include, an `$(eval` whose text is not a
   literal assignment, a `$(file <`, a `$(call` of `eval`, `file` or a name not written out, or a `load` is
   never ratified;
3. otherwise, for a message of 80 characters or fewer that opens with a verb, adds one line:
   `Regent verb 'prossiga' = work the whole queue -> /regency:proceed (conventions §9)`.

The hook reads the Regent's own words only: `<system-reminder>` blocks some surfaces prepend to the prompt
(a timezone line, context) are removed first (`hook_wire.regent_text`), so a verb behind them still opens
the message and a command quoted inside them confirms nothing.

Verbs come from the table in `library/conventions.md` §9, the only copy (`hook_wire.regent_verbs`).
Slash commands are never routed. `--table` prints the verbs as parsed.

### Shortcuts — `hook-shortcuts.py`

At `SessionEnd`, `shortcuts.refresh()`: the block between the `shortcuts:state` markers of
`.shortcuts/README.md` is rewritten when the state moved and left alone when it did not; no markers, no
write. No scan, so it fits the shared 1.5 s `SessionEnd` budget. The engine is `scripts/shortcuts.py`
(`library/shortcuts.md`).

### Reads — `hook-reads.py`

At `PostToolUse` of the Read tool, in an adopted project, one row in the `reads` table of the one store: session,
agent, path, the file's sha256, the lines the call returned, their bytes and the byte offset the first of them starts
at (`b0`) — no text. A table made before `b0` existed gains the column on the next write; its older rows keep `b0`
empty. `scripts/reconstruction.py`
reads the table back as the context-reconstruction ratio (`/regency:measure-context-reconstruction`). Async, so a
read never waits on it; the table keeps the latest 50 000 rows.

### Heartbeats — every hook

`hook_wire.serve` leaves one small file per (script, event) under the plugin's state folder
(`<state>/heartbeats/<script>.<event>`), holding the last time the harness ran that hook. It never writes
into a repository and a failure to write is ignored. `scripts/health.py hooks` reads them back against
`hooks/hooks.json`: a wired hook with no heartbeat has not run on this machine, which is how a hook that
fails open on a surface becomes visible (R11.11; `library/health.md` §6).

## 4. Files the hooks touch

| File | Written by | Read by | Where |
|---|---|---|---|
| `<virtual>/index.sqlite` — nodes | lineage (one file per write, once built), `idx.py build`, `shortcuts.py index` | `idx.py`, lineage, resume, `shortcuts.py drift` | project — a cache, gitignored by `<virtual>/.gitignore` |
| `<virtual>/index.sqlite` — prints | lineage, `shortcuts.py` (`record`, `index`, `refresh`) | `shortcuts.py drift`, `check`, `peek`; resume | the same file (R12: one store) |
| `<virtual>/index.sqlite` — reads | reads (one row per Read) | `reconstruction.py` | the same file (R12: one store) |
| `<virtual>/index.sqlite` — `elicit_*` | elicit (`elicit.py`, through `hook-elicit.py` for the Regent's answers) | `elicit.py`, `hook-elicit.py`, `analytics.py triage --from-elicit` | the same file (R12: one store) |
| `.shortcuts/README.md` state block | shortcuts (`SessionEnd`, handoff) | every returning agent | project |
| `<virtual>/checkpoints.jsonl` | journal | resume, handoff, `health.py hooks` | project |
| `<virtual>/stages.jsonl` | journal (subagent start and stop, trimmed past 5000 lines) | `hook-journal.py --stages`, the review packet | project |
| `<virtual>/gov-queue.jsonl` | gov | `gov.py queue`, `gov.py fit`, the Regent | project |
| `<virtual>/gov-keys.json` | gov (per-key aggregate, not trimmed with the queue) | `gov.py recur`, the Regent | project |
| `<virtual>/returns.jsonl` | gov (one line per suba envelope, metadata only, trimmed to 500) | `returns.py show`, the Regent | project |
| norm slices (one STALE line) | lineage | `vp.py stale`, the Regent | project |
| `<state>/sessions/<session>.grants.json` | verbs, judge (`grant:` lines, the Judge's pop-up) | hazard (`judge.covers`) | machine, outside any repository |
| `<guidelines>/JD.md`, `~/.claude/regency/JD.md`, named grant files | verbs, judge — never by hand unless ratified | hazard (`judge.covers`), `judge.py list` | project (`JD.md`, committed) or machine |
| `~/.claude/regency/judge.json` | verbs, judge, `judge.py ratify --yes` | every grant check (fingerprints, sources) | machine, outside any repository |
| `~/.claude/regency/station.json` | `station.py ratify --yes` (the Regent's yes); verbs on `ratify makefile` (`station.ratify`) | `station.py` before any make call that reads a Makefile | machine, outside any repository |
| `<state>/sessions/<session>.cloud.json` | verbs | hazard | machine, outside any repository |
| `<state>/sessions/<session>.make.json` | hazard (asks per make target, for the Judge's offer) | hazard | machine, outside any repository |
| `<git folder>/regency-hooks/` (marked `regency:hook-refs`), `env` in `.claude/settings.local.json` | `hook-refs.py` (`SessionStart`, `--install`; `--uninstall` takes out only these) | git, in what Claude Code starts | the clone and the folder a session opens in, never committed; never replaces a `GIT_CONFIG_*` it did not write |
| `<state>/heartbeats/<script>.<event>` | every hook (`hook_wire.serve`) | `health.py hooks` | machine, outside any repository |
| `<guidelines>/.packs/active.json` | `packs.py` (activate, ratify) — never a hook | `hook-packs.py`, `packs.py` | project |
| `<state>/packs/tree-<key>.json` | `hook-packs.py` (fingerprint cache) | `hook-packs.py` | machine, outside any repository |
| `<state>/packs/data/<pack>/` | a pack's own hooks (`${CLAUDE_PLUGIN_DATA}`) | the same pack | machine, outside any repository |

`<virtual>` is `<guidelines>/.shortcuts/.virtual/`. `checkpoints.jsonl`, `stages.jsonl` and the governance files are tracked
in git with the ledger (R5.3), and a project's ignore rules leave the journal tracked: this section is where that
rule lives, and a project's ignore file points here. The journal is written for every session, so it is nobody's
work: `/regency:arrange-cycle-commit` commits it last and alone without asking, and `vp.py trace` and
`migrate.py apply` name a tree dirty only with it in one line (the Regent, 2026-11-07). `index.sqlite` is a gitignored cache any clone rebuilds with
`shortcuts.py index` (R7.2, R12 — it replaces the tracked `fingerprints.json`, which `/regency:update` to 2.12
imports and then retires); the session files never leave the machine.

## 5. Market standards and where regency meets them

| Practice | Reference implementation | Regency mechanism |
|---|---|---|
| Durable execution: persist state per step, resume a thread from its last checkpoint | LangGraph checkpointers keyed by `thread_id` | journal + resume line; `PreCompact` writes a checkpoint before context is lost |
| Human-in-the-loop interrupt, resumed by human input | LangGraph `interrupt()` / `Command(resume=…)` | `ask` decisions; standing grants the Regent gives by place and kind (`library/judge.md`) |
| Approval scoped to one exact tool call | tool-call approval in agent SDKs | a cloud write runs only as the exact command the Regent quoted, for one pass |
| Idempotent side effects (a resumed step may run twice) | LangGraph interrupt rules (upsert, not create) | STALE written once per changed file; fingerprints upsert; journal append-only and trimmed |
| Tool guardrails with a tripwire that halts the run | OpenAI Agents SDK input, output and tool guardrails | PreToolUse guards (`deny` = tripwire) |
| Input routing before the model call | router / triage agents | `hook-verbs.py`, by table instead of inference |
| Handoffs between agents | OpenAI Agents SDK handoffs; A2A tasks | Orders (`handoff`, `dispatch`), role agents, `invoke_agent` lines in the journal |
| Task life cycle as explicit states | A2A task states | the work ledger (`library/virtualpath.md` §3), mapped below |
| Agent observability with a shared vocabulary | OpenTelemetry GenAI semantic conventions (status: Development) | journal keys `gen_ai.*` |
| Policy as code, failing closed | admission controllers, CI gates | guards answer `ask` on error; `onFailure: block`; doctor proves every guard fails on a planted defect |
| Least privilege per agent | scoped tool sets per agent | role agents' tool limits (`library/agents/`) |
| Data lineage and impact analysis | lineage graphs in data platforms | virtual paths + lineage hook |

A2A task state → ledger state:

| A2A | Ledger | Note |
|---|---|---|
| `submitted` | `backlog` | decided, not started |
| `working` | `ongoing` | needs evidence in `where` |
| `completed`, by a speed mode | `draft` | DRAFT/UNVERIFIED on plumbing until a `/regency:team` pass verifies it (`library/team/SPEED_MODES.md` §6) |
| `input-required`, `auth-required` | `blocked` | `blocked_by` names who decides |
| `completed` | `review` → `done` | an agent never writes `done` on its own work (T5) |
| `canceled`, `rejected`, `failed` | removed | version control and the handoff are the record |

## 6. Claude Code facts these hooks rely on

Checked against the Claude Code hooks reference on 2026-10-09.

| Fact | Consequence here |
|---|---|
| Exit 0 + JSON on stdout decides; exit 2 blocks with stderr; any other exit is a non-blocking error | every script exits 0 and lets the JSON decide |
| `PreToolUse` answers `permissionDecision`: `allow`, `deny`, `ask`, `defer` | guards use `deny` and `ask`; silence is allow |
| `additionalContext` is wrapped as a system reminder; each string is capped at 10 000 characters | one slice line, capped at 600 by `hook_wire.MAX_LINE` |
| Imperative, command-like context text can trip prompt-injection defences | context lines state facts, never orders |
| `if` is evaluated only on tool events | `if` is used only on `PreToolUse` |
| `async: true` runs in the background, has no timeout and cannot block | the journal is async except on `PreCompact` and `SessionEnd` |
| `onFailure: "block"` blocks the call when the hook cannot start, times out or answers badly (newer versions; older ones ignore the key) | set on every guard; doctor WARNs if one lacks it |
| `SessionEnd` hooks share a 1.5 s budget | the journal's `SessionEnd` entry has a 2 s timeout |
| `CLAUDE_PLUGIN_DATA` is the plugin's persistent data folder | the session's grants and cloud confirmations live there |
| A hook whose script is missing or broken fails open | doctor runs every `--selftest` and the wire test |

The command is `python "<script>"`. A machine where `python` is not on the PATH cannot start any hook:
the guards then block their calls (`onFailure`) and the recorders stay silent. Doctor runs with the same
interpreter it was started with, so run it as `python scripts/doctor.py`.

## 7. Operating

| Need | Command |
|---|---|
| health of every hook | `python scripts/doctor.py` |
| one hook's rules | `python scripts/<hook>.py --selftest` |
| the grants in force here | `python scripts/judge.py list` |
| does a grant cover this act | `python scripts/judge.py check delete build` |
| last checkpoints | `python scripts/hook-journal.py --tail 20` |
| the resume line here | `python scripts/hook-resume.py --print` |
| the first read on resume | `python scripts/shortcuts.py peek` |
| is the entry index honest / what changed outside the hooks | `python scripts/shortcuts.py check` · `python scripts/shortcuts.py drift` |
| the verbs as parsed | `python scripts/hook-verbs.py --table` |
| write a packet header | `python scripts/gov.py header --order G2 --mode co --element image --from QA --to RGN --ask "…"` |
| route a packet before sending | `python scripts/gov.py check packet.md --sender suba-validator` |
| what reached the Regent / is the load sustainable | `python scripts/gov.py queue` · `python scripts/gov.py fit --capacity 3` |
| confirm a cloud write | quote the exact command in a message: `` `gcloud run deploy api --region us-east1` `` |

## 8. Adding a hook

1. A new script in scripts/, named hook-<role>.py: import `hook_wire`; a pure `respond(event)`; `--selftest` against
   `hook_wire.build_fixture` with one planted case per rule.
2. Wire it in `hooks/hooks.json` with `${CLAUDE_PLUGIN_ROOT}`; a guard gets `onFailure: "block"`.
3. Add its rows to `REQUIRED_WIRING` and `SAMPLE_EVENTS` in `scripts/doctor.py`.
4. Add its row to §1 here.
5. `python scripts/doctor.py`.

## Sources

- [Claude Code hooks reference](https://code.claude.com/docs/en/hooks)
- [LangGraph durable execution](https://docs.langchain.com/oss/python/langgraph/durable-execution) and [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [OpenAI Agents SDK primitives](https://futureagi.com/blog/what-is-openai-agents-sdk-2026/)
- [OpenTelemetry GenAI semantic conventions explained](https://www.dash0.com/knowledge/opentelemetry-genai-semantic-conventions-explained)
- [A2A task states](https://a2a.hexdocs.pm/0.2.0/A2A.Task.Status.html)
