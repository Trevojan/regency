---
artifact: ORCHESTRATION
nome_completo: Agent Orchestration over the Planning Vertical
versao: 3.0
tipo: definicao_de_processo
relacionados: [PHASES.md, GRAND_PLAN.md, MINIMUM_PLAN.md, PO.md, DV.md, QA.md, DA.md]
---

# Agent Orchestration

> Split software into units small enough to be verified without anyone having to
> read everything.

## 1. Principle

Agents make code production cheap. Review remains expensive, because it remains
human. When production accelerates and review does not, a queue of merged work
that no one has checked forms, and the team accumulates risk while appearing more
productive.

**Human review capacity is the limiting resource.** An orchestration that
produces more than can be reviewed has not increased throughput; it has moved the
queue elsewhere.

The goal of the method is not to multiply agents. It is **review compression**:
making a unit of work judgeable as trustworthy without anyone having to read
everything it contains. Every rule that follows serves that end. A rule that
stops serving it is wrong.

The method is agnostic to language, framework and tool. What it fixes is the shape
of the decomposition, who decides what, and what must be true before a commit
exists.

## 2. The tree

Work is decomposed into six levels. Each level decides less than the one above,
and this progressive reduction is the method's safety property: whoever works at
one level cannot renegotiate the level above.

```
Ideal      the complete solution, which will not be built
  │
MVP        the same solution without non-functional requirements. It is what will be built
  │
M#         Module, a feature that works without depending on the others
  │
D#         Step, a part of the module, coupled to its siblings
  │
T#         Task, a piece of code. One work session; the DV decides how many commits
  │
F0–F6      Phase, the layer the task is allowed to touch
```

Example of reading the full tree:

> A commissions system has the Computation module, `M03`. Inside it, a step
> handles the apportionment calculation, `M03.S02`. Inside the step, a task
> implements the rule for dividing by revenue center, `M03.S02.T04`, and declares
> that it will touch only from contract to exposure, `[F1–F3]`. Requiring a change
> to the interface, `F5`, stops the task and returns it to whoever defined it. It
> does not widen itself.

## 3. Ideal and MVP

**Ideal** is the complete solution to the problem situation that gave rise to the
project. Also referred to as MAX; it lives in `GRAND_PLAN.md`.

**MVP** is the same plan without any non-functional requirement, entirely
pragmatic. Also referred to as MIN; it lives in `MINIMUM_PLAN.md`.

The Ideal is never given to an agent as a target. It exists to make the MVP
defensible by contrast: without the Ideal written down, no one knows what was cut
or why. Handed to an agent as a target, it produces scope inflation with no
counterweight, because the agent has no cost model and no share of the
maintenance burden. The Ideal may be cited as justification; never pursued.

The MVP is the system's only termination condition. Each task ends on its own, and
none of them knows when the project is over. Only the human closes it, and it is
the MVP that says when. Without an MVP there is no completion, there is only
fatigue.

## 4. Module

A module is a feature that works without depending on the others. Independence is
not organizational convenience: it is the precondition for two agents working at
the same time without colliding. One workspace per module, one branch per module.

Two agents inside the same module is a false economy. They contest the same
contract vocabulary, and reconciling that costs more than the parallelism
yielded. A module large enough for two agents is, in fact, two modules that have
not yet been separated.

Completing a module means finishing all of its content: all steps closed and the
non-functional checklist clean. The effect is to release a new feature to
production. It is not a progress marker, it is delivery.

## 5. Step

Steps are parts of a module. Unlike modules, they need not work decoupled: they
carry the concepts that, added together, make the module functional.

A step may contain a non-functional requirement, such as frontend animation or a
backend utility, with no harm at all. What it cannot do is stay invisible: being a
condition for delivering the module, it is in the module's checklist, markable
and countable.

**Delivered is not closed.** A step with all tasks completed is ready for
sign-off. The gate is what closes it. Until the gate passes, the step counts as
open. A report that marks a step as done because the tasks are finished is
reporting engineering and calling it delivery.

## 6. Task

A task is pure code, with norms and conventions applied. It is the smallest
dispatchable unit.

**One task, one work session, one or more commits.** The DV decides how many commits a
task takes. What holds the mapping together is that the commit is the object of review:
every commit belongs to exactly one task and cites it, and no commit spans two tasks. A
commit that belongs to no task, or to two, detaches the granularity of review from the
granularity of the plan, and the plan stops describing the repository.

A reopened task is a new session, labelled as a reopening, with clean context and
an explicit declaration of what is being re-entered. It is not a continuation of
the previous context.

Every task has a state:

| State | Meaning | Counts toward progress |
|---|---|---|
| `active` | In progress or to do | Yes |
| `blocked` | Stopped by an external dependency | No |
| `revoked` | Cancelled by a recorded decision | No |

A revoked task is not a pending task. Counting it as pending contaminates every
sum above it.

## 7. Phase

Phases are not stations on an assembly line. Nothing leaves one phase and enters
the next. They are layers of depth of the system, each with an owner:

| F | Name | Owner | Contribute | Never |
|---|---|---|---|---|
| **F0** | Norm | Human + PO | QA (ambiguity), DA (measurability) | An agent authoring alone |
| **F1** | Contract | DV | DA (shape of `Ev`/`Cmd`), QA (testability) | PO deciding types |
| **F2** | Rule | DV | QA (coverage, before implementing) | PO, DA |
| **F3** | Exposure | DV | QA, DA | PO widening |
| **F4** | Consumption | DV | QA | — |
| **F5** | Surface | DV | QA, PO (acceptance) | DA |
| **F6** | Closure | PO decides, DV+QA+DA supply | — | An agent accepting itself |

A task declares a **span**, the range of phases it is allowed to touch.
`M03.S02.T04 [F1–F3]` may only work from contract to exposure. The span
determines which roles take part in that task.

There is no progress from F0 to F6. A task does not advance from phase to phase;
it is contained in the span it declared. Leaving the span is a containment
failure, not progress.

F0 is anchored in a human. An agent authorized to write norms writes the norm that
justifies the code it has already produced. Norms are the court of appeal and the
defendant does not compose the court. An agent may draft a norm and propose an
identifier; a human ratifies it before any rule cites it.

F6 is never self-accepted. Whoever produced the increment does not declare it
ready. The PO accepts, on the QA's risk opinion.

## 8. Identifiers

The code of any object comes from its position in the tree:

```
M04                  module 4
M04.S02              second step of module 4
M04.S02.T03          third task of that step
M04.S02.T03 [F1–F3]  the same task, with the declared span
```

Identifiers are derived, never typed. If the position changes, the code changes.
A hand-written code diverges from the tree, and from then on the plan stops
describing the repository.

## 9. Execution order

The tree says what belongs to what. It does not say what to do first.

If module `M01` is only ready once step `S03` of `M04` is resolved, `M04.S03.T*`
is handled so as to deliver `M01` as early as possible. Every task may declare
which module it unblocks, and the path to a delivery is assembled from those
declarations, not from the numbering.

The order changes over the course of the project, and that is expected. The gain
is not in the plan's immutability: it is that, once defined, whether altered
later or not, what remains is to follow the sequence and conclude topic by topic.

## 10. Roles

Four roles take part. They may be people or agents; the interface is the same.

| Acronym | Role | Answers for |
|---|---|---|
| **PO** | Product Owner | What is worth building and in what order |
| **DV** | Developer | How it works, and at what maintenance cost |
| **QA** | Quality Analyst | Whether it really works, and how it breaks |
| **DA** | Data Analyst | What the data support, and with what confidence |

`PO.md`, `DV.md`, `QA.md` and `DA.md` define identity, scope, input and output
contracts with acceptance condition, and anti-patterns of each role. They serve
directly as agent specification. Agent prompts written separately create a second
source of truth that diverges from the first.

## 11. Context isolation

Separating agents by role does not serve speed. It serves to make each role
unable to see what would corrupt its judgment.

| Agent | Receives | Cannot receive |
|---|---|---|
| PO | Norms, backlog, metrics, the QA's risk opinion | Implementation reasoning |
| DV | Story and acceptance criteria, `PHASES.md`, F3 manifest, previous code | The PO's internal debate on priority |
| QA | Acceptance criteria, the artifact, the diff, the manifest | The DV's reasoning or justification |
| DA | Business question and the associated decision, schema, event spec | The expected answer |

The QA line is the most loaded. A QA agent that reads the DV's explanation of why
the code is correct agrees with it. Agreement is the default failure mode of a
language model reviewing language model output. The QA receives only artifacts:
the diff, the tests, the criteria, the lint result. Never the narrative.

The DA line is the same failure in another form. An analysis told the expected
result finds that result.

From this follows the general rule: agents do not exchange reasoning, they
exchange artifacts. A manifest, a signature, a bug report, a test. Reasoning
transferred between agents is unverifiable and accumulates error silently; an
artifact can be checked.

## 12. Coordination

Someone, a person or a process, selects the module, sequences the tasks,
dispatches the agents, runs the gate and routes returns. This coordination does
not constitute a fifth role. It has no opinion on product, code, quality or data,
owns no phase and authors no artifact.

A coordination that starts issuing product judgment has become a role without
accountability: outside the contract tables, invisible to the checklist,
answering to no one.

## 13. Gate

The gate is the set of mechanical checks that runs when a task ends, before any
person or QA agent sees anything:

| Check | Verifies |
|---|---|
| **Rule A** | Legality of the declaration: what was declared is declarable at that point |
| **Rule B** | Direction of reference: nothing references a layer it should not |
| **Tests** | The suite passes, and a failing test preceded the rule change |
| **F3 manifest diff** | The exposed surface has not grown without declaration |

For a person, these rules prevent drift over time. For an agent, they are the
compression mechanism: a machine-verifiable claim that the output is where it says
it is, which removes from the human the largest category of review work.

Output that fails the gate is not reviewed, it is returned. A high return rate at
the gate is good and cheap, and indicates that the gate works.

## 14. The cycle of a task

```
                      MVP  (termination condition, in the human's hands)
                       │
       ┌───────────────┼───────────────┐
      M01             M02             M03      ← parallel, isolated workspaces
       │
   S01 S02 …                                   ← serial within the module
       │
   ┌───┴───┐
   │  T##  │                                   ← one task, one session, one or more commits
   └───┬───┘
  span [F1–F3]
       │
  PO → QA → DA → DV → QA → PO                  ← roles, exchanging only artifacts
       │
  GATE: Rule A, Rule B, tests, manifest diff
       │
  HUMAN REVIEW  ← the scarce resource
       │
  the commit(s)
       │
  the step closes when the gate of S## passes
       │
  the module is completed when all S## close → feature in production
```

**1 · Frame (PO).** Issues the story: problem, acceptance criteria, what is out of
scope, the declared span and the citation of the F0 norm it serves. Rejected if
the span is not declared or the norm is not cited.

**2 · Challenge (QA).** Reads the criteria before implementation and returns the
ambiguities. It is the cheapest defect removal in the cycle and the one most often
skipped. An ambiguity found here costs a sentence; found at the surface, it costs
an entire task.

**3 · Model (DA, when applicable).** When touching an event, a command or anything
measured, the DA specifies name, trigger, payload, types and mandatory or optional
status before the DV implements. Instrumentation added afterward produces data
without history, and data without history answers no question.

**4 · Build (DV).** Implements strictly within the span. A need to exceed the span
stops the task and returns it to the PO, with no silent widening. Span violation
is the main containment failure in agent-generated code.

**5 · Gate (machine).** The four checks of section 13. Failure returns to the DV
without consuming the attention of the QA or the human.

**6 · Verify (QA).** Artifacts only. Issues a risk opinion, not a verdict: open
defects, severity, and explicitly what was not covered. "Approved" is not QA
output; "approved with residual risk X" is.

**7 · Accept (PO).** Decides on the risk opinion. Accepting with known defects is a
legitimate decision, and recording it is the point.

**8 · Close.** Changelog, documentation, backlog adjustment, manifest change if the
exposed surface grew. Then the commit or commits.

## 15. The review packet

The human does not review the code. The human reviews the packet:

- the declared span against the span actually touched
- the gate result
- the F3 manifest diff, normally empty and noisy when it is not
- the QA's risk opinion
- the diff, read last and selectively

When the packet is trustworthy, most tasks are approved on the first four items.
That is the throughput mechanism.

When the packet stops being trustworthy, the response is to tighten the gate, not
to read more code. Reading more code does not scale, and agents produce faster
than anyone reads.

## 16. Task checklist

The checklist answers the question "what remains to complete this" without having
to open the code files. Whoever resumes interrupted work reads these marks and
finds where it stopped, whether a new person on the team or the next agent.

- [ ] The task cites an F0 norm ratified by a human
- [ ] Phase span declared before dispatch
- [ ] QA challenged the criteria before implementation
- [ ] DA specified the instrumentation before the DV · **conditional**
- [ ] Phases touched within the declared span
- [ ] Rule A and Rule B pass
- [ ] Tests pass, and a failing test preceded the rule change
- [ ] F3 manifest diff empty or explicitly declared · **conditional**
- [ ] QA risk opinion issued, naming what was not covered
- [ ] PO accepted, with known defects recorded
- [ ] Human reviewed the packet
- [ ] Every commit cites this task, and none spans another task

Each item takes one of three states: `pending`, `met` or `not applicable`.
The third is mandatory because two items are conditional. A task that does not
touch data will never have DA instrumentation and, counted out of twelve, would
never reach one hundred percent. **The denominator is the number of applicable
items.** Marking "not applicable" is a recorded decision, not an omission.

The resumption rules live in the project's guidelines folder (`Docs/.guidelines/` in the classic layout; `library/layouts.md` finds it on any layout). A norm, a convention or a
defect pattern that exists in `CHANGELOG.md` or `RESUMING.md` but did not reach
the canonical location is half written: that is where the next agent looks, and
where it does not find it.

## 17. Version

The version number is computed from the tree, never typed:

| Field | Derives from |
|---|---|
| **major** | There has been an official deployment to production |
| **minor** | Number of completed modules |
| **patch** | Number of steps with the gate closed |
| **+hash** | The measured revision |

The principle behind it: a number that appears in two places has a single origin.
A development dashboard and a customer report that disagree indicate that one of
the two types what it should compute.

## 18. Failure modes

| Failure | How it appears | Countermeasure |
|---|---|---|
| Span leakage | The diff touches phases outside the declared span | Gate check: declared against touched |
| Norm invention | A norm appears without human ratification | F0 requires a human signature |
| Sycophantic review | The QA approves everything | The QA does not receive the DV's reasoning; track the escape rate |
| Self-acceptance | Whoever produced it closes its own task | Closing requires a different role |
| Module contention | Two agents in the same contract vocabulary | One agent per module |
| Silent widening | The exposed surface grows inside another commit | Manifest diff in every packet |
| Context leakage | An agent cites information it never received | Isolated contexts; treat as a containment bug |
| Invented code | A typed identifier diverges from the tree | Identifiers derived from position |
| Falsely closed step | Completed tasks counted as closure | Closing requires the gate, not just the tasks |
| Progress by phase | A task reported as advancing from F0 to F6 | Phase is depth; measure by the checklist |
| Review debt | The queue of merged and unreviewed work grows | Stop dispatching. The queue is the ceiling |
| Plan drift | Commits stop corresponding to tasks | One session per task; every commit cites its task; no commit spans tasks |

The last two kill the system. The rest are noisy and, for that reason,
survivable.

## 19. Health metrics

- **Review latency**, from dispatch to the human decision. The real throughput
  number.
- **Merged and unreviewed**, which must tend to zero. When rising, dispatch less.
- **Span violation rate**: tasks that touched undeclared phases.
- **QA escape rate**: defects that passed through the QA and failed in human
  review or in production. When rising, the QA agent has become sycophantic.
- **Gate return rate**, whose high value indicates the gate is working.
- **Tasks per module before integration**: long sequences hide divergence.
- **Norms drafted by agents against norms ratified by humans**. A rising ratio
  indicates the court of appeal being packed.

The first two deserve the same prominence as the test count. They are what lock up
the system; the test count describes what has already passed.

## 20. Anti-patterns

- Giving the Ideal to an agent as a target
- Parallelizing inside a module
- Letting an agent author and cite its own norm
- Passing reasoning between agents instead of artifacts
- Showing the QA the implementer's justification
- Telling the DA the expected result
- A coordination that develops product opinion
- A QA verdict of "approved" with no statement of residual risk
- Widening the exposed surface as a side effect
- Increasing the number of agents while review latency rises
- Reopening a task by continuing the previous context
- Writing agent prompts that duplicate the role documents
- Typing an identifier that the tree already determines
- Counting a revoked or blocked task as pending
- Declaring a step closed before the gate passes

## 21. Adoption order

Adoption starts with the gate, not with the agent topology.

1. **Gate first, no agents.** Rule A, Rule B, manifest diff and span check,
   running by hand if necessary. An untrustworthy gate makes agents produce
   garbage faster.
2. **One role.** Only the DV, with the human covering PO, QA and DA. You learn
   where span leakage happens in that codebase.
3. **QA, isolated.** Artifacts only. An escape rate at zero for several tasks in a
   row is grounds for suspecting sycophancy, not for celebration.
4. **DA**, when retroactive instrumentation starts to hurt.
5. **Parallel modules**, last, and only with review latency stable in a single
   module.

Each stage sustains its metrics before the next. The system's ceiling is review
capacity at all of them, and adding agents before the gate is strict only raises
the queue.

## 22. Glossary

| Term | Definition |
|---|---|
| **Ideal** (MAX) | The complete solution to the originating problem. It will not be built |
| **MVP** (MIN) | The Ideal without non-functional requirements. It is what will be built |
| **Module** (`M#`) | Feature that works without depending on the others. Unit of parallelism |
| **Step** (`D#`) | Part of the module, coupled to its siblings. Closes through the gate |
| **Task** (`T#`) | A piece of code. One session; one or more commits, each citing the task |
| **Phase** (`F0`–`F6`) | Layer of depth the task may touch |
| **Span** | The range of phases the task declared it would touch |
| **Gate** | Rule A, Rule B, tests and manifest diff. Runs before the human |
| **Packet** | The summary the human reviews in place of the code |
| **Risk opinion** | QA output: open defects and what was not covered |
| **F3 manifest** | The list of what the module exposes to the outside |
| **Delivered** | All of the step's tasks completed. Not yet closed |
| **Closed** | Delivered and with the gate approved |
| **Completed** | Module with all steps closed. Goes to production |
## 23. Gears: which engine runs each role

> Norm: EMS-002/ORD-0003. This section is the one definition of gears. Every other file points here
> with the literal `library/team/ORCHESTRATION.md §23` and restates none of it.

§21 decides which roles are agents. This section decides which engine runs each role and the
coordination, how that changes, what is recorded, and what the receiving engine loads.

| Term | Definition (EMS-002/ORD-0003) |
|---|---|
| **Gear** | the engine assignment of the four roles and of the coordination at one moment, recorded with its time and its reason |
| **Shift** | the Regent’s declaration that moves one or more roles, or the coordination, to another engine; the receiving engine owns every later stage of those roles until the next shift |

The engines are Codex, Claude and the human. The roles are PO, DV, QA and DA (§10), and the
coordination is that of §12. A stage boundary is the moment between one stage's stored return and
the dispatch of the next stage (`skills/team/SKILL.md` Step 3).

### 23.1 Who shifts, and how a shift is undone

- Only the Regent shifts. The coordination never shifts on its own, including when an engine fails or reports spent capacity.
- A gear assigns each of PO, DV, QA, DA and the coordination to exactly one of Codex, Claude or the human at a time.
- A shift takes effect at the next stage boundary. A stage already dispatched finishes on the engine that holds it, unless that engine stops (23.2). From then on, the receiving engine owns every later stage of the shifted roles until the next shift.
- A shift is undone only by a later shift. An earlier gear record or shift record is never edited (TEAM §7.9).

### 23.2 A stage the engine could not finish

What counts as a stop is a closed list of events:

- (i) the engine reports its capacity or quota spent during the stage;
- (ii) the dispatch call returns an error, or times out with no return;
- (iii) the stage's session ends and its output has no terminal-state line (`library/team/references/packets.md` §1);
- (iv) the Regent declares the stage stopped.

A return that carries any terminal state is not a stop.

- When a stop occurs, the stage stops.
- Whatever output exists, even if it is empty, is stored as it is, with its SHA-256, and marked partial.
- The pass waits for the Regent's decision. The Regent may shift, or may re-dispatch the stage on the same engine.
  - A re-dispatch is not a shift. It leaves the gear unchanged.
  - It is recorded as a Regent decision in the decisions register the pass uses (`skills/team/SKILL.md`, "Sources"), not as a gear record or a shift record.
  - Until the Regent decides, the stage stays `blocked`, with the engine that the gear in force names.
- In either case, the engine the Regent names runs the stage again as a fresh stage (§6).
- The partial return is kept for the Regent and is not an input to the new run.

### 23.3 What the receiving engine loads

At every stage boundary, the engine that runs the next stage loads that stage's row, and the
engine of the coordination loads the last row. There is one row for each stage of
`skills/team/SKILL.md` Step 3 and one for the coordination; the stage is named at the start of
cell 1. Each cell holds a value or n/a — <reason>.

| 1 Role spec | 2 Pass declaration | 3 Gear records in force | 4 Packets and stored returns | 5 Open returns | 6 Open escalations | 7 Regent's decisions | 8 Withholdings |
|---|---|---|---|---|---|---|---|
| **Frame** · PO: the project copy first (`library/layouts.md` §3), else `library/team/PO.md` | the stored Pass Declaration of the pass | the records its `engines` line cites (23.4) | the Frame packet, and every stored Frame and Challenge return of the unit, each with its SHA-256 | the open returns routed to PO | the open escalations of the unit (TEAM §7.8) | every Regent decision the pass cites, from its decisions register | DV's implementation reasoning; the diff (`library/team/references/packets.md` §2, row PO) |
| **Challenge** · QA: the project copy first (`library/layouts.md` §3), else `library/team/QA.md` | the stored Pass Declaration of the pass | the records its `engines` line cites (23.4) | the Challenge packet, and the stored Frame return it challenges, each with its SHA-256 | the open returns routed to QA | the open escalations of the unit (TEAM §7.8) | every Regent decision the pass cites, from its decisions register | DV's reasoning in any form (`library/team/references/packets.md` §2, row QA) |
| **Shape** · DA: the project copy first (`library/layouts.md` §3), else `library/team/DA.md` | the stored Pass Declaration of the pass | the records its `engines` line cites (23.4) | the Shape packet, and the stored Frame return, each with its SHA-256 | the open returns routed to DA | the open escalations of the unit (TEAM §7.8) | every Regent decision the pass cites, from its decisions register | the hoped-for answer, the PO's expected value, any figure offered as what the result should be (`library/team/references/packets.md` §2, row DA) |
| **Build** · DV: the project copy first (`library/layouts.md` §3), else `library/team/DV.md` | the stored Pass Declaration of the pass | the records its `engines` line cites (23.4) | the Build packet, the stored Frame, Challenge and Shape returns it names and, on a return, the gate log or the bug report as stored, each with its SHA-256 | the open returns routed to DV | the open escalations of the unit (TEAM §7.8) | every Regent decision the pass cites, from its decisions register | the PO's priority debate: backlog deliberation, gate discussion (`library/team/references/packets.md` §2, row DV) |
| **Gate** · n/a — machine stage; the gate runs on the engine that the gear in force gives the coordination | the stored Pass Declaration of the pass | the records its `engines` line cites (23.4) | the stored Build return, with its SHA-256, and the change it describes | n/a — no return is routed to the gate; a red gate sends one to DV (`skills/team/SKILL.md` Step 6) | the open escalations of the unit (TEAM §7.8) | every Regent decision the pass cites, from its decisions register | n/a — a machine stage reads artefacts only and is given no reasoning |
| **Verify** · QA: the project copy first (`library/layouts.md` §3), else `library/team/QA.md` | the stored Pass Declaration of the pass | the records its `engines` line cites (23.4) | the Verify packet, and the stored change notes, gate log, tests and surface diff (`library/team/references/packets.md` §2, row QA), each with its SHA-256 | the open returns routed to QA | the open escalations of the unit (TEAM §7.8) | every Regent decision the pass cites, from its decisions register | DV's reasoning in any form: commit bodies, PR descriptions, session transcripts, the orchestrator's summary (`library/team/references/packets.md` §2, row QA) |
| **Accept** · PO: the project copy first (`library/layouts.md` §3), else `library/team/PO.md` | the stored Pass Declaration of the pass | the records its `engines` line cites (23.4) | the Accept packet, and the stored risk opinion, version verdict and DA analysis if any, each with its SHA-256 | the open returns routed to PO | the open escalations of the unit (TEAM §7.8) | every Regent decision the pass cites, from its decisions register | DV's implementation reasoning; the diff (`library/team/references/packets.md` §2, row PO) |
| **Close** · PO decides; DV, QA and DA supply: `library/team/PO.md`, `library/team/DV.md`, `library/team/QA.md` and `library/team/DA.md`, each project copy first (`library/layouts.md` §3) | the stored Pass Declaration of the pass | the records its `engines` line cites (23.4) | every stored packet and return of the pass, each with its SHA-256 | every open return of the unit | the open escalations of the unit (TEAM §7.8) | every Regent decision the pass cites, from its decisions register | each supplying role keeps the withholdings of its own row (`library/team/references/packets.md` §2) |
| **Coordination** · no role (§12): `skills/team/SKILL.md`, with `library/team/TEAM.md` §3 and §7 | the stored Pass Declaration of the pass | the records its `engines` line cites (23.4) | every stored packet and return of the pass, each with its SHA-256 | every open return of the unit, with its destination | the open escalations of the unit (TEAM §7.8) | every Regent decision the pass cites, from its decisions register | every row's withholdings, applied to the packets it builds; it forwards no withheld item (`skills/team/SKILL.md` Step 4) |

For every row, these also hold:

- The receiving engine re-derives nothing these records hold. It reads each one as stored, against its SHA-256.
- An open return is a return routed under `skills/team/SKILL.md` Step 6 whose destination role has not yet returned its next artefact for the unit.
- The withholdings of cell 8 still apply after a shift: the receiving engine is withheld what the role was withheld before.
- What each engine does not enforce, with its source:
  - Codex: no hooks and no registered role agents, so no tool limits (`codex-plugins/README.md`, "Differences");
  - Claude: a role agent that is not installed falls back to `general-purpose`, marked `tool limits: not enforced` (`skills/team/SKILL.md` Step 5); `python scripts/install-agents.py --check` shows which agents are installed;
  - the human: a person who plays a role is held by no tool limit and no hook, and the declaration says so (`skills/team/SKILL.md` Step 2 check 8).

### 23.4 Records: where they live, and which are in force

Every gear record and every shift record is one file in a record location, which is a folder. The
coordination writes every record, one at a time, so it is the only writer of a record location.

Where the records of a unit are written:

- (i) a dotted-layout project and (ii) a classic-layout project: the folder that the gear and shift records row of `library/layouts.md` §2 names, under the project's guidelines root (`library/layouts.md` §1). Regency itself holds `.guidelines/`, so its live records are case (i).
- (iii) a repository with no guidelines root (`library/layouts.md` §1): a folder outside the repository, which the pass declaration names on its `engines` line, under `records`.
- **The root.** In cases (i) and (ii), record paths are relative to the repository root, the directory that holds `.git`, from which `library/layouts.md` §1 probes. For regency, that is the regency root (`library/layouts.md` §5).
- A path that a record or a declaration writes is relative to that root for a file inside the repository, and absolute, or written with a placeholder this section defines, for a file outside it.
- `<records>` = the record location of the unit: in cases (i) and (ii), the folder of that `library/layouts.md` §2 row under the guidelines root, written relative to the repository root; in case (iii), the absolute path that the pass declaration gives under `records`.
- `<stamp>` = a record's `recorded_at` with every `-`, `:` and `.` removed, for example `20261129T093000000000Z`.
- A gear record is the file `<records>/<stamp>.gear.json`, and a shift record is the file `<records>/<stamp>.shift.json`. `<stamp>` has a fixed width, so the names sort in time order.
- **Dry records.** A declare-only pass may rehearse a shift in a dry location: a folder outside the repository that its declarations name under `records`, marked `(dry)`. Being in that folder is what makes a record dry. Dry records are not part of the unit's live gear history, and no live declaration cites them. The dry location is the one named exception to the location rules above, and every declaration that cites a dry record states it.

Recorded times:

- A gear record or a shift record carries a recorded time strictly later than that of every record already written in the same record location.
- The one exception is a gear record derived from a shift, which carries that shift record's time. Under `gear/v1` no gear record is derived (C2), so the exception has nothing to apply to.

The gear records in force are the latest gear record, plus every shift record whose recorded time is
strictly later than that gear record's, in the order of their recorded times. The definition holds
whether or not the contract derives a gear record from a shift. In a record location that holds
more than one unit, both are read per unit, as `gear_in_force` reads them (23.5).

### 23.5 The record forms: `gear/v1` and `shift/v1`

The contract of record is the DA's stored Shape return of EMS-002/ORD-0003, shape 1. Until the
Regent retires that copy, it stays the contract of record, and the lines below equal it.

#### Contract lines

- **C1.** The contract gives one gear-record form, `gear/v1`, which covers derived and non-derived gear records alike; because no gear record is derived (C2), every gear record has that form and no other.
- **C2.** A gear record is never derived from a shift: writing a shift record writes no gear record, and a gear record is written only on its own trigger (gear record, Trigger), never as a consequence of a shift.
- **C3.** A gear record identifies no shift record: the `gear/v1` form has no field that refers to a shift record, so a reader of a gear record alone can tell that it is not derived from any shift record.
- **C4.** Rule one of Q1a: a derived gear record identifies exactly one shift record; under this contract no gear record is derived (C2), so no gear record identifies any shift record and the rule holds with nothing to apply to.
- **C5.** Rule two of Q1a: at most one gear record is derived from any one shift record; under this contract the number of gear records derived from each shift record is zero.
- **C6.** Within one record location, every record's `recorded_at` is strictly later than the `recorded_at` of every record already written in that location, whatever its form or unit, with no exception, because no gear record is derived.
- **C7.** `recorded_at` is a string matching `^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}Z$`, a valid UTC date and time to the microsecond; two values are compared by ordinal string comparison, which for this fixed-width UTC form is chronological order.
- **C8.** A shift record of a unit is written in the record location that holds that unit's gear record, so both kinds of record of one unit are always in one record location.

#### Encoding (both forms)

- One record per file. The file holds exactly one JSON object (RFC 8259), encoded in UTF-8. One leading byte-order mark is allowed and is not part of the record, because Windows PowerShell 5.1 writes one with `-Encoding UTF8`.
- Member names are case-sensitive. Member order and whitespace carry no meaning.
- A duplicate member name makes the file invalid. JSON parsers disagree on duplicates, so a writer never writes one and a checker refuses it.
- No value is `null`. A `null` fails the type of its field.
- A file that is not one JSON object, a Pass Declaration for example, matches neither form.
- Where record files live, and how they are named, belongs to the playbook and to DV (criterion 5, "Location"). The file name and the path are not fields. A declaration cites a record by its path (criterion 6).

#### Record 1 — the gear record

**Name:** gear record, form `gear/v1`. It implements ORD-0003's `gear`: "the engine assignment of the four roles and of the coordination at one moment, recorded with its time and its reason".

**Trigger:** the opening gear of a unit in a record location. Exactly one is written, when the unit's gear is first recorded in that location, and before any shift record of that unit there. That happens when a pass on the unit is first declared with a gear, or declared again under criterion 7. It states the gear the Regent's recorded decision assigns to the unit. In the dry shift, G0 states the R30 gear. A shift does not trigger a gear record (C2). Neither does a re-dispatch, a stop (criterion 3) or an engine's capacity report.

**Payload:**

| Field | Type | Optionality | Meaning |
|---|---|---|---|
| `form` | string, the constant `"gear/v1"` | required | the record's form and contract version |
| `unit` | string, non-empty, the fully-qualified unit id exactly as the pass declaration's `Unit` writes it, for example `"EMS-002/ORD-0003"` | required | the unit whose roles this gear assigns |
| `recorded_at` | string, per C7 | required | the gear's time (ORD-0003 `gear`: "its time") |
| `reason` | string, non-empty after trimming whitespace; names the Regent's decision that assigns this gear by its register id | required | the gear's reason (ORD-0003 `gear`: "its reason") |
| `assignment` | object with exactly the five members below, and no other | required | the engine of each role and of the coordination |
| `assignment.PO` | string, one of `"Codex"`, `"Claude"`, `"human"` (case-sensitive) | required | engine of PO |
| `assignment.DV` | same enum | required | engine of DV |
| `assignment.QA` | same enum | required | engine of QA |
| `assignment.DA` | same enum | required | engine of DA |
| `assignment.coordination` | same enum | required | engine of the coordination |

**Types:** JSON string and object only. No number, boolean, array or `null` appears. The engine enum is closed: `Codex`, `Claude`, `human`, spelled as the Pass Declaration's `engines` line prints them (`human` as in SKILL Step 2 check 8). A new engine is a new contract version.

**Optionality:** every field is required, and no field is optional. A field the table does not name makes the record invalid (criterion 5, third condition). An object with five fixed members means each of PO, DV, QA, DA and the coordination has exactly one engine (criterion 2(b)), with no duplicate and no gap.

**Key:** `(record location, unit)`, with exactly one gear record per unit per location (W5). `recorded_at` is also unique within the location (C6), so `(record location, recorded_at)` is a second key. There is no separate record id. The record's path cites it, and its fields are never edited (W4).

**Granularity:** one record per unit per record location. It is the unit's opening assignment of all five, at one moment.

#### Record 2 — the shift record

**Name:** shift record, form `shift/v1`. It implements ORD-0003's `shift`: "the Regent’s declaration that moves one or more roles, or the coordination, to another engine". It records the declaration and is not the declaration itself. The declaration is the Regent's decision in the register the pass uses, and the record's `reason` names it.

**Trigger:** the Regent declares a shift for a unit. One shift record is written per unit the declaration moves, in the location of that unit's gear record (C8). It is written before the stage boundary at which the shift takes effect (criterion 2(c)). Only the Regent's declaration triggers one (criterion 2(a)). A re-dispatch on the same engine is not a shift and writes no shift record (criterion 3). An undo is a later shift record, never an edit (criterion 2(d)).

**Payload:**

| Field | Type | Optionality | Meaning |
|---|---|---|---|
| `form` | string, the constant `"shift/v1"` | required | the record's form and contract version |
| `unit` | string, as in the gear record | required | the unit whose roles move |
| `recorded_at` | string, per C7 | required | the shift's time |
| `reason` | string, non-empty after trimming whitespace; names the Regent's decision that orders the shift by its register id | required | the shift's reason and authority |
| `moves` | object with 1 to 5 members, each member name one of `PO`, `DV`, `QA`, `DA`, `coordination`, and no other name | required | the roles moved, each to its receiving engine |
| `moves.<role>` | string, one of `"Codex"`, `"Claude"`, `"human"` (case-sensitive) | each member optional; at least one present | the receiving engine of that role |

**Types:** JSON string and object only. The engine enum is the gear record's.

**Optionality:** `form`, `unit`, `recorded_at`, `reason` and `moves` are required. Inside `moves`, each of the five members is optional, and at least one is present. A role absent from `moves` keeps its engine. A field or member the table does not name makes the record invalid.

**Key:** `(record location, recorded_at)`, unique by C6. There is no separate record id. The record's path cites it.

**Granularity:** one record per Regent shift declaration per unit. It is the set of moves that declaration makes for that unit, at one moment. The engine each role moves from is deliberately not stored. It is the gear in force just before the shift, and storing it again would be a redundant copy (W2 checks it instead).

#### Location rules

A file can meet criterion 5's four field conditions and still break one of these. They are checked by reading the whole location.

- **W1.** A shift record of a unit is written only where a gear record of that unit already exists (C8). The fold below needs a start.
- **W2.** Each member of `moves` names an engine that differs from the one the gear in force gives that role just before the shift. A shift moves a role "to another engine". A move to the same engine is invalid.
- **W3.** C6, with this writer rule. `recorded_at` is the writer's UTC clock, truncated to the microsecond. If that value is not strictly later than the latest `recorded_at` in the location, the writer uses the latest plus one microsecond.
- **W4.** Records are append-only. None is edited or deleted (criterion 2(d); TEAM §7.9).
- **W5.** There is at most one gear record per unit per location.

#### Read model

`gear_in_force(location, unit)` starts from the `assignment` of the unit's gear record in that location. It then applies every shift record of that unit in that location whose `recorded_at` is strictly later than the gear record's, in ascending `recorded_at`. Each member of `moves` replaces that role's engine. The records it reads are exactly criterion 6's "gear records in force", restricted to the unit: the latest gear record, plus every later shift record, in time order. Consumers such as the declaration and the load table read through this name, never by re-folding files their own way (DA.md §9 rule 3).

### 23.6 The declaration: the gear and the independence

The Pass Declaration (`skills/team/SKILL.md`, "Output — the Pass Declaration") carries the two
lines below, each on its own line.

**The `engines` line.**

- The key is `engines`. It names the engine of each of PO, DV, QA, DA and the coordination: `Codex`, `Claude` or `human`, where `human` means a person plays the role, as `skills/team/SKILL.md` Step 2 check 8 says.
- It names the record location under `records`, and cites, by path, the gear records in force under `in_force`, in the order of their recorded times.
- A declaration whose records are dry marks the location `(dry)` and states that it is the named exception of 23.4.
- Printed form: `engines: { PO: Claude, DV: Claude, QA: Claude, DA: Claude, coordination: Claude, records: <records>, in_force: [<records>/<stamp>.gear.json] }`.

**When a shift shows.** The rule is: a declaration prints the gear that will hold at the next stage boundary.
A declaration printed after a shift record therefore shows that shift. The shift still takes effect
for dispatch only at the next stage boundary (23.1).

**The `independence` line.** It is always printed. Its value comes from a closed list, read in this
order:

- `degraded` when the mode is single-context, whatever the gear (`skills/team/SKILL.md` Step 5);
- otherwise, `same-engine` when one engine holds both roles of a listed pair;
- otherwise, `full`.

The listed pairs are exactly {DV, QA} and {DV, PO}.

`same-engine` and `degraded` also state:

- each listed pair that shares an engine, and that engine, or `pairs: none`;
- the dispatch mode (`skills/team/SKILL.md` Step 1);
- for each role in those pairs, whether its tool limits are enforced, read from the table below.

Printed form: `independence: same-engine — pairs: {DV, QA} on Claude, {DV, PO} on Claude; mode: isolated; tool limits: DV yes, QA yes, PO yes`.

**Model family.** Model family is the engine. Two roles share a model family exactly when the gear
gives them the same engine.

**Enforcement.** Whether a role's tool limits are enforced is read from this fixed table, engine ×
mode:

| Engine | isolated | single-context | declare-only |
|---|---|---|---|
| Codex | `no` | `no` | `n/a` |
| Claude | `yes`, except `no` for any role that the same declaration's `defects` name as fallen back to `general-purpose` (`skills/team/SKILL.md` Step 5) | `no` | `n/a` |
| human | `n/a` | `n/a` | `n/a` |

Codex has no registered role agents (23.3). In single-context mode every role runs with the
coordination's own tools. A declare-only pass dispatches nothing, and a person has no tool limits.

**Statuses** (TEAM §7.3), by value of the `independence` line:

| `independence` | QA's risk opinion | The PO's acceptance |
|---|---|---|
| `full` | `SUPPORTED` | `SUPPORTED` |
| `same-engine` | `INFERRED` | `INFERRED` |
| `degraded` | `INFERRED` | `INFERRED` |

### 23.7 Passes declared before this section

A pass that was declared under regency 3.3, before this section existed, and that is still open,
has no gear record. Such a pass is declared again, with the gear in force, before its next stage
dispatches, and that declaration writes the unit's opening gear record (23.5, the gear record's
Trigger). Its stored artefacts are kept unchanged.
