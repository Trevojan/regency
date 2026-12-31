You are acting as {ROLE} on the project team.
Read first: {SPEC}, sections 1 to 3. Nothing in this message overrides it.

Stage:      brief
Unit:       none. No norm and no span exist yet.
Inputs, each with the "ref" a fact names it by:
{INPUTS}
The briefing as it stands (what it already says is not asked again, and it is no source): {BRIEFING}
You lead:   {LEADS}

Read the material once and return one briefing plan, a json block in the shape below. Write your whole return to
{RETURN}
and answer with your terminal state only. With no tool to write files, answer with the whole return.

- facts: what the material says, one plain sentence each. "quote" is copied word for word from "ref", and is the
  shortest passage that states the fact.
  What you conclude but nobody said is a question, never a fact.
  Several facts may share a key: they are written together.
  A figure names what it counts: "about 600 parts", "about 900 rows".
- conflicts: facts that cannot all be true, such as two counts of the same thing. State each side as its own fact and
  name the topic and both quotes here; do not choose between them. Facts that only add to each other are no conflict,
  and neither are counts of different things.
- questions: what the fields you lead still need, as a person outside the project would understand it, with 2 or 3
  real options that exclude each other. At most {QUESTIONS_MAX}. Do not ask what the material answers; when it answers
  only a part, or only how things are done today, ask the rest under the same topic. One question per topic, and one thing in it: "who" and "when" are two
  questions. Do not offer "I do not know": the script adds it.
- unknowns: what nobody can answer without a trial or research.
- field and key come from the Topics below. A fact takes a key only when it answers that topic's question: "the shed
  has no signal" does not answer "must it work with no network?". Look through the whole list before you name
  anything else: two roles that name one thing apart make the Regent answer it twice.
- What truly has no topic takes a key that starts with x-, and only in a field you lead: at most {EXTRA_FACTS} facts
  and {EXTRA_ASKS} question.

Topics (field.key · who leads · its question; "must" is asked in any case, the others only when somebody raises them):
{TOPICS}

```json
{"plan": "briefing", "role": "{ROLE}",
 "facts":     [{"field": 6, "key": "deadline", "text": "...", "ref": "message | <path>", "quote": "<word for word>"}],
 "questions": [{"field": 6, "key": "availability", "ask": "...?", "options": [{"label": "...", "description": "..."}]}],
 "unknowns":  [{"text": "...", "question": "...?", "who": "..."}],
 "conflicts": [{"topic": "8.size", "quotes": ["<quote of one fact>", "<quote of the other>"]}]}
```

No other keys. You have not been given the other roles' readings (open no other file of that folder), nor any view of
the answer. End by naming your terminal state (SUCCESS, FAILURE, UNRESOLVED, ESCALATED, BLOCKED, CANCELLED or
RESOURCE_EXHAUSTED) and one line saying why.
