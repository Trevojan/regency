# Checkpoint · regency 3.4 · 2026-12-09

Rewritten in place each time the version moves or the state below changes. The road to here is in
[`HISTORY.md`](HISTORY.md); the road ahead in [`ROADMAP.md`](ROADMAP.md).

## Version in force

| Where | Version | Note |
|---|---|---|
| `library/registry.json`, `.claude-plugin/plugin.json` | 3.4 | doctor fails when they differ |
| `plumbing`, `testing` | 3.4 | both lines verified (`Verified-Draft: grant-latest`, `Verified-Draft: analytics-lane`), plus the 2026-12-09 cloud run's fixes (`HISTORY.md` §3.4); CI runs on Python 3.14; merged up fast-forward on the Regent's word (2026-12-09) |
| `main` | 3.4 local, 3.3 on GitHub | fast-forwarded to 3.4 in the cloud session (2026-12-09); GitHub's `main` stays at `954e691` until the Regent pushes it |
| a release tag | none yet | the README's pinned install points at `v3.4`, which does not exist until the Regent publishes it |
| this machine's installs | 3.3 label | `regency@regency` from this folder's working tree, user scope (2026-11-06); it takes precedence over the account's `regency~g3` 3.1, which stays on disk (N11) |
| the at-work fork | 3.2, 3.1 | holds nothing this folder lacks |

## What 3.4 added

A `**` grant is the whole repository short of its own `.git`, and stops where an act leaves it: through a link, at a
repository nested below, and at every glob on the root that could reach the `.git` under the shell's glob options
(`library/judge.md` §2, ratified 2026-12-02). Where an act lands is read as the shell lands it. The Regent's own line
and the `push` grant pass the push guards; `/regency:latest` moves an install to the newest release. The analytics lane,
FTS5 search, the reread measure and the elicitation engine join. Python 3.14 is the floor. Detail and consumers of the
break: `HISTORY.md` §3.4.

## Branches

The contract is `plumbing` → `testing` → `main` (conventions §4): `plumbing` takes the agents' first code,
`testing` the last validated pass, `main` the docs and the reviewed merge. Agents push `plumbing` and
`testing`; `scripts/guard-push.py` and `scripts/hook-refs.py` refuse an agent's push to `main` with no `push` grant. The superseded branches are retired as
`archive/regency-2.10`, `archive/plumbing-2.12` and `archive/plumbing-2.13`; the last two keep their commits under
the old author.

## Team

regency runs at adoption stage 5 (`library/team/ORCHESTRATION.md` §21; the Regent, 2026-11-18): every role is an
agent. QA opinions are acts kept byte for byte in `inspection/`, with their probes beside them; they stay in the
repository and never ship (`scripts/package.py`). The first QA pass on the analytics lane (`QA-analytics-lane-01`)
refused its four Major defects; the Regent accepted the lane writes and `locate.py` with QA's residual risk, and defined the reread
measure's "carried" as line-level (its fourth defect). The second QA pass met all four; the PO accepted
`e34f27c` with conditions (`inspection/PO-analytics-lane-02-accept.md`). The Regent, the same day: close only once
the conditions land and QA sees them; the interleaved-session limit (D17 there) stands as a stated limit; reads
journalled before line offsets stay out of the measure, counted apart. QA's third pass met both conditions
(`inspection/QA-analytics-lane-03.md`) and the unit closed on `plumbing` (`Verified-Draft: analytics-lane`); its
open defects wait in the ledger (`elicitation-followups`, `docs-lag-D19`). The guards line's gate is green since `0cbf13d` (CI
run 44568896975); its third QA pass escalated (`inspection/QA-grant-latest-03.md`). The Regent, 2026-11-19: back to
DV past T4 for the symlink and nested-repository defects, the rest to the backlog; the cloud-session gap over `main`
is not accepted (backlog); the line ships as 4.0; a subagent's hand-back read as the Regent's words by
`hook-verbs.py` becomes a unit of its own (`verbs-agent-text`); the station gains Make (`station-make`): runner-neutral,
the Makefile ratified by its contents, regency's own Makefile, its repeated targets offered to the Judge as grants,
built by a team pass once grant-latest closes. DV's fourth attempt (`9fbb2c1`) fixed both; its QA pass
refused it (`inspection/QA-grant-latest-04.md`): a git act after a `cd` through a link and back now runs in a
neighbouring repository. The Regent, 2026-11-23: a fifth attempt for that regression and its two siblings; a `**`
grant does not cover an act that reaches a nested repository below a folder it names (it asks); the other low
defects go to the backlog (`guards-followups`). DV's fifth attempt (`63cd097`) fixed the `cd` defects; its QA pass
refused it (`inspection/QA-grant-latest-05.md`): after `set -P` in the line, a removal outside the repository runs, and
two `git clean` forms still remove a nested repository. The Regent, 2026-11-25: a sixth attempt for those three; the
agents' shell never starts in physical mode; the unit's criticality stays high. DV's sixth attempt (`0c45883`) fixed
the three; its QA pass signed the line with residual risk (`inspection/QA-grant-latest-06.md`). The Regent,
2026-11-25: accepted for the line, the older silent allows of the same classes to the backlog (`guards-followups`),
a command piped into a shell to a unit of its own (`hazard-piped-shell`). The PO accepted it
(`inspection/PO-grant-latest-06-accept.md`) on three conditions: the span stays `0c45883`'s, the Regent ratifies or
rewords the drafted norm, the version moves to 4.0. The Regent, 2026-11-25: reword `judge.md` §2 and `hooks.md` §2
to state what the code does; and `**` stops short of the repository's own `.git` (a removal that reaches it asks), fixed
in this line: a seventh attempt, then QA. DV's seventh attempt (`1c4fed2`) did both; its QA pass signed the line
with residual risk (`inspection/QA-grant-latest-07.md`). The Regent, 2026-11-25: accepted for the line, its older
silent allows to the backlog, and one model of how bash reads a line becomes a unit of its own (`shell-reading-model`);
the PO accepted attempt 7 (`inspection/PO-grant-latest-07-accept.md`). The Regent, 2026-11-25, at the packet: the
norm text is ratified after a fix (the glob forms its Not-read list misses, and the `[^…]` reading at the `.git`
sentence); the agents' shell may set `dotglob`, `GLOBIGNORE` or `globstar`, so before the close an eighth attempt makes
every root glob that could reach `.git` ask; the line ships as 3.4, not 4.0, and the release tag is `v3.4`; then close
and build 3.4 on `plumbing`. DV's eighth attempt (`e35b22b`) did it; its QA pass signed the criteria with
residual risk and escalated (`inspection/QA-grant-latest-08.md`): N26 (low, introduced: a glob with many wildcards holds
the hook past its timeout, and hooks.md's three-second sentence no longer holds), a missing case (K13: a range holding
the dot), and two pre-existing silent allows, N27 (a brace glued to a word) and N28 (bash's `~+` and `~-`). The Regent,
2026-12-02: a ninth attempt for N26, K13's case and the sentence; N27 and N28 to the backlog (`shell-reading-model`);
the glob-options rule stays at `dotglob`, `GLOBIGNORE` and `globstar`, with `extglob` and `nocaseglob` as stated limits. DV's
ninth attempt (`527ee2b`) did it; its QA pass signed the line with residual risk (`inspection/QA-grant-latest-09.md`):
N29 (on Python 3.8, `fnmatch`'s half of the glob reading still holds the hook past its timeout), N30 (the suite is not
green on 3.8), and two missing cases on the new matcher (K14, K15). The Regent, 2026-12-02: the Python floor rises to
3.14 in the 3.4 build, so N29 and N30 fall below it; K14's and K15's cases go first in the next unit that edits
`hook-hazard.py`; `library/judge.md` §2 and `library/hooks.md` §2 are ratified as they stand at `527ee2b`; the line
closes and 3.4 is built on `plumbing`. grant-latest is verified on `plumbing` (`Verified-Draft: grant-latest`).

## Health

- `python scripts/doctor.py` on the Regent's machine (Windows, 2026-11-06): 0 fail; the 29 warnings are the 25 old
  level names, the two proposal subas and two machine-side installs (path-scoped rules, auto-mode entries). From 3.4
  doctor needs Python 3.14 or later: on an older `python` it stops at its first line.
- `python scripts/doctor.py` in the cloud container on Python 3.14.6 (2026-12-02): 0 fail, 30 warnings.
- CI: `.github/workflows/doctor.yml` runs `build.py --check` and doctor on pull requests and on pushes to
  `main`, `testing` and `plumbing*`, on Python 3.14 from 3.4; it last passed on `testing` and `main` at 3.3
  (2026-11-06).
- The repository is public. Its hardening is the Regent's in GitHub's settings: rulesets on `main` and the release
  tags, the `doctor` check required on `main`, private vulnerability reporting, secret scanning, Discussions.
- `main`'s ruleset `main-tain` refuses force-pushes, merge commits and unsigned commits. The re-authored history is
  unsigned and holds one merge (`053f97d`), so a push of `main` passes only by the Regent's admin bypass (N18).

## Next, in order

1. Any other clone of this repository resets to the new heads and never pulls: a pull there recreates the merges.
2. 3.4 is merged up to `testing` and `main` (2026-12-09, fast-forward, the Regent's word); the Regent pushes `main`.
   The team pass on `station-make` (the Regent, 2026-11-19) does not wait for that push: the cloud runs develop on
   `cloud` as far as the queue goes and push it, and the Regent maintains `main` later (the Regent, 2026-12-10).
3. The Regent pushes `main`, turns on immutable releases and publishes `v3.4` with its `.plugin` attached;
   `/regency:latest` moves this machine to the tag; test the pinned install line.
4. Keep one install on this machine and the account (N11).
5. First pop-up grant: confirm where its answers arrive (`library/judge.md` §7). A `grant:` line ran live on 2026-11-06.
6. Issue #2, Sleepy Runs (`ROADMAP.md`, candidates): its measure is in review on `cloud`; the pass changes once real
   passes have numbers.
7. The RGN-DV charter (`ROADMAP.md`, the Judge's next limits).

## How to resume here

1. Read this file, then `../CLAUDE.md`.
2. `python scripts/vp.py ongoing` — this folder's ledger (`.shortcuts/.virtual/ongoing.json`): what is ongoing,
   in review, blocked on the Regent or only backlog; each item points at its row here or in `ROADMAP.md`.
3. `python scripts/doctor.py` — the folder is intact when it says `0 fail`.
4. `git log --oneline -15` on `plumbing` for the latest commits.
5. In a project (not this folder), `/regency:virtualpath:ongoing`, `/regency:pack list`, `/regency:judge` and the
   resume line give that project's own state; this folder's state is this file and its ledger.
