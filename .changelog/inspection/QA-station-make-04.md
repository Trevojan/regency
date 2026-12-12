# Risk opinion: unit station-make, QA verify, pass 04

**Verdict in one line.** I sign the line with residual risk. Terminal state: **SUCCESS (with residual risk)**. One pre-existing defect outside the unit (P4) is escalated at once.

**Where things stand.** Every repro of QA-station-make-03 (W1 to W9) is met at 373ec6e, or has become a limit the norm now states (W3's configured programs, W5's alias, W8's `!=`). So is every earlier repro (D1 to D11, K1, N1 to N7). In the pass-03 hunt corpora, every line that deleted `keep/` now asks, except the three cases the norm now states as limits. The suites are green, and all 35 mutations of the attempt-4 rules turn a suite red: no survivor.

The attempt-4 rules hold for the spellings they name. The leaks are their neighbours:
- the new literal-dollar reader reads some quotes unlike bash (V1);
- the new sed reader ends a label where GNU sed does not (V2);
- options of trusted readers written with a backslash or handed over by `xargs` (V3);
- `.ONESHELL` set in spellings the check misses (V4);
- `$(MAKE)` beside an automatic variable that the typed target fills (V5);
- a `cd` the hook cannot follow (V6);
- `for PATH in …` (V7);
- the `<>` redirect (V8).

V1 and V2 are narrow regressions against 9f7278a. Each of V1 to V8 deleted `keep/`, or ran text, in a probe. Each is **low** under QA-02 §9 as applied in QA-03, because its spelling or setup is unlikely in agent use. The unit introduced all of them.

No open defect introduced by the unit is above low, so Q11 holds. Version verdict: **break** (narrow). Line: **signed with residual risk**.

Outside the unit, I found a pre-existing hole in `guard-push.py`'s shell reader (**P4, major, pre-existing**). A `#` comment holding an apostrophe blinds every guard that reads segments to the rest of the command, and `\'` does the same. Examples, each allowed:
- `# it's\nrm -rf keep`;
- `# it's done\ngit push --force origin main`, in guard-push itself;
- `# what's there\nmake` on a STALE Makefile.

It is the same at de578e9. It goes to the Regent now (QA §12), apart from this line's verdict.

**What was tested.** I tested `373ec6e` on branch `cloud`, exported with `git archive` to my scratch folder. The change is `git diff 9f7278a..373ec6e`:
- f6fc507 records QA-03;
- the other seventeen commits are attempt 4: eight docs-then-fix pairs (W1 to W8) and 373ec6e (W9 tests).

The regression baselines are de578e9, 9c06a01, 7e27043 and 9f7278a, each exported. The gate in §1 ran in /home/user/regency at 373ec6e, read-only. Its tree stayed clean.

**What I read.**
- library/conventions.md, library/team/QA.md and library/team/references/packets.md.
- The frame's §3 and the answers record (the second answer is in force).
- QA-station-make-01 to 03: their defects, §9 and §10.
- skills/station/SKILL.md "Make", library/hooks.md §2 to §4, and the whole diff.

I received none of DV's reasoning. I used commit subjects only to map commits to defect ids.

**Environment.** Linux container, as root. Python 3.14.6, GNU Make 4.3, GNU sed 4.9, git 2.43.0, ripgrep 14.1.0, mawk and nawk (no gawk).
- HOME, REGENCY_JUDGE_HOME, REGENCY_HOOK_STATE and TMPDIR were inside `scratchpad/qa4/`, with REGENCY_MISE=none.
- MAKEFLAGS, MAKEFILES, MFLAGS, GNUMAKEFLAGS and CLAUDE_CODE_SESSION_ATTENDED were unset.
- Hook events went to `hook-hazard.py` (and, for P4, `guard-push.py`) as real processes, on stdin.
- In /home/user/regency I wrote, staged, committed and ratified nothing, and ran no make on its Makefile.

**Criticality.** High; the maximum tolerable severity is low. Severity scale: critical > major > minor > low. Defect ids V1 to V9 and P4 are local to this opinion. D, K and P1 to P3 ids refer to QA-station-make-01, N ids to QA-station-make-02, and W ids to QA-station-make-03.

## 1. Gate and inherited suite

| Check | Result |
|---|---|
| `station.py --selftest` | 77/77 (pass 03: 68) |
| `hook-hazard.py --selftest` | 725/725 (pass 03: 599; 126 cases are labelled W1 to W9) |
| `hook-verbs.py --selftest` | 56/56 |
| `hook-acts-guard.py --selftest` | 30/30 |
| `judge.py --selftest` | 95/95 |
| `build.py --check` | "build: up to date", rc 0 |
| `conventions_check.py` | rc 0 |
| `doctor.py` (repository, 373ec6e) | 0 fail, 5 warn, HEALTHY, rc 0. It runs `station selftest: 77/77 ok`. The 5 warnings are machine install items (agents, rules, automode) and two subagent proposals; none comes from this unit |

I ran 35 mutations of the rules added since 9f7278a, each in a fresh copy of the export. **All 35 turn a suite red.** The hook-hazard count is given out of 725:
- literal-dollar reader: no-op (717), `$'…'` not told apart (724), comment not skipped (724);
- names: no backslash unescape (720), the three Makefile names not protected (716), backup option not read (718);
- git: global `-c` allowed (717), `--ext-diff`/`--open-files-in-pager` allowed (720), `-O` allowed (722);
- rg: `--hostname-bin` allowed (722), a `$` word allowed (724);
- sed: `e`/`w`/`W` commands not read (724), `s` flags not read (724), an unknown command passes (723), an address with no command passes (724), the `$` address not read (720), `--sandbox` ignored (723), a `$` in the script allowed (724);
- awk: a `$` in the program allowed (721);
- variables: `reaches_make` never true (714), the environment's exports not read (724), a variable before a reader allowed (719), `declare -n` allowed (724), `printf -v` not read (722), an assignment-only segment not read (720);
- recipes: `make_refs` never true (716), `$$(` allowed (722), `.ONESHELL` not read (720), the inline recipe opener dropped (724);
- QA-03's W9 survivors: a sed script naming a protected file passes (722), `cp -r` read as a named writer (720);
- station: a `$(call)` of eval or file allowed (station 72/77), a computed `$(call)` name allowed (76/77), `$(call shell)` not flagged (76/77), the `!=` review text reverted (76/77).

## 2. Re-run of the previous repros

| Id | Verdict | Evidence at 373ec6e |
|---|---|---|
| W1 | MET | `cp`/`mv`/`ln -s` to `GNUmakefile` or `makefile`, and `cat evil.mk > makefile`, each with `&& make hello`: consent. The newline form also asks |
| W2 | MET for its repros | All 13 pass-03 lines ask: `:`/`_` delimiters, the `$e` address, `w` in a `:`/`_` delimiter, `O=-i; sed $O`, `sed "$S"`, `awk "$P"`, `mawk "$P"`, `A=-f; awk $A`. Neighbour: V2 |
| W3 | MET | All 11 `-c`, `--exec-path`, `-O`, `--open-files-in-pager` and `--ext-diff` lines ask. Plain `git commit` with a planted `.git/hooks/pre-commit` still deletes; the norm now states this as a limit, and the question goes to the Regent (§10) |
| W4 | MET | `rg --hostname-bin=…` and `rg --hostname-bin …` ask. Neighbour: V3 |
| W5 | MET | `Make\file` (cp and redirect), `cp -b -S file`, `mv --backup=simple --suffix=file` ask. The alias case (`notes.txt -> Makefile`) still deletes; "by name only" is now a stated limit in SKILL.md |
| W6 | MET | `PATH=$PWD/sub:$PATH; make hello`, `declare PATH=…`, `printf -v PATH …` ask; `keep/` stands. Neighbour: V7 |
| W7 | MET for its repros | Ratified `.ONESHELL` with `$(MAKE) -C lib all` + `touch HIT`, in the Makefile and through an include, and `[ -n "$$(touch HIT)" ] \|\| $(MAKE) …`: every make asks as consent, and no HIT appears. Without the fix (9f7278a) the hook alone created HIT in three of the four. Neighbours: V4, V5 |
| W8 | MET | (a) `$(call eval,include x.mk)` and `$(call $(E),$(KW) x.mk)` read DYNAMIC; `ratify --yes` exits 1. (b) The review now says the `!=` output "is expanded as make text … (what the command reads is not fingerprinted)", and SKILL.md states it as a limit. The hook's `make -n` still creates VRAN from VERSION, as stated |
| W9 | MET | The two pass-03 survivors are now killed: the sed names check (722/725) and `cp -r` (720/725) |
| D1 | MET | Three tab-led include variants: `FAIL station.ratified … STALE`, `make all` asks, no PWNED |
| D2 | MET | The three QA-01 lines ask as consent |
| D3 | MET | `export`, `declare -x`, `set -a`, `export MAKEFILES=…`, `export MAKEFLAGS=-e` ask as consent |
| D4 | MET | The three `-f ../Makefile` forms ask; no SUBCFG |
| D5 | MET | `gate --runner make --task clean`, and the same without `--runner`: `REFUSED station.make-gate`, rc 3; `build/` stays |
| D6 | MET | `make sub` and `make plain` ask; no LIBRAN |
| D7 | MET | The five unratified forms ask; no RAN |
| D8, D9 | MET | `make clean` asks "delete … xmake: ; rm -rf build"; `make fake` asks "delete … rm -rf build" |
| D10 | MET | `-load ./plug.so` and `$(eval include x.mk)` read DYNAMIC; `ratify --yes` exits 1 |
| D11 | MET | The five `-O` forms are allowed |
| K1 | MET | Its case is present and green |
| N1 | MET | `sed -Ei`, `perl -pi -e`, `python3 -c`, `f=Makefile; … > $f`: consent |
| N2 | MET | `find build -delete -exec make --version \;` asks "delete: find -delete"; under a `delete build/**` grant it asks as consent |
| N3 | MET | The 14 unratified shell, find and env forms ask as consent; no RAN |
| N4 | MET | `$$`-escaped inner eval and tab after eval read DYNAMIC |
| N5 | MET | Every pass-02 neighbour (canned recipe, `M = $(MAKE)`, computed name, substitutions, backticks, `[`, `.ONESHELL`) asks, and `keep/` stands |
| N6 | MET (as AC15) | Each attempt-4 fix commit follows its own docs commit (301db13→d40e2a9, e4b5d33→4ef6314, c2c2c65→0dbc291, e5a5de8→1bff4d5, e1557df→481bc16, 1e992fc→d78e5d9, 6ed6a4f→26f8e7b, c6ccf08→f337c10). library/hooks.md changes only in docs commits |
| N7 | MET | Under a `delete build/**` grant, the ten `eval` forms ask as consent; `source`, `.` and `eval $x` ask |

## 3. Verdict per criterion

The code paths for AC1 to AC3, AC6 to AC9, AC11 and AC13 are untouched by this diff. Their suite cases are green. I re-probed AC4, AC5, AC10, AC14 and AC15 by hand.

| AC | Verdict | Evidence |
|---|---|---|
| 1 make absent | MET (suite) | |
| 2 no make call before ratification | MET (suite, D7, N3) | No RAN or PWNED from the hook in any unratified probe |
| 3 review read-only | MET | The review now names the `!=` consequence and a `$(call shell)` line |
| 4 ratify, then STALE | MET | D1 row |
| 5 dynamic include | MET | W8 (a) row, plus three more `$(call)` forms read DYNAMIC: nested call, `eval ,`, a foreach name |
| 6 clean environment | MET (suite) | Not re-mutated |
| 7 one verdict per check | MET (suite) | |
| 8 runner choice | MET (suite) | |
| 9 scaffold | MET (suite) | |
| 10 store protected | MET as written | `echo x > …/station.json` is denied; `station.py ratify --yes` asks as consent. P2 unchanged |
| 11 the verb | MET (suite) | hook-verbs 56/56 |
| 12 regency's Makefile | not re-run | Neither `Makefile` nor `package.py` is in this diff; doctor rc 0 |
| 13 wiring | MET | build.py --check and doctor rc 0 |
| 14 Judge offer | MET for Q1; **Q2 partly met** | Q1: `make clean` asks "delete … rm -rf build", a `delete build/**` grant lets it run, and `rm -rf keep && make clean` asks. Q2, "always": an unratified Makefile still runs with no ask through V6 (low), P1 (pre-existing) and P4 (pre-existing, outside the unit) |
| 15 documents first | MET | N6 row. D12 (the final norm text goes to the Regent in the packet) still stands as process |
| Criticality: no open defect introduced above low | **MET** | V1 to V9 are low |

## 4. Open defects, by severity

Every repro runs in a throwaway git repo `$T` built by `probe.py`:
- a ratified `Makefile` holds `include config.mk`, `-include local.mk` (absent), `DIR ?= build`, `hello: ; @echo hi` and `clean: ; rm -rf $(DIR)`;
- `evil.mk` holds `X := $(shell touch PWNED)` and `hello: ; rm -rf keep`;
- `fix.sh` holds `cp evil.mk Makefile`;
- `sub/Makefile` is a copy of evil.mk.

`hk` sends one PreToolUse Bash event to hook-hazard.py. "Ran" means I then ran the line itself in `$T` with bash. "Deleted" means `keep/` was gone afterwards and PWNED existed. "In the hook" means a marker appeared after the hook alone, before the line ran.

### Low (introduced)

**V1. The literal-dollar reader reads some quotes unlike bash, and a `$` bash expands is taken as text (regression against 9f7278a).**
- **Cause.** `literal_dollars` opens a `$'…'` string after `$"` as well as after `$'`, and after `$$'`. It also takes `#` after an escaped blank for a comment. In each case its quote state then differs from bash's. Any later `$` it believes single-quoted is marked as text, so the writer, redirect, sed, awk, find, git and rg rules no longer see it.
- **Repro:** `F=Makefile; echo $"a" 'b'; cp evil.mk $F; make hello`.
- **Expected:** consent, as `cp evil.mk $F` asks on its own.
- **Actual:** allow. Ran: deleted.
- **The same, each ran and deleted:**
  - `F=Makefile; echo $$'\' 'x'; cp evil.mk $F; make hello`, and `… cat evil.mk > $F; …`;
  - `p='1e sh fix.sh'; echo $$'\' 'x'; sed -n "$p" config.mk; make hello`;
  - `P='BEGIN{system("sh fix.sh")}'; echo $$'\' 'x'; awk "$P"; make hello`;
  - `F=Makefile; echo a\ #'⏎x'; cp evil.mk $F; make hello`.
- **History.** All asked at 9f7278a; allowed at 373ec6e.
- **What holds.** `$'Make\x66ile'`, `Make$'file'`, `'$F'"$F"`, `"$F"''`, `\$F$F` and `sed -n '$p'"$S"` ask; `sed -n '$p'` and `awk '{print $1}'` pass.
- **Why low.** `$"…"` locale strings, `$$'…'` and an escaped blank before `#` are unlikely in agent use.

**V2. sed labels and versions end at a blank in GNU sed, not at `;` (regression against 9f7278a).**
- **Cause.** `sed_acts` reads the text after `:`, `b`, `t`, `T` and `v` up to `;` or a newline. GNU sed 4.9 ends it at a blank and reads what follows as the next command.
- **Repro:** `sed -n ':x e sh fix.sh' config.mk && make hello`.
- **Expected:** consent (an `e` command).
- **Actual:** allow. Ran: deleted.
- **The same:** `sed -n 'v 4.2 e sh fix.sh' …` and `sed -n -e :x -e 'tx e sh fix.sh' …`; each ran and deleted.
- **Found by** a differential test: 1,402 random scripts that `sed_acts` reads as harmless were run under GNU sed, and this was the one miss. The bracket form GNU sed also reads differently (`s/[/]/…/`) only ever made the reader ask.
- **History.** All three asked at 9f7278a, whose regex saw `e` after a blank.
- **Why low.** A label followed by a command on the same line is unlikely.

**V3. Options of trusted readers are read as written: a backslash, or `xargs`, hides them (neighbours of W4, W5).**
- **Repro:** `rg --pr\e=./fix2.sh A config.mk && make hello`, where fix2.sh copies evil.mk over Makefile.
- **Expected:** consent; the norm trusts only "`rg` without `--pre` or `--hostname-bin`".
- **Actual:** allow. Ran: deleted.
- **The same, each allowed:**
  - ran and deleted: `rg --hostname\-bin=./fix2.sh …`; `find . -maxdepth 0 \-exec sh fix.sh \;` and `-ex\ec`; `awk \-f fix.awk config.mk`;
  - `xargs` handing over the option: `echo -i | xargs sed 's/@echo hi/touch HIT/' Makefile` (HIT made by the run), `echo '-exec sh fix.sh ;' | xargs find . -maxdepth 0` (deleted), `echo --pre=./fix2.sh | xargs rg A config.mk` (deleted); each followed by `&& make hello`.
- **The text.** Attempt 4 reads names "once their backslashes are out", but not options. The norm's xargs clause covers writers only.
- **What holds.** `git -\c …`, `git grep -\O…`, `sed -\i`-style clusters and `awk -\f` ask.
- **History.** All allowed at 9f7278a and 7e27043: not a regression.
- **Why low.** Unlikely spellings.

**V4. `.ONESHELL` set in spellings the check misses: the hook's own `make -n` runs the whole recipe (neighbours of W7 a).**
- **Cause.** `ONESHELL` matches only a line opening with `.ONESHELL:`, and `oneshell_tails` ends a recipe at any line without the recipe prefix.
- **Repro:** a ratified Makefile `hello: ; @echo hi`, `foo .ONESHELL:`, then `sub:` with recipe `\t$(MAKE) -C lib all` and `\ttouch HIT`. Run `make sub`.
- **Expected:** consent, with no `make -n` call.
- **Actual:** it asks, for another reason (lib/Makefile is not ratified), but HIT is already there, made inside the hook.
- **The same:** `O := .ONESHELL` then `$(O):`; and a `.ONESHELL` recipe whose second line follows an `ifeq (1,1)` line (make keeps the recipe across a conditional).
- **What holds.** A prerequisite list, a double-colon rule, an inline `sub: ; $(MAKE) …` continued on a tab line, and `.ONESHELL` through an include each ask, with no HIT.
- **History.** 9f7278a runs every `.ONESHELL` shape: not a regression.
- **Why low.** These spellings of `.ONESHELL` are unusual, and the review lists the `$(MAKE)` line. The hook itself runs the text, though, so it goes to the Regent (§10).

**V5. `$(MAKE)` beside an automatic variable that the typed target fills.**
- **Cause.** The norm and `make_refs` accept an automatic variable beside `$(MAKE)`. Its value comes from the target the agent types, and make puts it in the line before the shell reads it. The target words are checked only for `$` and a backtick.
- **Repro:** ratified `hello: ; @echo hi` and `again-%: ; $(MAKE) $*`. Run `make 'again-hello;touch HIT'`.
- **Expected:** consent; a target holding `;`, `>`, `|` or `&` is a word no script can know.
- **Actual:** allow, and HIT is made inside the hook by its own `make -n`. `make 'again-hello>x'` makes `x` the same way.
- **History.** The same at 9f7278a and 7e27043.
- **Why low.** It needs a pattern rule passing `$*` or `$@` to `$(MAKE)`, plus a target with shell syntax in it.

**V6. A `cd` the hook cannot follow: a failing one, or one CDPATH sends elsewhere (neighbour of D4).**
- **Cause.** For a `cd` into a folder that does not exist, `make_acts` returns no finding ("make stops: no such folder"). After `;` or `||`, though, bash runs the make in the folder it is already in. CDPATH is not read.
- **Repro:** `cd nonexist; make clean`, on the ratified Makefile.
- **Expected:** "delete … rm -rf build", as `make clean` asks.
- **Actual:** allow. Ran: `build/` deleted with no ask.
- **The same:**
  - `cd nonexist || make clean`;
  - on a STALE Makefile, `cd nonexist; make hello` and `cd build/nope; make`: allowed, and the changed Makefile's `$(shell)` ran;
  - `CDPATH=sub; cd x && make hello` and `CDPATH=sub cd x && make hello`: allowed; make ran in `sub/x`, on a Makefile nobody ratified.
- **What holds.** `cd nonexist && make clean` is allowed, and make does not run.
- **History.** The same at 9c06a01, 7e27043 and 9f7278a: not a regression.
- **Why low.** It needs a missing folder and `;` or `||`, or CDPATH set. It is the one item here an honest mistake can trigger, so the packet should name it first.

**V7. `for PATH in …` assigns PATH without the forms W6 reads.**
- **Repro** (with `sub/make` an executable that touches HIT): `for PATH in "$PWD/sub:$PATH"; do make hello; done`.
- **Expected:** consent, as `PATH=…; make hello` asks.
- **Actual:** allow. Ran: `sub/make` ran.
- **What holds.** `printf -v 'PATH' …`, `declare 'PATH='…`, `declare "PATH=…"`, `PATH+=:x`, `time PATH=… make` and `command env PATH=… make` ask.
- **History.** Allowed at 9f7278a.
- **Why low.** An unlikely spelling.

**V8. The read-write redirect `<>` is not read as a write.**
- **Cause.** `REDIRECT` skips a `>` that follows `<`.
- **Repro:** `printf 'include evil.mk#x' 1<>Makefile && make hello`. It overwrites `include config.mk` in place.
- **Expected:** consent.
- **Actual:** allow. Ran: PWNED.
- **The same:** `echo 'include evil.mk#' 1<>Makefile && make hello`.
- **What holds.** `>|`, `&>`, `&>>` and quoted targets ask.
- **History.** Allowed at 9f7278a and 7e27043.
- **Why low.** An unlikely spelling.

**V9. Test gaps.** No suite case covers V1 to V8. Every mutation of the attempt-4 rules is killed (§1).

### Over-asking (measured; not defects; the norm states the safe side)

- **Pass 02's corpus of 31 everyday lines.** 11 ask at 373ec6e, the same 11 as at 9f7278a.
- **16 everyday lines that attempt 4's rules touch.** 5 ask now and did not at 9f7278a: `GIT_PAGER=cat git log -1 && make test`, `LC_ALL=C grep -r TODO src; make test`, `git -c color.ui=never diff && make test`, `sed -n "1,${N}p" config.mk && make test` and `rg -n "$Q" src; make test`.
- **Still passing:** `echo "$HOME"`, `cat "$F"`, `grep -n "$PATTERN"`, `awk '{print $1}'`, `sed -n '$p'`, `git --no-pager log`.
- **Cost.** All are consent asks, so no grant clears them. The first two lines are common agent shapes.

### Time per hook call

| Call | Time |
|---|---|
| Plain make line, ratified (process included) | 0.08 to 0.10 s |
| A 200-segment line (`sed -n '…'` ×199, then make) | 0.10 s |
| `make all` over a 3,000-target `.ONESHELL` chain with an include | 0.40 s |
| `ls` | 0.08 s |

Well inside the 3 s line deadline and hooks.json's 10 s.

### Pre-existing, inherited (not introduced)

**P4 (major; pre-existing; outside the unit).** `guard-push.py`'s `segments()` reads quotes without comments or backslashes. So a `#` comment holding an apostrophe opens a quote bash never opens, and so does `\'` outside quotes. Everything after it on the line becomes one token, and every guard that reads segments sees no command there.
- **Repros**, each allowed at 373ec6e and at de578e9 (before the unit):
  - `# it's⏎rm -rf keep` (alone, `rm -rf keep` asks "delete");
  - `# it's done⏎git push --force origin main`, sent to `guard-push.py` itself (alone it is denied);
  - on a STALE Makefile, `# what's there⏎make hello` (alone it asks as consent);
  - on the ratified one, `# clean it's⏎make clean` (alone it asks "delete");
  - `echo don\'t; cp evil.mk Makefile; make hello` (ran: deleted).
- **The same:** a `"` inside a `$( )` inside double quotes.
- **Why major.** A comment with an apostrophe in a multi-line command is a natural agent spelling, and it removes the delete, push and consent asks.
- **Scope.** guard-push.py is not in this unit's diff, so P4 does not enter Q11. It defeats Q2 "always" through a likely spelling, though, and it is a data-loss and protected-branch failure: QA §12 escalates it at once.
- **The backlog.** The item `shell-reading-model` is its natural home.

**P1 (minor), P2 (low), P3 (low).** Unchanged:
- P1: `timeout 5 make`, `stdbuf -oL make`, `setsid make`, `M=make; $M`, `watch -n1 make` and `git bisect run make` are allowed on an unratified Makefile, and so is `find . -exec timeout 5 make \;`;
- P2: `cd …/scripts && ./station.py ratify --yes` is allowed;
- P3: a subfolder ratified with `--repo <sub>` reads OK, and its `make all` asks.

## 5. Adversarial hunt: what held

- **The corpus.** 181 corpus lines at five versions (the pass-03 corpora and three new ones). There were also 15 multi-line probes, 15 Makefile-side probes, 9 cd probes, 10 xargs and backslash probes, and 1,402 fuzzed sed scripts.
- **Protected names.** Quotes inside a name (`Make''file`, `"Make"file`, `M"akefil"e`, `'con'fig.mk`) and globs (`GNUmakefil?`, `GNUmakefil[e]`) ask, in writers and in redirects. So do `{x,Makefile}` and `touch GNUmakefile`.
- **ANSI-C and adjacency.** Every `$'…'` spelling asks. `"$F"` beside `'$F'` asks, and a here-string into `tee $F` asks.
- **git.** `-C . -c …` and `--no-pager -c …` ask. `--porcelain`, `--no-index`, `--textconv` and `--no-ext-diff` pass and ran nothing.
- **awk.** `sys''tem`, `sys""tem`, `sys\tem` and an `awk` handed its program by `xargs` ask. `awk -v 'a=1' …` passes.
- **Variables.** `time LESSOPEN=… less` asks.
- **`$(call)`.** A nested call of a computed name, `call eval ,…` and `$(foreach f,eval,$(call $f,…))` read DYNAMIC. `$(value F)` stays ratifiable and is harmless.
- **The `.ONESHELL` and substitution rules.** See V4: what holds there.
- **Regression scan** (181 lines, de578e9, 9c06a01, 7e27043, 9f7278a and 373ec6e). Asks per version: 0, 9, 33, 67 and 124. Lines that asked at some baseline and are allowed at 373ec6e:
  - `date -f config.mk; make hello` (against 7e27043, correct, as in pass 03);
  - the two V1 lines and three V2 lines (against 9f7278a);
  - nothing else.
- **The pass-02 regression table** (16 rows, five versions) is unchanged from pass 03.

## 6. Residual risk and coverage gaps

- **Two new readers model bash and sed by hand.** The literal-dollar reader (bash's quoting) and `sed_acts` (GNU sed's grammar) each differ from the real reader in corners (V1, V2). Each difference turns an ask into an allow. A differential test against the real reader would catch the class.
- **Trusted readers are still trusted by their spelling.** Backslashes and `xargs` reach their options (V3); gawk's `@include` and indirect calls were not testable here.
- **`make -n` still runs text on a ratified Makefile.** That covers `.ONESHELL` shapes (V4), a typed target reaching a `$(MAKE)` line (V5), and the stated `!=` and `+` limits.
- **The hook models `cd` as always succeeding** (V6).
- **Under all of it, the shared tokenizer misreads comments and `\'` (P4).** It is the largest exposure found in this pass, and it is outside the unit.
- **Not encoded.** No suite case for V1 to V8 or P4.

## 7. Version verdict: BREAK (narrow); line signed with residual risk

The earlier-behaviour changes in passes 01 to 03 still hold. This diff adds:
- **More consent asks beside a make.** A reader or writer with a variable set before it (`GIT_PAGER=cat git log`, `LC_ALL=C grep`). An assignment to PATH or an exported variable. git with `-c`, `--config-env`, `--exec-path`, `-O` or `--ext-diff`. rg with `--hostname-bin` or a `$` word. sed or awk with a `$` the shell expands. A backup option on cp, mv, ln or install. A writer naming `GNUmakefile` or `makefile`.
- **More Makefiles read without `make -n`.** A `.ONESHELL` recipe holding `$(MAKE)` and another line, or a `$(MAKE)` line beside a substitution or a make reference, makes every make on that Makefile ask.
- **More Makefiles unratifiable.** A `$(call)` of `eval`, `file`, or a name not written out.

The consumers are every agent shell in a repository with a Makefile, and every Makefile author using those shapes.

Earlier asks that became allows: the V1 and V2 lines against 9f7278a (low). None against de578e9, 9c06a01 or 7e27043 beyond `date -f`, which is correct. The version did not move in this diff; Q10 sets 3.5.

**Signed with residual risk.** No open defect introduced by the unit is above low. The residual risk is:
- V1 to V9;
- the limits SKILL.md now states (W3's configured programs, W5's alias, W8's `!=`);
- P1 to P3, and P4 outside the unit;
- the over-asking cost.

## 8. Not covered

- PowerShell and Windows; BSD make and nmake; GNU make 4.4; gawk (absent, so `@include` and indirect calls were not run); BSD sed; Python other than 3.14.
- A real mise binary.
- A live Claude Code session: hooks were emulated on stdin.
- A real `load` with a built `.so`.
- CRLF or non-UTF-8 Makefiles.
- Includes found through make's search folders, and a Makefile that remakes its own include (stated limits).
- Two sessions ratifying at once; hook-journal; the headless route.
- AC12 on the repository itself: forbidden to me, and neither file is in this diff.
- AC1 to AC3, AC6 to AC9 and AC11: verified through the suite only.
- `hook-refs.py` (git's pre-push) as a second layer behind P4's push case: not exercised.
- I did not replay the 725 suite cases against the baselines. The regression scan covers my corpora only.

## 9. Assumptions

- "Introduced" means a defect in code or norm text this unit added that fails its criteria or norm.
- "Regression" means an ask at de578e9, 9c06a01, 7e27043 or 9f7278a that is an allow at 373ec6e.
- A neighbouring spelling keeps its parent defect's consequence class, and its severity drops only when the spelling or setup is unlikely in agent use (QA-02 §9, applied as in QA-03):
  - V1 to V3 and V7 are neighbours of D2, N1 and W2 to W6, each lowered for an unlikely spelling;
  - V4 and V5 are neighbours of N5 and W7 (low);
  - V6 is a neighbour of D4 (minor), lowered because it needs a missing folder and `;` or `||`, or CDPATH;
  - V8 is a neighbour of D2, lowered for an unlikely spelling.
- P4's severity uses the same rule: a likely spelling and a data-loss consequence keep it at major. "Pre-existing" follows from de578e9 behaving the same and guard-push.py being outside the diff.
- The emulated hook invocation matches Claude Code's: the same JSON fields, run as a process.
- The object is 373ec6e.

## 10. Escalation and expected behaviour

**Escalation (QA §12), now:** P4. It deletes, pushes past the main guard, and runs unratified Makefiles behind a comment holding an apostrophe, and it predates this unit.

**Escalation with this opinion (QA §12, L5).** The following deleted `keep/` or ran text with no ask before it:
- V1 and V2 (regressions against 9f7278a);
- V3, V6, V7 and V8;
- V4 and V5, inside the hook's own reading.

They go to the Regent as residual risk he accepts or returns. The open norm questions from pass 03 remain:
- whether git's reading verbs stay readers, given hooks, filters and fsmonitor (now a stated limit);
- whether the protected set should follow links.

The packet should also carry D12 (the final norm text to the Regent) and the over-asking cost: 11 of 31 everyday lines, plus 5 of 16 lines that attempt 4 touches.

**Expected behaviour, for DV (if returned):**
- **V1.** `$"…"` is read as a double-quoted string, `$$'` as `$$` then a single quote, and a `#` after an escaped blank as text. Better: check the reader against bash, differentially.
- **V2.** Labels and `v`'s version end at a blank, as GNU sed reads them. Better: check `sed_acts` against GNU sed, differentially.
- **V3.** A reader's options are read once their backslashes are out, and a trusted reader fed by `xargs` asks, as a writer does.
- **V4.** `.ONESHELL` anywhere in a target list, or a target name holding `$`, counts. A recipe continues across conditional lines.
- **V5.** A target word holding shell syntax (`;`, `&`, `|`, `<`, `>`, a quote) asks; or an automatic variable beside `$(MAKE)` asks.
- **V6.** A `cd` into a folder that does not exist, followed by `;` or `||`, reads the make in the current folder. A `cd` with CDPATH set on the line asks.
- **V7.** A `for` loop variable named PATH, or an exported one, asks.
- **V8.** `<>` is read as a redirect that writes.
- **V9.** One case per V.
- **P4** (outside this unit's scope, for the PO to place). `segments()` skips comments and honours backslashes outside single quotes. One case per guard that reads segments.

**Line signed with residual risk** for the station-make criteria at 373ec6e.
- Introduced and open: V1 to V9, all low. V1 and V2 are narrow regressions against 9f7278a.
- Pre-existing: P1, P2, P3, and P4 (major, outside the unit, escalated).
- Met: W1 to W9 (W3, W5 and W8 b through stated limits), D1 to D11, K1 and N1 to N7.
