# regency

A portable folder of playbooks, specifications and small scripts that makes any Claude Code
instance work the way the Regent (RGN) works. Self-contained: every path inside it is relative to
this folder, so it can be copied, mounted or pointed at from anywhere.

## You were pointed at this folder — start here

1. Read `library/conventions.md` (labels, language, doubts, "proceed", git verbs, permissions,
   reporting). It binds every command below.
2. Read `.changelog/CHECKPOINT.md`: the version in force, the branches, what is pending. The road so far
   and ahead is in `.changelog/` (ROADMAP, HISTORY).
3. Do not assume a project layout. Find the project's documents with `library/layouts.md`.
4. Run `python scripts/doctor.py` if you are unsure the folder is intact (read-only).
5. To do something, pick a command from the table, open its playbook and follow it. If the plugin
   is loaded you can invoke `/regency:<name>` directly; if it is not, the playbooks work the same
   when read as files — the table gives the path.

Precedence: the user's message → the project's own `CLAUDE.md` / `.guidelines/` → the packs active in that
project (`library/packs.md`) → this folder's `library/conventions.md` → a playbook's built-in default.

## Commands

<!-- regency:dispatch:begin -->
| Command | What it does | Arguments | Playbook (no-plugin fallback) |
|---|---|---|---|
| `/regency` | Entry point: help, routing, doctor. A first token that names a subcommand is routed to it; a unit id such as M02.S03.T04 runs a team pass. | `[help \| doctor \| <subcommand> ... \| <unit>]` | `skills/regency/SKILL.md` |
| `/regency:team` | One orchestrated pass over one unit of work: should the PO/DV/QA/DA team act, who does what, dispatch, and stop at the human review packet. | `[unit]` | `skills/team/SKILL.md` |
| `/regency:team:declare` | Declare the pass only; dispatch nothing. | `[unit]` | same playbook, subcommand `declare` |
| `/regency:team:status` | Report the review queue, regime, open returns and escalations. Starts no pass. | `` | same playbook, subcommand `status` |
| `/regency:team:reopen` | Reopen a unit: new pass, fresh context, labelled as a reopening. | `<unit>` | same playbook, subcommand `reopen` |
| `/regency:team:extreme-go-horse` | Speed mode, 'Release the Kraken!': two full teams on disjoint spans (DV on Sonnet, QA on Opus), each pass built straight through and reviewed at its end, chained until the fuel the Regent declared runs out; one packet per pass. Refuses without fuel. | `[range] fuel=<n>\|fuel=all` | same playbook, subcommand `extreme-go-horse` |
| `/regency:team:just-in-time` | Speed mode: an Opus QA seeds the contract and task cards, Haiku DVs draft every task of the range in dependency waves, the QA gates each wave and accepts nothing; all DRAFT/UNVERIFIED on plumbing until a normal pass verifies it. | `<from> <to>` | same playbook, subcommand `just-in-time` |
| `/regency:proceed` | Work the whole queue: keep taking tasks, queue doubts, stop only at a real blocker or an empty queue. Never commits, merges or pushes. | `[scope or queue pointer]` | `skills/proceed/SKILL.md` |
| `/regency:arrange-cycle-commit` | Split the finished work into small, described commits, merge up to main following the project's branch contract, then push every branch except main. Never pushes main. | `[scope]` | `skills/arrange-cycle-commit/SKILL.md` |
| `/regency:repository-analytics-baseline` | One full analysis pass on the orphan analytics branch: an isolated agent wearing suba-recon compares the spec on main with the code on testing or plumbing at two pinned commits and returns gaps, diagnostics, findings and suggestions, recorded as AN-## without touching the working tree. | `[scope paths] [spec=<ref>] [code=<ref>]` | `skills/repository-analytics-baseline/SKILL.md` |
| `/regency:repository-analytics-delta` | Re-read only what moved since the previous analysis pass: the changed code and guideline files and the live findings they touch; nothing changed means no pass. Takes the Regent's alpha notes as material. | `[scope paths] [spec=<ref>] [code=<ref>] [notes]` | `skills/repository-analytics-delta/SKILL.md` |
| `/regency:repository-analytics-triage` | The Regent disposes the analytics lane's live findings in pop-ups: promote into its axis on the working branch, recycle for the next delta, or trash with its reason; every disposition recorded on the lane. | `[finding ids or pass id]` | `skills/repository-analytics-triage/SKILL.md` |
| `/regency:alpha-simple-release` | Cut a bounded release for the Regent to test: an annotated tag alpha-### on one pinned commit carrying its manifest (scope, build, check steps, limits, open findings), the source exported and built under .alpha/; the tag is pushed only on the Regent's yes. | `[ref] [what the Regent wants to test]` | `skills/alpha-simple-release/SKILL.md` |
| `/regency:measure-changes` | Read-only: say what would change (or what the working tree already changed) with numbers and impact. Applies nothing. | `<intended change \| 'tree'>` | `skills/measure-changes/SKILL.md` |
| `/regency:measure-context-reconstruction` | Measure the context each session rebuilds, read-only: the bytes an earlier session already read unchanged, the in-session repeats, and the files most re-read unchanged, from the reads hook-reads.py journals, with the method. | `[sessions=<n>] [top=<n>]` | `skills/measure-context-reconstruction/SKILL.md` |
| `/regency:engine` | Run one of the five inference engines on a claim, plan, decision, system or repository. | `<critical\|causal\|decision\|control\|clean> <material>` | `skills/engine/SKILL.md` |
| `/regency:engine:critical` | Audit a claim, argument or design goal: validity, support, semantics, defeaters. | `<claim or material>` | same playbook, subcommand `critical` |
| `/regency:engine:causal` | Turn goals, resources and constraints into a causal, testable architecture and the smallest sufficient roadmap. | `<brief>` | same playbook, subcommand `causal` |
| `/regency:engine:decision` | Structure a choice under uncertainty: options, criteria, value of information, recommendation or deferral. | `<decision situation>` | same playbook, subcommand `decision` |
| `/regency:engine:control` | Analyse or design a system that must regulate itself: feedback, delay, stability, observability. | `<system>` | same playbook, subcommand `control` |
| `/regency:engine:clean` | Inspect, plan and (only with approval) clean a repository, workspace or agent context. | `<scope>` | same playbook, subcommand `clean` |
| `/regency:role` | Act as exactly one team role under its own contract: PO, DV, QA or DA. | `<po\|dv\|qa\|da> <task>` | `skills/role/SKILL.md` |
| `/regency:role:po` | Product Owner: frame the problem, order the ladder, accept or refuse. | `<task>` | same playbook, subcommand `po` |
| `/regency:role:dv` | Developer: build inside the declared span, in revertible commits that each cite the task. | `<task>` | same playbook, subcommand `dv` |
| `/regency:role:qa` | Quality Analyst: challenge criteria, verify from artefacts, write the risk opinion. | `<task>` | same playbook, subcommand `qa` |
| `/regency:role:da` | Data Analyst: shape events and contracts, define metrics, supply the oracle. | `<task>` | same playbook, subcommand `da` |
| `/regency:scribe` | Call suba-scribe to write a text for the caller - a document, spec, essay or chapter - in increments the caller reviews; the same subagent DV wears for development artefacts, here with none of DV's authority. | `<what to write, and the material>` | `skills/scribe/SKILL.md` |
| `/regency:order` | Fill and emit one of the four standard Orders from its template, as a numbered, immutable contract in the project; or run an open Emission's Orders lazily. | `<germinate\|handoff\|dispatch\|resume> [material] \| lazy [EMS-id]` | `skills/order/SKILL.md` |
| `/regency:order:germinate` | Grow the path to a goal as a tree: roots, trunk, branches, limits, locks, fruit, assumption. | `<goal>` | same playbook, subcommand `germinate` |
| `/regency:order:handoff` | Close a stretch of work and hand its state to whoever opens the next one. | `` | same playbook, subcommand `handoff` |
| `/regency:order:dispatch` | Hear an order over the O3/O2/O1 hierarchy, classify it and emit the dispatch manifest. | `<order>` | same playbook, subcommand `dispatch` |
| `/regency:order:resume` | Reopen a project mid-work from its shortcuts index only, never from the whole repository. | `` | same playbook, subcommand `resume` |
| `/regency:order:lazy` | Speed mode: execute the open (or named) Emission's Orders in sequence, deciding where the conventions settle it; an Order that needs the Regent is skipped and logged with two candidate answers. One report: done, skipped, blocked chain. | `[EMS-id]` | same playbook, subcommand `lazy` |
| `/regency:init` | Scaffold the .guidelines/ structure, CLAUDE.md and README in a project. Names every path before creating it; never overwrites. | `[target directory]` | `skills/init/SKILL.md` |
| `/regency:briefing` | One BRIEFING.md with eleven sourced fields: PO, DA, DV and QA each read the raw material once, apart, a script merges their plans, and the Regent answers in pop-ups only what is still open. Completes an existing briefing, never overwrites it. | `[material]` | `skills/briefing/SKILL.md` |
| `/regency:briefing:check` | Read a briefing by field number: empty fields, lines with no source, TBDs with no owner. Changes nothing. | `` | same playbook, subcommand `check` |
| `/regency:ux-init` | Scaffold the project's complete frontend documentation into the .ux/ folder of the guidelines root (brief, foundations, tokens, patterns, views, components, accessibility, assets, samples, UX-UI rules, changelog; a README per folder), fill the brief with the Regent, then one folder per view and component. Never overwrites. | `[guidelines root]` | `skills/ux-init/SKILL.md` |
| `/regency:update` | Bring a project to the installed regency: from its stamp, plan every operation the newer version needs (replace untouched scaffold files, put the new text beside edited ones, create, rename, move, delete, rewrite what regency owns), apply the whole plan on one yes in a clean git tree, then check. Never touches the project's own prose, its acts or .scope/. | `[plan \| check]` | `skills/update/SKILL.md` |
| `/regency:update:plan` | Dry run: the gate, then every operation the update would run, numbered, with its plan id. Applies nothing. | `` | same playbook, subcommand `plan` |
| `/regency:update:check` | Does the project fit the installed regency? The stamp agrees and no operation is pending. | `` | same playbook, subcommand `check` |
| `/regency:latest` | Bring this machine's installed regency to the newest GitHub release, never to a branch or a working tree: read how it is installed, then move it on one yes, or hand over the verified .plugin when the install is the account's. Never moves back, never edits an installed copy. | `[check]` | `skills/latest/SKILL.md` |
| `/regency:latest:check` | Is the install on the newest release? The two versions and the machine-level pieces a plugin update leaves behind. Changes nothing. | `` | same playbook, subcommand `check` |
| `/regency:pack` | Domain packs: adopt any Claude Code plugin or skill as it is into regency's packs/ or a project's .packs/, switch one on per project, ratify its hooks, run its playbooks. | `<adopt \| run \| list \| check \| activate \| ratify \| show \| suggest \| deactivate \| mcp> ...` | `skills/pack/SKILL.md` |
| `/regency:pack:adopt` | Take a Claude Code plugin or skill as it is: copied verbatim, every part mapped or listed with its reason, nothing running until ratified. | `<folder \| git url> --id <id> --layer public\|project` | same playbook, subcommand `adopt` |
| `/regency:pack:run` | Run an active pack's playbook, command or agent: the file read as it is, its paths resolved to the pack. | `<id> <item> [arguments]` | same playbook, subcommand `run` |
| `/regency:virtualpath` | Query the code-to-norm lineage registry and the work ledger (what is ongoing, drafted, in review or backlogged, plus every trace of agent work) with scripts/vp.py. The first peek when returning to a repository. | `<code\|slice\|stale\|ongoing\|trace\|drafts> [argument]` | `skills/virtualpath/SKILL.md` |
| `/regency:virtualpath:code` | Which norm slices govern this code file? Read them before editing it. | `<code path>` | same playbook, subcommand `code` |
| `/regency:virtualpath:slice` | Which code does this norm slice govern? | `<virtual path>` | same playbook, subcommand `slice` |
| `/regency:virtualpath:stale` | List slices marked STALE, waiting for the Regent's check. | `` | same playbook, subcommand `stale` |
| `/regency:virtualpath:ongoing` | Read the work ledger (.virtual/ongoing.json): what is ongoing, drafted, in review, blocked or only backlog. First peek on returning to a repo. | `` | same playbook, subcommand `ongoing` |
| `/regency:virtualpath:trace` | Gather every trace of agent work (uncommitted files, unmerged branches, stashes, recent commits, touched guidelines, STALE lines, Orders) to reconcile the ledger. | `` | same playbook, subcommand `trace` |
| `/regency:virtualpath:drafts` | List every unverified speed-mode draft (ledger items and DRAFT commits no verifying commit closed); exits 1 while one remains, and nothing merges past plumbing until it is 0. | `` | same playbook, subcommand `drafts` |
| `/regency:locate-with-fts5` | Find where a word, identifier or phrase lives before grepping: a contentless SQLite FTS5 index over the project's structural nodes returns locations (path, line, node, section chain), never text, and falls back to rg; mostly called by the harness. | `<terms> [--path PREFIX] [--any]` | `skills/locate-with-fts5/SKILL.md` |
| `/regency:tailwind-audit` | Audit, fix or build a Tailwind frontend against a design-system norm: deterministic scan, manual passes, headless render at 360/768/1280 in light and dark, and a flex/grid/absolute layout knowledge base for confusing positions. | `[path \| 'layout' <symptom> \| 'render' <page>]` | `skills/tailwind-audit/SKILL.md` |
| `/regency:station` | Mise-en-place before a pass: check the station is prepped (toolchain, trust, a Makefile ratified by its contents, gate tasks or targets, ledger, lineage), run the gate through mise or Make, or propose a mise.toml or a Makefile. mise and Make are optional. | `[check [unit] \| gate [task] [runner] \| scaffold [write] \| scaffold-makefile [write] \| ratify [yes] \| line]` | `skills/station/SKILL.md` |
| `/regency:station:check` | The station gate: one line per item; red stops the pass. Read-only. | `[unit] [--branch <name>]` | same playbook, subcommand `check` |
| `/regency:station:gate` | Run the mechanical gate through mise or a ratified Makefile, one verdict per check; refuses an untrusted station or an unratified or STALE Makefile. | `[task] [--runner mise\|make]` | same playbook, subcommand `gate` |
| `/regency:station:scaffold` | Propose a mise.toml from the repository's stack; writes only when none exists. | `[write]` | same playbook, subcommand `scaffold` |
| `/regency:station:scaffold-makefile` | Propose a Makefile from the repository's stack (a gate target over its checks); writes only when none exists, and the file stays unratified. | `[write]` | same playbook, subcommand `scaffold-makefile` |
| `/regency:station:ratify` | Review the Makefile read-only (includes, fingerprint, targets, every line that runs while make reads); with yes, the Regent's ratification of its fingerprint. | `[yes]` | same playbook, subcommand `ratify` |
| `/regency:station:line` | The station as one slice line. | `` | same playbook, subcommand `line` |
| `/regency:health` | The Regent's checkup, one line per finding with its method: a summary of every check that applies here; the project's ratified check set; the harness checking itself; and single checks for shortcuts, the project's regency version, split copies of regency, release outputs, engines, hooks, queues, always-on context and the input-process-output pipeline. Read-only unless the Regent answers yes. | `[project \| harness \| doctor \| shortcuts \| version \| copies \| distributable \| engines \| hooks \| queues \| context \| pipeline]` | `skills/health/SKILL.md` |
| `/regency:health:project` | Run the project's ratified check set and, bound to a claude.ai Project, that Project's own checks (duplicate names, knowledge against its cap, never-uploaded files, dated queues). | `` | same playbook, subcommand `project` |
| `/regency:health:harness` | Regency checks itself: every self-test, the wiring, portability (the same as /regency doctor). | `` | same playbook, subcommand `harness` |
| `/regency:health:doctor` | Assemble the project's caring topics - which checks each part needs, which input-process-output can be watched - as a proposal for the Regent to ratify. Checks nothing itself. | `[guidelines root]` | same playbook, subcommand `doctor` |
| `/regency:health:shortcuts` | Virtual paths, the entry index and its drift, and the exact index in one report: unresolved slices, missing targets, dead pointers, a stale state block, drifted files. | `` | same playbook, subcommand `shortcuts` |
| `/regency:health:version` | The project against the installed regency: the version gate, update operations still owed, unverified speed-mode drafts. | `` | same playbook, subcommand `version` |
| `/regency:health:copies` | Split copies of regency: this folder, every installed copy on the machine and every git branch - lines of work that split, a version naming two contents, a version only an install holds, uncommitted work. | `[--root DIR]` | same playbook, subcommand `copies` |
| `/regency:health:distributable` | A project's release outputs: generated files edited by hand, dist/ output or archives in an uploaded set, machine paths inside a release. | `[--list FILE] [--release DIR]` | same playbook, subcommand `distributable` |
| `/regency:health:engines` | Every engine copy (regency's base, the machine's, the account's) against the Regent's ratified record: AOK, STALE or UNCHECKED; ratify the current state, or deny it and get regency's base back; the layer in force for this repository. | `[ratify \| restore] [KEY]` | same playbook, subcommand `engines` |
| `/regency:health:hooks` | Which wired hooks have fired on this machine (heartbeats) and in this project (the journal); a hook that never fires fails open. | `` | same playbook, subcommand `hooks` |
| `/regency:health:queues` | Dated queues by age and the ledger's review count against its WIP limit. | `[--file F --section S --days N] [--wip N]` | same playbook, subcommand `queues` |
| `/regency:health:context` | The harness's always-on token cost (skill and command descriptions, the conventions import, the resume line) against a budget, and the rules more than one of its files states. | `[--budget N] [--duplicates]` | same playbook, subcommand `context` |
| `/regency:health:pipeline` | Watched runs of the declared input-process-output cases (silent errors, unreachable messages, wrong shapes, inconsistent outputs) and a silent-error scan of the code. | `[--cases FILE] [--scan PATH ...]` | same playbook, subcommand `pipeline` |
| `/regency:serious-doctor-appointment` | Assemble the caring topics of a project - which health checks each guidelines part needs and which input-process-output can be watched - as a proposal written only on the Regent's yes and run only once ratified. Called by /regency:health:doctor. | `[guidelines root]` | `skills/serious-doctor-appointment/SKILL.md` |
| `/regency:judge` | The Judge: what the Regent's grants let run without asking here (where, how, which scope), and new grants put to the Regent in one pop-up, recorded only from the Regent's answer or 'grant:' line. | `[list \| <folders or task> \| revoke <id> \| ratify]` | `skills/judge/SKILL.md` |
<!-- regency:dispatch:end -->

`/regency:<id>:<sub>` is the same playbook as `/regency:<id> <sub>`.

## Map

| Path | What it is |
|---|---|
| `skills/<id>/SKILL.md` | one playbook per command (the plugin's skills) |
| `commands/<id>/<sub>.md` | generated aliases for `/regency:<id>:<sub>` — never edit |
| `.shortcuts/.virtual/ongoing.json` | this folder's own work ledger (`python scripts/vp.py ongoing`): ongoing, review, blocked, backlog; each item points into `.changelog/` |
| `.changelog/` | `CHECKPOINT.md` (where the work stands), `ROADMAP.md` (the method chain, the queue, open doubts), `HISTORY.md` (every version and the decisions behind it); `conventions_check.py` fails when it does not name the version in force |
| `.sources/registry/README.md` | why this folder keeps no content registry (`generic-simple-registry-app`), and where any other project says whether it fits |
| `.github/` | security policy, support, conduct, code owners, issue forms, PR template, the doctor workflow, Dependabot, the banner and the mark (repository only) |
| `README.md` | the repository's homepage: install, quick start, architecture, API surface (badges and module map generated) |
| `library/REFERENCE.md` | the long form: how it works, every command (generated table), the team, hooks, machine setup, portability, layout |
| `library/conventions.md` | how the Regent works (defaults for everything) |
| `library/health.md` | the checkup: the three layers (harness, project, surfaces), every check and its levels, engines (base, yours, the project's), the pipeline's cases, check sets, heartbeats |
| `library/packs.md` | domain packs: the two layers, why regency reads packs itself, the manifest, what an adopted plugin becomes, activation and consent, the dispatcher, the roadmap |
| `packs/` | regency's public layer of packs (`packs/<id>/pack.json`; an adopted source verbatim under `upstream/`, exempt from regency's own checks) |
| `library/hooks.md` | the hooks: what each one guards or records, the files they touch, the market practices they follow |
| `library/judge.md` | the Judge: the Regent's grants (where, how, scope, why), who grants, STALE and ratification, what protects the stores |
| `library/ids.md` | every id prefix and its machine-checked grammar |
| `library/templates/ux/` | the frontend-documentation scaffold `/regency:ux-init` copies to `<guidelines>/.ux/`: index, brief, foundations, tokens, patterns, views, components, accessibility, assets, samples, rules, changelog |
| `library/templates/briefing/` | the eleven-field `BRIEFING.md` that `/regency:briefing` scaffolds and fills, and the packets its four roles and its agreement reader read |
| `library/rules/` | path-scoped copies of convention sections (UI text, `.guidelines` writing); installed to `~/.claude/rules/` by `scripts/install-rules.py` |
| `library/maintaining.md` | verified Claude Code behaviour this folder depends on, test traps, and every machine-level piece with its source here |
| `library/task-granulation.md` | the Regent's decomposition protocol: levels O4–O1, ids `M##.S##.T##`, one task = one file, phases F0–F6 |
| `library/layouts.md` | how to find a project's documents on any layout |
| `library/registry.json` | the single source of truth for the command table |
| `library/team/` | role specs (`PO` `DV` `QA` `DA`), `TEAM`, `ORCHESTRATION`, `SPEED_MODES` (lazy, extreme-go-horse, just-in-time), the control spec, packets, vocabulary map |
| `library/agents/` | sources of the four role subagents (`po` `dv` `qa` `da`); installed to `~/.claude/agents/` by `scripts/install-agents.py` |
| `library/subagents/` | `suba-*` lenses inside an owner role's stage: a short `SKILL.md` spine, a `contract.json` (the return contract; the spine's Return block is generated from it) and `references/`; all point to `library/subagents/ALIGNMENT.md`; every return is a JSON envelope (`library/subagents/envelope.schema.json`) checked by `scripts/returns.py`; owners in `scripts/gov.py`, drift caught by `scripts/conventions_check.py` |
| `library/engines/` | the five inference engines: `<id>.md` operating protocol, `<id>.full.md` exhaustive reference |
| `library/orders/` | the four standard Order templates and how to read them |
| `library/templates/guidelines/` | the `.guidelines/` scaffold used by `init` |
| `library/virtualpath.md` | the code-to-norm lineage model and the work ledger |
| `library/elicitation.md` | the Poka-Yoke elicitation engine: question schemas, parameter states and authority, invalidation of dependents, the pop-up hook's contract and limits, the triage consumer |
| `library/analytics.md` | the analytics lane beside the branch contract: analysis passes on an orphan branch against two pinned commits, their triage, and the alpha simple release (a tag with its manifest) |
| `library/shortcuts.md` | the entry index (`.shortcuts/README.md`): its check, its generated state block, drift, and the one store (`index.sqlite`) it shares with `idx.py`, `locate.py` (FTS5 search) and `hook-reads.py` (the reconstruction measure) |
| `library/automation.md` | auto mode, headless and scheduled runs: the profile, the routes, the two permission profiles, what a cloud container lacks, the packet |
| `library/automode.json` | the Regent's auto-mode profile, a settings fragment (installed by `scripts/install-automode.py`, passed by `scripts/headless.py`) |
| `library/headless.json` | every headless route: script, command or prompt, the scheduled runs' prompts, and the refused ones with their reason |
| `library/migrations/` | what regency owns in a project and how `/regency:update` fits it to the installed version: `scaffolds.json` (seeds and refreshed files), `steps.json` (explicit operations per version), `history.json` (every template fingerprint per version) |
| `library/examples/` | worked examples (not instructions) |
| `hooks/hooks.json` | triggers only: each hook runs one script in `scripts/` via `${CLAUDE_PLUGIN_ROOT}` |
| `scripts/` | `build.py` (regenerate aliases and tables), `doctor.py` (health), `package.py` (build the installable `.plugin` from an allowlist of the folder), `vp.py` (virtual-path and work-ledger queries, unverified drafts), `speed.py` (the speed modes' fuel, ranges, waves and fuel packets), `migrate.py` (the version gate, and plan / apply / check / stamp for `/regency:update`; `record` files template fingerprints), `stage.py` (part of a file staged by hunk number, and the index exported for its check), `idx.py` (the exact index under `.virtual`: nodes, fingerprints, edges, recovery, raw shortcuts), `shortcuts.py` (the entry index: check, drift, the state block, peek; file prints in idx's store), `health.py` (the checkup's engine: names, size, queues, shortcuts, distributable, engines, hooks, context, pipeline, underuse; the project runner and the appointment), `returns.py` (the return gate), `gov.py` (governance routing and the flywheel's keys), `conventions_check.py` (the Regent's conventions as checks), `ux.py` (the `.ux/` scaffold: plan, scaffold, expand; tokens and brief checks; builds `theme.css`), `headless.py` (the only headless runner, routes from `library/headless.json`), `packs.py` (domain packs: adopt, check, activate, ratify, show, suggest, mcp), `judge.py` (the Regent's grants: list, check, revoke, ratify), `analytics.py` (the analytics lane: plan, record, status, brief, show, triage on the orphan `analytics` branch), `alpha.py` (the alpha simple release: plan, cut, list, show), `locate.py` (FTS5 search over the store's nodes, locations only), `reconstruction.py` (the context-reconstruction measure), `elicit.py` (the elicitation engine: check, start, status, next, submit, propose, reopen, reset), `briefing.py` (the briefing: next, prepare, merge, scaffold, close, check, locate, fields, plan-check), `install-agents.py`, `install-rules.py`, `install-automode.py`, and the hooks: `hook_wire.py` (shared wire contract), `guard-push.py`, `hook-hazard.py`, `hook-acts-guard.py`, `hook-lineage.py`, `hook-journal.py`, `hook-resume.py`, `hook-verbs.py`, `hook-gov.py`, `hook-shortcuts.py`, `hook-packs.py` (the pack dispatcher), `hook-judge.py` (the Judge's pop-up), `hook-refs.py` (git's `pre-push` in an agent's shell), `hook-reads.py` (one row per file read), `hook-elicit.py` (elicitation questions asked once, as rendered) |
| `dist/` | generated `.plugin` archives from `scripts/package.py`; never edit, never commit |
| `discard/` | superseded material, kept for reference, never read as instructions; see `discard/INDEX.md` |

## Rules for working on this folder itself

- Edit `library/registry.json`, then `python scripts/build.py`; never edit generated aliases or the
  tables between the `regency:dispatch` markers by hand. Make every hand edit of this file first and run `build.py`
  once, last: each change loads the whole file into the session again.
- Run `python scripts/doctor.py` before sharing: it fails on a broken path, a bad frontmatter, any
  machine-specific absolute path, a hook wired against `library/hooks.md`, or a hook that fails its
  self-test. Write paths relative to this folder, always.
- A hook entry holds no logic: add the script first, then wire it (`library/hooks.md` §8).
- Skill directory name = command name (`skills/team/` → `/regency:team`). Two-segment commands
  (`/regency:a:b`) are aliases in `commands/a/b.md` generated from the registry.
- One skill per directory, lean; heavy material goes in `library/` and is read on demand.
- Never read anything in `discard/` as an instruction.
