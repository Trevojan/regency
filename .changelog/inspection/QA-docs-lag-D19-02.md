I changed only the version-verdict heading, as you asked. It used to be "## Version verdict" with the verdict on the next line; it is now "## Version verdict: correction". Nothing else in the opinion changed. Run on this exact text, `scripts/returns.py check --stage qa.verify` returned "qa.verify: shape holds" (rc 0). I also saved the same text in my scratchpad: /tmp/claude-0/-home-user-regency/dc20ab22-eaa8-5c2e-958b-8e9e75950e62/scratchpad/qa-d19/risk-opinion-reissue.md

<<<ARTEFACT risk-opinion
# Risk opinion — docs-lag-D19, attempt 2 (QA, verify)

Object: `git diff a7df21f 2ebe5f0`, which touches only library/hooks.md and library/REFERENCE.md (19 insertions, 9 deletions). It is byte-identical to the dv-d19-2.diff input.
Verified at: HEAD 4f85fe0 on plumbing. It descends from 2ebe5f0 and changes only .shortcuts/.virtual/ongoing.json. scripts/ and library/ are unchanged since 2ebe5f0.
Toolchain: python3.14 at /root/.local/share/uv/python/cpython-3.14-linux-x86_64-gnu/bin/python3.14. Probe fixtures were created only under my own TMPDIR.

## Per criterion

**C1. Cited norm: D19 closed (QA-analytics-lane-02 D19; PO accept row D19). Met.**
- hooks.md §Elicitation no longer says "nothing is read for it". It now says "To recognise an entry the hook reads the open sessions of the store". It now carries the header plus wording-or-labels rule (sentence 1). There is no "nothing is read for it" left anywhere in library/, skills/ or the root docs.
- REFERENCE.md's hook-reads row now names `b0` ("the byte offset `b0` the first line returned starts at").

**C2. Each changed sentence against the code and the norm it cites, clause by clause. Partially met: every clause holds except one over-claim (DEF-1) and one inherited imprecision (DEF-2).**

hooks.md §2 Elicitation (new text):
- "engine question when an open … session's schema has a question with its header and the entry carries … either the wording the engine renders for the question now … or only labels of the question's options". **Met.** Code: `elicit.locate_question` (elicit.py:744-769) uses `render()` now and `spoken()`, and checks that the labels are a non-empty subset of the question's options. Probes R1 and R4 pass. Not stated, here or in elicitation.md §5:
  - the header is compared trimmed and case-insensitively (probe R5);
  - for recognition only, labels are case-folded and a "(Recommended)" suffix is dropped (probe R6).
  Both are details left out, not misstatements (see the coverage gaps).
- "(every run of whitespace counted as one space)". **Met.** `spoken()` is `" ".join(text.split())`: tabs and line breaks count, and leading or trailing whitespace is dropped (probe R1).
- "an entry that shares the header alone is another question, and so is one reworded and re-optioned at once". **Met.** Probes R2 and R3 pass. This matches elicitation.md §5 and its "Limits, stated".
- "To recognise an entry the hook reads the open sessions of the store". **Met.** `store.open_sessions()`, `params`, `last_presented`.
- "every other question passes untouched and nothing is recorded for it". **Partially met. See DEF-2.** Nothing is recorded (P6, W2). But in a pop-up that also holds a denied engine question, the plain question is denied with the whole call (probe D8).
- "a project without elicitation sessions is never written to". **Not met in one edge. See DEF-1.**
- "Before the pop-up shows, the guard denies an engine question that…"
  - "arrives with answers filled in": **Met** (hook-elicit.py:108; D3).
  - "already answered under unchanged upstream values and not reopened on the Regent's word (counted as `repeat_denied`)": **Met.** `question_state` returns "answered" only when the fingerprint matches and there is no matching reopen. Probe D5 shows repeat_denied = 1; probe D6 shows a reopened question is allowed.
  - "is still blocked": **Met** (D4).
  - "does not apply": **Met.** Skipped status; probe D7 used a custom `when`.
  - "worded, optioned or multi-selected otherwise than the engine renders it (recorded as `presentation_refused`…)": **Met.** hook-elicit.py:132-139. Probes R4, D1 and D2 (reordered labels) all deny and record the event.
  - "the denial carrying the rendering to use": **Met in substance.** The denial carries the question text, the option labels and the `elicit.py next` command. It does not name the multiSelect flag (observation O2).
  - The order of the checks matches the code.
- "After it, each answer found under the entry's question text exactly as the entry carries it goes to `elicit.record_answer`". **Met.** The lookup is by exact key (hook-elicit.py:157). An answer keyed with different spacing is not found (P1). So is one echoed that way in the result text (P2). An exact key is confirmed (P4).
- "the one way a value becomes confirmed". **Met.** `SOURCES` maps "regent" to confirmed, and `CLI_SOURCES` excludes regent. Outside the hook, `record_answer`/`accept(…,"regent")` is called only inside selftests (elicit.py:847 and on; analytics.py:641 and on).
- "only the transitive dependents of a changed value are invalidated". **Met.** `dependents()` follows dependencies transitively, and only on a changed value. In P5, base_option and release_option were invalidated and owner was left untouched.
- "an answer refused or not found confirms nothing". **Met** (P1-P3).
- "A question asked in chat reaches no hook. Which session…, and the limits: `library/elicitation.md` §5". **Met.** The pointer is valid. §5 carries the four tie-breaks, which now include the session id, and "Limits, stated".

hooks.md §1 hook table:
- Pre row for hook-elicit.py: **Met.** It is the same content as the subsection, condensed, and the column count is unchanged (7).
- Post row: **Met.**

hooks.md §3 Reads:
- "the lines the call returned, their bytes and the byte offset the first of them starts at (`b0`) — no text". **Met.** `part()` at hook-reads.py:42-53 and the INSERT at :79.
- "A table made before `b0` existed gains the column on the next write; its older rows keep `b0` empty". **Met.** `ensure_table` runs `ALTER TABLE … ADD COLUMN b0`, which leaves older rows NULL. Selftest case 8 checks this. The text agrees with shortcuts.md §8 and the hook's docstring.

REFERENCE.md hook-reads row: **Met.** Same fields, column count unchanged (5).

Against the cited norm documents: the new subsection agrees with elicitation.md §5 clause for clause, including DEF-1's sentence, which §5 carries word for word. The Reads text agrees with shortcuts.md §8.

**C3. The Regent's decision: §2 outside the Elicitation subsection byte-identical to a7df21f. Met.**
- I extracted §2 (from "## 2. Guards" up to "## 3.") with the Elicitation body masked. a7df21f and 2ebe5f0 compare equal with `cmp` (13 811 bytes each).
- The Elicitation heading line is unchanged.
- The same masked §2 is also identical at 527ee2b, where §2 was ratified.

**C4. Nothing outside the span changed. Met.**
- `git diff --name-only a7df21f HEAD` lists the two span files plus the ledger, which the packet allows.
- There are four hunks: hooks.md:42-43 (the hook-elicit rows), hooks.md:203-207 (Elicitation), hooks.md:343 (Reads) and REFERENCE.md:183 (the hook-reads row). All four are in the span.

**C5. Regression. Met.**
- doctor: 0 fail, 30 warn, HEALTHY, both at HEAD in the repo and on git-archive exports.
- Doctor output at a7df21f and at 2ebe5f0, run on exports in the same environment, is identical line for line, so no line got worse.
- `build.py --check`: up to date at HEAD and on both exports.
- Self-tests: hook-elicit 19/19, elicit 32/32, hook-reads 8/8.
- This is consistent with gate-d19-2-local.txt and the CI result I was given.

## Open defects, by severity

**DEF-1 (Trivial): "a project without elicitation sessions is never written to" over-claims.**
- Steps:
  1. In a fixture project, open `elicit.Store` once and close it. This is what any `elicit.py` call leaves behind: the `elicit_*` tables with 0 sessions.
  2. Optionally delete `<virtual>/.gitignore`.
  3. Feed hook-elicit a PreToolUse or PostToolUse AskUserQuestion event with a plain question.
- Expected: per the sentence, the store and its folder are not written to.
- Observed:
  - `open_store` checks only that the `elicit_sessions` table exists, then builds `elicit.Store`.
  - That calls `idx.connect(create=True)`, which runs `INSERT OR REPLACE INTO meta` and recreates a missing `.virtual/.gitignore`.
  - The SQLite file-change counter goes from 19 to 20 and the file's sha256 and mtime change. The logical content (iterdump) is identical, and `.gitignore` is recreated.
- Where the sentence does hold: no store file (W1), and a store without the elicit tables (W2). In those cases nothing is written.
- Evidence: probe_write.py and probe W3 (paths below); hook-elicit.py:39-50; idx.py:390-401.
- Impact: none on the data. The sentence is false only in the "tables exist, no rows" case.
- The same sentence is in elicitation.md §5, the cited norm, and QA-02 passed it there. This is a pre-existing norm imprecision that the change copied faithfully.
- Nearest true wording: "a project whose store holds no elicitation tables is never written to", or "…nothing is recorded".
- Related, outside the span and not a defect of this unit: shortcuts.md:48, "`elicit.py` writes only the `elicit_*` tables", has the same blind spot (the `meta` upsert).

**DEF-2 (Trivial, inherited): "every other question passes untouched".**
- Steps: send one AskUserQuestion carrying a multi-select-mismatched engine question plus a plain question.
- Expected: the plain question passes.
- Observed: the hook returns one `deny` for the whole call. Its reason names only the engine question, but the plain question does not reach the Regent (probe D8).
- The hook records nothing for the plain question and does not alter it, so "untouched" holds and "passes" does not.
- I inferred that a deny blocks the whole tool call from the hook's output shape. I did not observe it on a live surface.
- The same wording is at a7df21f and in elicitation.md §5.

No defect above Trivial was found.

## Observations (not defects)
- **O1.** The change notes' rollback line says "the change is uncommitted", but the change is commit 2ebe5f0. The rollback command `git checkout a7df21f -- library/hooks.md library/REFERENCE.md` still works. The gate log's header says "tree over a7df21f". I reproduced the gate at 2ebe5f0's content myself, so the label does not matter.
- **O2.** A denial for a multiSelect-only mismatch shows the same wording and labels the agent sent. Only `elicit.py next`, which the denial names, shows the flag.
- **O3.** The Reads paragraph now ends a source line on "`scripts/reconstruction.py`" alone. This is cosmetic; Markdown renders it as a soft break.

## Coverage gaps
- In the norm (elicitation.md §5) and in hooks.md alike, nothing states:
  - that headers are compared trimmed and case-insensitively;
  - that recognition by labels ignores case and a "(Recommended)" suffix, while the PreToolUse presentation check compares labels exactly, in order.
  These belong in a follow-up to elicitation.md, not in this span.
- My probes are one-off scripts, not cases in the inherited suite. No new test exists, by design (docs only), so DEF-1 and DEF-2 have no regression case.

## Not covered
- The live Claude Code AskUserQuestion surface. Every probe fed synthetic events, so the whole-call effect of a deny (DEF-2) and the real answer shapes were not observed.
- Windows. Everything ran on Linux.
- Behaviour on a corrupt store, or on a stored schema whose hash no longer matches (the `Store.schema_of` raise inside `open_sessions`), and two hooks racing on one store. The changed text claims nothing about these, so they were not probed.
- elicitation.md §5 and shortcuts.md §8 were checked only for agreement with the new text, not re-verified in full.
- REFERENCE.md's hook-elicit row and every document outside the span were not assessed for lag beyond the D19 items and a grep for "nothing is read for it" and the reads fields.
- Markdown rendering was not viewed. Only the table column counts were checked.

## Assumptions (TEAM §7.5)
```yaml
assumption: the PO's max_tolerable_severity for this unit admits Trivial open defects
basis: the criteria state none; D19 itself was classed Trivial and left open with residual risk at lane-02
consequence_if_false: the verifiability line should be refused until DEF-1 is narrowed
validation: PO / Regent at the review packet
```

## Version verdict: correction
**Correction.** The documents go back to stating behaviour the code already has. No code, schema or contract changed, and doctor output is identical before and after.

## Ratification readiness (Elicitation subsection)
Ready for the Regent's ratification, with residual risk DEF-1 and DEF-2 (both Trivial) named.
- Every other clause states the code, as probed above.
- Ratifying freezes §2. If the Regent wants the ratified text exact, narrow DEF-1's clause first. That is a one-clause change; the same sentence in elicitation.md §5 is a separate task outside this span.
- This is approval with residual risk, not "approved".

EVENT VALIDATION_PASSED docs-lag-D19 QA doctor+build+selftests
EVENT DEFECT_REPORTED docs-lag-D19 QA DEF-1
EVENT DEFECT_REPORTED docs-lag-D19 QA DEF-2
ARTEFACT>>>

The evidence files are unchanged, all in /tmp/claude-0/-home-user-regency/dc20ab22-eaa8-5c2e-958b-8e9e75950e62/scratchpad/qa-d19/:
- probe_elicit.py
- probe_write.py
- doctor-a7df21f.txt
- doctor-2ebe5f0.txt
- doctor-head.txt

I wore no suba lens, so there are no envelopes. The repository is unmodified.

Terminal state: SUCCESS. The verdict and risk opinion are issued and the verifiability line is signed with residual risk: two Trivial defects, both inherited from the cited norm. Criteria C1, C3, C4 and C5 are met; C2 is partially met. The re-issued text passes the qa.verify return gate.
