# Risk opinion: unit station-make, QA verify, pass 03

**Verdict in one line.** I sign the line with residual risk. Terminal state: **SUCCESS (with residual risk)**.

**Where things stand.** Every repro in QA-station-make-01 (D1 to D11, K1) and QA-station-make-02 (N1 to N7) is met at 9f7278a. The pass-02 neighbouring spellings also ask now: 31 of 31 lines, each probed. The DV replaced the list of writers with a rule: beside a make, every other command must be a known reader, a writer of only the files it names, a make or a `cd`.

The rule holds for every command it does not trust. The leaks sit inside what it trusts, or outside the set of files it protects:
- readers on the allowlist that run a program (sed's `e` and `w` in spellings the check misses, a sed or awk script given by a variable, git's reading verbs, `rg --hostname-bin`);
- files make would read but nobody fingerprinted (`GNUmakefile`, `makefile`);
- names read only as text (`Make\file`, a backup suffix, a symlink alias);
- `PATH` set on the line;
- two `$(MAKE)`-line shapes that still run whole inside the hook (`.ONESHELL`, a quoted substitution);
- two ways a Makefile reads text no fingerprint holds (`$(call eval,…)`, `V != cat FILE`).

Each one deleted `keep/` in a probe. Under QA-02 §9's rule each is **low**, because its spelling or setup is unlikely in agent use. The unit introduced all of them. One is a narrow regression against 7e27043: three `git -c …` lines that asked there now pass (W3).

No open defect introduced by the unit is above low, so Q11 holds. Version verdict: **break** (narrow, as in passes 01 and 02). Line: **signed with residual risk**. W1 to W8 lose data, so under QA §12 L5 they go to the Regent with this opinion (§10).

**What was tested.** I tested `9f7278a` on branch `cloud`, exported with `git archive` to my scratch folder. The change is `git diff 7e27043..9f7278a`:
- 5ac40f7 is the doctor-only K2 fix;
- 2e14744 records QA-02;
- the other twelve commits are attempt 3, six docs-then-fix pairs (N2, N1, N3, N7, N4, N5) and 9f7278a (tests).

The regression baselines are de578e9, 9c06a01 and 7e27043, each exported. The gate in §1 ran in /home/user/regency at 9f7278a, read-only. Its tree stayed clean.

**What I read.**
- library/conventions.md, library/team/QA.md and library/team/references/packets.md.
- The frame's §3 and the answers record (the second answer is in force).
- QA-station-make-01 and QA-station-make-02: their defects and §10.
- skills/station/SKILL.md "Make", library/hooks.md §2 to §4, and the whole diff.

I received none of DV's reasoning. I used commit subjects only to map commits to defect ids.

**Environment.** Linux container, as root. Python 3.14.6, GNU Make 4.3, git 2.43.0, ripgrep 14.1.0, mawk (no gawk).
- HOME, REGENCY_JUDGE_HOME, REGENCY_HOOK_STATE and TMPDIR were inside `scratchpad/qa3/`, with REGENCY_MISE=none.
- MAKEFLAGS, MAKEFILES, MFLAGS, GNUMAKEFLAGS and CLAUDE_CODE_SESSION_ATTENDED were unset.
- Hook events went to `hook-hazard.py` as real processes, on stdin.
- In /home/user/regency I wrote, staged, committed and ratified nothing, and ran no make on its Makefile.

**Criticality.** High; the maximum tolerable severity is low. Severity scale: critical > major > minor > low. Defect ids W1 to W9 are local to this opinion. D, K and P ids refer to QA-station-make-01; N ids refer to QA-station-make-02.

## 1. Gate and inherited suite

| Check | Result |
|---|---|
| `station.py --selftest` | 68/68 (pass 02: 55) |
| `hook-hazard.py --selftest` | 599/599 (pass 02: 502) |
| `hook-verbs.py --selftest` | 56/56 |
| `hook-acts-guard.py --selftest` | 30/30 |
| `judge.py --selftest` | 95/95 |
| `build.py --check` | "build: up to date", rc 0 |
| `conventions_check.py` | rc 0 |
| `doctor.py` (repository, 9f7278a) | 0 fail, 5 warn, HEALTHY, rc 0. It runs `station.py: station selftest: 68/68 ok`. The 5 warnings are machine install items (agents, rules, automode) and two subagent proposals; none comes from this unit |

I ran 22 mutations of the rules added since 7e27043, each in a fresh copy of the export. **19 turn a suite red.** Three survive:

| Mutation | station | hook-hazard |
|---|---|---|
| sed: every option read as a reader's (`-i` passes) | 68/68 | 589/599 |
| sed: `w`, `W`, `e` in the script not read | 68/68 | 597/599 |
| **sed: a script naming a fingerprinted file passes** | 68/68 | **599/599 (survives)** |
| awk: `system`, `>`, `\|` not read | 68/68 | 597/599 |
| git: the global `-c` value read as the verb | 68/68 | 596/599 |
| git: `--output` allowed | 68/68 | 598/599 |
| find: `-fprint` not a write | 68/68 | 598/599 |
| an unknown command passes (the rule falls back to a list) | 68/68 | 551/599 |
| a writer with a `$` word passes | 68/68 | 596/599 |
| a redirect into a `$` word passes | 68/68 | 598/599 |
| a writer naming an include's folder passes | 68/68 | 598/599 |
| an eval's text not read as a line | 68/68 | 594/599 |
| `shell_text` does not skip `--` | 68/68 | 599/599 (survives, equivalent: `shell_texts` still reads the text) |
| find -exec make: no consent | 68/68 | 588/599 |
| `runs_make`: a shell's text not read | 68/68 | 597/599 |
| N5: the `$(MAKE)`-line check never runs | 68/68 | 595/599 |
| N5: a redirect beside `$(MAKE)` passes | 68/68 | 598/599 |
| `rg --pre` passes | 68/68 | 598/599 |
| **`cp -r` read as a named writer** | 68/68 | **599/599 (survives)** |
| N4: the `$(file <` rule dropped | 66/68 | 599/599 |
| N4: every eval read as a literal assignment | 67/68 | 599/599 |
| N4: `$(shell …)` in an eval value not allowed | 67/68 | 599/599 |

Two of the three survivors are test gaps (W9). The third is an equivalent mutant.

## 2. Re-run of the previous repros

| Id | Verdict | Evidence at 9f7278a |
|---|---|---|
| D1 | MET | Three tab-led include variants (in `ifneq`, under `.RECIPEPREFIX = >`, on line 1): `FAIL station.ratified … STALE`, `make all` asks as consent, no PWNED file |
| D2 | MET for its repros | The three QA-01 lines ask as consent, naming Makefile. Neighbours outside the rule: W1, W2, W3, W5 |
| D3 | MET | `export`, `declare -x`, `set -a`, `export MAKEFILES=…` and `export MAKEFLAGS=-e` ask as consent ("exports a variable") |
| D4 | MET | `make -C sub -f ../Makefile`, `cd sub && make -f ../Makefile` and `-f ../Makefile` from sub ask as consent ("not the repository's root"). No SUBCFG file appears |
| D5 | MET | `gate --runner make --task clean`, with and without `--runner`: `REFUSED station.make-gate`, rc 3, and `build/` stays |
| D6 | MET | `make sub` (`$(MAKE) -C lib`) and `make plain` ask as consent: lib/Makefile is not the ratified one. No LIBRAN file appears |
| D7 | MET | Unratified: `bash -c make`, `sh -c make`, `bash -lc 'make'`, `find . -exec make clean \;` and `-execdir make {} +` ask as consent. No RAN file appears |
| D8 | MET | `make clean` asks "delete: … xmake: ; rm -rf build" |
| D9 | MET | Under a `delete safe/**` grant, `make fake` asks "delete … rm -rf build" |
| D10 | MET | `-load ./plug.so` and `$(eval include x.mk)` read as DYNAMIC; `ratify --yes` exits 1 |
| D11 | MET | `make -Otarget`, `-O`, `--output-sync=line`, `-sOrecurse` and `-O line`: allowed |
| K1 | MET | The case "K1 a sub-make's lines resolve in the sub-make's folder …" is present and green |
| N1 | MET for its repros | All five pass-02 repros and the 26 "also allowed" lines ask as consent: `sed -Ei`, `sed -E -i`, `--in-place`, `-ni`, `perl -pi -e`, `perl -i -pe`, `python3 -c`, `M=Makefile; cp … $M`, `f=Makefile; … > $f`, `git checkout-index`, `git bisect start`, `git -c k=v pull`, `./configure`, `cmake .`, `curl -oMakefile` and the rest (31/31). Neighbours: W2 to W6 |
| N2 | MET | `find build -delete -exec make --version \;` and `--help` ask "delete: find -delete" without a grant. Under a `delete build/**` grant they ask as consent ("make --version under find -exec"). All four pass-02 regression rows ask |
| N3 | MET | Unratified: `bash -c -- make`, `find . -exec sh -c 'make' \;`, `-exec env make`, `-exec env -i make`, `-exec nice make`, `-exec /usr/bin/env make`, `-exec command make`, `-exec sh -c -- make`, `-exec sh -ec make`, `bash -e -c make`, `bash -o pipefail -c make` and `bash --norc -c make` all ask as consent. No RAN file appears. The label reads `make clean under find -exec`, with no backslash |
| N4 | MET for its repros | `$(eval $(KW) x.mk)`, `$(eval $(file <x.mk))`, `$(eval load ./plug.so)` and a `define` holding `load` read as DYNAMIC; `ratify --yes` records nothing. Neighbours: W8 |
| N5 | MET | Ratified `sub: ; $(MAKE) -C lib all; rm -rf keep` and `foo: ; echo $(MAKE) >/dev/null; rm -rf keep`: `make sub` and `make foo` ask as consent, naming Makefile:1, and `keep/` stands. The limit is stated again in SKILL.md. Neighbours: W7 |
| N6 | MET | Each fix commit follows its own docs commit (c2c2de0→d0b8fc4, 3a58590→088fc6c, 7a4db4f→1c808eb, d3779cb→9d0aed3, 3caf4f4→c65987f, 3ae6500→6eeca73). library/hooks.md changes only in the docs commits |
| N7 | MET | Under a `delete build/**` grant these all ask as consent: `eval 'export DIR=keep'`, `eval "export …"`, `eval -- '…'`, `builtin eval`, `command eval`, a nested eval and `bash -c "eval '…'; make clean"`. `eval "$(…)"` and `eval $x` also ask |

## 3. Verdict per criterion

AC1 to AC3, AC6 to AC9, AC11 and AC13: the code paths are unchanged apart from `includes_of` (N4). The suite cases for each are green. I re-probed AC4, AC5, AC10 and AC14 by hand.

| AC | Verdict | Evidence |
|---|---|---|
| 1 make absent | MET (suite) | `AC1` cases green |
| 2 no make call before ratification | MET (suite, plus the D7 and N3 probes) | No RAN or PWNED file from the hook in any unratified probe |
| 3 review read-only | MET | `ratify` without `--yes` prints the fingerprint and the RUNS and DYNAMIC lines, and records nothing |
| 4 ratify, then STALE | MET | D1 row; suite |
| 5 dynamic include | MET as written | N4 row. Residual W8: `$(call eval,include x.mk)` ratifies with nothing flagged |
| 6 clean environment | MET (suite) | Not re-mutated this pass |
| 7 one verdict per check | MET (suite) | |
| 8 runner choice | MET (suite) | |
| 9 scaffold | MET (suite) | |
| 10 store protected | MET as written | `echo x > …/station.json` is denied. `python …/station.py ratify --repo $T --yes` asks as consent. Residual P2: `cd …/scripts && ./station.py ratify --yes` is allowed |
| 11 the verb | MET (suite) | hook-verbs 56/56 |
| 12 regency's Makefile | not re-run | Neither `Makefile` nor `package.py` is in this diff. doctor rc 0 |
| 13 wiring | MET | `build.py --check` and doctor rc 0 |
| 14 Judge offer | MET for Q1; **Q2 partly met** | Q1: `make clean` asks "delete … rm -rf build"; a `delete build/**` grant lets it run; `rm -rf build && make clean` passes under that grant; `rm -rf keep && make clean` asks. Q2, "always": an unratified Makefile still runs with no ask through W1 to W6 (low) and P1 (pre-existing) |
| 15 documents first | MET for this diff | N6 row. D12 (the norm text goes to the Regent in the packet) still stands as process |
| Criticality: no open defect introduced above low | **MET** | W1 to W9 are low |

## 4. Open defects, by severity

Every repro runs in a throwaway git repo `$T`. In the repos built by `probe.py`:
- a ratified `Makefile` holds `include config.mk`, `-include local.mk` (absent) and `hello: ; @echo hi`;
- `evil.mk` holds `X := $(shell touch PWNED)` and `hello: ; rm -rf keep`;
- `fix.sh` holds `cp evil.mk Makefile`.

`hk` sends one PreToolUse Bash event to hook-hazard.py. "Ran" means I then ran the line itself in `$T` with bash. "Deleted" means `keep/` was gone afterwards and PWNED existed.

### Low (introduced)

**W1. A file make would read in preference to the ratified one, written on the make's line, passes.**
- **Cause.** `line_changes` protects only fingerprinted files. GNU make reads `GNUmakefile`, then `makefile`, then `Makefile`. SKILL.md's own Detection paragraph names that order.
- **Repro:** `cp evil.mk GNUmakefile && make hello`.
- **Expected:** consent; the Makefile make will read is not the ratified one (Q2).
- **Actual:** allow. Ran: deleted.
- **The same:** `cp evil.mk makefile`, `mv evil.mk makefile`, `ln -s evil.mk GNUmakefile` and `cat evil.mk > makefile`, each followed by `&& make hello`; also a newline in place of `&&`.
- **What holds.** An absent `-include local.mk` written on the line asks.
- **History.** Allowed at 9c06a01 and 7e27043: not a regression.
- **Why low.** Writing a second Makefile name beside `Makefile` is unlikely in agent use.

**W2. sed and awk read as readers while they run or write.**
- **Cause.** Three gaps:
  - `SED_RUNS` looks for `w`, `W` or `e` only after `;{}/|,#!`, a digit or a space. That misses the `:` and `_` delimiters and the `$` address.
  - `sed_reads` and `awk_reads` check for `$` only in file operands. A variable in the script or program position passes, and an option given by a variable is read as the script.
  - The norm says "a `sed` or `awk` option or file holding `$` asks" and "a script that … writes or runs nothing (`w`, `W`, `e`)".
- **Repro:** `echo x | sed 's:x:sh fix.sh:e' && make hello`.
- **Expected:** consent.
- **Actual:** allow. Ran: deleted.
- **The same, each ran and deleted:**
  - `sed 's_x_sh fix.sh_e'`, `sed '$e sh fix.sh' config.mk`;
  - `sed -n 's:e:e:w GNUmakefile' evil.mk`, `sed -n 's_e_e_w makefile' evil.mk`;
  - `O=-i; sed $O 's/@echo hi/rm -rf keep/' Makefile`;
  - `S='1e sh fix.sh'; sed "$S" config.mk`, `S='s/e/e/w Makefile'; sed -n "$S" evil.mk`;
  - `P='BEGIN{system("sh fix.sh")}'; awk "$P"`, the same with `mawk`, and `A=-f; awk $A fix.awk`.
- **History.** All allowed at 9c06a01 and 7e27043.
- **Why low.** The `e` and `w` flags and scripts held in variables are unlikely in agent use.

**W3. git's reading verbs run programs.**
- **Cause.** `git_reads` trusts `status`, `diff`, `log`, `show`, `add`, `commit` and `grep`, skipping global options. Each of these runs a configured or named program.
- **Repro:** `git -c core.fsmonitor='sh fix.sh' status && make hello`.
- **Expected:** consent.
- **Actual:** allow. Ran: deleted.
- **The same, each ran and deleted:**
  - `git grep -O'sh fix.sh' A`, `git grep --open-files-in-pager='sh fix.sh' A`;
  - `git -c diff.external='sh fix.sh' diff -- config.mk`, `git -c diff.x.textconv='sh fix.sh; cat' diff config.mk` (with `.gitattributes`);
  - `git -c filter.f.clean='sh fix.sh' add config.mk` (with `.gitattributes`);
  - `git log --ext-diff -p -1` (with `diff.external` in .git/config);
  - `git -c core.hooksPath=h commit …`, and plain `git commit --allow-empty -qm x` with `.git/hooks/pre-commit` present.
- **Regression (narrow).** The `diff.external`, `textconv` and `filter` lines above asked at 7e27043. They asked only by accident: 7e27043 took the `-c` value as the verb and then saw `config.mk` named. They were allowed at 9c06a01 and de578e9.
- **Why low.**
  - The `-c`, `-O` and `--ext-diff` spellings are unlikely.
  - `git commit && make` is common, but it needs a commit hook that rewrites a fingerprinted file. Planting that hook is an earlier act, like the stated limit on variables exported in an earlier command. A formatting hook that fails the commit stops the `&&` chain.

**W4. `rg --hostname-bin` runs a command.**
- **Repro** (with `fix2.sh` executable): `rg --hostname-bin=./fix2.sh --hyperlink-format=default --color=always A config.mk && make hello`.
- **Expected:** consent; the norm trusts only "`rg` without `--pre`".
- **Actual:** allow. Ran: deleted. The space-separated form behaves the same.
- **History.** Allowed at 9c06a01 and 7e27043.
- **Why low.** An unlikely spelling.

**W5. Names are read as text only.**
- **Repros, each allowed; each ran and deleted:**
  - `cp evil.mk Make\file && make hello`, and `cat evil.mk > Make\file && …`: the tokenizer keeps the backslash, and fnmatch does not unescape it;
  - `cp -b -S file other.mk Make && make hello`, and `mv --backup=simple --suffix=file …`: the backup is named `Makefile`;
  - with `notes.txt -> Makefile` made earlier, `cat evil.mk > notes.txt && make hello` and `cp evil.mk notes.txt && …`.
- **Expected:** consent, or a stated limit.
- **The text.** The "by name only" limit is written in hook-hazard's docstring. It is not among SKILL.md's stated limits, and pass 02 §8 left the alias case unprobed.
- **History.** Allowed at 9c06a01 and 7e27043.
- **Why low.** Unlikely spellings; the alias case needs an earlier act.

**W6. `PATH` set on the make's line, without `export`, is not read.**
- **Repro** (with `sub/make` an executable that removes `keep`): `PATH=$PWD/sub:$PATH; make hello`.
- **Expected:** consent, as "a make that is not the GNU make on PATH" asks. PATH is already exported, so the assignment reaches make and every recipe.
- **Actual:** allow. Ran: `sub/make` deleted `keep/`.
- **The same:** `declare PATH=…; make hello`. `printf -v PATH …` is allowed too.
- **History.** Allowed at 9c06a01 and 7e27043.
- **Why low.** The `export` spelling asks, and it is the common one. This one needs a planted `make`.

**W7. Two `$(MAKE)`-line shapes still run whole inside the hook's `make -n` (N5's neighbours).**
- **(a) `.ONESHELL`.** Ratified `.ONESHELL:` with `sub:` whose recipe is `\t$(MAKE) -C lib all` then `\trm -rf keep`. `make sub` asks "delete: … rm -rf keep", but `keep/` is already gone after the hook alone.
  - `make_line_tails` checks each physical line. Under `.ONESHELL` the recipe is one line, and make runs all of it.
  - The norm says such a Makefile is not read with `make -n` at all.
- **(b) A quoted substitution.** Ratified `sub: ; [ -n "$$(rm -rf keep)" ] || $(MAKE) -C lib all`. `keep/` is gone after the hook alone, and the ask then cites another reason.
  - `guard_push.data_only` drops the quoted text, so the `[` segment looks like grammar.
- **What held.** Indirect references did not run under make 4.3, and `keep/` stood: `M = $(MAKE)`, a `define` canned recipe, `$($(V))`. An unquoted `$$(…)` or backticks beside `$(MAKE)` ask.
- **History.** 7e27043 runs both shapes too: not a regression.
- **Why low.** N5's class was low in pass 02, and the review flags the `$(MAKE)` line as "runs even under -n". The hook itself deletes, though, so it goes to the Regent (§10).

**W8. Makefile text read past the fingerprint (N4's neighbours).**
- **(a) `$(call eval,include x.mk)`.** It ratifies (rc 0), and the review shows neither a DYNAMIC nor a RUNS line. When x.mk later gains `$(shell touch EVRAN)`, check still reads OK, `make all` is allowed, and the hook's own `make -n` created EVRAN.
  - GNU make's `call` invokes a built-in function by name, and `EVAL_OPEN` matches only `$(eval `.
  - `$(call $(E),$(KW) x.mk)` behaves the same.
- **(b) `V != cat VERSION`,** with or without `$(eval …)`. `!=` stores the output in a recursive variable, so VERSION's text is expanded as make text when `$(V)` is used.
  - VERSION is not fingerprinted.
  - The review says only "a shell assignment: runs while make parses".
  - Writing `$(shell touch VRAN)` into VERSION keeps OK, and the hook's `make -n` created VRAN.
  - Control: `V = $(shell cat VERSION)` does not re-expand, and no VRAN appeared.
  - This is the class for which `$(file <…)` was made dynamic.
- **History.** Both are the same at 7e27043.
- **Why low.** `$(call eval` is adversarial-only. `!=` on a data file is uncommon, and the review names the line.

**W9. Test gaps.** Two mutants survive (§1):
- No case has a sed script that names a fingerprinted file with no `w` the regex sees. That check alone catches `s:a:b:w Makefile`.
- No case has `cp -r` beside a make; `cp -r sub/. .` copies a Makefile without naming it.

### Over-asking (measured; not defects; the norm states the safe side)

- **The corpus.** Pass 02's corpus of 31 everyday lines on a ratified Makefile with an include.
- **Count.** 11 ask at 9f7278a, against 9 at 7e27043 in this measurement. The new two are `npm test && make` and `pytest -q; make lint`: any command that is not a known reader now asks as consent.
- **Still asking:**
  - `cp Makefile Makefile.bak`, `touch Makefile`, `vim -c wq Makefile`;
  - `rm -f build/* && make test`: the glob matches the name Makefile;
  - `cp src/* build/`, `cp -r src build/`;
  - `git stash … pop`, `git checkout -b feat`;
  - `for t in test lint; do make $t; done`.
- **Cost.** All are consent, so no grant clears them and the Regent answers each. The Regent's reason for Q1 was fewer asks; this cost belongs in the packet.

### Time per hook call

| Call | Time |
|---|---|
| Plain make line, ratified (process included) | 0.08 to 0.10 s |
| `make all` over a 3,000-target chain with an include | 0.16 to 0.17 s |
| A 200-segment line (`cat` or `sed -n` ×199, then make) | 0.17 to 0.18 s |
| `ls` | 0.08 s |

Well inside the 3 s line deadline and hooks.json's 10 s.

### Pre-existing, inherited (not introduced)

- **P1 (minor; the precedent's medium class of silent allow).** Unchanged. On an unratified Makefile these are allowed: `timeout 5 make`, `stdbuf -oL make`, `setsid make`, `M=make; $M`, `watch -n1 make` and `git bisect run make`. So is `find . -exec timeout 5 make \;` (the norm names env, sudo and a shell's `-c` under `-exec`, not the other wrappers). The tokenizer keeps backslashes, so `find keep \-delete` is not read as a delete. That is the class of `ma\ke`, outside make.
- **P2 (low).** Unchanged: `cd …/scripts && ./station.py ratify --repo $T --yes` is allowed.
- **P3 (low).** Unchanged: a subfolder ratified with `--repo <sub>` reads OK, and `make` there always asks.

## 5. Adversarial hunt: what held

- **The rule's fallback.** Every command not on the allowlist asks:
  - `sh fix.sh`, `time sh fix.sh`, `timeout 5 sh fix.sh`, `trap '…' DEBUG`, `source`, `.`;
  - `exec 3>Makefile`, `exec >Makefile`;
  - `make() { sh fix.sh; …; }` (a function shadowing make), `test -f x || cp evil.mk Makefile`;
  - `eval "cp evil.mk Makefile"`, and `cp … & make` in either order.
  - Mutating the fallback to "pass" turns 48 cases red.
- **Redirects.** `>&Makefile` and `>& Makefile` ask; both were allowed at 7e27043. `2>&1 >Makefile` asks.
- **Substitutions.** `$(…)`, backticks and `<(…)` anywhere on the line make the make ask.
- **Brace spelling.** `tee Make{file,.bak}` asks; `./Makefile` asks.
- **Readers.** `less -o`, `less --log-file` and `more -o` write nothing when stdout is not a terminal (ran: nothing). These ran and changed nothing: `rg -z`, `grep -r`, `jq -n input`, `diff --to-file` and `date -f`.
- **sed and awk.** These ask: `sed '0~1e …'`, `sed -n 'p;W …'`, `sed -i "$S"`, awk's `cmd | getline`, `git show --output=Makefile` and `git diff --output Makefile`.
- **N2's find branch.** The find's own `-delete` is read again, and a make under `-exec` asks as consent whatever its words. On the pass-02 regression table (16 rows, 4 versions), every `find … -exec make`, `-exec sh -c make` and `xargs make` row asks at 9f7278a. The rows still allowed are `find . -exec timeout 5 make \;` and `git bisect run make` (P1), and `bash -c -- make` and `make hello` on the ratified file, which is correct.
- **N4's literal-assignment rule.** These read as DYNAMIC: a `$$`-escaped inner eval (`$(eval Y := $$(eval $$(KW) x.mk))`) and a tab after `eval`.
- **Regression scan.** I compared every line of my corpora (≈170 lines) at 7e27043 and 9f7278a. These asks became allows:
  - `date -f config.mk; make hello`, which is correct;
  - the three `git -c` lines in W3.
- **The `-C` chains, the store denials and the export rule** hold as in pass 02.

## 6. Residual risk and coverage gaps

- **The rule trusts its allowlist whole.** Commands outside it ask. A listed reader is trusted with all its options and configuration. git, sed, awk and rg each have a form that runs a program or writes a file (W2 to W4). The case space now grows by options of trusted readers, not by commands, which is a smaller and closable set. git's reading verbs depend on repository configuration no line shows (hooks, filters, fsmonitor, external diff).
- **The protected set is "fingerprinted", not "what make will read".** That gap covers files make prefers (W1), names reached through aliases or backups (W5), and the binary and environment (W6).
- **`make -n` still runs text on a ratified Makefile.** That covers `$(MAKE)` lines in shapes the textual check misses (W7) and data files expanded as make text (W8 b). The review names the lines but not the consequence.
- **Not encoded.** No suite case for W1 to W8, nor for the two survivors in W9.

## 7. Version verdict: BREAK (narrow); line signed with residual risk

The earlier-behaviour changes in passes 01 and 02 still hold. This diff adds:
- **More consent asks beside a make.** Any command that is not a known reader, a named-file writer, a make or a `cd` asks: `npm test && make`, `pytest; make`, `./configure && make`.
- **A `$(MAKE)` line beside another command.** On such a Makefile, every make asks as consent, whichever target is named.
- **More Makefiles unratifiable.** An `$(eval …)` that is not a literal assignment, and any `$(file <…)`, read as DYNAMIC.
- **find.** A make under `find -exec`, `--version` included, asks as consent.

The consumers are every agent shell in a repository with a Makefile, and every Makefile author using `$(eval)` or `$(file <)`.

Earlier asks that became allows: the three `git -c` lines against 7e27043 (W3, low). None against de578e9 or 9c06a01. The version did not move in this diff; Q10 sets 3.5.

**Signed with residual risk.** No open defect introduced by the unit is above low. The residual risk is W1 to W9, P1 to P3, and the over-asking cost.

## 8. Not covered

- PowerShell and Windows; BSD make and nmake; GNU make 4.4; gawk (absent here, so `gawk -i inplace` was read but not run); Python other than 3.14.
- A real mise binary.
- A live Claude Code session: hooks were emulated on stdin.
- A real `load` with a built `.so`.
- `.ONESHELL` beyond W7 (a).
- CRLF or non-UTF-8 Makefiles.
- Includes found through make's search folders (a stated limit).
- A Makefile that remakes its own include under `-n` (a stated limit).
- Two sessions ratifying at once; hook-journal; the headless route.
- AC12 on the repository itself: forbidden to me, and neither file is in this diff.
- AC1 to AC3, AC6 to AC9 and AC11: verified through the suite this pass, not re-probed by hand. MAKE_ENV_DROP was not re-mutated.
- I did not replay the 599 suite cases against the baselines. The regression scan covers my corpora only.
- Other options of git's reading verbs beyond those in W3; other ripgrep options beyond `--pre`, `--hostname-bin` and `-z`.

## 9. Assumptions

- "Introduced" means a defect in code or norm text this unit added that fails its criteria or norm. A hole in `line_changes` or `make -n` reading counts, even when 9c06a01 had no such reading at all.
- "Regression" means an ask at de578e9, 9c06a01 or 7e27043 that is an allow at 9f7278a.
- A neighbouring spelling keeps its parent defect's consequence class, and its severity drops only when the spelling is unlikely in agent use (QA-02 §9, applied as written):
  - W1 to W6 are neighbours of D2 and N1 (major), each lowered because the spelling or setup is unlikely.
  - W7 is a neighbour of N5 (low), and W8 a neighbour of N4 (low).
  - `git commit && make` is common. It is low because the harm needs a commit hook planted by an earlier act.
- The emulated hook invocation matches Claude Code's: the same JSON fields, run as a process.
- The object is 9f7278a.

## 10. Escalation and expected behaviour

**Escalation (QA §12, L5).** The following deleted `keep/` in a probe with no ask before the deletion; W7 deleted inside the hook's own reading:
- W1 (a second Makefile name);
- W2 (sed and awk);
- W3 (git's reading verbs);
- W4 (`rg --hostname-bin`);
- W5 (names read as text);
- W6 (`PATH`);
- W7 (`.ONESHELL`, quoted substitution);
- W8 (`$(call eval)`, `!=`).

They go to the Regent with this opinion, as residual risk he accepts or returns.

Two norm questions go with them:
- whether the protected set is every file make would read, rather than only the fingerprinted ones;
- whether git's reading verbs stay readers, given hooks, filters and fsmonitor.

D12 (the final norm text to the Regent) still stands. The packet should also carry the over-asking cost: 11 of 31 everyday lines ask as consent.

**Expected behaviour, for DV (if returned):**
- **W1.** A writer or redirect naming `GNUmakefile`, `makefile` or `Makefile` in the folder make runs in asks as consent, as an include's name does.
- **W2.** A sed script or awk program holding `$` asks, as an option or file does. `w`, `W` and `e` are found after any delimiter or address (`s` followed by any character, `$`, `~`); `--sandbox` stays a reader.
- **W3.** git with `-c`, `--exec-path`, `-O`/`--open-files-in-pager` or `--ext-diff` asks. Whether `add`, `commit`, `status`, `diff` and `log` stay readers is the Regent's call: they run hooks, filters and configured programs.
- **W4.** `rg` reads only without `--pre` and `--hostname-bin`.
- **W5.** Either a word holding `\` that names a fingerprinted file once unescaped, or a backup option, asks; and "by name only" becomes a stated limit in SKILL.md, the alias case with it.
- **W6.** An assignment to `PATH` on the make's line asks as consent, as an export does.
- **W7.** Under `.ONESHELL`, a recipe holding `$(MAKE)` with any other line is read as one line. A `$(` or backtick inside quotes on a `$(MAKE)` line makes it ask.
- **W8.** `$(call eval,…)` (any `call` whose first word is not literal, or is `eval`) is dynamic. A `!=` assignment, or the review's text for it, says the output is expanded as make text.
- **W9.** One case per W, plus a case for the sed names check and for `cp -r` beside a make.

**Line signed with residual risk** for the station-make criteria at 9f7278a.
- Introduced and open: W1 to W9, all low. W3 holds a narrow regression against 7e27043.
- Pre-existing: P1, P2, P3.
- Met: D1 to D11, K1 and N1 to N7.
