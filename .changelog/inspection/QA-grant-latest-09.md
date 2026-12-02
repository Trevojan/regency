I sign the verifiability line for attempt 9's criteria, with residual risk. Terminal state: **SUCCESS**.

**What is met.** All three of the Regent's decisions:
- **N26:** bash's reading of a glob part now answers inside the deadline. On N26's own steps, 527ee2b takes 0.06–0.10 s against 19.83 s at 55dda05. Its timed case is green, and red at 18.22 s under its mutation.
- **K13's case** is in, with the Regent's exact wording, and red under its mutation.
- **hooks.md's three-second sentence** now states what the code does, and nothing in either §2 promises more.

Nothing that attempts 4 to 8 fixed moved, and no backlog item moved. The new reading matches attempt 8's on 2,000,000 random part-name pairs.

**What is partly met: the hook's budget, on Python 3.8.** The README names 3.8 as its floor. On 3.8, the other half of the glob reading (Python's `fnmatch`) still backtracks, so seven wildcards hold the hook past 60 s (**N29**, low).
- This came in earlier in the unit, not in this attempt: 3b0c652 behaves the same on 3.8.
- On 3.8 the inherited suite is also not green, identically at 55dda05 (**N30**, low). That masks N29 there.

**Two test gaps, introduced (K14, K15, low).** The new matcher has no case that places a middle wildcard run (`*g*`) or a last one (`*t`) against the `.git`. The code is correct today, but either mutation turns asks into allows with the suite still green.

Version verdict: **break**, narrow and as the Regent decided. The only earlier behaviour that changed is that a glob part over 4,096 characters is no longer read, so the act asks where it was allowed.

Repository: plumbing at d222eba, a descendant of 527ee2b that adds only a ledger change. I wrote, staged, stashed and committed nothing in /home/user/regency, and the tree is clean. The gated text below is also at /tmp/claude-0/-home-user-regency/dc20ab22-eaa8-5c2e-958b-8e9e75950e62/scratchpad/qa9/message.md (`returns.py check --stage qa.verify`: shape holds; `returns.py envelopes`: shape holds).

<<<ARTEFACT risk-opinion
# Risk opinion: unit grant-latest, QA verify, attempt 9

**Verdict in one line.** The Regent's three decisions are met. The bash reading of a glob part now answers inside the deadline whatever the glob, and moves no verdict toward allowing. K13's case is in. hooks.md §2's deadline sentence states what the code does. The two new cases each go red under their own mutation, and nothing of attempts 4 to 8 or of the backlog moved.

One criterion is only partially met: the hook's budget. On Python 3.8, which the README names as its floor, the `fnmatch` half of the same reading still backtracks, and N26's shape holds the hook past 60 s (**N29**, low). N29 came in earlier in the unit, not in this attempt. Two low test gaps are introduced with the new matcher (**K14**, **K15**). Line signed for the criteria as written, with residual risk. Version verdict: **break** (narrow, as decided).

**What was tested.**
- Branch plumbing at d222eba, a descendant of 527ee2b. `git diff 527ee2b d222eba` touches only `.shortcuts/.virtual/ongoing.json`, so the code under test is 527ee2b's.
- The change is `git diff 55dda05 527ee2b`, byte-identical to dv-guards9.diff. It touches three files, all in the span: hook-hazard.py, hooks.md and judge.md. judge.py is untouched, and the surface diff (registry.json, hooks.json) is empty.
- e35b22b..55dda05 touches only `.changelog/` and the ledger, so 55dda05 carries the code QA-08 verified. It is the regression baseline.

**What I read.** qa.md; QA.md with §19; TEAM.md §3 and §7; packets.md §2 row QA; conventions.md §1, §2, §8 and §13; ALIGNMENT.md §1–§2; the suba-validator spine; QA-grant-latest-08.md and the QA-03 to QA-08 probe folders; the four inputs; file contents at 55dda05, 527ee2b and, for dating only, 3b0c652, 40e1982 and 954e691. Not read: git log or commit messages, CHECKPOINT, HISTORY, the ledger, and any other file in the scratch folder. I received no reasoning in any form.

**Change notes, checked against the diff.**
- `touched_paths` matches the diff, and `surface_changed: false` matches the empty surface diff. A rollback is named.
- The seven `new_tests` entries are exactly the seven labels added (runtime label comparison, §1).
- `touched_phases` was not checked.
- `returns.py check --stage dv.build` on the notes alone returns "no terminal state". That field belongs to the rest of DV's return, which was withheld from me, so this is not a defect in the increment.

**Environment.**
- Linux container, run as root: bash 5.2.21, git 2.43.0. CPython 3.13.18, 3.12.3 and 3.11.18 are installed; I installed 3.10.20 and 3.8.20 into my scratch folder with uv. Locales: C, C.utf8 and POSIX only.
- Probes ran on `git archive` exports in my scratch folder, with TMPDIR and HOME pointed there. Hook events went in on stdin (a real process) or through `respond`.
- Nothing was removed for real. bash's `echo` stood in for reach.
- I wrote, staged, stashed and committed nothing in /home/user/regency. The working tree is clean.

**Criticality.** High (the Regent): no open defect above low introduced by the unit.

## 1. Gate and inherited suite

| Check | Result |
|---|---|
| doctor and `build.py --check` at 527ee2b and 55dda05, re-run by QA in throwaway clones | 0 FAIL, 30 WARN, HEALTHY, "build: up to date" at both. The lines are identical, and they match gate-guards9-local.txt |
| CI | `gh api …/commits/527ee2b…/check-runs`: `doctor completed success` |
| the 33 self-tests doctor runs, at both commits, in the session environment and in a cleared one | 33/33 rc=0 in all four runs. hook-hazard goes from 382 to 389; every other count is unchanged (judge 91, hook-judge 10) |
| hook-hazard, judge and hook-judge on 3.10, 3.11 and 3.12 | 389/389, 91/91 and 10/10 |
| the same on 3.8.20 | hook-hazard crashes (`re.error: bad character range z-a`) and judge is 88/91, **identical at 55dda05** (N30, pre-existing) |
| labels of hook-hazard, judge, hook-judge, hook-verbs and hook-refs, compared at runtime | 7 added, all in hook-hazard; none lost or changed (the other differences are temporary paths). guard-push reports through its own table and was compared by its tail only |
| 17 mutations on 527ee2b, each in a fresh copy (§3) | 13 turn a case red. 4 turn nothing red: T7 and T11 fail toward allowing (K14, K15); T10 and T13 fail toward asking only |
| differential: the new reading against attempt 8's regex, 80,000 random parts (two seeds) × 25 random names | 0 differences in bracket text (the dead-end memo reads every bracket as before), and 0 match differences over 2,000,000 pairs |
| differential: picker against bash's own expansion (QA-08's diff8.py), 2 × 6,000 parts | bash never picks an entry the reader does not, with no option set or under `dotglob`. The reader picks more in 50–55 of every 6,000, as at QA-08 |
| 200,000 random parts through picker (fuzz8.py) | no exception |

## 2. Verdict per criterion

| Criterion | Verdict | Evidence |
|---|---|---|
| **N26** (the Regent): the bash reading of a glob part answers inside the hook's budget whatever the glob; no verdict moves toward allowing; where the reading cannot finish, the act asks | **MET** | On the stdin wire, fx8 plus `v/` holding a folder named 120 × `a`, under `delete **`: `rm -rf v/*a*a*a*b`, `…*a*b`, `…*a*a*b` take 0.10 s, 0.09 s, 0.06 s at 527ee2b on 3.13, against 0.10 s, 1.02 s, 19.83 s at 55dda05; on 3.10, 0.18–0.22 s against 19.08 s. Adversarial parts of up to 4,096 characters (`[`×4096, `[!`×2048, `[[:`×1365, `*a`×2048 and 15 more): one read ≤ 0.02 s, and one name match ≤ 0.45 s on 3.10 and 3.13. Ten distinct 4,096-character parts in one line: 3.10–3.16 s and ask, against 55.7 s, 58.5 s and past 60 s at 55dda05. Toward allowing: nothing (§1 differentials; every compared row identical, §2 below). Cannot finish: the cases and rows below ask ("No script can tell") |
| N26's timed case, red under its mutation | **MET** | "a glob with many wildcards answers inside the deadline: rm -rf v/*a*a*a*a*a*b" is green at 0.00 s on 3.13 and 3.10. With the backtracking `[\s\S]*` reading restored (N26m) it is red at 18.22 s. It is also red on 3.8 (4.44–4.91 s; N29) |
| **K13's case** (the Regent's words): "a range that holds the dot asks at the root: rm -rf [#-0]git" | **MET** | The label is verbatim, in own_git_cases. It is red under QA-08's K13 mutation (a range keeps its ends only): 388/389 |
| **The norm text**: hooks.md §2's three-second sentence states what the code does; nothing in judge.md §2 or hooks.md §2 promises more | **MET** (two precision notes) | Clause by clause below. QA-08's "stops after 3 seconds" is gone, and no other copy of it is left in the export |
| **What attempts 4 to 8 fixed keeps its verdict** (D1, D2, N1, N2, N5's six steps, N8, N11, N12, N13, the `.git` rule, attempt 8's glob-options rule with G6's, G11's and N22's cases) | **MET** | At both commits, identical: QA-05's hz 16, ko 7, ex 58, sib 8, stack 2 and cdl 7 rows; QA-06's n11 196, n14 24 and gc 42 rows; QA-07's git-lines-a 492 rows (82 × 6 grants); and QA-08's lines8, 8b–8e, 8l, lk, rng, par and n5 files (190 rows × 7 grants). The Judge's `.git` proposal round-trips (rt8.py: session, repo, machine and named-file stores, plus a linked-worktree root: 60 rows identical). G6's, G11's and N22's labels are green |
| **Backlog not fixed and not made worse**: N3, N4, N7, N9, N10, N14–N21, N23–N25, N27, N28, R6, D3, D4, R1–R5 | **MET** | Identical at both commits: N27 (`.g{i,}t`, `src{,/../.git}`, `src{,/../../out}`) and N28 (`~+/.git`, `~+/`, `~+/.[^.]*`, `~-/*`), all allowed under `**`; `extglob` `@(.git)` and `nocaseglob` `.G*`, allowed (stated limits); N21 and N23 allowed; N25 on a real submodule allowed under `discard **`; N24 rows (lines8l); the ex, hz and ko rows; n14 and gc; the eacces/eacces5 simulations (10 rows, N10 and N16). The files of D4, R1, R2 and R5 are untouched |
| **Regression**: the line as QA-08 verified it still holds, except where 2 changes it on purpose; the inherited suite is no worse | **MET** | §1. Rows that changed: none in any inherited table. In new rows, only a glob part over 4,096 characters moves, allow → ask: `rm -rf src/<4,097 × [>`, `rm -f <4,097 × [>` and `rm -rf <4,097 × [>` under `delete **`, and the first also under `src/**` |
| **The hook's budget**: hooks.json runs hook-hazard.py with `"timeout": 10`, `"onFailure": "block"` | **PARTIALLY MET** | hooks.json is unchanged. On 3.10–3.13, every shape tried stays well inside 10 s (above). On the 26,064-folder, 208,512-file tree, single removals take 0.37–0.49 s at 527ee2b against 0.37–0.53 s at 55dda05, and four in one line 1.37–1.48 s against 1.42–1.52 s. Twelve searches in one line exhaust the deadline at 3.06–3.12 s and ask. **Not met on Python 3.8**, the README's floor: `rm -rf v/*a*a*a*a*a*a*b` is killed at 60 s (N29) |
| **Criticality high**: no open defect above low introduced by the unit | **MET** | N29 is low and came in earlier in the unit. K14 and K15 are low test gaps introduced here. N30 is low and pre-existing. Nothing moved toward allowing |

**The norm text, clause by clause** (hooks.md §2, judge.md §2 at 527ee2b):
- "It and the reading of a glob's part share one deadline for the whole line": **true**. `respond` sets one deadline, and `acts`, `reached`, `own_git` and `picker` carry it, nested shells included.
  - *Precision note.* "3 seconds from when the hook starts on the line" is true if it means when the hook starts reading the line. The clock starts in `respond()`, after interpreter start-up and imports (the wire's total stays 0.05–0.2 s above the deadline).
- "checked before each folder is listed": **true** (`repositories_below`).
- "before each part is read": **true** (`picker` → `in_time`). Mutation T2 turns its case red.
- "and before each name is matched against it": **true** (`picks` → `in_time`). Mutation T1 turns its case red.
- "what runs between two checks (listing one folder, reading one part, matching one name) runs on past it": **true**. Measured overrun: ≤ 0.45 s on 3.10–3.13.
  - *Precision note.* The text bounds nothing more, and so promises nothing false on 3.8, where one name match runs on for more than 30 s (N29).
- "bash's reading of a part does not backtrack": **true** (`bash_matches`, fixed-width runs placed leftmost; N26m restores backtracking and turns its case red). The text says nothing of `fnmatch`'s reading, which picker also runs.
- "a part longer than 4,096 characters is not read": **true** (`len(part) > PART_READ`). Mutation T3 turns its case red, and a part of 4,095 characters is read.
- "A search or a reading that runs out, and a part too long to read, place nothing, so the act asks": **true** where a reading is needed (a recursive removal, or a glob on the root). T5 and T6 turn their cases red. A non-recursive glob below the root is placed by its literal folder and never read, which needs no reading.
- judge.md: "one that runs past the line's 3 seconds places nothing, so the act asks, as does a glob whose part is not read by then or is longer than 4,096 characters": **true**, as above.
- The rest of both §2s is unchanged in text, and every compared row is identical, so QA-08's clause checks stand.

## 3. Mutations (527ee2b, each in a fresh copy; hook-hazard self-test)

| Id | Mutation | Result |
|---|---|---|
| N26m | backtracking bash reading restored (one `[\s\S]*` per `*`, fullmatch) | red: the timed case, 18.22 s |
| K13 | a range keeps its ends only | red: `[#-0]git` |
| T1 | no deadline check per name | red: "stops at the deadline between two names" |
| T2 | no deadline check before the read | red: "not read once the line's deadline has passed" |
| T3 | no 4,096 cap | red: "longer than 4096 … not read" |
| T4 | dead-end memo off | red: the 4,095-character case, 5.49 s |
| T5 | own_git: out of time read as not reaching | red: `rm -f x*` |
| T6 | reached: out of time read as nothing found | red: the long-part case |
| T8 | `need >= len` | red: 5 cases |
| T9 | head run not checked | red: 4 cases |
| T12 | bash half always False | red: 22 cases |
| T14 | `?` reads as nothing | red: `????` |
| T15 | `in_time` never raises | red: 3 cases |
| **T7** | a middle run tried only where the previous run ends (narrower) | **nothing red.** `rm -rf *g*`, `*i*`, `*[i]*` and `find *g* -delete` turn from ask to allow under `delete **`; bash under `dotglob` expands each to include `.git` (K14) |
| **T11** | the last run anchored where the head ends (narrower) | **nothing red.** `rm -rf *t`, `*it`, `?*t` and `*g?t` turn from ask to allow (K15) |
| T10, T13 | the last run anywhere after, or a middle run unbounded on the right (wider) | nothing red; these fail toward asking only |

## 4. Open defects, by severity

**N29: low. Introduced in the unit, not in this attempt.**
- *What:* on Python 3.8, `fnmatch`'s half of the glob reading backtracks, and N26's shape still holds the hook past its 10 s timeout.
- *Setup:* fx8.py with links, plus `proj/v/<120 × a>`. Session grant `delete **` (sid a). CPython 3.8.20 as the hook's `python`.
- *Steps:* feed hook-hazard.py on stdin (PreToolUse, Bash, cwd `proj`): `rm -rf v/*a*a*a*a*a*b`, then `rm -rf v/*a*a*a*a*a*a*b`.
- *Expected* (hooks.json `"timeout": 10`; the Regent: "where the reading cannot finish, the act asks"): an answer inside the budget.
- *Observed:*
  - 4.37 s and then killed at 60 s (TIMEOUT) at 527ee2b;
  - 25.12 s and 60 s+ at 55dda05; 4.84 s and 60 s+ at 3b0c652;
  - on 3.10 and 3.13 at 527ee2b: 0.06–0.20 s;
  - in process, the 14-character part `*a*a*a*a*a*a*b` against one 255-character name: one match past 30 s;
  - the new timed case is red on 3.8 (4.44–4.91 s) once the pre-existing crash (N30) is taken out of a copy. In the suite as it stands on 3.8, the crash comes first.
- *Introduced:* the `fnmatch` reading of an act's glob is absent at 954e691 (QA-03's base) and present at 40e1982. Attempt 9 cuts the six-wildcard time from 25 s to 4.4 s, but seven wildcards still hang.
- *Consequence:* the call is blocked when the harness honours `onFailure` on a timeout (not verified, §8). No act is seen to pass.
- *Likelihood:* very low: a pathological glob, on an interpreter past its end of life.
- *Cause (INFERRED):* 3.8's `fnmatch.translate` turns each `*` into a greedy `.*` (3.9 and later do not backtrack this way), and picker calls `fnmatch` whenever bash's reading does not match.

**N30: low. Pre-existing, platform.** On Python 3.8, the floor the README declares, the inherited suite is not green, at 55dda05 and 527ee2b alike.
- hook-hazard's self-test crashes with `re.error: bad character range z-a` (from `fnmatch` on `.[!z-a]it`, in own_git_cases).
- judge is 88/91, missing the three "check answers as the guard does" cases. judge.py is untouched; I did not establish the cause.
- On the wire, the same error becomes an ask (`serve(guard=True)`), and `rm -rf .[!z-a]it` asks on 3.8.

**K14: low test gap, introduced (the new matcher).** No case places a middle run against the `.git`. Under T7 the suite stays 389/389 while `*g*`, `*i*`, `*[i]*` and `find *g* -delete` at the root turn from ask to allow. The code is right today: 0 differences over 2,000,000 pairs.

**K15: low test gap, introduced.** No case places a last run against the `.git`. Under T11 the suite stays 389/389 while `*t`, `*it`, `?*t` and `*g?t` at the root turn from ask to allow. The code is right today.

**Still open and unchanged, as the Regent decided:** N27 and N28 (medium); the stated limits (`extglob`, `nocaseglob`, a dot folder below the root, N24); N3, N4, N7, N9, N10, N14–N21, N23–N25, R6, D3, D4 and R1–R5.

## 5. Residual risk and coverage gaps

- **The budget is whole on 3.9 and later, for what I tried.** On 3.8, N29 remains, and N30 means the suite cannot show it there.
- **Tests that would miss a regression** (the code is right today):
  - K14 and K15;
  - QA-08's H12, J6, J7 and J12 (N14's unit);
  - T10 and T13 (over-asks only).
- **Cases to add**, each to be seen red under its mutation:
  - "a glob whose middle run reaches the .git asks at the root: rm -rf *g*" (T7);
  - "a glob whose last run reaches the .git asks at the root: rm -rf *t" (T11).
- **Timing cases.** Three cases read the clock: 0.00 s and 0.22–0.44 s against 3 s, and a 0.05 s deadline against a 0.06 s sleep. The margin is wide here, but they could flake on a heavily loaded CI runner.
- **Verification cost.** One glob part still has two readings, bash's and `fnmatch`'s. Only bash's is bounded by construction; `fnmatch`'s depends on the interpreter (N29).

## 6. The hook's budget

Measured end to end on the stdin wire, Python start-up included, under `delete **`, warm cache, 2–3 runs each, on 3.13 unless named.

| Load | 55dda05 | 527ee2b |
|---|---|---|
| `v/<120 × a>`: `rm -rf v/*a*a*a*b`, `…*a*b`, `…*a*a*b` | 0.10, 1.02, 19.83 s | 0.10, 0.09, 0.06 s |
| the same on 3.10 | 0.20, 1.15, 19.08 s | 0.18, 0.22, 0.20 s |
| the same on 3.8 | 0.26, 1.20, 25.12 s | 0.14, 0.39, 4.37 s; 7 wildcards: killed at 60 s |
| ten distinct 4,096-character `[` parts in one line; twenty `[!` parts | 58.46 s, 60 s+ (killed), 55.68 s | 3.16 s, 3.16 s, 3.10 s (ask) |
| 26,064 folders, 208,512 files: `rm -rf *`, `.`, `git clean -fdx`, `-ffdx`, `find . -delete`, `rm -rf t`, `t/*` | 0.37–0.53 s | 0.37–0.49 s |
| the same, four removals in one line | 1.42–1.52 s | 1.37–1.48 s |
| twelve `rm -rf t/*` in one line, plus `true`, `rm -f x*` or `rm -rf t/*a*a*a*a*a*b` | 3.06–3.08 s, ask | 3.06–3.12 s, ask |

The 1,000,000-file folder and the 150,000-folder tree were not re-measured. The search loop changed only by the per-name check, which runs only for the named folder's own entries.

## 7. Version verdict: BREAK (narrow, as the Regent decided)

This covers the increment 55dda05..527ee2b.

**Correction.**
- N26: the hook answers inside the deadline again on 3.9 and later.
- The second shape, a line of long bracket parts (55–60 s+ at 55dda05), is closed with it.
- hooks.md's sentence now states what the code does.
- K13's case and the timed case are coverage only.

**The break.** Earlier behaviour changes toward asking:
- a glob part longer than 4,096 characters is no longer read, and the act asks where it was allowed (`rm -rf src/<4,097-character part>` under `delete **` or `src/**`);
- a glob on the root read after the line's deadline asks. In every line I fed, the line already asked because a search had run out.

**Consumers:** `delete **` and relative-glob grants in the four stores, for acts whose glob part exceeds 4,096 characters. None is known, and I have no evidence that none exists (QA §19.7). The line as a whole is already a break (QA-08). This increment adds no new consumer class, and adds nothing toward allowing.

## 8. Not covered

- zsh; Windows and macOS (the `nt` branches, PowerShell's own `*`).
- bash other than 5.2.21; locales other than C; `globasciiranges` off.
- Python 3.9, which I did not install. Its `fnmatch` is expected not to backtrack (INFERRED).
- A live Claude Code session: its shell options, and whether a hook timeout really blocks the call (N29's consequence rests on it).
- An unprivileged user; git versions other than 2.43.
- The budget on a cold cache, network file systems, slower machines, and the 1,000,000-file and 1.5 M-file trees.
- The removals themselves (bash's `echo` stood in).
- `failglob`, `nullglob`, and `globskipdots` off.
- Acts that take the `.git` away without a removal; `git rm -r`, `rsync --delete`, `submodule deinit` and `worktree remove`.
- hook-judge's pop-up beyond its self-test; judge.py's own deadline in `check` (unchanged).
- guard-push's labels one by one (its tail only).
- The cause of judge's three misses on 3.8.
- `touched_phases`; the ledger (whether N29, N30, K14 and K15 have lines).
- The backlog items, beyond confirming they are unchanged.

## 9. Assumptions (TEAM §7.5)

- **Shell.**
  - Assumption: the agents' Bash is bash 5.x with `globasciiranges` on.
  - If false: a range read by collation can reach the `.git` where the reader's code-point range does not.
  - Validated by: nothing; only C locales are installed here.
- **Timeout.**
  - Assumption: Claude Code blocks a PreToolUse call whose hook overruns `"timeout": 10` (`"onFailure": "block"`).
  - If false: N29 is a way past the guard on 3.8, not a blocked call.
  - Validated by: nothing; there is no live session here.
- **Interpreter.**
  - Assumption: agents run the hook on Python 3.9 or later.
  - If false: N29 and N30 apply.
  - Validated by: nothing; the README says 3.8 or later.

## 10. Verifiability line

**Signed for the criteria as written, with residual risk:** N29 (low, on Python 3.8), N30 (low, pre-existing), K14 and K15 (low test gaps, introduced), and the unchanged backlog, N27 and N28 (medium) among it.
- Every criterion is met except the hook's budget, which is partially met through N29 on 3.8 only.
- Nothing above low is introduced, and no compared row moved toward allowing.
- I do not declare the residue acceptable (QA §2).
- Disposal for the PO, and for the Regent, since the line is past T4:
  - where N29 goes: the backlog beside the budget items, or the floor raised to 3.9;
  - whether K14's and K15's cases go in with the next unit on hook-hazard.py.
ARTEFACT>>>

```json
{
  "envelope": 1,
  "suba": "suba-validator",
  "via": "owner",
  "gov": {
    "order": "G1",
    "mode": "self",
    "element": "action",
    "from": "QA",
    "to": "QA",
    "key": "budget-glob-reading",
    "ask": "sign the verifiability line of grant-latest attempt 9 with residual risk: N29 (fnmatch's half of the glob reading overruns the hook's budget on Python 3.8), N30 (the suite not green on 3.8, pre-existing), K14 and K15 (test gaps on the new matcher)"
  },
  "body": {
    "verdicts": [
      {"criterion": "N26 (the Regent): the bash reading of a glob part answers inside the hook's budget whatever the glob, no verdict toward allowing, the act asks where the reading cannot finish", "verdict": "MET", "evidence": ["stdin wire, v/<120 x a>, delete **: 0.10/0.09/0.06 s at 527ee2b against 0.10/1.02/19.83 s at 55dda05 (3.13); 0.18-0.22 s against 19.08 s (3.10)", "parts up to 4,096 characters: one read <= 0.02 s, one name match <= 0.45 s on 3.10 and 3.13; ten distinct 4,096-character parts in one line 3.10-3.16 s and ask, against 55-60+ s", "new reading against attempt 8's regex: 0 differences over 80,000 parts and 2,000,000 part-name pairs; every compared row identical"]},
      {"criterion": "N26's timed case, red under its mutation", "verdict": "MET", "evidence": ["green at 0.00 s on 3.13 and 3.10", "red at 18.22 s with the backtracking reading restored (N26m)", "red on 3.8 at 4.44-4.91 s (N29)"]},
      {"criterion": "K13's case: a range that holds the dot asks at the root: rm -rf [#-0]git", "verdict": "MET", "evidence": ["label verbatim in own_git_cases", "red under QA-08's K13 mutation: 388/389"]},
      {"criterion": "hooks.md section 2's three-second sentence states what the code does; nothing in judge.md section 2 or hooks.md section 2 promises more", "verdict": "MET", "evidence": ["each clause true of the code: one deadline set in respond and carried down; checked before each folder, each part read and each name match (T1, T2 red); bash's reading does not backtrack (N26m red); parts over 4,096 not read (T3 red); out of time or too long asks (T5, T6 red)", "precision: the clock starts in respond(), after interpreter start-up; the text bounds nothing more for fnmatch's reading, which runs on for more than 30 s on 3.8"]},
      {"criterion": "what attempts 4 to 8 fixed keeps its verdict", "verdict": "MET", "evidence": ["QA-05 hz, ko, ex, sib, stack, cdl; QA-06 n11, n14, gc; QA-07 git-lines-a (492 rows); QA-08 line files (190 rows x 7 grants): identical at both commits", "Judge .git proposal round-trip in four stores and at a linked-worktree root: identical", "G6, G11 and N22 labels green"]},
      {"criterion": "backlog items N3, N4, N7, N9, N10, N14-N21, N23-N25, N27, N28, R6, D3, D4, R1-R5 not fixed and not made worse", "verdict": "MET", "evidence": ["N27, N28, extglob and nocaseglob rows allowed at both commits", "N21, N23 allowed; N25 on a real submodule allowed under discard **; N24 rows identical; eacces simulations identical"]},
      {"criterion": "regression: the line as QA-08 verified it still holds except where the decision changes it; the inherited suite is no worse", "verdict": "MET", "evidence": ["33/33 self-tests at both commits in two environments; 3.10, 3.11 and 3.12 green for the three changed-area suites", "7 labels added, none lost; doctor 0 FAIL, 30 WARN at both in clones; CI doctor success on 527ee2b", "only a glob part over 4,096 characters moves, allow to ask"]},
      {"criterion": "the hook's budget: timeout 10 s, onFailure block", "verdict": "PARTIALLY MET", "evidence": ["hooks.json unchanged; 26,064 folders, 208,512 files: 0.37-0.49 s against 0.37-0.53 s; deadline-exhausting line 3.06-3.12 s and ask", "not met on Python 3.8 (README floor): rm -rf v/*a*a*a*a*a*a*b killed at 60 s at 527ee2b, 55dda05 and 3b0c652 (N29)"]},
      {"criterion": "criticality high: no open defect above low introduced by the unit", "verdict": "MET", "evidence": ["N29 low, introduced in the unit between 954e691 and 40e1982", "K14, K15 low test gaps introduced; N30 low pre-existing", "no compared row moved toward allowing"]}
    ],
    "risk": {
      "measured": [
        {"surface": "fnmatch's half of the glob reading on Python 3.8 (N29)", "consequence": "the hook overruns its 10 s timeout; the call is blocked if the harness honours onFailure", "likelihood": "very low: a pathological glob, an interpreter past its end of life", "detectability": "a stalled tool call", "uncertainty": "the harness's behaviour on a hook timeout; which interpreters agents run"},
        {"surface": "the new matcher's middle and last runs, untested against the .git (K14, K15)", "consequence": "a later change could let *g* or *t at the root delete the .git under dotglob with the suite green", "likelihood": "low: needs a future edit of bash_matches", "detectability": "none from the suite", "uncertainty": "none today: 0 differences over 2,000,000 pairs"}
      ],
      "missing": []
    },
    "findings": [
      {"key": "budget-glob-reading", "status": "recurring", "baseline": "3b0c652 and 55dda05 on Python 3.8.20, same fixture: 60 s+ with seven wildcards", "type": "claim not met on the declared platform floor: the hook's 10 s budget, through fnmatch's backtracking", "severity_input": "low: fails closed if the timeout blocks; pathological glob; Python 3.8 only (N29)", "priority": "the Regent's: backlog with the budget items, or raise the floor to 3.9", "acts_next": "PO"},
      {"key": "platform-python-floor", "status": "recurring", "baseline": "55dda05 on Python 3.8.20: hook-hazard crash and judge 88/91, identical", "type": "inherited suite not green on the declared floor", "severity_input": "low: on the wire the error becomes an ask (N30)", "priority": "with N29's disposal", "acts_next": "PO"},
      {"key": "test-gap-glob-run-placement", "status": "new", "baseline": "mutations T7 and T11 on 527ee2b: 389/389 while *g* and *t at the root turn to allow", "type": "test gap: no case places a middle or last run against the .git (K14, K15)", "severity_input": "low: fails toward allowing only after a future change", "priority": "with the next unit on hook-hazard.py", "acts_next": "DV"}
    ],
    "not_covered": ["zsh, Windows and macOS", "bash other than 5.2.21, locales other than C, globasciiranges off", "Python 3.9", "a live Claude Code session's shell options and its handling of a hook timeout", "an unprivileged user; git other than 2.43", "the budget on a cold cache, network file systems, slower machines, the 1,000,000-file and 1.5 M-file trees", "the removals themselves", "failglob, nullglob, globskipdots off", "acts that take the .git away without a removal; git rm -r, rsync --delete, submodule deinit, worktree remove", "hook-judge's pop-up beyond its self-test", "guard-push labels one by one", "the cause of judge's three misses on 3.8", "touched_phases", "the ledger"],
    "ambiguities": []
  },
  "doubts": [
    {"doubt": "Does N29 go to the backlog beside the hook's budget items (yes), or does the Python floor move from 3.8 to 3.9 (no)?", "key": "gap-python-floor", "decides": "RGN"},
    {"doubt": "Do K14's and K15's cases go in with the next unit on hook-hazard.py (yes), or now (no)?", "key": "gap-glob-run-cases", "decides": "PO"}
  ],
  "artefacts": ["risk-opinion"],
  "terminal": {"state": "SUCCESS", "why": "verdict and risk opinion issued, line signed for the criteria as written with residual risk; nothing above low introduced and no row moved toward allowing"}
}
```

EVENT VALIDATION_PASSED grant-latest QA risk-opinion

Probes and outputs are in /tmp/claude-0/-home-user-regency/dc20ab22-eaa8-5c2e-958b-8e9e75950e62/scratchpad/qa9/:
- scripts: bin/wire9.py, stress9.py, one9.py, mutate9.py, equiv9.py, labels9.py, reg9.sh, suite9.sh;
- outputs: mut9.txt, suite-*.txt, lab-*.txt, l8-*.txt, reg-new/, reg-old/, rt-*.txt, ea-*.txt, doctor-*.txt.

Terminal state: **SUCCESS**. The verdict and risk opinion are issued, and the line is signed for the criteria as written with residual risk. Nothing above low is introduced, and no row moved toward allowing.
