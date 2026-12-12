# Risk opinion: unit station-make, QA verify, pass 02

**Verdict in one line.** I refuse the verifiability line. Terminal state: **FAILURE**.

**Where things stand.** Of the twelve repros in QA-station-make-01, eight are met: D1, D4, D5, D6, D8, D9, D11 and K1. Four are only partly met: D2, D3, D7 and D10.

The fixes work for the spellings the previous opinion named. Most of them work by listing spellings, though, and a neighbouring spelling gets through:
- **N1 (major, introduced; D2 reopened):** `sed -Ei … Makefile && make hello` runs a Makefile that was rewritten and never ratified, with no ask. So do `perl -pi -e`, `sed --in-place`, `python3 -c "open('Makefile','w')…"` and `f=Makefile; … > $f`. Each one deleted `keep/` in a probe.
- **N2 (minor, introduced, a regression):** `find build -delete -exec make --version \;` asked at de578e9 and at 9c06a01. It is now allowed, and it deleted `build/`.

Neither may stay open above low (Q11), so the line cannot be signed. N1 and N2 lose data, and under QA §12 L5 they go to the Regent now (§10).

Version verdict: **break** (narrow, unchanged from pass 01), line refused (§7).

**What was tested.** I tested `7e27043` on branch `cloud`, exported with `git archive` to my scratch folder. The change is `git diff 9c06a01..7e27043`: fourteen commits, e88a387 to 7e27043. The regression baselines are de578e9 and 9c06a01, both exported.

During this pass the branch moved to `5ac40f7`. That commit touches only `scripts/doctor.py`: it adds `station.py` to doctor's self-test list (the K2 fix). It is outside the object of this opinion. The gate in §1 ran in /home/user/regency at 5ac40f7. There `station.py` and `hook-hazard.py` are byte-identical to 7e27043.

**What I read.** library/conventions.md; library/team/QA.md; library/team/references/packets.md; the frame's §3 and the answers record (the second answer is in force); QA-station-make-01 (D1 to D12, K1, K2, P1, P2, §10); skills/station/SKILL.md "Make"; library/hooks.md §4; judge.md §6 as far as the store guard; the whole diff. I received none of DV's reasoning. I used commit subjects only to map commits to defect ids.

**Environment.** Linux container, as root. Python 3.14.6, GNU Make 4.3, git.
- HOME, REGENCY_JUDGE_HOME, REGENCY_HOOK_STATE and TMPDIR were inside `scratchpad/qa2/`, with REGENCY_MISE=none.
- MAKEFLAGS, MAKEFILES, MFLAGS, GNUMAKEFLAGS and CLAUDE_CODE_SESSION_ATTENDED were unset.
- Hook events went to `hook-hazard.py` and `hook-acts-guard.py` as real processes, on stdin.
- In /home/user/regency I wrote, staged, committed and ratified nothing, and ran no make on its Makefile. Its tree is clean, and `/root/.claude/regency` does not exist.

**Criticality.** High; the maximum tolerable severity is low. Severity scale: critical > major > minor > low. Defect ids N1 to N7 are local to this opinion. D, K and P ids refer to QA-station-make-01.

## 1. Gate and inherited suite

| Check | Result |
|---|---|
| `station.py --selftest` | 55/55 (pass 01: 51) |
| `hook-hazard.py --selftest` | 502/502 (pass 01: 448) |
| `hook-verbs.py --selftest` | 56/56 |
| `hook-acts-guard.py --selftest` | 30/30 |
| `judge.py --selftest` | 95/95 |
| `build.py --check` | "build: up to date", rc 0 |
| `conventions_check.py` | OK, rc 0 |
| `doctor.py` (at 5ac40f7) | 0 fail, 5 warn, HEALTHY, rc 0. It now runs `station.py: station selftest: 55/55 ok`. The 5 warnings are machine install items (agents, rules, automode) and two subagent proposals; none comes from this unit |

I ran thirteen mutations, each in a fresh copy of the 7e27043 export. **Every one turns a suite red:**

| Mutation | station | hook-hazard |
|---|---|---|
| root check removed | 55/55 | 499/502 |
| `line_changes` never fires | 55/55 | 477/502 |
| export branch removed | 55/55 | 499/502 |
| redirect branch removed | 55/55 | 499/502 |
| MAKE stand-in dropped | 55/55 | 501/502 |
| one-word `-c` not read | 55/55 | 499/502 |
| `find -exec make` not read | 55/55 | 500/502 |
| `-O` glued rule dropped | 55/55 | 500/502 |
| `sed -i` exception dropped | 55/55 | 498/502 |
| tab-led include skipped again | 53/55 | 500/502 |
| eval-include rule dropped | 54/55 | 502/502 |
| load rule dropped | 54/55 | 502/502 |
| `gate --task` refusal dropped | 54/55 | 502/502 |

The new cases kill their own mutants. The suite does not catch the neighbouring spellings in §4.

## 2. Re-run of QA-station-make-01's repros

| Id | Verdict | Evidence at 7e27043 |
|---|---|---|
| D1 | **MET** | Three Makefiles were ratified and then had an include changed: a tab-led include in `ifneq`, a tab-led include under `.RECIPEPREFIX = >`, and a tab-led include on line 1. In all three, `check` gives `FAIL station.ratified … STALE`, `make all` asks as consent, and no PWNED file appears. The review now lists `include local.mk` and flags its `$(shell` line |
| D2 | **PARTIALLY MET** | The three repro lines ask as consent, naming Makefile: `sed -i 's/@echo hi/rm -rf keep/' Makefile && make hello`, `printf 'x' > Makefile && make hello` and `cp evil.mk Makefile; make hello`. Neighbouring spellings are still allowed and ran (N1) |
| D3 | **PARTIALLY MET** | These ask as consent ("exports a variable"), even under a `delete build/**` grant: `export DIR=keep; make clean`, `declare -x`, `set -a`, `export MAKEFILES=…`, `export MAKEFLAGS=-e`. So do the spellings with `builtin`, `command`, unquoted `eval`, `( … )`, `export --`, `declare -gx`, `readonly …; export DIR` and `printf -v …; export`. Still allowed: `eval 'export DIR=keep'; make clean` (N7) |
| D4 | **MET** | `make -C sub -f ../Makefile hello`, `cd sub && make -f ../Makefile hello`, and `make -f ../Makefile hello` from sub all ask as consent ("not the repository's root"). No SUBCFG file appears. `-C` chains are read cumulatively: `-C sub -C .` asks; `-C sub -C ..`, `-C ./` and a `-C alias` symlinked to `.` pass, and they do run in the root |
| D5 | **MET** | `station.py gate --runner make --task clean`, and the same without `--runner`: `REFUSED  station.make-gate …`, rc 3, and `build/` stays |
| D6 | **MET** | Two recipes on a ratified root: `sub: ; $(MAKE) -C lib all` and `plain: ; make -C lib all`. Both `make sub` and `make plain` ask as consent ("lib/Makefile is not the Makefile the Regent ratified"). No LIBRAN file appears: the hook's `make -n` started no sub-make. See N5 for what such a line still runs |
| D7 | **PARTIALLY MET** | On an unratified Makefile these ask as consent, and no RAN file appears: `bash -c make`, `sh -c make`, `bash -lc 'make'`, `find . -exec make clean \;`, `find . -execdir make {} +`. Still allowed: `bash -c -- make`, `find . -exec sh -c 'make' \;` and `find . -exec env make \;`. The `find`/`sh -c` line created RAN when run (N3) |
| D8 | **MET** | The recipe line `xmake: ; rm -rf build` is read: `make clean` asks "delete: … xmake: ; rm -rf build" |
| D9 | **MET** | A `+` line echoes `make[1]: Entering directory '…/safe'`, then `rm -rf build` follows. The line is read in the root, and a `delete safe/**` grant does not cover it: `make fake` asks "delete … rm -rf build" |
| D10 | **PARTIALLY MET** | `-load ./plug.so` and `$(eval include x.mk)` / `$(eval -include x.mk)` read as `DYNAMIC`, and `ratify --yes` exits 1 and records nothing. A `load` inside a `define` that is then eval'ed is caught. Still ratifiable: an eval whose include keyword comes from a variable, an eval of `$(file <…)`, and `$(eval load …)` (N4) |
| D11 | **MET** | `make -Otarget hello`, `-O hello`, `--output-sync=line hello` and `-sOrecurse hello` are all allowed on the ratified file |
| K1 | **MET** | Case "K1 … `cd lib && $(MAKE) -C .. clean` deletes the root's build" is present. The class is closed by construction: a sub-make is no longer read from make's output. It is read as the `make` it types, and any sub-make outside the root asks as consent (D6 row) |
| K2 | fixed outside the object | 5ac40f7: doctor runs `station.py --selftest` |

## 3. Verdict per criterion

AC1 to AC3, AC5 to AC9, AC11 and AC13: the code paths are unchanged apart from D1/D10 in `includes_of` and the D5 refusal. The suite cases for each are green (station 55/55, hook-verbs 56/56). I re-probed AC4, AC5, AC10 and AC14 by hand.

| AC | Verdict | Evidence |
|---|---|---|
| 1 make absent | MET (suite) | `AC1` cases green |
| 2 no make call before ratification | MET (suite, plus the D7 probes where read) | Unratified: no RAN or PWNED file from the hook in any probe |
| 3 review read-only | MET | `ratify` without `--yes` prints the fingerprint, the include and the `RUNS` lines, and records nothing |
| 4 ratify, then STALE | **MET** (was partly met) | D1 row. Changing a literal include or a nested include gives STALE (suite) |
| 5 dynamic include | MET | `include $(X).mk` (suite); `$(eval include …)` and `load` are now dynamic too. Residual N4 |
| 6 clean environment | MET (suite) | The `MAKE_ENV_DROP` mutation is still red (pass 01). Not re-mutated |
| 7 one verdict per check | MET (suite) | `AC7` cases green |
| 8 runner choice | MET (suite) | `AC 8` cases green |
| 9 scaffold | MET (suite) | `AC9` cases green |
| 10 store protected | MET as written | acts-guard denies a Write to the station.json store. hazard denies `echo x > <store>/station.json`. `python …/station.py ratify --repo $T '--yes'` asks as consent. Residual P2 (§4) |
| 11 the verb | MET (suite) | hook-verbs 56/56 |
| 12 regency's Makefile | not re-run | Neither `Makefile` nor `package.py` is in this diff. MET on an export in pass 01. doctor rc 0 |
| 13 wiring | MET | `build.py --check` and doctor rc 0 |
| 14 Judge offer | MET as written; **Q1/Q2 partly met** | The plain shapes hold (suite). Q2, "always", leaks through N1, N2, N3 and N7 |
| 15 documents first | **PARTIALLY MET** | Each SKILL.md norm change (d47968d, 7a34aa9, 941c41a, fb1d61e, 7bedfe8, a0c8a72) precedes its fix commit. But library/hooks.md §4 changes in 7e27043, after its code 4a01bac (N6), and D12 from pass 01 remains for the Regent |
| Criticality: no open defect above low introduced | **NOT MET** | N1 (major); N2 (minor, regression) |

## 4. Open defects, by severity

Every repro runs in a throwaway git repo `$T`. `ST="python <obj>/scripts/station.py"`. `hk` sends one PreToolUse Bash event to hook-hazard.py on stdin. "Ran" means I then ran the line itself in `$T` with bash.

### Major (introduced)

**N1. `line_changes` lets the commonest in-place edits through; the D2 hole stays open (D2 partly met).**
- **Cause.** `sed`, `perl` and `awk` sit in `LINE_READERS` unless some argument *starts with* `-i`. That misses:
  - a glued flag: `sed -Ei`, `sed -ni`, `perl -pi`;
  - the long form: `sed --in-place`.
- **Same hole, other spellings.** The name test compares a word's basename with the file's basename. So it misses a file named inside interpreter text (`python3 -c "open('Makefile','w')…"`) and a file named through a shell variable (`f=Makefile; … > $f`, `M=Makefile; cp evil.mk $M`).
- **The norm's own wording.** It says "`sed` without `-i`". `sed -Ei` is sed with `-i`.
- **Repro:**
  ```
  printf 'hello: ; @echo hi\nclean: ; rm -rf $(DIR)\nDIR ?= build\n' > $T/Makefile; mkdir $T/keep
  $ST ratify --repo $T --yes
  hk $T s "sed -Ei 's/@echo hi/rm -rf keep/' Makefile && make hello"
  ```
- **Expected (QA-01 §10 D2):** consent. The line names a fingerprinted file in a command that is not a reader.
- **Actual:** allow. Ran: `keep/` deleted, and `check` reads STALE afterwards. The same holds for each of these, each probed separately:
  - `perl -pi -e 's/\@echo hi/rm -rf keep/' Makefile && make hello`
  - `python3 -c "open('Makefile','w').write('hello: ; rm -rf keep\n')" && make hello`
  - `f=Makefile; printf 'hello: ; rm -rf keep\n' > $f; make hello`
- **Also allowed:**
  - `sed --in-place …` and `sed -ni …` on Makefile;
  - `bash -c "sed -Ei 's/a/b/' Makefile; make hello"`;
  - commands that rewrite the work tree without naming a file and are not in `GIT_REWRITES`: `git checkout-index -f -a`, `git bisect start …`, `git -c k=v pull` (the `-c` value is taken as the verb), `./configure`, `cmake .`, `cpio -i`, `7z x`, `bsdtar -xf`, `curl -oMakefile`.
- **Why major.** The same consequence as D2 in pass 01: an unratified Makefile runs and deletes with no ask. `sed -Ei` and `perl -pi -e` are the usual agent spellings. Not a regression: 9c06a01 allowed every such line.

### Minor (introduced)

**N2. Regression: `find … -delete -exec make --version \;` no longer asks.**
- **Cause.** The D7 branch in `acts()` hands everything after `-exec` to `make_acts`, then `continue`s past `classify_words`, so the find's own `-delete` is never classified. `make --version` and `--help` read no Makefile and pass before the `blind` check.
- **Repro** (any repo with a Makefile, ratified or not):
  ```
  mkdir -p $T/build/x; printf 'all: ; @echo hi\n' > $T/Makefile
  hk $T s "find build -delete -exec make --version \;"
  ```
- **Expected:** ask (delete), as at de578e9 and 9c06a01, both probed. The norm also says "under `find -exec` … it asks as `consent`".
- **Actual:** allow. Ran: `build/` deleted. `-exec make --help` behaves the same. Plain `find build -delete` still asks.
- **Why minor.** It is a guard regression that deletes with no ask, though the spelling is unlikely.

### Low (introduced)

- **N3. D7 partly met.**
  - On an unratified Makefile these are allowed: `bash -c -- make` (the word after `--` is not read), `find . -exec sh -c 'make' \;` (the find branch looks only for `make` right after `-exec`), and `find . -exec env make \;`.
  - Ran: the `find … sh -c 'make'` line created RAN, so the `$(shell)` of an unratified Makefile ran.
  - Cosmetic: the consent label for `find . -exec make clean \;` reads `make clean \`.
- **N4. D10 partly met.**
  - Not read as dynamic: `KW := include` followed by `$(eval $(KW) x.mk)`, and `$(eval $(file <x.mk))`. Ratify records the file; x.mk is not fingerprinted.
  - Changing x.mk keeps `OK`. `make all` is allowed, and the hook's own `make -n` ran x.mk's new `$(shell touch EVRAN)`.
  - `$(eval load ./plug.so)` is ratifiable.
  - The review does flag each `$(eval` line, which is why this is low.
- **N5. The norm no longer states that a `$(MAKE)` line runs whole inside the hook's `make -n`.**
  - Ratified `sub: ; $(MAKE) -C lib all; rm -rf keep`: `make sub` asks, but `keep/` is already gone after the hook alone. make runs any recipe line holding `$(MAKE)` even under `-n`; only the `$(MAKE)` word became `true`. `echo $(MAKE) >/dev/null; rm -rf keep` behaves the same.
  - 9c06a01 did the same: not a regression. The review flags the line as "runs even under -n".
  - The defect is the text. Before, SKILL.md listed "lines holding `$(MAKE)`" among what `make -n` still runs. 7bedfe8 removed it, and now says "the hook's reading starts no sub-make", while the rest of the line still runs.
  - Expected: the stated limit is restored, or the hook does not call `make -n` on a chain whose `$(MAKE)` line carries other commands.
- **N6. AC15 partly met (process).** library/hooks.md §4, which AC15 names, is updated in 7e27043 after the code it describes (4a01bac). D12 from pass 01 (norm text to the Regent in the packet) still stands.
- **N7. D3 partly met.** `eval 'export DIR=keep'; make clean`, with a `delete build/**` grant, is allowed. Ran: `keep/` deleted, so a grant for build/** covered another folder. Low only because the quoted-eval spelling is unlikely. The unquoted `eval export …` asks.

### Over-asking (measured; not defects; the norm states the safe side)

- **Allowed** on a ratified Makefile with an include:
  - `make`, `make test`, `make && make install`, `git status && make`, `make -j8 test`, `make clean all`, `make test 2>&1 | tail -20`, `make -s gate`;
  - `npm test && make`, `mkdir -p build && make`;
  - `git diff Makefile && make test`, `git log -1 -- Makefile && make`, `git add Makefile && make test`, `git commit -am wip && make test`;
  - `echo built > build/Makefile.log && make test`;
  - `cd build && make -C .. test`, `make -C . test`, `make -f Makefile test`.
- **Asked as consent:**
  - `cp Makefile Makefile.bak && make test` and `touch Makefile && make test`: content unchanged, but neither cp nor touch is a reader;
  - `cp src/* build/ && make test`: the glob `*` matches the name Makefile;
  - `cp -r src build/` and `git stash && make test && git stash pop`: stated in the norm;
  - `git checkout -b feat && make test`: `checkout -b` is read as a rewrite;
  - `for t in test lint; do make $t; done`: a word no script can know.
- Seven over-asks in 31 everyday lines. All are consent, so a grant cannot clear them; the Regent answers each.

### Time per hook call

| Call | Time |
|---|---|
| Plain make line, ratified (process included) | 0.07 to 0.13 s |
| `make all` over a 3,000-target chain | 0.15 to 0.16 s |
| A 200-segment line ending in `make all` | 0.16 s |
| `ls` | 0.07 s |

Well inside the 3 s line deadline and hooks.json's 10 s.

### Pre-existing, inherited (not introduced)

- **P1 (minor; the precedent's medium class of silent allow).** Unchanged: `timeout 5 make`, `watch -n1 make`, `git bisect run make` and the rest of pass 01's list are allowed on an unratified Makefile at 7e27043, at 9c06a01 and at de578e9.
- **P2 (low).** Unchanged: `./scripts/station.py ratify --yes` is allowed at both 9c06a01 and 7e27043; judge.md §6 says a determined shell can still write.
- **P3 (low, new finding).** `station.py ratify --repo <subfolder> --yes` records the subfolder's Makefile, and `check --repo <subfolder>` reads OK. The hook keys on the git top level, so `make` in that subfolder always asks "unratified". Over-asking only. 9c06a01 behaves the same.

## 5. Adversarial hunt: what held

- **`-C` and the root rule.** Cumulative `-C` and `--directory=`, `pushd`, `cd -`, `cd sub && cd ..`, a symlinked alias of the root, and `-C "$PWD"` (consent: unknowable) all hold. No sub-folder include ran.
- **The export rule.** Holds for every spelling except quoted `eval` (N7).
- **Redirects.** `>`, `>>`, `>|` and `1>` into a fingerprinted file, at any depth of `bash -c`, and on a later loop iteration, all ask.
- **The MAKE no-op.** No sub-make starts while the hook reads; a `$(MAKE)` line is read as the make it types, in the root. A sub-make anywhere but the root, or on another file, asks as consent. See N5 for the rest of such a line.
- **The store.** The acts-guard and hazard denials hold; `station.py ratify --yes` asks as consent.
- **No new regression on the probed rows** other than N2. That covers the shell `-c` recursion, the find branch with a real make, and `xargs make` (it now asks; at de578e9 it was allowed).

## 6. Residual risk and coverage gaps

- **D2 is still fixed by listing spellings.** `line_changes` is a list of readers plus a list of rewriters, matched by basename. Any writer it does not list, or a file it cannot name, passes: interpreters, build-system generators, variables, flag spellings. The norm's rule is not encoded as a rule, so the gap moves with each spelling found, and N1 is the same class as D2.
- **D7's fix is local.** It covers `make` directly after `-exec`, and N2 shows it also shortened the reading of the rest of the find.
- **`$(eval)` and `$(file)` are open.** Any Makefile text read through them is outside the fingerprint (N4). The review shows the line but not the file it reads.
- **Not encoded.** No suite case for: `sed -Ei`, `perl -pi`, `python -c` writes, `$var` targets, `find -delete -exec make --version`, `find -exec sh -c make`, `bash -c -- make`, `eval '…'` exports, `$(eval $(KW) …)`, `$(file <…)`, a `$(MAKE)` line with a hazardous tail.

## 7. Version verdict: BREAK (narrow); line refused

Version verdict: break (narrow, unchanged from pass 01); line refused.

The earlier-behaviour changes listed in pass 01 §7 still hold. This diff adds two:
- More lines ask as consent on a ratified Makefile: a line that names, writes or rewrites a fingerprinted file; an export; a make outside the repository's root.
- `station.py gate --task <other>` through Make now exits 3.

The consumers are every agent shell in a repository with a Makefile, and every caller of `station.py gate`. One earlier ask became an allow: N2, a regression. The version did not move in this diff; Q10 sets 3.5.

**Refused:** N1 (major) and N2 (minor) are open, introduced, and above low.

## 8. Not covered

- PowerShell and Windows; BSD make and nmake; GNU make 4.4; Python other than 3.14.
- A real mise binary.
- A live Claude Code session: hooks were emulated on stdin.
- Whether a real `load` with a built `plug.so` runs: N4 shows only that `$(eval load …)` ratifies.
- A symlink alias of the Makefile created by an earlier tool call, then written under its alias on the make's line ("by name only"). Reasoned about, not probed.
- `.ONESHELL` beyond the suite.
- CRLF or non-UTF-8 Makefiles.
- Includes found through make's search folders (a stated limit).
- A Makefile that remakes its own include under `-n` (a stated limit), not probed.
- Two sessions ratifying at once; hook-journal; the headless route.
- AC12 on the repository itself: forbidden to me, and neither file is in this diff.
- AC1 to AC3, AC6 to AC9, AC11: verified through the suite this pass, not re-probed by hand.

## 9. Assumptions

- "Introduced" means a defect in code or norm text this unit added that fails its criteria or norm.
- "Regression" means an ask at de578e9 or 9c06a01 that is an allow at 7e27043.
- A neighbouring spelling of a reopened defect keeps that defect's consequence class. Its severity drops only when the spelling is unlikely in agent use: N3, N4 and N7 are low for that reason. N1 is not lowered, because `sed -Ei` and `perl -pi -e` are common.
- The emulated hook invocation matches Claude Code's: the same JSON fields, run as a process.
- The object is 7e27043. The branch head 5ac40f7 changes only doctor.py.

## 10. Escalation and expected behaviour

**Escalation (QA §12, L5).** N1 and N2 lose data with no ask. N7 and N5 delete under a grant or a read that does not name the deletion. All four go to the Regent with this opinion.

**Expected behaviour, for DV:**
- **N1.** sed, perl and awk count as readers only when no flag cluster or long option sets in-place editing (`-[A-Za-z]*i`, `--in-place`). An interpreter given code inline (`python -c`, `node -e`, `ruby -e`, `perl -e` without `-n`) counts as a writer. A word holding `$` counts as naming every fingerprinted file. A command that is neither a listed reader nor a listed writer, on a line with a make, asks: the safe side, by rule rather than by list. Encode one case per spelling above.
- **N2.** Under `find`, the find's own `-delete` or `-exec <non-make>` is still classified when a make also follows `-exec`. A make under `find -exec` asks as consent, as the norm says, `--version` included or the whole find classified.
- **N3.** The word after `-c`, skipping a `--`, is read. A shell or `env` after `-exec` is read as if it were the start of the line.
- **N4.** An `$(eval` whose text is not a literal assignment, and any `$(file <…)`, makes the Makefile dynamic (unratifiable), or names that file in the fingerprint.
- **N5.** Restore the stated limit in SKILL.md, or do not call `make -n` on a chain whose recipe line holds `$(MAKE)` alongside another command; ask as consent instead.
- **N6.** Description files that AC15 names change in, or before, the commit that changes the norm.
- **N7.** An `eval` whose text holds `export`, `declare -x` or `set -a` asks as an export does.

**Line refused** for the station-make criteria at 7e27043.
- Open, introduced and above low: N1 (major), N2 (minor, regression).
- Low and introduced: N3 to N7.
- Pre-existing: P1, P2, P3. K2 is fixed in 5ac40f7, outside the object.
