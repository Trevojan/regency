#!/usr/bin/env python3
"""briefing.py - one Briefing from four role plans: facts with a source, questions asked once, answers only the Regent's.

skills/briefing/SKILL.md. PO, DA, DV and QA read the same material apart and return a plan each; this script joins them,
builds the question schema for the elicitation engine (library/elicitation.md) and writes the project's BRIEFING.md. It
judges form, never merit: whether two wordings of one fact agree is said with --same, and recorded. What can be decided
without judgement is decided here, so two runs on one material differ only where the roles read differently: `next` does
every mechanical step and prints the one thing a person or a role has to do.

A plan is a role's return holding one ```json object:
  {"plan": "briefing", "role": "PO",
   "facts":     [{"field": 6, "key": "deadline", "text": "...", "ref": "message | <path>", "quote": "<verbatim>"}],
   "questions": [{"field": 6, "key": "availability", "ask": "...?", "options": [{"label": "...", "description": "..."}]}],
   "unknowns":  [{"text": "...", "question": "...?", "who": "..."}],
   "conflicts": ["8.size"]}      topics whose facts in this plan cannot all be true; the key may be left out
  field 1-10, key a topic of KEYS or OPTIONAL, else x-<slug> in a field the role leads; 2 or 3 options. A fact's quote
  must stand in the file its ref names: 'message' is <run>/message.md, the Regent's own words; a path is the repository's.

Modes:  next [--same ... --join ...] [--owner NAME] · prepare [PATH ...] · locate · scaffold --yes · plan-check FILE|- · merge [--same FIELD.KEY ...] [--join FROM=TO ...] · schema
        · write [--from-elicit EL-####] [--owner NAME] · close --yes · check · fields · --selftest
        (each takes --repo DIR, --file BRIEFING, --run DIR; the run folder is <virtual>/briefing, kept out of git)
Exit 0 done · 1 refused, or a check that fails · 2 nothing to work on.
Pure standard library, Python 3.14+.
"""
import argparse
import contextlib
import difflib
import hashlib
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
PACKET = TEMPLATE.with_name("PACKET.md")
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
    (8, "size", "About how many records does it hold?",
     (("Hundreds", "a list one person can read through"), ("Thousands", "found by searching"), ("More", "tens of thousands and up"))),
    (8, "people", "How many people use it?",
     (("One person", "a single user"), ("A team", "tens of users"), ("Many", "hundreds of users or more"))),
    (9, "never-break", "What is worse broken than missing, and how is it proven?", ()),
    (10, "never-do", "What will it never do, though people may assume it does?", ()),
]
OPTIONAL = [  # the topics briefings keep raising, under one name each: asked only when a role raises them (field, key, question)
    (2, "may-do", "What may each kind of user see, change or delete?"),
    (2, "recording", "Who enters each change, and when?"),
    (3, "keep", "What works well today and must not be lost?"),
    (3, "past-data", "What happens to the records that already exist?"),
    (4, "functions", "What must it let people do in its first version?"),
    (4, "rule", "When does a record reach the state the outcome speaks of (late, low, done)?"),
    (5, "base", "Which existing code or product is it built on?"),
    (5, "devices", "On which devices is it used, and by whom?"),
    (6, "deadline", "By when must it be in use?"),
    (6, "budget", "What may it cost, once and every month?"),
    (6, "platform", "Which operating system or hosting must it run on?"),
    (6, "stack", "Which languages, frameworks or tools are fixed?"),
    (6, "upkeep", "Who looks after it once it runs, backups and updates included?"),
    (7, "reports", "What must it hand to someone outside, and how often?"),
    (7, "notices", "Whom does it contact by itself, and how?"),
    (8, "volume", "How many records are added or changed on a busy day?"),
    (8, "growth", "How fast do those numbers grow?"),
    (8, "history", "What is kept about each change to a record, and for how long?"),
    (8, "relations", "Which records belong to which others, one or many?"),
    (9, "private", "What must some people never see, and how is it kept from them?"),
    (10, "neighbours", "Which nearby task does it leave alone, for now or for good?"),
]
LISTED = {(n, k) for n, k, *_ in KEYS + OPTIONAL}
HOME = {k: n for n, k in LISTED}
MUST = {(n, k) for n, k, *_ in KEYS}
QUESTIONS_MAX, EXTRA_FACTS, EXTRA_ASKS = 6, 3, 1  # per plan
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


def quoted(held, quote):
    """Where a quote stands in a text, both flattened and case aside: (start, end), or None."""
    at = flat(held).lower().find(flat(quote).lower())
    return (at, at + len(flat(quote))) if at >= 0 else None


def overlap(a, b):
    """Whether two sources are one passage: the same ref, and most of the shorter quote stands in the other."""
    if a["ref"] != b["ref"]:
        return False
    x, y = (flat(s["quote"]).lower().strip(" .,;:") for s in (a, b))
    if x in y or y in x:
        return True
    return difflib.SequenceMatcher(None, x, y, autojunk=False).find_longest_match().size >= 0.7 * min(len(x), len(y))


def numbers(v):
    return set(re.findall(r"\d+(?:[.,]\d+)*", v["text"]))


def disputed(versions):
    """Whether numbers prove what no role declared: two sources that each give figures, and share none."""
    return any(numbers(a) and numbers(b) and not numbers(a) & numbers(b) and a["sources"][0]["ref"] != b["sources"][0]["ref"]
               for i, a in enumerate(versions) for b in versions[i + 1:])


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

    for k in sorted(set(plan) - {"plan", "role", "facts", "questions", "unknowns", "conflicts"}):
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
    def named(where, x, name, most):
        """A topic of the list, or an x- one in a field the role leads."""
        n, k = x["field"], x["key"]
        if (n, k) in LISTED:
            return
        if not k.startswith("x-"):
            bad(where, f"{tag(n, k)} is no topic: " + (f"it is {tag(HOME[k], k)}" if k in HOME else f"take one of the list, else x-{k}"))
        elif LEAD[n] != plan.get("role"):
            bad(where, f"{tag(n, k)}: an x- topic is for the role that leads the field ({LEAD[n]})")
        else:
            extra.setdefault(name, set()).add((n, k))
            if len(extra[name]) > most:
                bad(where, f"more than {most} x- {name}: keep those that change what is built")

    extra = {}
    for where, f in rows("facts", {"field", "key", "text", "ref", "quote"}):
        named(where, f, "facts", EXTRA_FACTS)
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
            elif quoted(held, quote) is None:
                bad(where, f"the quote is not in '{f['ref']}'")
    held_by = {}
    for f in plan["facts"] if isinstance(plan.get("facts"), list) else []:
        if isinstance(f, dict):
            t = tag(f.get("field"), f.get("key"))
            held_by[t] = held_by.get(t, 0) + 1
    against = plan.get("conflicts", [])
    if not isinstance(against, list) or not all(isinstance(t, str) and held_by.get(t, 0) > 1 for t in against):
        bad("conflicts", "names topics (field.key) that hold two or more facts of this plan")
    asked = set()
    for where, q in rows("questions", {"field", "key", "ask", "options"}):
        if (q["field"], q["key"]) in asked:
            bad(where, f"{tag(q['field'], q['key'])} is asked twice in this plan")
        asked.add((q["field"], q["key"]))
        named(where, q, "questions", EXTRA_ASKS)
        if len(asked) == QUESTIONS_MAX + 1:
            bad(where, f"more than {QUESTIONS_MAX} questions: keep those whose answer changes what is built")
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
    renamed = lambda t: tag(*names[t]) if t in names else t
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
    out = {r: dict(p, facts=[moved(f) for f in p["facts"]], questions=[moved(q) for q in p["questions"]],
                   conflicts=[renamed(t) for t in p.get("conflicts", [])]) for r, p in plans.items()}
    return out, [f"{a}: read as {tag(*b)} (--join)" for a, b in names.items()]


def merge(plans, text, same=(), join=()):
    """The four plans and the briefing as it stands, as one: {facts, questions, unknowns, notes}."""
    keyed, prose, logged = standing(text)
    plans, notes = joined(plans, join, keyed)
    by, facts, questions = {}, [], []
    for role, plan in plans.items():
        for f in plan["facts"]:
            by.setdefault((f["field"], f["key"]), []).append(dict(f, role=role))
    for k, v in by.items():  # an x- fact read from a passage a listed topic, or an earlier x- one, already carries
        for f in list(v) if k not in LISTED else ():
            home = next((o for o in sorted(by, key=lambda o: (o not in LISTED, o)) if (o in LISTED or o < k)
                         and any(overlap(f, g) for g in by[o])), None)
            if home:
                v.remove(f)
                notes.append(f"{tag(*k)}: same passage as {tag(*home)}, left out: {flat(f['text'])}")
    by = {k: v for k, v in by.items() if v}
    unused = set(same) - {tag(*k) for k in by}
    if unused:
        raise Refused("--same names no fact of these plans: " + ", ".join(sorted(unused)))
    against = {t for p in plans.values() for t in p.get("conflicts", [])}
    settled = {k for k, v in keyed.items() if "[TBD" not in v}
    for (n, key), got in sorted(by.items()):
        t = tag(n, key)
        # the widest passage first, then the leading role's: a narrower reading of one passage adds nothing
        got.sort(key=lambda f: (-len(flat(f["quote"])), rank(f["field"], f["role"])))
        versions = []
        for f in got:
            src = {"ref": f["ref"], "quote": flat(f["quote"])}
            v = next((v for v in versions if any(overlap(src, s) for s in v["sources"])), None)
            if v is None and (v := next((v for v in versions if flat(v["text"]).lower() == flat(f["text"]).lower() or t in same), None)):
                v["sources"].append(src)
            elif v is None:
                versions.append({"text": flat(f["text"]), "sources": [src]})
        if t in same and len(got) > 1:
            notes.append(f"{t}: {len(got)} wordings read as one fact (--same)")
        if t in settled:
            versions = [v for v in versions if v["text"].lower() not in keyed[t].lower()
                        and not all(s["quote"].lower() in keyed[t].lower() for s in v["sources"])]
            if versions:
                if t in logged:
                    notes.append(f"{t}: a plan says otherwise than the Regent answered; the answer stands")
                else:
                    versions = [{"text": keyed[t], "standing": True, "sources": []}] + versions
                    questions.append(conflict(n, key, versions))
            continue
        if len(versions) == 1 or not (t in against or disputed(versions)):  # what does not contradict adds up
            facts.append({"text": " ".join(v["text"] if v["text"][-1] in ".!?" else v["text"] + "." for v in versions),
                          "sources": [s for v in versions for s in v["sources"]], "field": n, "key": key})
        else:
            questions.append(conflict(n, key, versions))
    have = settled | {tag(f["field"], f["key"]) for f in facts} | {tag(q["field"], q["key"]) for q in questions}
    asked = {}
    for role, plan in plans.items():
        for q in plan["questions"]:
            asked.setdefault((q["field"], q["key"]), []).append((rank(q["field"], role), q))
    told = {tag(f["field"], f["key"]): sourced(f["text"], f["sources"]) for f in facts}
    for (n, key), got in sorted(asked.items()):
        t, (lead, q) = tag(n, key), min(got, key=lambda x: x[0])
        beside = told.get(t) or (keyed[t] if t in settled and t not in logged else None)
        if t in have and (lead[0] or not beside):  # only the role that leads the field may ask past a fact
            if not any(tag(x["field"], x["key"]) == t for x in questions):
                notes.append(f"{t}: not asked, it is already answered: {flat(q['ask'])}")
            continue
        opts = [{"value": f"o{i}", "label": flat(o["label"]), "description": flat(o["description"])}
                for i, o in enumerate(q["options"], 1)]
        questions.append({"field": n, "key": key, "ask": flat(q["ask"]), "options": opts} | ({"beside": beside} if beside else {}))
        have.add(tag(n, key))
    for n, key, ask, opts in KEYS:
        if tag(n, key) not in have and n not in prose:
            questions.append({"field": n, "key": key, "ask": ask, "options": [
                {"value": f"o{i}", "label": a, "description": b} for i, (a, b) in enumerate(opts, 1)]})
    order = {(n, k): i for i, (n, k, *_) in enumerate(KEYS)}
    # what every briefing needs and what the sources dispute come first: the Regent may stop at any wave
    questions.sort(key=lambda q: ((q["field"], q["key"]) not in MUST and not apart(q), q["field"],
                                  order.get((q["field"], q["key"]), 99), q["key"]))
    unknowns = {}
    for plan in plans.values():
        for u in plan["unknowns"]:
            unknowns.setdefault(flat(u["question"]).lower(), {k: flat(v) for k, v in u.items()})
    return {"facts": facts, "questions": questions, "unknowns": list(unknowns.values()), "notes": notes}


def label_of(v, taken):
    """How a version is called: by where it stands, since the Regent knows the sources and not a letter."""
    ref = v["sources"][0]["ref"] if v["sources"] else ""
    name = "The briefing today" if not ref else "Your request" if ref == "message" else Path(ref).name[:40]
    out, n = name, 2
    while out in taken:
        out, n = f"{name} ({n})", n + 1
    return out


def conflict(field, key, versions):
    if len(versions) > 4:
        raise Refused(f"{tag(field, key)}: {len(versions)} versions of one fact, a pop-up holds 4: check the key, or use --same")
    opts = []
    for i, v in enumerate(versions, 1):
        opts.append({"value": f"v{i}", "label": label_of(v, {o["label"] for o in opts}), "text": v["text"], "sources": v["sources"],
                     "standing": v.get("standing", False), "description": v["text"]})
    if len(opts) == 2 and not any(o["standing"] for o in opts):
        opts.append({"value": "both", "label": "Both hold", "text": " ".join(v["text"] for v in versions), "sources": [],
                     "standing": False, "description": "they do not contradict each other; both are written"})
    about = next((ask for n, k, ask, *_ in KEYS + OPTIONAL if (n, k) == (field, key)), key.replace("-", " "))
    return {"field": field, "key": key, "ask": f"The sources say different things here. Which holds? ({about})", "options": opts}


def apart(q):
    """Whether a question is a conflict between versions, and not an open topic."""
    return any("text" in o for o in q["options"])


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
            ways = {flat(o["label"]).lower(): o["value"] for o in (TBD_OPT, PROOF_OPT)}  # typed where the pop-up had no room for it
            out[qid] = (ways.get(flat(p["value"]).lower().rstrip("."), p["value"]), p["provenance"]["at"][:10])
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
            spoken = f"{o['label']}: {o['description']}" if o else re.sub(r"(?i)\[(?=TBD)", "(", value)  # typed: no mark of ours
            line = f"{spoken} (the Regent, {day})"
        line = f"{q['beside']} {line}" if q.get("beside") else line  # the fact stays, and the answer completes it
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


def fingerprint(*texts):
    return hashlib.sha256("\0".join(texts).encode()).hexdigest()[:16]


def refs_of(repo, run, named=()):
    """The material as refs, and what cannot be read: the Regent's message, .scope/, and the paths named."""
    if not flat(material("message", repo, run)):
        raise Refused(f"no {(run / 'message.md').as_posix()}: write the Regent's own words there first, word for word")
    refs, out = ["message"], []
    for given in ([".scope"] if Path(repo, ".scope").is_dir() else []) + list(named):
        p = Path(repo, given)
        rel = wire.rel_posix(p, repo)
        if rel is None or not p.exists():
            raise Refused(f"'{given}' is no path inside the repository: copy it in first, or leave it out")
        for f in sorted(x for x in p.rglob("*") if x.is_file()) if p.is_dir() else [p]:
            ref = wire.rel_posix(f, repo)
            if ref not in refs and ref not in out:
                (refs if flat(material(ref, repo, run)) else out).append(ref)
    return refs, out


def prints(repo, run, refs):
    return {r: fingerprint(material(r, repo, run) or "") for r in refs}


def topics(role=None):
    return [f"{tag(n, k)} · {LEAD[n]}{' · must' if (n, k) in MUST else ''} · {ask}"
            for n, k, ask, *_ in sorted(KEYS + OPTIONAL, key=lambda t: (t[0], t[:2] not in MUST)) if role in (None, LEAD[n])]


def prepare(repo, run, path, named=()):
    """One packet per role from one template, and the material's fingerprints. Earlier plans move aside: none is merged again."""
    refs, unread = refs_of(repo, run, named)
    old = merged_of(run) if (run / "merged.json").is_file() else {}
    if old.get("session") and not old.get("asked"):  # an interview cut short: its answers land before its session closes
        save(path, write(held(path), old, answers(repo, old["session"]), "RGN"))
        store = elicit.Store(repo)
        try:
            elicit.reset(store, old["session"])
        finally:
            store.close()
    for name in [f"{r.lower()}.md" for r in ROLES] + ["merged.json", "schema.json"]:
        if (run / name).is_file():
            (run / "before").mkdir(exist_ok=True)
            (run / name).replace(run / "before" / name)
    where = lambda r: (run / "message.md" if r == "message" else Path(repo, r)).resolve().as_posix()
    for role in ROLES:
        text = PACKET.read_text(encoding="utf-8")
        for k, v in {"ROLE": role, "SPEC": (ROOT / "library" / "team" / f"{role}.md").as_posix(), "BRIEFING": path.resolve().as_posix(),
                     "INPUTS": "\n".join(f'  "{r}"  {where(r)}' for r in refs), "RETURN": (run / f"{role.lower()}.md").resolve().as_posix(),
                     "LEADS": ", ".join(f"{n} {FIELDS[n]}" for n, r in LEAD.items() if r == role), "TOPICS": "\n".join(topics()),
                     "QUESTIONS_MAX": str(QUESTIONS_MAX), "EXTRA_FACTS": str(EXTRA_FACTS), "EXTRA_ASKS": str(EXTRA_ASKS)}.items():
            text = text.replace("{" + k + "}", v)
        save(run / f"packet-{role.lower()}.md", text)
    save(run / "material.json", json.dumps({"named": list(named), "refs": prints(repo, run, refs), "unreadable": unread}, indent=1) + "\n")
    return refs, unread


def prepared(repo, run):
    """The material the plans were asked to read, or None when it was never prepared or has changed since."""
    p = run / "material.json"
    got = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
    return got if got and prints(repo, run, got["refs"]) == got["refs"] else None


def unquoted(plans, repo, run, refs):
    """[(ref, sentence)] no fact quotes, and {ref: count} for a long text: what the reading may have missed."""
    out, many = [], {}
    for ref in refs:
        text = material(ref, repo, run) or ""
        spans = [s for p in plans.values() for f in p["facts"] if f["ref"] == ref and (s := quoted(text, f["quote"]))]
        whole, at, left = flat(text), 0, []
        for part in (x for line in text.splitlines() for x in re.split(r"(?<=[.!?])\s+", flat(line))):
            i = whole.find(part, at) if part else -1
            if i < 0:
                continue
            at = i + len(part)
            if len(re.findall(r"\w+", part)) > 2 and not part.startswith(("#", "|")) and not any(a < at and i < b for a, b in spans):
                left.append(part)
        if ref != "message" and len(left) > 15:
            many[ref] = len(left)
        else:
            out += [(ref, x) for x in left]
    return out, many


def gather(repo, run):
    """The four plans in the run folder, each checked against its sources."""
    plans, bad = {}, []
    if (run / "material.json").is_file() and prepared(repo, run) is None:
        raise Refused("the material changed since the roles read it: prepare it again")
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


def digest(run):
    return fingerprint(*[(run / f"{r.lower()}.md").read_text(encoding="utf-8") for r in ROLES])


def merge_run(repo, run, path, same, join, reviewed):
    """Merge what stands in the run folder, keep it, and return it with what the plans left unquoted."""
    plans = gather(repo, run)
    m = merge(plans, held(path), same, join)
    got = prepared(repo, run)
    left, many = unquoted(plans, repo, run, got["refs"] if got else ["message"])
    m |= {"of": digest(run), "reviewed": reviewed or not any(apart(q) for q in m["questions"]),
          "unused": [list(x) for x in left] + [[r, f"{n} sentences no fact quotes"] for r, n in many.items()]}
    save(run / "merged.json", json.dumps(m, ensure_ascii=False, indent=1) + "\n")
    return m


def show(m):
    for f in m["facts"]:
        print(f"FACT · {tag(f['field'], f['key'])} · {f['text']}")
    for q in m["questions"]:
        print(f"{'CONFLICT' if apart(q) else 'ASK'} · {tag(q['field'], q['key'])} · {q['ask']}")
        for o in q["options"] if apart(q) else []:
            print(f"  {o['label']}: {o['description']}")
    for n in m["notes"]:
        print(f"NOTE · {n}")
    for ref, part in m["unused"]:
        print(f"UNUSED · {ref} · {part}")
    print(f"merged: {len(m['facts'])} fact(s), {len(m['questions'])} question(s), {len(m['unknowns'])} unknown(s), {len(m['unused'])} unused")


def step(repo, path, run, owner):
    """Do every mechanical step that is due and return (state, what is left for a person or a role), one thing at a time.

    The state is read from the files each time, so an interrupted run goes on where it stopped."""
    here = f"python {Path(__file__).resolve().as_posix()}"
    if not path.is_file():
        return "SCAFFOLD", f"ask the Regent for a yes to create {path.as_posix()}, then: {here} scaffold --yes"
    if not flat(material("message", repo, run)):
        return "MESSAGE", f"write the Regent's request, word for word and nothing else, to {(run / 'message.md').as_posix()}"
    if prepared(repo, run) is None:
        return "PREPARE", f"{here} prepare <the documents the Regent named>   (.scope/ is taken by itself)"
    missing = [r for r in ROLES if not (run / f"{r.lower()}.md").is_file()]
    if missing:
        return "DISPATCH", "one fresh subagent each, all in one step, with this prompt and nothing else:\n" + "\n".join(
            f"  {r}: Follow the packet in {(run / f'packet-{r.lower()}.md').resolve().as_posix()} exactly; it is your whole input." for r in missing)
    wrong = {r: got for r in ROLES if (got := plan_problems((run / f"{r.lower()}.md").read_text(encoding="utf-8"), r, repo, run))}
    if wrong:
        return "RETURN", "give each role its lines once, to correct its own file; a second failure stops the run:\n" + "\n".join(
            f"  {r}: {m}" for r, got in wrong.items() for _, m in got)
    m = merged_of(run) if (run / "merged.json").is_file() else {}
    if m.get("of") != digest(run):
        m = merge_run(repo, run, path, (), (), False)
        show(m)
    if not m["reviewed"]:
        return "REVIEW", ("read each CONFLICT above once. Where its versions state one thing in other words, name it: "
                          f"{here} merge --same <field.key> ...   Where none does: {here} merge")
    text = held(path)
    said = answers(repo, m["session"]) if m.get("session") and not m.get("asked") else {}
    if not m.get("asked") and m.get("landed") != len(said):  # once: what the Regent edits afterwards is theirs
        save(path, write(text, m, said, owner))
        m["landed"] = len(said)
        save(run / "merged.json", json.dumps(m, ensure_ascii=False, indent=1) + "\n")
        print(f"written · {path.as_posix()} · {len(m['facts'])} fact(s), {len(said)} answer(s)")
    if m["questions"] and not m.get("asked"):
        store = elicit.Store(repo)
        try:
            if not m.get("session"):
                schema = schema_of(m)
                save(run / "schema.json", json.dumps(schema, ensure_ascii=False, indent=1) + "\n")
                m["session"] = elicit.start(store, schema, SCHEMA)["session_id"]
                save(run / "merged.json", json.dumps(m, ensure_ascii=False, indent=1) + "\n")
            if len(said) < len(m["questions"]):
                return "ASK", (f"{len(m['questions']) - len(said)} of {len(m['questions'])} questions open. Pass ask.questions of this to the "
                               f"pop-up exactly as printed, then run next again:\n  python {(HERE / 'elicit.py').as_posix()} next "
                               f"--session {m['session']} --wave 4")
            elicit.reset(store, m["session"])
        finally:
            store.close()
        m["asked"] = True
        save(run / "merged.json", json.dumps(m, ensure_ascii=False, indent=1) + "\n")
    text = held(path)
    found = findings(text)
    for level, msg in found:
        print(f"{level} · {msg}")
    if any(level == "FAIL" for level, _ in found):
        return "FIX", "name each FAIL to the Regent with what would settle it; never fill one yourself"
    status = STATUS.search(text)
    if status and status.group(2) == "complete":
        return "DONE", f"{path.as_posix()} holds and is complete"
    return "CLOSE", f"show the briefing, ask the Regent whether it is complete, and only on a yes: {here} close --yes"


def cli(argv):
    ap = argparse.ArgumentParser(prog="briefing.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = {}
    for name in ("locate", "scaffold", "plan-check", "merge", "schema", "write", "close", "check", "fields", "next", "prepare"):
        p[name] = sub.add_parser(name)
        for opt in ("--repo", "--file", "--run"):
            p[name].add_argument(opt, default="." if opt == "--repo" else None)
    p["plan-check"].add_argument("path")
    p["plan-check"].add_argument("--role")
    p["merge"].add_argument("--same", nargs="*", default=[])
    p["merge"].add_argument("--join", nargs="*", default=[], metavar="FROM=TO")
    p["write"].add_argument("--from-elicit")
    p["prepare"].add_argument("paths", nargs="*")
    for name in ("write", "next"):
        p[name].add_argument("--owner", default="RGN")
    for name in ("scaffold", "close"):
        p[name].add_argument("--yes", action="store_true")
    a = ap.parse_args(argv)
    repo = wire.repo_root(Path(a.repo).resolve())
    try:
        if a.cmd == "fields":
            print("\n".join(topics()))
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
        if a.cmd == "next":
            state, what = step(repo, path, run, a.owner)
            print(f"NEXT · {state} · {what}")
            return 0
        if a.cmd == "prepare":
            refs, unread = prepare(repo, run, path, a.paths)
            print("\n".join([f"READ · {r}" for r in refs] + [f"UNREADABLE · {r}" for r in unread]))
            print(f"prepared: {len(refs)} source(s), {len(ROLES)} packets in {run.as_posix()}")
            return 0
        if a.cmd == "plan-check":
            text = sys.stdin.read() if a.path == "-" else Path(a.path).read_text(encoding="utf-8")
            bad = plan_problems(text, a.role, repo, run)
            for _, m in bad:
                print(f"RETURN {m}")
            print(f"plan: {len(bad)} finding(s)")
            return 1 if bad else 0
        if a.cmd == "merge":
            if (run / "merged.json").is_file() and merged_of(run).get("session"):
                raise Refused("its questions are already being asked: finish them, or prepare again")
            show(merge_run(repo, run, path, a.same, a.join, True))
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
                          (8, "size", "40 clerks.", "message", "about forty clerks")],
                   [(4, "outcome", "Which step disappears first?", (("Copying", "no order is typed twice"), ("Filing", "no paper is kept")))]),
        "DA": plan("DA", [(8, "size", "60 clerks and 300 orders a month.", "docs/notes.md", "sixty clerks, 300 orders a month")],
                   [], [("Peak load", "How many orders arrive in the busiest hour?", "the sales lead")]),
        "DV": plan("DV", [(1, "problem", "Orders are copied by hand.", "message", cost), (6, "stack", "It runs on .NET.", "docs/notes.md", "we only host .NET")],
                   [(6, "availability", "Does the depot lose its network?", (("Often", "it must work offline"), ("Rarely", "it may assume a network")))]),
        "QA": plan("QA", [], [(4, "outcome", "What proves it?", (("Time", "minutes per order"), ("Errors", "wrong orders")))])}


def next_cases(tmp, refused):
    """The run end to end: each state in turn, on a project with its material, and what only `next` holds."""
    cases = []
    repo = wire.build_fixture(tmp / "n")
    (repo / "docs").mkdir(exist_ok=True)
    note = repo / "docs" / "notes.md"
    note.write_text("We only host .NET.\nSixty clerks,\n300 orders a month.\nThe depot floods in March.\n", encoding="utf-8")
    (repo / "docs" / "scan.pdf").write_bytes(b"\xff\xfe\x00\x81")
    path, run = locate(repo), run_folder(repo, create=True)

    def go():
        with contextlib.redirect_stdout(io.StringIO()) as out:
            state, what = step(repo, path, run, "Ana")
        return state, what, out.getvalue()

    states = [go()[0]]
    save(path, TEMPLATE.read_text(encoding="utf-8"))
    states.append(go()[0])
    cases.append(("no " in refused(prepare, repo, run, path), "prepare: without the Regent's words it stops"))
    save(run / "message.md", "Our clerks lose two hours a day copying orders.\nThere are about forty clerks.\n")
    states.append(go()[0])
    refs, unread = prepare(repo, run, path, ["docs"])
    packet = (run / "packet-da.md").read_text(encoding="utf-8")
    cases.append((refs == ["message", ".scope/brief.txt", "docs/notes.md"] and unread == ["docs/scan.pdf"] and '"role": "DA"' in packet
                  and not re.search(r"\{[A-Z_]+\}", packet) and "8.volume" in packet, f"prepare: one full packet per role; what cannot be read is named {refs} {unread}"))
    states.append(go()[0])
    texts = fixture_plans()
    for role, text in texts.items():
        save(run / f"{role.lower()}.md", text.replace('"outcome"', '"wins"') if role == "QA" else text)
    state, what, _ = go()
    states.append(state)
    cases.append(("QA: questions[0]: 4.wins is no topic" in what, "next: a plan that does not hold goes back with its lines"))
    save(run / "qa.md", texts["QA"])
    state, what, out = go()
    states.append(state)
    cases.append(("UNUSED · docs/notes.md · The depot floods in March." in out, "merge: a sentence no fact quotes is shown"))
    merge_run(repo, run, path, (), (), True)
    state, what, _ = go()
    states.append(state)
    cases.append((states == ["SCAFFOLD", "MESSAGE", "PREPARE", "DISPATCH", "RETURN", "REVIEW", "ASK"] and "EL-0001" in what,
                  f"next: each state in turn, read from the files {states}"))
    m, store = merged_of(run), elicit.Store(repo)
    ids = [q["id"] for q in schema_of(m)["questions"]]
    elicit.record_answer(store, m["session"], ids[0], "Typed [TBD] words")
    store.close()
    _, what, out = go()
    cases.append((f"{len(ids) - 1} of {len(ids)} questions open" in what and "1 answer(s)" in out and "Typed (TBD] words" in held(path),
                  "next: an interview cut short lands its answers and goes on; a typed mark is no mark"))
    store = elicit.Store(repo)
    for i in ids[1:]:
        elicit.record_answer(store, m["session"], i, "nobody knows yet." if i == "B08-size" else "Typed words")
    store.close()
    state, _, _ = go()
    cases.append((state == "CLOSE" and "| Scale: size |" in held(path) and merged_of(run)["asked"], "next: all answered, it closes the session and waits for the yes"))
    save(path, close(held(path), wire.today()))
    before = held(path)
    cases.append((go()[0] == "DONE" and held(path) == before, "next: a complete briefing stays as it is"))
    note.write_text("Eighty clerks now.\n", encoding="utf-8")
    cases.append((go()[0] == "PREPARE" and "changed since" in refused(gather, repo, run), "next: changed material is read again, never merged from old plans"))
    prepare(repo, run, path, ["docs/notes.md"])
    cases.append((not (run / "po.md").exists() and (run / "before" / "po.md").is_file() and go()[0] == "DISPATCH",
                  "prepare: earlier plans move aside"))
    plan = read_plan(texts["DV"])[0]
    for label, x, want in (("a topic in another field", {"field": 6, "key": "size"}, "it is 8.size"),
                           ("an x- topic in another role's field", {"field": 8, "key": "x-peak"}, "for the role that leads"),
                           ("an unlisted topic", {"field": 6, "key": "colour"}, "else x-colour")):
        got = plan_problems("```json\n" + json.dumps(plan | {"questions": [plan["questions"][0] | x]}) + "\n```", "DV")
        cases.append((any(want in msg for _, msg in got), f"plan: {label} is refused {got[:1]}"))
    fact = {"field": 6, "key": "stack", "text": "It runs on .NET.", "ref": "message", "quote": "we only host .NET here"}
    twin = {"facts": [fact, fact | {"key": "x-host", "text": "Hosting is .NET.", "quote": "only host .NET"}], "questions": [], "unknowns": []}
    m = merge({"DV": twin}, TEMPLATE.read_text(encoding="utf-8"))
    cases.append(([f["key"] for f in m["facts"]] == ["stack"] and any("6.x-host: same passage as 6.stack" in n for n in m["notes"]),
                  "merge: an x- fact from a passage already carried is left out, and said"))
    ask = lambda n, k: {"field": n, "key": k, "ask": f"{k}, really?", "options": [{"label": x, "description": x} for x in "ab"]}
    m = merge({"DV": {"facts": [fact], "questions": [ask(6, "stack")], "unknowns": []}, "QA": {"facts": [], "questions": [ask(6, "stack")], "unknowns": []}}, blank := TEMPLATE.read_text(encoding="utf-8"))
    got = [q for q in m["questions"] if q["key"] == "stack"]
    done = write(write(blank, m, {}, "Ana"), m, {"B06-stack": ("Only on .NET 10", "2026-01-02")}, "Ana")
    cases.append((len(got) == 1 and 'only host .NET here") Only on .NET 10 (the Regent, 2026-01-02)' in done
                  and write(done, m, {"B06-stack": ("Only on .NET 10", "2026-01-02")}, "Ana") == done
                  and not any(q["key"] == "stack" for q in merge({"DV": {"facts": [fact], "questions": [ask(6, "stack")], "unknowns": []}}, done)["questions"]),
                  "merge: the leading role asks past a fact, the answer completes its line, and it is not asked again"))
    m = merge({"DV": {"facts": [fact], "questions": [], "unknowns": []}, "QA": {"facts": [], "questions": [ask(6, "stack")], "unknowns": []}}, blank)
    cases.append((not any(q["key"] == "stack" for q in m["questions"]) and any("6.stack: not asked" in n for n in m["notes"]),
                  "merge: another role's question a fact answers is left out, and said"))
    twin["facts"][1]["key"] = "stack"
    more = {"facts": [fact, fact | {"text": "The host is Linux.", "quote": "hosted on linux"}], "questions": [], "unknowns": []}
    one = merge({"DV": more}, TEMPLATE.read_text(encoding="utf-8"))
    two = merge({"DV": more | {"conflicts": ["6.stack"]}}, TEMPLATE.read_text(encoding="utf-8"))
    cases.append((one["facts"][0]["text"] == "It runs on .NET. The host is Linux." and len(one["facts"][0]["sources"]) == 2
                  and any(q["key"] == "stack" and apart(q) for q in two["questions"]),
                  "merge: facts that add up are written together; what a role declares a conflict is asked"))
    got = plan_problems("```json\n" + json.dumps(plan | {"conflicts": ["6.stack"]}) + "\n```", "DV")
    cases.append((any("two or more facts" in msg for _, msg in got), "plan: a conflict needs two facts under its topic"))
    cases.append((len(merge({"DV": twin}, TEMPLATE.read_text(encoding="utf-8"))["facts"]) == 1, "merge: two wordings of one passage are no conflict"))
    return cases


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
        two["facts"].append(dict(two["facts"][1], text="60 clerks.", ref="docs/notes.md", quote="sixty clerks"))
        both = "```json\n" + json.dumps(two) + "\n```"
        two["facts"].append(dict(two["facts"][-1], text="Sixty clerks."))
        alone = merge({"PO": read_plan(both)[0]}, template)
        cases.append((plan_problems(both, "PO", repo, run) == [] and any(q["key"] == "size" and apart(q) for q in alone["questions"])
                      and any("twice from one quote" in m for _, m in plan_problems("```json\n" + json.dumps(two) + "\n```", "PO", repo, run)),
                      "plan: one role may state two sources that disagree; one quote twice is refused"))
        split = json.loads(json.dumps(two))
        split["facts"] = split["facts"][:-1]
        split["facts"][-1]["key"] = "x-clerks"
        old = tag(split["facts"][1]["field"], split["facts"][1]["key"])
        new = tag(split["facts"][-1]["field"], "x-clerks")
        two_names, one = merge({"PO": split}, template), merge({"PO": split}, template, (), [f"{new}={old}"])
        cases.append((not any(apart(q) for q in two_names["questions"]) and any(apart(q) for q in one["questions"])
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
        cases.append(([o["value"] for o in got["8.size"]["options"]] == ["v1", "v2", "both"] and "notes.md" == got["8.size"]["options"][0]["label"]
                      and got["8.size"]["options"][0]["text"].startswith("60"), "merge: facts that disagree become a question, the lead's first"))
        cases.append((got["4.outcome"]["ask"] == "Which step disappears first?" and got["6.availability"]["ask"].startswith("Does the depot"),
                      "merge: a repeated question is asked once, in the lead's words, before the script's own"))
        late = [(n, k) in MUST or apart(q) for q in m["questions"] for n, k in [(q["field"], q["key"])]]
        cases.append((late == sorted(late, reverse=True)
                      and {tag(n, k) for n, k, *_ in KEYS} <= set(got) | {"1.problem"}, "merge: what no plan covers is asked, what every briefing needs first"))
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
        say = {"B08-size": "Your request", "B06-availability": "Often", "B06-retention": "Ten years, " + "then archived " * 60,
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
        cases.append((f"- **size:** 40 clerks. (the Regent, {day})" in done and "[TBD — owner: Ana] What is worse" in done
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
        changed = write(put(first, 6, "stack", "It runs on Java. (source: `docs/old.md`: \"java only\")"), m, {}, "Ana")
        asks = {tag(q["field"], q["key"]): q for q in merge(plans, changed)["questions"]}
        cases.append((asks["6.stack"]["options"][0]["standing"] and asks["6.stack"]["options"][0]["label"] == "The briefing today",
                      "merge: a fact that disagrees with the briefing is a question"))
        cases += next_cases(Path(tmp), refused)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            codes = [cli([*c, "--repo", str(repo)]) for c in (["check"], ["scaffold", "--yes"], ["merge"], ["schema"], ["close"])]
        cases.append((codes == [1, 1, 0, 0, 1],
                      f"cli: check fails while a field is empty; scaffold never overwrites; close waits for a yes {codes}"))
    return wire.check(cases)


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else cli(sys.argv[1:]))
