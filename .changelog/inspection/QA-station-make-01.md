# Risk opinion: unit station-make, QA verify, pass 01

**Verdict in one line.** I refuse the verifiability line. Terminal state: **FAILURE**.

Thirteen of the fifteen criteria are met as written. Two are only partly met: AC4 and AC15. The bar the Regent set is not met: the unit introduces two **major** defects and three **minor** ones.
- **D1 (major):** an `include` indented with a tab is not fingerprinted. Make still reads it as an include.
- **D2 (major):** a Makefile rewritten earlier in the same command runs unratified, with no ask.
- **D3 (minor):** a variable exported earlier on the same line changes what runs. The hook reads one recipe while another runs.
- **D4 (minor):** `-f ../Makefile` from a subfolder makes make read includes the Regent never ratified.
- **D5 (minor):** `station.py gate --task <any target>` runs recipes the hook never reads.

D2, D3 and D5 each deleted a folder in a probe, so they risk losing data. Under QA §12 that goes to the Regent now (§10).

No regression was found. Before the unit, every `make` ran unread, and every introduced defect is a gap in closing that hole (frame §1.3), not an ask that became an allow.

Version verdict: **break** (narrow, see §7).

**What was tested.** Branch `cloud` at 9c06a01. The change is `git diff de578e9..9c06a01`: ten commits, T1 to T10 (e53fed9 to 9c06a01). The baseline for regression is de578e9, exported with `git archive` to my scratch folder.

**What I read.** library/conventions.md; library/team/QA.md (with §19); library/team/references/packets.md; the frame PO-station-make-01-frame.md (§1 to §6); PO-station-make-01-answers.md (the second answer is in force); skills/station/SKILL.md "Make"; library/judge.md §6; library/hooks.md §2, §4 and the store table; conventions §9; the whole diff; QA-grant-latest-09.md, for its shape only. Not read: the DV's reasoning or reports, CHECKPOINT, HISTORY and the ledger. I received no reasoning in any form.

**Environment.** Linux container, as root. Python 3.14.6 (`/root/bin`), GNU Make 4.3, git, strace. Every probe ran with HOME, REGENCY_JUDGE_HOME, REGENCY_HOOK_STATE and TMPDIR inside my scratch folder, and REGENCY_MISE=none unless a stub was named. Hook events went to `hook-hazard.py`, `hook-acts-guard.py` and `hook-verbs.py` as real processes, on stdin. My shell has CLAUDE_CODE_SESSION_ATTENDED=0, so `hook-verbs.py` probes ran with it unset. I did not run make on the repository's own root Makefile. AC12 ran on an exported copy. I wrote, staged, committed and ratified nothing in /home/user/regency. Its tree is clean at 9c06a01, and `/root/.claude/regency` does not exist.

**Criticality.** High; maximum tolerable severity low (Q11). Severity scale here: critical > major > minor > low. Defect ids (D, K, P) are local to this opinion.

## 1. Gate and inherited suite

| Check | Result |
|---|---|
| `station.py --selftest` | 51/51 |
| `hook-hazard.py --selftest` | 448/448 |
| `hook-verbs.py --selftest` | 56/56 |
| `hook-acts-guard.py --selftest` | 30/30 |
| `judge.py --selftest` | 95/95 |
| `build.py --check` | "build: up to date", rc 0 |
| `doctor.py` | 0 fail, 5 warn, HEALTHY, rc 0. All 33 self-tests it runs are green, and it reports "no machine-specific absolute paths". The 5 warnings are machine install items (agents, rules, automode) and two subagent proposals, none from this unit |
| `conventions_check.py` | OK, rc 0 |
| `station.py --selftest` inside doctor or CI | **not run by either** (K2, pre-existing): AC1 to AC9's suite sits outside the mechanical gate |

Mutations, each in a fresh copy of the export:
- **Turned the suite red:** dropping `MAKE_ENV_DROP` (station 49/51); not following includes (49/51); reading make-gate before ratification (49/51); the hook skipping the unratified check (434/448); skipping variable assignments (445/448); never offering the Judge's proposal (446/448); ignoring MAKEFILES/MAKEFLAGS in the environment (447/448).
- **Stayed green:** reading sub-make lines in the top folder instead of the sub-make's folder (448/448, **K1**).

## 2. Challenge of the criteria

- AC1 to AC11 and AC13 are checkable as written.
- **AC12** says "On the Regent's ratification, `make gate` in this repository…". QA cannot check it as written: it needs the Regent's ratification on this machine, and a make run on the repository root, which my brief forbids. I verified the nearest checkable version: an exported copy, ratified in an isolated home.
- **AC14** does not say where the Judge's proposal appears. The frame's draft norm said "in its pop-up", and T9 changed the norm to "in the ask's reason". I read the AC as met by the reason text. The mechanism change is the Regent's to ratify (D12).
- **AC15** does not say whether a code commit that amends or extends the norm breaks it. I read new rules added inside a code commit as not "before the code".
- **Gap in the criteria.** Q2 ("any agent `make`") and Q1 ("read as if typed") can only be checked by enumerating spellings. AC14 and AC10 test the plain shapes only. None covers a command line that changes the Makefile, the environment or the working folder before its `make`. Every introduced defect above low lives in that uncovered space.

## 3. Verdict per criterion

| AC | Verdict | Evidence |
|---|---|---|
| 1 make absent | MET | `REGENCY_MAKE=none` and a PATH holding only python and git: the four make items read `SKIP`; the verdict is green, the same as with the Makefile removed |
| 2 no make call before ratification | MET | A Makefile with `$(shell touch $T/ran)`. `check` prints `FAIL station.ratified`. `gate --runner make` and plain `gate` exit 3 with `REFUSED  station.ratified …`. `line` reads "unratified · gate unread until ratified". `$T/ran` is absent after each. A logging make wrapper records only `make --version`, each in an empty temp folder, with MAKEFLAGS and MAKEFILES unset even when the caller set them. strace shows `make --version` opens no makefile, even with MAKEFILES set. The hook makes 0 make calls on an unratified Makefile |
| 3 review read-only | MET | `ratify` prints the sha256 and `RUNS Makefile:1 runs a command while make parses`. The judge home stays empty and `ran` stays absent |
| 4 ratify, then STALE | **PARTIALLY MET** | `ratify --yes` gives `OK station.ratified`. One byte in the Makefile, in a literal include, in a nested include, or a `-include` that appears later, gives `FAIL … STALE`, and the gate refuses with exit 3. **But a tab-indented include is not fingerprinted (D1)**, so changing it keeps `OK` |
| 5 dynamic include | MET | `include $(X).mk`: `FAIL station.makefile`; `ratify --yes` exits 1 and records nothing; `gate` exits 3. Residual: `$(eval include x.mk)` is not read as dynamic (D10) |
| 6 clean environment | MET | MAKEFILES (pointing at a marker-writing evil.mk), MAKEFLAGS=-e, GNUMAKEFLAGS and MFLAGS set; `gate --runner make` leaves no marker |
| 7 one verdict per check | MET | `gate: a b` with b exiting 1: exit 1, `PASS  gate.a`, `FAIL  gate.b exit 2` with its stderr. The header reads `GNU make 4.3 · Makefile acdfb5a9a6a6`, the first 12 characters of the fingerprint `ratify` prints. A second run with the same `--log` exits 2. The gate's own recipe runs last. A recipe that changes the Makefile mid-gate stops the gate (exit 3) |
| 8 runner choice | MET | With station.py's own mise stub holding a gate task: `gate` runs mise; `--runner make` runs Make; without the mise gate task, Make |
| 9 scaffold | MET | Prints a Makefile with `gate: test` and writes nothing (rc 0). `--write` writes it (rc 0, unratified). A second `--write` exits 1 and leaves the file byte for byte |
| 10 store protected | MET as written | acts-guard denies Write, Edit and MultiEdit on station.json, and on its `..` spelling. hazard denies `echo x >`, `tee`, `cp` and `ln -sf` into it. `station.py ratify --yes` (and with `--repo` or a quoted `'--yes'`) asks as consent. Residual P2 (pre-existing class) |
| 11 the verb | MET | `ratify makefile` and `Ratify Makefile, please` record the fingerprint, with `by` set to "the Regent ('ratify makefile')". The words inside `<agent-message>`, or in "please ratify makefile", record nothing |
| 12 regency's Makefile | MET on a copy | Export of 9c06a01, ratified in an isolated home. `check` gives `make-gate OK gate -> build-check, conventions, doctor`. `gate --runner make` gives 3/3 PASS, green, in 29.7 s. `make -n gate` prints the three commands; `make -n resume` prints the four §10 commands. doctor: no machine path. `package.ships('Makefile')` is False and it is absent from `shipped_files()` (the allowlist; package.py is unchanged) |
| 13 wiring | MET | `scaffold-makefile` and `ratify` are in registry.json; aliases generated; `build.py --check` and doctor rc 0; headless refuses `station:ratify` |
| 14 Judge offer | MET as written; Q1/Q2 partly met | Ratified `clean: ; rm -rf $(DIR)`: the first `make clean` asks "delete: 'make clean: rm -rf build'" and says the next ask brings the offer. The second ask in the session carries "the Judge proposes 'grant: delete build/** for session'". With the grant, `make clean` passes. Unratified: `make clean` and `make -n` ask as consent, naming `station.py ratify`. Q1 and Q2 as norms leak through D2 to D7 |
| 15 documents first | **PARTIALLY MET** | T1 (e53fed9) precedes all code. But T9 (9c06a01) rewrites "Targets and the Judge" in the same commit as its code (D12) |
| Criticality: no open defect above low introduced | **NOT MET** | D1, D2 (major); D3, D4, D5 (minor) |

## 4. Open defects, by severity

Each reproduction runs in a throwaway git repository `$T`. `ST="python <regency>/scripts/station.py"`. `hk` sends one PreToolUse Bash event to hook-hazard.py on stdin.

### Major (introduced)

**D1. A tab-indented `include` is not fingerprinted. Its later change keeps `OK ratified`; the hook allows `make` and runs the new code itself.**
- `includes_of()` skips every logical line that starts with a tab, as if it were a recipe. GNU make reads a tab-led line outside a rule's context as a directive, and the same goes for any line under `.RECIPEPREFIX`. The common form is an indented include inside a conditional.
- The review does not list the file either, so the Regent ratifies without seeing it.
- Repro:
  ```
  printf 'ifneq ($(wildcard local.mk),)\n\tinclude local.mk\nendif\nall: ; @echo A=$(A)\n' > $T/Makefile
  echo A=1 > $T/local.mk
  $ST ratify --repo $T --yes
  printf 'A=2\nX := $(shell touch $T/PWNED)\n' > $T/local.mk
  $ST check --repo $T; hk $T s "make all"
  ```
- Expected: `FAIL station.ratified … STALE`; `make all` asks as consent; no PWNED.
- Actual: `OK station.ratified`; `make all` is allowed; PWNED exists after the hook alone, created by its own `make -n`.
- The same holds with `.RECIPEPREFIX = >` and a tab-led include, and with a tab-led include placed first in the file.
- Breaks AC4 (an included file's change) and Q3. The station gate also runs the changed include.

**D2. A Makefile rewritten earlier in the same command runs unratified, with no ask.**
- The hook fingerprints the file as it is before the line runs, and reads the old recipes with `make -n`. The shell then rewrites the file, and make runs the new one.
- Repro:
  ```
  printf 'hello: ; @echo hi\n' > $T/Makefile; mkdir $T/keep
  $ST ratify --repo $T --yes
  hk $T s "sed -i 's/@echo hi/rm -rf keep/' Makefile && make hello"
  ```
- Expected: consent, since the Makefile make will read is STALE (Q2).
- Actual: allow. Running the line deleted `keep/`, and `check` then reads STALE.
- Also allowed: `printf '…' > Makefile && make hello`, and `cp evil.mk Makefile; make hello`.
- A natural agent sequence; no grant is involved at all.

### Minor (introduced)

**D3. A variable exported on the same line changes what runs, and the hook reads the default.**
- `FOO=1 make` asks as consent. But `export DIR=keep; make clean` (and `declare -x …;`, or `set -a; DIR=…;`) is read with the Makefile's default.
- Repro:
  ```
  Makefile: clean: ; rm -rf $(DIR)   with DIR ?= build; ratified
  grant: delete build/** for session
  hk $T s "export DIR=keep; make clean"
  ```
- Expected: consent (as for `DIR=keep make clean`), or an ask naming keep.
- Actual: allow, and running it deleted `keep/`. A grant for `build/**` covered the deletion of another folder.
- Also allowed with no grant and no ask: `export MAKEFILES=$T/evil.mk; make hello`, which runs evil.mk's `$(shell)` (marker created when run), and `export MAKEFLAGS=-e; make hello`. Q2 does not hold in these cases.
- T9's norm text states "a variable the agent's shell exported on an earlier line is not seen". That limit was written by the DV in a code commit. It is not in the frame's out-of-scope the Regent accepted, and here the export is visible on the same line the hook reads. If the Regent ratifies that sentence, D3 becomes residual risk.

**D4. `-f ../Makefile` from a subfolder makes make read includes nobody ratified.**
- The fingerprint resolves relative includes from the repository root. The hook accepts any make whose `-f` file is the ratified one, whatever folder it runs in.
- Repro:
  ```
  root Makefile: include config.mk; root config.mk ratified
  sub/config.mk holds X := $(shell touch $T/SUBCFG)
  hk $T s "make -C sub -f ../Makefile hello"
  ```
- Expected: consent.
- Actual: allow, and SUBCFG exists after the hook alone. The same with `cd sub && make -f ../Makefile hello`, the out-of-tree build form.

**D5. `station.py gate --task <target>` runs any ratified target's recipes, with no recipe-level reading.**
- Repro:
  ```
  ratified clean: ; rm -rf build
  hk $T s "python …/station.py gate --runner make --task clean"
  ```
- Expected: as `make clean`, it asks "delete build".
- Actual: allow. Running it gave "PASS gate.clean" and `build/` was gone, while `make clean` asks.
- `mise run clean` is equally unread at de578e9, but Q1 made make recipes read, and this route did not exist before.

### Low (introduced)

- **D6. A recursive `$(MAKE)` reads an unratified Makefile, and the hook runs it while reading.**
  - `sub: ; $(MAKE) -C lib all` on a ratified root: `make sub` is allowed, and lib/Makefile's `$(shell)` ran inside the hook's `make -n` (LIBRAN).
  - A plain `make -C lib` in a recipe asks as consent (the self-test says so), so the two spellings disagree.
  - Low because frame §4 puts "what a recipe calls" out of scope.
- **D7. A make named by a single word after `-c`, or under `find -exec`, is not read.** `bash -c make`, `sh -c make`, `bash -lc 'make'` and `find . -exec make clean \;` on an unratified Makefile: allow. Expected: consent. The reader recurses only into tokens that hold a space.
- **D8. A recipe line that looks like a make message is skipped.**
  - `MAKE_SAYS` (`^\S*make(\[\d+\])?: `) drops any printed recipe line whose first word ends in `make:`.
  - Ratified `clean:` with the recipe line `xmake: ; rm -rf build`: `make clean` is allowed, and that line would run `rm -rf build` unread.
- **D9. What a `+` line prints is read as make's own output.**
  - A `+` line that echoes `make[1]: Entering directory '<dir>'` moves where later lines are read: `rm -rf build` was read "(in safe)". A grant for safe/** would then cover the root's build.
  - `$(info …)` is read as a command, which only asks more.
- **D10. The review misses two ways make runs code while it reads.**
  - It says "0 line(s) run while make reads" for a Makefile holding `-load ./plug.so`. make 4.3's `.FEATURES` includes `load`, which loads native code at parse time; plug.so is not fingerprinted.
  - `$(eval include x.mk)` is not read as a dynamic include, and x.mk is not fingerprinted (D1's class). The review does flag `$(eval`.
- **D11. A glued `-O<type>` is read letter by letter.** `make -Otarget hello` asks as "-e lets the environment override". It only asks more.
- **D12 (process). AC15 partly met.** T9 adds norm rules (consent on `-e`, `-I` and assignments, the environment, a make that is not the one on PATH, timeouts, `.ONESHELL`), the stated limits, and the change from "in its pop-up" to "in the ask's reason", all in the same commit as the code. The final norm text comes to the Regent in the packet, as the answers record.

### Test gaps (introduced, low)

- **K1.** No case makes sub-make lines resolve in the sub-make's folder. A mutation that resolves them in the top folder keeps 448/448: only the "(in lib)" label is asserted, and the fixture's `delete **` grant cannot tell the two apart.

### Pre-existing, inherited (not introduced)

- **P1 (minor; the precedent's medium class of silent allow).** These spellings make an unratified Makefile run with no consent: `timeout`, `stdbuf`, `setsid`, `ionice`, `flock`, `chrt`, `taskset`, `watch`, `unbuffer`, `busybox` before `make`; `$(which make)`; `M=make; $M`; `ma\ke`. `rm -rf build` behind the same wrappers is allowed at de578e9 and at 9c06a01 alike: it is the reader's WRAPPERS list.
- **P2 (low).** station.json can be written past the guards by `cd scripts && python -m station ratify --yes`, `python -c 'import station; station.ratify(...)'`, `cp … st*.json`, a symlink or directory alias (acts-guard allows), and a forged `UserPromptSubmit` piped to hook-verbs.py in an attended environment. Each judge.json analog is allowed at de578e9 too. judge.md §6 states "a determined shell can still write".
- **K2.** `station.py --selftest` is run by neither doctor.py nor `.github/workflows` (true at de578e9 too).

## 5. Adversarial hunt: what held

- **Spelling and options.** `/usr/bin/make`, `command`, `exec`, `nice -n`, `nohup`, `time`, `env`, `env -i`, `env -S`, `eval`, `xargs`, `sh -c '…'`, subshells, braces, `&&`, `&`, `if`, `for`, and quoting (`m''ake`, `"make"`): all read. `-f`/`--file`/`--fil`/`-fX`/`-sfX` naming another file, and `-C`/`--directory`/`--dir` into an unratified folder: consent. `-e`, `--env`, `-E`, `--eval`, `-I`, `--include-dir`, `-- X=1`, `FOO=1 make`: consent.
- **Environment and files.** MAKEFLAGS, MAKEFILES or GNUMAKEFLAGS in the hook's environment: consent. A GNUmakefile added beside a ratified Makefile: STALE, consent. A symlinked Makefile re-pointed, or its target edited: STALE. A folder outside git: unratified, consent, nothing run. `sudo make`: asks as install. `make --version`, `-v`, a missing folder, an absent `-f`: pass, as before.
- **Time.** `$(shell sleep 20)`, `+sleep 20` and a backgrounded sleep all stop at about 3.1 s with "ran out of the line's 3 s", inside hooks.json's 10 s. 3,000 targets read in 0.3 s.
- **`$(shell)` during the hook's `make -n`.** It runs only once `ratified` is OK: zero make calls on an unratified or STALE file. D1, D4 and D6 are the exceptions, where the file read is not the one ratified.

## 6. Residual risk and coverage gaps

- The ratification protects the Makefile text only where the fingerprint, the hook's folder and the command line agree with what make will really read. D1 to D4 are four places where they do not. Each lets unratified Makefile text run, and D2 and D3 also delete with no ask.
- The station gate is a second door around Q1 (D5).
- Stated limits read and accepted as written by the frame: what a recipe calls is not fingerprinted; a remade include is not followed; make's include search folders are not read.
- **Verification cost.** `make_acts` holds eight early exits in sequence, and `recipe_acts` parses make's output by regular expression. Each new make spelling is another enumerated case (D7, D8, D11), so the case space grows by enumeration, not by rule.

## 7. Version verdict: BREAK (narrow)

Earlier behaviour changed:
- Any agent `make` on a repository with a Makefile now asks as consent until the Regent ratifies it.
- On a ratified Makefile, `make <target>` asks for each hazardous recipe act.
- `station.py gate` without `--runner` now runs Make where mise has no gate task and a ratified Makefile exists. It used to exit 2.
- station.json is a new guarded store.

The consumers are every agent shell in a repository that has a Makefile, and every caller of `station.py gate`. No earlier ask turned into an allow on the rows compared with de578e9.

The version did not move in this diff (T11 is not done). Q10 sets 3.5; the number is the Regent's.

## 8. Not covered

- PowerShell and Windows; BSD make and nmake (the `SKIP make` branch for a non-GNU make was not exercised).
- GNU make 4.4.
- Python other than 3.14.
- A real mise binary (only station.py's stub).
- A live Claude Code session: hooks were emulated on stdin, and the hook-verbs `attended` path was emulated by unsetting the variable.
- `make` under `.ONESHELL` beyond the self-test.
- CRLF or non-UTF-8 Makefiles; includes searched in `/usr/include` or `-I` folders.
- Two sessions ratifying at once.
- hook-journal's "unchanged" claim; the headless route.
- The `CLAUDE_PROJECT_DIR` fallback with a ratified project and a make outside it.
- AC12 on the repository itself: forbidden to me; covered on an export.

## 9. Assumptions

- "Introduced" means a defect in code or norm text this unit added that fails its criteria or norm. "Regression" means an ask at de578e9 that is an allow at 9c06a01, and none was found.
- A rule DV added to the norm in a code commit is not a stated limit the Regent accepted until the Regent ratifies the packet.
- The emulated hook invocation matches Claude Code's: the same JSON fields the self-tests use, run as a process.

## 10. Escalation and verifiability line

**Escalation (QA §12, L5).** D2, D3 and D5 risk losing data. Each deleted a folder in a probe with no ask (D2, D5) or under a grant that did not name it (D3). They go to the Regent with this opinion.

**Expected behaviour, for DV:**
- **D1:** every include make reads as a directive is fingerprinted, tab-led included; fingerprinting one line too many is the safe direction.
- **D2:** a `make` whose line first writes to, or names in a non-reading command, a fingerprinted file asks as consent.
- **D3:** an `export`, `declare -x`, `typeset -x` or `set -a` earlier in the same line asks as a prefix assignment does.
- **D4:** recipes are read only where relative includes resolve against the root the fingerprint used; anywhere else asks as consent.
- **D5:** with Make, `gate` runs only the `gate` target's chain, or `--task` is read as `make <target>` would be.

**Line refused** for the station-make criteria at 9c06a01. Open above low and introduced: D1, D2 (major); D3, D4, D5 (minor). Low and introduced: D6 to D12, K1. Pre-existing: P1, P2, K2.
