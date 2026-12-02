#!/usr/bin/env python3
"""test-vault.py: the structure of the ICOR for Life 3.0 folder, checked from the repository.

The schema, the folders, the templates, the skills, AGENTS.md and the Obsidian settings must agree with each other:
each one is read by something else (the scripts, the Objects plugin, the AI tools), and a disagreement fails quietly
in front of a member. Exit 0 when every case holds."""
import json, re, subprocess, sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
fails, checks = [], 0


def check(name, ok, detail=""):
    global checks
    checks += 1
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f": {detail}"))
    if not ok:
        fails.append(name)


schema = json.loads((ROOT / "_System/schema.json").read_text(encoding="utf-8"))
types = schema["types"]

# --- the schema holds together -------------------------------------------------------------------------------------
for t, v in types.items():
    for field, link in v["links"].items():
        check(f"schema: {t}.{field} points to a type that exists", link["to"] in types, link["to"])
    for field, vals in v["values"].items():
        check(f"schema: {t}.{field} has a closed set of two or more", isinstance(vals, list) and len(vals) > 1, vals)
    check(f"schema: {t}'s required fields are among its fields", set(v["required"]) <= set(v["fields"]) | {"type"},
          sorted(set(v["required"]) - set(v["fields"])))

# --- every type a person makes has its folder and its template -----------------------------------------------------
for t, v in types.items():
    if v["owner"] != "you" or not v["folder"] or t in ("capture",):
        continue
    check(f"folder for {t}: {v['folder']}", (ROOT / v["folder"]).is_dir())
    if v["template"]:
        tp = ROOT / "_System/Templates" / v["template"]
        check(f"template for {t}: {v['template']}", tp.is_file())
        if tp.is_file():
            m = re.search(r"^type:\s*(\S+)", tp.read_text(encoding="utf-8"), re.M)
            check(f"template {v['template']} says type: {t}", bool(m) and m.group(1) == t, m.group(1) if m else None)
for folder in schema["folders"]:
    check(f"folder exists: {folder}", (ROOT / folder).is_dir())

# --- the ICOR stages (Tom, 2026-11-23): flat folders, numbered in stage order, each in exactly one stage ------------
# The Workbench layout (Tom, 2026-11-28): Inner World's folders on top, a Workbench to work in, an AI folder for Refine.
NEW = ["00 Daily Notes", "01 Inbox", "02 My Life", "03 Journal", "04 Notes", "05 Contacts", "06 Sources", "07 Planner",
       "08 Workbench", "09 AI", "10 Files", "11 Databases"]
check("schema: the twelve folders, in number order", list(schema.get("folders", {})) == NEW, list(schema.get("folders", {})))
check("schema: no rooms key any more", "rooms" not in schema)
stages = schema.get("stages", {})
check("schema: four stages, Input Control Output Refine", list(stages) == ["input", "control", "output", "refine"], list(stages))
want = {"input": ("#5271FC", NEW[:2]), "control": ("#52F49A", NEW[2:7] + NEW[10:]), "output": ("#FD63FF", NEW[7:9]),
        "refine": ("#F8A73E", ["09 AI"])}
for st, (colour, folders) in want.items():
    check(f"stage {st}: colour {colour}", stages.get(st, {}).get("color") == colour, stages.get(st))
    check(f"stage {st}: its folders", stages.get(st, {}).get("folders") == folders, stages.get(st))
check("every folder is in exactly one stage", sorted(f for st in stages.values() for f in st.get("folders", [])) == sorted(NEW))
check("schema: new types of your own go in 04 Notes (inner) or 06 Sources (outer)",
      schema.get("worlds") == {"inner": "04 Notes", "outer": "06 Sources"}, schema.get("worlds"))
check("only the daily note is named YYYY-MM-DD.md: another note of that name takes the day's links",
      [t for t, s in schema["types"].items() if str(s.get("path", "")).endswith("YYYY-MM-DD.md")] == ["scratchpad"],
      [t for t, s in schema["types"].items() if str(s.get("path", "")).endswith("YYYY-MM-DD.md")])
check("the AI log and the reviews are types in 09 AI", schema["types"].get("log", {}).get("folder") == "09 AI/Log"
      and schema["types"].get("review", {}).get("folder") == "09 AI/Reviews")
for f in ["08 Workbench/README.md", "08 Workbench/Done", "09 AI/README.md", "09 AI/Memory.md", "09 AI/Log", "09 AI/Reviews"]:
    check(f"ships {f}", (ROOT / f).exists())
STALE_3 = re.compile(r"0[23] (Inner|Outer) World|04 Assets|05 Databases|06 Planner")
dn = json.loads((ROOT / ".obsidian/daily-notes.json").read_text())
check("Daily notes opens 00 Daily Notes", dn.get("folder") == "00 Daily Notes", dn)
app = json.loads((ROOT / ".obsidian/app.json").read_text())
check("attachments go to 10 Files/Images", app.get("attachmentFolderPath") == "10 Files/Images", app)
for f in ["10 Files/Images", "10 Files/Videos", "10 Files/Audio", "10 Files/Documents", "04 Notes/Videos/Videos.base"]:
    check(f"ships {f}", (ROOT / f).exists())
schema_files = json.loads((ROOT / "_System/schema.json").read_text()).get("files", {})
check("the schema says which extension goes where in 10 Files", {"Images", "Videos", "Audio", "Documents"} <= set(schema_files), list(schema_files))
check("a video never goes in Images", not {"mp4", "mov", "m4v", "webm"} & set(schema_files.get("Images", {}).get("extensions", [])))
OLD = re.compile(r"00 Daily Scratchpad|02 Planner|04 Inner World|05 Assets|06 Outer World|07 Databases")
tracked = subprocess.check_output(["git", "-C", str(ROOT), "ls-files"], text=True).splitlines()
stale = []
for f in tracked:
    p = ROOT / f
    if f in (".icor-for-life/CHANGELOG.md", "tests/test-vault.py") or "migrate" in f or not p.is_file():
        continue
    try:
        text = p.read_text(encoding="utf-8")
        if OLD.search(text) or OLD.search(f) or STALE_3.search(text) or STALE_3.search(f):
            stale.append(f)
    except UnicodeDecodeError:
        pass
check("no old folder name anywhere (migrate-to-3 and the changelog excepted)", not stale, stale[:8])
WORD = re.compile(r"\brooms?\b", re.I)
said = [f for f in tracked if f.endswith(".md") and f != ".icor-for-life/CHANGELOG.md" and (ROOT / f).is_file()
        and WORD.search((ROOT / f).read_text(encoding="utf-8"))]
check("no member- or AI-facing page says room", not said, said)

# --- how notes are written (Tom, 2026-11-23): no hard wraps, no blank first line, no title heading ------------------
import importlib.util as _iu
_spec = _iu.spec_from_file_location("tidy", ROOT / "_System/Tools/tidy-markdown.py")
TIDY = _iu.module_from_spec(_spec); _spec.loader.exec_module(TIDY)
visible = [ROOT / f for f in tracked if f.endswith(".md") and not f.startswith((".icor-for-life/", "tests/", "release/", ".agents/", ".claude/"))
           and (ROOT / f).is_file()]
wrapped = [str(p.relative_to(ROOT)) for p in visible if TIDY.unwrap(p.read_text(encoding="utf-8"))[1]]
check("no visible page is hard-wrapped (one paragraph per line)", not wrapped, wrapped[:8])
untidy = [str(p.relative_to(ROOT)) for p in visible if TIDY.tidy_top(p.read_text(encoding="utf-8"), p.stem)[1]]
check("no note or template starts with a blank line or its own title", not untidy, untidy[:8])

# --- the skills ------------------------------------------------------------------------------------------------------
skills = sorted(p for p in (ROOT / "09 AI/Skills").iterdir() if p.is_dir())
check("thirteen skills", len(skills) == 13, [p.name for p in skills])
agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
for sk in skills:
    md = (sk / "SKILL.md").read_text(encoding="utf-8")
    m = re.match(r"---\nname: (.+)\ndescription: (.+)\n---\n", md)
    check(f"skill {sk.name}: frontmatter with name and description", bool(m))
    check(f"skill {sk.name}: its name is its folder", bool(m) and m.group(1).strip() == sk.name)
    check(f"skill {sk.name}: AGENTS.md lists it", f"`{sk.name}`" in agents)
    for tool in set(re.findall(r"_System/Tools/([a-z-]+\.py)", md)):
        check(f"skill {sk.name}: the tool {tool} exists", (ROOT / "_System/Tools" / tool).is_file())
    for other in set(re.findall(r"skill \*\*([a-z-]+)\*\*", md)):
        check(f"skill {sk.name}: the skill it names, {other}, exists", (ROOT / "09 AI/Skills" / other).is_dir())

# --- the Obsidian settings agree with what ships ---------------------------------------------------------------------
lock = json.loads((ROOT / "release/plugins.lock.json").read_text(encoding="utf-8"))
enabled = json.loads((ROOT / ".obsidian/community-plugins.json").read_text(encoding="utf-8"))
check("community-plugins.json turns on exactly the bundled plugins", sorted(enabled) == sorted(p["id"] for p in lock["plugins"]),
      sorted(set(enabled) ^ {p["id"] for p in lock["plugins"]}))
appearance = json.loads((ROOT / ".obsidian/appearance.json").read_text(encoding="utf-8"))
check("appearance.json sets the bundled theme", appearance.get("cssTheme") == lock["theme"]["name"], appearance.get("cssTheme"))
tpl = json.loads((ROOT / ".obsidian/templates.json").read_text(encoding="utf-8"))
check("Obsidian's Templates points at _System/Templates", tpl.get("folder") == "_System/Templates", tpl)
core = json.loads((ROOT / ".obsidian/core-plugins.json").read_text(encoding="utf-8"))
check("core Templates is on", core.get("templates") is True)

# --- nothing in the download still speaks of what 3.0 removed --------------------------------------------------------
tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True, check=True).stdout.splitlines()
shipped = [f for f in tracked if not f.startswith(("tests/", "release/", ".github/")) and f not in (".gitignore", "SECURITY.md", ".icor-for-life/CHANGELOG.md")]
stale = re.compile(r"06 AI Team|AI Team Knowledge|\bGL-10\d\d\b|\bSOP-10\d\d\b|\bWS-10\d\d\b|Scaffold Check")
hits = []
for f in shipped:
    p = ROOT / f
    if p.suffix not in (".md", ".json", ".base"):
        continue
    if stale.search(p.read_text(encoding="utf-8", errors="ignore")):
        hits.append(f)
check("no shipped note or setting mentions 06 AI Team, a GL, an SOP or Scaffold Check", not hits, hits[:10])
check("nothing tracked under 06 AI Team", not any(f.startswith("06 AI Team/") for f in tracked))
check("no .env, data.json or plugin folder tracked", not any(re.search(r"(^|/)\.env$|data\.json$|^\.obsidian/(plugins|themes)/", f) for f in tracked))

# --- words members never see, and links that go somewhere --------------------------------------------------------
banned = re.compile(r"\bscaffold\b|local folder|full stack", re.I)
said = []
for f in shipped:
    p = ROOT / f
    if p.suffix in (".md", ".json", ".base") and f not in ("LICENSE.md", ".icor-for-life/THIRD-PARTY-NOTICES.md"):
        if banned.search(p.read_text(encoding="utf-8", errors="ignore")):
            said.append(f)
check('no shipped note says "scaffold", "local folder" or "full stack"', not said, said)
names = {Path(f).stem for f in tracked} | {Path(f).name for f in tracked}
broken = []
rooms = tuple(schema["folders"])
for f in shipped:
    if not f.endswith(".md") or not f.startswith(rooms) or f.startswith("09 AI/Skills/"):  # a skill's links are examples
        continue
    for link in re.findall(r"\[\[([^\]|#]+)", (ROOT / f).read_text(encoding="utf-8", errors="ignore")):
        target = link.strip().split("/")[-1]
        if target and target not in names and not target.startswith("<"):
            broken.append(f"{f} -> {link}")
check("every link in the notes goes to a note or file that exists", not broken, broken[:10])
untagged = [f for f in shipped if f.endswith(".md") and f.startswith(("02 My Life/", "03 Journal/", "04 Notes/", "05 Contacts/", "06 Sources/"))
            and not f.endswith("README.md") and "example" not in (ROOT / f).read_text(encoding="utf-8")]
check("every example note is tagged example, so a member knows what to delete", not untagged, untagged)

# --- ICOR Planner 1.1.0 keeps a task's duration (I8): the schema and Obsidian know the field --------------------------
check("planner-item takes duration_minutes, a number", "duration_minutes" in types["planner-item"]["fields"]
      and json.loads((ROOT / ".obsidian/types.json").read_text())["types"].get("duration_minutes") == "number")

# --- the examples are what check-quality asks of a member (F12, qualification 2026-12-02) -----------------------------
# A new folder greets its member with check-quality: our own examples must pass it. The one finding we mean is the
# reading queue: example sources left unread on purpose, to read and tick (the sample book and the sample PDF).
cq = subprocess.run([sys.executable, "-B", str(ROOT / "_System/Tools/check-quality.py"), str(ROOT), "--json"],
                    capture_output=True, text=True, cwd=ROOT)
found = json.loads(cq.stdout or "{}").get("findings", [])
check("check-quality finds nothing in the examples but the unread sources",
      bool(cq.stdout) and all(f["metric"] == "unconsumed_references" and f["path"].startswith("06 Sources/") for f in found),
      [(f["metric"], f["path"]) for f in found if f["metric"] != "unconsumed_references"] or cq.stderr[-300:])

print(f"OK {checks} cases held" if not fails else f"FAIL {len(fails)} of {checks} cases")
sys.exit(1 if fails else 0)
