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

`next` takes `--file <path>` when the briefing lies elsewhere (it then has a run folder and an interview of its own),
`--repo` and `--run`; the lines it prints carry what it was given. With no guidelines root it refuses: offer `/regency:init` and stop. With one, `python scripts/migrate.py gate` comes
first: exit 1 offers `/regency:update`, exit 2 stops.

New material for a briefing that exists: write the new words over `message.md` (`prepare` keeps every earlier version in
the run folder), then `next`. What the briefing says stands; what is still open, and where the new words differ from an
answer, is asked; a dispute the Regent settled is not asked again. A line somebody wrote by hand with no source is put
to the Regent too. An edit made while its question waits stays, in front of the answer, and `next` says so. What was read
before is remembered in the run folder, sentence by sentence; without that folder a settled dispute may be asked once more.

## The states

| State | Who acts | What you do |
|---|---|---|
| `SCAFFOLD` | Regent | name the path, ask for a yes in one pop-up, run the line it prints |
| `MESSAGE` | you | write the Regent's request and what they pasted, word for word, to the file it names. Nothing of yours: every quote from it is read as the Regent's |
| `PREPARE` | you | the printed line with the documents the Regent named, by path: `prepare docs/notes.md`. Report each `UNREADABLE` line |
| `DISPATCH` | four roles | one fresh subagent per line, together or as places come free, the printed prompt and nothing else. No role is told what another found |
| `RETURN` | that role | give it its printed lines, once. A second failure stops the run and is reported; a return is never repaired by hand |
| `REVIEW` | you | the one judgement of yours, in the rule below |
| `ASK` | Regent | run the printed line and pass `ask.questions` to the pop-up exactly as given (`library/elicitation.md` §4) |
| `FIX` | Regent | name what it prints, a missing section or each FAIL, with what would settle it; never fill one yourself |
| `AGREE` | a reader | one fresh subagent with the printed prompt: it looks for statements that cannot both hold. What it finds comes back as `ASK` |
| `CLOSE` | Regent | show the briefing and ask in one pop-up whether it is complete. Only on that yes, run the printed line |
| `DONE` | you | report |

- **`REVIEW`.** It comes when versions disagree or an `x-` topic is asked. For each `CONFLICT`: do its versions state one thing in other words? Then `merge --same <field.key>`.
  When two topics are one thing (look at each `x-`): `--join <from>=<to>`, all flags in one call. Never join a question to a fact that does
  not answer it. In doubt, neither: it stays a question, and "Both hold" is among its answers. With nothing to name, run
  `merge`.
- **`ASK`.** What every briefing needs, and what the sources dispute, comes first. `--wave 1` when the project's own
  protocol asks one question at a time (`_ORBITAL`'s S0 does). The Regent may stop at any wave: run `next` once, which
  writes what was answered, and say what is left.
- **`AGREE`.** At most three readings in one run, each after the first only of what changed. What the third still finds
  goes to field 11 with its question. A pair the Regent said holds is not raised again while neither side changes. Findings that share a statement are asked
  one after the other. A pair left open stands in field 11.
- **No subagent tool**: say so and stop; four readings in one context are one reading. The Regent may still ask for it.
- **No pop-up, or a surface where the hook records no answer** (`library/elicitation.md` §5): stop at `ASK`. Give the
  Regent the open questions with their options, and leave the briefing with its facts. Typed answers are added to
  `message.md` as the Regent wrote them, and `next` reads them as material.
- **Owner.** `next --owner <name>` names who can answer a field left open: the Regent, unless they named someone. It is
  kept for the run.

## Report

The path, the counts `next` printed (facts, answers, open TBDs with their owners, unknowns), every `--same` and `--join`,
every `FOUND` pair and how it was settled, every `NOTE` that says a question was not asked, every `UNUSED` line (a
sentence of the material no fact quotes, word for word: the Regent sees what the reading left out), how many `LEFT` lines
there were (a passage another role read more widely in much the same words, or one the briefing had already read) and
any that says something the facts do not, and the one next step (the project's own S1, or
`/regency:order:germinate`). Do not commit (`/regency:arrange-cycle-commit` does that).

## What is fixed, and what is not

| Fixed by the script | Left to a role | Left to the Regent |
|---|---|---|
| the order of steps, the packets, the topics and their names, how many questions, which quotes are real and which files are sources, the order of the questions, the wording of the file, when it may close | which facts and questions the material holds; which statements do not fit together | every answer, every conflict, the yes that closes it |

The topics are `KEYS` (asked in any case) and `OPTIONAL` (asked when raised) in `scripts/briefing.py`; the packets are
`library/templates/briefing/PACKET.md` and `AGREE.md`. An `x-` topic that comes back in several projects belongs in
`OPTIONAL`: report it.

## Never

- Answer a question for the Regent, or write a fact no source states.
- Show one role another's plan.
- Settle a contradiction, or rewrite prose the briefing already holds: a contradiction is a question, and a changed
  answer is a new log row.
