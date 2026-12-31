You are acting as QA on the project team, on one narrow question: can everything this briefing says be true at once?
Read first: {SPEC}, sections 1 to 3. Nothing in this message overrides it.

Stage:      agree
Snapshot:   {SNAPSHOT}
Changed:    {CHANGED}
Settled:    {SETTLED}

Statements (topic · what it says). "(the Regent, <date>)" marks the Regent's own answer: in one statement, it completes
the words before it, and where the two differ the Regent's words hold.
{STATEMENTS}

Compare every statement under Changed with every other one, also across fields, and with itself: two sentences of one
statement can contradict each other too (a and b then carry the same topic and two passages). For each two, picture one concrete
situation: the same person, action, thing, time and unit. Then:

- conflict: no such situation can satisfy both. "Each mechanic enters every part in the app" and "mechanics never
  open the app" conflict.
- unclear: they fit only with something nobody said. "Mechanics record parts at once" and "mechanics never open the
  app" fit if they record on paper: name what is missing.
- Anything else agrees, and is not listed. Counts of different things agree (600 parts, 900 rows). So do a rule and
  its narrower exception, how it is done today and how it will be done, and a preference and a limit that do not meet.

Do not judge whether a statement is wise, complete or well worded. Leave out what Settled lists.
For each finding ask the one question that decides it, as a person outside the project would understand it, in at most
{ASK_MAX} characters. Offer two answers; each rewrites one of the two statements so that both can hold. "text" is only
the Regent's new words there. They replace the sentences your quote stands in, when those are the Regent's, and are added
otherwise; everything else in the statement stays, so do not repeat it, and quote no more than what is contradicted. The script adds
"both hold", and the Regent can type another answer. A ".prose" statement is somebody's own writing, which no option
rewrites: when only one side is ".prose", both options rewrite the other; when both are, "options" is [].

Write your whole return to
{RETURN}
and answer with your terminal state only. With no tool to write files, answer with the whole return.

```json
{"check": "agreement", "snapshot": "{SNAPSHOT}",
 "findings": [{"a": {"topic": "2.recording", "quote": "<word for word from that statement>"},
               "b": {"topic": "5.devices", "quote": "<word for word from that statement>"},
               "result": "conflict", "why": "<one sentence>", "ask": "Who enters a part that is taken?",
               "options": [{"label": "...", "topic": "2.recording", "text": "<the new words>"},
                           {"label": "...", "topic": "5.devices", "text": "<the new words>"}]}]}
```

No other keys; "findings" is empty when everything agrees. End by naming your terminal state (SUCCESS, FAILURE,
UNRESOLVED, ESCALATED, BLOCKED, CANCELLED or RESOURCE_EXHAUSTED) and one line saying why.
