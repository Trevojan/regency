#!/usr/bin/env python3
"""briefing.py - one Briefing from four role plans: facts with a source, questions asked once, answers only the Regent's.

skills/briefing/SKILL.md. PO, DA, DV and QA read the same material apart and return a plan each; this script joins them,
has the open questions asked by the elicitation engine (library/elicitation.md), writes the project's BRIEFING.md, has a
reader look for answers that cannot both hold, and lets it close. It judges form, never merit. What can be decided
without judgement is decided here, and what it leaves out it says: `next` does every mechanical step that is due and
prints the one thing a person or a role has to do.

A plan is a role's return holding one ```json object:
  {"plan": "briefing", "role": "PO",
   "facts":     [{"field": 6, "key": "deadline", "text": "...", "ref": "message | <path>", "quote": "<verbatim>"}],
   "questions": [{"field": 6, "key": "availability", "ask": "...?", "options": [{"label": "...", "description": "..."}]}],
   "unknowns":  [{"text": "...", "question": "...?", "who": "..."}],
   "conflicts": [{"topic": "8.size", "quotes": ["<quote of one fact>", "<quote of the other>"]}]}
  field 1-10, key a topic of KEYS or OPTIONAL, else x-<slug> in a field the role leads; 2 or 3 options. A quote must
  stand in the file its ref names, and only what `prepare` listed is a source: 'message' is <run>/message.md, the
  Regent's own words. conflicts: facts of this plan that cannot all be true; the key may be left out.

The agreement reader's return is one ```json object, its shape in library/templates/briefing/AGREE.md.

Modes:  next [--owner NAME] · prepare [PATH ...] · merge [--same FIELD.KEY ...] [--join FROM=TO ...] · scaffold --yes
        · close --yes · check · locate · fields · plan-check FILE|- [--role ROLE] · --selftest
        (each takes --repo DIR, --file BRIEFING, --run DIR; the run folder is <virtual>/briefing, kept out of git)
Exit 0 done · 1 refused, or a check that fails · 2 nothing to work on.
Pure standard library, Python 3.14+.
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import elicit  # noqa: E402  (the questions: asked through the engine, answered only by the Regent)
import hook_wire as wire  # noqa: E402

TEMPLATE = ROOT / "library" / "templates" / "briefing" / "BRIEFING.md"
PACKET, AGREE = TEMPLATE.with_name("PACKET.md"), TEMPLATE.with_name("AGREE.md")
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
    (2, "recording", "Who enters each change in the new system?"),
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
BOTH_OPT = {"value": "both", "label": "Both hold", "description": "they do not contradict each other; nothing is dropped"}
KEY = re.compile(r"[a-z][a-z0-9-]{1,23}")
FENCE = re.compile(r"(?ms)^[ \t]*```json[ \t]*\n(.*?)\n[ \t]*```[ \t]*$")
HEAD = re.compile(r"^##\s+(\d{1,2})[.):]?\s+(.*\S)\s*$")
LINE = re.compile(r"^- \*\*([a-z][a-z0-9-]*):\*\* (.*)$")
TBD = re.compile(r"\[TBD(?:\s*(?:—|–|-|:)?\s*owner:\s*([^\]]*\S)\s*)?[^\]]*\]")
STATUS = re.compile(r"(?m)^(\*\*Status:?\*\*:?\s*`)([^`]*)(`)")
DONE_ON = re.compile(r"(?m)(\*\*Completed on:\*\*[ \t]*)[^·\n]*?(?=[ \t]*(?:·|$))")
SOURCE = re.compile(r' ?\(source: `.*?"\)(?= |$)')  # as sourced() writes it; a quote never holds `")`
MARK = re.compile(r"(?i)\(\s*the\s+Regent\b|\[\s*TBD|\(\s*source\s*:|see field 11")  # what only this script writes
DATED = re.compile(r" ?\(the Regent, \d{4}-\d{2}-\d{2}\)")
LAST = re.compile(r"Which of the last (\d+) holds\?")  # how an open dispute names its versions in the line
SOURCED = re.compile(r"\((?:source: `|the Regent, \d{4}-\d{2}-\d{2}\))|\[TBD|see field 11")
TEXT_MAX, QUOTE_MIN, QUOTE_MAX, ASK_MAX, SHOWN_MAX = 600, 8, 400, 200, 240
DISPUTE = "The sources say different things here. Which holds?"
NO = {"not", "no", "never", "nobody", "without", "cannot", "não", "nunca", "sem", "nem", "ninguém", "nenhum", "nenhuma"}
RUN_FORM = 3  # the shape of merged.json: another one is worked out again
LOCK_WAIT = 15  # seconds a step waits for another one of the same run
READS_MAX = 3  # readings for agreement in one run: what the last one still finds goes to field 11


class Refused(ValueError):
    """What was given does not hold; nothing was written."""


def flat(text):
    return " ".join(unicodedata.normalize("NFC", str(text or "")).split())


def low(text):
    return flat(text).lower()


def marked(*values):
    """Whether a text, as it would be written, holds a mark that only this script writes."""
    return any(MARK.search("".join(c for c in flat(v) if unicodedata.category(c) != "Cf")) for v in values)


def rows_of(text):
    """The document's lines, parted at line ends only: a form feed or U+2028 in somebody's prose is a character."""
    return text.removesuffix("\n").split("\n")


def tag(field, key):
    return f"{field}.{key}"


def fingerprint(*texts):
    return hashlib.sha256("\0".join(texts).encode()).hexdigest()[:16]


# ---------- the plans --------------------------------------------------------------------------

def one_json(text, key, value):
    """(object, None) for the one fenced json object whose key holds value, or (None, why)."""
    found = []
    for m in FENCE.finditer(text or ""):
        try:
            data = json.loads(m.group(1))
        except ValueError as e:
            return None, f"a json block does not parse: {e}"
        if isinstance(data, dict) and data.get(key) == value:
            found.append(data)
    return (found[0], None) if len(found) == 1 else (None, f"{len(found)} blocks with \"{key}\": \"{value}\" in the return, one is needed")


def read_plan(text):
    """(plan, None) for the one briefing plan in a role's return, or (None, why)."""
    return one_json(text, "plan", SCHEMA)


def quoted(held, quote):
    """Where a quote stands in a text, both flattened and case aside: (start, end), or None."""
    at = low(held).find(low(quote))
    return (at, at + len(low(quote))) if at >= 0 else None


def shared(a, b):
    """(part of the narrower, part of the wider) two facts' passages share: by where they stand when that is known."""
    if a["ref"] != b["ref"]:
        return 0, 0
    if "at" in a and "at" in b:
        both = min(a["at"][1], b["at"][1]) - max(a["at"][0], b["at"][0])
        sizes = sorted((a["at"][1] - a["at"][0], b["at"][1] - b["at"][0]))
    else:
        x, y = sorted((low(f["quote"]).strip(" .,;:") for f in (a, b)), key=len)
        both, sizes = len(x) if x in y else 0, (len(x), len(y))
    return max(both, 0) / max(sizes[0], 1), max(both, 0) / max(sizes[1], 1)


def numbers(text):
    return set(re.findall(r"\d+(?:[.,]\d+)*", text))


def units(text):
    """{what is counted: its figures}: '600 parts' and '900 parts' dispute one thing, '600 parts' and '900 rows' do not."""
    out = {}
    for n, unit in re.findall(r"(\d+(?:[.,]\d+)*)\s+([^\W\d_]{2,})", text.lower()):
        out.setdefault(unit.rstrip("s"), set()).add(n)
    return out


def clash(a, b):
    x, y = units(a), units(b)
    return any(not x[u] & y[u] for u in x.keys() & y.keys())


def alike(a, b):
    """Whether two wordings may state one thing: both or neither deny, and at most one word in four of the narrower one is
    its own, no name among them. In doubt they are two: a line said twice costs less than a line lost."""
    x, y = sorted(({w[:5].lower(): w for w in re.findall(r"[^\W\d_]{3,}", flat(t)) if low(w) not in ("the", "and", "for", "que", "com", "uma")} for t in (a, b)), key=len)
    no = [bool(NO & set(re.findall(r"\w+", low(t)))) for t in (a, b)]
    own = x.keys() - y.keys()
    return no[0] == no[1] and 4 * len(own) <= len(x) and not any(x[w][0].isupper() for w in own)


def material(ref, repo, run):
    """The text a ref names, or None: 'message', or a file inside the repository."""
    if ref == "message":
        p = Path(run) / "message.md"
    else:
        p = Path(repo, str(ref))
        if wire.rel_posix(p, repo) is None:
            return None
    try:
        return p.read_text(encoding="utf-8") if p.is_file() else None
    except (OSError, UnicodeDecodeError):
        return None


def listed(run):
    """What the last `prepare` gave the roles to read; {} before it."""
    p = Path(run) / "material.json"
    got = loaded(p) or {}
    return got if isinstance(got.get("refs"), dict) and isinstance(got.get("named"), list) else {}


def returned(p):
    """A role's return as text, or None when the file is not UTF-8."""
    try:
        return p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None


def plan_problems(text, role=None, repo=None, run=None):
    """[(field, message)] for one role's plan. With repo and run, each quote is looked up where its ref says it stands."""
    plan, why = read_plan(text) if text is not None else (None, "the file is not UTF-8 text")
    if plan is None:
        return [("plan", why)]
    out = []
    allowed = listed(run).get("refs") if run else None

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
            opts = r.get("options")
            if marked(*[v for k, v in r.items() if k not in ("quote", "options")],
                      *[v for o in (opts if isinstance(opts, list) else []) if isinstance(o, dict) for v in o.values()]):
                bad(where, "holds a mark only the script writes (a source, a TBD, the Regent's date)")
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
        if (f["field"], f["key"], low(f["text"])) in seen:
            bad(where, f"{tag(f['field'], f['key'])} states one thing twice")
        seen.add((f["field"], f["key"], low(f["text"])))
        if not QUOTE_MIN <= len(quote) <= QUOTE_MAX:
            bad(where, f"a quote is {QUOTE_MIN}-{QUOTE_MAX} characters of the source, word for word")
        elif '")' in quote:
            bad(where, "the quote holds a quotation mark and a bracket together: take a shorter passage")
        elif allowed is not None and f["ref"] not in allowed:
            bad(where, f"'{f['ref']}' is no source: take one of " + ", ".join(allowed))
        elif repo is not None:
            held = material(f["ref"], repo, run)
            if held is None:
                bad(where, f"no source '{f['ref']}': 'message', or a text file of the repository")
            elif quoted(held, quote) is None:
                bad(where, f"the quote is not in '{f['ref']}'")
    facts = [f for f in plan["facts"] if isinstance(f, dict)] if isinstance(plan.get("facts"), list) else []
    against = plan.get("conflicts", [])
    for i, c in enumerate(against if isinstance(against, list) else [None]):
        sound = (isinstance(c, dict) and set(c) == {"topic", "quotes"} and isinstance(c["quotes"], list)
                 and all(isinstance(x, str) for x in c["quotes"]) and len({low(x) for x in c["quotes"]}) > 1)
        if not sound or not {low(x) for x in c["quotes"]} <= {low(f.get("quote")) for f in facts
                                                              if tag(f.get("field"), f.get("key")) == c["topic"]}:
            bad(f"conflicts[{i}]", "is one topic and the quotes of two or more facts this plan states under it")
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
        elif len({elicit.label_key(flat(o["label"])) for o in opts} | {low(TBD_OPT["label"]), low(PROOF_OPT["label"])}) != len(opts) + 2:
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


def run_folder(repo, given=None, create=False, path=None):
    """Where a run keeps its files: one folder per briefing, unless one is named."""
    v = wire.virtual_dir(repo)
    if not given and v is None:
        raise Refused("no .shortcuts/.virtual here: name the run folder with --run")
    other = path is not None and path.resolve() != locate(repo).resolve()
    d = Path(given) if given else v / ("briefing-" + fingerprint(wire.rel_posix(path, repo) or "")[:6] if other else "briefing")
    ours = d / ".gitignore"
    if d.is_dir() and any(d.iterdir()) and not (ours.is_file() and ours.read_text(encoding="utf-8", errors="replace") == "*\n"):
        raise Refused(f"{d.as_posix()} holds files that are not a run's: name an empty folder with --run")
    if create and not ours.is_file():
        d.mkdir(parents=True, exist_ok=True)
        ours.write_text("*\n", encoding="utf-8", newline="\n")
    return d


def sections(text):
    """{field number: (title, first body line, end)} over the lines, read by number whatever the title says."""
    lines, out, now = rows_of(text), {}, None
    fenced = False
    for i, line in enumerate(lines + ["## end"]):
        fenced ^= re.match(r"\s*(```[^`]*|~~~.*)$", line) is not None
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


def slot_at(lines, a, b):
    """The template's open slot between two lines: a '>' alone, and no part of a quotation somebody wrote."""
    for i in range(a, b):
        near = [lines[j] for j in (i - 1, i + 1) if a <= j < b]
        if lines[i].strip() == ">" and not any(x.lstrip().startswith(">") for x in near):
            return i
    return None


def entries(lines, a, b):
    """{key: (its text, first line, line after the last)}: an entry runs on until a blank line, a heading or a list item."""
    out, i = {}, a
    while i < b:
        m, j = LINE.match(lines[i]), i + 1
        if m:
            while j < b and lines[j].strip() and not re.match(r"\s*([-*+>|#]|\d+\.)(\s|$)", lines[j]):
                j += 1
            out.setdefault(m.group(1), (flat(" ".join([m.group(2), *lines[i + 1:j]])), i, j))
        i = j
    return out


def words(lines, a, b):
    """What somebody wrote in a field by hand: no entry of this script, no guidance, no slot."""
    mine = {i for _, x, y in entries(lines, a, b).values() for i in range(x, y)} | {slot_at(lines, a, b)}
    return [lines[i] for i in range(a, b) if i not in mine and lines[i].strip()
            and not re.fullmatch(r"\s*(\*[^*].*\*|<!--.*-->)\s*", lines[i])]


def empty(field, lines, a, b):
    """Whether a field holds no answer: neither an entry nor a word of somebody's."""
    said = words(lines, a, b)
    if field == 11 and said and all(x.lstrip().startswith("|") for x in said):
        said = [x for x in said[1:] if any(cells(x)) and not re.fullmatch(r"[\s|:-]+", x)]
    return not said and not entries(lines, a, b)


def log_rows(text):
    """The interview log's rows as [date, field, question, answer], blank ones out."""
    m = re.search(r"(?m)^#+ +Interview log\b.*$", text)
    out = [cells(x) for x in rows_of(text[m.end():]) if x.lstrip().startswith("|")] if m else []
    return [r for r in out if len(r) == 4 and re.match(r"\d{4}-\d{2}-\d{2}", r[0])]


def body_of(value):
    """(what an entry states, what is left open in it: the TBD and its question, or the pointer to field 11)."""
    value = flat(value)
    plain = SOURCE.sub(lambda m: "\0" * len(m.group(0)), value)
    m = TBD.search(plain) or re.search(r"open, see field 11$", plain)
    return (value[:m.start()].strip(), value[m.start():]) if m else (value, "")


def segs(value):
    """What an entry states, piece by piece: [{text, sources, raw, kind}], kind fact (it has a source), regent (dated words)
    or hand (somebody wrote it there); sure marks a fact the Regent confirmed."""
    said, out, at = body_of(value)[0], [], 0
    for m in re.finditer(f"{SOURCE.pattern}|{DATED.pattern}", said):
        text, mark = said[at:m.start()].strip(), m.group(0).strip()
        regent = mark.startswith("(the Regent")
        if text:
            out.append({"text": text, "sources": sources_in(mark), "raw": f"{text} {mark}", "kind": "regent" if regent else "fact", "sure": regent})
        elif out:
            out[-1] |= {"raw": f"{out[-1]['raw']} {mark}", "sure": out[-1]["sure"] or regent}
        at = m.end()
    if said[at:].strip():
        out.append({"text": said[at:].strip(), "sources": [], "raw": said[at:].strip(), "kind": "hand", "sure": False})
    return out


def in_dispute(value):
    """How many of an entry's last pieces are the versions of a dispute left open."""
    m = LAST.search(body_of(value)[1])
    return int(m.group(1)) if m and 1 < int(m.group(1)) <= len(segs(value)) else 0


def sources_in(text):
    """Every `ref`: "quote" an entry or a log row names, as sourced() and named_in() write them."""
    return [{"ref": a, "quote": b} for a, b in re.findall(r'`([^`]+)`: "(.*?)"(?=; `|\)|$)', text or "")]


def named_in(sources):
    return "; ".join(f"`{s['ref']}`: \"{s['quote']}\"" for s in sources)


def with_words(value, new, quote=""):
    """An entry with the Regent's new dated words before what is still open. The sentences of the Regent's earlier words
    that quote stands in are what the new ones replace; everything else stays."""
    out = []
    for p in segs(value):
        if quote and p["kind"] == "regent":
            at, left, pos = quoted(p["text"], quote), [], 0
            for one in re.split(r"(?<=[.!?])\s+", p["text"]):
                start = p["text"].find(one, pos)
                pos = start + len(one)
                if not (low(one) in low(quote) or at and at[0] < pos and start < at[1]):
                    left.append(one)
            if not left:
                continue
            p = p | {"raw": f"{' '.join(left)} {DATED.search(p['raw']).group(0).strip()}"}
        out.append(p["raw"])
    k = min(in_dispute(value), len(out))
    out[len(out) - k:len(out) - k] = [new]
    return " ".join([*out, body_of(value)[1]]).strip()


def bare(value):
    """An entry's text without its sources: a quotation is no statement of the briefing's, nor a mark in it."""
    return flat(SOURCE.sub("", value))


def is_open(value):
    return bool(TBD.search(bare(value))) or bare(value).endswith("open, see field 11")


def standing(text):
    """What the document already says: ({field.key: its text}, the fields somebody wrote by hand, {field.key: the
    newest logged answer})."""
    lines, secs = sections(text)
    keyed, prose = {}, set()
    for n, (_, a, b) in secs.items():
        mine = entries(lines, a, b)
        keyed.update({tag(n, k): v[0] for k, v in mine.items()})
        if not set(mine) - {"prose"} and words(lines, a, b):
            prose.add(n)
    return keyed, prose, {r[1]: r[3] for r in log_rows(text)}


def statements(text):
    """{field.key: what it says} of everything that is settled, a field's handwritten part as field.prose."""
    lines, secs = sections(text)
    out = {}
    for n, (_, a, b) in sorted(secs.items()):
        if n < 11:
            for k, (v, _, _) in entries(lines, a, b).items():
                here = segs(v)  # an open question is no statement, and neither are its versions
                said = bare(told(here[:len(here) - in_dispute(v)]))
                if said:
                    out[tag(n, k)] = said
            if words(lines, a, b):
                out[tag(n, "prose")] = flat(" ".join([*words(lines, a, b), out.get(tag(n, "prose"), "")]))
    return out


def findings(text):
    """[(level, message)] for a briefing, its fields read by number."""
    lines, secs = sections(text)
    out, opened = [], 0
    for n, title in FIELDS.items():
        if n not in secs:
            out.append(("FAIL", f"field {n} ({title}) has no '## {n}.' section"))
            continue
        _, a, b = secs[n]
        mine = entries(lines, a, b)
        if empty(n, lines, a, b):
            out.append(("WARN", "field 11 (Unknowns) names nothing") if n == 11 else ("FAIL", f"field {n} ({title}) is empty"))
        out += [("FAIL", f"{tag(n, k)} states no source and no answer date") for k, v in mine.items() if not SOURCED.search(v[0])]
        if set(mine) - {"prose"}:
            out += [("WARN", f"{tag(n, k)} was never answered") for m, k, *_ in KEYS if m == n and k not in mine]
        for x in [v[0] for v in mine.values()] + words(lines, a, b):
            for t in TBD.finditer(bare(x)):
                opened += 1
                if not (t.group(1) or "").strip("<> "):
                    out.append(("FAIL", f"field {n} ({title}) holds a TBD with no owner"))
    if opened:
        out.append(("WARN", f"{opened} open TBD(s)"))
    status = STATUS.search(text)
    if status is None:
        out.append(("WARN", "no '**Status:** `...`' line: closing it writes one"))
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
                   conflicts=[dict(c, topic=renamed(c["topic"])) for c in p.get("conflicts", [])]) for r, p in plans.items()}
    return out, [f"{a}: read as {tag(*b)} (--join)" for a, b in names.items()]


def sourced(text, sources):
    return text + f" (source: {named_in(sources)})"


def told(versions):
    """Versions that add up, as one entry's text, each with its own sources."""
    return " ".join(v.get("raw") or sourced(ended(v["text"]), v["sources"]) for v in versions)


def read_together(got, t, same, report):
    """The distinct versions among one topic's facts. A fact is left out only when another role read the same passage
    wider in much the same words and it brings no figure of its own; one role's two facts always stay two."""
    out = []
    # the widest passage first, then the leading role's
    for f in sorted(got, key=lambda f: (-len(flat(f["quote"])), rank(f["field"], f["role"]), low(f["text"]))):
        src = {"ref": f["ref"], "quote": flat(f["quote"]), "seen": f.get("seen", False)}
        twin = next((v for v in out if low(v["text"]) == low(f["text"])), None)
        wide = twin or next((v for v in out if f["role"] not in v["roles"] and shared(v["first"], f)[0] >= 0.7
                             and numbers(f["text"]) <= numbers(v["text"]) and alike(f["text"], v["text"])), None)
        if wide is None and t in same and out:
            twin = wide = out[0]
        if wide is None:
            out.append({"text": flat(f["text"]), "sources": [src], "roles": {f["role"]}, "first": f, "quotes": {low(f["quote"])}})
            continue
        wide["roles"].add(f["role"])
        wide["quotes"].add(low(f["quote"]))
        if twin and not any(shared(s, src)[0] == 1 for s in wide["sources"]):
            wide["sources"].append(src)
        if low(wide["text"]) != low(f["text"]):
            report.append(f"{t} · {f['role']} · {flat(f['text'])}")
    return out


def disputed(versions, quotes):
    """The versions that dispute each other: a role named them so, or they give one unit two figures."""
    return [v for v in versions if any(v["quotes"] & q and any(o is not v and o["quotes"] & (q - v["quotes"]) for o in versions) for q in quotes)
            or any(o is not v and clash(v["text"], o["text"]) for o in versions)]


def known(v, now, weighed, texts):
    """Whether the briefing already has a version: "words" when a line says so; "passage" when an earlier run read the same
    unchanged words of the source for it, or the Regent weighed them (weighed: the topic's log); else None."""
    words_of = lambda t: {x.rstrip(".") for x in [low(t), *re.split(r"(?<=[.!?])\s+", low(t))]}
    pieces = segs(now)
    if any(low(v["text"]).rstrip(".") in words_of(p["text"]) for p in pieces):
        return "words"

    def over(new, old):
        text = texts.get(new["ref"], "")
        x, y = quoted(text, new["quote"]), quoted(text, old["quote"])
        return new["seen"] and new["ref"] == old["ref"] and x and y and 2 * (min(x[1], y[1]) - max(x[0], y[0])) >= min(x[1] - x[0], y[1] - y[0])
    for new in v["sources"]:
        if any(over(new, old) for old in sources_in(weighed)) or any(
                over(new, old) and alike(v["text"], p["text"]) and not clash(v["text"], p["text"]) for p in pieces for old in p["sources"]):
            return "passage"
    return None


def merge(plans, text, same=(), join=(), texts=None):
    """The four plans and the briefing as it stands, as one: {facts, questions, unknowns, notes, left}."""
    keyed, prose, logged = standing(text)
    weighed = {}
    for x in log_rows(text):
        weighed[x[1]] = weighed.get(x[1], "") + " " + x[3]
    plans, notes = joined(plans, join, keyed)
    by, facts, questions, left = {}, [], [], []
    for role, plan in plans.items():
        for f in plan["facts"]:
            by.setdefault((f["field"], f["key"]), []).append(dict(f, role=role))
    for k in sorted(k for k in by if k not in LISTED):  # an x- fact another role read from the very same passage
        for f in list(by[k]):
            home = next((o for o in sorted(by, key=lambda o: (o not in LISTED, o)) if o != k and (o in LISTED or o < k) and any(
                g["role"] != f["role"] and shared(f, g)[1] >= 0.9 and numbers(f["text"]) <= numbers(g["text"]) and alike(f["text"], g["text"]) for g in by[o])), None)
            if home:
                by[k].remove(f)
                left.append(f"{tag(*k)} · {f['role']} · {flat(f['text'])} (same passage as {tag(*home)})")
    by = {k: v for k, v in by.items() if v}
    unused = set(same) - {tag(*k) for k in by}
    if unused:
        raise Refused("--same names no fact of these plans: " + ", ".join(sorted(unused)))
    for (n, key), got in sorted(by.items()):
        t = tag(n, key)
        versions = read_together(got, t, same, left)
        if t in same and len(got) > 1:
            notes.append(f"{t}: {len(got)} wordings read as one fact (--same)")
        quotes = [{low(x) for x in c["quotes"]} for p in plans.values() for c in p.get("conflicts", []) if c["topic"] == t]
        now, old, olds, stands = keyed.get(t), [], [], None
        if now is not None:
            if t in same:
                notes.append(f"{t}: read as what the briefing already says (--same): " + " ".join(v["text"] for v in versions))
                continue
            has_it = {id(v): known(v, now, weighed.get(t, ""), texts or {}) for v in versions}
            left += [f"{t} · {'+'.join(sorted(v['roles']))} · {v['text']} (the briefing has read this passage)"
                     for v in versions if has_it[id(v)] == "passage"]
            versions = [v for v in versions if not has_it[id(v)]]
            if not versions:
                continue
            old, k, opened = segs(now), in_dispute(now), is_open(now)
            decided = [] if opened else [p for p in old if p["kind"] != "fact" or p["sure"]]  # the Regent's words, or somebody's
        against = [v for v in versions if v in disputed(versions, quotes) or old and (decided or any(clash(p["text"], v["text"]) for p in old))]
        calm = [v for v in versions if v not in against]
        if old:
            olds = [p for i, p in enumerate(old) if i >= len(old) - k or against and (p in decided or any(clash(p["text"], v["text"]) for v in against))]
        rest = told([*[p for p in old if p not in olds], *calm])
        if against and olds and not opened:
            stands = f"{now} {told(calm)}".strip()
        if against or olds:
            questions.append(conflict(n, key, against if stands else [*olds, *against], notes, now=stands, keep=rest, past=olds if stands else []))
        elif now is not None and opened:
            new, was = " ".join(ended(v["text"]) for v in calm), was_asked(now) or topic_ask(n, key)
            questions.append({"id": f"B{n:02d}-{key}", "kind": "version", "field": n, "key": key, "base": rest, "whole": rest, "new": told(calm),
                              "read": named_in([x for v in calm for x in v["sources"]]), "reask": was,
                              "ask": f"This was left open: {was} The sources now say: {new} Does that answer it?",
                              "options": [{"value": "v1", "label": "That answers it", "description": new, "line": rest, "dated": True}]})
        if calm:
            facts.append({"field": n, "key": key, "text": " ".join(ended(v["text"]) for v in calm), "line": told(calm)})
    for t, now in sorted(keyed.items()):  # a line somebody wrote by hand has no source: the Regent's yes gives it one
        n, _, key = t.partition(".")
        if int(n) < 11 and key != "prose" and not SOURCED.search(now) and t not in {tag(q["field"], q["key"]) for q in questions}:
            questions.append({"id": f"B{int(n):02d}-{key}", "kind": "version", "field": int(n), "key": key, "base": "", "whole": now, "read": "",
                              "reask": topic_ask(int(n), key), "new": "",
                              "ask": f"The briefing says this with no source: \"{now}\" Does it hold?",
                              "options": [{"value": "v1", "label": "It holds", "description": now, "line": now, "dated": True},
                                          {"value": "no", "label": "It does not hold", "description": "the line is taken out, and its question stays open"}]})
    apart_on = {tag(q["field"], q["key"]) for q in questions}
    has = {tag(f["field"], f["key"]) for f in facts} | {t for t, v in keyed.items() if not is_open(v)}
    asked, done = {}, set(apart_on)
    for role, plan in plans.items():
        for q in plan["questions"]:
            asked.setdefault((q["field"], q["key"]), []).append((rank(q["field"], role), role, q))
    for (n, key), got in sorted(asked.items()):
        t, got = tag(n, key), sorted(got, key=lambda x: x[0])
        why = ("the sources dispute it, and that is asked" if t in apart_on else
               "the Regent already answered it" if t in has and (t in logged or any(p["sure"] for p in segs(keyed.get(t, "")))) else
               "a fact answers it, and the role that leads the field does not ask" if t in has and got[0][0][0] else "")
        for i, (_, role, q) in enumerate(got):
            if not why and not i:
                questions.append({"id": f"B{n:02d}-{key}", "kind": "topic", "field": n, "key": key, "ask": flat(q["ask"]), "options": [
                    {"value": f"o{j}", "label": flat(o["label"]), "description": flat(o["description"])} for j, o in enumerate(q["options"], 1)]})
                done.add(t)
            elif why or low(q["ask"]) != low(got[0][2]["ask"]):
                notes.append(f"{t}: {role}'s question is not asked ({why or 'one question per topic'}): {flat(q['ask'])}")
    for n, key, ask, opts in KEYS:
        t = tag(n, key)
        if n in prose and t not in done and t not in has:
            notes.append(f"{t}: not asked, since field {n} is written by hand: {ask}")
        elif t not in done and t not in has and not bare(keyed.get(t, "")).endswith("open, see field 11"):
            questions.append(open_again(n, key, keyed.get(t), notes) or {"id": f"B{n:02d}-{key}", "kind": "topic", "field": n, "key": key,
                             "reask": was_asked(keyed.get(t)) or ask, "ask": noted(keyed.get(t)) + (was_asked(keyed.get(t)) or ask), "options": [{"value": f"o{i}", "label": a, "description": b} for i, (a, b) in enumerate(opts, 1)]})
            done.add(t)
    for t, v in sorted(keyed.items()):  # any other line still marked open
        n, _, key = t.partition(".")
        if TBD.search(bare(v)) and t not in done and t not in has and int(n) < 11 and was_asked(v):
            questions.append(open_again(int(n), key, v, notes)
                             or {"id": f"B{int(n):02d}-{key}", "kind": "topic", "field": int(n), "key": key, "reask": was_asked(v), "ask": noted(v) + was_asked(v), "options": []})
    lines, secs = sections(text)
    for n in sorted(set(secs) - {11}):
        notes += [f"field {n}: a TBD somebody wrote is not asked: {flat(x)}" for x in words(lines, *secs[n][1:]) if TBD.search(x)]
    order = {(n, k): i for i, (n, k, *_) in enumerate(KEYS)}
    # what every briefing needs and what the sources dispute come first: the Regent may stop at any wave
    questions.sort(key=lambda q: ((q["field"], q["key"]) not in MUST and q["kind"] == "topic", q["field"],
                                  order.get((q["field"], q["key"]), 99), q["key"]))
    unknowns = {}
    for plan in plans.values():
        for u in plan["unknowns"]:
            u = {k: flat(v) for k, v in u.items()}
            first = unknowns.setdefault(low(u["question"]), u)
            if first != u:
                notes.append(f"field 11: the same unknown in other words is not written: {u['text']} · {u['who']}")
    return {"facts": facts, "questions": questions, "unknowns": list(unknowns.values()), "notes": notes, "left": left}


def was_asked(value):
    """The question an open entry was left with."""
    return re.sub(r"^\[TBD[^\]]*\]|^open, see field 11$", "", bare(body_of(value)[1])).strip()


def noted(value):
    """What somebody wrote beside an open question, shown when it is asked."""
    said = " ".join(p["text"] for p in segs(value) if p["kind"] == "hand")
    return f"The briefing notes: \"{said}\" " if said else ""


def topic_ask(n, key):
    return next((ask for m, k, ask, *_ in KEYS + OPTIONAL if (m, k) == (n, key)), key.replace("-", " "))


def ended(text):
    return text if text[-1] in ".!?" else text + "."


def open_again(n, key, value, notes):
    """The question of a dispute the Regent left open, with its versions as they stand in the line; None for any other."""
    here, k = segs(value), in_dispute(value)
    return conflict(n, key, here[-k:], notes, keep=told(here[:-k])) if k else None


def label_of(ref, taken):
    """How a version is called: by where it stands, since the Regent knows the sources and not a letter."""
    name = "An earlier line" if ref is None else "Your request" if ref == "message" else Path(ref).name[:40]
    out, n = name, 2
    while out in taken:
        out, n = f"{name} ({n})", n + 1
    return out


def conflict(n, key, versions, notes, now=None, keep="", past=()):
    """The question of a topic whose versions cannot all stand. Each option carries the entry it leaves behind: base stays
    under any answer, and whole, for an answer that settles nothing, ends with every version (past: those of the line now)."""
    opts = [{"value": "v0", "label": "The briefing today", "description": bare(now), "line": now, "dated": any(p["kind"] == "hand" for p in past)}] if now else []
    room = 3 - len(opts)
    for i, v in enumerate(versions[:room], 1):
        name = v["sources"][0]["ref"] if v["sources"] else None
        opts.append({"value": f"v{i}", "label": label_of(name, {o["label"] for o in opts}), "description": v["text"],
                     "line": f"{keep} {v['text']}".strip(), "dated": True})
    whole = " ".join(x for x in (keep, told([*past, *versions])) if x)
    opts.append(BOTH_OPT | {"label": "Both hold" if len(opts) == 2 else "All of them hold", "dated": False, "line": whole})
    notes += [f"{tag(n, key)}: no room in the pop-up for this version: {v['text']}" for v in versions[room:]]
    return {"id": f"B{n:02d}-{key}", "kind": "version", "field": n, "key": key, "base": keep, "whole": whole, "new": told(versions),
            "read": named_in([s for v in [*past, *versions] for s in v["sources"]]), "was_said": " ".join(p["text"] for p in past if p["kind"] != "fact"),
            "reask": f"The sources say different things here. Which of the last {len(past) + len(versions)} holds? ({topic_ask(n, key)})",
            "ask": f"{DISPUTE} ({topic_ask(n, key)})", "options": opts}


def schema_of(questions):
    """The elicitation schema of these questions. It carries them whole: their answers land even when the run is gone."""
    qs, heads = [], set()
    for i, q in enumerate(questions):
        opts = [{k: o[k] for k in ("value", "label", "description")} for o in q["options"]]
        for way in (TBD_OPT, PROOF_OPT):
            if len(opts) < elicit.OPTIONS_MAX:
                opts.append(way)
        head, n = (f"{q['field']} {q['key']}" if q["kind"] != "pair" else f"agree {i + 1}")[:elicit.HEADER_MAX].rstrip("- "), 2
        while head in heads:
            head, n = f"{head[:elicit.HEADER_MAX - len(str(n)) - 1]}~{n}", n + 1
        heads.add(head)
        qs.append({"id": q["id"], "slot": q["id"].lower().replace("-", "_"), "header": head, "order": i,
                   "prompt": q["ask"].replace("{", "(").replace("}", ")"), "options": opts, "other": True})
    schema = {"schema": SCHEMA, "version": 1, "about": json.dumps({"briefing": questions}, ensure_ascii=False, sort_keys=True), "questions": qs}
    bad = elicit.problems(schema)
    if bad:
        raise Refused("the generated schema does not hold: " + " · ".join(bad[:4]))
    return schema


# ---------- write ------------------------------------------------------------------------------

def put(text, field, key, line):
    """The document with this key's entry in its field: in its own place when it has one, else in the slot, else last."""
    lines, secs = sections(text)
    if field not in secs:
        raise Refused(f"the briefing has no '## {field}.' section")
    _, a, b = secs[field]
    new, own, slot = f"- **{key}:** {line}", entries(lines, a, b).get(key), slot_at(lines, a, b)
    if own:
        lines[own[1]:own[2]] = [new]
    elif slot is not None:
        lines[slot] = new
    else:
        last = max((i for i in range(a, b) if lines[i].strip()), default=a - 1)
        gap = [] if any(y == last + 1 for _, _, y in entries(lines, a, b).values()) else [""]
        lines[last + 1:last + 1] = gap + [new]
    return "\n".join(lines) + "\n"


def put_row(text, start, new, header):
    """A row at the end of the first table between line start and the next heading, in the place of a blank row when
    there is one; with no table there, a new one at that part's end."""
    lines = rows_of(text)
    end = next((i for i in range(start, len(lines)) if re.match(r"#{1,6} |---\s*$", lines[i])), len(lines))
    i = next((i for i in range(start, end) if lines[i].lstrip().startswith("|")), None)
    if i is None:
        last = max((i for i in range(start, end) if lines[i].strip()), default=start - 1)
        lines[last + 1:last + 1] = ["", *header, new]
        return "\n".join(lines) + "\n"
    while i < end and lines[i].lstrip().startswith("|"):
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
    if any(low(u["question"]) == low(c[1]) for x in lines[secs[11][1]:secs[11][2]] if len(c := cells(x)) > 1):
        return text
    return put_row(text, secs[11][1], row(u["text"], u["question"], u["who"]),
                   ["| Unknown | Closed question it must answer | Who could answer it |", "|---|---|---|"])


def drop_unknown(text, name):
    """The document without the field 11 row this script wrote under that name: its question is answered."""
    lines, secs = sections(text)
    a, b = secs[11][1:] if 11 in secs else (0, 0)
    return "\n".join(x for i, x in enumerate(lines) if not (a <= i < b and x.lstrip().startswith("|") and cells(x)[:1] == [name])) + "\n"


def unknown_name(q):
    return "Whether {} and {} agree".format(*q["pair"]) if q["kind"] == "pair" else f"{FIELDS[q['field']]}: {q['key'].replace('-', ' ')}"


def put_log(text, day, t, ask, said):
    if next((r[3] for r in reversed(log_rows(text)) if r[1] == t), None) == flat(said):
        return text
    if not re.search(r"(?m)^#+ +Interview log\b", text):
        text = text.rstrip("\n") + "\n\n## Interview log\n"
    at = next(i for i, x in enumerate(rows_of(text)) if re.match(r"#+ +Interview log\b", x))
    return put_row(text, at + 1, row(day, t, ask, said), ["| Date | Field | Question asked | Answer |", "|---|---|---|---|"])


def reopened(text):
    """The document as being worked on: its status in interview, and no completion date."""
    known_as = STATUS.search(text)
    if known_as and known_as.group(2) in ("empty", "complete"):
        text = STATUS.sub(r"\1in interview\3", text, count=1)
        text = DONE_ON.sub(r"\g<1>(open)", text, count=1)
    return text


def land_facts(text, m):
    """The document with the merged facts and unknowns in it."""
    keyed, _, _ = standing(text)
    for f in m["facts"]:
        now = keyed.get(tag(f["field"], f["key"]), "")
        if f["line"] not in now:  # after the facts there, before an answer; ahead of a dispute, whose versions stay last
            here = segs(now)
            at = 0 if in_dispute(now) else max((i for i, p in enumerate(here, 1) if p["kind"] == "fact"), default=0)
            text = put(text, f["field"], f["key"], " ".join([*(p["raw"] for p in here[:at]), f["line"], *(p["raw"] for p in here[at:]), body_of(now)[1]]).strip())
    for u in m["unknowns"]:
        text = put_unknown(text, u)
    return reopened(text)


def typed_as(value):
    """The Regent's typed words as they are written: a mark of this script's in them is spelled another way."""
    return re.sub(r"(?i)\[(TBD[^\]]*)\]?", r"(\1)", re.sub(r"(?i)\((source:|the Regent\b)", r"[\1", flat(value)))


def land(text, q, value, day, owner):
    """The document with one of the Regent's answers in it, and its row in the log. Landing one twice changes nothing."""
    doc, o = text, next((o for o in q["options"] if o["value"] == value), None)
    said = lambda t: standing(text)[0].get(t, "")
    way = {"tbd": TBD_OPT["label"], "proof": PROOF_OPT["label"]}.get(value)
    spoken = way or (f"{o['label']}: {o['description']}" if o else typed_as(value))
    dated = f"(the Regent, {day})"
    if q["kind"] == "pair":
        where = lambda x: (int(x.split(".")[0]), x.split(".", 1)[1])
        t, sides = pair_of(*q["pair"]), list(dict.fromkeys(q["pair"]))
        text = drop_unknown(text, unknown_name(q))
        if way:
            text = put_unknown(text, {"text": unknown_name(q), "question": q["ask"], "who": owner})
        elif o and value != "both":
            text = put(text, *where(o["topic"]), with_words(said(o["topic"]), f"{o['description']} {dated}", o["quote"]))
        elif not o:
            for x in sides:
                text = put(text, *where(x), with_words(said(x), f"{spoken} {dated}"))
    else:
        t = tag(q["field"], q["key"])
        now = said(t)
        edited = "was" in q and now != q["was"]  # somebody wrote in the line while its question waited: that stays, in front
        base = told(segs(now)) if edited else q["base"] if "base" in q else told(segs(now))
        whole = f"{base} {q.get('new', '')}".strip() if edited else q.get("whole", base)
        if value != "proof":
            text = drop_unknown(text, unknown_name(q))
        if value in ("tbd", "no"):
            line = f"{'' if value == 'no' and not edited else whole} [TBD — owner: {owner if owner != 'RGN' else q.get('who') or owner}] {q.get('reask') or q['ask']}"
        elif value == "proof":
            line = f"{whole} open, see field 11"
            text = put_unknown(text, {"text": unknown_name(q), "question": q["ask"], "who": owner})
        elif o and value == "both":
            line = whole
        elif edited and value == "v0":
            line = now
        elif o and "line" in o and not edited:
            line = o["line"] + (f" {dated}" if o["dated"] else "")
        else:
            line = f"{base} {o['description'] if o and 'line' in o else spoken} {dated}"
        if q.get("read") and not way and value != "both":  # what was weighed is not asked again in a later run
            spoken += f" (weighed: {q['read']})"
        if q.get("was_said") and not way and value not in ("both", "v0"):
            spoken += f" (it said: {q['was_said']})"
        text = put(text, q["field"], q["key"], line.strip())
    last = next((r for r in reversed(log_rows(doc)) if r[1] == t), None)
    if last == [day, t, flat(q["ask"]), flat(spoken)] and (q["kind"] == "pair" or (now := standing(doc)[0].get(t)) and not is_open(now)):
        return doc  # it is in there already, and what somebody changed since stays
    return reopened(put_log(text, day, t, q["ask"], spoken))


def restored(text, changes):
    """The document with an earlier answer taken back, where nobody touched its lines since."""
    for t, (before, after) in changes.items():
        n, key = int(t.split(".")[0]), t.split(".", 1)[1]
        if before != after and standing(text)[0].get(t, "") == after:
            text = put(text, n, key, before)
            if not before:
                lines, secs = sections(text)
                a, b = entries(lines, *secs[n][1:])[key][1:]
                text = "\n".join(lines[:a] + lines[b:]) + "\n"
    return text


def answers(store, sid):
    """(the session's status, its schema, {question id: (value, day)} the Regent confirmed in it); a proposal is no answer."""
    sess, schema = store.session(sid, open_only=False)
    if schema["schema"] != SCHEMA:
        raise Refused(f"{sid} is not a briefing session ({schema['schema']})")
    params, out = store.params(sid), {}
    for q in schema["questions"]:
        p = params.get(q["slot"])
        if p and p["status"] == "confirmed" and p["provenance"].get("source") == "regent":
            ways = {low(o["label"]): o["value"] for o in (TBD_OPT, PROOF_OPT)} | {"tbd": "tbd", "[tbd]": "tbd"}  # typed where the pop-up had no room for it
            out[q["id"]] = (ways.get(low(p["value"]).rstrip("."), flat(p["value"])), p["provenance"]["at"][:10])
    return sess["status"], schema, out


def carried(schema):
    """The questions a session was opened with."""
    try:
        got = json.loads(schema.get("about") or "")["briefing"]
        return got if isinstance(got, list) else []
    except (ValueError, KeyError, TypeError):
        return []


def land_session(store, path, sid, landed, undo, owner):
    """Land every answer of a session that is new or changed since it landed; returns (status, how many, notes)."""
    status, schema, said = answers(store, sid)
    text, own, new, notes = held(path), {q["id"]: q for q in carried(schema)}, 0, []
    for asked in schema["questions"]:
        got, q = said.get(asked["id"]), own.get(asked["id"])
        if got is None or landed.get(asked["id"]) == fingerprint(got[0]):
            continue
        if q is None:
            notes.append(f"{sid}: the answer '{got[0]}' to '{asked['prompt']}' cannot be placed: add it to message.md in the Regent's words")
            continue
        if typed_as(got[0]) != flat(got[0]):
            notes.append(f"{asked['id']}: a mark in the typed answer is written in other brackets")
        text = restored(text, undo.pop(q["id"], {}))
        before, doc = standing(text)[0], text
        text = land(text, q, got[0], got[1], owner)
        after = standing(text)[0]
        undo[q["id"]] = {t: [before.get(t, ""), after.get(t, "")] for t in (q["pair"] if q["kind"] == "pair" else [tag(q["field"], q["key"])])}
        if q["kind"] != "pair" and doc != text and before.get(tag(q["field"], q["key"]), "") != q.get("was", ""):
            notes.append(f"{tag(q['field'], q['key'])}: the line was edited while its question waited: the edit stays, in front of the answer")
        landed[asked["id"]] = fingerprint(got[0])
        new += 1
    if new:
        save(path, text)
    return status, new, notes


# ---------- agreement ---------------------------------------------------------------------------

def pair_of(a, b):
    return "+".join(sorted((a, b)))


def agree_problems(text, said, snapshot, changed=None, settled=()):
    """[message] for the agreement reader's return: every finding names two statements and quotes both."""
    got, why = one_json(text, "check", "agreement") if text is not None else (None, "the file is not UTF-8 text")
    if got is None:
        return [why]
    out = []
    if set(got) != {"check", "snapshot", "findings"} or not isinstance(got.get("findings"), list):
        return ["holds exactly check, snapshot and findings (a list, empty when all agree)"]
    if got["snapshot"] != snapshot:
        out.append(f"snapshot is not {snapshot}: it was read from another state of the briefing")
    seen = set()
    for i, f in enumerate(got["findings"]):
        bad = lambda msg, where=f"findings[{i}]": out.append(f"{where}: {msg}")
        if not isinstance(f, dict) or set(f) != {"a", "b", "result", "why", "ask", "options"}:
            bad("holds exactly a, b, result, why, ask, options")
            continue
        sides = [f["a"], f["b"]]
        if not all(isinstance(x, dict) and set(x) == {"topic", "quote"} and isinstance(x["topic"], str) and x["topic"] in said for x in sides):
            bad("a and b are each a topic of the list and a quote")
            continue
        topics_of = {x["topic"] for x in sides}
        if any(len(flat(x["quote"])) < 4 or low(x["quote"]) not in low(said[x["topic"]]) for x in sides):
            bad("a quote is not in its statement, word for word")
        pair = pair_of(*[x["topic"] for x in sides])
        x, y = (low(x["quote"]) for x in sides)
        if len(topics_of) < 2 and (x in y or y in x):
            bad("a and b are two topics, or two passages of one")
        elif len(topics_of) < 2 and "(the Regent," in said[sides[0]["topic"]]:
            bad(f"in {sides[0]['topic']} the Regent's words already decide")
        elif pair in seen or pair in settled:
            bad(f"{pair} is " + ("found twice" if pair in seen else "already settled by the Regent"))
        elif changed is not None and not topics_of & set(changed):
            bad(f"{pair}: neither side changed since the last reading")
        seen.add(pair)
        if f["result"] not in ("conflict", "unclear"):
            bad("result is conflict or unclear; what agrees is not listed")
        if not isinstance(f["why"], str) or not flat(f["why"]):
            bad("why is empty")
        if not isinstance(f["ask"], str) or not 0 < len(flat(f["ask"])) <= ASK_MAX or f["ask"].count("?") != 1 or not flat(f["ask"]).endswith("?"):
            bad(f"ask is one question of at most {ASK_MAX} characters")
        opts = f["options"]
        if all(t.endswith(".prose") for t in topics_of):
            if opts != []:
                bad("options is empty when both statements are written by hand (.prose)")
                continue
        elif not isinstance(opts, list) or len(opts) != 2 or not all(
                isinstance(o, dict) and set(o) == {"label", "topic", "text"} and all(isinstance(v, str) and flat(v) for v in o.values())
                and o["topic"] in topics_of and not o["topic"].endswith(".prose") and len(flat(o["text"])) <= TEXT_MAX for o in opts):
            bad("options: 2, each a label, the topic it rewrites (a or b, never .prose) and its new text")
        elif len({low(o["label"]) for o in opts} | {low(w["label"]) for w in (TBD_OPT, PROOF_OPT, BOTH_OPT)}) != 5:
            bad("two options carry one label")
        if marked(f["why"], f["ask"], *[v for o in (opts if isinstance(opts, list) else []) if isinstance(o, dict) for v in o.values()]):
            bad("holds a mark only the script writes")
    return out


def pair_questions(found, said, turn):
    """The reader's findings as questions: both statements shown, either rewritten, both kept, or the Regent's own words."""
    out = []
    for i, f in enumerate(found, 1):
        (a, x), (b, y) = sorted((s["topic"], flat(s["quote"])) for s in (f["a"], f["b"]))
        shown = lambda t, quote: quote if a == b or len(said[t]) > SHOWN_MAX else said[t]
        out.append({"id": f"A{turn}{i:02d}-pair", "kind": "pair", "field": 0, "key": "pair", "pair": [a, b],
                    "ask": f"These two may not fit together. {a}: \"{shown(a, x)}\" {b}: \"{shown(b, y)}\" {flat(f['ask'])}",
                    "options": [{"value": f"p{j}", "label": flat(o["label"]), "description": flat(o["text"]), "topic": o["topic"],
                                 "quote": next(q for t, q in ((a, x), (b, y)) if t == o["topic"])}
                                for j, o in enumerate(f["options"], 1)] + [BOTH_OPT]})
    return out


def one_round(found):
    """(what is asked now, what waits): no statement stands in two questions of a round, or one answer undoes another."""
    now, later, used = [], [], set()
    for f in found:
        sides = {f["a"]["topic"], f["b"]["topic"]}
        (later if sides & used else now).append(f)
        used |= sides
    return now, later


# ---------- the run ----------------------------------------------------------------------------

def save(path, text):
    """Whole or not at all, and with the line ends the file already has."""
    path.parent.mkdir(parents=True, exist_ok=True)
    was = path.read_bytes() if path.is_file() else b""
    ends = "\r\n" if 2 * was.count(b"\r\n") > was.count(b"\n") else "\n"
    part = path.with_name(f"{path.name}.{os.getpid()}.part")
    part.write_text(text, encoding="utf-8", newline=ends)
    part.replace(path)


def held(path):
    if not path.is_file():
        raise Refused(f"no briefing at {path.as_posix()}: scaffold it first")
    return path.read_text(encoding="utf-8")


def loaded(p):
    """A file of this script's, or None when it is missing or damaged: what it held is worked out again."""
    try:
        got = json.loads(p.read_text(encoding="utf-8"))
        return got if isinstance(got, dict) else None
    except (OSError, ValueError):
        return None


def keep_run(run, m):
    save(run / "merged.json", json.dumps(m, ensure_ascii=False, indent=1) + "\n")


def run_state(run, path):
    """What the run knows about this briefing, or {}: another version's file, or another briefing's, is worked out again."""
    m = loaded(run / "merged.json") or {}
    return m if m.get("form") == RUN_FORM and m.get("path") == path.resolve().as_posix() else {}


@contextlib.contextmanager
def alone(run, wait=None):
    """One step at a time per run folder. The system holds the lock, so a step that dies lets go of it."""
    until = time.monotonic() + (LOCK_WAIT if wait is None else wait)
    with open(run / "next.lock", "a+b") as f:
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB) if fcntl else (f.seek(0), msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1))
                break
            except OSError:
                if time.monotonic() > until:
                    raise Refused("another step of this run is still working: try again in a moment") from None
                time.sleep(0.05)
        try:
            yield
        finally:
            if not fcntl:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def refs_of(repo, run, path, named=()):
    """The material as refs, and what cannot be read: the Regent's message, .scope/, and the paths named."""
    if not flat(material("message", repo, run)):
        raise Refused(f"no {(run / 'message.md').as_posix()}: write the Regent's own words there first, word for word")
    refs, out = ["message"], []
    own = lambda f: f.resolve() == path.resolve() or any(d in f.resolve().parents for d in (run.resolve(), Path(repo, ".git").resolve(),
                                                                                          *filter(None, [wire.virtual_dir(repo)])))
    for given in ([".scope"] if Path(repo, ".scope").is_dir() else []) + list(named):
        p = Path(repo, given)
        if wire.rel_posix(p, repo) is None or not p.exists():
            raise Refused(f"'{given}' is no path inside the repository: copy it in first, or leave it out")
        if p.is_file() and own(p):
            raise Refused(f"'{given}' is the command's own file, no source")
        for f in sorted(x for x in p.rglob("*") if x.is_file() and not own(x)) if p.is_dir() else [p]:
            ref = wire.rel_posix(f, repo) or f.relative_to(repo).as_posix() + " (a link out of the repository)"
            if ref not in refs and ref not in out:
                (refs if flat(material(ref, repo, run)) else out).append(ref)
    return refs, out


def prints(repo, run, refs):
    return {r: fingerprint(material(r, repo, run) or "") for r in refs}


def topics(role=None):
    return [f"{tag(n, k)} · {LEAD[n]}{' · must' if (n, k) in MUST else ''} · {ask}"
            for n, k, ask, *_ in sorted(KEYS + OPTIONAL, key=lambda t: (t[0], t[:2] not in MUST)) if role in (None, LEAD[n])]


def set_aside(run, names):
    """Earlier returns move out of the way, numbered: none is read again, none is lost."""
    there = [n for n in names if (run / n).is_file()]
    if there:
        n = 1 + max((int(p.name) for p in (run / "before").glob("[0-9]*") if p.name.isdigit()), default=0)
        (run / "before" / str(n)).mkdir(parents=True)
        for name in there:
            (run / name).replace(run / "before" / str(n) / name)


def fill(template, values):
    return re.sub(r"\{([A-Z_]+)\}", lambda m: values.get(m.group(1), m.group(0)), template.read_text(encoding="utf-8"))


def prepare(repo, run, path, named=()):
    """One packet per role from one template, and the material's fingerprints."""
    named = [wire.rel_posix(Path(repo, x), repo) or x for x in named]
    refs, unread = refs_of(repo, run, path, named)
    notes = wind_up(repo, run, path)
    set_aside(run, [f"{r.lower()}.md" for r in ROLES] + ["merged.json", "agree.md"])
    message = material("message", repo, run)
    if not any(p.read_text(encoding="utf-8") == message for p in (run / "messages").glob("*.md")):
        save(run / "messages" / f"{len(list((run / 'messages').glob('*.md'))) + 1:03d}.md", message)
    where = lambda r: (run / "message.md" if r == "message" else Path(repo, r)).resolve().as_posix()
    for role in ROLES:
        save(run / f"packet-{role.lower()}.md", fill(PACKET, {
            "ROLE": role, "SPEC": (ROOT / "library" / "team" / f"{role}.md").as_posix(), "BRIEFING": path.resolve().as_posix(),
            "INPUTS": "\n".join(f'  "{r}"  {where(r)}' for r in refs), "RETURN": (run / f"{role.lower()}.md").resolve().as_posix(),
            "LEADS": ", ".join(f"{n} {FIELDS[n]}" for n, r in LEAD.items() if r == role), "TOPICS": "\n".join(topics()),
            "QUESTIONS_MAX": str(QUESTIONS_MAX), "EXTRA_FACTS": str(EXTRA_FACTS), "EXTRA_ASKS": str(EXTRA_ASKS)}))
    save(run / "material.json", json.dumps({"named": named, "refs": prints(repo, run, refs), "unreadable": unread}, indent=1) + "\n")
    return refs, unread, notes


def task_of(repo, path):
    """The name a briefing's sessions are kept under: another briefing's are never touched."""
    return "briefing " + fingerprint(wire.rel_posix(path, repo) or path.as_posix())


def wind_up(repo, run, path):
    """Land what open briefing sessions hold and close them, of this briefing: no answer is lost to a run that is gone."""
    if not path.is_file():
        return []
    m, notes = run_state(run, path), []
    store = elicit.Store(repo)
    try:
        for sess, _ in store.open_sessions()[0]:
            sid = sess["session_id"]
            if sess["task_id"] != task_of(repo, path):
                continue
            mine = m.get("session") == sid
            _, new, more = land_session(store, path, sid, m["landed"] if mine else {}, m["undo"] if mine else {}, m.get("owner", "RGN"))
            elicit.reset(store, sid)
            notes += [f"{sid} was still open: {new} answer(s) landed, and it is closed", *more]
    finally:
        store.close()
    return notes


def prepared(repo, run, path):
    """The material the plans were asked to read, or None when it was never prepared or has changed since."""
    got = listed(run)
    try:
        refs, unread = refs_of(repo, run, path, got.get("named", []))
    except Refused:
        return None
    return got if got.get("refs") == prints(repo, run, refs) and got.get("unreadable") == unread else None


def units_of(text):
    """[(start, end, sentence)] of a text, by its place in the flattened text; a line's end parts sentences too."""
    whole, at, out = flat(text), 0, []
    for part in (x for line in rows_of(text) for x in re.split(r"(?<=[.!?])\s+", flat(line))):
        i = whole.find(part, at) if part else -1
        if i >= 0:
            at = i + len(part)
            out.append((i, at, part))
    return out


def unquoted(plans, repo, run, refs):
    """[(ref, sentence)] no fact quotes, or quotes only a part of, and {ref: count} for a long text: what the reading may
    have missed."""
    out, many = [], {}
    for ref in refs:
        text = material(ref, repo, run) or ""
        whole = flat(text)
        spans = [s for p in plans.values() for f in p["facts"] if f["ref"] == ref and (s := quoted(text, f["quote"]))]
        left = []
        for a, b, part in units_of(text):
            rest = "".join(whole[i] if not any(x <= i < y for x, y in spans) else "\0" for i in range(a, b))
            size = len(re.findall(r"\w+", rest))
            if size > (4 if "\0" in rest else 2 if part.startswith("#") else 0):
                left.append(part)
        if ref != "message" and len(left) > 15:
            many[ref] = len(left)
        else:
            out += [(ref, x) for x in left]
    return out, many


def mark_read(repo, run):
    """Remember the sentences of this run's material: in a later run they are words the briefing has already read."""
    was = loaded(run / "read.json") or {}
    now = {ref: [fingerprint(low(x)) for _, _, x in units_of(material(ref, repo, run) or "")] for ref in listed(run).get("refs") or ["message"]}
    now["said"] = [flat(material("message", repo, run))]  # the message itself: see gather
    save(run / "read.json", json.dumps(was | {ref: x if ref == "said" else sorted(set(was.get(ref, [])) | set(x)) for ref, x in now.items()}, indent=1) + "\n")


def gather(repo, run, path):
    """The four plans in the run folder, each checked against its sources, each fact with the place of its quote."""
    if (run / "material.json").is_file() and prepared(repo, run, path) is None:
        raise Refused("the material changed since the roles read it: prepare it again")
    plans, bad, read = {}, [], loaded(run / "read.json") or {}
    if not all(x in flat(material("message", repo, run)) for x in read.get("said", [])):
        read["message"] = []  # another message, not the last one with more in it: what it repeats is said anew
    for role in ROLES:
        p = run / f"{role.lower()}.md"
        if not p.is_file():
            bad.append(f"{role}: no {p.name} in {run.as_posix()}")
            continue
        text = returned(p)
        wrong = plan_problems(text, role, repo, run)
        bad += [f"{role} {m}" for _, m in wrong]
        if not wrong:
            plans[role] = read_plan(text)[0]
            for f in plans[role]["facts"]:
                text = material(f["ref"], repo, run)
                f["at"] = quoted(text, f["quote"])
                f["seen"] = all(fingerprint(low(x)) in read.get(f["ref"], []) for a, b, x in units_of(text) if a < f["at"][1] and f["at"][0] < b)
    if bad:
        raise Refused("the plans do not hold:\n  " + "\n  ".join(bad))
    return plans


def digest(run):
    return fingerprint(*[(run / f"{r.lower()}.md").read_bytes().hex() for r in ROLES])


def merge_run(repo, run, path, same, join, reviewed):
    """Merge what stands in the run folder, keep it, and return it with what the plans left unquoted."""
    plans = gather(repo, run, path)
    refs = listed(run).get("refs") or ["message"]
    m = merge(plans, held(path), same, join, {r: material(r, repo, run) or "" for r in refs})
    left, many = unquoted(plans, repo, run, refs)
    doubtful = any(q["kind"] == "version" or q["key"].startswith("x-") for q in m["questions"])  # two versions, or maybe two names
    m |= {"form": RUN_FORM, "path": path.resolve().as_posix(), "of": digest(run), "reviewed": reviewed or not doubtful,
          "unused": [list(x) for x in left] + [[r, f"{n} sentences no fact quotes"] for r, n in many.items()],
          "session": None, "landed": {}, "undo": {}, "facts_in": False, "reads": 0, "rounds": 0, "later": []}
    keep_run(run, m)
    return m


def show(m):
    for f in m["facts"]:
        print(f"FACT · {tag(f['field'], f['key'])} · {f['text']}")
    for q in m["questions"]:
        print(f"{'CONFLICT' if q['kind'] == 'version' else 'ASK'} · {tag(q['field'], q['key'])} · {q['ask']}")
        for o in q["options"] if q["kind"] == "version" else []:
            print(f"  {o['label']}: {o['description']}")
    for u in m["unknowns"]:
        print(f"UNKNOWN · {u['text']} · {u['question']} · {u['who']}")
    for n in m["notes"]:
        print(f"NOTE · {n}")
    for n in m["left"]:
        print(f"LEFT · {n}")
    for ref, part in m["unused"]:
        print(f"UNUSED · {ref} · {part}")
    print(f"merged: {len(m['facts'])} fact(s), {len(m['questions'])} question(s), {len(m['unknowns'])} unknown(s), {len(m['notes'])} "
          f"note(s), {len(m['left'])} narrower reading(s) left out, {len(m['unused'])} unused")


def shell(*parts):
    """A command line to print: paths with a space are quoted, the same way for every shell."""
    return " ".join(f'"{p}"' if " " in str(p) else str(p) for p in parts)


def step(repo, path, run, owner=None, flags=()):
    """Do every mechanical step that is due and return (state, what is left for a person or a role), one thing at a time.

    The state is read from the files each time, so an interrupted run goes on where it stopped."""
    call = lambda mode, *more: shell("python", Path(__file__).resolve().as_posix(), mode, *more, *flags)
    if not path.is_file():
        return "SCAFFOLD", f"ask the Regent for a yes to create {path.as_posix()}, then: {call('scaffold', '--yes')}"
    absent = [str(n) for n in FIELDS if n not in sections(held(path))[1]]
    if absent:
        return "FIX", f"{path.as_posix()} has no '## <n>.' section for field {', '.join(absent)}: show the Regent, and add the heading on a yes"
    if not flat(material("message", repo, run)):
        broken = " (the file there is not UTF-8 text)" if (run / "message.md").is_file() and (run / "message.md").stat().st_size else ""
        return "MESSAGE", f"write the Regent's request, word for word and nothing else, to {(run / 'message.md').as_posix()}{broken}"
    if prepared(repo, run, path) is None:
        named = listed(run).get("named") or ["<the documents the Regent named, by path>"]
        return "PREPARE", f"{call('prepare', *named)}   (the request and .scope/ are taken by themselves)"
    missing = [r for r in ROLES if not (run / f"{r.lower()}.md").is_file()]
    if missing:
        return "DISPATCH", "one fresh subagent each, together or as places come free, with this prompt and nothing else:\n" + "\n".join(
            f"  {r}: Follow the packet in {(run / f'packet-{r.lower()}.md').resolve().as_posix()} exactly; it is your whole input." for r in missing)
    wrong = {r: got for r in ROLES if (got := plan_problems(returned(run / f"{r.lower()}.md"), r, repo, run))}
    if wrong:
        return "RETURN", "give each role its lines once, to correct its own file; a second failure stops the run:\n" + "\n".join(
            f"  {r}: {m}" for r, got in wrong.items() for _, m in got)
    m = run_state(run, path)
    if m.get("of") != digest(run):
        for n in wind_up(repo, run, path):
            print(f"NOTE · {n}")
        m = merge_run(repo, run, path, (), (), False)
        if m["reviewed"]:
            show(m)
    if not m["reviewed"]:
        show(m)
        return "REVIEW", (f"read each CONFLICT and x- topic above once. One thing in other words: {call('merge', '--same', '<field.key> ...')}   Two names for "
                          f"one topic: {call('merge', '--join', '<from>=<to> ...')}   Neither: {call('merge')}")
    if owner and owner != m.get("owner"):
        m["owner"] = owner
    owner = m.get("owner", "RGN")
    if not m["facts_in"]:
        text = held(path)
        new = land_facts(text, m) if m["facts"] or m["unknowns"] else text
        if new != text:
            save(path, new)
        m["facts_in"] = True
        mark_read(repo, run)
        print(f"written · {path.as_posix()} · {len(m['facts'])} fact(s)")
    keep_run(run, m)
    printed = set()
    while True:
        waiting = interview(repo, run, path, m, owner)
        if waiting:
            return "ASK", (f"{waiting} of {len(m['questions'])} questions open. Pass ask.questions of this to the pop-up exactly as printed, then "
                           "run next again:\n  " + shell("python", (HERE / "elicit.py").as_posix(), "--repo", Path(repo).as_posix(), "next",
                                                       "--session", m["session"], "--wave", "4"))
        text = held(path)
        found = findings(text)
        for level, msg in found:
            if (level, msg) not in printed:
                print(f"{level} · {msg}")
        printed |= set(found)
        status, said = STATUS.search(text), statements(text)
        now = fingerprint(json.dumps(said, ensure_ascii=False, sort_keys=True))
        if status and status.group(2) == "complete":
            if m.get("agreed") != now:
                print("WARN · it was changed after it was closed: nobody has read the change against the rest")
            return "DONE", f"{path.as_posix()} is complete"
        if any(level == "FAIL" for level, _ in found):
            return "FIX", "name each FAIL to the Regent with what would settle it; never fill one yourself"
        if len(said) < 2 or m.get("agreed") == now:
            m["closable"] = fingerprint(text)
            keep_run(run, m)
            return "CLOSE", f"show the briefing, ask the Regent whether it is complete, and only on a yes: {call('close', '--yes')}"
        due = agreement(run, path, m, said, now, owner)
        if due:
            return due


def interview(repo, run, path, m, owner):
    """Land what is new, close a session that is through, open one for what is left. Returns how many answers are missing."""
    if not m["questions"]:
        return 0
    store = elicit.Store(repo)
    try:
        if m["session"]:
            status, new, notes = land_session(store, path, m["session"], m["landed"], m["undo"], owner)
            keep_run(run, m)
            for n in notes:
                print(f"NOTE · {n}")
            if new:
                print(f"written · {path.as_posix()} · {new} answer(s)")
            left = [q for q in m["questions"] if q["id"] not in m["landed"]]
            if status == "open" and left:
                return len(left)
            if status == "open":
                elicit.reset(store, m["session"])
            m["session"] = None
            keep_run(run, m)
        left = [q for q in m["questions"] if q["id"] not in m["landed"]]
        if not left:
            return 0
        for sess, _ in store.open_sessions()[0]:  # one another run left open: its answers land before this one asks
            if sess["task_id"] == task_of(repo, path):
                _, new, notes = land_session(store, path, sess["session_id"], {}, {}, owner)
                elicit.reset(store, sess["session_id"])
                print("\n".join(f"NOTE · {n}" for n in [f"{sess['session_id']} was still open: {new} answer(s) landed, and it is closed", *notes]))
        keyed = standing(held(path))[0]
        for q in left:
            if q["kind"] != "pair":
                was = keyed.get(tag(q["field"], q["key"]), "")
                name = TBD.search(body_of(was)[1])
                q |= {"was": was, "who": (name.group(1) or "").strip("<> ") if name else ""}
                q.setdefault("base", told(segs(was)))
        m["session"] = elicit.start(store, schema_of(left), task_of(repo, path))["session_id"]
        keep_run(run, m)
        return len(left)
    finally:
        store.close()


def agreement(run, path, m, said, now, owner):
    """The reading that looks for statements that cannot both hold: None once this state is read and settled or asked."""
    prompt = f"  QA: Follow the packet in {(run / 'packet-agree.md').resolve().as_posix()} exactly; it is your whole input."
    before = m.get("read")
    changed = None if before is None else sorted(t for t in said if before.get(t) != fingerprint(said[t]))
    settled = {p: v for p, v in (loaded(run / "settled.json") or {}).items()
               if p in standing(held(path))[2] and all(t in said for t in p.split("+")) and v == fingerprint(*[said[t] for t in p.split("+")])}
    def ask(found):
        now_asked, m["later"] = one_round(found)
        m["rounds"] += 1
        m.update(questions=pair_questions(now_asked, said, m["rounds"]), landed={}, undo={}, session=None)
        save(run / "settled.json", json.dumps(settled | {pair_of(*q["pair"]): fingerprint(*[said[t] for t in q["pair"]]) for q in m["questions"]},
                                              indent=1) + "\n")
        keep_run(run, m)

    waiting = [f for f in m["later"] if not {f["a"]["topic"], f["b"]["topic"]} & (set(changed or []) | (set(before or {}) - set(said)))]
    if waiting:  # found in the last reading, and both statements still say what it read
        ask(waiting)
        return None
    if changed == []:  # the Regent kept every statement a finding named
        m["agreed"] = now
        return None
    if m.get("reading") != now:
        set_aside(run, ["agree.md"])
        save(run / "packet-agree.md", fill(AGREE, {
            "SPEC": (ROOT / "library" / "team" / "QA.md").as_posix(), "SNAPSHOT": now, "RETURN": (run / "agree.md").resolve().as_posix(),
            "STATEMENTS": "\n".join(f"  {t} · {v}" for t, v in said.items()), "ASK_MAX": str(ASK_MAX),
            "CHANGED": "all of them" if changed is None else ", ".join(changed), "SETTLED": ", ".join(sorted(settled)) or "none"}))
        m["reading"] = now
        keep_run(run, m)
    if not (run / "agree.md").is_file():
        return "AGREE", "one fresh subagent, one that answered nothing here, with this prompt and nothing else:\n" + prompt
    text = returned(run / "agree.md")
    wrong = agree_problems(text, said, now, changed, settled)
    if wrong:
        return "RETURN", "give the reader its lines once, to correct its own file; a second failure stops the run:\n" + "\n".join(f"  QA: {x}" for x in wrong)
    got = one_json(text, "check", "agreement")[0]
    m["reads"] += 1
    m["read"] = {t: fingerprint(v) for t, v in said.items()}
    if not got["findings"] or m["reads"] >= READS_MAX:
        doc = held(path)
        for f in got["findings"]:
            pair = pair_of(f["a"]["topic"], f["b"]["topic"])
            doc = put_unknown(doc, {"text": f"Whether {pair.replace('+', ' and ')} agree: {flat(f['why'])}", "question": flat(f["ask"]), "who": owner})
            print(f"WARN · {pair} still may not agree after {READS_MAX} readings: moved to field 11")
        if got["findings"]:
            save(path, doc)
        m["agreed"] = now
        print(f"agreement: read {m['reads']} time(s), {len(got['findings'])} finding(s) left")
    else:
        for f in got["findings"]:
            print(f"FOUND · {pair_of(f['a']['topic'], f['b']['topic'])} · {f['result']} · {flat(f['why'])}")
        ask(got["findings"])
    keep_run(run, m)
    return None


def close(text, day):
    """The document marked complete, or a refusal naming what is missing."""
    bad = [m for level, m in findings(STATUS.sub(r"\1in interview\3", text, count=1)) if level == "FAIL"]
    if bad:
        raise Refused("not complete: " + " · ".join(bad))
    if not STATUS.search(text):
        lines = rows_of(text)
        at = next((i + 1 for i, x in enumerate(lines) if x.startswith("# ")), 0)
        lines[at:at] = ["", "**Status:** `in interview` · **Completed on:** (open)"]
        text = "\n".join(lines) + "\n"
    return DONE_ON.sub(lambda m: m.group(1) + day, STATUS.sub(r"\1complete\3", text, count=1), count=1)


def cli(argv):
    ap = argparse.ArgumentParser(prog="briefing.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = {}
    for name in ("next", "prepare", "merge", "scaffold", "close", "check", "locate", "fields", "plan-check"):
        p[name] = sub.add_parser(name)
        for opt in ("--repo", "--file", "--run"):
            p[name].add_argument(opt)
    p["plan-check"].add_argument("path")
    p["plan-check"].add_argument("--role")
    p["merge"].add_argument("--same", nargs="*", default=[])
    p["merge"].add_argument("--join", nargs="*", default=[], metavar="FROM=TO")
    p["prepare"].add_argument("paths", nargs="*")
    p["next"].add_argument("--owner")
    for name in ("scaffold", "close"):
        p[name].add_argument("--yes", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "fields":
            print("\n".join(topics()))
            return 0
        repo = wire.repo_root(Path(a.repo or ".").resolve())
        if wire.virtual_dir(repo) is None:
            raise Refused("no guidelines root with a .shortcuts/.virtual here: /regency:init first")
        path = locate(repo, a.file)
        owner = getattr(a, "owner", None)
        if owner is not None and (not flat(owner) or len(owner) > 80 or re.search(r"[\[\]|\n]", owner) or marked(owner)):
            raise Refused("--owner is a person's name: at most 80 characters, no brackets and no mark of this script's")
        if wire.rel_posix(path, repo) is None:
            raise Refused(f"{path.as_posix()} is outside the repository")
        if a.cmd == "check":
            found = findings(held(path))
            for level, msg in found:
                print(f"{level:<5} {msg}")
            fails = sum(1 for x in found if x[0] == "FAIL")
            print(f"briefing: {fails} fail, {len(found) - fails} warn -> {'does not hold' if fails else 'holds'}")
            return 1 if fails else 0
        run = run_folder(repo, a.run, create=True, path=path)
        flags = [x for opt, v in (("--repo", a.repo and repo.as_posix()), ("--file", a.file), ("--run", a.run and run.resolve().as_posix())) if v for x in (opt, v)]
        if a.cmd == "locate":
            print(f"briefing  {path.as_posix()}  ({'exists' if path.is_file() else 'absent'})")
            print(f"run       {run.as_posix()}")
            return 0
        if a.cmd == "scaffold":
            if path.is_file():
                raise Refused(f"{path.as_posix()} exists: it is completed, never overwritten")
            if not a.yes:
                raise Refused(f"it would create {path.as_posix()}: --yes once the Regent agreed")
            set_aside(run, ["merged.json", "agree.md", "settled.json", "read.json"])  # what an earlier file held is asked anew
            save(path, TEMPLATE.read_text(encoding="utf-8"))
            print(f"created   {path.as_posix()}")
            return 0
        if a.cmd == "plan-check":
            text = sys.stdin.read() if a.path == "-" else Path(a.path).read_text(encoding="utf-8")
            bad = plan_problems(text, a.role, repo, run)
            for _, m in bad:
                print(f"RETURN {m}")
            print(f"plan: {len(bad)} finding(s)")
            return 1 if bad else 0
        with alone(run):
            if a.cmd == "next":
                state, what = step(repo, path, run, flat(a.owner), flags)
                print(f"NEXT · {state} · {what}")
            elif a.cmd == "prepare":
                refs, unread, notes = prepare(repo, run, path, a.paths)
                print("\n".join([f"NOTE · {n}" for n in notes] + [f"READ · {r}" for r in refs] + [f"UNREADABLE · {r}" for r in unread]))
                print(f"prepared: {len(refs)} source(s), {len(ROLES)} packets in {run.as_posix()}")
            elif a.cmd == "merge":
                old = run_state(run, path)
                if old.get("facts_in"):
                    raise Refused("this merge is already written: run next, or prepare again for a new reading")
                show(merge_run(repo, run, path, a.same, a.join, True))
            else:
                text, m = held(path), run_state(run, path)
                if not a.yes:
                    raise Refused("it marks the briefing complete, so it runs only on the Regent's yes (--yes)")
                if m.get("closable") != fingerprint(text) or prepared(repo, run, path) is None or m.get("of") != digest(run):
                    raise Refused("next has not said CLOSE for the briefing and the material as they stand: run next")
                save(path, close(text, wire.today()))
                print(f"complete  {path.as_posix()}")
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


def as_return(plan):
    return "Read.\n\n```json\n" + json.dumps(plan, ensure_ascii=False) + "\n```\n"


class Trial:
    """A small project for the self-test: its files, its plans, and the Regent's answers through the engine."""

    def __init__(self, root, message="The list holds 600 tools.\n", files=None):
        self.repo = wire.build_fixture(root)
        for name, text in (files or {}).items():
            p = self.repo / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(text if isinstance(text, bytes) else text.encode())
        self.path, self.run = locate(self.repo), run_folder(self.repo, create=True)
        save(self.path, TEMPLATE.read_text(encoding="utf-8"))
        self.say(message)

    def say(self, message):
        (self.run / "message.md").write_text(message, encoding="utf-8")

    def cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
            code = cli([*args, "--repo", str(self.repo)])
        return code, out.getvalue()

    def go(self):
        out = self.cli("next")[1]
        return (re.findall(r"(?m)^NEXT · (\w+)", out) or ["REFUSED"])[0], out

    def plans(self, **by_role):
        for role in ROLES:
            save(self.run / f"{role.lower()}.md", as_return({"plan": SCHEMA, "role": role, "facts": [], "questions": [], "unknowns": []}
                                                            | by_role.get(role, {})))

    def read(self, *named, **by_role):
        """prepare, the plans, and the merge as it stands: (state, everything printed)."""
        self.cli("prepare", *named)
        self.plans(**by_role)
        state, out = self.go()
        if state == "REVIEW":
            self.cli("merge")
            state, more = self.go()
            out += more
        return state, out

    def m(self):
        return loaded(self.run / "merged.json")

    def answer(self, said=None, default="Typed words", only=None):
        """The Regent's answers, by question id, as the pop-up's hook records them."""
        m, store = self.m(), elicit.Store(self.repo)
        try:
            for q in m["questions"]:
                if q["id"] not in m["landed"] and (only is None or q["id"] in only):
                    elicit.record_answer(store, m["session"], q["id"], (said or {}).get(q["id"], default))
        finally:
            store.close()

    def agree(self, findings=(), snapshot=None):
        save(self.run / "agree.md", as_return({"check": "agreement", "snapshot": snapshot or self.m()["reading"], "findings": list(findings)}))

    def line(self, t):
        return standing(held(self.path))[0].get(t, "")

    def finish(self, said=None, default="Typed words"):
        """From ASK to DONE, everything agreeing."""
        self.answer(said, default)
        states = [self.go()[0]]
        self.agree()
        states.append(self.go()[0])
        self.cli("close", "--yes")
        return [*states, self.go()[0]]


def a_fact(t, text, quote, ref="message"):
    n, _, k = t.partition(".")
    return {"field": int(n), "key": k, "text": text, "ref": ref, "quote": quote}


def a_question(t, ask="Which one?", options=("Aye", "Bee")):
    n, _, k = t.partition(".")
    return {"field": int(n), "key": k, "ask": ask, "options": [{"label": x, "description": f"{x} it is"} for x in options]}


def refused(call, *args):
    try:
        call(*args)
    except (Refused, elicit.Refused, elicit.NoStore) as e:
        return str(e)
    return ""


def document_cases():
    cases = []
    template = TEMPLATE.read_text(encoding="utf-8")
    fails = [m for level, m in findings(template) if level == "FAIL"]
    cases.append((len(fails) == 10 and all("is empty" in m for m in fails), f"check: the template has its fields, all empty {fails[:2]}"))
    other = "\n".join(f"## {n}. Another title\n\nWords.\n" for n in range(1, 12))
    cases.append((not [m for level, m in findings(other) if level == "FAIL"], "check: fields are read by number, whatever their titles"))
    cases.append((any("field 7" in m for _, m in findings(other.replace("## 7.", "## Seven"))), "check: a missing field fails"))
    fenced = other.replace("Words.", "```\n## 2. Not a field\n```", 1)
    cases.append((not [m for level, m in findings(fenced) if level == "FAIL"] and "Not a field" in statements(fenced)["1.prose"], "check: a heading in a code block is no field"))
    cases.append((any("no owner" in m for _, m in findings(other.replace("Words.", "[TBD]", 1)))
                  and not any("no owner" in m for _, m in findings(other.replace("Words.", "[TBD — owner: Ana] when", 1))),
                  "check: a TBD needs an owner"))
    quote = "- **users:** Clerks (source: `n.md`: \"the [TBD] clerks\")"
    cases.append((not any("TBD" in m for _, m in findings(other.replace("Words.", quote, 1))), "check: a mark inside a quotation is no mark"))
    got = findings(other.replace("Words.", "- **users:** Clerks", 1))
    cases.append((any("states no source" in m for _, m in got) and any("1.problem was never answered" in m for _, m in got),
                  "check: a line of this script's with no source fails, and a topic every briefing needs is missed"))
    cases.append((any("status reads complete" in m for _, m in findings(template.replace("`empty`", "`complete`"))), "check: complete with an empty field fails"))
    said = "\n## 1. A\n\n> First\n>\n> Second\n\n## 2. B\n\n- **size:** about 500 tools,\n  counted by Ivo\n- a list of theirs\n\n## 11. U\n\nOur own words.\n\n## Interview log\n\n| Date | Field | Question asked | Answer |\n|---|---|---|---|\n"
    lines, secs = sections(said)
    cases.append((not empty(1, lines, *secs[1][1:]) and "> First\n>\n> Second\n\n- **problem:** New" in put(said, 1, "problem", "New"),
                  "write: a quotation somebody wrote is no slot, and stays whole"))
    done = put(said, 2, "size", "600")
    cases.append((standing(said)[0]["2.size"] == "about 500 tools, counted by Ivo" and "- **size:** 600\n- a list of theirs" in done and "Ivo" not in done,
                  "write: an entry of several lines is one entry"))
    u = {"text": "Peak", "question": "How many at peak?", "who": "Ana"}
    once = put_unknown(said, u)
    cases.append((once.index("How many at peak") < once.index("## Interview log") and put_unknown(once, u) == once and log_rows(once) == [],
                  "write: an unknown lands in field 11, once, never in the log"))
    parts = segs('A. (source: `a`: "x [TBD] (y) z") B. (source: `b`: "q"; `c`: "r") Then (the Regent, 2026-01-02) by hand [TBD — owner: Ana] When?')
    cases.append(([(p["text"], p["kind"], len(p["sources"])) for p in parts] == [("A.", "fact", 1), ("B.", "fact", 2), ("Then", "regent", 0), ("by hand", "hand", 0)],
                  f"write: an entry is told apart piece by piece {parts}"))
    bare_doc = close(put(other, 1, "problem", "Known (the Regent, 2026-01-02)"), "2026-01-03")
    cases.append(("**Status:** `complete` · **Completed on:** 2026-01-03" in bare_doc, "close: a briefing with no status line gets one"))
    return cases


def plan_cases(tmp):
    cases = []
    t = Trial(tmp / "plans", "Our clerks lose two hours a day copying orders.\nThere are about forty clerks.\n",
              {"docs/notes.md": "We only host .NET.\nSixty clerks,\n300 orders a month.\n", "docs/other.md": "The budget is 9000 euros flat.\n"})
    (tmp / "outside.md").write_text("The budget is 9000 euros flat.\n", encoding="utf-8")
    repo, run = t.repo, t.run
    t.cli("prepare", "docs/notes.md")
    texts = fixture_plans()
    cases.append((all(plan_problems(x, r, repo, run) == [] for r, x in texts.items()), "plan: four sound plans pass"))
    for label, role, old, new, want in (
            ("a quote that is not in its source", "PO", "about forty clerks", "about fifty clerks", "the quote is not in"),
            ("a fact with no quote", "PO", "about forty clerks", "", "quote left empty"),
            ("a quote of three letters", "PO", "about forty clerks", "are", "8-400 characters"),
            ("a field for reasoning", "QA", '"unknowns"', '"why": "x", "unknowns"', "not in the shape"),
            ("another role's plan", "QA", '"QA"', '"DV"', "wanted QA"),
            ("a field past ten", "PO", '"field": 8', '"field": 11', "1 to 10"),
            ("one option", "QA", ', {"label": "Errors", "description": "wrong orders"}', "", "2 or 3"),
            ("two options with one label", "QA", '"Errors"', '"time"', "carry one label"),
            ("the Regent's mark", "PO", "40 clerks.", "40 clerks (the Regent, 2026-01-02)", "only the script writes"),
            ("a mark in an option", "QA", "wrong orders", "[TBD] orders", "only the script writes")):
        got = plan_problems(texts[role].replace(old, new), role, repo, run)
        cases.append((texts[role] != texts[role].replace(old, new) and any(want in m for _, m in got), f"plan: {label} is refused {got[:1]}"))
    base = {"plan": SCHEMA, "role": "DV", "facts": [], "questions": [], "unknowns": []}

    def why(**parts):
        return " · ".join(m for _, m in plan_problems(as_return(base | parts), "DV", repo, run))

    flat_out = "budget is 9000 euros flat"
    save(run / "dv.md", as_return(base | {"facts": [a_fact("6.budget", "9000 euros.", flat_out)]}))
    for ref in ("docs/other.md", ".guidelines/.shortcuts/.virtual/briefing/dv.md", ".guidelines/.sources/BRIEFING.md", "../outside.md", "./docs/notes.md"):
        cases.append(("is no source" in why(facts=[a_fact("6.budget", "9000 euros.", flat_out, ref)]), f"plan: only what was prepared is a source ({ref})"))
    cases.append((material("../outside.md", repo, run) is None and (repo / "../outside.md").is_file(), "plan: a file outside the repository is not read"))
    for label, parts, want in (
            ("a topic in another field", {"questions": [a_question("6.size")]}, "it is 8.size"),
            ("an x- topic in another role's field", {"questions": [a_question("8.x-peak")]}, "for the role that leads"),
            ("an unlisted topic", {"questions": [a_question("6.colour")]}, "else x-colour"),
            ("a second x- question", {"questions": [a_question("6.x-one"), a_question("6.x-two")]}, "more than 1 x- questions"),
            ("a fourth x- fact", {"facts": [a_fact(f"6.x-n{i}", f"{i}.", "we only host .net", "docs/notes.md") for i in range(4)]}, "more than 3 x- facts"),
            ("a seventh question", {"questions": [a_question(tag(n, k)) for n, k, *_ in KEYS[:7]]}, "more than 6 questions"),
            ("one topic asked twice", {"questions": [a_question("6.budget"), a_question("6.budget")]}, "asked twice"),
            ("one thing said twice", {"facts": [a_fact("6.stack", ".NET.", "we only host .net", "docs/notes.md")] * 2}, "one thing twice"),
            ("a text too long", {"questions": [a_question("6.budget", "x" * 700)]}, "at most 600"),
            ("a conflict of one fact", {"facts": [a_fact("6.stack", ".NET.", "we only host .net", "docs/notes.md")],
                                        "conflicts": [{"topic": "6.stack", "quotes": ["we only host .net", "sixty clerks"]}]}, "two or more facts")):
        cases.append((want in why(**parts), f"plan: {label} is refused {why(**parts)[:90]}"))
    cases.append((plan_problems("no plan here", "PO")[0][0] == "plan", "plan: a return with no plan is refused"))
    (repo / "docs" / "notes.md").write_text(unicodedata.normalize("NFD", "Só o Ivo pode ver o preço de compra."), encoding="utf-8")
    t.cli("prepare", "docs/notes.md")
    cases.append(("" == why(facts=[a_fact("9.private", "Só o Ivo.", "ver o preço de compra", "docs/notes.md")]), "plan: an accent written in two parts is the same letter"))
    return cases


def merge_cases():
    cases = []
    blank = TEMPLATE.read_text(encoding="utf-8")
    empty_plan = {"facts": [], "questions": [], "unknowns": []}

    def m(text=blank, same=(), join=(), **by_role):
        return merge({r: empty_plan | by_role.get(r, {}) for r in ROLES}, text, same, join)

    def of(got, t, part="facts"):
        return [x for x in got[part] if tag(x["field"], x["key"]) == t]

    one = "The list holds 600 parts, though the sheet says 900 parts"
    two = [a_fact("8.size", "600 parts.", one), a_fact("8.size", "900 parts.", "the sheet says 900 parts")]
    got = m(DA={"facts": two})
    cases.append((of(got, "8.size", "questions") and of(got, "8.size", "questions")[0]["kind"] == "version", "merge: two figures for one unit are asked, from one passage too"))
    calm = [a_fact("6.retention", "Kept five years.", "Records are kept for exactly five years"), a_fact("6.retention", "Kept nine years.", "Records are kept for exactly nine years")]
    said = [{"topic": "6.retention", "quotes": [f["quote"] for f in calm]}]
    asked = of(m(DV={"facts": calm, "conflicts": said}), "6.retention", "questions")
    cases.append((asked[0]["kind"] == "version" and [o["value"] for o in asked[0]["options"]] == ["v1", "v2", "both"]
                  and "five" in of(m(DV={"facts": calm}), "6.retention")[0]["text"] and "nine" in of(m(DV={"facts": calm}), "6.retention")[0]["text"],
                  "merge: a declared conflict is asked; without one, both facts are written, however alike"))
    whole = a_fact("4.functions", "Lena adds parts and removes suppliers.", "Lena should add parts and remove suppliers")
    part = a_fact("4.functions", "Lena removes suppliers.", "remove suppliers")
    got = m(PO={"facts": [dict(whole, text="Lena adds parts."), part]})
    cases.append(("adds parts. Lena removes suppliers." in of(got, "4.functions")[0]["text"], "merge: one role's two facts from one passage both stay"))
    got = m(PO={"facts": [whole]}, QA={"facts": [part]})
    cases.append((of(got, "4.functions")[0]["text"] == whole["text"] and any("QA · Lena removes suppliers." in x for x in got["left"]),
                  "merge: another role's narrower reading is left out, and said"))
    got = m(DA={"facts": [a_fact("8.volume", "Some parts leave each day.", "Around 40 parts leave the shelf")]}, QA={"facts": [a_fact("8.volume", "Some 40 parts leave each day.", "40 parts leave")]})
    cases.append(("Some 40" in of(got, "8.volume")[0]["text"], "merge: a narrower reading with a figure of its own stays"))
    three = [a_fact("8.size", "600 parts.", "some 600 parts"), a_fact("8.size", "900 rows.", "about 900 rows"), a_fact("8.size", "Three suppliers.", "from three suppliers")]
    cases.append((not of(m(DA={"facts": three}), "8.size", "questions") and len(re.findall("source:", of(m(DA={"facts": three}), "8.size")[0]["line"])) == 3,
                  "merge: counts of different things add up"))
    got = m(DA={"facts": [*three, a_fact("8.size", "900 parts.", "it says 900 parts")]})
    q = of(got, "8.size", "questions")[0]
    cases.append(([o["description"] for o in q["options"][:-1]] == ["900 parts.", "600 parts."] and "900 rows." in of(got, "8.size")[0]["text"]
                  and "Three suppliers." in q["options"][0]["line"], f"merge: a dispute offers only what disputes, and keeps the rest {[o['description'] for o in q['options']]}"))
    five = [a_fact("8.size", f"{n} parts.", f"it says {n} parts") for n in (100, 200, 300, 400, 500)]
    got = m(DA={"facts": five})
    cases.append((len(of(got, "8.size", "questions")[0]["options"]) == 4 and sum("no room" in n for n in got["notes"]) == 2
                  and "500 parts." in of(got, "8.size", "questions")[0]["options"][-1]["line"], "merge: five versions are one question, and the two with no room are said"))
    got = m(DA={"facts": two}, same=["8.size"])
    cases.append((of(got, "8.size")[0]["text"] == "600 parts." and any("--same" in n for n in got["notes"]) and any("900 parts." in x for x in got["left"])
                  and "names no fact" in refused(m, blank, ["8.none"]), "merge: --same reads two wordings as one and says so"))
    pair = {"PO": {"questions": [a_question("4.proof", "What shows it?")]}, "QA": {"questions": [a_question("4.proof", "Who signs it?")]}}
    got = m(**pair)
    cases.append((of(got, "4.proof", "questions")[0]["ask"] == "What shows it?" and any("QA's question is not asked (one question per topic): Who signs it?" in n for n in got["notes"]),
                  "merge: one question per topic, the leading role's, and the other is said"))
    got = m(DA={"facts": two, "questions": [a_question("8.size", "Are retired parts counted?")]})
    cases.append((len(of(got, "8.size", "questions")) == 1 and any("Are retired parts counted?" in n for n in got["notes"]), "merge: a question under a dispute is said"))
    known_fact = a_fact("6.stack", "It runs on .NET.", "we only host .NET here")
    got = m(DV={"facts": [known_fact], "questions": [a_question("6.stack")]})
    cases.append((of(got, "6.stack", "questions") and of(got, "6.stack"), "merge: the role that leads a field asks past a fact"))
    got = m(DV={"facts": [known_fact]}, QA={"questions": [a_question("6.stack")]})
    cases.append((not of(got, "6.stack", "questions") and any("6.stack: QA's question is not asked (a fact answers it" in n for n in got["notes"]),
                  "merge: another role's question a fact answers is left out, and said"))
    near = [dict(a_fact("4.functions", "Lena adds parts.", "Lena should add parts"), at=(0, 21)), dict(a_fact("4.functions", "Lena drops suppliers.", "parts and drop suppliers"), at=(16, 40))]
    cases.append(("Lena adds parts. " in (got := of(m(PO={"facts": near[:1]}, QA={"facts": near[1:]}), "4.functions")[0]["text"]) + " " and "drops" in got,
                  "merge: two passages that only touch are two facts"))
    host = a_fact("6.x-host", "It runs on the .NET host.", "we only host .NET here")
    cases.append((not of(m(DV={"facts": [host]}, PO={"facts": [known_fact]}), "6.x-host") and of(m(DV={"facts": [known_fact, host]}), "6.x-host")
                  and of(m(DV={"facts": [dict(host, quote="host .NET")]}, PO={"facts": [known_fact]}), "6.x-host"),
                  "merge: an x- fact goes only when another role read the very same passage under a listed topic"))
    split_names = {"DA": {"facts": [a_fact("8.size", "600 parts.", "some 600 parts"), a_fact("8.x-parts", "900 parts.", "it says 900 parts")]}}
    got = m(**split_names, join=["8.x-parts=8.size"])
    cases.append((not of(m(**split_names), "8.size", "questions") and of(got, "8.size", "questions") and any("(--join)" in n for n in got["notes"]),
                  "merge: --join brings one topic under one name, so a hidden conflict is asked"))
    cases.append(("no topic" in refused(m, blank, (), ["4.none=4.proof"]) and "FROM=TO" in refused(m, blank, (), ["4.due"]), "merge: a --join that names nothing is refused"))
    order = [(q["field"], q["key"]) in MUST for q in m(PO={"questions": [a_question("2.may-do")]})["questions"]]
    cases.append((order == sorted(order, reverse=True) and len(order) == len(KEYS) + 1, "merge: what no plan covers is asked, what every briefing needs first"))
    now = put(blank, 8, "size", '140 parts. (source: `old.md`: "140 parts")')
    got = m(now, DA={"facts": [a_fact("8.size", "40 parts.", "there are 40 parts")]})
    cases.append((of(got, "8.size", "questions")[0]["options"][0]["label"] == "The briefing today", "merge: a figure that is part of another is not already known"))
    schema = schema_of(m(DA={"facts": two})["questions"])
    cases.append((elicit.problems(schema) == [] and all(2 <= len(q["options"]) <= 4 for q in schema["questions"]), "schema: it holds"))
    return cases


def run_cases(tmp):
    cases = []
    t = Trial(tmp / "states", "Our clerks lose two hours a day copying orders.\nThere are about forty clerks.\n",
              {"docs/notes.md": "We only host .NET.\nSixty clerks,\n300 orders a month.\nThe depot floods in March.\n", "docs/scan.pdf": b"\xff\xfe\x00\x81"})
    t.path.unlink()
    states = [t.go()[0]]
    cases.append((t.cli("scaffold")[0] == 1 and not t.path.is_file(), "scaffold: it waits for a yes"))
    t.cli("scaffold", "--yes")
    cases.append((t.cli("scaffold", "--yes")[0] == 1, "scaffold: a briefing that exists is not overwritten"))
    (t.run / "message.md").write_bytes("São 40".encode("latin-1"))
    states.append(t.go()[0])
    cases.append(("not UTF-8" in t.go()[1] and t.cli("prepare")[0] == 1, "next: a request that cannot be read is said"))
    t.say("Our clerks lose two hours a day copying orders.\nThere are about forty clerks.\n")
    states.append(t.go()[0])
    out = t.cli("prepare", "docs")[1]
    packet = (t.run / "packet-da.md").read_text(encoding="utf-8")
    cases.append((all(x in out for x in ("READ · message", "READ · .scope/brief.txt", "READ · docs/notes.md", "UNREADABLE · docs/scan.pdf"))
                  and '"role": "DA"' in packet and not re.search(r"\{[A-Z_]+\}", packet) and "8.volume" in packet, "prepare: one full packet per role; what cannot be read is named"))
    states.append(t.go()[0])
    texts = fixture_plans()
    for role, text in texts.items():
        save(t.run / f"{role.lower()}.md", text.replace('"outcome"', '"wins"') if role == "QA" else text)
    state, out = t.go()
    states.append(state)
    cases.append(("QA: questions[0]: 4.wins is no topic" in out, "next: a plan that does not hold goes back with its lines"))
    save(t.run / "qa.md", texts["QA"])
    states.append(t.go()[0])
    state, out = t.go()
    cases.append((state == "REVIEW" and "CONFLICT · 8.size" in out and "UNUSED · docs/notes.md · The depot floods in March." in out
                  and "UNKNOWN · Peak load" in out, "next: a repeated review shows everything again"))
    t.cli("merge")
    states.append(t.go()[0])
    before = held(t.path)
    cases.append((t.go()[0] == "ASK" and held(t.path) == before and '"clerks lose two hours a day copying orders")' in before, "next: twice is the same"))
    save(t.run / "qa.md", texts["QA"] + "\nOne more word.\n")
    cases.append((t.go()[0] == "REVIEW", "next: a return that changed is merged again"))
    t.cli("merge")
    t.go()
    cases.append((t.cli("merge")[0] == 1, "merge: never again once its facts are written"))
    ids = [q["id"] for q in t.m()["questions"]]
    t.answer({ids[0]: "Typed [TBD] words"}, only=ids[:1])
    out = t.go()[1]
    cases.append((f"{len(ids) - 1} of {len(ids)} questions open" in out and "1 answer(s)" in out and "Typed (TBD) words" in held(t.path), "next: an interview cut short lands its answers and goes on"))
    t.path.write_text(held(t.path).replace("Typed (TBD) words", "Edited by hand"), encoding="utf-8")
    t.answer(only=ids[1:2])
    t.go()
    cases.append(("Edited by hand" in held(t.path), "next: an edit between two waves stays"))
    store = elicit.Store(t.repo)
    elicit.reopen(store, t.m()["session"], ids[1], "change it")
    elicit.record_answer(store, t.m()["session"], ids[1], "Second thoughts")
    open_id = next(q["id"] for q in t.m()["questions"] if q["id"] == "B05-shape")
    elicit.accept(store, t.m()["session"], open_id, "Web", "agent")
    store.close()
    t.go()
    cases.append(("Second thoughts" in held(t.path) and "**shape:**" not in held(t.path), "next: an answer changed in the interview lands; an agent's proposal is no answer"))
    store = elicit.Store(t.repo)
    elicit.reset(store, t.m()["session"])
    store.close()
    state, out = t.go()
    cases.append((state == "ASK" and "EL-0003" in out and f"{len(ids) - 2} of" in out, "next: a session closed by somebody else is opened again for what is left"))
    cases.append((t.cli("close", "--yes")[0] == 1, "close: not while questions are open"))
    (t.run / "merged.json").write_text('{"of": "x', encoding="utf-8")
    state, out = t.go()
    cases.append((state == "REVIEW" and "EL-0003 was still open" in out, "next: a damaged run file is worked out again"))
    t.cli("merge")
    t.go()
    t.answer({"B08-size": "nobody knows yet.", "B09-never-break": "I do not know yet"})
    states.append(t.go()[0])
    store = elicit.Store(t.repo)
    cases.append((not store.open_sessions()[0] and "| Scale: size |" in held(t.path) and "[TBD — owner: RGN]" in t.line("9.never-break"), "next: all answered, the session is closed; the ways out land"))
    store.close()
    cases.append((t.cli("close", "--yes")[0] == 1, "close: not before the answers were read against each other"))
    t.agree()
    states.append(t.go()[0])
    cases.append((t.cli("close")[0] == 1 and STATUS.search(held(t.path)).group(2) == "in interview", "close: it waits for a yes"))
    t.path.write_text(held(t.path).replace("Edited by hand", "Edited again"), encoding="utf-8")
    cases.append((t.cli("close", "--yes")[0] == 1 and t.go()[0] == "AGREE", "close: an edit after CLOSE is read first"))
    t.agree()
    t.go()
    t.cli("close", "--yes")
    states.append(t.go()[0])
    want = ["SCAFFOLD", "MESSAGE", "PREPARE", "DISPATCH", "RETURN", "REVIEW", "ASK", "AGREE", "CLOSE", "DONE"]
    cases.append((states == want, f"next: each state in turn, read from the files {states}"))
    before = held(t.path)
    cases.append((t.go()[0] == "DONE" and held(t.path) == before and f"**Completed on:** {wire.today()}" in before, "next: a complete briefing stays as it is"))
    (t.repo / ".scope" / "late.md").write_text("A late note.\n", encoding="utf-8")
    cases.append((t.go()[0] == "PREPARE" and "prepare docs" in t.go()[1] and "changed since" in refused(gather, t.repo, t.run, t.path), "next: new material is read again, never merged from old plans"))
    t.say("Now eighty clerks.\n")
    t.cli("prepare", "docs/notes.md")
    cases.append((not (t.run / "po.md").exists() and any((t.run / "before").rglob("po.md")) and len(list((t.run / "messages").glob("*.md"))) == 2
                  and t.go()[0] == "DISPATCH", "prepare: earlier plans move aside, and the Regent's earlier words are kept"))
    cases.append((t.cli("prepare", ".guidelines/.sources/BRIEFING.md")[0] == 1 and "BRIEFING.md" not in t.cli("prepare", ".")[1] and t.go()[0] == "DISPATCH",
                  "prepare: its own files are no material"))
    (t.run / "next.lock").write_text("", encoding="utf-8")  # as a step that died leaves it
    cases.append((t.go()[0] == "DISPATCH", "next: a lock file with nobody behind it stops nobody"))

    def second():
        with alone(t.run, wait=0.1):
            pass
    with alone(t.run):
        blocked = refused(second)
    cases.append(("still working" in blocked and refused(second) == "", "next: two at once wait for each other"))
    with alone(t.run), contextlib.redirect_stderr(io.StringIO()) as err:
        global LOCK_WAIT
        was, LOCK_WAIT = LOCK_WAIT, 0.1
        code = t.cli("next")
        LOCK_WAIT = was
    cases.append((code[0] == 1 and "still working" in code[1] + err.getvalue(), "next: the command itself takes the lock"))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        cli(["next", "--repo", str(t.repo), "--file", "docs/B.md", "--run", str(tmp / "states" / "my run")])
    cases.append((all(x in out.getvalue() for x in ("--file docs/B.md", f'--run "{(tmp / "states" / "my run").resolve().as_posix()}"', "--repo")),
                  "next: a printed command carries the options it was given"))
    return cases


def later_cases(tmp):
    """A second run on a briefing that exists: what stands, what is asked, what adds up."""
    cases = []
    t = Trial(tmp / "later", "The depot has no signal. Stock is in a workbook. One person uses it.\n")
    t.read(DV={"facts": [a_fact("6.availability", "The depot has no signal.", "The depot has no signal")], "questions": [a_question("6.availability", "Must it all work offline?")]},
           PO={"facts": [a_fact("3.today", "Stock is in a workbook.", "Stock is in a workbook")]}, DA={"questions": [a_question("6.budget", "What may it cost?")]})
    states = t.finish({"B06-availability": "I do not know yet", "B08-people": "One person", "B06-budget": "I do not know yet", "B08-size": "Nobody knows yet"})
    cases.append((states == ["AGREE", "CLOSE", "DONE"] and t.line("6.availability").endswith("[TBD — owner: RGN] Must it all work offline?"), f"later: the first run closes {states}"))
    t.say("Correction: now 25 people use it. Orders go by e-mail. It holds 750 tools.\n")
    _, out = t.read(DA={"facts": [a_fact("8.people", "25 people use it.", "now 25 people use it"), a_fact("8.size", "750 tools.", "It holds 750 tools")]},
                    PO={"facts": [a_fact("3.today", "Orders go by e-mail.", "Orders go by e-mail")]})
    asked = {tag(q["field"], q["key"]): q for q in t.m()["questions"]}
    cases.append((sorted(asked) == ["6.availability", "6.budget", "8.people", "8.size"] and asked["6.budget"]["ask"] == "What may it cost?"
                  and [o["label"] for o in asked["8.people"]["options"]] == ["The briefing today", "Your request", "Both hold"],
                  f"later: what is open and what the Regent now says otherwise are asked, nothing else {sorted(asked)}"))
    cases.append(("Stock is in a workbook." in t.line("3.today") and "Orders go by e-mail." in t.line("3.today"), "later: a fact that only adds is added"))
    cases.append(("750 tools. (source:" in t.line("8.size") and t.line("8.size").endswith("open, see field 11") and asked["8.size"]["options"][0]["label"] == "That answers it"
                  and "`in interview`" in held(t.path) and "**Completed on:** (open)" in held(t.path), "later: a fact on an open topic is written, and the Regent is asked whether it answers it"))
    row_there = "| Scale: size |" in held(t.path)
    t.finish({"B08-people": "Your request", "B06-availability": "Works offline", "B08-size": "That answers it"})
    cases.append((row_there and "| Scale: size |" not in held(t.path) and not is_open(t.line("8.size")) and "750 tools." in t.line("8.size"), "later: an unknown that is answered leaves field 11"))
    line = t.line("6.availability")
    cases.append(("The depot has no signal. (source:" in line and "Works offline" in line and "TBD" not in line, "later: an answer completes a fact that was left open"))
    cases.append((t.line("8.people").startswith("25 people use it. (the Regent, ") and [r[3] for r in log_rows(held(t.path)) if r[1] == "8.people"][-1] == 'Your request: 25 people use it. (weighed: `message`: "now 25 people use it") (it said: One person: a single user)',
                  "later: the Regent's correction replaces the answer, and both are in the log"))
    t.say("Now 30 people use it.\n")
    t.read(DA={"facts": [a_fact("8.people", "30 people use it.", "Now 30 people use it")]})
    before = t.line("8.people")
    got = merge({r: {"facts": [], "questions": [a_question("8.people")] if r == "DA" else [], "unknowns": []} for r in ROLES}, held(t.path))
    cases.append((not [q for q in got["questions"] if q["key"] == "people"] and any("the Regent already answered it" in n for n in got["notes"]), "later: what the Regent answered is not asked again"))
    t.answer({"B08-people": "The briefing today"})
    t.go()
    cases.append((t.line("8.people") == before, "later: what the Regent keeps stays word for word"))
    t.say("Now 31 people use it.\n")
    t.read(DA={"facts": [a_fact("8.people", "31 people use it.", "Now 31 people use it")]})
    t.answer({"B08-people": "Your request"}, only=["B08-people"])
    (t.run / "merged.json").unlink()
    _, out = t.go()
    cases.append(("1 answer(s) landed" in out and "31 people use it. (the Regent" in t.line("8.people"), "later: an answer whose run is gone still lands"))
    t.say("Now 32 people use it.\n")
    t.read(DA={"facts": [a_fact("8.people", "32 people use it.", "Now 32 people use it")]})
    t.answer({"B08-people": "Your request"}, only=["B08-people"])
    out = t.cli("prepare")[1]
    store = elicit.Store(t.repo)
    cases.append(("1 answer(s) landed" in out and "32 people" in t.line("8.people") and not store.open_sessions()[0], "prepare: an interview cut short lands before its session closes"))
    store.close()
    t.say("Now 33 people use it.\n")
    t.read(DA={"facts": [a_fact("8.people", "33 people use it.", "Now 33 people use it")]})
    before = t.line("8.people")
    t.answer({"B08-people": "Both hold"})
    t.go()
    cases.append((t.line("8.people") == before + ' 33 people use it. (source: `message`: "Now 33 people use it")', "later: both hold drops nothing, and marks nothing as the Regent's words"))
    t.say("Now 33 people use it. More words.\n")
    t.read(DA={"questions": [a_question("8.people")]})
    cases.append((not [q for q in t.m()["questions"] if q["key"] == "people"], "later: what both hold settled is not asked again"))
    c = Trial(tmp / "crlf")
    c.path.write_bytes(held(c.path).replace("\n", "\r\n").encode())
    mine = "## 6. Hard constraints\r\n\r\nOur own prose."
    raw = c.path.read_bytes().decode()
    c.path.write_bytes(re.sub(r"## 6\. Hard constraints\r\n\r\n.*?\r\n\r\n>", lambda _: mine, raw, flags=re.S).encode())
    c.read(DV={"facts": [a_fact("6.platform", "A list.", "The list holds 600")]})
    raw = c.path.read_bytes()
    cases.append((raw.count(b"\n") == raw.count(b"\r\n") and b"Our own prose.\r\n\r\n- **platform:**" in raw
                  and not [q for q in c.m()["questions"] if q["field"] == 6], "write: hand-written prose and the file's line ends stay"))
    return cases


def agree_cases(tmp):
    cases = []
    t = Trial(tmp / "agree")
    t.read(PO={"questions": [a_question("2.recording", "Who enters a part?"), a_question("2.may-do", "What may mechanics do?")]})
    t.answer({"B02-recording": "Each mechanic enters it in the app.", "B02-may-do": "Mechanics never open the app."})
    state, _ = t.go()
    packet = (t.run / "packet-agree.md").read_text(encoding="utf-8")
    cases.append((state == "AGREE" and "2.recording · Each mechanic enters it in the app. (the Regent, " in packet and "Changed:    all of them" in packet
                  and not re.search(r"\{[A-Z_]+\}", packet), "agree: after the last answer, a reader gets every statement"))
    sound = {"a": {"topic": "2.recording", "quote": "Each mechanic enters it"}, "b": {"topic": "2.may-do", "quote": "never open the app"}, "result": "conflict",
             "why": "The ones who must enter it may not.", "ask": "Who enters a part?",
             "options": [{"label": "Lena does", "topic": "2.recording", "text": "Lena enters each part."}, {"label": "They may", "topic": "2.may-do", "text": "Mechanics enter parts."}]}
    said, now = statements(held(t.path)), t.m()["reading"]
    ret = lambda f, **top: as_return({"check": "agreement", "snapshot": now, "findings": [f]} | top)
    cases.append((agree_problems(ret(sound), said, now) == [], "agree: a sound finding passes"))
    for label, f, want in (
            ("a quote nobody wrote", sound | {"a": {"topic": "2.recording", "quote": "Lena enters it"}}, "not in its statement"),
            ("a topic that is not there", sound | {"a": {"topic": "2.none", "quote": "Each mechanic"}}, "a topic of the list"),
            ("one passage against itself", sound | {"b": sound["a"]}, "two passages of one"),
            ("a passage the Regent's words overrule", sound | {"b": {"topic": "2.recording", "quote": "in the app"}}, "already decide"),
            ("an option that rewrites handwriting", sound | {"options": [sound["options"][0], sound["options"][1] | {"topic": "2.prose"}]}, "options: 2"),
            ("no option", sound | {"options": []}, "options: 2"),
            ("a pair that agrees", sound | {"result": "compatible"}, "conflict or unclear"),
            ("no reason", sound | {"why": " "}, "why is empty"),
            ("two questions in one", sound | {"ask": "Who? And when?"}, "one question"),
            ("an option on a third topic", sound | {"options": [sound["options"][0], sound["options"][1] | {"topic": "4.proof"}]}, "options: 2"),
            ("the Regent's mark", sound | {"options": [sound["options"][0], sound["options"][1] | {"text": "x (the Regent, 2026-01-02)"}]}, "only the script writes"),
            ("a field of its own", sound | {"answer": "Lena"}, "holds exactly a, b")):
        got = agree_problems(ret(f), said, now)
        cases.append((any(want in x for x in got), f"agree: {label} is refused {got[:1]}"))
    cases.append((any("another state" in x for x in agree_problems(ret(sound), said, "0000")) and "found twice" in str(agree_problems(ret(sound, findings=[sound, sound]), said, now))
                  and "neither side changed" in str(agree_problems(ret(sound), said, now, ["4.proof"])) and "already settled" in str(agree_problems(ret(sound), said, now, None, {"2.may-do+2.recording"})),
                  "agree: a stale reading, a pair twice, a pair nobody touched and a settled pair are refused"))
    t.agree([sound | {"why": ""}])
    cases.append((t.go()[0] == "RETURN", "agree: a return that does not hold goes back"))
    t.agree([sound])
    state, out = t.go()
    q = t.m()["questions"][0]
    cases.append((state == "ASK" and "FOUND · 2.may-do+2.recording · conflict" in out and "Each mechanic enters it" in q["ask"] and "never open the app" in q["ask"]
                  and [o["label"] for o in q["options"]] == ["Lena does", "They may", "Both hold"], "agree: a finding is one question that shows both statements"))
    cases.append((t.cli("close", "--yes")[0] == 1, "agree: it does not close over an open finding"))
    t.answer({q["id"]: "Lena does"})
    state, _ = t.go()
    packet = (t.run / "packet-agree.md").read_text(encoding="utf-8")
    cases.append((state == "AGREE" and t.line("2.recording").startswith("Lena enters each part. (the Regent, ") and t.line("2.may-do").startswith("Mechanics never open")
                  and "Changed:    2.recording" in packet and any(r[1] == "2.may-do+2.recording" for r in log_rows(held(t.path))),
                  "agree: the answer rewrites the statement it names, is logged, and only that is read again"))
    again = sound | {"a": {"topic": "2.recording", "quote": "Lena enters each part"}}
    t.agree([again])
    t.go()
    t.answer(default="Both hold")
    before = [t.line("2.recording"), t.line("2.may-do")]
    cases.append((t.go()[0] == "CLOSE" and before == [t.line("2.recording"), t.line("2.may-do")], "agree: both hold changes nothing, and nothing is read again"))
    t.path.write_text(held(t.path).replace("Typed words (the Regent", "Other words (the Regent", 1), encoding="utf-8")
    t.go()
    cases.append(("Settled:    2.may-do+2.recording" in (t.run / "packet-agree.md").read_text(encoding="utf-8"), "agree: what the Regent settled is not found again"))
    changed = next(x for x, v in statements(held(t.path)).items() if v.startswith("Other words"))
    t.agree([sound | {"a": {"topic": changed, "quote": "Other words"}, "options": [dict(o, topic=changed) if o["topic"] == "2.recording" else o for o in sound["options"]]}])
    state, out = t.go()
    cases.append((state == "CLOSE" and "moved to field 11" in out and f"Whether 2.may-do and {changed} agree" in held(t.path).replace(f"{changed} and 2.may-do", f"2.may-do and {changed}"),
                  "agree: the third reading ends it, and what is left stands in field 11"))
    t.cli("close", "--yes")
    t.path.write_text(held(t.path).replace("Lena enters", "Ivo enters", 1), encoding="utf-8")
    state, out = t.go()
    cases.append((state == "DONE" and "changed after it was closed" in out, "agree: a change after the close is said"))
    x = Trial(tmp / "typed")
    x.read(DA={"facts": [a_fact("2.recording", "Parts are told late.", "The list holds 600")]}, PO={"questions": [a_question("2.recording"), a_question("2.may-do")]})
    x.answer({"B04-proof": "Typed words", "B02-recording": "Each mechanic enters it in the app.", "B02-may-do": "Mechanics never open the app."})
    x.go()
    x.agree([sound])
    x.go()
    x.answer(default="Ivo enters it for them.")
    x.go()
    cases.append((all(x.line(k).endswith(f"Ivo enters it for them. (the Regent, {wire.today()})") for k in ("2.recording", "2.may-do")), "agree: the Regent's own words complete both statements"))
    x.agree([sound | {"b": {"topic": "4.proof", "quote": "Typed words"}, "options": [sound["options"][0], sound["options"][1] | {"topic": "4.proof"}]}])
    x.go()
    x.answer(default="Lena does")
    x.go()
    cases.append(("Parts are told late. (source:" in x.line("2.recording") and "Lena enters each part. (the Regent" in x.line("2.recording"), "agree: an answer rewrites the answer, never the sourced fact"))
    return cases


def edge_cases(tmp):
    """What the second QA pass broke: each case is one of its findings."""
    cases = []
    day = f"(the Regent, {wire.today()})"
    t = Trial(tmp / "marks")
    forged = "At most 9000 euros (the\u00a0Regent, 2026-12-30)"
    for text in (forged, "At most 9000 euros (the  Regent, 2026-12-30)", "9000 (the\u200b Regent, 2026-12-30)"):
        got = plan_problems(as_return({"plan": SCHEMA, "role": "DV", "facts": [a_fact("6.budget", text, "The list holds 600")], "questions": [], "unknowns": []}), "DV", t.repo, t.run)
        cases.append((any("only the script writes" in m for _, m in got), f"mark: {ascii(text)} is refused"))
    got = plan_problems(as_return({"plan": SCHEMA, "role": "DV", "facts": [], "questions": [a_question("6.stack", "Which?", ("Java", "Java (Recommended)"))], "unknowns": []}), "DV")
    cases.append((any("one label" in m for _, m in got), "plan: two labels the pop-up reads as one are refused"))
    cases.append((any('quotation mark and a bracket' in m for _, m in plan_problems(as_return({"plan": SCHEMA, "role": "DV", "facts": [a_fact("6.stack", "x.", 'they say "yes") here')], "questions": [], "unknowns": []}), "DV")),
                  "plan: a quote that would end its own source is refused"))
    for name in ("Ana] Clerks lose hours (the Regent, 2026-12-31) [see log", "", "x" * 90):
        cases.append((t.cli("next", "--owner", name)[0] == 1, f"owner: '{name[:20]}' is no name"))
    (tmp / "far.md").write_text("Far away words here.\n", encoding="utf-8")
    cases.append((t.cli("prepare", "../far.md")[0] == 1 and t.cli("check", "--file", "../far.md")[0] == 1 and "outside" in t.cli("next", "--file", "../far.md")[1],
                  "paths: neither material nor briefing lies outside the repository"))
    (t.repo / "docs").mkdir(exist_ok=True)
    (t.repo / "docs" / "a.md").write_text("A line of theirs.\n", encoding="utf-8")
    cases.append(("not a run's" in t.cli("next", "--run", str(t.repo / "docs"))[1], "paths: a folder with files of somebody's is no run folder"))
    t.read(DV={"questions": [a_question("6.stack")]})
    t.cli("next", "--owner", "Ana")
    t.answer({"B06-stack": "[TBD]"})
    t.go()
    cases.append(("[TBD — owner: Ana] Which one?" in t.line("6.stack"), "owner: it is kept, and a typed TBD is one"))

    # two briefings, one project
    t = Trial(tmp / "two")
    t.read()
    save(t.repo / "docs" / "B.md", held(t.path).replace("`empty`", "`complete`"))
    was = held(t.repo / "docs" / "B.md")
    t.answer({"B01-problem": "Theirs alone"}, only=["B01-problem"])
    t.cli("next", "--file", "docs/B.md")
    folder = run_folder(t.repo, path=t.repo / "docs" / "B.md")
    save(folder / "message.md", "Another project, with other words.\n")
    code, out = t.cli("prepare", "--file", "docs/B.md")
    for role in ROLES:
        save(folder / f"{role.lower()}.md", (t.run / f"{role.lower()}.md").read_text(encoding="utf-8"))
    was = held(t.repo / "docs" / "B.md") if code == 0 and "still open" not in out else ""
    t.cli("next", "--file", "docs/B.md")
    cases.append((folder != t.run and held(t.repo / "docs" / "B.md") == was and t.go()[0] == "ASK" and "Theirs alone" in t.line("1.problem"),
                  "two briefings: each has its run folder and its answers"))

    was = t.m()["session"]
    t.cli("next", "--file", "docs/B.md")
    cases.append((loaded(folder / "merged.json")["session"] not in (None, was) and t.m()["session"] == was and "Theirs alone" not in held(t.repo / "docs" / "B.md"), "two briefings: both interviews stay open side by side"))
    save(t.repo / "docs" / "C.md", TEMPLATE.read_text(encoding="utf-8"))
    out = t.cli("next", "--file", "docs/C.md", "--run", str(folder))[1]
    cases.append(("NEXT · ASK" in out and "Clerks" not in out and loaded(folder / "merged.json")["path"].endswith("C.md"), "two briefings: a run folder used for another file starts anew"))

    # a dispute that is left open, and one that is settled
    both = [a_fact("8.size", "600 parts.", "it lists 600 parts"), a_fact("8.size", "900 parts.", "it lists 900 parts"), a_fact("8.size", "Three suppliers.", "from three suppliers")]
    for said in ("I do not know yet", "Nobody knows yet"):
        t = Trial(tmp / said[:3], "One says it lists 600 parts, one says it lists 900 parts, from three suppliers.\n")
        t.read(DA={"facts": both})
        t.finish({"B08-size": said})
        cases.append((all(x in t.line("8.size") for x in ("600 parts.", "900 parts.", "Three suppliers.")) and is_open(t.line("8.size")), f"dispute: '{said}' keeps every version"))
    t = Trial(tmp / "again", "One says it lists 600 parts, one says it lists 900 parts, from three suppliers.\n")
    t.read(DA={"facts": both})
    t.finish({"B08-size": "I do not know yet"})
    t.say("One says it lists 600 parts, one says it lists 900 parts, from three suppliers. Also blue doors.\n")
    t.read(DA={"facts": both})
    q = next(q for q in t.m()["questions"] if q["key"] == "size")
    cases.append((statements(held(t.path))["8.size"].endswith("suppliers.") or "Which holds" not in statements(held(t.path))["8.size"], "agree: an open question is no part of the statement"))
    cases.append(([o["description"] for o in q["options"][:2]] == ["900 parts.", "600 parts."] or [o["description"] for o in q["options"][:2]] == ["600 parts.", "900 parts."],
                  "dispute: left open, it is asked again with its versions"))
    label = next(o["label"] for o in q["options"] if o["description"] == "900 parts.")
    t.finish({"B08-size": label})
    line = t.line("8.size")
    cases.append((line == f'Three suppliers. (source: `message`: "from three suppliers") 900 parts. {day}' and "it lists 600 parts" in standing(held(t.path))[2]["8.size"],
                  "dispute: the chosen version stays with what nobody disputes, and the log names what was weighed"))
    t.say("One says it lists 600 parts, one says it lists 900 parts, from three suppliers. Also blue doors. Also red doors.\n")
    t.read(DA={"facts": both, "questions": [a_question("8.size")]})
    cases.append((not [q for q in t.m()["questions"] if q["key"] == "size"] and t.line("8.size") == line, "dispute: once settled it is not asked again"))
    now = put(held(t.path), 8, "size", '600 tools. (source: `old.md`: "600 tools") Three vans. (source: `old.md`: "three vans")')
    got = merge({r: {"facts": [a_fact("8.size", "900 tools.", "now 900 tools"), a_fact("8.size", "Two doors.", "and two doors")] if r == "DA" else [], "questions": [], "unknowns": []} for r in ROLES}, now)
    q = next(q for q in got["questions"] if q["key"] == "size")
    cases.append(([o["value"] for o in q["options"]] == ["v0", "v1", "both"] and all(x in q["options"][1]["line"] for x in ("Three vans.", "Two doors.", "900 tools.")) and "600 tools" not in q["options"][1]["line"],
                  "dispute: a new figure replaces only the one it disputes"))

    # what a reading leaves out
    blank = TEMPLATE.read_text(encoding="utf-8")
    m = lambda text=blank, **by: merge({r: {"facts": [], "questions": [], "unknowns": []} | by.get(r, {}) for r in ROLES}, text)
    one = "Lena adds parts and removes suppliers"
    got = m(PO={"facts": [a_fact("4.functions", "Lena adds parts.", one)]}, QA={"facts": [a_fact("4.functions", "Lena removes suppliers.", one)]})
    cases.append((all(x in got["facts"][0]["text"] for x in ("adds parts", "removes suppliers")), "merge: two claims two roles read from one passage both stay"))
    got = m(PO={"facts": [a_fact("4.functions", "Lena adds parts.", one)]}, QA={"facts": [a_fact("4.functions", "Lena never adds parts.", one)]})
    cases.append(("never adds" in got["facts"][0]["text"], "merge: a reading that denies the other stays"))
    got = m(PO={"facts": [a_fact("4.functions", "Lena adds the parts.", "Lena adds parts and re")]}, QA={"facts": [a_fact("4.functions", "Lena adds parts.", "s parts and removes suppliers")]})
    cases.append((not got["left"], "merge: passages that share less than most of the narrower are two"))
    at = [dict(a_fact("4.functions", "Lena adds the parts.", one), at=(0, 20)), dict(a_fact("4.functions", "Lena adds parts.", one), at=(10, 30))]
    got = m(PO={"facts": at[:1]}, QA={"facts": at[1:]})
    cases.append((not got["left"], "merge: half a passage in common is not one passage"))
    got = m(PO={"facts": [a_fact("4.functions", "Lena adds spare chain parts.", one), a_fact("4.functions", "Lena adds spare brake parts.", one)]})
    cases.append((not got["left"] and "brake" in got["facts"][0]["text"], "merge: one role's two facts stay two, in nearly the same words"))
    got = m(PO={"facts": [a_fact("4.functions", "Lena adds the parts.", one)]}, QA={"facts": [a_fact("4.functions", "Lena adds parts.", one, "docs/a.md")]})
    cases.append((not got["left"], "merge: the same words in two files are two passages"))
    old = put(blank, 3, "today", 'The shop is not open on Sundays. (source: `a.md`: "not open on Sundays")')
    got = m(old, PO={"facts": [a_fact("3.today", "Open on Sundays.", "we are open on Sundays now")]})
    cases.append((any("Open on Sundays." in f["text"] for f in got["facts"]), "later: words that only stand inside an old sentence are a new fact"))
    seen = a_fact("3.today", "The shop does not open on Sundays.", "not open on Sundays", "a.md") | {"seen": True}
    got = merge({r: {"facts": [seen] if r == "PO" else [], "questions": [], "unknowns": []} for r in ROLES}, old, texts={"a.md": "It is not open on Sundays."})
    cases.append((any("has read this passage" in x for x in got["left"]), "later: another reading of a passage the briefing holds is said"))
    got = m(put(blank, 6, "availability", "[TBD — owner: Ana] Must it all work offline?"), DV={"facts": [a_fact("6.availability", "It syncs at night.", "it syncs at night")]})
    q = next(q for q in got["questions"] if q["key"] == "availability")
    cases.append(("Must it all work offline?" in q["ask"] and "It syncs at night." in q["ask"] and land(blank, q, "tbd", "2026-01-02", "Ana").count("[TBD — owner: Ana] Must it all work offline?") == 1,
                  "later: a fact does not cancel an open question"))
    hand = blank.replace("## 8. Scale", "## 8. Scale\n\n- **size:** about 500 tools,\n  counted by Ivo")
    q = next(q for q in m(hand)["questions"] if q["key"] == "size")
    cases.append(("no source" in q["ask"] and standing(land(hand, q, "v1", "2026-01-02", "RGN"))[0]["8.size"] == "about 500 tools, counted by Ivo (the Regent, 2026-01-02)",
                  "handwriting: a line with no source is put to the Regent"))
    q = {"id": "B08-size", "kind": "topic", "field": 8, "key": "size", "ask": "How many?", "options": []}
    cases.append(("counted by Ivo Hundreds (the Regent, 2026-01-02)" in land(hand, q, "Hundreds", "2026-01-02", "RGN"), "handwriting: an answer is written after it, never over it"))
    prose = re.sub(r"(## 6\. Hard constraints\n\n)", r"\1It costs little. [TBD] when we know\n\n", blank)
    notes = " · ".join(m(prose)["notes"])
    cases.append(("6.retention: not asked, since field 6 is written by hand" in notes and "a TBD somebody wrote is not asked" in notes, "handwriting: what is not asked because of it is said"))
    got = m(DA={"unknowns": [{"text": "Peak", "question": "How many?", "who": "Ana"}, {"text": "Peak", "question": "At peak, how many?", "who": "Ana"}]}, QA={"unknowns": [{"text": "Peak", "question": "How many?", "who": "Ivo"}]})
    doc = blank
    for u in got["unknowns"]:
        doc = put_unknown(doc, u)
    cases.append(("| How many? |" in put_unknown(put_unknown(blank, got["unknowns"][1]), got["unknowns"][0]) and "| At peak, how many? |" in doc and any("· Ivo" in n for n in got["notes"]),
                  "unknowns: one question inside another is two, and the same one twice is said"))
    odd = "# B\n\n## 1. A\n\nOne\u2028two\x0cthree\x85four\n\n``` inline ``` words\n\n## 2. B\n\n>\n"
    cases.append(("One\u2028two\x0cthree\x85four" in put(odd, 2, "users", "New") and 2 in sections(odd)[1], "write: odd characters stay, and code within a line opens no block"))
    crlf = tmp / "mixed.md"
    crlf.write_bytes(b"a\nb\nc\r\n")
    save(crlf, "a\nb\nc\n")
    cases.append((b"\r" not in crlf.read_bytes(), "write: one odd line end does not turn the file"))
    asked = put_log(blank, "2026-01-02", "8.size", "A | B?", "x | y")
    cases.append((log_rows(asked)[0][2:] == ["A | B?", "x | y"] and put_log(asked, "2026-01-03", "8.size", "A | B?", "x | y") == asked, "log: a pipe stays in its cell, and one answer is one row"))
    got = joined({"DA": {"facts": [a_fact("8.x-a", "1.", "q" * 9)], "questions": [], "conflicts": [{"topic": "8.x-a", "quotes": ["a", "b"]}]}}, ["8.x-a=8.size"], {})[0]
    cases.append((got["DA"]["conflicts"][0]["topic"] == "8.size", "merge: --join takes a declared conflict along"))

    # states with a way out
    t = Trial(tmp / "ways", "Our list. See the table.\n", {"docs/n.md": "| Part | Rule kept |\n|---|---|\n| chain | never sold without a receipt |\n"})
    t.cli("prepare", "docs/n.md")
    t.plans(DV={"questions": [a_question("6.x-colour", "Which colour?")]})
    state, out = t.go()
    cases.append((state == "REVIEW" and "never sold without a receipt" in out, "next: an x- question is looked at once for a second name; a table row nobody quotes is said"))
    t.cli("merge")
    t.go()
    good = t.m()
    for broken in (json.dumps(good | {"form": 1}), '{"of": "x"}', '{"questions": [], "landed": {}}', "[]"):
        (t.run / "merged.json").write_text(broken, encoding="utf-8")
        cases.append((t.go()[0] == "REVIEW", f"next: a run file in another shape is worked out again {broken}"))
    (t.run / "material.json").write_text('{"refs": 3}', encoding="utf-8")
    cases.append((t.go()[0] == "PREPARE", "next: a damaged material list is prepared again"))
    t.cli("prepare", "docs/n.md")
    t.plans()
    (t.run / "qa.md").write_bytes("São".encode("latin-1"))
    cases.append((t.go()[0] == "RETURN" and "QA: the file is not UTF-8" in t.go()[1], "next: a return that is not text goes back to its role"))
    t.plans()
    t.go()
    t.answer({"B01-problem": "Said once"})
    t.go()
    t.agree()
    cases.append((t.go()[0] == "CLOSE", "next: it may close"))
    t.say("New words before the close.\n")
    cases.append((t.cli("close", "--yes")[0] == 1 and t.go()[0] == "PREPARE", "close: not over material nobody read"))
    t.path.unlink()
    t.cli("scaffold", "--yes")
    t.cli("prepare")
    t.plans(PO={"facts": [a_fact("1.problem", "New words.", "New words before")]})
    t.go()
    t.path.unlink()
    t.cli("scaffold", "--yes")
    state = t.go()[0]
    cases.append(("New words." in t.line("1.problem") and state == "ASK", "scaffold: a new file gets what the roles read, and its questions anew"))
    whole = held(t.path)
    t.path.write_text(whole.replace("## 7. Integrations", "Integrations"), encoding="utf-8")
    state, out = t.go()
    cases.append((state == "FIX" and "field 7" in out, "next: a missing section is said before anything is asked"))
    t.path.write_text(whole, encoding="utf-8")
    t.answer({"B02-users": "Clerks"}, only=["B02-users"])
    keep = (t.run / "merged.json").read_text(encoding="utf-8")
    t.go()
    once = held(t.path)
    t.path.write_text(once.replace("Clerks (the", "Clerks, edited (the"), encoding="utf-8")
    (t.run / "merged.json").write_text(keep, encoding="utf-8")
    t.go()
    cases.append((t.line("2.users") == f"Clerks, edited (the Regent, {wire.today()})", "next: an answer that is in the briefing does not land again over an edit"))
    return cases


def round_cases(tmp):
    """The agreement check: findings that share a statement, change their mind, or name handwriting."""
    cases = []
    day = f"(the Regent, {wire.today()})"

    def finding(a, b, *opts):
        return {"a": dict(zip(("topic", "quote"), a, strict=True)), "b": dict(zip(("topic", "quote"), b, strict=True)), "result": "conflict", "why": "Not both.", "ask": "Which?",
                "options": [dict(zip(("label", "topic", "text"), o, strict=True)) for o in opts]}

    def ready(name, message="The list holds 600 tools.\n", **said):
        t = Trial(tmp / name, message)
        t.read()
        t.answer({k.replace("_", "-"): v for k, v in said.items()})
        t.go()
        return t

    def reopen(t, qid, value):
        store = elicit.Store(t.repo)
        elicit.reopen(store, t.m()["session"], qid, "changed my mind")
        elicit.record_answer(store, t.m()["session"], qid, value)
        store.close()

    first = finding(("1.problem", "Clerks lose"), ("2.users", "Only Ivo"), ("Ivo it is", "1.problem", "Ivo loses hours."), ("Clerks", "2.users", "Clerks."))
    other = finding(("1.problem", "Clerks lose"), ("4.proof", "Nobody waits"), ("Waiting", "1.problem", "Clerks wait."), ("Hours", "4.proof", "Hours are saved."))
    base = {"B01_problem": "Clerks lose hours.", "B02_users": "Only Ivo.", "B04_proof": "Nobody waits."}
    t = ready("shared", **base)
    t.agree([first, other])
    t.go()
    cases.append((len(t.m()["questions"]) == 1 and len(t.m()["later"]) == 1, "round: two findings on one statement are not asked together"))
    t.answer(default="Both hold")
    state, _ = t.go()
    cases.append((state == "ASK" and "Nobody waits" in t.m()["questions"][0]["ask"] and t.m()["reads"] == 1, "round: the one that waited is asked next, with no new reading"))
    t.answer(default="I do not know yet")
    before = t.line("1.problem")
    state, _ = t.go()
    cases.append((state == "CLOSE" and t.line("1.problem") == before and "| Whether 1.problem and 4.proof agree |" in held(t.path), "round: a pair left open stands in field 11, changes no statement, and is not read again"))
    t = ready("moved", **base)
    t.agree([first, other])
    t.go()
    (t.run / "merged.json").unlink()  # the question was never answered
    t.go()
    t.agree([first, other])
    cases.append((t.go()[0] == "ASK", "round: a pair that was asked and never answered is not settled"))
    t.answer(default="Ivo it is")
    state, _ = t.go()
    packet = (t.run / "packet-agree.md").read_text(encoding="utf-8")
    cases.append((state == "AGREE" and "Changed:    1.problem" in packet and t.line("1.problem") == f"Ivo loses hours. {day}", "round: once its statement changed, the waiting finding is left to a new reading"))
    for value in ("B", "Both hold", "Ivo decides"):
        two = [first, finding(("3.today", "Typed words"), ("4.proof", "Nobody waits"), ("A", "3.today", "On paper."), ("B", "4.proof", "All wait."))]
        t = ready("mine" + str(len(value)), **base)
        t.agree(two)
        t.go()
        ids = [q["id"] for q in t.m()["questions"]]
        old = t.line("4.proof")
        t.answer({ids[1]: "A"}, only=ids[1:])
        t.go()
        took = "On paper." in t.line("3.today")
        reopen(t, ids[1], value)
        t.go()
        ends = {"B": t.line("4.proof") == f"All wait. {day}", "Both hold": t.line("4.proof") == old, "Ivo decides": t.line("4.proof") == f"{old} Ivo decides {day}"}[value]
        cases.append((took and "On paper." not in t.line("3.today") and ends, f"round: changing the answer to '{value}' takes the first one back"))

    doc = put(TEMPLATE.read_text(encoding="utf-8"), 4, "proof", "Edited by hand since")
    cases.append((restored(doc, {"4.proof": ["Before", "After"]}) == doc and "Before" in restored(doc, {"4.proof": ["Before", "Edited by hand since"]})
                  and "**proof:**" not in restored(doc, {"4.proof": ["", "Edited by hand since"]}), "round: an answer is taken back only where nobody edited since"))

    # one topic against itself, and handwriting
    t = Trial(tmp / "self", "Lena enters every part. Later it says Lena never enters a part.\n")
    t.read(PO={"facts": [a_fact("2.recording", "Lena enters every part.", "Lena enters every part"), a_fact("2.recording", "Lena never enters a part.", "Lena never enters a part")]})
    t.answer()
    t.go()
    t.agree([finding(("2.recording", "Lena enters every part"), ("2.recording", "Lena never enters a part"), ("She does", "2.recording", "Lena enters all."), ("She does not", "2.recording", "The mechanics do."))])
    state, out = t.go()
    t.answer(default="She does")
    t.go()
    cases.append((state == "ASK" and "FOUND · 2.recording+2.recording" in out and t.line("2.recording").endswith(f"Lena enters all. {day}"), "round: a topic whose facts contradict each other is asked"))
    t = Trial(tmp / "prose")
    text = held(t.path)
    for title, words_there in (("## 6. Hard constraints", "It never leaves the shop."), ("## 7. Integrations", "It posts to the web each hour.")):
        text = re.sub(re.escape(title) + r"\n\n.*?\n\n>", lambda _, a=title, b=words_there: f"{a}\n\n{b}", text, flags=re.S)
    t.path.write_text(text, encoding="utf-8")
    t.read()
    t.answer()
    t.go()
    pair = finding(("6.prose", "never leaves the shop"), ("7.prose", "posts to the web"))
    mixed = finding(("4.proof", "Typed words"), ("7.prose", "posts to the web"), ("A", "4.proof", "x."), ("B", "7.prose", "y."))
    cases.append(("never .prose" in str(agree_problems(as_return({"check": "agreement", "snapshot": "s", "findings": [mixed]}), statements(held(t.path)), "s")), "agree: no option rewrites handwriting"))
    t.agree([pair])
    state, _ = t.go()
    labels = [o["label"] for o in t.m()["questions"][0]["options"]]
    t.answer(default="Only totals leave.")
    t.go()
    packet = (t.run / "packet-agree.md").read_text(encoding="utf-8")
    cases.append((state == "ASK" and labels == ["Both hold"] and f"6.prose · It never leaves the shop. Only totals leave. {day}" in packet and "It never leaves the shop.\n" in held(t.path),
                  "round: two handwritten fields are asked, their words stay, and the next reader sees the answer"))
    return cases


def reopened_cases(tmp):
    """What the third QA pass broke: a line that is still open, or that somebody edits, when a later answer or run touches it."""
    cases = []
    day = f"(the Regent, {wire.today()})"
    blank = TEMPLATE.read_text(encoding="utf-8")
    m = lambda text=blank, same=(), texts=None, **by: merge({r: {"facts": [], "questions": [], "unknowns": []} | by.get(r, {}) for r in ROLES}, text, same, (), texts)
    of = lambda t, key: next((q for q in t.m()["questions"] if q["key"] == key), None)

    t = Trial(tmp / "side", "It holds 600 parts. The sheet says 900 parts.\n")
    t.read(DA={"facts": [a_fact("8.size", "600 parts.", "It holds 600 parts"), a_fact("8.size", "900 parts.", "The sheet says 900 parts")]})
    t.finish({"B08-size": "I do not know yet"})
    t.say("Most come from the shop of Ivo.\n")
    t.read(DA={"facts": [a_fact("8.size", "Most come from Ivo.", "Most come from the shop")]})
    q = of(t, "size")
    cases.append(({o["description"] for o in q["options"][:2]} == {"600 parts.", "900 parts."} and t.line("8.size").startswith("Most come from Ivo.") and in_dispute(t.line("8.size")) == 2,
                  "open: a side fact does not settle a dispute, whose versions are asked again"))
    t.finish({"B08-size": next(o["label"] for o in q["options"] if o["description"] == "900 parts.")})
    cases.append((t.line("8.size") == f'Most come from Ivo. (source: `message`: "Most come from the shop") 900 parts. {day}', f"open: the answer keeps the side fact and drops the other version {t.line('8.size')}"))

    hand = blank.replace("## 8. Scale", "## 8. Scale\n\n- **size:** maybe 500, Ivo thinks [TBD — owner: Ana]")
    t = Trial(tmp / "beside")
    t.path.write_text(hand, encoding="utf-8")
    t.read()
    cases.append(("maybe 500, Ivo thinks" in of(t, "size")["ask"], "handwriting: beside a TBD it is shown when that is asked"))
    t.answer({"B08-size": "I do not know yet"}, only=["B08-size"])
    t.go()
    cases.append((t.line("8.size") == "maybe 500, Ivo thinks [TBD — owner: Ana] About how many records does it hold?", "handwriting: left open, the words and the owner stay"))
    store = elicit.Store(t.repo)
    elicit.reopen(store, t.m()["session"], "B08-size", "known now")
    elicit.record_answer(store, t.m()["session"], "B08-size", "Hundreds")
    store.close()
    t.go()
    cases.append((t.line("8.size").startswith("maybe 500, Ivo thinks Hundreds: ") and "TBD" not in t.line("8.size"), "handwriting: an answer comes after the words beside the TBD"))

    for name, value, want in (("today", "The briefing today", "One person: Ana, and Rui on Sundays"), ("typed", "Nine", f"One person: Ana, and Rui on Sundays Nine {day}"),
                              ("both", "Both hold", 'One person: Ana, and Rui on Sundays 25 people. (source: `message`: "Now 25 people use it")')):
        t = Trial(tmp / ("edit" + name))
        t.read()
        t.finish({"B08-people": "One person"})
        t.say("Now 25 people use it.\n")
        t.read(DA={"facts": [a_fact("8.people", "25 people.", "Now 25 people use it")]})
        t.path.write_text(held(t.path).replace(t.line("8.people"), "One person: Ana, and Rui on Sundays"), encoding="utf-8")
        t.answer({"B08-people": value}, only=["B08-people"])
        out = t.go()[1]
        cases.append((t.line("8.people") == want and "the edit stays" in out, f"handwriting: an edit made while its question waits stays, and is said ({name}) {t.line('8.people')}"))

    t = Trial(tmp / "earlier")
    t.read()
    t.finish({"B08-people": "One person"})
    was = t.line("8.people")
    t.say("Now 25 people use it.\n")
    t.read(DA={"facts": [a_fact("8.people", "25 people.", "Now 25 people use it")]})
    t.finish({"B08-people": "I do not know yet"})
    t.say("Other words.\n")
    t.read()
    labels = [o["description"] for o in of(t, "people")["options"][:2]]
    t.finish({"B08-people": "Your request"})
    cases.append((labels == ["One person: a single user", "25 people."] and was.startswith("One person") and t.line("8.people") == f"25 people. {day}",
                  "open: an earlier answer against a new fact is asked again with both, and one replaces the other"))
    three = [a_fact("2.recording", f"{who} enters parts.", f"{who} enters parts") for who in ("Lena", "Ivo", "Rui")]
    t = Trial(tmp / "three", "Lena enters parts. Ivo enters parts. Rui enters parts.\n")
    t.read(PO={"facts": three, "conflicts": [{"topic": "2.recording", "quotes": [f["quote"] for f in three]}]})
    t.finish({"B02-recording": "I do not know yet"})
    t.say("Other words.\n")
    t.read()
    n = len(of(t, "recording")["options"])
    t.finish({"B02-recording": "Only Rui"})
    cases.append((n == 4 and t.line("2.recording") == f"Only Rui {day}", "open: three versions without a figure are asked again, and an answer replaces them"))

    # a pair's answer on a statement with more in it, or still open
    long = "Mechanics never add parts. Prices stay hidden. The tax office needs the history."
    old = f"{long} (the Regent, 2026-01-02)"
    new = with_words(old, "Lena adds parts. (the Regent, 2026-01-03)", "never add parts")
    cases.append((new == "Prices stay hidden. The tax office needs the history. (the Regent, 2026-01-02) Lena adds parts. (the Regent, 2026-01-03)", f"pair: only the sentence it is about is replaced {new}"))
    cases.append((with_words("By hand, never add parts", "New", "never add parts") == "By hand, never add parts New" and with_words('A. (source: `m`: "never add parts")', "New", "A.").startswith("A. (source"),
                  "pair: neither handwriting nor a source is replaced"))
    still = 'No signal. (source: `m`: "no signal") [TBD — owner: Ana] Must it work offline?'
    cases.append((with_words(still, "Yes (the Regent, 2026-01-03)") == 'No signal. (source: `m`: "no signal") Yes (the Regent, 2026-01-03) [TBD — owner: Ana] Must it work offline?', "pair: what is open stays open, behind the answer"))
    doc = put(blank, 6, "availability", with_words(still, "Yes (the Regent, 2026-01-03)"))
    q = next(q for q in m(doc)["questions"] if q["key"] == "availability")
    done = standing(land(doc, q, "Works offline", "2026-01-04", "RGN"))[0]["6.availability"]
    cases.append((q["ask"] == "Must it work offline?" and "Yes (the Regent, 2026-01-03) Works offline (the Regent, 2026-01-04)" in done, "pair: the open question is asked clean, and its answer keeps the words before it"))

    split_line = 'From Ivo. (source: `m`: "from Ivo") 600 parts. (source: `m`: "600 parts") 900 parts. (source: `m`: "900 parts") [TBD — owner: Ana] The sources say different things here. Which of the last 2 holds? (x)'
    doc = put(blank, 8, "size", with_words(split_line, "Only blue (the Regent, 2026-01-03)"))
    cases.append((statements(doc)["8.size"] == "From Ivo. Only blue (the Regent, 2026-01-03)" and in_dispute(standing(doc)[0]["8.size"]) == 2, "pair: an answer beside an open dispute stands before its versions, which are no statement yet"))
    q = open_again(8, "size", split_line, []) | {"who": "Ana"}
    cases.append(("owner: Rui]" in land(blank, q, "tbd", "2026-01-02", "Rui") and "owner: Ana]" in land(blank, q, "tbd", "2026-01-02", "RGN"), "owner: the name given wins over the one in the line"))
    settled_doc = put_log(put(blank, 8, "people", '9 users. (source: `m`: "9 users")'), "2026-01-02", "8.people", "Which?", "Both hold")
    cases.append((not [q for q in m(settled_doc, DA={"questions": [a_question("8.people")]})["questions"] if q["key"] == "people"], "later: what the log says is answered is not asked"))
    far = [{"text": "Doors are blue.", "sources": [{"ref": "a.md", "quote": "are blue and wide", "seen": True}]}]
    cases.append((known(far[0], "", '(weighed: `a.md`: "Doors and gates are")', {"a.md": "Doors and gates are blue and wide."}) is None, "later: two passages that only touch are two"))

    # what was read before
    t = Trial(tmp / "after", "It holds 600 parts. The sheet says 900 parts in May.\n", {"n.md": "The app works offline.\nThere are about forty clerks.\n"})
    t.read("n.md", DA={"facts": [a_fact("8.size", "600 parts.", "It holds 600 parts"), a_fact("8.size", "900 parts.", "The sheet says 900 parts"), a_fact("8.people", "40 clerks.", "about forty clerks", "n.md")]},
           DV={"facts": [a_fact("6.availability", "It works offline.", "The app works offline", "n.md")]})
    q = of(t, "size")
    t.finish({"B08-size": next(o["label"] for o in q["options"] if o["description"] == "900 parts.")})
    t.say("It holds 600 parts. The sheet says 900 parts in May. Blue doors.\n")
    t.read("n.md", DA={"facts": [a_fact("8.size", "600 of the parts.", "holds 600 parts"), a_fact("8.size", "900 of the parts.", "says 900 parts in May"), a_fact("8.people", "Forty clerks.", "forty clerks", "n.md")]})
    cases.append((not of(t, "size") and not of(t, "people") and "Forty" not in t.line("8.people") and sum("has read this passage" in x for x in t.m()["left"]) == 3, "later: unchanged words are not asked or written again, wherever the quote is cut"))
    t.go()
    t.say("I was wrong: it holds 600 parts after all.\n")
    (t.repo / "n.md").write_text("Nobody thinks the app works offline.\n", encoding="utf-8")
    t.read("n.md", DA={"facts": [a_fact("8.size", "600 parts.", "it holds 600 parts")]}, DV={"facts": [a_fact("6.availability", "It does not work offline.", "the app works offline", "n.md")]})
    cases.append((of(t, "size") is not None and "does not work offline" in t.line("6.availability"), "later: changed words are new, though an old quote still stands in them"))
    t.finish({"B08-size": "The briefing today"})
    t.say("Again. It holds 600 parts.\n")
    t.read("n.md", DA={"facts": [a_fact("8.size", "600 parts.", "It holds 600 parts")]})
    cases.append((of(t, "size") is not None, "later: a new message that repeats old words says them anew"))
    text = {"a.md": "Lena adds parts and removes suppliers."}
    src = a_fact("4.functions", "Lena removes suppliers.", "removes suppliers", "a.md") | {"seen": True}
    got = m(put(blank, 4, "functions", 'Lena adds parts. (source: `a.md`: "Lena adds parts and removes suppliers")'), texts=text, PO={"facts": [src]})
    cases.append((bool(got["facts"]), "later: another claim from a passage already quoted is a fact"))
    for a, b in (("Lena adds parts.", "Lena removes parts."), ("Lena approves each order above the limit.", "Ivo approves each order above the limit.")):
        got = m(PO={"facts": [a_fact("4.functions", a, "Lena should add and remove parts")]}, QA={"facts": [a_fact("4.functions", b, "Lena should add and remove parts")]})
        cases.append((b in got["facts"][0]["text"], f"merge: '{b}' is not '{a}'"))
    got, many = unquoted({"PO": {"facts": [a_fact("4.functions", "x", "Lena adds parts")]}}, t.repo, t.run, []), None
    save(t.run / "message.md", "Budget: 9000. Offline.\nLena adds parts, and no record may ever be deleted.\n")
    got, many = unquoted({"PO": {"facts": [a_fact("4.functions", "x", "Lena adds parts")]}}, t.repo, t.run, ["message"])
    cases.append(([x for _, x in got] == ["Budget: 9000.", "Offline.", "Lena adds parts, and no record may ever be deleted."], f"unused: short sentences and a sentence quoted by half are named {got}"))

    # handwriting against a source, and what a yes or a no does
    hand = blank.replace("## 8. Scale", "## 8. Scale\n\n- **size:** about 500 tools")
    fact = {"facts": [a_fact("8.size", "600 tools.", "it holds 600 tools")]}
    q = next(q for q in m(hand, DA=fact)["questions"] if q["key"] == "size")
    cases.append((standing(land(hand, q, "v0", "2026-01-02", "RGN"))[0]["8.size"] == "about 500 tools (the Regent, 2026-01-02)", "handwriting: confirmed against a source, it carries the date"))
    got = m(hand, same=["8.size"], DA=fact)
    cases.append((not [q for q in got["questions"] if q["key"] == "size" and "say different" in q["ask"]] and any("(--same)" in x for x in got["notes"]), "merge: --same against the briefing itself keeps the briefing, and says so"))
    q = next(q for q in m(hand)["questions"] if q["key"] == "size")
    gone, typed = (standing(land(hand, q, v, "2026-01-02", "Ana")) for v in ("no", "700"))
    cases.append((gone[0]["8.size"] == "[TBD — owner: Ana] About how many records does it hold?" and typed[0]["8.size"] == "700 (the Regent, 2026-01-02)" and "about 500 tools" in log_rows(land(hand, q, "no", "2026-01-02", "Ana"))[0][2],
                  "handwriting: what does not hold goes, and the log keeps it"))
    got = plan_problems(as_return({"plan": SCHEMA, "role": "DV", "facts": [a_fact("6.budget", "9000 ( the Regent, 2026-12-30)", "The list holds 600")], "questions": [], "unknowns": []}), "DV")
    cases.append((any("only the script writes" in x for _, x in got), "mark: a space after the bracket hides nothing"))
    return cases


def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        return wire.check([*document_cases(), *plan_cases(tmp), *merge_cases(), *run_cases(tmp), *later_cases(tmp), *agree_cases(tmp), *edge_cases(tmp), *round_cases(tmp), *reopened_cases(tmp)])


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else cli(sys.argv[1:]))
