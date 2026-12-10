# PO frame: station-make, pass 01 — DRAFT

**Status: DRAFT for the Regent to ratify.** Nothing here is ratified. The pass HOLDs at F0 (norm ratified) until the
Regent ratifies or rewords §2 and answers §6. Where §2 needs an answer from §6, it says `[Qn]` and shows the PO's
recommendation as a placeholder, not as a decision.

- **Unit:** `station-make` (ledger: `.shortcuts/.virtual/ongoing.json`, state `backlog`).
- **Mandate:** the Regent, 2026-11-19 (`.changelog/CHECKPOINT.md`, "Team"): "the station gains Make
  (`station-make`): runner-neutral, the Makefile ratified by its contents, regency's own Makefile, its repeated targets
  offered to the Judge as grants, built by a team pass". The pass does not wait for the Regent's push of `main`
  (the Regent, 2026-12-10; CHECKPOINT "Next, in order" 2).
- **Cited norm:** none ratified. Candidate: §2 below. Once ratified it lives in `skills/station/SKILL.md` (a new
  "Make" section) and the documents §5 T1 names.
- **Criticality:** high. A Makefile is code that runs in the agent's shell past `hook-hazard.py` unread (§1.3), and the
  unit adds a ratification store the guards must protect (conventions §15.3: security is never skipped).
- **Maximum tolerable severity:** low. No open defect above low may be introduced by the unit (the bar grant-latest
  ran under). The Regent may set another.

## 1. Problem

What fails today without Make:

1. **The gate needs mise or a person.** `scripts/station.py` `cmd_gate` returns 2 with "mise not on PATH" or "no mise
   config"; the gate parts are then run by hand and declared `manual` (`skills/station/SKILL.md`, "Where it plugs in" 2).
   A repository whose checks are declared in a Makefile, the commonest runner there is, gets a manual gate and no log
   header naming what it ran on.
2. **`check` and `scaffold` know only mise.** The instrument layer is seven mise items (`station.py` `check_station`);
   `scaffold` writes only `mise.toml` (`render_toml`). A Makefile in the repository is invisible to the station.
3. **A Makefile is a path past the guard.** `hook-hazard.py` reads the command text (`library/hooks.md` §2); it holds no
   rule for `make` (`grep -w make scripts/hook-hazard.py`: no match). `make clean` whose recipe is `rm -rf build` runs
   with no ask and no grant: the same class as a command piped into a shell (N21, `hazard-piped-shell`).
4. **Reading a Makefile with make runs it.** GNU make expands `$(shell …)` while it parses, and runs recipe lines marked
   `+` or holding `$(MAKE)` even under `-n`. So `make -n`, `make -p` or `make -q` on an unreviewed Makefile already
   executes it: a ratification that is checked after make is called protects nothing.
5. **Trust in mise is bound to the path, not the contents** (`skills/station/SKILL.md`, Rules). The mandate asks that
   the Makefile be ratified by its contents, so a changed Makefile is untrusted until the Regent looks again.
6. **regency has no Makefile.** Its own gate is what CI runs (`.github/workflows/doctor.yml`: `build.py --check`,
   `doctor.py`) plus `conventions_check.py`, typed by hand; the return chain of conventions §10 is four commands typed
   in order. Each repeat is re-inference rule zero forbids (conventions §0).

## 2. Draft norm (candidate text for `skills/station/SKILL.md`, "Make")

**Runner-neutral.** The station's instrument layer has two runners, mise and Make, each optional. Without either, the
regency items still run and the gate is declared `manual`, as today. regency never requires make; installing it is
installing system software and is never granted (conventions §5).

**Detection.** The Makefile is the file GNU make would read in the repository root: `GNUmakefile`, `makefile`,
`Makefile`, the first that exists. Only GNU make is read `[Q7]`; another make on PATH is `SKIP make`.

**Ratified by its contents.** Before any make call, `station.py` fingerprints the Makefile: SHA-256 over its bytes and
over every file an `include`, `-include` or `sinclude` line names literally `[Q3]`. An include whose name holds `$(`, a
variable or a glob cannot be fingerprinted: the Makefile cannot be ratified and reads `FAIL makefile`.

- The record lives outside the repository, beside the Judge's: `~/.claude/regency/station.json`, one entry per
  repository's absolute path: `{file, sha256, includes, by, on}` `[Q4]`. A fresh machine or a cloud session has no
  entry, so the Makefile reads unratified until the Regent ratifies it there, as a `JD.md` reads STALE (`library/judge.md` §3, §5).
- Any change to a fingerprinted file makes it **STALE**: no make call, by the station or `[Q2]` by an agent, until the
  Regent ratifies it again.
- Only the Regent ratifies `[Q5]`: the verb `ratify makefile` (conventions §9, read by `hook-verbs.py`), or the Regent's
  yes to `station.py ratify --yes`, which `hook-hazard.py` asks for as `consent` and no grant covers.
  `station.py ratify` without `--yes` is the review: the file, its includes, the fingerprint, the targets, and every
  `$(shell`, `+` recipe and `$(MAKE)` line, read as text without calling make.
- The store is protected as the grant stores are (`library/judge.md` §6): `hook-acts-guard.py` denies a tool write to
  it; `hook-hazard.py` denies a shell command that writes it.

**Every make call** runs with `MAKEFLAGS`, `MFLAGS`, `GNUMAKEFLAGS` and `MAKEFILES` removed from the environment, with
`-f <the fingerprinted file>`, and without `-e`, so what runs is what was ratified.

**`check`.** New instrument items, `SKIP` while make is absent or no Makefile exists:

| Item | OK | WARN | FAIL |
|---|---|---|---|
| `make` | GNU make on PATH, version | — | — |
| `makefile` | found, fingerprint stable | — | a dynamic include |
| `ratified` | fingerprint equals the record | — | unratified or STALE: the Regent ratifies |
| `make-gate` | a `gate` target with prerequisites | no `gate` target | — |

`ratified` FAIL is owned by the Regent (the owners table gains the row). `make-gate` is read from
`make -pRrq -f <file> :` only once `ratified` is OK; otherwise it is `SKIP`.

**`gate`.** `--runner mise|make`; without it, mise when its gate task exists, else Make `[Q6]`. Through Make: refuse
(exit 3) an unratified or STALE Makefile; then each prerequisite of `gate` runs as `make -f <file> <prerequisite>`, one
verdict each, and the gate's own recipe last when it has one. Log header: `GNU make <version> · Makefile <sha256[:12]>`.
Exit codes as today.

**`scaffold-makefile [--write]`.** Proposes a Makefile from the stack `detect_stack` already reads: one target per test
command, `gate` depending on them, `.PHONY` for each. `--write` only when the Regent asked and no Makefile exists; it
never overwrites. The written file is unratified: the Regent reviews it and ratifies it.

**`line`.** Names the runner: `make <version> · ratified|STALE|unratified · gate -> n check(s)`.

**regency's own Makefile** (repository root, never shipped `[Q9]`): `PYTHON ?= python`; a `gate` target whose
prerequisites are `build-check`, `conventions` and `doctor`, CI's checks; and one target that chains the return inputs
of conventions §10 `[Q8]`. It holds no machine path (doctor). It is ratified like any other.

**Targets offered to the Judge** `[Q1]`. Recommended reading: on a ratified Makefile, `hook-hazard.py` reads
`make -n -f <file> <target>` as if its lines were typed, so a recipe's `delete`, `discard`, `history` or `layout` act
asks and is covered by an ordinary grant. When the same target asks a second time in a session, the Judge proposes
the grant that would cover it (its kinds and paths) in its pop-up; the Regent picks the scope or says No. The grant
kinds and `judge.covers()` stay as they are.

## 3. Acceptance criteria

Each runs in a throwaway git repository `$T` with `python scripts/station.py --repo $T …`, `REGENCY_MISE=none`, and a
temporary `HOME` so the real `station.json` is untouched. The suite is `station.py --selftest`, green on Python 3.14.

1. **make absent.** Given `PATH` without make and a Makefile, when `check`, then `SKIP station.make` and every make item
   `SKIP`, and the verdict is unchanged by Make.
2. **No make call before ratification.** Given a Makefile with `X := $(shell touch $T/ran)` and no record, when `check`,
   `gate --runner make` and `line`, then `$T/ran` does not exist after each; `check` prints `FAIL station.ratified`;
   `gate` exits 3 with a line starting `REFUSED  station.ratified`.
3. **Review is read-only.** When `station.py ratify` (no `--yes`), then it prints the fingerprint and flags the
   `$(shell` line, `station.json` is unchanged, and `$T/ran` does not exist.
4. **Ratify, then STALE.** After `station.py ratify --yes`, `check` prints `OK station.ratified`. When one byte of the
   Makefile changes, then `FAIL station.ratified … STALE`; the same holds when one byte of a literally included file
   changes.
5. **Dynamic include.** Given `include $(X).mk`, then `FAIL station.makefile` and `ratify --yes` records nothing
   (non-zero exit).
6. **Clean environment.** Given `MAKEFILES=$T/evil.mk` in the caller's environment and a ratified Makefile, when
   `gate --runner make`, then `evil.mk` is not read (a marker it would create is absent).
7. **Gate, one verdict per check.** Given a ratified Makefile with `gate: a b` where `a` exits 0 and `b` exits 1, when
   `gate --runner make --log $T/g.log`, then exit 1, `PASS  gate.a`, `FAIL  gate.b` with its evidence, and the header
   names GNU make's version and the fingerprint's first 12 characters. A second run with the same `--log` exits 2.
8. **Runner choice.** With both a mise gate task (stub) and a ratified Makefile, `gate` without `--runner` runs the
   runner §6 Q6 settles; `--runner make` runs Make.
9. **Scaffold.** `scaffold-makefile` prints a Makefile with a `gate` target and writes nothing; `--write` with no
   Makefile writes one and exits 0; with one present exits 1 and leaves it byte for byte.
10. **Store protected.** `hook-acts-guard.py` denies a Write to `~/.claude/regency/station.json`; `hook-hazard.py`
    denies `echo x > ~/.claude/regency/station.json` and asks (`consent`) before `station.py ratify --yes`; each in its
    own self-test.
11. **The verb.** A Regent message opening `ratify makefile` records the current fingerprint (hook-verbs self-test);
    the same text inside an `<agent-message>` records nothing.
12. **regency's Makefile.** On the Regent's ratification, `make gate` in this repository runs `build.py --check`,
    `conventions_check.py` and `doctor.py`, and `station.py gate --runner make` gives three verdicts; `doctor.py`
    reports no machine path in it; `package.py` leaves it out of the `.plugin`.
13. **Wiring.** `/regency:station:scaffold-makefile` (and `:ratify` if Q5 adds it) are in `library/registry.json`;
    `python scripts/build.py --check` and `python scripts/doctor.py` exit 0.
14. **Judge offer** (form set by Q1). Under the recommended reading: on a ratified Makefile with `clean: ; rm -rf
    build`, `make clean` asks as `delete build`; a `delete build/**` grant lets it run; the second ask of `clean` in a
    session carries the Judge's proposal. On an unratified one, `make clean` is read as Q2 settles.
15. **Documents first.** The norm text is in `skills/station/SKILL.md` (and `library/judge.md`, `library/hooks.md`,
    conventions §9 where they change) in a commit before the code that implements it.

## 4. Out of scope

- Installing make anywhere, Windows included; BSD make, `nmake`, `just`, `task` (`SKIP`).
- Fingerprinting what a recipe calls (scripts, tools): the ratification stops at the Makefile and its literal
  includes, as mise trust stops at its config. Stated limit, not a defect.
- Rules that remake an included makefile and restart make: a stated limit.
- Changes to the mise items, mise trust, or `scaffold` (mise).
- New grant kinds, unless the Regent picks Q1 (a).
- `hazard-piped-shell` (N21) and `shell-reading-model`: their own units.
- Converting a `mise.toml` into a Makefile or back.
- The push of `main` and the release.

## 5. Span and tasks

**Declared span:** F0–F6, in `skills/station/SKILL.md`, `scripts/station.py`, `library/registry.json` (and generated
aliases via `build.py`), `scripts/hook-acts-guard.py`, `scripts/hook-hazard.py`, `scripts/hook-verbs.py`,
`library/conventions.md` §5 and §9, `library/judge.md` §6, `library/hooks.md` §2 and §4, `library/headless.json`,
`scripts/package.py` (exclusion only), a new `Makefile` at the root, `.changelog/` and the ledger. Work outside it
halts and returns to the PO.

Ordered, one DV commit each, every commit green (`doctor.py`, the touched self-tests):

| # | Phase | Task |
|---|---|---|
| T1 | F0 | `docs`: the ratified norm into `skills/station/SKILL.md`, the store into `library/judge.md` §6 and `library/hooks.md` §2, §4, the verb into conventions §9 (only after the Regent ratifies §2) |
| T2 | F1–F2 | `feat`: `station.py` detection, fingerprint (file plus literal includes), `station.json` read, `ratify` review and `--yes`; self-test for AC 3–5 |
| T3 | F2–F3 | `feat`: `check` and `line` gain `make`, `makefile`, `ratified`, `make-gate`; no make call before `ratified` OK; clean environment; self-test AC 1, 2, 6 |
| T4 | F3 | `feat`: `gate --runner`, the Make path, refusal exit 3, log header; self-test AC 7, 8 |
| T5 | F3 | `feat`: `scaffold-makefile [--write]`; self-test AC 9 |
| T6 | F5 | `add`: registry entries, `build.py`, headless route for the Make gate; AC 13 |
| T7 | F4 | `feat`: guards — `hook-acts-guard.py` and `hook-hazard.py` protect `station.json`, `station.py ratify --yes` asks as `consent`; self-tests AC 10 |
| T8 | F4 | `feat`: `hook-verbs.py` reads `ratify makefile`; self-test AC 11 |
| T9 | F4 | `feat`: `hook-hazard.py` reads `make` per Q1/Q2 and the Judge's offer; self-test AC 14 (K14, K15 first, per the Regent's 2026-12-02 order for the next unit that edits `hook-hazard.py`) |
| T10 | F5 | `add`: regency's own `Makefile`, excluded by `package.py`; AC 12 (ratified by the Regent before `make` runs) |
| T11 | F6 | `docs`: CHECKPOINT, HISTORY, ledger, version per Q10 |

T9 is the riskiest and the one most open: if the Regent answers Q1 or Q2 with anything but the recommendation, T9
changes shape, and with Q2 (a) and Q1 (c-deferred) it leaves the unit.

## 6. Open questions for the Regent

**Q1. What "its repeated targets offered to the Judge as grants" grants.**
(a) A new grant kind `make` naming targets; `hook-hazard.py` asks before every agent `make <target>`; a `make` grant
holds only while the Makefile's fingerprint is ratified; the Judge proposes one after a target asked N times.
(b) No per-target grant: ratifying the Makefile is the grant; a ratified Makefile's targets run freely.
(c) Recipe-level: on a ratified Makefile, `hook-hazard.py` reads `make -n <target>` as if typed; a recipe's hazardous
acts ask and take ordinary grants; the Judge proposes them on a target's second ask. Kinds unchanged.
*Recommend (c):* it closes the hole of §1.3, keeps conventions §5 (the build runs without asking unless it deletes),
and leaves `judge.covers()` a lookup. Cost: `make -n` time counts against the hook's 3 seconds.

**Q2. Does "before make is called" bind only the station, or every agent `make`?**
(a) Only `station.py`. (b) `hook-hazard.py` also asks before any agent `make` on an unratified or STALE Makefile, as
`consent`, never granted. *Recommend (b):* agents call make directly; a ratification only the station reads protects
one caller of many.

**Q3. What the fingerprint covers.** (a) The Makefile alone. (b) The Makefile plus every literally named include; a
dynamic include cannot be ratified. *Recommend (b):* an include is Makefile text.

**Q4. Where the record lives.** (a) `~/.claude/regency/station.json`, machine-level, as `judge.json`. (b) A committed
file in the repository, read STALE on a new machine until ratified. (c) A section of `judge.json`. *Recommend (a):*
the agent's tree is the thing under review; the record should sit outside it, guarded as `judge.json` is.

**Q5. How the Regent ratifies.** (a) The verb `ratify makefile` plus a yes to `station.py ratify --yes` (asked as
`consent`), as grants are (`library/judge.md` §5). (b) The consent ask only. (c) As (a), and also the Judge's pop-up.
*Recommend (a);* whether it gets an alias `/regency:station:ratify` follows.

**Q6. Which runner `gate` uses when both exist.** (a) mise when its gate task exists, else Make; `--runner` overrides.
(b) Both, and both must be green. (c) The project names it (a line in its guidelines). *Recommend (a):* today's
behaviour holds where mise is set up.

**Q7. Which make.** (a) GNU make only (`make -pRrq` for prerequisites); others `SKIP`. (b) Any POSIX make, prerequisites
read from the text. *Recommend (a):* reading make's own database is a lookup; parsing Makefiles by hand is the
shell-reading problem again.

**Q8. What regency's Makefile chains into "one make target".** (a) `gate`: CI's checks plus `conventions_check.py`.
(b) The return chain of conventions §10: `migrate.py gate`, `vp.py ongoing`, `vp.py trace`, `shortcuts.py peek`.
(c) Both, as two targets. *Recommend (c):* (a) is the station gate this unit needs to run on itself; (b) is the
repeated input the mandate names.

**Q9. Does the Makefile ship.** (a) Repository only, out of the `.plugin`, like `.github/`. (b) Shipped.
*Recommend (a):* projects get theirs from `scaffold-makefile`.

**Q10. Version.** (a) `+b` (3.5): an extension of the station. (b) `+a` (4.0): a new ratified trust. *No
recommendation beyond noting* that a new ratification store and a guard change were `+a`-sized in grant-latest's
drafting, and the Regent shipped that line as 3.4.

**Q11. Criticality.** The PO sets high, max tolerable severity low (top of this file). The Regent may set another.
