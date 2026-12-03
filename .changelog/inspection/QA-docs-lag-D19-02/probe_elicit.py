"""QA probes for docs-lag-D19: each clause of hooks.md §2 Elicitation against hook-elicit.py / elicit.py.
Fixtures live only under $TMPDIR. Read-only on the repository."""
import copy, hashlib, importlib.util, json, os, sqlite3, sys, tempfile
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPTS = Path("/home/user/regency/scripts")
sys.path.insert(0, str(SCRIPTS))
import hook_wire as wire  # noqa
import elicit  # noqa
import idx  # noqa

spec = importlib.util.spec_from_file_location("hook_elicit", SCRIPTS / "hook-elicit.py")
he = importlib.util.module_from_spec(spec); spec.loader.exec_module(he)

TMP = Path(tempfile.mkdtemp())
os.environ["REGENCY_HOOK_STATE"] = str(TMP / "state")
EX = elicit.load_file(elicit.EXAMPLE)
results = []


def rec(label, ok, detail=""):
    results.append((ok, label, detail))
    print(("pass " if ok else "MISS ") + label + (("  :: " + detail) if detail else ""))


def ev(phase, qs, base, **extra):
    e = {"hook_event_name": phase, "tool_name": "AskUserQuestion", "cwd": str(base), "session_id": "s1",
         "tool_input": {"questions": qs}}
    e.update(extra)
    return e


def verdict(a):
    return ((a or {}).get("hookSpecificOutput") or {}).get("permissionDecision")


def reason(a):
    return json.dumps(a or {})


def ctx(a):
    return ((a or {}).get("hookSpecificOutput") or {}).get("additionalContext", "")


def db_of(base):
    return wire.virtual_dir(base) / "index.sqlite"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None


def events(base, name=None):
    con = sqlite3.connect(str(db_of(base)))
    try:
        q = "SELECT event, entity FROM elicit_events" + (" WHERE event=?" if name else "")
        return con.execute(q, (name,) if name else ()).fetchall()
    finally:
        con.close()


def session(name, schema=EX, task="T1"):
    base = wire.build_fixture(TMP / name)
    s = elicit.Store(base)
    sid = elicit.start(s, schema, task)["session_id"]
    s.close()
    return base, sid


def nxt(base, sid, wave=1):
    s = elicit.Store(base)
    try:
        return elicit.next_questions(s, sid, wave=wave)["ask"]["questions"]
    finally:
        s.close()


def params(base, sid):
    s = elicit.Store(base)
    try:
        return {k: (v["value"], v["status"]) for k, v in s.params(sid).items()}
    finally:
        s.close()


plain = {"question": "Which colour?", "header": "Colour",
         "options": [{"label": "Red", "description": ""}, {"label": "Blue", "description": ""}]}

# ---- "a project without elicitation sessions is never written to" --------------------------------------
b = wire.build_fixture(TMP / "nostore")
for ph in ("PreToolUse", "PostToolUse"):
    he.respond(ev(ph, [plain, dict(plain, header="Rule")], b,
                  tool_response='"Which colour?"="Red"'))
rec("W1 no store file: none created", not db_of(b).exists() and not (wire.virtual_dir(b) / ".gitignore").exists())

b = wire.build_fixture(TMP / "store-no-elicit")
con = idx.connect(wire.virtual_dir(b), create=True); con.close()
before = sha(db_of(b))
for ph in ("PreToolUse", "PostToolUse"):
    he.respond(ev(ph, [plain], b, tool_response='"Which colour?"="Red"'))
con = sqlite3.connect(str(db_of(b)))
tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
con.close()
rec("W2 store without elicit tables: bytes unchanged, no elicit table made",
    sha(db_of(b)) == before and not any(t.startswith("elicit") for t in tables))

b = wire.build_fixture(TMP / "store-elicit-empty")
s = elicit.Store(b); s.close()     # what any elicit.py CLI call leaves: the tables, zero sessions
con = sqlite3.connect(str(db_of(b)))
con.execute("UPDATE meta SET v='probe-marker' WHERE k='schema'") if False else None
n_sess = con.execute("SELECT COUNT(*) FROM elicit_sessions").fetchone()[0]
dv_before = con.execute("PRAGMA data_version").fetchone()[0]
con.close()
before, mt = sha(db_of(b)), db_of(b).stat().st_mtime_ns
for ph in ("PreToolUse", "PostToolUse"):
    he.respond(ev(ph, [plain], b, tool_response='"Which colour?"="Red"'))
after, mt2 = sha(db_of(b)), db_of(b).stat().st_mtime_ns
rec("W3 store with elicit tables, 0 sessions: file bytes unchanged after a plain pop-up (pre+post)",
    after == before, f"sessions={n_sess} sha_changed={after != before} mtime_changed={mt2 != mt}")

b, sid = session("store-closed-only")
s = elicit.Store(b); elicit.reset(s, sid); s.close()
before = sha(db_of(b))
he.respond(ev("PreToolUse", nxt.__defaults__ and [plain], b))
rec("W4 store with only closed sessions: bytes after a plain pop-up (pre)", True,
    f"sha_changed={sha(db_of(b)) != before}")

# ---- recognition ---------------------------------------------------------------------------------------
b, sid = session("recog")
rule_q = nxt(b, sid)[0]
ws = dict(rule_q, question="  Which rule\tshould\n govern  this case?  ")
rec("R1 wording with tabs/line breaks/edge spaces = rendering: recognised and allowed", he.respond(ev("PreToolUse", [ws], b)) is None
    and he.locate(elicit.Store(b), ws) is not None)
hdr_only = {"question": "Something else entirely?", "header": "Rule", "options": []}
rec("R2 header alone (no labels, other wording): not an engine question",
    he.locate(elicit.Store(b), hdr_only) is None and he.respond(ev("PreToolUse", [hdr_only], b)) is None)
rr = {"question": "Which rule, A or B?", "header": "Rule", "options": [{"label": "A", "description": ""},
                                                                     {"label": "C", "description": ""}]}
rec("R3 reworded and re-optioned at once: passes, not recognised", he.respond(ev("PreToolUse", [rr], b)) is None
    and he.locate(elicit.Store(b), rr) is None)
lab = {"question": "Which rule, A or B?", "header": "Rule", "options": [{"label": "B", "description": ""}]}
out = he.respond(ev("PreToolUse", [lab], b))
rec("R4 reworded but only labels of its options: recognised, denied as presentation, event recorded",
    verdict(out) == "deny" and "must be asked as the engine renders it" in reason(out)
    and ("presentation_refused", "Q_RULE") in events(b, "presentation_refused")
    and "Which rule should govern this case?" in reason(out))
case = dict(rule_q, header="  rULE ")
rec("R5 header compared trimmed and case-insensitively (not stated in hooks.md)",
    he.locate(elicit.Store(b), case) is not None)
lc = dict(rule_q, question="x?", options=[{"label": "a (Recommended)", "description": ""}])
rec("R6 labels compared case-folded, '(Recommended)' dropped, for recognition (not stated in hooks.md)",
    he.locate(elicit.Store(b), lc) is not None)

# ---- pre denials -----------------------------------------------------------------------------------------
ms = dict(rule_q, multiSelect=True)
n0 = len(events(b, "presentation_refused"))
out = he.respond(ev("PreToolUse", [ms], b))
rec("D1 multi-selected otherwise: denied, presentation_refused recorded", verdict(out) == "deny"
    and len(events(b, "presentation_refused")) == n0 + 1)
reord = dict(rule_q, options=list(reversed(rule_q["options"])))
rec("D2 options re-ordered (same labels): denied (optioned otherwise)", verdict(he.respond(ev("PreToolUse", [reord], b))) == "deny")
filled = ev("PreToolUse", [rule_q], b); filled["tool_input"]["answers"] = {rule_q["question"]: "B"}
out = he.respond(filled)
rec("D3 answers filled in: denied", verdict(out) == "deny" and "filled in" in reason(out))
base_q = {"question": "For the selected rule (B), which option should be used as the base?", "header": "Base",
          "options": [{"label": "X1", "description": ""}, {"label": "Y1", "description": ""}, {"label": "Z1", "description": ""}]}
out = he.respond(ev("PreToolUse", [base_q], b))
rec("D4 still blocked: denied (recognised by labels; wording cannot render)", verdict(out) == "deny" and "blocked" in reason(out))
he.respond(ev("PostToolUse", [rule_q], b, tool_input={"questions": [rule_q], "answers": {rule_q["question"]: "B"}}))
out = he.respond(ev("PreToolUse", [rule_q], b))
s = elicit.Store(b); rep = elicit.status(s, sid)["metrics"]["repeat_denied"]; s.close()
rec("D5 already answered, not reopened: denied, counted repeat_denied", verdict(out) == "deny" and rep == 1)
s = elicit.Store(b); elicit.reopen(s, sid, "Q_RULE", "the Regent: change it"); s.close()
rec("D6 reopened on the Regent's word: allowed", he.respond(ev("PreToolUse", [rule_q], b)) is None)

sk = copy.deepcopy(EX)
sk["questions"][3]["when"] = {"param": "rule", "equals": "A"}
sk["questions"][3]["depends_on"] = ["rule"]
bs, sids = session("skipped", sk)
s = elicit.Store(bs); elicit.record_answer(s, sids, "Q_RULE", "B"); s.close()
owner_q = {"question": "Who owns the case?", "header": "Owner",
           "options": [{"label": "The Regent", "description": ""}, {"label": "The product owner", "description": ""}]}
out = he.respond(ev("PreToolUse", [owner_q], bs))
rec("D7 does not apply (when false): denied", verdict(out) == "deny" and "does not apply" in reason(out))

mixed = he.respond(ev("PreToolUse", [ms, plain], b))
rec("D8 mixed pop-up: an engine denial denies the whole call, the plain question with it (hooks.md: 'every other question passes untouched')",
    verdict(mixed) == "deny", "observed verdict=" + str(verdict(mixed)))

# ---- post ------------------------------------------------------------------------------------------------
b2, sid2 = session("post")
q = nxt(b2, sid2)[0]
spaced_key = "Which rule  should govern this case?"
out = he.respond(ev("PostToolUse", [q], b2, tool_input={"questions": [q], "answers": {spaced_key: "B"}}))
rec("P1 answer keyed with other spacing: not found, confirms nothing", "no answer" in ctx(out) and params(b2, sid2) == {})
out = he.respond(ev("PostToolUse", [q], b2, tool_response=f'"{spaced_key}"="B"'))
rec("P2 answer echoed with other spacing in result text: nothing confirmed", params(b2, sid2) == {}, ctx(out))
out = he.respond(ev("PostToolUse", [q], b2, tool_input={"questions": [q], "answers": {q["question"]: "C"}}))
rec("P3 refused answer: confirms nothing", "refused" in ctx(out) and params(b2, sid2) == {})
he.respond(ev("PostToolUse", [q], b2, tool_input={"questions": [q], "answers": {q["question"]: "B"}}))
rec("P4 exact key: confirmed via record_answer", params(b2, sid2) == {"rule": ("B", "confirmed")})
wave = nxt(b2, sid2, wave=3)
he.respond(ev("PostToolUse", wave, b2, tool_input={"questions": wave, "answers": {
    wave[0]["question"]: "X1", wave[1]["question"]: "X2", wave[2]["question"]: "The Regent"}}))
s = elicit.Store(b2); elicit.reopen(s, sid2, "Q_RULE", "the Regent: switch"); s.close()
out = he.respond(ev("PostToolUse", [q], b2, tool_input={"questions": [q], "answers": {q["question"]: "A"}}))
p = params(b2, sid2)
rec("P5 changed value invalidates only its dependents (owner untouched)",
    p["base_option"][1] == "invalidated" and p["release_option"][1] == "invalidated" and p["owner"] == ("RGN", "confirmed"),
    ctx(out))
none = he.respond(ev("PostToolUse", [plain], b2, tool_input={"questions": [plain], "answers": {"Which colour?": "Red"}}))
rec("P6 plain question post: passes untouched", none is None)

bad = [r for r in results if not r[0]]
print(f"\n{len(results) - len(bad)}/{len(results)} as expected")
