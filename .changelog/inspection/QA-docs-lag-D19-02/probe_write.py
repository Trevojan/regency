"""What does hook-elicit write to a store that has the elicit tables and zero sessions?"""
import hashlib, importlib.util, os, sqlite3, sys, tempfile
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPTS = Path("/home/user/regency/scripts")
sys.path.insert(0, str(SCRIPTS))
import hook_wire as wire  # noqa
import elicit  # noqa

spec = importlib.util.spec_from_file_location("hook_elicit", SCRIPTS / "hook-elicit.py")
he = importlib.util.module_from_spec(spec); spec.loader.exec_module(he)
TMP = Path(tempfile.mkdtemp())
os.environ["REGENCY_HOOK_STATE"] = str(TMP / "state")


def dump(db):
    con = sqlite3.connect(str(db))
    try:
        return "\n".join(con.iterdump()), con.execute("PRAGMA journal_mode").fetchone()[0]
    finally:
        con.close()


def header_counter(db):
    raw = Path(db).read_bytes()[:100]
    return int.from_bytes(raw[24:28], "big")  # file change counter


plain = {"question": "Which colour?", "header": "Colour",
         "options": [{"label": "Red", "description": ""}, {"label": "Blue", "description": ""}]}
b = wire.build_fixture(TMP / "p")
db = wire.virtual_dir(b) / "index.sqlite"
s = elicit.Store(b); s.close()
d0, jm = dump(db); c0 = header_counter(db)
ign = wire.virtual_dir(b) / ".gitignore"; ign.unlink()
he.respond({"hook_event_name": "PreToolUse", "tool_name": "AskUserQuestion", "cwd": str(b), "session_id": "s",
            "tool_input": {"questions": [plain]}})
d1, _ = dump(db); c1 = header_counter(db)
print("journal_mode:", jm)
print("logical content identical:", d0 == d1)
print("file change counter:", c0, "->", c1)
print(".gitignore recreated by the hook:", ign.is_file())
