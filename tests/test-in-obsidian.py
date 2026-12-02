#!/usr/bin/env python3
"""test-in-obsidian.py: in-obsidian.py, with the Obsidian CLI replaced by a fake that records what it is asked and
answers as the real one does (rc 0 always; "Error: …", "Vault not found.", "No … found.", JSON, "=> <result>").
What the AI sends to ICOR Planner is checked too, and, when node is installed, the JavaScript is run against a pretend
Planner. Exit 0 when every case holds."""
import base64, json, os, re, shutil, stat, subprocess, sys, tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "_System/Tools/in-obsidian.py"
fails, checks = [], 0


def check(name, ok, detail=""):
    global checks
    checks += 1
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f": {detail}"))
    if not ok:
        fails.append(name)


FAKE = r'''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as f:
    f.write(json.dumps(args) + "\n")
answers = json.loads(open(os.environ["FAKE_ANSWERS"], encoding="utf-8").read())
cmd = args[1] if len(args) > 1 else ""
print(answers.get(cmd, ""))
sys.exit(int(os.environ.get("FAKE_RC", "0")))
'''

tmp = Path(tempfile.mkdtemp(prefix="test-in-obsidian."))
fake = tmp / "obsidian"
fake.write_text(FAKE.replace("/usr/bin/env python3", sys.executable, 1), encoding="utf-8")
fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
log, answers = tmp / "log.jsonl", tmp / "answers.json"


def run(*args, answer=None, rc=0, cli=True):
    log.write_text("")
    answers.write_text(json.dumps(answer or {}), encoding="utf-8")
    env = dict(os.environ, FAKE_LOG=str(log), FAKE_ANSWERS=str(answers), FAKE_RC=str(rc))
    env.pop("ICOR_OBSIDIAN_CLI", None)
    if cli:
        env["ICOR_OBSIDIAN_CLI"] = str(fake)
    else:
        env["PATH"] = str(tmp / "empty")        # no CLI on PATH, no open/xdg-open either
    r = subprocess.run([sys.executable, "-B", str(TOOL), *args], capture_output=True, text=True, env=env, cwd=ROOT)
    calls = [json.loads(l) for l in log.read_text().splitlines() if l.strip()]
    return r, calls


VAULT = f"vault={ROOT.name}"
NOTE = "03 My Life/Projects/Spain Holidays.md"

print("open")
r, calls = run("open", NOTE, "--newtab")
check("open asks the CLI for the note in a new tab", calls == [[VAULT, "open", f"path={NOTE}", "newtab"]], calls)
check("and says OK", r.returncode == 0 and r.stdout.startswith("OK"), r.stdout + r.stderr)
r, calls = run("open", NOTE)
check("open without --newtab replaces the tab", calls == [[VAULT, "open", f"path={NOTE}"]], calls)
r, calls = run("open", "03 My Life/Projects/Nothing here.md")
check("a path that is not there is refused, Obsidian never asked", r.returncode == 2 and r.stdout.startswith("FAIL") and not calls, r.stdout)
r, calls = run("open", "../outside.md")
check("a path outside the folder is refused", r.returncode == 2 and not calls, r.stdout)
r, calls = run("open", NOTE, answer={"open": "Vault not found."})
check("an Obsidian without this vault is a plain FAIL", r.returncode == 1 and "Open this folder in Obsidian" in r.stdout, r.stdout)
r, calls = run("open", NOTE, answer={"open": 'Error: File "x" not found.'})
check("an error from Obsidian is a FAIL that says what Obsidian said", r.returncode == 1 and "Obsidian said" in r.stdout, r.stdout)
r, calls = run("open", NOTE, rc=1)
check("a CLI that cannot reach Obsidian is a FAIL", r.returncode == 1 and "not running" in r.stdout, r.stdout)
r, calls = run("open", NOTE, "--dry-run", cli=False)
check("without a CLI, open falls back to the obsidian:// link (or says there is no way)",
      r.returncode in (0, 3) and ("obsidian://" in r.stdout or "FAIL" in r.stdout + r.stderr), r.stdout + r.stderr)
r = subprocess.run([sys.executable, "-B", str(ROOT / "_System/Tools/open-in-obsidian.py"), "--dry-run", NOTE],
                   capture_output=True, text=True, cwd=ROOT)
check("open-in-obsidian.py still works on its own", r.returncode in (0, 3) and ("DRY" in r.stdout or "FAIL" in r.stderr), r.stdout + r.stderr)

print("search and backlinks")
r, calls = run("search", "marathon", answer={"search": json.dumps(["03 My Life/Goals/Run a marathon.md", "03 My Life/Key Elements/Health.md"])})
check("search asks for JSON", calls == [[VAULT, "search", "query=marathon", "limit=50", "format=json"]], calls)
check("search prints one path a line, then OK", r.stdout.splitlines() == ["03 My Life/Goals/Run a marathon.md", "03 My Life/Key Elements/Health.md",
                                                                          'OK 2 note(s) with "marathon"'], r.stdout)
r, calls = run("search", "nothing like it", "--limit", "5", answer={"search": "No matches found."})
check("no match is OK 0, not a FAIL", r.returncode == 0 and r.stdout.strip() == 'OK 0 note(s) with "nothing like it"', r.stdout)
check("--limit is passed on", "limit=5" in calls[0], calls)
r, calls = run("search", "x", answer={"search": "something odd"})
check("an answer that is not a list is a FAIL", r.returncode == 1 and r.stdout.startswith("FAIL"), r.stdout)
r, calls = run("backlinks", NOTE, answer={"backlinks": json.dumps([{"file": "02 Journal/2026/11/a.md"}])})
check("backlinks prints the linking notes", calls == [[VAULT, "backlinks", f"path={NOTE}", "format=json"]]
      and r.stdout.splitlines()[0] == "02 Journal/2026/11/a.md" and r.returncode == 0, (calls, r.stdout))
r, calls = run("backlinks", NOTE, answer={"backlinks": "No backlinks found."})
check("no backlinks is OK 0", r.returncode == 0 and r.stdout.startswith("OK 0"), r.stdout)

print("daily")
r, calls = run("daily", answer={"daily": "", "daily:path": "01 Daily Notes/2026/12/2026-12-02.md"})
check("daily opens today's note, then names it", [c[1] for c in calls] == ["daily", "daily:path"]
      and "01 Daily Notes/2026/12/2026-12-02.md" in r.stdout and r.returncode == 0, (calls, r.stdout))

print("add-task (ICOR Planner owns 07 Planner)")
before = sorted(p.name for p in (ROOT / "07 Planner").rglob("*"))
title = "Book the train to Valencia's \"old town\" `now`\\n'); app.vault.delete(x); //"
r, calls = run("add-task", title, "--when", "tomorrow morning", "--link", NOTE,
               answer={"eval": '=> {"ok":true,"path":"07 Planner/Manual/Book the train.md"}'})
code = calls[0][2] if calls and len(calls[0]) > 2 else ""
check("add-task goes through eval", calls and calls[0][:2] == [VAULT, "eval"] and code.startswith("code="), calls)
m = re.search(r"atob\('([A-Za-z0-9+/=]+)'\)", code)
data = json.loads(base64.b64decode(m.group(1)).decode("utf-8")) if m else {}
check("the Planner gets the title, when, the linked note and who asked",
      data == {"title": title, "when": "tomorrow morning", "linkedNote": NOTE, "source": "ai"}, data)
check("the person's words never become code (only base64 in the script)", "Valencia" not in code and "app.vault.delete" not in code, code[:200])
check("it feature-detects api.addTask", "typeof p.api.addTask !== 'function'" in code)
check("and prints the task note the Planner made", r.returncode == 0 and "07 Planner/Manual/Book the train.md" in r.stdout, r.stdout)
check("the tool itself writes nothing in 07 Planner", sorted(p.name for p in (ROOT / "07 Planner").rglob("*")) == before)
r, calls = run("add-task", "Call the bank", answer={"eval": '=> {"ok":false,"why":"planner"}'})
check("no Planner running: a plain FAIL", r.returncode == 1 and "ICOR Planner is not turned on" in r.stdout, r.stdout)
r, calls = run("add-task", "Call the bank", answer={"eval": '=> {"ok":false,"why":"api"}'})
check("a Planner without the API: a plain FAIL", r.returncode == 1 and "Update ICOR Planner" in r.stdout, r.stdout)
r, calls = run("add-task", "Call the bank", answer={"eval": "Vault not found."})
check("Obsidian without this vault: a plain FAIL", r.returncode == 1 and "Open this folder in Obsidian" in r.stdout, r.stdout)
r, calls = run("add-task", "Call the bank", cli=False)
check("no CLI: FAIL 3 and how to turn it on", r.returncode == 3 and "command line interface" in r.stdout, r.stdout)
r, calls = run("add-task", "   ")
check("a task without words is refused", r.returncode == 1 and not calls, r.stdout)
r, calls = run("add-task", "Call the bank", "--link", "nowhere.md")
check("a link to a note that is not there is refused", r.returncode == 2 and not calls, r.stdout)

node = shutil.which("node")
if node:
    print("add-task's script, run against a pretend Planner (node)")
    r, calls = run("add-task", "Zahnarzt anrufen – Grüße", "--when", "friday", answer={"eval": '=> {"ok":true,"path":"p"}'})
    js = calls[0][2][len("code="):]
    for name, plugins, want in (
            ("with the API it calls addTask and returns its path",
             "{'icor-for-life-planner': {api: {version: '1', addTask: async d => { got = d; return {path: '07 Planner/Manual/x.md'}; }}}}",
             {"ok": True, "path": "07 Planner/Manual/x.md"}),
            ("without the Planner it says planner", "{}", {"ok": False, "why": "planner"}),
            ("without the API it says api", "{'icor-for-life-planner': {}}", {"ok": False, "why": "api"})):
        prog = ("let got = null; globalThis.app = {plugins: {plugins: %s}};\n(%s).then(r => console.log(JSON.stringify({r: JSON.parse(r), got})));"
                % (plugins, js))
        out = subprocess.run([node, "-e", prog], capture_output=True, text=True)
        res = json.loads(out.stdout or "{}")
        check(name, res.get("r") == want, out.stdout + out.stderr)
        if want.get("ok"):
            check("and the Planner received the words unchanged, umlauts too",
                  res.get("got") == {"title": "Zahnarzt anrufen – Grüße", "when": "friday", "source": "ai"}, res.get("got"))

shutil.rmtree(tmp, ignore_errors=True)
# --- search order and accents (Obsidian 1.15.1 search, 2 Dec 2026) -----------------------------------------------------
import importlib.util as _iu
_sp = _iu.spec_from_file_location("in_obsidian_mod", str(Path(__file__).resolve().parents[1] / "_System/Tools/in-obsidian.py"))
_io = _iu.module_from_spec(_sp); _sp.loader.exec_module(_io)
_hits = ["09 AI/Conversations/2026/12/2026-12-02 Holista conversation.md", "01 Daily Notes/2026/12/2026-12-02.md",
         "07 Planner/Manual/Buy roof felt.md", "07 Planner/Manual/Call the insurer about the shed roof.md",
         "_System/Tools/README.md", "04 Notes/Shed build outline.md"]
_r = _io.rank(_hits, "shed roof")
check("search puts a note whose name holds the phrase first", _r[0].endswith("Call the insurer about the shed roof.md"), _r)
check("search puts the AI's and the system's files last", _r[-2:] == ["09 AI/Conversations/2026/12/2026-12-02 Holista conversation.md", "_System/Tools/README.md"], _r)
check("search keeps the CLI order among the rest", _r[1:4] == ["01 Daily Notes/2026/12/2026-12-02.md", "07 Planner/Manual/Buy roof felt.md", "04 Notes/Shed build outline.md"], _r)
check("search ranks names accent-insensitively", _io.rank(["a/Other.md", "05 Contacts/People/Zoë Café.md"], "zoe cafe")[0].endswith("Zoë Café.md"))


print(f"OK {checks} cases held" if not fails else f"FAIL {len(fails)} of {checks} cases")
sys.exit(1 if fails else 0)
