#!/usr/bin/env python3
"""briefing.py - one Briefing from four role plans: facts with a source, questions asked once, answers only the Regent's.

skills/briefing/SKILL.md. PO, DA, DV and QA read the same material apart and return a plan each; this script joins them,
builds the question schema for the elicitation engine (library/elicitation.md) and writes the project's BRIEFING.md. It
judges form, never merit: whether two wordings of one fact agree is said with --same, and recorded.

A plan is a role's return holding one ```json object:
  {"plan": "briefing", "role": "PO",
   "facts":     [{"field": 6, "key": "deadline", "text": "...", "ref": "message | <path>", "quote": "<verbatim>"}],
   "questions": [{"field": 6, "key": "availability", "ask": "...?", "options": [{"label": "...", "description": "..."}]}],
   "unknowns":  [{"text": "...", "question": "...?", "who": "..."}]}
  field 1-10, key a short slug naming the topic (KEYS lists the ones every briefing needs), 2 or 3 options. A fact's quote
  must stand in the file its ref names: 'message' is <run>/message.md, the Regent's own words; a path is the repository's.

Modes:  locate · scaffold --yes · plan-check FILE|- · merge [--same FIELD.KEY ...] [--join FROM=TO ...] · schema
        · write [--from-elicit EL-####] [--owner NAME] · close --yes · check · fields · --selftest
        (each takes --repo DIR, --file BRIEFING, --run DIR; the run folder is <virtual>/briefing, kept out of git)
Exit 0 done · 1 refused, or a check that fails · 2 nothing to work on.
Pure standard library, Python 3.14+.
"""
import argparse
import contextlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import elicit  # noqa: E402  (the questions: asked through the engine, answered only by the Regent)
import hook_wire as wire  # noqa: E402

TEMPLATE = ROOT / "library" / "templates" / "briefing" / "BRIEFING.md"
SCHEMA = "briefing"
ROLES = ("PO", "DA", "DV", "QA")
FIELDS = {1: "Problem", 2: "Actors and roles", 3: "How it is solved today", 4: "What solved looks like",
          5: "Deliverable shape", 6: "Hard constraints", 7: "Integrations", 8: "Scale", 9: "Non-negotiables",
          10: "Out of scope", 11: "Unknowns"}
LEAD = {1: "PO", 2: "PO", 3: "PO", 4: "PO", 5: "DV", 6: "DV", 7: "DV", 8: "DA", 9: "QA", 10: "PO"}
KEYS = [  # what every briefing answers or marks: asked by the script when no plan covers it (field, key, ask, options)
    (1, "problem", "What hurts, for whom, and what does it cost?", ()),
    (2, "users", "Who suffers the problem, and is it the person who asked for this?", ()),
    (3, "today", "How is it solved today, and which parts of that work?", ()),
    (3, "fate", "Does the new system replace the current way, or stand beside it?",
     (("Replaces it", "the current way ends"), ("Stands beside it", "both run, and something keeps them in step"))),
    (4, "outcome", "What will someone be able to do once it is solved?", ()),
    (4, "proof", "What observation would show that it is solved?", ()),
    (5, "shape", "What shape does the deliverable take?",
     (("Web", "used in a browser"), ("Desktop", "installed on a computer"), ("Service", "an API, worker or pipeline, with no screen"))),
    (6, "availability", "Must it work with no network or server?",
     (("Works offline", "everything runs with no connection"), ("Needs a connection", "it may assume one"),
      ("Partly offline", "some parts run with no connection"))),
    (6, "retention", "How long are records kept, and what happens to them then?",
     (("Kept for good", "no record is deleted"), ("Deleted on request", "a record goes when its owner asks"))),
    (7, "systems", "Which outside systems does it talk to, and which way does the data flow?",
     (("None", "it talks to no outside system"),)),
    (8, "size", "About how many users and records, and how fast do they grow?",
     (("One person", "a single user"), ("A team", "tens of users"), ("Many", "hundreds of users or more"))),
    (9, "never-break", "What is worse broken than missing, and how is it proven?", ()),
    (10, "never-do", "What will it never do, though people may assume it does?", ()),
]
TBD_OPT = {"value": "tbd", "label": "I do not know yet", "description": "marked open, with an owner who can answer later"}
PROOF_OPT = {"value": "proof", "label": "Nobody knows yet", "description": "moved to Unknowns: it needs a trial or research"}
KEY = re.compile(r"[a-z][a-z0-9-]{1,23}")
FENCE = re.compile(r"(?ms)^[ \t]*```json[ \t]*\n(.*?)\n[ \t]*```[ \t]*$")
HEAD = re.compile(r"^##\s+(\d{1,2})[.):]?\s+(.*\S)\s*$")
LINE = re.compile(r"^- \*\*([a-z][a-z0-9-]*):\*\* (.*)$")
TBD = re.compile(r"\[TBD(?:\s*(?:—|–|-|:)?\s*owner:\s*([^\]]*\S)\s*)?[^\]]*\]")
STATUS = re.compile(r"(?m)^(\*\*Status:?\*\*:?\s*`)([^`]*)(`)")
SOURCED = re.compile(r"\((?:source: `|the Regent, \d{4}-\d{2}-\d{2}\))|\[TBD|see field 11")
TEXT_MAX, QUOTE_MIN, QUOTE_MAX = 600, 8, 400


class Refused(ValueError):
    """What was given does not hold; nothing was written."""


def flat(text):
    return " ".join(str(text or "").split())


def tag(field, key):
    return f"{field}.{key}"


# ---------- the plans --------------------------------------------------------------------------

def read_plan(text):
    """(plan, None) for the one briefing plan in a role's return, or (None, why)."""
    found = []
    for m in FENCE.finditer(text or ""):
        try:
            data = json.loads(m.group(1))
        except ValueError as e:
            return None, f"a json block does not parse: {e}"
        if isinstance(data, dict) and data.get("plan") == SCHEMA:
            found.append(data)
    return (found[0], None) if len(found) == 1 else (None, f"{len(found)} briefing plans in the return, one is needed")


def material(ref, repo, run):
    """The text a ref names, or None: 'message', or a file inside the repository."""
    if ref == "message":
        p = Path(run) / "message.md"
    else:
        p = Path(repo, str(ref).split("#")[0])
        if wire.rel_posix(p, repo) is None:
            return None
    try:
        return p.read_text(encoding="utf-8") if p.is_file() else None
    except (OSError, UnicodeDecodeError):
        return None


def plan_problems(text, role=None, repo=None, run=None):
    """[(field, message)] for one role's plan. With repo and run, each quote is looked up where its ref says it stands."""
    plan, why = read_plan(text)
    if plan is None:
        return [("plan", why)]
    out = []

    def bad(where, msg):
        out.append((where, f"{where}: {msg}"))

    for k in sorted(set(plan) - {"plan", "role", "facts", "questions", "unknowns"}):
        bad(k, "is not in the shape (no field for reasoning)")
    if plan.get("role") not in ROLES or (role and plan.get("role") != role.upper()):
        bad("role", f"is '{plan.get('role')}', wanted {role.upper() if role else 'one of ' + ', '.join(ROLES)}")

    def rows(name, keys):
        got = plan.get(name)
        if not isinstance(got, list):
            bad(name, "must be a list, empty when there is nothing")
            return
        for i, r in enumerate(got):
            where = f"{name}[{i}]"
            if not isinstance(r, dict) or set(r) != keys:
                bad(where, "holds exactly " + ", ".join(sorted(keys)))
                continue
            if "field" in keys:
                if type(r["field"]) is not int or r["field"] not in LEAD:
                    bad(where, "field is a number from 1 to 10 (an unknown goes in unknowns)")
                    continue
                if not isinstance(r["key"], str) or not KEY.fullmatch(r["key"]):
                    bad(where, "key is a short slug (letters, digits, hyphens; 2-24)")
                    continue
            blank = [k for k in sorted(keys - {"field", "key", "options"}) if not isinstance(r[k], str) or not flat(r[k])]
            if blank:
                bad(where, f"{', '.join(blank)} left empty")
                continue
            if any(len(flat(r[k])) > TEXT_MAX for k in keys & {"text", "ask", "question", "who"}):
                bad(where, f"a text is at most {TEXT_MAX} characters")
                continue
            yield where, r

    seen = set()
    for where, f in rows("facts", {"field", "key", "text", "ref", "quote"}):
        quote = flat(f["quote"])
        if (f["field"], f["key"], f["ref"], quote.lower()) in seen:  # two sources that disagree are two facts under one key
            bad(where, f"{tag(f['field'], f['key'])} is stated twice from one quote")
        seen.add((f["field"], f["key"], f["ref"], quote.lower()))
        if not QUOTE_MIN <= len(quote) <= QUOTE_MAX:
            bad(where, f"a quote is {QUOTE_MIN}-{QUOTE_MAX} characters of the source, word for word")
        elif repo is not None:
            held = material(f["ref"], repo, run)
            if held is None:
                bad(where, f"no source '{f['ref']}': 'message', or a text file of the repository")
            elif quote.lower() not in flat(held).lower():
                bad(where, f"the quote is not in '{f['ref']}'")
    asked = set()
    for where, q in rows("questions", {"field", "key", "ask", "options"}):
        if (q["field"], q["key"]) in asked:
            bad(where, f"{tag(q['field'], q['key'])} is asked twice in this plan")
        asked.add((q["field"], q["key"]))
        opts = q["options"]
        if not isinstance(opts, list) or not 2 <= len(opts) <= 3 or not all(
                isinstance(o, dict) and set(o) == {"label", "description"}
                and all(isinstance(v, str) and flat(v) for v in o.values()) for o in opts):
            bad(where, "options: 2 or 3, each a label and a description (the script adds the way out)")
        elif len({flat(o["label"]).lower() for o in opts} | {TBD_OPT["label"].lower(), PROOF_OPT["label"].lower()}) != len(opts) + 2:
            bad(where, "two options carry one label")
    for _ in rows("unknowns", {"text", "question", "who"}):
        pass
    return out


# ---------- the document -----------------------------------------------------------------------

def locate(repo, given=None):
    """The project's briefing: the file given, else where its guidelines keep facts. It may not exist yet."""
    if given:
        return Path(repo, given)
    g = wire.guidelines_root(repo)
    if g is None:
        raise Refused("no guidelines root here: /regency:init first, or name the briefing with --file")
    places = [g / d / "BRIEFING.md" for d in (".sources", "SOURCES")]
    return next((p for p in places if p.is_file()), None) or next((p for p in places if p.parent.is_dir()), places[0])


def run_folder(repo, given=None, create=False):
    v = wire.virtual_dir(repo)
    if not given and v is None:
        raise Refused("no .shortcuts/.virtual here: name the run folder with --run")
    d = Path(given) if given else v / "briefing"
    if create and not d.is_dir():
        d.mkdir(parents=True)
        (d / ".gitignore").write_text("*\n", encoding="utf-8", newline="\n")
    return d


def sections(text):
    """{field number: (title, first body line, end)} over the lines, read by number whatever the title says."""
    lines, out, now = text.splitlines(), {}, None
    fenced = False
    for i, line in enumerate(lines + ["## end"]):
        fenced ^= line.lstrip().startswith("```")
        if fenced or not (line.startswith("## ") or line.strip() == "---" or line.startswith("# ")):
            continue
        if now:
            out.setdefault(now[0], (now[1], now[2], i))
            now = None
        m = HEAD.match(line)
        if m and 1 <= int(m.group(1)) <= 11:
            now = (int(m.group(1)), m.group(2), i + 1)
    return lines, out


def cells(line):
    return [c.replace("\\|", "|").strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def row(*values):
    return "| " + " | ".join(flat(v).replace("|", "\\|") for v in values) + " |"


def body(lines, span):
    return lines[span[1]:span[2]]


def empty(field, part):
    """Whether a field holds no answer: its slot (a lone '>') still stands, or nothing but its guidance does."""
    if any(line.strip() == ">" for line in part):
        return True
    said = [x for x in part if x.strip() and not re.fullmatch(r"\s*(\*[^*].*\*|<!--.*-->)\s*", x)]
    if field == 11 and said and all(x.lstrip().startswith("|") for x in said):
        return not any(any(cells(x)) and not re.fullmatch(r"[\s|:-]+", x) for x in said[1:])
    return not said


def log_rows(text):
    """The interview log's rows as [date, field, question, answer], blank ones out."""
    m = re.search(r"(?m)^#+ +Interview log\b.*$", text)
    out = [cells(x) for x in text[m.end():].splitlines() if x.lstrip().startswith("|")] if m else []
    return [r for r in out if len(r) == 4 and re.match(r"\d{4}-\d{2}-\d{2}", r[0])]


def standing(text):
    """What the document already says: ({field.key: its line}, the fields holding prose this script did not write,
    {field.key: the newest logged answer})."""
    lines, secs = sections(text)
    keyed, prose = {}, set()
    for n, span in secs.items():
        part = body(lines, span)
        mine = [m for x in part if (m := LINE.match(x))]
        keyed.update({tag(n, m.group(1)): m.group(2) for m in mine})
        if not mine and not empty(n, part):
            prose.add(n)
    return keyed, prose, {r[1]: r[3] for r in log_rows(text)}


def findings(text):
    """[(level, message)] for a briefing, its fields read by number."""
    lines, secs = sections(text)
    out, opened = [], 0
    for n, title in FIELDS.items():
        if n not in secs:
            out.append(("FAIL", f"field {n} ({title}) has no '## {n}.' section"))
            continue
        part = body(lines, secs[n])
        if empty(n, part):
            out.append(("WARN", "field 11 (Unknowns) names nothing") if n == 11 else ("FAIL", f"field {n} ({title}) is empty"))
        for x in part:
            m = LINE.match(x)
            if m and not SOURCED.search(m.group(2)):
                out.append(("FAIL", f"{tag(n, m.group(1))} states no source and no answer date"))
            for t in TBD.finditer(x):
                opened += 1
                if not (t.group(1) or "").strip("<> "):
                    out.append(("FAIL", f"field {n} ({title}) holds a TBD with no owner"))
    if opened:
        out.append(("WARN", f"{opened} open TBD(s)"))
    status = STATUS.search(text)
    if status is None:
        out.append(("WARN", "no '**Status:** `...`' line: whether it is complete cannot be read"))
    elif status.group(2) == "complete" and any(x[0] == "FAIL" for x in out):
        out.append(("FAIL", "its status reads complete"))
    return out


# ---------- merge ------------------------------------------------------------------------------

def rank(field, role):
    return (role != LEAD[field], ROLES.index(role))


def joined(plans, pairs, known):
    """The plans with every topic FROM renamed to TO: two names the roles gave one topic. Returns (plans, notes)."""
    there = {tag(x["field"], x["key"]): (x["field"], x["key"]) for p in plans.values() for x in p["facts"] + p["questions"]}
    goal = {tag(n, k): (n, k) for n, k, *_ in KEYS} | there
    names = {}
    for pair in pairs:
        a, eq, b = pair.partition("=")
        if not eq or a == b or a in names:
            raise Refused(f"--join {pair}: write FROM=TO, two topics, each FROM once")
        if a not in there:
            raise Refused(f"--join {pair}: {a} is no topic of these plans")
        if b not in goal and b not in known:
            raise Refused(f"--join {pair}: {b} is no topic of these plans, the briefing or the list")
        if b not in goal:
            n, _, k = b.partition(".")
            goal[b] = (int(n), k)
        names[a] = goal[b]
    chained = sorted(a for a in names if a in {tag(*v) for v in names.values()})
    if chained:
        raise Refused("--join: " + ", ".join(chained) + " is both a FROM and a TO: name the last topic directly")
    def moved(x):
        n, k = names.get(tag(x["field"], x["key"]), (x["field"], x["key"]))
        return dict(x, field=n, key=k)
    out = {r: dict(p, facts=[moved(f) for f in p["facts"]], questions=[moved(q) for q in p["questions"]]) for r, p in plans.items()}
    return out, [f"{a}: read as {tag(*b)} (--join)" for a, b in names.items()]


def merge(plans, text, same=(), join=()):
    """The four plans and the briefing as it stands, as one: {facts, questions, unknowns, notes}."""
    keyed, prose, logged = standing(text)
    plans, notes = joined(plans, join, keyed)
    by, facts, questions = {}, [], []
    for role, plan in plans.items():
        for f in plan["facts"]:
            by.setdefault((f["field"], f["key"]), []).append(dict(f, role=role))
    unused = set(same) - {tag(*k) for k in by}
    if unused:
        raise Refused("--same names no fact of these plans: " + ", ".join(sorted(unused)))
    settled = {k for k, v in keyed.items() if "[TBD" not in v}
    for (n, key), got in sorted(by.items()):
        t = tag(n, key)
        got.sort(key=lambda f: rank(f["field"], f["role"]))
        versions = []
        for f in got:
            src = {"ref": f["ref"], "quote": flat(f["quote"])}
            v = next((v for v in versions if flat(v["text"]).lower() == flat(f["text"]).lower()
                      or src in v["sources"] or t in same), None)
            if v is None:
                versions.append({"text": flat(f["text"]), "sources": [src]})
            elif src not in v["sources"]:
                v["sources"].append(src)
        if t in same and len(got) > 1:
            notes.append(f"{t}: {len(got)} wordings read as one fact (--same)")
        if t in settled:
            versions = [v for v in versions if v["text"].lower() not in keyed[t].lower()]
            if versions:
                if t in logged:
                    notes.append(f"{t}: a plan says otherwise than the Regent answered; the answer stands")
                else:
                    versions = [{"text": keyed[t], "standing": True, "sources": []}] + versions
                    questions.append(conflict(n, key, versions))
            continue
        if len(versions) == 1:
            facts.append(dict(versions[0], field=n, key=key))
        else:
            questions.append(conflict(n, key, versions))
    have = settled | {tag(f["field"], f["key"]) for f in facts} | {tag(q["field"], q["key"]) for q in questions}
    asked = {}
    for role, plan in plans.items():
        for q in plan["questions"]:
            asked.setdefault((q["field"], q["key"]), []).append((rank(q["field"], role), q))
    for (n, key), got in sorted(asked.items()):
        if tag(n, key) in have:
            continue
        q = min(got, key=lambda x: x[0])[1]
        opts = [{"value": f"o{i}", "label": flat(o["label"]), "description": flat(o["description"])}
                for i, o in enumerate(q["options"], 1)]
        questions.append({"field": n, "key": key, "ask": flat(q["ask"]), "options": opts})
        have.add(tag(n, key))
    for n, key, ask, opts in KEYS:
        if tag(n, key) not in have and n not in prose:
            questions.append({"field": n, "key": key, "ask": ask, "options": [
                {"value": f"o{i}", "label": a, "description": b} for i, (a, b) in enumerate(opts, 1)]})
    order = {(n, k): i for i, (n, k, *_) in enumerate(KEYS)}
    questions.sort(key=lambda q: (q["field"], order.get((q["field"], q["key"]), 99), q["key"]))
    unknowns = {}
    for plan in plans.values():
        for u in plan["unknowns"]:
            unknowns.setdefault(flat(u["question"]).lower(), {k: flat(v) for k, v in u.items()})
    return {"facts": facts, "questions": questions, "unknowns": list(unknowns.values()), "notes": notes}


def conflict(field, key, versions):
    if len(versions) > 4:
        raise Refused(f"{tag(field, key)}: {len(versions)} versions of one fact, a pop-up holds 4: check the key, or use --same")
    opts = [{"value": f"v{i}", "label": f"Version {'ABCD'[i - 1]}", "text": v["text"], "sources": v["sources"],
             "standing": v.get("standing", False),
             "description": v["text"] + (f" (in {', '.join(dict.fromkeys(s['ref'] for s in v['sources']))})" if v["sources"]
                                         else " (in the briefing today)")} for i, v in enumerate(versions, 1)]
    return {"field": field, "key": key, "ask": f"The material disagrees on {key.replace('-', ' ')} ({FIELDS[field]}). Which holds?",
            "options": opts}


def schema_of(merged):
    """The elicitation schema of the open questions; None when nothing is open."""
    qs, heads = [], set()
    for i, q in enumerate(merged["questions"]):
        opts = [{k: o[k] for k in ("value", "label", "description")} for o in q["options"]]
        for way in (TBD_OPT, PROOF_OPT):
            if len(opts) < elicit.OPTIONS_MAX:
                opts.append(way)
        head, n = f"{q['field']} {q['key']}"[:elicit.HEADER_MAX].rstrip("- "), 2
        while head in heads:
            head, n = f"{head[:elicit.HEADER_MAX - len(str(n)) - 1]}~{n}", n + 1
        heads.add(head)
        qs.append({"id": f"B{q['field']:02d}-{q['key']}", "slot": f"b{q['field']:02d}_{q['key'].replace('-', '_')}",
                   "header": head, "order": i, "prompt": q["ask"].replace("{", "(").replace("}", ")"), "options": opts, "other": True})
    if not qs:
        return None
    schema = {"schema": SCHEMA, "version": 1, "about": "generated by briefing.py schema from the four role plans", "questions": qs}
    bad = elicit.problems(schema)
    if bad:
        raise Refused("the generated schema does not hold: " + " · ".join(bad[:4]))
    return schema


# ---------- write ------------------------------------------------------------------------------

def answers(repo, sid):
    """{question id: (value, day)} the Regent confirmed in that session; an agent's proposal is not one."""
    store = elicit.Store(repo)
    try:
        st = elicit.status(store, sid)
        params = store.params(sid)
    finally:
        store.close()
    if st["schema"] != SCHEMA:
        raise Refused(f"{sid} is not a briefing session ({st['schema']})")
    out = {}
    for qid, q in st["questions"].items():
        p = params.get(q["slot"])
        if q["status"] == "answered" and p and p["status"] == "confirmed" and p["provenance"].get("source") == "regent":
            out[qid] = (p["value"], p["provenance"]["at"][:10])
    return out


def put(text, field, key, line):
    """The document with this key's line in its field: in its own place when it has one, else in the slot, else last."""
    lines, secs = sections(text)
    if field not in secs:
        raise Refused(f"the briefing has no '## {field}.' section")
    _, a, b = secs[field]
    new = f"- **{key}:** {line}"
    own = next((i for i in range(a, b) if (m := LINE.match(lines[i])) and m.group(1) == key), None)
    slot = next((i for i in range(a, b) if lines[i].strip() == ">"), None)
    if own is not None:
        lines[own] = new
    elif slot is not None:
        lines[slot] = new
    else:
        last = max((i for i in range(a, b) if lines[i].strip()), default=a - 1)
        gap = [] if last >= a and LINE.match(lines[last]) else [""]
        lines[last + 1:last + 1] = gap + [new]
    return "\n".join(lines) + "\n"


def put_row(text, start, new, fallback):
    """A row added at the end of the first table after line start, taking the place of a blank one."""
    lines = text.splitlines()
    i = next((i for i in range(start, len(lines)) if lines[i].lstrip().startswith("|") or HEAD.match(lines[i])), len(lines))
    if i == len(lines) or not lines[i].lstrip().startswith("|"):
        lines[start:start] = ["", *fallback, new]
        return "\n".join(lines) + "\n"
    while i < len(lines) and lines[i].lstrip().startswith("|"):
        if not any(cells(lines[i])):
            lines[i] = new
            break
        i += 1
    else:
        lines.insert(i, new)
    return "\n".join(lines) + "\n"


def put_unknown(text, u):
    lines, secs = sections(text)
    if 11 not in secs:
        raise Refused("the briefing has no '## 11.' section")
    if any(flat(u["question"]).lower() in flat(x.replace("\\|", "|")).lower() for x in body(lines, secs[11])):
        return text
    return put_row(text, secs[11][1], row(u["text"], u["question"], u["who"]),
                   ["| Unknown | Closed question it must answer | Who could answer it |", "|---|---|---|"])


def put_log(text, day, t, ask, said):
    if next((r[3] for r in reversed(log_rows(text)) if r[1] == t), None) == flat(said):
        return text
    if not re.search(r"(?m)^#+ +Interview log\b", text):
        text = text.rstrip("\n") + "\n\n## Interview log\n"
    at = next(i for i, x in enumerate(text.splitlines()) if re.match(r"#+ +Interview log\b", x))
    return put_row(text, at + 1, row(day, t, ask, said), ["| Date | Field | Question asked | Answer |", "|---|---|---|---|"])


def sourced(text, sources):
    return text + " (" + "; ".join(("source: " if not i else "") + f"`{s['ref']}`: \"{s['quote']}\"" for i, s in enumerate(sources)) + ")"


def write(text, merged, said, owner):
    """The document with the merged facts, the unknowns and the Regent's answers in it. Written twice, it is the same."""
    keyed, _, _ = standing(text)
    for f in merged["facts"]:
        t = tag(f["field"], f["key"])
        if t not in keyed or "[TBD" in keyed[t]:
            text = put(text, f["field"], f["key"], sourced(f["text"], f["sources"]))
    for u in merged["unknowns"]:
        text = put_unknown(text, u)
    for q in merged["questions"]:
        got = said.get(f"B{q['field']:02d}-{q['key']}")
        if got is None:
            continue
        value, day = got
        t, o = tag(q["field"], q["key"]), next((o for o in q["options"] if o["value"] == value), None)
        if value == "tbd":
            line, spoken = f"[TBD — owner: {owner}] {q['ask']}", TBD_OPT["label"]
        elif value == "proof":
            line, spoken = "open, see field 11", PROOF_OPT["label"]
            text = put_unknown(text, {"text": f"{FIELDS[q['field']]}: {q['key'].replace('-', ' ')}", "question": q["ask"], "who": owner})
        elif o and "text" in o:
            spoken = f"{o['label']}: {o['text']}"
            line = o["text"] if o["standing"] else f"{o['text']} (the Regent, {day})"
        else:
            spoken = f"{o['label']}: {o['description']}" if o else value
            line = f"{spoken} (the Regent, {day})"
        text = put_log(put(text, q["field"], q["key"], line), day, t, q["ask"], spoken)
    return STATUS.sub(lambda m: m.group(1) + ("in interview" if m.group(2) in ("empty", "in interview", "complete") else m.group(2))
                      + m.group(3), text, count=1)


def close(text, day):
    """The document marked complete, or a refusal naming what is missing."""
    bad = [m for level, m in findings(STATUS.sub(r"\1in interview\3", text, count=1)) if level == "FAIL"]
    if bad:
        raise Refused("not complete: " + " · ".join(bad))
    if not STATUS.search(text):
        raise Refused("no '**Status:** `...`' line to set: write it by hand")
    text = STATUS.sub(r"\1complete\3", text, count=1)
    return re.sub(r"(\*\*Completed on:\*\*[ \t]*)[^·\n]*?(?=[ \t]*(?:·|$))", lambda m: m.group(1) + day, text, count=1, flags=re.M)


# ---------- cli --------------------------------------------------------------------------------

def save(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def held(path):
    if not path.is_file():
        raise Refused(f"no briefing at {path.as_posix()}: scaffold it first")
    return path.read_text(encoding="utf-8")


def merged_of(run):
    p = run / "merged.json"
    if not p.is_file():
        raise Refused(f"no {p.as_posix()}: merge the plans first")
    return json.loads(p.read_text(encoding="utf-8"))


def gather(repo, run):
    """The four plans in the run folder, each checked against its sources."""
    plans, bad = {}, []
    for role in ROLES:
        p = run / f"{role.lower()}.md"
        if not p.is_file():
            bad.append(f"{role}: no {p.name} in {run.as_posix()}")
            continue
        text = p.read_text(encoding="utf-8")
        wrong = plan_problems(text, role, repo, run)
        bad += [f"{role} {m}" for _, m in wrong]
        plans[role] = None if wrong else read_plan(text)[0]
    if bad:
        raise Refused("the plans do not hold:\n  " + "\n  ".join(bad))
    return plans


def cli(argv):
    ap = argparse.ArgumentParser(prog="briefing.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = {}
    for name in ("locate", "scaffold", "plan-check", "merge", "schema", "write", "close", "check", "fields"):
        p[name] = sub.add_parser(name)
        for opt in ("--repo", "--file", "--run"):
            p[name].add_argument(opt, default="." if opt == "--repo" else None)
    p["plan-check"].add_argument("path")
    p["plan-check"].add_argument("--role")
    p["merge"].add_argument("--same", nargs="*", default=[])
    p["merge"].add_argument("--join", nargs="*", default=[], metavar="FROM=TO")
    p["write"].add_argument("--from-elicit")
    p["write"].add_argument("--owner", default="RGN")
    for name in ("scaffold", "close"):
        p[name].add_argument("--yes", action="store_true")
    a = ap.parse_args(argv)
    repo = wire.repo_root(Path(a.repo).resolve())
    try:
        if a.cmd == "fields":
            for n, key, ask, _ in KEYS:
                print(wire.one_line(tag(n, key), LEAD[n], ask))
            return 0
        path = locate(repo, a.file)
        if a.cmd == "locate":
            print(f"briefing  {path.as_posix()}  ({'exists' if path.is_file() else 'absent'})")
            print(f"run       {run_folder(repo, a.run, create=True).as_posix()}")
            return 0
        if a.cmd == "scaffold":
            if path.is_file():
                raise Refused(f"{path.as_posix()} exists: it is completed, never overwritten")
            if not a.yes:
                raise Refused(f"it would create {path.as_posix()}: --yes once the Regent agreed")
            save(path, TEMPLATE.read_text(encoding="utf-8"))
            print(f"created   {path.as_posix()}")
            return 0
        if a.cmd == "check":
            found = findings(held(path))
            for level, msg in found:
                print(f"{level:<5} {msg}")
            fails = sum(1 for x in found if x[0] == "FAIL")
            print(f"briefing: {fails} fail, {len(found) - fails} warn -> {'does not hold' if fails else 'holds'}")
            return 1 if fails else 0
        run = run_folder(repo, a.run, create=True)
        if a.cmd == "plan-check":
            text = sys.stdin.read() if a.path == "-" else Path(a.path).read_text(encoding="utf-8")
            bad = plan_problems(text, a.role, repo, run)
            for _, m in bad:
                print(f"RETURN {m}")
            print(f"plan: {len(bad)} finding(s)")
            return 1 if bad else 0
        if a.cmd == "merge":
            text = held(path) if path.is_file() else TEMPLATE.read_text(encoding="utf-8")
            m = merge(gather(repo, run), text, a.same, a.join)
            for f in m["facts"]:
                print(f"FACT · {tag(f['field'], f['key'])} · {f['text']}")
            save(run / "merged.json", json.dumps(m, ensure_ascii=False, indent=1) + "\n")
            for q in m["questions"]:
                kind = "CONFLICT" if any("text" in o for o in q["options"]) else "ASK"
                print(wire.one_line(kind, tag(q["field"], q["key"]), q["ask"]))
                for o in q["options"] if kind == "CONFLICT" else []:
                    print(f"  {o['label']}: {o['description']}")
            for n in m["notes"]:
                print(f"NOTE {n}")
            print(f"merged: {len(m['facts'])} fact(s), {len(m['questions'])} question(s), {len(m['unknowns'])} unknown(s)")
            return 0
        if a.cmd == "schema":
            s = schema_of(merged_of(run))
            if s is None:
                print("no open question")
                return 0
            save(run / "schema.json", json.dumps(s, ensure_ascii=False, indent=1) + "\n")
            print((run / "schema.json").as_posix())
            return 0
        text = held(path)
        if a.cmd == "close":
            if not a.yes:
                raise Refused("it marks the briefing complete, so it runs only on the Regent's yes (--yes)")
            save(path, close(text, wire.today()))
            print(f"complete  {path.as_posix()}")
            return 0
        m = merged_of(run)
        said = answers(repo, a.from_elicit) if a.from_elicit else {}
        save(path, write(text, m, said, a.owner))
        left = [tag(q["field"], q["key"]) for q in m["questions"] if f"B{q['field']:02d}-{q['key']}" not in said]
        print(f"written   {path.as_posix()}: {len(m['facts'])} fact(s), {len(said)} answer(s)")
        if left:
            print("unanswered " + ", ".join(left))
        return 0
    except (Refused, elicit.Refused, elicit.NoStore) as e:
        print(f"briefing.py: {e}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"briefing.py: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


# ---------- self-test --------------------------------------------------------------------------

def fixture_plans():
    def plan(role, facts=(), questions=(), unknowns=()):
        return "Read.\n\n```json\n" + json.dumps({
            "plan": SCHEMA, "role": role, "facts": [dict(zip(("field", "key", "text", "ref", "quote"), f, strict=True)) for f in facts],
            "questions": [{"field": n, "key": k, "ask": q, "options": [{"label": x, "description": y} for x, y in o]}
                          for n, k, q, o in questions],
            "unknowns": [dict(zip(("text", "question", "who"), u, strict=True)) for u in unknowns]}, ensure_ascii=False) + "\n```\n"

    cost = "clerks lose two hours a day copying orders"
    return {
        "PO": plan("PO", [(1, "problem", "Clerks lose two hours a day copying orders.", "message", cost),
                          (8, "size", "Forty clerks.", "message", "about forty clerks")],
                   [(4, "outcome", "Which step disappears first?", (("Copying", "no order is typed twice"), ("Filing", "no paper is kept")))]),
        "DA": plan("DA", [(8, "size", "Sixty clerks and 300 orders a month.", "docs/notes.md", "sixty clerks, 300 orders a month")],
                   [], [("Peak load", "How many orders arrive in the busiest hour?", "the sales lead")]),
        "DV": plan("DV", [(1, "problem", "Orders are copied by hand.", "message", cost), (6, "stack", "It runs on .NET.", "docs/notes.md", "we only host .NET")],
                   [(6, "availability", "Does the depot lose its network?", (("Often", "it must work offline"), ("Rarely", "it may assume a network")))]),
        "QA": plan("QA", [], [(4, "outcome", "What proves it?", (("Time", "minutes per order"), ("Errors", "wrong orders")))])}


def selftest():
    cases = []

    def refused(call, *args):
        try:
            call(*args)
        except (Refused, elicit.Refused) as e:
            return str(e)
        return ""

    template = TEMPLATE.read_text(encoding="utf-8")
    fails = [m for level, m in findings(template) if level == "FAIL"]
    cases.append((len(fails) == 10 and all("is empty" in m for m in fails), f"check: the template has its fields, all empty {fails[:2]}"))
    other = "\n".join(f"## {n}. Another title\n\nWords.\n" for n in range(1, 12))
    cases.append((not [m for level, m in findings(other) if level == "FAIL"], "check: fields are read by number, whatever their titles"))
    cases.append((any("field 7" in m for _, m in findings(other.replace("## 7.", "## Seven"))), "check: a missing field fails"))
    cases.append((any("no owner" in m for _, m in findings(other.replace("Words.", "[TBD]", 1)))
                  and not any("no owner" in m for _, m in findings(other.replace("Words.", "[TBD — owner: Ana] when", 1))),
                  "check: a TBD needs an owner"))
    cases.append((any("states no source" in m for _, m in findings(other.replace("Words.", "- **users:** Clerks", 1))),
                  "check: a line of this script's with no source fails"))
    cases.append((any("status reads complete" in m for _, m in findings(template.replace("`empty`", "`complete`"))),
                  "check: complete with an empty field fails"))
    with tempfile.TemporaryDirectory() as tmp:
        repo = wire.build_fixture(Path(tmp) / "p")
        (repo / "docs").mkdir(exist_ok=True)
        (repo / "docs" / "notes.md").write_text("We only host .NET.\nSixty clerks,\n300 orders a month.\n", encoding="utf-8")
        path, run = locate(repo), run_folder(repo, create=True)
        save(run / "message.md", "Our clerks lose two hours a day copying orders.\nThere are about forty clerks.\n")
        save(path, template)
        texts = fixture_plans()
        for role, text in texts.items():
            save(run / f"{role.lower()}.md", text)
        cases.append((all(plan_problems(t, r, repo, run) == [] for r, t in texts.items()), "plan: four sound plans pass"))
        for label, role, old, new, want in (
                ("a quote that is not in its source", "PO", "about forty clerks", "about fifty clerks", "the quote is not in"),
                ("a source that is no file", "DV", "docs/notes.md", "docs/none.md", "no source"),
                ("a source outside the repository", "DV", "docs/notes.md", "../../etc/passwd", "no source"),
                ("a fact with no quote", "PO", "about forty clerks", "", "quote left empty"),
                ("a field for reasoning", "QA", '"unknowns"', '"why": "x", "unknowns"', "not in the shape"),
                ("another role's plan", "QA", '"QA"', '"DV"', "wanted QA"),
                ("a field past ten", "PO", '"field": 8', '"field": 11', "1 to 10"),
                ("one option", "QA", ', {"label": "Errors", "description": "wrong orders"}', "", "2 or 3")):
            got = plan_problems(texts[role].replace(old, new), role, repo, run)
            cases.append((texts[role] != texts[role].replace(old, new) and any(want in m for _, m in got), f"plan: {label} is refused {got[:1]}"))
        two = json.loads(FENCE.search(texts["PO"]).group(1))
        two["facts"].append(dict(two["facts"][1], text="Sixty clerks.", ref="docs/notes.md", quote="sixty clerks"))
        both = "```json\n" + json.dumps(two) + "\n```"
        two["facts"].append(dict(two["facts"][-1], text="60 clerks."))
        alone = merge({"PO": read_plan(both)[0]}, template)
        cases.append((plan_problems(both, "PO", repo, run) == [] and any("disagrees on size" in q["ask"] for q in alone["questions"])
                      and any("twice from one quote" in m for _, m in plan_problems("```json\n" + json.dumps(two) + "\n```", "PO", repo, run)),
                      "plan: one role may state two sources that disagree; one quote twice is refused"))
        split = json.loads(json.dumps(two))
        split["facts"] = split["facts"][:-1]
        split["facts"][-1]["key"] = "clerks"
        old = tag(split["facts"][1]["field"], split["facts"][1]["key"])
        new = tag(split["facts"][-1]["field"], "clerks")
        apart, one = merge({"PO": split}, template), merge({"PO": split}, template, (), [f"{new}={old}"])
        cases.append((not any("disagrees" in q["ask"] for q in apart["questions"]) and any("disagrees" in q["ask"] for q in one["questions"])
                      and any("(--join)" in n for n in one["notes"]), "merge: --join brings one topic under one name, so a hidden conflict is asked"))
        opts = [{"label": "a", "description": "b"}, {"label": "c", "description": "d"}]
        ask = lambda k: {"field": 4, "key": k, "ask": f"{k}?", "options": opts}
        pair = {r: {"facts": [], "questions": [ask(k)], "unknowns": []} for r, k in (("PO", "late"), ("QA", "due"))}
        got = [q["ask"] for q in merge(pair, template, (), ["4.due=4.late"])["questions"]]
        cases.append(("late?" in got and "due?" not in got, "merge: two joined questions are asked once, in the leading role's words"))
        cases.append(("no topic" in refused(merge, pair, template, (), ["4.none=4.late"]) and "no topic" in refused(merge, pair, template, (), ["4.due=4.none"])
                      and "FROM and a TO" in refused(merge, pair, template, (), ["4.due=4.late", "4.late=4.proof"])
                      and "FROM=TO" in refused(merge, pair, template, (), ["4.due"]), "merge: a --join that names nothing, or chains, is refused"))
        cases.append((plan_problems("no plan here", "PO")[0][0] == "plan", "plan: a return with no plan is refused"))
        (run / "qa.md").unlink()
        cases.append(("QA: no qa.md" in refused(gather, repo, run), "merge: a missing plan stops it"))
        save(run / "qa.md", texts["QA"])
        plans = gather(repo, run)
        m = merge(plans, template)
        got = {tag(q["field"], q["key"]): q for q in m["questions"]}
        cases.append(([tag(f["field"], f["key"]) for f in m["facts"]] == ["1.problem", "6.stack"]
                      and m["facts"][0]["text"].startswith("Clerks lose"), "merge: one quote is one fact, in the lead role's words"))
        cases.append((len(got["8.size"]["options"]) == 2 and "Version A" == got["8.size"]["options"][0]["label"]
                      and got["8.size"]["options"][0]["text"].startswith("Sixty"), "merge: facts that disagree become a question, the lead's first"))
        cases.append((got["4.outcome"]["ask"] == "Which step disappears first?" and got["6.availability"]["ask"].startswith("Does the depot"),
                      "merge: a repeated question is asked once, in the lead's words, before the script's own"))
        cases.append(([q["field"] for q in m["questions"]] == sorted(q["field"] for q in m["questions"])
                      and {tag(n, k) for n, k, *_ in KEYS} <= set(got) | {"1.problem"}, "merge: what no plan covers is asked, in field order"))
        one = merge(plans, template, ["8.size"])
        cases.append((any(f["key"] == "size" and len(f["sources"]) == 2 for f in one["facts"]) and one["notes"] != []
                      and "names no fact" in refused(merge, plans, template, ["8.none"]), "merge: --same joins two wordings and says so"))
        schema = schema_of(m)
        cases.append((elicit.problems(schema) == [] and all(2 <= len(q["options"]) <= 4 for q in schema["questions"])
                      and all(any(o["value"] == "tbd" for o in q["options"]) for q in schema["questions"]), "schema: it holds, each question with a way out"))
        first = write(template, m, {}, "Ana")
        cases.append((write(first, m, {}, "Ana") == first and "`in interview`" in first and "busiest hour" in first
                      and "copying orders\")" in first, "write: facts and unknowns land with their source; twice is the same"))
        store = elicit.Store(repo)
        sid = elicit.start(store, schema, "briefing")["session_id"]
        say = {"B08-size": "Version B", "B06-availability": "Often", "B06-retention": "Ten years, " + "then archived " * 60,
               "B09-never-break": "I do not know yet", "B10-never-do": "Nobody knows yet"}
        for q in schema["questions"]:
            if q["id"] != "B05-shape":
                elicit.record_answer(store, sid, q["id"], say.get(q["id"], "Typed | words"))
        elicit.accept(store, sid, "B05-shape", "Web", "agent")
        store.close()
        said = answers(repo, sid)
        done = write(first, m, said, "Ana")
        cases.append(("B05-shape" not in said and "**shape:**" not in done, "write: an agent's proposal is no answer"))
        cases.append((write(done, m, said, "Ana") == done, "write: the answers written twice are the same document"))
        day = wire.today()
        cases.append((f"- **size:** Forty clerks. (the Regent, {day})" in done and "[TBD — owner: Ana] What is worse" in done
                      and "open, see field 11" in done and "Often: it must work offline" in done and "| Out of scope: never do |" in done,
                      "write: a version, an option, a TBD and an unknown each read as answered"))
        cases.append((len(log_rows(done)) == len(said) and "Typed \\| words" in done, "write: each answer is logged once"))
        cases.append(("field 5" in refused(close, done, day), "close: an empty field keeps it open"))
        full = put(done, 5, "shape", f"Web (the Regent, {day})")
        shut = close(full, day)
        cases.append(("`complete`" in shut and f"**Completed on:** {day}\n" in shut and not [x for x in findings(shut) if x[0] == "FAIL"],
                      "close: a briefing that holds is marked complete"))
        again = merge(plans, full)
        cases.append(({tag(q["field"], q["key"]) for q in again["questions"]} == {"9.never-break"}
                      and any("the answer stands" in n for n in again["notes"]),
                      f"merge: a later run asks only what is still open {[tag(q['field'], q['key']) for q in again['questions']]}"))
        mine = other.replace("## 6. Another title\n\nWords.", "## 6. Another title\n\nOur own prose.")
        kept = write(mine, merge(plans, mine), {}, "Ana")
        cases.append(("Our own prose.\n\n- **stack:**" in kept and kept.count("Words.") == 10
                      and "6.retention" not in {tag(q["field"], q["key"]) for q in merge(plans, mine)["questions"]},
                      "merge: a briefing written by hand keeps its prose and is only added to"))
        changed = write(first.replace("It runs on .NET.", "It runs on Java."), m, {}, "Ana")
        asks = {tag(q["field"], q["key"]): q for q in merge(plans, changed)["questions"]}
        cases.append((asks["6.stack"]["options"][0]["standing"] and "in the briefing today" in asks["6.stack"]["options"][0]["description"],
                      "merge: a fact that disagrees with the briefing is a question"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            codes = [cli([*c, "--repo", str(repo)]) for c in (["check"], ["scaffold", "--yes"], ["merge"], ["schema"], ["close"])]
        cases.append((codes == [1, 1, 0, 0, 1],
                      f"cli: check fails while a field is empty; scaffold never overwrites; close waits for a yes {codes}"))
    return wire.check(cases)


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else cli(sys.argv[1:]))
