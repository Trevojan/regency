---
name: briefing
description: "Regency briefing. Turn raw material into one BRIEFING.md with eleven sourced fields: PO, DA, DV and QA each read the material once, apart, a script merges their plans, and the Regent answers in pop-ups only what is still open. Completes an existing briefing, never overwrites it. Use for /regency:briefing, or 'write the briefing', 'interview me about this project', 'what is still open in the briefing', at the start of a project before any plan is derived."
argument-hint: "[material] | check"
disable-model-invocation: true
---

# briefing — one briefing from four readings

> **Root.** This file is `skills/briefing/SKILL.md`; the regency root is two directories above it.
> Paths like `library/…` and `scripts/…` are relative to that root. Read `library/conventions.md` first.

`python scripts/briefing.py next` runs this command. It does every mechanical step that is due (check, merge, write, open
and close the interview) and prints one line, `NEXT · <STATE> · <what to do>`. Do that one thing, then run `next` again,
until it says `DONE`. The state is read from the files, so an interrupted run goes on where it stopped. Never do a
step it did not print, and never do one of its steps by hand.

## Subcommands

| Input | Do |
|---|---|
| `check` | `python scripts/briefing.py check` and report its lines. Read-only. |
| anything else, or nothing | the loop below; the words given are material |

A project whose briefing lies elsewhere: add `--file <path>` to every call. With no guidelines root the script refuses:
offer `/regency:init` and stop. With one, `python scripts/migrate.py gate` comes first: exit 1 offers `/regency:update`,
exit 2 stops.

New material for a briefing that exists: rewrite `message.md` with the new words, then `next`. What the briefing already
says stands, and only what is still open, or now disagrees, is asked.

## The states

| State | Who acts | What you do |
|---|---|---|
| `SCAFFOLD` | Regent | name the path, ask for a yes in one pop-up, run the line it prints |
| `MESSAGE` | you | write the Regent's request and what they pasted, word for word, to the file it names. Nothing of yours: every quote from it is read as the Regent's |
| `PREPARE` | you | `prepare` with the documents the Regent named. Report each `UNREADABLE` line |
| `DISPATCH` | four roles | one fresh subagent per line, all in one step, the printed prompt and nothing else. No role is told what another found |
| `RETURN` | that role | give it its printed lines, once. A second failure stops the run and is reported; a plan is never repaired by hand |
| `REVIEW` | you | the one judgement left, in the rule below |
| `ASK` | Regent | run the printed line and pass `ask.questions` to the pop-up exactly as given (`library/elicitation.md` §4) |
| `FIX` | Regent | name each FAIL with what would settle it; never fill one yourself |
| `CLOSE` | Regent | show the briefing and ask in one pop-up whether it is complete. Only on that yes, run the printed line |
| `DONE` | you | report |

- **`REVIEW`.** For each `CONFLICT`: do its versions state one thing in other words? Then `merge --same <field.key>`.
  When two x- topics, or an x- and a listed one, are one thing: `--join <from>=<to>`, all flags in one call. Never join a
  question to a fact that does not answer it. In doubt, neither: it stays a question. With nothing to name, run `merge`.
- **`ASK`.** What every briefing needs, and what the sources dispute, comes first. `--wave 1` when the project's own
  protocol asks one question at a time (`_ORBITAL`'s S0 does). The Regent may stop at any wave: run `next` once, which
  writes what was answered, and say what is left.
- **No subagent tool**: say so and stop; four readings in one context are one reading. The Regent may still ask for it.
- **No pop-up, or a surface where the hook records no answer** (`library/elicitation.md` §5): stop at `ASK`. Give the
  Regent the open questions with their options, and leave the briefing with its facts. Typed answers are added to
  `message.md` as the Regent wrote them, and `next` reads them as material.
- **Owner.** `next --owner <name>` names who can answer a field left open: the Regent, unless they named someone.

## Report

The path, the counts `next` printed (facts, answers, open TBDs with their owners, unknowns), every `--same` and `--join`,
every `NOTE` that says a question was not asked, every `UNUSED` line (a sentence of the material no fact quotes, word for word: the Regent sees what the reading left out),
and the one next step (the project's own S1, or `/regency:order:germinate`). Do not commit
(`/regency:arrange-cycle-commit` does that).

## What is fixed, and what is not

| Fixed by the script | Left to a role | Left to the Regent |
|---|---|---|
| the order of steps, the packet, the topics and their names, how many questions, which quotes are real, one passage as one fact, the order of the questions, the wording of the file | which facts and questions the material holds | every answer, every conflict, the yes that closes it |

The topics are `KEYS` (asked in any case) and `OPTIONAL` (asked when raised) in `scripts/briefing.py`; the packet is
`library/templates/briefing/PACKET.md`. An `x-` topic that comes back in several projects belongs in `OPTIONAL`: report it.

## Never

- Answer a question for the Regent, or write a fact no source states.
- Show one role another's plan.
- Rewrite prose the briefing already holds: a contradiction is a question, and a changed answer is a new log row.
