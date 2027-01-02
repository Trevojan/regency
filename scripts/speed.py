#!/usr/bin/env python3
"""speed.py - the computable parts of the speed modes (library/team/SPEED_MODES.md).

A playbook step that this script refuses does not run.

  speed.py fuel [ARG ...]          the fuel the Regent declared: prints 'fuel <n>' or 'fuel all';
                                   no or bad fuel prints the one-line refusal and exits 2   (section 4)
  speed.py left [--session ID]     the fuel the newest run left here, armed or disarmed; exit 2 when disarmed: fuel arms
                                   the session the Regent declared it in, and a resume disarms it   (section 4)
  speed.py rearm ARG ...           the next packet's 'fuel' object, once the Regent declared fuel again; same refusals
  speed.py range FROM [TO]         unit ids checked against library/ids.md, in ladder order, with the
                                   modules they cover; exit 2 when an id or the order is wrong
  speed.py waves CARDS.json        the task cards in waves: every dependency in an earlier wave, at most
                                   one task per module per wave (ORCHESTRATION section 4); JSON lines   (section 5)
  speed.py packet FILE [PREVIOUS]  a fuel packet (PASS-nn.json) or a wave (WAVE-nn.json) against section 7,
                                   and against the packet before it: numbering, fuel, carried returns,
                                   applied fix notes; exit 1 on a miss
  speed.py --selftest              plant a defect per rule; exit 1 if one goes unseen

Pure standard library, Python 3.14+. Reads only; disarm(), which hook-resume.py calls, writes one mark in the run's folder.
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hook_wire as wire  # noqa: E402  (where a project keeps its runs, and the session's key)

ROOT = Path(__file__).resolve().parent.parent
IDS = ROOT / "library" / "ids.md"
MODES = {"extreme-go-horse": "kraken", "just-in-time": "jit"}
RUN = re.compile(r"^(kraken|jit)-\d{4}-\d{2}-\d{2}-\d+$")
PASS_FILE = re.compile(r"^PASS-(\d+)\.json$")
VERDICTS = ("pass", "return", "not-reviewed")
PAIRING = {"dv": "sonnet", "qa": "opus"}  # SPEED_MODES section 9, decision 2: per team, set at spawn
REFUSAL = ("Refused: extreme-go-horse burns only the fuel the Regent declares - "
           "add fuel=<n> (passes) or fuel=all.")


def grammar(name):
    """One id grammar from library/ids.md, compiled; the file is the only source."""
    text = IDS.read_text(encoding="utf-8")
    block = json.loads(re.search(r"```json\n(.*?)\n```", text, re.S).group(1))
    return re.compile(block[name]["pattern"])


def unit_key(unit):
    """Ladder order: the numbers of each segment, in position (M03.S02.T04 -> (3, 2, 4))."""
    return tuple(int(n) for n in re.findall(r"\d+", unit.split(" ")[0]))


def module_of(unit):
    return unit.split(".")[0]


# ---------- fuel -----------------------------------------------------------------------------------

def fuel(args):
    """('3' | 'all', None) or (None, refusal line)."""
    found = [a for a in args if a.lower().startswith("fuel=")]
    if not found:
        return None, REFUSAL
    if len(found) > 1:
        return None, f"Refused: fuel declared twice ({', '.join(found)}) - declare it once."
    value = found[0].split("=", 1)[1].strip().lower()
    if value == "all" or (value.isdigit() and int(value) >= 1):
        return value, None
    return None, f"Refused: '{found[0]}' is not fuel - use fuel=<n> with n of 1 or more, or fuel=all."


def session(given=None):
    """This session's id as the hooks key it; '' where Claude Code names none, which arms nothing."""
    sid = given or os.environ.get("CLAUDE_CODE_SESSION_ID")
    return wire.session_key({"session_id": sid}) if sid else ""


def mark(folder, n):
    """The file that says the fuel left after pass n was disarmed by a resume."""
    return Path(folder) / f"DISARMED-{n:02d}.json"


def newest(vdir):
    """(folder, n, PASS-<n>.json) of the newest extreme-go-horse run's last packet, or None."""
    speed = Path(vdir) / "speed" if vdir else None
    runs = [p for p in speed.iterdir() if p.is_dir() and RUN.match(p.name) and p.name.startswith("kraken-")] \
        if speed and speed.is_dir() else []
    if not runs:
        return None
    folder = max(runs, key=lambda p: [int(x) for x in p.name.split("-")[1:]])
    passes = sorted((int(m.group(1)), p) for p in folder.iterdir() if (m := PASS_FILE.match(p.name)))
    return (folder, *passes[-1]) if passes else None


def standing(vdir, sid, spent=False):
    """The fuel that run left, or None when it left none (no run, its range built, or its fuel spent unless asked for):
    {run, folder, pass, packet, left, armed, why}. An unreadable packet is never armed."""
    last = newest(vdir)
    if not last:
        return None
    folder, n, path = last
    out = {"run": folder.name, "folder": folder, "pass": n, "packet": None, "left": "unknown", "armed": False}
    try:
        pk = load(path)
        fu = pk["fuel"]
        declared = str(fu["declared"])
        left = "all" if declared == "all" else int(declared) - int(fu["used"])
    except (OSError, ValueError, KeyError, TypeError):
        return out | {"why": f"{path.name} cannot be read"}
    if pk.get("stopped") == "built" or (left != "all" and left < 1 and not spent):
        return None
    out |= {"packet": pk, "left": left}
    if mark(folder, n).is_file():
        return out | {"why": "the session was resumed"}
    if not sid or fu.get("session") != sid:
        return out | {"why": "declared in another session" if sid else "this session has no id"}
    return out | {"armed": True, "why": "declared in this session"}


def standing_line(st):
    return f"fuel: {st['left']} left, {'armed' if st['armed'] else 'disarmed'} ({st['run']}, pass {st['pass']})"


def disarm(vdir, sid):
    """A resumed session keeps its id, so the id alone would keep the fuel armed: leave a mark beside the packet, once."""
    st = standing(vdir, sid)
    if st and st["armed"]:
        wire.atomic_write(mark(st["folder"], st["pass"]), json.dumps({"session": sid, "at": wire.now()}) + "\n")


def rearm(args, st, sid):
    """(the next packet's fuel object, None) or (None, refusal line): n more passes on top of those already used."""
    value, refusal = fuel(args)
    if refusal:
        return None, refusal
    if not sid:
        return None, "Refused: this session has no id (CLAUDE_CODE_SESSION_ID), so no fuel can be armed in it."
    if not st or not st["packet"]:
        return None, "Refused: no run here is left to re-arm - open a new run with the fuel declared."
    used = st["packet"]["fuel"]["used"]
    return {"declared": refuelled(value, used), "used": used + 1, "session": sid, "rearmed": f"fuel={value}"}, None


def refuelled(value, used):
    return "all" if value == "all" else str(used + int(value))


# ---------- range ----------------------------------------------------------------------------------

def unit_range(first, last=None):
    """(summary, problems) for a range of unit ids."""
    pat = grammar("unit")
    problems = [f"'{u}' is not a unit id (library/ids.md)" for u in (first, last) if u is not None and not pat.match(u)]
    if problems:
        return None, problems
    if last is not None and unit_key(last) < unit_key(first):
        return None, [f"'{last}' comes before '{first}' in the ladder"]
    mods = sorted({module_of(first), module_of(last or first)}, key=unit_key)
    if len(mods) == 2:
        lo, hi = unit_key(mods[0])[0], unit_key(mods[1])[0]
        mods = [f"M{n:02d}" for n in range(lo, hi + 1)]
    return {"from": first, "to": last or first, "modules": mods}, []


# ---------- waves ----------------------------------------------------------------------------------

def waves(cards):
    """([[unit, ...], ...], problems): dependency layers, one task per module per wave, ladder order inside."""
    pat = grammar("unit")
    problems, byunit, files = [], {}, {}
    for c in cards:
        u = c.get("unit", "")
        if not pat.match(u):
            problems.append(f"card '{u}': not a unit id")
            continue
        if u in byunit:
            problems.append(f"card '{u}': twice")
        byunit[u] = c
        f = c.get("file")
        if not f:
            problems.append(f"card '{u}': no file (one task, one file)")
        elif f in files:
            problems.append(f"cards '{files[f]}' and '{u}': the same file {f} (one task, one file)")
        else:
            files[f] = u
    for u, c in byunit.items():
        for d in c.get("depends_on", []):
            if d not in byunit:
                problems.append(f"card '{u}': depends on '{d}', which has no card")
    if problems:
        return [], problems
    done, out = set(), []
    left = sorted(byunit, key=unit_key)
    while left:
        ready = [u for u in left if all(d in done for d in byunit[u].get("depends_on", []))]
        if not ready:
            return out, [f"a dependency cycle among: {', '.join(left)}"]
        wave, mods = [], set()
        for u in ready:
            if module_of(u) not in mods:
                wave.append(u)
                mods.add(module_of(u))
        out.append(wave)
        done.update(wave)
        left = [u for u in left if u not in done]
    return out, []


# ---------- packets --------------------------------------------------------------------------------

def check_packet(pk, prev=None, disarmed=False):
    """[miss, ...] for one fuel packet or wave against SPEED_MODES section 7 (and the one before it, whose fuel a resume
    may have disarmed)."""
    m = []
    unit_pat = grammar("unit")
    fx_pat = grammar("fix-note")
    if pk.get("packet") != 1:
        m.append("packet: must be 1 (the format version)")
    mode = pk.get("mode")
    if mode not in MODES:
        return m + [f"mode: {mode!r} is not a speed mode with packets ({', '.join(MODES)})"]
    run = str(pk.get("run", ""))
    if not RUN.match(run) or run.split("-")[0] != MODES[mode]:
        m.append(f"run: {run!r} is not '{MODES[mode]}-YYYY-MM-DD-n'")
    counter = "pass" if mode == "extreme-go-horse" else "wave"
    n = pk.get(counter)
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        m.append(f"{counter}: a whole number from 1")
        n = None
    if prev is not None:
        if prev.get("run") != run:
            m.append(f"previous packet is from run {prev.get('run')!r}, not {run!r}")
        if n is not None and prev.get(counter) != n - 1:
            m.append(f"{counter}: {n} does not follow the previous {prev.get(counter)}")
    if mode == "extreme-go-horse":
        m += check_kraken(pk, prev, n, unit_pat) + check_fuel_session(pk, prev, disarmed)
    else:
        m += check_wave(pk, prev, n, unit_pat, fx_pat)
    return m


def check_fuel_session(pk, prev, disarmed):
    """Who armed the fuel: the session it was declared in, or the Regent's new word (fuel.rearmed) for this one."""
    m = []
    fu = pk.get("fuel") or {}
    sid, word = fu.get("session"), fu.get("rearmed")
    if not sid or not isinstance(sid, str):
        m.append("fuel.session: the id of the session the Regent declared the fuel in")
    if pk.get("stopped") not in (None, "built"):
        m.append("stopped: 'built' (the range is built) or absent")
    if pk.get("stopped") == "built" and pk.get("returns"):
        m.append("stopped: a range with a return left is not built")
    value = None
    if word is not None:
        value, refusal = fuel([str(word)])
        if refusal:
            m.append(f"fuel.rearmed: {word!r} is not the Regent's fuel=<n> or fuel=all")
    if prev is None:
        return m
    before = prev.get("fuel") or {}
    if word is None:
        if disarmed or sid != before.get("session"):
            m.append("fuel: left by another or a resumed session, so disarmed; the Regent re-arms it (speed.py rearm fuel=<n>)")
        elif str(fu.get("declared")) != str(before.get("declared")):
            m.append(f"fuel.declared: {before.get('declared')} became {fu.get('declared')} with no fuel.rearmed")
    elif value and isinstance(before.get("used"), int) and str(fu.get("declared")) != refuelled(value, before["used"]):
        m.append(f"fuel.declared: {word} after {before['used']} used is {refuelled(value, before['used'])}, not {fu.get('declared')}")
    return m


def check_kraken(pk, prev, n, unit_pat):
    m = []
    fu = pk.get("fuel") or {}
    declared, used = str(fu.get("declared", "")), fu.get("used")
    if declared != "all" and not (declared.isdigit() and int(declared) >= 1):
        m.append(f"fuel.declared: {declared!r} is neither a whole number nor 'all'")
    if n is not None and used != n:
        m.append(f"fuel.used: {used!r} must equal the pass number {n}")
    if declared.isdigit() and isinstance(used, int) and used > int(declared):
        m.append(f"fuel.used: {used} passes exceed the declared fuel {declared}")
    teams = pk.get("teams") or {}
    if not teams or set(teams) - {"A", "B"}:
        m.append("teams: A, or A and B")
    seen = {}
    for name, t in teams.items():
        for s in t.get("span") or []:
            if not unit_pat.match(s):
                m.append(f"teams.{name}.span: '{s}' is not a unit id")
            mod = module_of(s)
            if mod in seen and seen[mod] != name:
                m.append(f"teams: module {mod} in span {seen[mod]} and span {name} (one agent per module)")
            seen[mod] = name
        for role, model in PAIRING.items():
            got = (t.get("models") or {}).get(role)
            if got != model:
                m.append(f"teams.{name}.models.{role}: {got!r}, the pairing is {model} (SPEED_MODES section 9)")
    for i, t in enumerate(pk.get("tasks") or []):
        where = f"tasks[{i}] {t.get('unit', '?')}"
        if not unit_pat.match(t.get("unit", "")):
            m.append(f"{where}: not a unit id")
        if t.get("team") not in teams:
            m.append(f"{where}: team {t.get('team')!r} is not in the packet")
        if t.get("gate") not in ("green", "red"):
            m.append(f"{where}: gate is green or red")
        if t.get("verdict") not in VERDICTS:
            m.append(f"{where}: verdict is one of {', '.join(VERDICTS)}")
        if t.get("gate") == "red" and t.get("verdict") == "pass":
            m.append(f"{where}: a red gate is never a pass")
        if t.get("ledger") == "done":
            m.append(f"{where}: ledger never 'done' (T5)")
    returns = pk.get("returns") or []
    escal = pk.get("escalations") or []
    for i, r in enumerate(returns):
        where = f"returns[{i}] {r.get('unit', '?')}"
        if not unit_pat.match(r.get("unit", "")):
            m.append(f"{where}: not a unit id")
        if r.get("attempts") not in (1, 2):
            m.append(f"{where}: attempts {r.get('attempts')!r}; a third failure is an escalation, never a carried return (T4)")
        if not r.get("artefact"):
            m.append(f"{where}: names no artefact (the bug report or gate log, as written)")
        if not r.get("key"):
            m.append(f"{where}: no key")
    for i, e in enumerate(escal):
        where = f"escalations[{i}] {e.get('unit', '?')}"
        if not isinstance(e.get("attempts"), int) or e.get("attempts") < 3:
            m.append(f"{where}: an escalation follows the third failure (T4)")
        if e.get("to") != "RGN":
            m.append(f"{where}: goes to RGN")
    both = {r.get("unit") for r in returns} & {e.get("unit") for e in escal}
    for u in sorted(x for x in both if x):
        m.append(f"{u}: both carried and escalated")
    if prev is not None:
        fixed = {t.get("unit") for t in pk.get("tasks") or [] if t.get("verdict") == "pass"}
        now = {r.get("unit"): r.get("attempts") for r in returns}
        up = {e.get("unit") for e in escal}
        for r in prev.get("returns") or []:
            u, a = r.get("unit"), r.get("attempts")
            if u in fixed or u in up:
                continue
            if u in now:
                if isinstance(a, int) and now[u] != a + 1:
                    m.append(f"{u}: attempts {now[u]} after {a} (one more per pass)")
                continue
            m.append(f"{u}: the return from pass {prev.get('pass')} was dropped (fix it first, carry it, or escalate it)")
    return m


def check_wave(pk, prev, n, unit_pat, fx_pat):
    m = []
    units = pk.get("units") or []
    if not units:
        m.append("units: a wave drafts at least one unit")
    mods = {}
    for i, u in enumerate(units):
        uid = u.get("unit", "")
        if not unit_pat.match(uid):
            m.append(f"units[{i}]: '{uid}' is not a unit id")
            continue
        if u.get("ledger") != "draft":
            m.append(f"units[{i}] {uid}: ledger is 'draft' (DRAFT/UNVERIFIED until a team pass verifies it)")
        if not u.get("file"):
            m.append(f"units[{i}] {uid}: no file")
        mod = module_of(uid)
        if mod in mods:
            m.append(f"units: {mods[mod]} and {uid} in one wave (one task per module per wave)")
        mods[mod] = uid
    gate = pk.get("gate") or {}
    for k in ("builds", "runs", "contract"):
        if not isinstance(gate.get(k), bool):
            m.append(f"gate.{k}: true or false")
    if gate.get("accepted"):
        m.append("gate: the QA gates and never accepts (T5)")
    for fx in pk.get("fix_notes") or []:
        fid = fx.get("id", "") if isinstance(fx, dict) else str(fx)
        if not fx_pat.match(fid) or (n is not None and fid.split("-")[1] != str(n)):
            m.append(f"fix_notes: '{fid}' is not FX-{n}-<n>")
    if prev is not None:
        owed = [fx.get("id") if isinstance(fx, dict) else fx for fx in prev.get("fix_notes") or []]
        applied = set(pk.get("applied_fix_notes") or [])
        for fid in owed:
            if fid not in applied:
                m.append(f"applied_fix_notes: {fid} from wave {prev.get('wave')} not applied (fix notes go first)")
    return m


# ---------- selftest -------------------------------------------------------------------------------

def selftest():
    cases = []
    ok = lambda cond, name: cases.append((bool(cond), name))  # noqa: E731

    ok(fuel(["M01", "fuel=3"]) == ("3", None), "fuel=3 is three passes")
    ok(fuel(["fuel=ALL"]) == ("all", None), "fuel=all")
    ok(fuel(["M01.S01.T01"])[1] == REFUSAL, "no fuel: the one-line refusal")
    ok(fuel(["fuel=0"])[0] is None, "fuel=0 refused")
    ok(fuel(["fuel=lots"])[0] is None, "fuel=lots refused")
    ok(fuel(["fuel=2", "fuel=3"])[0] is None, "fuel declared twice refused")

    r, p = unit_range("M01.S01.T01", "M03.S06.T09")
    ok(not p and r["modules"] == ["M01", "M02", "M03"], f"a range covers its modules: {r}")
    ok(unit_range("M03.S01.T01", "M01.S01.T01")[1], "a range backwards is refused")
    ok(unit_range("M1.S1.T1")[1], "a malformed id is refused")
    ok(not unit_range("M02")[1], "one module is a range")

    cards = [{"unit": "M01.S01.T01", "file": "a.py"},
             {"unit": "M01.S01.T02", "file": "b.py", "depends_on": ["M01.S01.T01"]},
             {"unit": "M02.S01.T01", "file": "c.py"},
             {"unit": "M02.S01.T02", "file": "d.py", "depends_on": ["M01.S01.T01"]},
             {"unit": "M01.S02.T01", "file": "e.py"}]
    w, p = waves(cards)
    ok(not p and w[0] == ["M01.S01.T01", "M02.S01.T01"], f"wave 1: independent, one per module: {w}")
    ok(all(len({module_of(u) for u in x}) == len(x) for x in w), "never two tasks of one module in a wave")
    pos = {u: i for i, x in enumerate(w) for u in x}
    ok(all(pos[d] < pos[c["unit"]] for c in cards for d in c.get("depends_on", [])), "every dependency in an earlier wave")
    ok(sum(len(x) for x in w) == 5, "every card drafted once")
    ok(waves(cards + [{"unit": "M03.S01.T01", "file": "a.py"}])[1], "two cards on one file refused")
    ok(waves([{"unit": "M01.S01.T01", "file": "a", "depends_on": ["M01.S01.T02"]},
              {"unit": "M01.S01.T02", "file": "b", "depends_on": ["M01.S01.T01"]}])[1], "a cycle is named")
    ok(waves([{"unit": "M01.S01.T01", "file": "a", "depends_on": ["M09.S01.T01"]}])[1], "a dependency with no card")

    p1 = {"packet": 1, "mode": "extreme-go-horse", "run": "kraken-2026-10-28-1", "pass": 1,
          "fuel": {"declared": "3", "used": 1, "session": "s1"}, "range": {"from": "M01.S01.T01", "to": "M02.S01.T05"},
          "teams": {"A": {"span": ["M01"], "models": {"dv": "sonnet", "qa": "opus"}},
                    "B": {"span": ["M02"], "models": {"dv": "sonnet", "qa": "opus"}}},
          "tasks": [{"unit": "M01.S01.T01", "team": "A", "gate": "green", "verdict": "pass", "ledger": "review"},
                    {"unit": "M02.S01.T01", "team": "B", "gate": "green", "verdict": "return", "ledger": "ongoing"},
                    {"unit": "M02.S01.T02", "team": "B", "gate": "red", "verdict": "not-reviewed", "ledger": "ongoing"}],
          "returns": [{"unit": "M02.S01.T01", "team": "B", "from": "QA", "key": "defect-a", "attempts": 1, "artefact": "r/1.md"},
                      {"unit": "M02.S01.T02", "team": "B", "from": "gate", "key": "gate-red", "attempts": 1, "artefact": "r/2.log"}],
          "escalations": [], "seam": {"findings": []}}
    ok(check_packet(p1) == [], f"a sound first packet holds: {check_packet(p1)}")
    p2 = json.loads(json.dumps(p1))
    p2.update(**{"pass": 2, "fuel": {"declared": "3", "used": 2, "session": "s1"}})
    p2["tasks"] = [{"unit": "M02.S01.T01", "team": "B", "gate": "green", "verdict": "pass", "ledger": "review"}]
    p2["returns"] = [{"unit": "M02.S01.T02", "team": "B", "from": "gate", "key": "gate-red", "attempts": 2, "artefact": "r/3.log"}]
    ok(check_packet(p2, p1) == [], f"a sound second packet holds: {check_packet(p2, p1)}")

    def miss(fn, text, base=p1, prev=None):
        pk = json.loads(json.dumps(base))
        fn(pk)
        found = check_packet(pk, prev)
        ok(any(text in x for x in found), f"planted: {text} -> {found[:2]}")

    miss(lambda k: k.update(mode="lazy"), "not a speed mode")
    miss(lambda k: k.update(run="jit-2026-10-28-1"), "is not 'kraken-")
    miss(lambda k: k["fuel"].update(declared="lots"), "neither a whole number")
    miss(lambda k: k["fuel"].update(used=2), "must equal the pass number")
    miss(lambda k: (k.update(**{"pass": 4}), k["fuel"].update(used=4)), "exceed the declared fuel")
    miss(lambda k: k["teams"]["B"].update(span=["M01"]), "one agent per module")
    miss(lambda k: k["teams"]["A"]["models"].update(dv="haiku"), "the pairing is sonnet")
    miss(lambda k: k["teams"]["B"]["models"].update(qa="sonnet"), "the pairing is opus")
    miss(lambda k: k["tasks"][2].update(verdict="pass"), "a red gate is never a pass")
    miss(lambda k: k["tasks"][0].update(ledger="done"), "never 'done'")
    miss(lambda k: k["tasks"][0].update(verdict="approved"), "verdict is one of")
    miss(lambda k: k["returns"][0].update(attempts=3), "a third failure is an escalation")
    miss(lambda k: k["returns"][0].update(artefact=""), "names no artefact")
    miss(lambda k: k["escalations"].append({"unit": "M02.S01.T01", "attempts": 3, "to": "RGN"}), "both carried and escalated")
    miss(lambda k: k["escalations"].append({"unit": "M02.S01.T09", "attempts": 2, "to": "RGN"}), "follows the third failure")
    miss(lambda k: k.update(returns=[]), "was dropped", base=p2, prev=p1)
    miss(lambda k: k["returns"][0].update(attempts=1), "one more per pass", base=p2, prev=p1)
    miss(lambda k: k.update(**{"pass": 3}), "does not follow", base=p2, prev=p1)

    miss(lambda k: k["fuel"].pop("session"), "fuel.session")
    miss(lambda k: k["fuel"].update(session="s2"), "so disarmed", base=p2, prev=p1)
    miss(lambda k: k["fuel"].update(declared="9"), "with no fuel.rearmed", base=p2, prev=p1)
    miss(lambda k: k["fuel"].update(session="s2", rearmed="fuel=lots"), "is not the Regent's", base=p2, prev=p1)
    miss(lambda k: k["fuel"].update(session="s2", rearmed="fuel=2", declared="9"), "after 1 used is 3", base=p2, prev=p1)
    miss(lambda k: k.update(stopped="tired"), "'built' (the range is built) or absent")
    miss(lambda k: k.update(stopped="built"), "a return left is not built")
    ok(any("so disarmed" in x for x in check_packet(p2, p1, disarmed=True)), "the same session, resumed: the fuel is disarmed")
    old = json.loads(json.dumps(p1))
    old["fuel"].pop("session")
    ok(any("so disarmed" in x for x in check_packet(p2, old)), "a packet that names no session arms nobody")
    fuel_cases(ok, p1, p2)

    w1 = {"packet": 1, "mode": "just-in-time", "run": "jit-2026-10-28-1", "wave": 1,
          "units": [{"unit": "M01.S01.T01", "file": "a.py", "ledger": "draft"},
                    {"unit": "M02.S01.T01", "file": "c.py", "ledger": "draft"}],
          "gate": {"builds": True, "runs": True, "contract": False},
          "fix_notes": [{"id": "FX-1-1", "note": "Money is decimal in the contract"}], "applied_fix_notes": []}
    ok(check_packet(w1) == [], f"a sound wave holds: {check_packet(w1)}")
    w2 = json.loads(json.dumps(w1))
    w2.update(wave=2, units=[{"unit": "M01.S01.T02", "file": "b.py", "ledger": "draft"}], fix_notes=[],
              applied_fix_notes=["FX-1-1"], gate={"builds": True, "runs": True, "contract": True})
    ok(check_packet(w2, w1) == [], f"a sound second wave holds: {check_packet(w2, w1)}")
    miss(lambda k: k["units"][0].update(ledger="review"), "ledger is 'draft'", base=w1)
    miss(lambda k: k["units"].append({"unit": "M01.S01.T02", "file": "b.py", "ledger": "draft"}), "one task per module per wave", base=w1)
    miss(lambda k: k["gate"].update(runs="yes"), "gate.runs", base=w1)
    miss(lambda k: k["gate"].update(accepted=True), "never accepts", base=w1)
    miss(lambda k: k.update(fix_notes=["FX-3-1"]), "is not FX-1-", base=w1)
    miss(lambda k: k.update(applied_fix_notes=[]), "not applied", base=w2, prev=w1)

    sys.path.insert(0, str(ROOT / "scripts"))
    import returns  # the stage shapes live in packets.md section 4; the doctrine names them
    doctrine = (ROOT / "library" / "team" / "SPEED_MODES.md").read_text(encoding="utf-8")
    named = set(re.findall(r"`((?:po|dv|qa|da)\.[a-z]+)`", doctrine.split("## 3.")[0]))
    shapes = set(returns.load_shapes()["stages"])
    ok(named and named <= shapes, f"every stage SPEED_MODES section 2 names has a shape in packets.md: {sorted(named - shapes)}")

    bad = [name for good, name in cases if not good]
    for name in bad:
        print("MISS", name)
    print(f"speed selftest: {len(cases) - len(bad)}/{len(cases)} ok")
    return 1 if bad else 0


def fuel_cases(ok, p1, p2):
    """Fuel on disk, read back by the session that declared it, by another, and by the same one after a resume."""
    with tempfile.TemporaryDirectory() as tmp:
        vdir = Path(tmp)
        ok(standing(None, "s1") is None and standing(vdir, "s1") is None, "no run: no fuel to speak of")
        disarm(vdir, "s1")
        folder = vdir / "speed" / p1["run"]
        folder.mkdir(parents=True)
        ok(standing(vdir, "s1") is None, "a run with no packet yet left nothing")

        def put(pk, at=folder):
            (at / f"PASS-{pk['pass']:02d}.json").write_text(json.dumps(pk), encoding="utf-8")

        put(p1)
        st = standing(vdir, "s1")
        ok(st["armed"] and st["left"] == 2, f"the declaring session reads its fuel armed: {standing_line(st)}")
        ok(not standing(vdir, "s2")["armed"] and not standing(vdir, "")["armed"], "another session, or one with no id, reads it disarmed")
        disarm(vdir, "s2")
        ok(not mark(folder, 1).exists(), "another session's resume marks nothing: that fuel is disarmed already")
        disarm(vdir, "s1")
        st = standing(vdir, "s1")
        ok(mark(folder, 1).is_file() and not st["armed"] and "2 left, disarmed" in standing_line(st), "the same session, resumed, reads it disarmed")
        ok(rearm([], st, "s1")[1] == REFUSAL and rearm(["fuel=1"], st, "")[1] and rearm(["fuel=1"], None, "s1")[1],
           "no fuel, no session id or no run: nothing is re-armed")
        obj, _ = rearm(["fuel=4"], st, "s1")
        ok(obj == {"declared": "5", "used": 2, "session": "s1", "rearmed": "fuel=4"}, f"fuel=4 after one pass is four more: {obj}")
        ok(rearm(["fuel=all"], st, "s1")[0]["declared"] == "all", "fuel=all re-arms without a count")
        nxt = json.loads(json.dumps(p2)) | {"fuel": obj}
        ok(check_packet(nxt, p1, disarmed=True) == [], f"the re-armed packet holds: {check_packet(nxt, p1, disarmed=True)}")
        put(nxt)
        st = standing(vdir, "s1")
        ok(st["armed"] and st["left"] == 3, "the mark belongs to its pass: the re-armed packet is armed")
        put(nxt | {"stopped": "built", "returns": []})
        ok(standing(vdir, "s1") is None, "a built range leaves no fuel")
        put(nxt | {"fuel": {"declared": "2", "used": 2, "session": "s1"}})
        ok(standing(vdir, "s1") is None, "spent fuel is no fuel")
        obj, _ = rearm(["fuel=2"], standing(vdir, "s1", spent=True), "s1")
        ok(obj and obj["declared"] == "4" and obj["used"] == 3, f"but the Regent may add fuel to a run that spent it: {obj}")
        later = folder.with_name("kraken-2026-10-28-10")
        later.mkdir()
        (later / "PASS-01.json").write_text("{", encoding="utf-8")
        st = standing(vdir, "s1")
        ok(st["run"].endswith("-10") and not st["armed"], "the newest run counts (10 after 1), and an unreadable packet arms nobody")
        ok(rearm(["fuel=1"], st, "s1")[1], "nor is it re-armed")


# ---------- command line ---------------------------------------------------------------------------

def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "--selftest":
        return selftest()
    if cmd == "fuel":
        value, refusal = fuel(rest)
        print(f"fuel {value}" if value else refusal)
        return 0 if value else 2
    if cmd in ("left", "rearm"):
        given = None
        if "--session" in rest:
            at = rest.index("--session")
            given = (rest[at + 1:at + 2] or [None])[0]
            del rest[at:at + 2]
        sid = session(given)
        st = standing(wire.virtual_dir(wire.repo_root(Path.cwd())), sid, spent=cmd == "rearm")
        if cmd == "rearm":
            obj, refusal = rearm(rest, st, sid)
            print(json.dumps(obj) if obj else refusal)
            return 0 if obj else 2
        if not rest:
            print(f"{standing_line(st)}: {st['why']}" if st else "fuel: none left by a run here")
            if st and not st["armed"]:
                print("Refused: only the Regent re-arms it, with fuel=<n> (passes) or fuel=all in this session.")
            return 2 if st and not st["armed"] else 0
    if cmd == "range" and 1 <= len(rest) <= 2:
        r, problems = unit_range(*rest)
        for p in problems:
            print("FAIL", p)
        if r:
            print(f"range {r['from']} -> {r['to']}   modules: {' '.join(r['modules'])}")
        return 2 if problems else 0
    if cmd == "waves" and len(rest) == 1:
        data = load(rest[0])
        out, problems = waves(data.get("cards", data) if isinstance(data, dict) else data)
        for p in problems:
            print("FAIL", p)
        for i, w in enumerate(out, 1):
            print(json.dumps({"wave": i, "units": w}))
        return 1 if problems else 0
    if cmd == "packet" and 1 <= len(rest) <= 2:
        pk = load(rest[0])
        prev = load(rest[1]) if len(rest) == 2 else None
        found = check_packet(pk, prev, bool(prev) and (Path(rest[1]).parent / Path(rest[1]).name.replace("PASS-", "DISARMED-")).is_file()
                             and Path(rest[1]).name.startswith("PASS-"))
        for x in found:
            print("MISS", x)
        print(f"packet {rest[0]}: {'holds' if not found else f'{len(found)} miss(es)'}")
        return 1 if found else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
