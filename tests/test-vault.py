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

# --- the ICOR stages (2026-11-23): flat folders, numbered in stage order, each in exactly one stage ------------
# The Workbench layout (2026-11-28): Inner World's folders on top, a Workbench to work in, an AI folder for Refine.
NEW = ["00 Inbox", "01 Daily Notes", "02 Journal", "03 My Life", "04 Notes", "05 Contacts", "06 Sources", "07 Planner",
       "08 Workbench", "09 AI", "10 Files", "11 Databases"]
check("schema: the twelve folders, in number order", list(schema.get("folders", {})) == NEW, list(schema.get("folders", {})))
check("schema: no rooms key any more", "rooms" not in schema)
stages = schema.get("stages", {})
check("schema: four stages, Input Control Output Refine", list(stages) == ["input", "control", "output", "refine"], list(stages))
# Journal is Input (2026-12-02): "Inside the courses, I thought it's an input concept, and therefore it would be blue".
# The folder order (2026-12-02): "move inbox top, then daily notes then journal in the folder order".
want = {"input": ("#5271FC", NEW[:3]), "control": ("#52F49A", NEW[3:7] + NEW[10:]),
        "output": ("#FD63FF", NEW[7:9]), "refine": ("#F8A73E", ["09 AI"])}
for st, (colour, folders) in want.items():
    check(f"stage {st}: colour {colour}", stages.get(st, {}).get("color") == colour, stages.get(st))
    check(f"stage {st}: its folders", stages.get(st, {}).get("folders") == folders, stages.get(st))
check("every folder is in exactly one stage", sorted(f for st in stages.values() for f in st.get("folders", [])) == sorted(NEW))

# --- colours of their own (2026-12-02): one palette, and every type names a key of it ----------------------------
# Goals and projects in the ICOR for Teams purple, habits in Output pink "as it is tasks to do", Journal in Input blue.
palette = schema.get("palette", {})
check("schema: a palette of the four stages and teams",
      palette == {"input": "#5271FC", "control": "#52F49A", "output": "#FD63FF", "refine": "#F8A73E", "teams": "#8863F3"}, palette)
for st in stages:
    check(f"palette {st} is the stage's colour", palette.get(st) == stages[st].get("color"), (palette.get(st), stages[st].get("color")))
for t, v in schema["types"].items():
    check(f"type {t}: its colour is a palette key", v.get("color") in palette, v.get("color"))
WANT_COLOUR = {"input": ["scratchpad", "capture", "journal", "handwriting"],
               "control": ["key-element", "topic", "note", "document", "video", "source", "pdf-highlight", "person",
                           "company", "meeting", "icor-reflection", "artifact"],
               "teams": ["project"],
               "output": ["habit", "planner-item", "planner-routine", "planner-week"],
               "refine": ["goal", "bot", "bot-journal", "conversation", "ai-routine", "review", "log"]}
for colour, members in WANT_COLOUR.items():
    for t in members:
        check(f"type {t} is {colour}", schema["types"].get(t, {}).get("color") == colour, schema["types"].get(t, {}).get("color"))
check("every type has its colour in the contract", sorted(schema["types"]) == sorted(t for ts in WANT_COLOUR.values() for t in ts),
      sorted(set(schema["types"]) ^ {t for ts in WANT_COLOUR.values() for t in ts}))
# --- project statuses and pinned journal entries (2026-12-02, the suite APIs contract) --------------------------
proj = schema["types"]["project"]
check("project statuses: draft, active, paused, done, dropped", proj["values"]["status"] == ["draft", "active", "paused", "done", "dropped"],
      proj["values"]["status"])
check("project status labels: Draft, Started, Paused, Finished, Dropped",
      proj.get("labels", {}).get("status") == {"draft": "Draft", "active": "Started", "paused": "Paused", "done": "Finished", "dropped": "Dropped"},
      proj.get("labels"))
check("a draft project may leave its goal empty", proj.get("optional_when") == {"goal": {"status": ["draft"]}}, proj.get("optional_when"))
for t_, spec in schema["types"].items():
    for f, cond in (spec.get("optional_when") or {}).items():
        check(f"{t_}: optional_when names a required field ({f})", f in spec["required"], spec["required"])
        for cf, vals in cond.items():
            check(f"{t_}: optional_when {f} keys on a field with those values", set(vals) <= set(spec["values"].get(cf, [])), (cf, vals))
    for f, labels in (spec.get("labels") or {}).items():
        check(f"{t_}: a label for every value of {f}", set(labels) == set(spec["values"].get(f, [])), labels)
# --- inline objects (2026-12-04): the journal's title, the fields shown while writing, the note it was made in ----
for t_, spec in schema["types"].items():
    q = spec.get("quick")
    if q is None:
        continue
    check(f"{t_}: quick names one to three of its own fields", isinstance(q, list) and 1 <= len(q) <= 3
          and len(set(q)) == len(q) and set(q) <= set(spec["fields"]) and "type" not in q, q)
made = sorted(t_ for t_, s in schema["types"].items() if s["owner"] == "you" and s["folder"] and t_ not in ("scratchpad", "capture"))
check("every type a person makes has its quick list", all(schema["types"][t_].get("quick") for t_ in made),
      [t_ for t_ in made if not schema["types"][t_].get("quick")])
check("the mockup's quick lists: journal, meeting, project, note, person",
      [schema["types"][t_].get("quick") for t_ in ("journal", "meeting", "project", "note", "person")]
      == [["key_element", "linked_people", "journal_type"], ["people", "projects"], ["goal", "key_elements"],
          ["projects", "topics"], ["companies", "relation"]])
check("journal: title is an optional field, the first", schema["types"]["journal"]["fields"][0] == "title"
      and "title" not in schema["types"]["journal"]["required"], schema["types"]["journal"]["fields"])
check("the journal template has title", re.search(r"^title:", (ROOT / "_System/Templates/journal.md").read_text(encoding="utf-8"), re.M) is not None)
check("from is shared by every type, and no type lists it", schema.get("shared") == ["from"]
      and not [t_ for t_, s in schema["types"].items() if "from" in s["fields"]], schema.get("shared"))
check("from is in no template (ICOR Objects writes it)",
      not [p.name for p in (ROOT / "_System/Templates").glob("*.md") if re.search(r"^from:", p.read_text(encoding="utf-8"), re.M)])
check("the schema says what quick and shared are", "`quick`" in schema["$comment"] and "`shared`" in schema["$comment"])
_ag = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
check("AGENTS.md: a line the person turns into an object is their own change in the daily note", "inline objects" in _ag and "not the AI writing in the daily note" in _ag)
check("AGENTS.md: says what quick and from are", "`quick`" in _ag and "`from`" in _ag)
j = schema["types"]["journal"]
check("journal: pinned is an optional field", "pinned" in j["fields"] and "pinned" not in j["required"], j["fields"])
ptypes = json.loads((ROOT / ".obsidian/types.json").read_text())["types"]
check("pinned is a checkbox property", ptypes.get("pinned") == "checkbox", ptypes.get("pinned"))
check("the journal template leaves pinned out", "pinned" not in (ROOT / "_System/Templates/journal.md").read_text(encoding="utf-8"))
# --- the quick look (2026-12-06): no `format` on the journal out of the box; a person's or company's `image` ----------
check("journal: no format field out of the box (a meeting is its own object)", "format" not in j["fields"] and "format" not in j.get("values", {}), j["fields"])
check("the journal template has no format line", not re.search(r"^format:", (ROOT / "_System/Templates/journal.md").read_text(encoding="utf-8"), re.M))
for _t in ("person", "company"):
    check(f"{_t}: has an optional image field", "image" in schema["types"][_t]["fields"] and "image" not in schema["types"][_t]["required"] and "image" not in schema["types"][_t]["links"], schema["types"][_t]["fields"])
    check(f"the {_t} template has an empty image line", re.search(r"^image: *$", (ROOT / f"_System/Templates/{_t}.md").read_text(encoding="utf-8"), re.M) is not None)
check("the schema says what image is", "`image`" in schema["$comment"] and "10 Files/Images" in schema["$comment"])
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
check("Daily notes opens 01 Daily Notes", dn.get("folder") == "01 Daily Notes", dn)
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

# --- how notes are written (2026-11-23): no hard wraps, no blank first line, no title heading ------------------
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
check("fifteen skills", len(skills) == 15, [p.name for p in skills])
# Canvases (2026-12-09): the skill for a canvas read at a glance; AGENTS.md's table names it, and it works without ICOR Agents
check("the make-canvas skill exists, AGENTS.md lists it, and it says how to edit the .canvas file without ICOR Agents",
      (ROOT / "09 AI/Skills/make-canvas/SKILL.md").is_file() and "`make-canvas`" in (ROOT / "AGENTS.md").read_text(encoding="utf-8")
      and "JSON Canvas" in (ROOT / "09 AI/Skills/make-canvas/SKILL.md").read_text(encoding="utf-8"))
# Migration (2026-12-08): the skill that brings notes from another place into the folder, and AGENTS.md's table names it
check("the migrate-into-icor skill exists, and AGENTS.md lists it with what the person says",
      (ROOT / "09 AI/Skills/migrate-into-icor/SKILL.md").is_file()
      and re.search(r"\| `migrate-into-icor` \| .*migrate my old notes", (ROOT / "AGENTS.md").read_text(encoding="utf-8")) is not None)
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

# The skill copies where AI tools look (.agents/skills, .claude/skills) are 09 AI/Skills byte for byte: the release
# builder makes both from it and blocks a zip where they differ, and on a device the Objects plugin keeps them in step.
def _tree(d):
    return {q.relative_to(d).as_posix(): q.read_bytes() for q in d.rglob("*") if q.is_file()} if d.is_dir() else None
_canon = _tree(ROOT / "09 AI/Skills")
_builder = (ROOT / "release/build-zip.py").read_text(encoding="utf-8")
for _target in (".agents/skills", ".claude/skills"):
    _copy = _tree(ROOT / _target)
    check(f"{_target}: where it is here, it is 09 AI/Skills byte for byte", _copy is None or _copy == _canon,
          sorted(set(_copy or {}) ^ set(_canon)) or [k for k in _canon if (_copy or {}).get(k) != _canon[k]][:5])
check("the release builder copies 09 AI/Skills to both places and blocks a zip where a copy differs",
      'for target in (".agents/skills", ".claude/skills"):\n            shutil.copytree(stage / "09 AI/Skills", stage / target)' in _builder
      and 'differs from 09 AI/Skills' in _builder)

# Weekly Goals replace weekly priorities (2026-12-03): no skill, routine or README plans the week with priorities
_wr = (ROOT / "09 AI/Skills/weekly-review/SKILL.md").read_text(encoding="utf-8")
check("weekly-review plans the week with Weekly Goals set on tasks, and names today's Highlight",
      "planner-week.py set-goal" in _wr and "Weekly Goal" in _wr and "today's Highlight" in _wr
      and "one per workday" in _wr and "up to five" in _wr)
_old_words = re.compile(r"add-priority|done-priority|set-highlight|mark-highlight|[Ww]eekly priorit|week's priorities|"
                        r"today's highlight|[Dd]aily highlight")
_said = [f for f in ("09 AI/Skills/weekly-review/SKILL.md", "09 AI/Skills/life-snapshot/SKILL.md",
                     "09 AI/Skills/quarterly-review/SKILL.md", "09 AI/Routines/Weekly review.md", "09 AI/README.md",
                     "_System/Tools/README.md", "AGENTS.md")
         if _old_words.search((ROOT / f).read_text(encoding="utf-8"))]
check("no skill, routine or README speaks of weekly priorities or a free-text highlight", not _said, _said)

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
untagged = [f for f in shipped if f.endswith(".md") and f.startswith(("03 My Life/", "02 Journal/", "04 Notes/", "05 Contacts/", "06 Sources/"))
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

# --- a source keeps its PDF, so the highlights find their source (R2-10, qualification run 2, 2026-12-02) -------------
check("source takes source_file", "source_file" in types["source"]["fields"])
check("the source template has source_file", re.search(r"^source_file:", (ROOT / "_System/Templates/source.md").read_text(), re.M) is not None)
check("Obsidian knows source_file as text", json.loads((ROOT / ".obsidian/types.json").read_text())["types"].get("source_file") == "text")
_sample = (ROOT / "06 Sources/Why your notes need a home.md").read_text(encoding="utf-8")
_m = re.search(r'^source_file: "\[\[([^\]]+)\]\]"', _sample, re.M)
check("the sample source links its PDF in source_file, and the PDF ships",
      bool(_m) and (ROOT / "10 Files/Documents" / _m.group(1)).is_file(), _m.group(1) if _m else _sample[:200])
check("a highlight's document is a document or a source, and the schema says so",
      "document" in types["pdf-highlight"]["fields"] and "source" in types["pdf-highlight"]["description"]
      and "document" in types["pdf-highlight"]["description"], types["pdf-highlight"]["description"])
check("Sources.base shows the file", "note.source_file" in (ROOT / "06 Sources/Sources.base").read_text())

# --- the first open shows core views only (R2-01): a plugin view in the layout is 'no longer active' until trusted ---
CORE_VIEWS = {"markdown", "file-explorer", "search", "bookmarks", "tag", "all-properties", "outline", "backlink",
              "outgoing-link", "graph", "localgraph", "empty", "canvas", "bases", "pdf", "image", "audio", "video"}
_ws = json.loads((ROOT / ".obsidian/workspace.json").read_text(encoding="utf-8"))
def _leaves(node):
    if isinstance(node, dict):
        if node.get("type") == "leaf":
            yield node["state"]["type"]
        for c in node.get("children", []):
            yield from _leaves(c)
_views = [v for side in ("main", "left", "right") for v in _leaves(_ws.get(side, {}))]
check("the shipped layout opens only Obsidian's own views", set(_views) <= CORE_VIEWS, sorted(set(_views) - CORE_VIEWS))
check("the shipped layout opens the README", "README.md" in json.dumps(_ws.get("main")))

# --- the AI finds things fast and without asking (R2-13) ---------------------------------------------------------------
_cs = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
_allow = _cs.get("permissions", {}).get("allow", [])
WANT = {"Bash(python3 _System/Tools/find-entity.py:*)", "Bash(python3 _System/Tools/in-obsidian.py search:*)",
        "Bash(python3 _System/Tools/in-obsidian.py backlinks:*)", "Bash(python3 _System/Tools/in-obsidian.py open:*)",
        "Bash(python3 _System/Tools/in-obsidian.py daily:*)", "Bash(python3 _System/Tools/life-snapshot.py:*)",
        "Bash(python3 _System/Tools/planner-week.py show:*)", "Bash(python3 _System/Tools/check-quality.py:*)",
        "Grep", "Glob", "Read"}
check("Claude Code's allow list is exactly the read-only tools", set(_allow) == WANT and len(_allow) == len(WANT),
      sorted(set(_allow) ^ WANT))
for _rule in _allow:
    _t = re.match(r"Bash\(python3 _System/Tools/([a-z-]+\.py)", _rule)
    if _t:
        check(f"allowed tool exists: {_t.group(1)}", (ROOT / "_System/Tools" / _t.group(1)).is_file())
WRITERS = ("new-entity", "set-property", "new-journal-entry", "stamp-processed", "ai-log", "add-task", "tidy-markdown",
           "link-dates", "migrate", "new-base", "new-database", "Write", "Edit", "Bash(python3 _System/Tools/planner-week.py:")
check("nothing that writes runs without asking", not [r for r in _allow if any(w in r for w in WRITERS)], _allow)
check("the allow list keeps .env unreadable", any(".env" in r for r in _cs.get("permissions", {}).get("deny", [])))
check("the path guard hook still runs before every write", "guard-paths.py" in json.dumps(_cs.get("hooks", {})))
check(".claude/settings.json is tracked, so it ships", ".claude/settings.json" in tracked)
check("AGENTS.md says which tools run without asking", "These read-only tools run without asking" in agents
      and ".claude/settings.json" in agents)
_fe = (ROOT / "09 AI/Skills/find-everything-about/SKILL.md").read_text(encoding="utf-8")
check("find-everything-about searches through Obsidian first",
      all(x in _fe for x in ("in-obsidian.py backlinks", "in-obsidian.py search", "find-entity.py", "Grep", "Glob")))

# --- no internal ids in what a tool prints (R2-14): SOP-, GL- and WS- numbers mean nothing to a member ----------------
import ast as _ast
_ID = re.compile(r"\b(?:SOP|GL|WS)-\d{3,4}\b")
_said = []
for _py in sorted((ROOT / "_System/Tools").glob("*.py")):
    _src = _py.read_text(encoding="utf-8")
    _tree = _ast.parse(_src)
    _docs = {}
    for _n in _ast.walk(_tree):
        if isinstance(_n, (_ast.Module, _ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)) and _n.body \
                and isinstance(_n.body[0], _ast.Expr) and isinstance(_n.body[0].value, _ast.Constant) \
                and isinstance(_n.body[0].value.value, str):
            _docs[id(_n.body[0].value)] = isinstance(_n, _ast.Module)
    for _n in _ast.walk(_tree):
        if isinstance(_n, _ast.Constant) and isinstance(_n.value, str) and _ID.search(_n.value):
            if id(_n) not in _docs or (_docs[id(_n)] and "print(__doc__)" in _src):
                _said.append(f"{_py.name}:{_n.lineno}")
check("no tool prints an SOP, GL or WS id", not _said, _said)

# --- a habit's check-ins live in the habit note (2026-12-03): no habit-log type, no 07 Planner/Habits -----------
check("schema: no habit-log type any more", "habit-log" not in schema["types"], sorted(schema["types"]))
check("schema: the habit says its check-ins are the Check-ins table in the note",
      "Check-ins table" in schema["types"]["habit"]["description"], schema["types"]["habit"]["description"])
_ht = (ROOT / "_System/Templates/habit.md").read_text(encoding="utf-8")
check("the habit template ends with the empty Check-ins section (marker and table header, no rows)",
      _ht.endswith("\n\n## Check-ins\n<!-- habit-log: schema=streak -->\n\n| Date | Y/N | Note |\n| --- | --- | --- |\n"), _ht[-160:])
# a line may name 07 Planner/Habits only to say there is none, or that an old log there moves into the habit note
_said = [f"{f}: {l[:80]}" for f in tracked if (ROOT / f).is_file() and f.endswith((".md", ".json", ".base"))
         and f != ".icor-for-life/CHANGELOG.md"
         for l in (ROOT / f).read_text(encoding="utf-8", errors="ignore").splitlines()
         if re.search(r"07 Planner/Habits|type: habit-log", l) and not re.search(r"\bno\b|\bold\b", l)]
check("no page or setting sends check-ins to 07 Planner/Habits", not _said, _said)
for _doc in ("AGENTS.md", "03 My Life/README.md", "07 Planner/README.md"):
    check(f"{_doc} says a habit's check-ins are in the habit note", "Check-ins" in (ROOT / _doc).read_text(encoding="utf-8"))

# --- a fresh vault's keys (ICOR-80, 2026-12-07): ⌘⇧J Context, ⌘⇧N New object, ⌘⇧↵ Write a new note in full screen ----
_hk = json.loads((ROOT / ".obsidian/hotkeys.json").read_text(encoding="utf-8"))
for _cmd, _key in (("icor-for-life-objects:context-go", "J"), ("icor-for-life-objects:new-object", "N"), ("icor-for-life-interface:write-new", "Enter")):
    check(f"hotkeys.json seeds ⌘⇧{_key} for {_cmd}", _hk.get(_cmd) == [{"modifiers": ["Mod", "Shift"], "key": _key}], _hk.get(_cmd))
check("Obsidian's own ⌘⇧N (Create new note in new tab) is taken off, so ⌘⇧N is New object's alone",
      _hk.get("file-explorer:new-file-in-new-pane") == [], _hk.get("file-explorer:new-file-in-new-pane"))
_combos = [(tuple(sorted(h["modifiers"])), h["key"].lower(), c) for c, hs in _hk.items() for h in hs]
_dups = sorted({c for m, k, c in _combos if sum(1 for m2, k2, _ in _combos if (m2, k2) == (m, k)) > 1})
check("no two seeded commands share a key", not _dups, _dups)
# Obsidian's own default keys these could meet (1.11): none is ⌘⇧J or ⌘⇧↵; ⌘⇧N is taken off above
_obsidian = {(("Mod", "Shift"), "n"): "file-explorer:new-file-in-new-pane", (("Alt", "Mod", "Shift"), "enter"): "editor:open-link-in-new-window",
             (("Mod", "Shift"), "f"): "global-search:open", (("Mod", "Shift"), "w"): "workspace:close-window", (("Mod", "Shift"), "t"): "workspace:undo-close-pane"}
_meets = [(c, _obsidian[(m, k)]) for m, k, c in _combos if (m, k) in _obsidian and _hk.get(_obsidian[(m, k)]) != []]
check("no seeded key is one of Obsidian's own that is still on", not _meets, _meets)

# --- privacy: the repository is public and published by Paperless Movement S.L. ------------------------------------
# No tracked file names a maintainer's home folder, a personal GitHub identity or a private person's surname
# (2026-12-07). Placeholders such as /Users/you or /Users/someone are fine.
_priv = re.compile(r"/Users/(?!you\b|someone\b|me\b|x\b|sam\b|a\b|t\b)[A-Za-z][\w.-]*/|\d+\+[\w-]+@users\.noreply\.github\.com|R(?:oe|ö)dl\b")
_tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True).stdout.splitlines()
_hits = []
for _f in _tracked:
    _p = ROOT / _f
    if _p.suffix.lower() in (".png", ".jpg", ".jpeg", ".pdf", ".sqlite", ".webp") or not _p.is_file():
        continue
    _m = _priv.search(_p.read_text(encoding="utf-8", errors="ignore"))
    if _m:
        _hits.append(f"{_f}: {_m.group(0)[:12]}")
check("no tracked file names a home folder, a personal GitHub identity or a private surname", not _hits, _hits[:5])

print(f"OK {checks} cases held" if not fails else f"FAIL {len(fails)} of {checks} cases")
sys.exit(1 if fails else 0)

# --- a canvas in the Inbox that lays out real notes is not a capture (R3-25, qualification run 3, 2026-12-02) ---------
import shutil as _sh, tempfile as _tf
with _tf.TemporaryDirectory() as _td:
    _v = Path(_td) / "v"
    _sh.copytree(ROOT, _v, ignore=_sh.ignore_patterns(".git", "node_modules", "release", "tests"))
    (_v / "00 Inbox/Empty idea.canvas").write_text(json.dumps({"nodes": [], "edges": []}))
    (_v / "00 Inbox/Shed plan.canvas").write_text(json.dumps({"nodes": [
        {"id": "a", "type": "file", "file": "03 My Life/Projects/Example.md", "x": 0, "y": 0, "width": 200, "height": 100}],
        "edges": []}))
    _cq = subprocess.run([sys.executable, "-B", str(_v / "_System/Tools/check-quality.py"), str(_v), "--json"],
                         capture_output=True, text=True, cwd=_v)
    _paths = [f["path"] for f in json.loads(_cq.stdout or "{}").get("findings", []) if f["metric"] == "unprocessed_captures"]
    check("an empty canvas in the Inbox is still an unprocessed capture", "00 Inbox/Empty idea.canvas" in _paths, _paths)
    check("a canvas in the Inbox that lays out notes is not a capture", "00 Inbox/Shed plan.canvas" not in _paths, _paths)
