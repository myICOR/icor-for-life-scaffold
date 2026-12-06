#!/usr/bin/env python3
"""test-descriptive-names.py: descriptive-names.py and the check-quality metric that uses it.

The naming logic (which names are generic, which are kept, the subject, no name twice, --folder) on small vaults in a
temporary folder; `apply` with the Obsidian CLI replaced by a fake that answers as the real one does and, when asked to
move, moves the file; and check-quality's `generic_names` finding with the suggested name. Exit 0 when every case
holds."""
import importlib.util, json, os, shutil, stat, subprocess, sys, tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "_System/Tools"
TOOL = TOOLS / "descriptive-names.py"
fails, checks = [], 0


def check(name, ok, detail=""):
    global checks
    checks += 1
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f": {detail}"))
    if not ok:
        fails.append(name)


def write(root, rel, text="x\n"):
    p = Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


_spec = importlib.util.spec_from_file_location("descriptive_names", TOOL)
DN = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(DN)

print("which names are generic")
for stem, role in (("brief", "brief"), ("Draft", "draft"), ("plan", "plan"), ("handoff", "handoff"),
                   ("HANDOVER", "handover"), ("test-report", "test report"), ("test_report", "test report"),
                   ("00-index", "index"), ("01 draft", "draft"), ("draft 2", "draft"), ("draft-v3", "draft"),
                   ("notes2", "notes"), ("Untitled 1", "untitled"), ("implementation", "implementation")):
    check(f"`{stem}` is the role word {role!r} alone", DN.generic_role(stem) == role, DN.generic_role(stem))
for stem in ("brief - ICOR for Life paper", "draft - Your data remains yours", "My notes", "2026-12-03",
             "Spain Holidays", "planning", "Webinar plan", "v2", "Index of films"):
    check(f"`{stem}` says what it is", DN.generic_role(stem) is None, DN.generic_role(stem))

print("what is kept")
for rel in ("08 Workbench/2026-12-03 Paper/README.md", "09 AI/Skills/capture/SKILL.md", "04 Notes/AGENTS.md",
            "04 Notes/CLAUDE.md", "04 Notes/license.md", "08 Workbench/2026-12-03 Paper/.work/notes.md",
            "08 Workbench/2026-12-03 Paper/.work/app/plan.md", "_System/Templates/note.md", "01 Daily Notes/notes.md",
            "07 Planner/Weeks/plan.md", "09 AI/Log/2026/12/notes.md", "06 AI Team/Agents/Penn/notes.md",
            "08 Workbench/2026-12-03 Paper/plan.pdf", "08 Workbench/2026-12-03 Paper/index.html",
            "release/notes.md", "notes.md"):
    check(f"{rel} is left as it is", not DN.is_generic(rel))
for rel in ("08 Workbench/2026-12-03 Paper/brief.md", "04 Notes/Meetings/notes.md", "09 AI/Bots/Holista/plan.md",
            "00 Inbox/Untitled.md", "08 Workbench/2026-12-03 Paper/drafts/00-index.md"):
    check(f"{rel} is renamed", DN.is_generic(rel))

print("the subject")
for rel, subject in (("08 Workbench/2026-12-03 ICOR for Life paper/brief.md", "ICOR for Life paper"),
                     ("08 Workbench/Done/2026-11-28 Webinar outline/plan.md", "Webinar outline"),
                     ("08 Workbench/2026-12-03 Paper/research/notes.md", "Paper"),
                     ("08 Workbench/Undated work/draft.md", "Undated work"),
                     ("04 Notes/Meetings/notes.md", "Meetings"),
                     ("09 AI/Bots/Holista/plan.md", "Holista"),
                     ("04 Notes/Spain trip/research/notes.md", "Spain trip"),
                     ("00 Inbox/2026-12-01 Garden/draft.md", "Garden"),
                     ("04 Notes/draft.md", "Notes")):
    check(f"{rel} → subject {subject!r}", DN.subject_for(rel) == subject, DN.subject_for(rel))

print("the plan")
tmp = Path(tempfile.mkdtemp(prefix="test-descriptive-names."))
v = tmp / "My Vault"
write(v, "03 My Life/Projects/Paper.md", "---\ntype: project\n---\n")
write(v, "08 Workbench/2026-12-03 ICOR for Life paper/brief.md")
write(v, "08 Workbench/2026-12-03 ICOR for Life paper/draft.md")
write(v, "08 Workbench/2026-12-03 ICOR for Life paper/research/notes.md")
write(v, "08 Workbench/2026-12-03 ICOR for Life paper/sources/notes.md")
write(v, "08 Workbench/2026-12-03 ICOR for Life paper/.work/plan.md")
write(v, "08 Workbench/2026-12-03 ICOR for Life paper/README.md")
write(v, "08 Workbench/2026-12-02 Webinar/brief.md")
write(v, "04 Notes/brief - Webinar.md")                     # the name the Webinar brief would get is taken
write(v, "01 Daily Notes/2026/12/notes.md")
renames = DN.plan(v)
got = dict(renames)
W = "08 Workbench/2026-12-03 ICOR for Life paper/"
check("a brief gets its Workbench folder's name without the date",
      got.get(W + "brief.md") == W + "brief - ICOR for Life paper.md", got)
check("a draft too", got.get(W + "draft.md") == W + "draft - ICOR for Life paper.md", got)
check("two notes.md in one work folder get two names",
      got.get(W + "research/notes.md") == W + "research/notes - ICOR for Life paper.md"
      and got.get(W + "sources/notes.md") == W + "sources/notes - ICOR for Life paper 2.md", got)
check("a name another note has gets ` 2`",
      got.get("08 Workbench/2026-12-02 Webinar/brief.md") == "08 Workbench/2026-12-02 Webinar/brief - Webinar 2.md", got)
check("README.md, .work/ and 01 Daily Notes are not in the plan",
      not any(k.endswith("README.md") or "/.work/" in k or k.startswith("01 ") for k in got), got)
check("the plan holds exactly the five", len(renames) == 5, renames)
check("no new name is there already, and no two are alike",
      len({n.casefold() for _, n in renames}) == 5 and not any((v / n).exists() for _, n in renames))
check("--folder limits it", [o for o, _ in DN.plan(v, "08 Workbench/2026-12-02 Webinar")]
      == ["08 Workbench/2026-12-02 Webinar/brief.md"], DN.plan(v, "08 Workbench/2026-12-02 Webinar"))


def run(*args, vault=None, env=None, tool=TOOL):
    e = dict(os.environ)
    e.pop("ICOR_OBSIDIAN_CLI", None)
    e.update(env or {})
    return subprocess.run([sys.executable, "-B", str(tool), *args, *(["--root", str(vault)] if vault else [])],
                          capture_output=True, text=True, env=e)


r = run(vault=v)
check("plan prints old → new and an OK with the count",
      f"{W}brief.md → {W}brief - ICOR for Life paper.md" in r.stdout and "OK 5 rename(s) planned" in r.stdout
      and r.returncode == 0, r.stdout + r.stderr)
r = run("plan", "--json", vault=v)
check("--json gives the same plan", json.loads(r.stdout) == [{"old": o, "new": n} for o, n in renames], r.stdout[:300])
r = run("--folder", "08 Workbench/Nothing", vault=v)
check("a --folder that is not there is a FAIL", r.returncode == 1 and r.stdout.startswith("FAIL"), r.stdout)
r = run(vault=tmp)
check("a folder that is not ICOR for Life is a FAIL", r.returncode == 1 and r.stdout.startswith("FAIL"), r.stdout)
check("plan changes nothing", (v / W / "brief.md").is_file() and not (v / W / "brief - ICOR for Life paper.md").exists())

print("apply, through Obsidian")
# The tool runs from the vault's own _System/Tools, as it does for a member.
shutil.copytree(TOOLS, v / "_System/Tools", ignore=shutil.ignore_patterns("__pycache__"))
own = v / "_System/Tools/descriptive-names.py"
FAKE = r'''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as f:
    f.write(json.dumps(args) + "\n")
rc = int(os.environ.get("FAKE_RC", "0"))
cmd = args[1] if len(args) > 1 else ""
kv = dict(a.split("=", 1) for a in args[2:] if "=" in a)
if cmd == "vault":
    print(os.environ.get("FAKE_VAULT_PATH", ""))
elif cmd == "eval":
    print("=> " + os.environ.get("FAKE_LINKS", "true"))
elif cmd == "move" and not rc:
    root = os.environ["FAKE_ROOT"]
    os.rename(os.path.join(root, kv["path"]), os.path.join(root, kv["to"]))
sys.exit(rc)
'''
fake = tmp / "obsidian"
fake.write_text(FAKE.replace("/usr/bin/env python3", sys.executable, 1), encoding="utf-8")
fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
log = tmp / "log.jsonl"


def apply(*extra, rc=0, links="true", where=None, cli=True):
    log.write_text("")
    env = {"FAKE_LOG": str(log), "FAKE_RC": str(rc), "FAKE_LINKS": links, "FAKE_ROOT": str(v),
           "FAKE_VAULT_PATH": str(v if where is None else where)}
    if cli:
        env["ICOR_OBSIDIAN_CLI"] = str(fake)
    else:
        env["PATH"] = str(tmp / "empty")
    r = run("apply", *extra, env=env, tool=own)
    return r, [json.loads(l) for l in log.read_text().splitlines() if l.strip()]


before = sorted(p.relative_to(v).as_posix() for p in v.rglob("*.md") if "_System" not in p.parts)
unchanged = lambda: sorted(p.relative_to(v).as_posix() for p in v.rglob("*.md") if "_System" not in p.parts) == before
r, calls = apply(cli=False)
check("without an Obsidian CLI, apply refuses and renames nothing", r.returncode == 3 and "FAIL" in r.stdout and unchanged(),
      r.stdout)
r, calls = apply(rc=1)
check("with Obsidian not running, apply refuses and renames nothing",
      r.returncode == 1 and "not running" in r.stdout and unchanged() and not any(c[1] == "move" for c in calls), r.stdout)
r, calls = apply(where=tmp / "Another vault")
check("when Obsidian's vault of that name is another folder, apply refuses",
      r.returncode == 1 and "not this folder" in r.stdout and unchanged() and not any(c[1] == "move" for c in calls), r.stdout)
r, calls = apply(links="false")
check("when Obsidian does not update links on a rename, apply refuses",
      r.returncode == 1 and "Automatically update internal links" in r.stdout and unchanged(), r.stdout)
r, calls = apply("--dry-run")
check("--dry-run prints the moves and renames nothing",
      r.stdout.count("DRY ") == 5 and f"path={W}brief.md" in r.stdout and unchanged() and not calls, r.stdout)
r, calls = apply("--folder", "08 Workbench/2026-12-02 Webinar")
check("apply --folder renames only that folder, with obsidian move",
      [c[1:] for c in calls if c[1] == "move"] == [["move", "path=08 Workbench/2026-12-02 Webinar/brief.md",
                                                     "to=08 Workbench/2026-12-02 Webinar/brief - Webinar 2.md"]]
      and (v / "08 Workbench/2026-12-02 Webinar/brief - Webinar 2.md").is_file() and r.returncode == 0, r.stdout + str(calls))
check("every call names the vault by the folder's name", all(c[0] == "vault=My Vault" for c in calls), calls)
r, calls = apply()
check("apply renames the rest through Obsidian and says OK",
      r.returncode == 0 and "OK 4 note(s) renamed" in r.stdout and (v / W / "brief - ICOR for Life paper.md").is_file()
      and not (v / W / "brief.md").exists() and (v / W / ".work/plan.md").is_file() and (v / W / "README.md").is_file(),
      r.stdout + r.stderr)
r = run(tool=own)
check("then the plan is empty", "OK 0 rename(s) planned" in r.stdout, r.stdout)
r = run("apply", "--root", str(tmp), env={"ICOR_OBSIDIAN_CLI": str(fake)})
check("apply never renames another folder than its own", r.returncode == 1, r.stdout)

print("check-quality.py")
q = tmp / "q"
shutil.copytree(ROOT, q, ignore=shutil.ignore_patterns(".git", "release", "tests", "__pycache__"))
write(q, "08 Workbench/2026-12-03 Garden plan/brief.md", "---\ntype: note\n---\n")
write(q, "08 Workbench/2026-12-03 Garden plan/.work/notes.md")
r = subprocess.run([sys.executable, "-B", str(q / "_System/Tools/check-quality.py"), str(q), "--json"],
                   capture_output=True, text=True)
rep = json.loads(r.stdout)
gen = [f for f in rep["findings"] if f["metric"] == "generic_names"]
metric = [m for m in rep["metrics"] if m["id"] == "generic_names"]
check("a generic name is a finding with the name it should have",
      len(gen) == 1 and gen[0]["path"] == "08 Workbench/2026-12-03 Garden plan/brief.md"
      and "brief - Garden plan.md" in gen[0]["action"] and gen[0]["severity"] == "attention", gen)
check("the metric is a warning, right before untitled leftovers", rep["metrics"][-2]["id"] == "generic_names"
      and metric and metric[0]["value"] == 1 and metric[0]["severity"] == "attention", rep["metrics"][-2])
print("check-quality.py: untitled leftovers (ICOR-77)")
u = tmp / "u"
shutil.copytree(ROOT, u, ignore=shutil.ignore_patterns(".git", "release", "tests", "__pycache__"))
write(u, "04 Notes/Untitled note.md", "---\ntype: note\nnote_type: idea\n---\nRoof repair plan\n")
write(u, "03 My Life/Projects/Untitled project 2.md", "---\ntype: project\nstatus: draft\n---\n")
write(u, "02 Journal/2026/12/2026-12-05_untitled-2.md", "---\ntype: journal\njournal_type: thought\n---\n")
write(u, "04 Notes/Untitled thoughts on roofs.md", "---\ntype: note\nnote_type: idea\n---\n")
r = subprocess.run([sys.executable, "-B", str(u / "_System/Tools/check-quality.py"), str(u), "--json"], capture_output=True, text=True)
rep = json.loads(r.stdout)
left = sorted(f["path"] for f in rep["findings"] if f["metric"] == "untitled_leftovers")
check("a note under a temporary name is an untitled leftover, as a warning, last metric",
      left == ["02 Journal/2026/12/2026-12-05_untitled-2.md", "03 My Life/Projects/Untitled project 2.md", "04 Notes/Untitled note.md"]
      and rep["metrics"][-1]["id"] == "untitled_leftovers" and rep["metrics"][-1]["severity"] == "attention", left)
r = subprocess.run([sys.executable, "-B", str(TOOLS / "check-quality.py"), str(ROOT), "--json"], capture_output=True,
                   text=True)
check("the folder that ships has no untitled leftover",
      not [f for f in json.loads(r.stdout)["findings"] if f["metric"] == "untitled_leftovers"])
check("the folder that ships has no generic name",
      not [f for f in json.loads(r.stdout)["findings"] if f["metric"] == "generic_names"])

print("the rule, where an AI reads it")
agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
check("AGENTS.md states the rule under How a note is written, with its exceptions",
      "**A file name says what it is without its folder.**" in agents
      and agents.index("## How a note is written") < agents.index("A file name says what it is")
      < agents.index("## What's core") and all(x in agents for x in ("`brief - ICOR for Life paper.md`",
      "`README.md`, `AGENTS.md`, `CLAUDE.md`, `LICENSE.md`, `SKILL.md`", "`.work/`")))
for f in ("AGENTS.md", "README.md", "08 Workbench/README.md", "09 AI/Skills/capture/SKILL.md"):
    check(f"{f} starts a work folder with `brief - <name>.md`", "brief - <name>.md" in (ROOT / f).read_text(encoding="utf-8"))
import re as _re
_told = [str(p.relative_to(ROOT)) for p in [ROOT / "AGENTS.md", ROOT / "README.md", *ROOT.glob("08 Workbench/*.md"),
         *ROOT.glob("09 AI/**/*.md"), *ROOT.glob("_System/Templates/*.md")]
         if _re.search(r"/brief\.md|a `brief\.md`|with `brief\.md`", p.read_text(encoding="utf-8"))]
check("nothing tells an AI to make a bare brief.md", not _told, _told)

shutil.rmtree(tmp, ignore_errors=True)
if fails:
    print(f"FAIL {len(fails)} of {checks} cases")
    sys.exit(1)
print(f"OK {checks} cases held")
