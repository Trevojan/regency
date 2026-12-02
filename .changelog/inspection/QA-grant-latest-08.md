I sign the verifiability line for this attempt's criteria as written, with residual risk, and I am sending two pre-existing data-loss residues to the Regent. Terminal state: **ESCALATED**.

The Regent's glob-options rule is met. Every root glob I fed that bash expands to the `.git` under `dotglob`, `GLOBIGNORE` or `globstar` now asks under `**` and under every relative glob I tried: 78 of 78 such rows, plus 19 more spellings of `rm -rf *`. The Judge's proposal round-trips in all four stores, the named-file store included. G6's, G11's and N22's cases are in, and each goes red under its mutation. A differential run of 12,000 random glob parts finds no part where bash picks an entry the reader does not. At 3b0c652 there were 74 such parts.

Two things are not met, both introduced and both low:
- **N26 (low):** a glob with many wildcards holds the hook past its 10 s timeout (21.35 s measured). That also makes hooks.md's "stops after 3 seconds" untrue.
- **A case gap:** no case covers a bracket range that holds the dot inside it.

Two findings are new to the record, both pre-existing (allowed at 3b0c652 too) and both medium:
- **N27:** a brace glued to a word (`rm -rf .g{i,}t`, `rm -rf src{,/../../out}`).
- **N28:** bash's `~+` and `~-`.

Version verdict: **break**.

Repository: plumbing at aeb08d4, which only adds a ledger change over e35b22b. The working tree is clean. QA edited, staged and committed nothing in /home/user/regency.

The full return, identical to the text below, is also at /tmp/claude-0/-home-user-regency/dc20ab22-eaa8-5c2e-958b-8e9e75950e62/scratchpad/qa8/final.md

<<<ARTEFACT risk-opinion
# Risk opinion: unit grant-latest, QA verify, attempt 8

**Verdict in one line.** The Regent's decision of 2026-11-25 is met as decided: every removal whose glob on the root could reach the `.git` under `dotglob`, `GLOBIGNORE` or `globstar` asks under `**` and every relative glob I tried, `rm -rf *` included, and the Judge proposes the `.git` as its own place. G6's, G11's and N22's cases are in, each red under its mutation. The norm text now meets the PO's "See first" items 1 and 2.

Two places fall short, both through one new defect (N26, low, introduced): a glob with many wildcards takes the hook past its timeout, and that falsifies hooks.md's three-second sentence. One case gap is also introduced (low). Two pre-existing silent allows are newly found, N27 and N28 (both medium, not introduced). Line signed for the criteria as written, with residual risk. Version verdict: **break**.

**What was tested.**
- Branch plumbing at e35b22b. During my run the head moved to aeb08d4. `git diff --name-only e35b22b aeb08d4` lists only `.shortcuts/.virtual/ongoing.json`, so the code under test is still e35b22b's.
- The change is `git diff 3b0c652 e35b22b`: three files, all inside the span (hook-hazard.py, judge.md, hooks.md). judge.py is not touched. dv-guards8.diff is byte-identical to it, and the surface diff (registry.json, hooks.json) is empty.
- 1c4fed2..3b0c652 touches only `.changelog/` and the ledger (file names only). So 3b0c652 carries the code QA-07 verified, and it is the regression baseline.

**What I read.**
- The four inputs and the contract files: qa.md; QA.md with §19; TEAM.md §3 and §7; packets.md §2 row QA and §4; conventions.md; ALIGNMENT.md §1; the suba-validator spine and contract.
- QA-grant-latest-07.md, PO-grant-latest-07-accept.md, and the QA-03 to QA-07 probes.
- File contents at both commits.
- Not read: git log, commit messages, CHECKPOINT, HISTORY, the ledger, and any other file in the scratch folder. I received no reasoning in any form.

**Change notes, checked against the diff.**
- `touched_paths` matches the diff, and `surface_changed: false` matches the empty surface diff.
- The rollback is named, and the notes argue nothing.
- The ten `new_tests` entries name all 35 labels added, and nothing more.
- `retired_tests` records the one inherited label retired, with its reason, as QA-07 §1 asked (QA §9 rule 2).
- `returns.py check --stage dv.build` refuses that key: "change_notes.retired_tests is not in the shape". packets.md §4 allows exactly five keys and has no field for a retirement record. This is a process conflict for the PO, not a defect in the increment.
- `touched_phases` is empty and was not checked.

**Environment.**
- A Linux container, run as root: bash 5.2.21, git 2.43.0, Python 3.13.18 (3.11 and 3.12 also present). The only locales are C, C.utf8 and POSIX.
- Probes ran on `git archive` exports of both commits, in fixtures in my scratch folder, with TMPDIR and HOME pointed there. Every hook event went in on stdin or through `respond`.
- Nothing was removed for real. What an act would reach was shown by bash's own `echo`/`printf` of the glob in the fixture.
- I wrote nothing in /home/user/regency and committed nothing.

**Criticality.** High (the Regent, 2026-11-25): no open defect above low introduced by the unit.

## 1. Gate and inherited suite

| Check | Result |
|---|---|
| doctor at e35b22b and at 3b0c652, re-run by QA in a throwaway clone | 0 FAIL, 30 WARN, HEALTHY at both. The lines are the same apart from counts, and the tail matches gate-guards8-local.txt. `build.py --check`: up to date |
| the 33 self-tests doctor runs, at both commits, in the session environment and in a cleared one (`GIT_CONFIG_*` and the session variables unset) | All green in all four runs. hook-hazard goes from 348 to 382, and every other count is unchanged (judge 91, hook-judge 10) |
| hook-hazard, judge and hook-judge on Python 3.11 and 3.12 | 382/382, 91/91 and 10/10 |
| inherited labels in hook-hazard, judge, hook-judge, hook-verbs, hook-refs and guard-push, compared at runtime | 35 added to hook-hazard. **One retired:** "and an act that does not reach it stays covered: rm -rf *". It is an allow that the decision turns into an ask, and its reason is recorded. No other label was lost or changed |
| attempt 8's tests on attempt 7's code (3b0c652's `reached`…`own_git` placed under e35b22b's self-test) | 361/382. The 21 N22 and glob-option cases are red before the fix, N22's own "rm -rf .[^.]* at the root asks" among them. G6's and G11's cases are green |
| G6's and G11's mutations on that attempt-7 code | G6 turns its 3 cases red, plus the `.git`-file `rm -rf *` case. G11 turns its 2 cases red |
| 57 mutations on e35b22b, each in a fresh copy: QA-07's 44 (G7 re-pointed to the new line) plus 13 against the new reader (K1–K13) | **48 turn their cases red.** 37 of QA-07's 44 do, and G6 and G11 are now red. 11 of the K1–K13 mutations do; K8 and K9 fail by crashing the suite |
| | **9 turn nothing red.** H12, J6, J7 and J12 fail toward allowing, as before (N14's unit). H18, J2 and J8 fail toward asking. **K4** drops the `fnmatch` half of the reader, which removes over-asks only. **K13**, a range that is no longer run, fails toward allowing (§3) |
| QA-03/04/05 probes (hz 16, ko 7, ex 58, sib 8, stack 2 and cdl 7 rows) at both commits | identical |
| QA-06's line files (n11 49 rows, gc 42, n14 6) at both commits | identical |
| QA-07's git-lines-a.txt (82 rows × 6 grants) at both commits | 9 rows change, all from allow to ask under `delete **`: N22's 7 rows, `rm -rf *` and `rm -rf [.]git`. Nothing else changes |
| permission simulations (eacces.py, eacces5.py; 9 rows) | identical, except `rm -rf *`: allow → ask |
| differential run: 12,000 random glob parts (two seeds), bash's own expansion against `picker`, over a folder of 10 entries | **e35b22b:** bash never picks an entry the reader does not, with no option set or under `dotglob`. The reader picks more in 38–55 of every 6,000 parts. **3b0c652:** of its 6,000 parts, bash picks more in 21 with no option set and in 53 under `dotglob` |
| 200,000 random parts through `bash_pattern` | no exception |

## 2. Verdict per criterion

| Criterion | Verdict | Evidence |
|---|---|---|
| Glob options (the Regent): every removal whose glob on the root could reach the `.git` under `dotglob`, `GLOBIGNORE` or `globstar` asks under `**` and every relative glob, `rm -rf *` included, whether or not the line sets an option | **MET** (for the three options decided) | 80 root-glob rows under seven grants (`delete **`, `.git/**`, `*`, `*/**`, `.*`, `.g*/**`, `src/**`). 78 ask under all seven; under `**` at 3b0c652, 75 of them were allowed. Detail below the table |
| The Judge proposes the `.git` as its own place, and granting that covers the act | MET | Detail below the table |
| G6's, G11's and N22's cases go in, each red under its mutation | MET | The labels are QA-07's exactly. On e35b22b: G6 turns 4 cases red, G11 turns 2, and K3, K5 and K6 turn N22's case red. On attempt 7's code: N22's case is red before the fix, and G6's and G11's cases are green there and red under their mutations |
| The norm text states what the code does and promises nothing more, against the PO's "See first" items 1 and 2 | **PARTIALLY MET** | Items 1 and 2 are MET, and every new clause is true of the code (detail below). **Not met:** hooks.md §2 still says "The search below a folder … stops after 3 seconds, one deadline for the whole line". With the new reader the hook ran 21.35 s on one glob (N26) |
| N15 moves only toward asking, and only where named and tested | MET | Detail below the table |
| The orchestrator's reading (criteria §3) | **MET (reading confirmed, with one qualifier)** | Detail below the table |
| What attempts 4 to 7 fixed keeps its verdict: D1, D2, N1, N2, N5's six steps (with attempt 7's reading at the root), N8, N11, N12, N13, and attempt 7's `.git` rule | MET | hz, ex, cdl, sib and stack rows identical; n11 and gc identical; git-lines-a changes only toward asking. Of N5's six steps, only `rm -rf *` changes (allow → ask, by the decision) |
| N3, N4, N7, N9, N10, N14, N16–N21, N23–N25, R6, D3, D4, R1–R5: not fixed and not made worse | MET | Detail below the table |
| Criticality high: no open defect above low introduced | MET | Introduced: N26 (low) and the K13 case gap (low). N27 and N28 are allowed at 3b0c652 as well. No compared row in any table moved from ask to allow |
| Regression: the line as QA-07 verified it still holds, except where the decision changes it on purpose; the inherited suite is no worse | MET | §1 |
| The hook's budget: `"timeout": 10`, `"onFailure": "block"` | **PARTIALLY MET** | hooks.json is unchanged for Bash and PowerShell. On real trees the time is unchanged (§5). **Not met:** `rm -rf v/*a*a*a*a*a*b` took 21.35 s at e35b22b and 0.07 s at 3b0c652 (N26) |

**The glob-options rule, in detail.**
- *These ask under all seven grants:*
  - `*`, `./*`, `-- *`, `rm -r *`, `?*`, `*?`, `**`, `**/`, `*/`, `*/*`, `**/objects`, `*/objects`, `*/HEAD`, `*.*`, `?git`, `??it`, `*t`, `*it`, `*g*`;
  - bracket forms: `[.]*`, `[.]git`, `[.g]*`, `[!a]*`, `[^a]*`, `[!a-z]*`, `[[:punct:]]*`, `[[:punct:]]git`, `[![:alpha:]]*`, `[^[:alpha:]]*`, `[!]]*`, `[]a.]*`, `*[t]`;
  - dot-led forms: `.[^.]*`, `.[[:alpha:]]*`, `.[[:lower:]]it`, `.[![:upper:]]*`, `.[^[:upper:]]*`, `.[^a-f]it`, `.[[.g.]]it`, `.[[=g=]]it`, `.gi[[:alpha:]]`, `.gi[^x]`, `.g[^x]t`;
  - from `src` and `src/sub`: `../*`, `../.[^.]*`, `../[.]git`, `../../*`, and the same through `cd` and `pushd`; also `cd src; cd ..; rm -rf *`;
  - with the option in the line: `shopt -s dotglob;`, `shopt -s globstar;`, `GLOBIGNORE=x;`, and `shopt -u dotglob;` (it asks whatever the line sets);
  - nested shells: `bash -c`, `bash -O dotglob -c`, `sh -c` and `eval`;
  - other removals: `find *`, `find .[^.]*`, `find [.]git`, `find * … -exec rm`, `rm *`, `rmdir *`, `shred -u *`, `unlink *`, `Remove-Item -Recurse -Force *`, `ri -r -fo *`;
  - absolute and indirect paths: `<proj>/*`, `<proj>/.[^.]*`, `src/../*`, `./src/../*`, `sudo rm -rf *`, `rm -rf src/* *`.
- *These ask under `**` and `*`:* 19 more spellings of the same act. They are `\rm`, `command rm`, `/bin/rm`, a redirect, a trailing `;`, `( )`, `{ ;}`, `if … fi`, `&`, `time`, `nohup`, `env -i`, `&&`, `||`, a pipe, a comment, `[,-.]git`, `./.[^.]*`, `.//*`, `*//objects` and a quoted `'*'`.
- *Through a link to the root* (`self -> .`), these ask: `rm -rf self/*`, `self/.[^.]*` and `cd self && rm -rf *`.
- *At a real linked-worktree root*, whose `.git` is a file, the forms ask and the proposal round-trips.
- *Two rows stay allowed, correctly:* `[+-/]git` and `[--/]git` are no glob to bash. The `/` breaks the bracket, and bash's `echo` leaves them literal under `dotglob`.
- *Under `delete **` at 3b0c652*, every row above was allowed except `.[f-h]it`, `.[!a-f]it` and `Remove-Item -Recurse -Force .*`, which `fnmatch` already matched.
- *Left outside the three options, and stated in the norm:* `extglob` and `nocaseglob` forms (§3, "stated limits").

**The Judge's proposal, in detail.**
- I fed 12 acts with no grant for the `.git`: `rm -rf *`, `.[^.]*`, `shopt -s dotglob; rm -rf *`, `GLOBIGNORE=x; rm -rf *`, `[.]git`, `????`, `*/objects`, `find * -delete`, `cd src && rm -rf ../*`, `.[[:alpha:]]*`, `Remove-Item -Recurse -Force *` and `*.*`.
- Each proposes `delete ** <proj>/.git/**`.
- I recorded each proposal exactly as given in four stores: session, repo, machine and a named file (JD-P, which QA-07 did not cover).
- Every act is then allowed. A session grant does not carry to a fresh session; the other three stores do. A neighbour act, `rm -rf ../out`, still asks.
- At a linked-worktree root the proposal is `delete ** <wt>/.git`, and it round-trips in the session and repo stores (rt8.py).

**The norm text, clause by clause.**
- **Item 1** (hooks.md §2's claim to list "each place"): "each" is gone ("the places known"). The list now names:
  - a glob's first wildcard part read wider than bash, and the rest of it not read;
  - a dot folder that the search skips under `dotglob` or `GLOBIGNORE`;
  - `nocaseglob` and `extglob`.

  Each is true of the code. **Met.**
- **Item 2** (judge.md §2's `.git` sentence): it now reads "a glob on the root whose first wildcard part could match `.git`", read as bash reads it with a leading-dot wildcard, the rest not read. **Met.**
  - Its examples hold: `*`, `[.]git`, `.*`, `.[^.]*`, `.[[:alpha:]]*`, `????`, `*/objects` and `*/build` ask.
  - Its counter-examples hold too: `build*`, `*.log`, `[!.]*` and `[^.]*` are allowed.
- **Checked true:**
  - "Not read: `nocaseglob`, under which `.G*` reaches the `.git`": bash shows it, and the guard allows it.
  - "`rm -rf !(src)` reads as the removal of a file named `!`": the reader's own segments show it.
  - The glob sentence (bash's reading or `fnmatch`'s; `[!…]` and `[^…]` negated; a range by code point; a class, `[=…=]`, `[.….]` or a reversed range read as any one character): true of `bracket()`.
  - "wider than bash and never narrower" holds for default options and `dotglob` on 12,000 random parts. It is not true for a non-C locale with `globasciiranges` off (§8).
  - "`rm -rf src/*` stays covered over `src/.cache/clone`": allowed.
  - "`judge.py check delete` … reads a glob as a plain name": `check delete '*'`, `'.[^.]*'`, `'[.]git'` and `'????'` exit 0, while `.git` and `.` exit 1.
- **Precision, not a defect:** the text names `extglob`'s `!(…)` and `@(…)`. `+(…)` and `?(…)` are cut at the parenthesis in the same way, and with `extglob` alone, no `dotglob`, `@(.git)`, `+(.git|x)`, `?(.)git` and `.@(git)` reach the `.git` (bash's `echo`).
- **Not met:** hooks.md's "stops after 3 seconds, one deadline for the whole line" (N26).

**N15, in detail.**
- The new picker picks a superset of the old one by construction:
  - old: `plain and fnmatch`;
  - new: `((plain or dot) and bash) or (plain and fnmatch)`.

  It changes nothing else.
- No compared row in any table went from ask to allow.
- Over a nested clone `nest/clone`, three rows go from allow to ask, because bash picks `nest`: N15's own `rm -rf [^v]*`, `[^sv]*` and `n[[:alpha:]]*`. `[!v]*` asked already.
- It is named in judge.md's glob sentence and in hooks.md's list.
- It is tested: `vendor/[^x]*` and `vendor/[[:alpha:]]*` go red under K3, K5 and K7, and `vendor/[!l]*` goes red under K6.

**The orchestrator's reading, in detail.**
- *Confirmed.* Under `**`, these stay allowed:
  - `rm -rf src/*`, `rm -rf src`, `find src -delete`, `cd src && rm -rf *`, and `rm -rf *` from `src`;
  - `build*`, `*.log`, `*.tmp`, `[!.]*`, `[^.]*`, `?????`, `*.[lt]*`, `*-*`, `b*`, `src/.[^.]*`, `.cache/*`, `.github`, `.gitignore`, `.g*ignore`, `.git?*` and `rm -f *.log`.

  Under none of the options does bash bring any of these 21 rows to the root's `.git`.
- *The qualifier.* A glob below the root can still, under `dotglob`, reach a repository nested in a dot folder below it: `rm -rf src/*` and `rm -rf src/[.]cache` over `src/.cache/clone` are allowed at both commits. judge.md and hooks.md state this. It is not the root's own `.git`, and the decision names only that.

**The backlog items, in detail.**
- Identical at both commits:
  - n14's 6 rows;
  - the ex rows for N3, N4, N7, N9 and R6, and the hz rows for D3;
  - the hz and ko rows for R3 and R4, and the eacces rows for N10 and N16;
  - n11 for N17, and gc for N18 and N19.
- N21 (`echo 'rm -rf .git' | bash`) and N23 (`eval true '&&' rm -rf .git`) are allowed at both.
- N24's forms are allowed at both: `l*/x`, `g*/objects`, `s*/.git`, `se?f/` and `[gs]*/`. `*/x` and `*/` now ask, a side effect toward asking.
- N25, re-run on a real submodule (`git -C .git/modules/sub reset --hard` under `discard **`): allowed at both.
- The files of D4, R1, R2 and R5 are untouched. N20 was not re-run on its own; the gc rows are identical.

## 3. Open defects, by severity

**N26: low. Introduced (`bash_pattern`, new in this attempt).** The bash reading of a glob part is a backtracking regular expression, and the search's 3 s deadline cannot interrupt it.
- *Setup:* fx8.py. `proj` holds `v/`, which holds one folder whose name is 120 × `a`. Session grant: `delete **`.
- *Steps:* hook-hazard.py fed on stdin (time7.py), PreToolUse Bash with cwd `proj`:
  - `rm -rf v/*a*a*a*b`;
  - `rm -rf v/*a*a*a*a*b`;
  - `rm -rf v/*a*a*a*a*a*b`.
- *Expected* (hooks.json `"timeout": 10`; hooks.md §2, "stops after 3 seconds, one deadline for the whole line"): an answer inside the budget.
- *Observed:*
  - 0.16 s, 1.04 s and 21.35 s at e35b22b, against 0.06–0.07 s at 3b0c652;
  - `picker` alone, in process: 7 wildcards over 120 characters took 355 s;
  - everyday shapes cost under 2 ms an entry: uuid, kebab and dotted names against `*-*-*-*.tmp`, `*.*.*.*.bak` and `*-*-*-*-*-*-x`.
- *Consequence:* the hook overruns its timeout, and by hooks.json the call is then blocked. It fails closed, provided the harness honours `onFailure` on a timeout (not verified here, §8). No act gets through.
- *Likelihood:* very low.
- *Cause (INFERRED, not the reported defect):* one `[\s\S]*` per wildcard under `fullmatch`. `fnmatch`'s own translation does not backtrack this way.

**N27: medium. Pre-existing:** allowed at 3b0c652, whose scripts are 1c4fed2's. Outside the unit's criteria, and not in the norm text. Whether a ledger line holds it is unknown to me (the ledger was not read). A brace glued to a word is cut at the brace, so the removal reads as the word's prefix.
- *Setup:* fx8.py, with `<F>/out/y` beside `proj`. Session grant: `delete **`.
- *Steps:* `rm -rf .g{i,}t`, `rm -rf src{,/../.git}`, `rm -rf src{,/../../out}` and `rm -rf x{,y}`.
- *Expected* (judge.md §2: a removal that names the `.git` asks, and `**` never reaches outside the repository): ask for the first three.
- *Observed:* allow at both commits.
  - The reader's segments are `rm -rf .gi` and `rm -rf src`.
  - bash's `echo` gives `.git .gt`, `src src/../.git` and `src src/../../out` (realpath `<F>/out`).
  - So the first two would delete the repository's `.git`, and the third a folder outside it (inferred; nothing was run).
  - `rm -rf {.git,x}` and `rm -rf .{git,x}` ask.
- *Likelihood:* low. `rm -rf build{,-old}` is a common idiom, but it harms only when the brace names the `.git` or climbs out.
- *Cause (INFERRED):* `guard_push.segments` splits at `{` (guard-push.py, outside the span).

**N28: medium. Pre-existing, with the same status as N27.** bash's `~+` (`$PWD`) and `~-` (`$OLDPWD`) are read as a folder named `~+` or `~-` inside the repository.
- *Setup:* as N27.
- *Steps:* `rm -rf ~+/.git`, `rm -rf ~+/`, `rm -rf ~+/.[^.]*`, and `cd <F>/out && cd <F>/proj && rm -rf ~-/*`.
- *Expected:* ask, for the `.git` and for a place outside.
- *Observed:* allow at both commits. In `proj`, bash's `echo` gives `~+/.git` → `<proj>/.git` and `~-/*` → `<F>/out/y`.
- *Likelihood:* very low as a spelling. But `~-` reaches wherever the shell last was, which in a persistent shell can be anywhere.
- *Cause (INFERRED):* `os.path.expanduser` in `resolve()` does not know `~+` or `~-`.

**Test gap K13: low. Introduced: a case the new reader lacks.** If `bracket()` stopped running a range and kept only its two ends, the suite would stay at 382/382, and these would turn from ask to allow:
- `rm -rf [#-0]git` and `rm -rf [*-0]git` at the root (bash under `dotglob` expands both to `.git`);
- `rm -rf [#-0]*`.

No case holds a range with the dot inside it.

**Process, not classified.** The change notes carry `retired_tests`, which the dv.build shape refuses (above).

**Stated limits, pre-existing, not defects against the text.** Each is allowed at both commits under `delete **`. Whether any joins the rule is the Regent's call.
- *`extglob`:*
  - `@(.git)`, `+(.git|x)`, `?(.)git` and `.@(git)` delete the `.git` with `extglob` alone;
  - `!(src)` deletes it with `dotglob` too.
- *`nocaseglob`:* `.G*` and `.GI[T]`.
- *A repository nested in a dot folder below, under `dotglob` or `GLOBIGNORE`:* `rm -rf src/*` and `src/[.]cache` over `src/.cache/clone`.
- *N24's class* (a link to the `.git` or the root, matched by a wildcard): `g*/objects`, `s*/.git`, `se?f/` and `[gs]*/`.

**Still open and unchanged, as the Regent decided:** N3, N4, N7, N9, N10, N14, N16–N21, N23–N25, R6, D3, D4 and R1–R5.

**Seen in passing.**
- Every root `rm -rf *` under a grant now proposes `<proj>/.git/**` as well. The known cut of the ask's reason at 600 characters (it has a ledger line) therefore meets that path more often.
- The cut fails closed.

## 4. Residual risk and coverage gaps

- **The `.git` rule is whole for what the reader reads.** What bash reads otherwise still deletes the repository's history under a `**` grant:
  - `extglob` (with `extglob` alone, `@(.git)` is enough);
  - `nocaseglob`;
  - a glued brace (N27);
  - `~+` (N28);
  - a link matched by a wildcard (N24).

  N27 and N28 need no glob option at all, and N27 and N28's `~-` also reach outside the repository.
- **Tests that would miss a regression** (the code is right today):
  - **K13:** a range holding the dot (above);
  - H12, J6, J7 and J12 still fail toward allowing (N14's unit).
- **Cases to add**, each to be seen red under its mutation:
  - "a range that holds the dot asks at the root: `rm -rf [#-0]git`" (K13);
  - with N26's fix, a timed case: "a glob with many wildcards answers inside the deadline".
- **Platform skip.** Where a symbolic link cannot be made, the new G11 cases print one line and do not run, and the count drops below 382 with nothing failing.
- **Verification cost.**
  - One glob part now has two readings, `bash_pattern` and `fnmatch`. K4 shows the `fnmatch` half has no case and adds only over-asks.
  - Object Calisthenics rule 3 is half paid. The bash reading is one function, but the tokenizer cuts braces and extglob before the function sees them (N27).

## 5. The hook's budget

Measured end to end on the stdin wire (a real process, Python start-up included), under `delete **`, warm cache, 3 runs each:

| Tree (empty files, in a git repository) | 3b0c652 | e35b22b |
|---|---|---|
| 26,064 folders, 208,512 files: `rm -rf *`, `rm -rf .`, `git clean -fdx`, `git clean -ffdx`, `find . -delete`, `rm -rf t`, `rm -rf t/*` | 0.39–0.56 s | 0.41–0.57 s (`rm -rf *` now asks) |
| the same, four removals in one line | 0.62–0.65 s | 0.62–0.72 s |
| `proj/v` holding one folder named 120 × `a`: `rm -rf v/*a*a*a*b`, `…*a*b`, `…*a*a*b` | 0.06–0.07 s | 0.16 s, 1.04 s, **21.35 s** |

- The 150,000-folder, 1.5 M-file tree was not re-measured. The search loop is unchanged, and the picker runs only on the named folder's own entries.
- hooks.json is unchanged: Bash and PowerShell, `"timeout": 10`, `"onFailure": "block"`.

## 6. Version verdict: BREAK

This covers the increment 3b0c652..e35b22b.

**Earlier behaviour changed, by the Regent's glob-options decision:**
- `delete **`, and every relative glob, no longer cover a root glob that could reach the `.git` under `dotglob`, `GLOBIGNORE` or `globstar`. Examples: `rm -rf *`, `*.*`, `?*`, `*t`, `[.]git`, `????`, `*/objects`, `*/build`, `find * -delete`, `rm *`, `rmdir *`, `Remove-Item -Recurse -Force *`, and the same from below through `../`.
- In the nested search, the bash reading picks more: N15's `[^…]`, classes and reversed ranges now ask over a nested repository.
- One inherited allow case is retired, with its reason recorded.

**Consumers:**
- every `delete **` and relative-glob row in the session, repo (JD.md), machine and named-file stores;
- workflows that run `rm -rf *`, `rm -rf *.*` or `find * -delete` at a root under a grant;
- the Judge's pop-up, which now proposes `<proj>/.git/**` for them;
- callers of `judge.py check delete`, which reads a glob as a plain name. `check delete '*'` exits 0 where the guard asks, as judge.md now states;
- readers of judge.md §2 and hooks.md §2.

**The correction part.**
- N22 is closed.
- PO "See first" items 1 and 2 are fixed in the text.
- G6's, G11's and N22's cases are added; they are coverage only.

**Version number.** `.claude-plugin/plugin.json` and `registry.json` still say 3.3. The move to 4.0 for this line's break is the PO's close step, outside this span.

## 7. Not covered

- **zsh** (not installed), **Windows and macOS** (their `nt` branches, PowerShell's own `*` on Windows, and a case-folding `.GIT`).
- **bash other than 5.2.21:** for example bash 3.2 or 4.x, where `.*` matches `..` and ranges follow the locale's collation.
- **Locales other than C and C.utf8**, and `globasciiranges` off.
- **A live Claude Code session:**
  - whether its shell snapshot sets `dotglob`, `extglob`, `nocaseglob` or `GLOBIGNORE`;
  - whether a hook timeout really blocks the call (N26's consequence rests on it).
- **An unprivileged user**, **Python 3.8–3.10**, and **git versions other than 2.43**.
- **The budget beyond this container:** a cold cache, network file systems, slower machines, and the 1.5 M-file tree.
- **The removals themselves.** Reach was shown by bash's `echo`/`printf`, `realpath` and `git rev-parse`.
- **Glob options not fed:** `failglob`, `nullglob`, and `globskipdots` off.
- **Acts that take the `.git` away without a removal:** `mv`, redirects, `truncate`, `git gc --prune`, `update-ref -d` and `reflog expire`.
- **Other acts that reach nested repositories:** `git rm -r`, `rsync --delete`, `submodule deinit` and `worktree remove`.
- **hook-judge's pop-up**, beyond its own self-test.
- **CI for e35b22b** (only the local gate was given).
- **`touched_phases`.**
- **The ledger:** whether N26, N27, N28 and K13 already have lines.
- **The backlog items**, beyond confirming they are unchanged.

## 8. Assumptions (TEAM §7.5)

- **Shell.**
  - Assumption: the agent's Bash is bash 5.x with `globasciiranges` and `globskipdots` on, as shipped.
  - If false: a range read by collation can match the `.git` where the reader's code-point range does not (for example `.[F-G]it` in en_US), and "never narrower" fails.
  - Validated by: nothing. Only C locales are installed here.
- **Timeout.**
  - Assumption: Claude Code blocks a PreToolUse call whose hook overruns its `"timeout": 10` (`"onFailure": "block"`).
  - If false: N26 is a way past the guard, not a blocked call.
  - Validated by: nothing here (no live session).
- **git clean's reach.**
  - Assumption: git's dry run with the same flags shows what the act removes, as at QA-07.
  - Validated by: a real run, which the packet forbids.

## 9. Verifiability line

**Signed for the criteria as written, with residual risk:** N26 (low, introduced), the K13 case gap (low, introduced), N27 and N28 (medium, pre-existing), and the stated limits (`extglob`, `nocaseglob`, the dot folder below the root, N24).
- Every criterion is met except two, both partially met and both through N26: the norm text's three-second sentence, and the budget.
- Nothing above low is introduced, and no compared row changed toward allowing.
- I do not declare the residue acceptable (QA §2). N27 and N28 risk losing data, the `.git` or a folder outside the repository, under a `**` grant, with no ledger line known to me. So they go to the Regent (QA §12).
ARTEFACT>>>

**Escalation (TEAM §7.8)**
- **Trigger:** the line passes its criteria apart from N26 (low), and introduces nothing above low. But two pre-existing silent allows found in this pass risk losing data (QA §12):
  - **N27:** `rm -rf .g{i,}t` and `rm -rf src{,/../.git}` delete the `.git` under `delete **`, and `rm -rf src{,/../../out}` deletes outside the repository.
  - **N28:** `rm -rf ~+/.git` deletes the `.git`, and `rm -rf ~-/*` deletes wherever the shell last was.
  - Neither is in the norm text, and I do not know whether a ledger line holds either.
- **Unresolved questions:**
  1. Does N26 go back to DV now, or to the backlog beside the hook's other budget items?
  2. Where do N27, N28 and K13 go?
  3. Does the glob-options rule extend to `extglob` (alone it reaches the `.git` through `@(.git)`) and to `nocaseglob`?
- **Evidence:**
  - The risk opinion, §1–§5.
  - Probes in /tmp/claude-0/-home-user-regency/dc20ab22-eaa8-5c2e-958b-8e9e75950e62/scratchpad/qa8/bin/: fx8.py, probe8.py, mutate8.py, rt8.py, diff8.py, diff8-old.py, fuzz8.py, reg8.sh, suite8.sh.
  - Line files and outputs in /tmp/claude-0/-home-user-regency/dc20ab22-eaa8-5c2e-958b-8e9e75950e62/scratchpad/qa8/:
    - lines8.txt, lines8b.txt to lines8e.txt, lines8l.txt, lk.txt, par.txt, rng.txt, n5-lines.txt, n15-lines.txt and n25.txt;
    - out8-*.txt, out8b-*.txt, outl-*.txt, git-a-*.txt, n11-*.txt, gc-*.txt, n14-*.txt, ea-*.txt, reg-*/, labels-*.txt, suite-*.txt, mut-e35.txt, mut-hyb.txt, doctor-mine.txt and doctor-3b0c652.txt.
- **What I did:**
  - ran the full suite at both commits in two environments, and the three changed self-tests on three Pythons;
  - re-ran doctor at both commits in a clone;
  - ran 57 mutations on e35b22b, plus G6 and G11 on attempt 7's code with attempt 8's tests;
  - re-ran every QA-03 to QA-07 probe;
  - probed about 170 lines under up to seven grants;
  - round-tripped the Judge's proposal in four stores and at a worktree root;
  - compared 12,000 random glob parts with bash's own expansion;
  - measured the budget.
- **Risk:** under a `delete **` grant, N27 and N28 delete the repository's `.git` or a folder outside it, silently. N26 holds the hook for 21 s on a pathological glob.
- **Decision needed from the Regent (one of):**
  - **A. Accept the line.** Record N26 and K13's case in guards-followups, and N27 and N28 in shell-reading-model. Ratify the norm text once hooks.md's three-second sentence states what the code does, for example "a glob's part is read before the deadline is checked".
  - **B. Return to DV for a ninth attempt (the Regent's word only):** N26 (bound the bash reading), K13's case and the sentence, and N27 and N28 if the Regent places them in this unit.
  - **C. Hold on plumbing** until A or B.

EVENT VALIDATION_PASSED grant-latest QA risk-opinion
EVENT ESCALATION_STARTED grant-latest QA hazard-shell-expansion-reading

suba-validator envelope. Return gate, run over this whole message at aeb08d4:
- `returns.py check --stage qa.verify`: "shape holds", exit 0.
- `returns.py check --suba suba-validator`: exit 1, one finding: "unit: 'grant-latest' does not match ^M\d{2}(\.S\d{2}(\.T\d{2})?)?( \[F[0-6](–F[0-6])?\])?$".

The packet names the unit `grant-latest`, and I may not invent an M-id. This is a process conflict for the orchestrator and the PO, of the same kind as `retired_tests`. Every other envelope field passed the check.

```json
{
  "envelope": 1,
  "suba": "suba-validator",
  "via": "owner",
  "unit": "grant-latest",
  "gov": {
    "order": "G1",
    "mode": "self",
    "element": "action",
    "from": "QA",
    "to": "QA",
    "key": "hazard-shell-expansion-reading",
    "ask": "sign the verifiability line of grant-latest attempt 8 with residual risk, and send to the Regent the two pre-existing data-loss residues found in this pass (a glued brace, bash's ~+ and ~-) with the budget overrun the new reader introduces"
  },
  "body": {
    "verdicts": [
      {"criterion": "the Regent: every removal whose glob on the root could reach the .git under dotglob, GLOBIGNORE or globstar asks under ** and every relative glob, rm -rf * included, whether or not the line sets an option", "verdict": "MET", "evidence": ["80 root-glob rows under seven grants: 78 ask under all seven, 75 of them allowed under ** at 3b0c652; the other 2 are no glob to bash", "19 more spellings of rm -rf * ask; root through a link and a linked-worktree root ask", "12,000 random glob parts: bash never picks an entry the reader does not, no option or dotglob, against 74 parts at 3b0c652", "extglob and nocaseglob forms stay allowed, stated in the norm as not read"]},
      {"criterion": "the Judge proposes the .git as its own place, and granting that covers the act", "verdict": "MET", "evidence": ["12 acts propose delete ** <proj>/.git/**; granted as proposed in session, repo, machine and a named file: allowed, a fresh session only for the last three, neighbour rm -rf ../out still asks", "at a real linked-worktree root: delete ** <wt>/.git, round trip in session and repo"]},
      {"criterion": "G6's, G11's and N22's cases go in, each red under its mutation", "verdict": "MET", "evidence": ["labels as QA-07 wrote them", "e35b22b: G6 turns 4 cases red, G11 2, K3, K5 and K6 turn N22's red", "attempt 7's code with attempt 8's tests: N22's case red before the fix; G6's and G11's green, and red under their mutations"]},
      {"criterion": "judge.md section 2 and hooks.md section 2 state what the code does and promise nothing more, against the PO's See-first items 1 and 2", "verdict": "PARTIALLY MET", "evidence": ["item 1: 'each' dropped; the list names the first part read wider than bash, the dot folder skipped under dotglob or GLOBIGNORE, nocaseglob and extglob", "item 2: the .git sentence reads the first wildcard part as bash does; its examples and counter-examples hold", "every new clause true of the code, judge.py check's plain-name reading included", "not met: hooks.md's 'stops after 3 seconds, one deadline for the whole line' against 21.35 s on one glob (N26)"]},
      {"criterion": "N15 may move only toward asking, and only where named and tested", "verdict": "MET", "evidence": ["the new picker is a superset of the old by construction; no compared row moved from ask to allow", "[^v]*, [^sv]*, n[[:alpha:]]* allow to ask over a nested clone", "named in judge.md and hooks.md; vendor/[^x]* and vendor/[[:alpha:]]* red under K3, K5 and K7, vendor/[!l]* under K6"]},
      {"criterion": "the orchestrator's reading: src/*, src, find src -delete, cd src && rm -rf * stay covered; a root glob no option brings to .git (build*, *.log) stays covered", "verdict": "MET", "evidence": ["21 rows allowed under ** at both commits; bash reaches no .git with any under any option", "qualifier: under dotglob, src/* and src/[.]cache still reach a repository nested in src/.cache, allowed and stated"]},
      {"criterion": "what attempts 4 to 7 fixed keeps its verdict: D1, D2, N1, N2, N5's six steps, N8, N11, N12, N13 and attempt 7's .git rule", "verdict": "MET", "evidence": ["hz, ex, cdl, sib, stack, n11 and gc rows identical at both commits", "git-lines-a: 9 rows allow to ask, none the other way", "N5: only rm -rf * changes, allow to ask by the decision"]},
      {"criterion": "N3, N4, N7, N9, N10, N14, N16-N21, N23-N25, R6, D3, D4, R1-R5 not fixed and not made worse", "verdict": "MET", "evidence": ["n14, ex, hz, ko, eacces, n11 and gc rows identical", "N21, N23, N24 and N25 rows allowed at both, N25 on a real submodule", "files of D4, R1, R2 and R5 untouched"]},
      {"criterion": "criticality high: no open defect above low introduced by the unit", "verdict": "MET", "evidence": ["introduced: N26 (low) and the K13 case gap (low)", "N27 and N28 allowed at 3b0c652 too"]},
      {"criterion": "regression: the line as QA-07 verified it still holds except where the decision changes it; the inherited suite is no worse", "verdict": "MET", "evidence": ["33 self-tests green at both commits in two environments; 3.11 and 3.12 green; doctor 0 FAIL, 30 WARN at both", "35 labels added, 1 retired with its reason recorded; no other label lost"]},
      {"criterion": "the hook's budget: timeout 10 s, onFailure block", "verdict": "PARTIALLY MET", "evidence": ["hooks.json unchanged for Bash and PowerShell", "208,512 files: 0.41-0.57 s at e35b22b against 0.39-0.56 s at 3b0c652", "not met: rm -rf v/*a*a*a*a*a*b over a 120-character name, 21.35 s at e35b22b against 0.07 s (N26)"]}
    ],
    "risk": {
      "measured": [
        {"surface": "a glob with many wildcards read by bash_pattern (N26)", "consequence": "the hook overruns its 10 s timeout; the call is blocked if the harness honours onFailure", "likelihood": "very low: everyday globs cost under 2 ms an entry", "detectability": "a stalled tool call", "uncertainty": "the harness's behaviour on a hook timeout, not seen here"},
        {"surface": "a brace glued to a word, cut at the brace by the tokenizer (N27)", "consequence": "the repository's .git, or a folder outside it, deleted under delete **", "likelihood": "low: the idiom is common, the harmful form is not", "detectability": "none at the time: the guard is silent", "uncertainty": "whether agents write it against .git or outside"},
        {"surface": "bash's ~+ and ~- read as folders inside the repository (N28)", "consequence": "the .git, or wherever the shell last was, deleted under delete **", "likelihood": "very low as a spelling", "detectability": "none at the time", "uncertainty": "OLDPWD in a persistent agent shell"}
      ],
      "missing": []
    },
    "findings": [
      {"key": "norm-text-promise", "status": "new", "baseline": "3b0c652 on the same fixture: 0.07 s; e35b22b 21.35 s", "type": "claim not met: the stated 3 s search deadline and the 10 s budget do not bound the new glob reading", "severity_input": "low: fails closed by hooks.json, pathological glob only (N26)", "priority": "the Regent's: this attempt or the backlog", "acts_next": "RGN"},
      {"key": "hazard-shell-expansion-reading", "status": "recurring", "baseline": "3b0c652 and e35b22b alike on fx8 with delete **", "type": "guard blind spot: bash expansions the reader does not read (a glued brace, ~+ and ~-), the class of N21 and N23", "severity_input": "medium: the .git or a folder outside deleted silently under **, low likelihood (N27, N28)", "priority": "the Regent's: backlog or a later unit", "acts_next": "RGN"},
      {"key": "test-gap-glob-range", "status": "new", "baseline": "mutation K13 on e35b22b: 382/382 while [#-0]git turns to allow", "type": "test gap: no case for a bracket range holding the dot", "severity_input": "low: fails toward allowing, a contrived spelling", "priority": "with N26's fix or the next unit on hook-hazard.py", "acts_next": "DV"}
    ],
    "not_covered": ["zsh", "Windows and macOS, and a case-folding .GIT", "bash other than 5.2.21, locales other than C, globasciiranges off", "a live Claude Code session's glob options and its handling of a hook timeout", "an unprivileged user", "Python 3.8 to 3.10", "git versions other than 2.43", "the budget on a cold cache, network file systems, slower machines and the 1.5 M-file tree", "the removals themselves (bash's echo stands for them)", "failglob, nullglob, globskipdots off", "acts that take the .git away without a removal", "git rm -r, rsync --delete, submodule deinit, worktree remove", "hook-judge's pop-up beyond its self-test", "CI for e35b22b", "touched_phases", "the ledger"],
    "ambiguities": []
  },
  "doubts": [
    {"doubt": "Does the glob-options rule extend to extglob, which alone reaches the .git through @(.git), and to nocaseglob (yes), or stay at dotglob, GLOBIGNORE and globstar (no)?", "key": "gap-extglob-scope", "decides": "RGN"},
    {"doubt": "Do N26 and the three-second sentence go back to DV in this attempt (yes), or to the backlog with the norm sentence reworded (no)?", "key": "gap-residue-disposal", "decides": "RGN"}
  ],
  "artefacts": ["risk-opinion"],
  "terminal": {"state": "ESCALATED", "why": "the line passes its criteria with nothing above low introduced, but two pre-existing data-loss allows found in this pass (N27, N28) and the low budget overrun the new reader introduces (N26) need the Regent's disposal"}
}
```

Terminal state: **ESCALATED**. The line passes its criteria as written and introduces nothing above low. But this pass found two pre-existing silent allows that delete the `.git` or a folder outside the repository under `**` (N27, N28). The new reader also introduces a low budget overrun (N26). The line is past T4, so only the Regent can dispose of them (QA §12).