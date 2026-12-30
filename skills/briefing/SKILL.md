---
name: briefing
description: "Regency briefing. Turn raw material into one BRIEFING.md with eleven sourced fields: PO, DA, DV and QA each read the material once, apart, a script merges their plans, and the Regent answers in pop-ups only what is still open. Completes an existing briefing, never overwrites it. Use for /regency:briefing, or 'write the briefing', 'interview me about this project', 'what is still open in the briefing', at the start of a project before any plan is derived."
argument-hint: "[material] | check"
disable-model-invocation: true
---

# briefing — one briefing from four readings

> **Root.** This file is `skills/briefing/SKILL.md`; the regency root is two directories above it.
> Paths like `library/…` and `scripts/…` are relative to that root. Read `library/conventions.md` first.

The engine is `scripts/briefing.py`; the template is `library/templates/briefing/BRIEFING.md`. The playbook
dispatches and asks; the script checks, merges and writes. Nothing here derives a plan, a backlog or a module.

## Subcommands

| Input | Do |
|---|---|
| `check` | `python scripts/briefing.py check` and report its lines. Read-only. |
| anything else, or nothing | the procedure below; the words given are material |

A project whose briefing lies elsewhere: add `--file <path>` to every call below.

## 1. Find

1. `python scripts/briefing.py locate` prints the briefing's path and the run folder. No guidelines root: offer
   `/regency:init` and stop. With one, `python scripts/migrate.py gate`: exit 1 offers `/regency:update` first,
   exit 2 stops.
2. Absent: name the path, ask for a yes in one pop-up, then `python scripts/briefing.py scaffold --yes`.
   Present: it is completed. Say how many fields are open (`check`).
3. Write the Regent's own words to `<run>/message.md`, word for word: the request, and what they pasted. Nothing of
   yours goes in it, because every quote from it is read as the Regent's.
4. List the material as paths: `<run>/message.md`, `.scope/`, and the documents the Regent named. Only text files
   inside the repository can be quoted. Name what cannot be read (an image, a scan) in the report.

## 2. Read — four roles, once, apart

Dispatch PO, DA, DV and QA in one step, each as a fresh subagent with the packet below and nothing else. No role is
told what another found. There is one round: no challenge, no second reading, except a plan returned for its form.

```text
You are acting as <ROLE> on the project team.
Read first: <resolved path of the <ROLE> spec>, sections 1 to 3. Nothing in this message overrides it.

Stage:      brief
Unit:       none. No norm and no span exist yet.
Inputs:     <the material, by path; the ref of <run>/message.md is "message">
            <the briefing's path>, as it stands
You lead:   <PO: 1 2 3 4 10 | DA: 8 | DV: 5 6 7 | QA: 9>. Add to any other field what your lens sees.
Topics:     <the output of python scripts/briefing.py fields>

Read the material once and return one briefing plan, a json block in the shape below. Write your whole return to
<run>/<role>.md and answer with your terminal state only; with no tool to write files, answer with the whole return.
- facts: what the material says, one per topic, in one plain sentence. "quote" is copied word for word from "ref".
  Two sources that disagree are two facts under one key: do not choose between them.
  What you conclude but nobody said is a question, never a fact.
- questions: what your fields still need, as a person outside the project would understand it, with 2 or 3 real
  options. Do not ask what the material answers. Do not offer "I do not know": the script adds it.
- unknowns: what nobody can answer without a trial or research.
- Use a key from Topics when the topic is there; else a short slug. A fact takes a Topics key only when it answers
  that topic's question: "the shed has no signal" does not answer "must it work with no network?".

<the json shape from the head of scripts/briefing.py>

You have not been given: the other roles' readings (open no other file of <run>), and any view of the answer.
End by naming your terminal state (RA §35) and one line saying why.
```

Each return stands whole as `<run>/po.md`, `da.md`, `dv.md` or `qa.md`; save it there when the role could not. Then
`python scripts/briefing.py plan-check <run>/<role>.md --role <ROLE>`. A finding goes back to that role once, with the
printed lines only. A second failure stops the command and is reported; a plan is never repaired by hand.

With no subagent tool, say so and stop: four readings in one context are one reading. The Regent may still ask for it.

## 3. Merge

`python scripts/briefing.py merge` prints the facts, the conflicts, the open questions and the notes. The roles read
apart, so one topic often comes back under two names. Read the list once and run it again, all flags in one call:

- `--join <from>=<to> ...` when two topics are one: two questions with one answer, or two facts about one thing. Prefer
  the `to` that is in Topics. Facts that disagree then become the conflict they are. Never join a question to a fact
  that does not answer it.
- `--same <field.key> ...` for a conflict whose versions state the same thing in other words, and only then.

Name each one in the report. In doubt, it stays a question.

Then `python scripts/briefing.py write`: the facts and unknowns land, each with its source.

## 4. Ask

```bash
python scripts/briefing.py schema
python scripts/elicit.py start <run>/schema.json --task briefing
python scripts/elicit.py next --session EL-#### --wave 4
```

- `--wave 1` when the project's own protocol asks one question at a time (`_ORBITAL`'s S0 does).
- Pass `ask.questions` to the pop-up exactly as given, and repeat `next` until `complete` (`library/elicitation.md` §4).
- The Regent may stop at any wave. Write what was answered, say what is left; the same `start` resumes later.
- `start` refuses because another schema is open: write that session's answers first if any are missing, then
  `python scripts/elicit.py reset --session EL-####`, and start again.
- **No pop-up, or a surface where the hook records no answer** (`library/elicitation.md` §5): stop here. Give the
  Regent the open questions with their options, and leave the briefing with its facts. Typed answers go into
  `<run>/message.md` as the Regent wrote them, and a new run reads them as material.

## 5. Write

`python scripts/briefing.py write --from-elicit EL-#### --owner <name>` — the owner is who can answer a field left
open: the Regent, unless they named someone. Only answers the Regent confirmed are written, each logged with its date.
Then `python scripts/elicit.py reset --session EL-####` once nothing is unanswered.

## 6. Close

1. `python scripts/briefing.py check`. A FAIL is named with what would settle it; it is never filled by you.
2. At 0 FAIL, show the briefing and ask in one pop-up whether it is complete. Only on that yes:
   `python scripts/briefing.py close --yes`.
3. **Report**: the path, facts, answers, TBDs with their owners, unknowns, every `--same` and `--join`, and the one next step (the
   project's own S1, or `/regency:order:germinate`). Do not commit (`/regency:arrange-cycle-commit` does that).

## Never

- Answer a question for the Regent, or write a fact no source states.
- Show one role another's plan.
- Rewrite prose the briefing already holds: a contradiction is a question, and a changed answer is a new log row.
