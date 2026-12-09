#!/usr/bin/env python3
"""test-note-scripts.py: the fixture suite behind the scripts that write a
note's frontmatter (set-property, new-entity, new-journal-entry,
stamp-processed), the readers that judge it (check-quality,
validate-scaffold) and the Reading queue in Notes.base.

Copies this folder into a throwaway vault, runs each script from that copy
and asserts what lands on disk. GL-1005 rule 4: a guard nobody has watched go
red is not a guard, so every "still refused" and "still reported" case here
is an input the script must say no to.

Run it with --break-me to prove the suite itself can go red: it flips one
assertion's expectation and the run must end in FAIL.

Usage:  test-note-scripts.py [--break-me]
Exit 0 = every case held. Exit 1 = a case did not.
"""
import importlib.util, json, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = "_System/Tools"
PY = sys.executable
BREAK = "--break-me" in sys.argv[1:]

fails = []
checks = 0


def check(name, ok, detail=""):
    global checks
    checks += 1
    if ok:
        print(f"  ok   {name}")
    else:
        fails.append(f"{name}: {detail}")
        print(f"  FAIL {name}: {detail}")


def fresh(tmp, name):
    """A vault with the shipped rooms and scripts and nothing of myPKA's."""
    vault = Path(tmp) / name
    shutil.copytree(ROOT, vault, symlinks=True,
                    ignore=shutil.ignore_patterns(".git", ".obsidian", "__pycache__", ".mypka"))
    (vault / SCRIPTS / "resolve.py").unlink(missing_ok=True)
    return vault


def run(vault, script, *args):
    return subprocess.run([PY, str(vault / SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8")


def write(vault, rel, text):
    p = vault / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8"))
    return p


def frontmatter_line(path, field):
    for line in path.read_bytes().decode("utf-8").splitlines():
        if line.startswith(field + ":"):
            return line
    return None


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def no_traceback(r):
    return "Traceback" not in r.stderr


def findings_for(vault, rel):
    r = run(vault, "check-quality.py", vault, "--json")
    return [f for f in json.loads(r.stdout)["findings"] if f.get("path") == rel]


def set_property_cases(tmp):
    print("set-property.py")
    v = fresh(tmp, "sp")
    note = write(v, "03 My Life/Projects/Walk.md", "---\ntype: project\n---\n\nBody\n")
    link = "[[03 My Life/Goals/Ride 4,000 miles]]"
    r = run(v, "set-property.py", note, "goal", link, "--root", v)
    check("a wikilink value lands double-quoted",
          frontmatter_line(note, "goal") == 'goal: "%s"' % link,
          repr(frontmatter_line(note, "goal")) + r.stderr)
    CQ = load("cq_sp", v / SCRIPTS / "check-quality.py")
    front = CQ.split_front(note.read_text(encoding="utf-8"))[0]
    check("the reader gets a string equal to the wikilink",
          CQ.parse_front(front).get("goal") == link)
    try:
        import yaml
    except ImportError:
        print("  skip a YAML library agrees: no PyYAML here")
    else:
        check("a YAML library agrees", yaml.safe_load(front).get("goal") == link)
    r = run(v, "set-property.py", note, "goal", link, "--root", v)
    check("the same value again is already there", "already" in r.stdout, r.stdout)

    note = write(v, "03 My Life/Projects/Old.md",
                 "---\ntype: project\ngoal: %s\n---\n" % link)
    run(v, "set-property.py", note, "goal", link, "--root", v)
    check("a bare link an older version wrote is repaired",
          frontmatter_line(note, "goal") == 'goal: "%s"' % link,
          repr(frontmatter_line(note, "goal")))

    note = write(v, "03 My Life/Projects/Embed.md", "---\ntype: project\n---\n")
    run(v, "set-property.py", note, "goal", "![[x.png]]", "--root", v)
    check("an embed is quoted too",
          frontmatter_line(note, "goal") == 'goal: "![[x.png]]"')

    note = write(v, "03 My Life/Projects/Crlf.md", "---\r\ntype: project\r\n---\r\nBody\r\n")
    run(v, "set-property.py", note, "goal", link, "--root", v)
    check("a CRLF note keeps its line endings",
          note.read_bytes() == ('---\r\ntype: project\r\ngoal: "%s"\r\n---\r\nBody\r\n'
                                % link).encode("utf-8"), repr(note.read_bytes()))

    note = write(v, "03 My Life/Habits/Plain.md", "---\ntype: habit\n---\n")
    for value in ("active", "see [[A]] and more", "[[A]] and more", "[a, b]", '"already quoted"'):
        run(v, "set-property.py", note, "name", value, "--root", v)
        check("a non-wikilink value is written byte for byte: %s" % value,
              frontmatter_line(note, "name") == "name: %s" % value,
              repr(frontmatter_line(note, "name")))


def new_entity_cases(tmp):
    print("new-entity.py")
    v = fresh(tmp, "ne")
    write(v, "10 Files/Documents/Example Invoice.pdf", "pdf")
    r = run(v, "new-entity.py", "document", "Test contract", "--set", "doc_type=contract",
            "--set", "source_file=[[Example Invoice.pdf]]", "--link", "[[Health]]", "--root", v)
    note = v / "04 Notes/Test contract.md"
    check("--set with a wikilink lands double-quoted", note.is_file() and
          frontmatter_line(note, "source_file") == 'source_file: "[[Example Invoice.pdf]]"',
          r.stdout + r.stderr)
    check("--set with a plain value stays bare",
          note.is_file() and frontmatter_line(note, "doc_type") == "doc_type: contract")
    text = note.read_text(encoding="utf-8") if note.is_file() else ""
    check("--link is unchanged", '- "[[Health]]"' in text or '["[[Health]]"]' in text, text[:300])
    SP = load("sp_ne", v / SCRIPTS / "set-property.py")
    NE = load("ne_ne", v / SCRIPTS / "new-entity.py")
    same = all(SP.yaml_scalar(s) == NE.yaml_scalar(s)
               for s in ("[[A]]", "![[A.png]]", 'x "y"', "[[a]] b", '[[a"b]]', "[[Ü]]", "plain"))
    check("set-property and new-entity carry the same yaml_scalar", same)

    # a type the person added (Objects' New type writes exactly this): the script takes it from the schema
    import json
    sp = v / "_System/schema.json"
    schema = json.loads(sp.read_text(encoding="utf-8"))
    schema["types"]["tool"] = {"label": "Tool", "description": "Tool, a type you added.", "folder": "06 Sources/Tools",
                               "template": "tool.md", "icon": "wrench", "owner": "you", "required": [],
                               "fields": ["created", "tags", "website", "projects", "key_elements", "topics"], "values": {},
                               "links": {"projects": {"to": "project", "many": True}, "key_elements": {"to": "key-element", "many": True},
                                         "topics": {"to": "topic", "many": True}}, "color": "#5fb3d9"}
    sp.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    write(v, "_System/Templates/tool.md", "---\ntype: tool\nwebsite: \ncreated: {{date}}\nprojects: []\nkey_elements: []\ntopics: []\ntags: []\n---\n\n# {{title}}\n")
    r = run(v, "new-entity.py", "tool", "Obsidian", "--set", "website=https://obsidian.md", "--link", "[[Health]]", "--root", v)
    tool = v / "06 Sources/Tools/Obsidian.md"
    check("an added type: new-entity.py files it in its folder, made on first use", tool.is_file(), r.stdout + r.stderr)
    check("an added type: its link field and its own field are filled",
          tool.is_file() and '[[Health]]' in frontmatter_line(tool, "key_elements") and frontmatter_line(tool, "website") == "website: https://obsidian.md")
    r = run(v, "new-entity.py", "tool", "Other", "--set", "colour=red", "--root", v)
    check("an added type: a field it does not have is refused", r.returncode != 0 and "not a field" in r.stdout + r.stderr, r.stdout + r.stderr)
    r = run(v, "new-entity.py", "--list", "--root", v)
    check("an added type: --list shows it", "06 Sources/Tools" in r.stdout, r.stdout)

    # a kind of another type: a restaurant is a kind of company, so a person's companies can hold one
    schema = json.loads(sp.read_text(encoding="utf-8"))
    schema["types"]["restaurant"] = {"label": "Restaurant", "description": "x", "folder": "05 Contacts/Companies/Restaurants",
                                     "template": "restaurant.md", "icon": "utensils", "owner": "you", "required": [], "extends": "company",
                                     "fields": ["created", "tags", "name", "industry", "website", "people", "rating"], "values": {},
                                     "links": {"people": {"to": "person", "many": True}}}
    sp.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    write(v, "_System/Templates/restaurant.md", "---\ntype: restaurant\nname: {{title}}\nrating: \ncreated: {{date}}\npeople: []\ntags: []\n---\n\n# {{title}}\n")
    r = run(v, "new-entity.py", "restaurant", "Luv", "--set", "rating=5", "--root", v)
    check("a kind of company: new-entity.py files it in its own folder", (v / "05 Contacts/Companies/Restaurants/Luv.md").is_file(), r.stdout + r.stderr)
    r = run(v, "new-entity.py", "person", "Guest Cook", "--link", "[[Luv]]", "--root", v)
    guest = v / "05 Contacts/People/Guest Cook.md"
    check("a kind of company: a person's companies can hold a restaurant", guest.is_file() and "[[Luv]]" in frontmatter_line(guest, "companies"), r.stdout + r.stderr)


    # an artifact (2026-12-09): made in a Workbench folder of its own, 08 Workbench/<date> <Title>/<Title>.md, its page
    # beside it; filed to 10 Files/Artifacts/<Title>/ unchanged by file-artifact.py when the person keeps it
    import datetime as _dt
    today = _dt.date.today().isoformat()
    write(v, "03 My Life/Projects/Launch page.md", "---\ntype: project\nstatus: active\ngoal: \"[[Health]]\"\n---\n")
    write(v, "09 AI/Bots/Scout/Scout.md", "---\ntype: bot\nname: Scout\n---\nRole.\n")
    r = run(v, "new-entity.py", "artifact", "Launch dashboard", "--set", "artifact_type=dashboard", "--link", "[[Launch page]]", "--link", "[[Scout]]", "--root", v)
    work = v / ("08 Workbench/%s Launch dashboard" % today)
    art = work / "Launch dashboard.md"
    check("an artifact: new-entity.py makes it in a Workbench folder of its own", art.is_file(), r.stdout + r.stderr)
    check("an artifact: nothing lands in 10 Files/Artifacts while it is made", not (v / "10 Files/Artifacts/Launch dashboard").exists())
    check("an artifact: new-entity.py says where the page goes",
          ("08 Workbench/%s Launch dashboard/Launch dashboard.html" % today) in r.stdout, r.stdout)
    check("an artifact: type, entry, version and status",
          art.is_file() and frontmatter_line(art, "type") == "type: artifact" and frontmatter_line(art, "entry") == "entry: Launch dashboard.html"
          and frontmatter_line(art, "version") == "version: 1" and frontmatter_line(art, "status") == "status: draft",
          art.read_text(encoding="utf-8")[:400] if art.is_file() else "")
    check("an artifact: the project and the bot are linked",
          art.is_file() and "[[Launch page]]" in frontmatter_line(art, "projects") and frontmatter_line(art, "made_by") == 'made_by: "[[Scout]]"',
          art.read_text(encoding="utf-8")[:400] if art.is_file() else "")
    check("an artifact: the history starts with its first version", art.is_file() and "version 1: first version." in art.read_text(encoding="utf-8"))
    r = run(v, "new-entity.py", "artifact", "Launch dashboard", "--set", "artifact_type=chart", "--root", v)
    check("an artifact: a second one with the same title the same day is refused", r.returncode != 0 and "already exists" in r.stdout + r.stderr, r.stdout + r.stderr)
    r = run(v, "new-entity.py", "artifact", "No kind", "--root", v)
    check("an artifact: artifact_type is required", r.returncode != 0 and "artifact_type" in r.stdout + r.stderr, r.stdout + r.stderr)
    r = run(v, "new-entity.py", "artifact", "Odd kind", "--set", "artifact_type=spreadsheet", "--root", v)
    check("an artifact: a kind outside the schema is refused", r.returncode != 0 and "must be one of" in r.stdout + r.stderr, r.stdout + r.stderr)
    r = run(v, "new-entity.py", "artifact", "Habit tracker", "--set", "artifact_type=app", "--root", v)
    check("an artifact: a mini app is a kind (app)", r.returncode == 0 and (v / ("08 Workbench/%s Habit tracker/Habit tracker.md" % today)).is_file(), r.stdout + r.stderr)
    write(v, "08 Workbench/2026-12-01 Launch/brief - Launch.md", "What.\n")
    r = run(v, "new-entity.py", "artifact", "Launch board", "--set", "artifact_type=dashboard", "--page", "md", "--in", "08 Workbench/2026-12-01 Launch", "--root", v)
    board = v / "08 Workbench/2026-12-01 Launch/Launch board.md"
    check("an artifact: --in makes it in a work folder that is there, --page md makes the note its page",
          board.is_file() and frontmatter_line(board, "entry") == "entry: Launch board.md" and "in the note itself" in r.stdout, r.stdout + r.stderr)
    r = run(v, "new-entity.py", "artifact", "Elsewhere", "--set", "artifact_type=chart", "--in", "04 Notes", "--root", v)
    check("an artifact: --in outside the Workbench is refused", r.returncode != 0 and "--in" in r.stdout + r.stderr, r.stdout + r.stderr)
    r = run(v, "new-entity.py", "note", "Plain", "--in", "08 Workbench/2026-12-01 Launch", "--link", "[[Launch page]]", "--root", v)
    check("--in is only for an artifact", r.returncode != 0 and "only apply" in r.stdout + r.stderr, r.stdout + r.stderr)
    r = run(v, "new-entity.py", "--list", "--root", v)
    check("an artifact: --list shows its folder", "10 Files/Artifacts" in r.stdout, r.stdout)

    # filing a kept artifact: the note, its page and its data move unchanged; status final; the empty work folder to Done
    write(v, "08 Workbench/%s Launch dashboard/Launch dashboard.html" % today, "<!doctype html><title>x</title>\n")
    write(v, "08 Workbench/%s Launch dashboard/Launch dashboard.data.js" % today, "window.DATA = {};\n")
    write(v, "08 Workbench/%s Launch dashboard/.work/tools/gather.py" % today, "print(1)\n")
    write(v, "04 Notes/About the launch.md", "---\ntype: note\n---\nSee [[Launch dashboard]].\n")
    r = run(v, "file-artifact.py", "Launch dashboard", "--dry-run", "--root", v)
    check("file-artifact: --dry-run moves nothing", r.returncode == 0 and art.is_file() and "DRY" in r.stdout, r.stdout + r.stderr)
    r = run(v, "file-artifact.py", "Launch dashboard", "--root", v)
    filed = v / "10 Files/Artifacts/Launch dashboard"
    check("file-artifact: note, page and data move to 10 Files/Artifacts/<Title>/ unchanged",
          r.returncode == 0 and all((filed / n).is_file() for n in ("Launch dashboard.md", "Launch dashboard.html", "Launch dashboard.data.js")),
          r.stdout + r.stderr)
    check("file-artifact: status becomes final", frontmatter_line(filed / "Launch dashboard.md", "status") == "status: final")
    check("file-artifact: the empty work folder, with its .work/, moves to Done",
          not work.exists() and (v / ("08 Workbench/Done/%s Launch dashboard/.work/tools/gather.py" % today)).is_file(), r.stdout)
    r = run(v, "file-artifact.py", "Launch board", "--root", v)
    check("file-artifact: a work folder with other work in it stays",
          r.returncode == 0 and (v / "10 Files/Artifacts/Launch board/Launch board.md").is_file()
          and (v / "08 Workbench/2026-12-01 Launch/brief - Launch.md").is_file() and "stays" in r.stdout, r.stdout + r.stderr)
    write(v, "08 Workbench/%s Habit tracker/Habit tracker.html" % today, "<!doctype html><title>t</title>\n")
    write(v, "04 Notes/Pinned.md", "---\ntype: note\n---\n[[08 Workbench/%s Habit tracker/Habit tracker|tracker]]\n" % today)
    r = run(v, "file-artifact.py", "Habit tracker", "--root", v)
    check("file-artifact: a link by Workbench path is named and nothing moves",
          r.returncode != 0 and "04 Notes/Pinned.md" in r.stdout and (v / ("08 Workbench/%s Habit tracker/Habit tracker.md" % today)).is_file(),
          r.stdout + r.stderr)
    r = run(v, "file-artifact.py", "Nothing here", "--root", v)
    check("file-artifact: an unknown title is refused", r.returncode != 0 and "no artifact" in r.stdout, r.stdout)
    r = run(v, "new-entity.py", "artifact", "Launch dashboard", "--set", "artifact_type=chart", "--root", v)
    check("an artifact: a title already filed is refused", r.returncode != 0 and "already exists" in r.stdout + r.stderr, r.stdout + r.stderr)


    # a video: the file in 10 Files/Videos, its note in 04 Notes/Videos (2026-11-30)
    write(v, "10 Files/Videos/Demo walk-through.mp4", "mp4")
    r = run(v, "new-entity.py", "video", "Demo walk-through", "--set", "video_type=screen-recording",
            "--set", "source_file=[[Demo walk-through.mp4]]", "--link", "[[Launch page]]", "--root", v)
    vid = v / "04 Notes/Videos/Demo walk-through.md"
    check("a video: new-entity.py files its note in 04 Notes/Videos", vid.is_file(), r.stdout + r.stderr)
    check("a video: type, kind, file and project", vid.is_file() and frontmatter_line(vid, "type") == "type: video"
          and frontmatter_line(vid, "video_type") == "video_type: screen-recording" and "Demo walk-through.mp4" in frontmatter_line(vid, "source_file")
          and "[[Launch page]]" in frontmatter_line(vid, "projects"), vid.read_text(encoding="utf-8")[:400] if vid.is_file() else "")
    r = run(v, "new-entity.py", "video", "No kind", "--set", "source_file=[[Demo walk-through.mp4]]", "--root", v)
    check("a video: video_type is required", r.returncode != 0 and "video_type" in r.stdout + r.stderr, r.stdout + r.stderr)


def habit_checkin_cases(tmp):
    """A habit's check-ins live in the habit note, the Check-ins table at its end (2026-12-03)."""
    print("habit check-ins: new-entity.py and check-quality.py")
    v = fresh(tmp, "habits")
    r = run(v, "new-entity.py", "habit", "Morning walk", "--link", "[[Run a marathon]]", "--root", v)
    note = v / "03 My Life/Habits/Morning walk.md"
    text = note.read_text(encoding="utf-8") if note.is_file() else ""
    check("a new habit ends with the empty Check-ins section, ready for the Planner",
          r.returncode == 0 and text.endswith("## Check-ins\n<!-- habit-log: schema=streak -->\n\n| Date | Y/N | Note |\n| --- | --- | --- |\n"),
          r.stdout + r.stderr + text[-200:])
    write(v, "07 Planner/Habits/Read log.md",
          '---\ntype: habit-log\nhabit: "[[Read]]"\n---\n## Log\n<!-- habit-log: schema=streak -->\n| Date | Y/N | Note |\n|---|---|---|\n'
          "| 2026-11-30 | Y | |\n| 2026-11-29 | N | tired |\n")
    r = run(v, "new-entity.py", "habit", "Read", "--root", v)
    text = (v / "03 My Life/Habits/Read.md").read_text(encoding="utf-8") if (v / "03 My Life/Habits/Read.md").is_file() else ""
    check("a new habit whose old log is still in 07 Planner/Habits starts with its check-ins",
          r.returncode == 0 and text.endswith("| --- | --- | --- |\n| 2026-11-30 | Y |  |\n| 2026-11-29 | N | tired |\n")
          and text.count("## Check-ins") == 1 and "carried 2 check-in(s) from 07 Planner/Habits/Read log.md" in r.stdout,
          r.stdout + r.stderr + text[-300:])
    got = findings_for(v, "07 Planner/Habits/Read log.md")
    check("check-quality flags the leftover log: move into the habit note",
          len(got) == 1 and got[0]["action"].startswith("Move into the habit note") and "03 My Life/Habits/Read.md" in got[0]["message"], str(got))
    check("check-quality no longer expects a log note: a habit without one has no finding",
          not findings_for(v, "03 My Life/Habits/Morning walk.md"), str(findings_for(v, "03 My Life/Habits/Morning walk.md")))
    with open(note, "a", encoding="utf-8") as fh:
        fh.write("| 2026-12-02 | Y |  |\n| 2026-12-01 | maybe |  |\n")
    got = [f for f in findings_for(v, "03 My Life/Habits/Morning walk.md") if f["metric"] == "enum_violations"]
    check("check-quality reads the Check-ins in the habit note: a marker outside Y, N, _ is a finding",
          len(got) == 1 and "2026-12-01" in got[0]["message"] and "`maybe`" in got[0]["message"], str(got))
    HC = load("hc_hc", v / SCRIPTS / "habit-checkins.py")
    crlf = "---\r\ntype: habit\r\n---\r\nWhy.\r\n"
    out, n = HC.with_checkins(crlf, [{"date": "2026-11-30", "mark": "Y", "note": ""}])
    check("a CRLF habit note keeps its line endings and every byte above the section",
          n == 1 and out.startswith(crlf) and "\n" not in out.replace("\r\n", ""), repr(out))
    r = run(v, "habit-checkins.py", "Read", "--root", v)
    check("habit-checkins.py reads a habit's check-ins and names an old log still left",
          r.returncode == 0 and r.stdout.startswith("OK 03 My Life/Habits/Read.md: 2 check-in(s)") and "Read log.md" in r.stdout,
          r.stdout + r.stderr)


def journal_cases(tmp):
    print("new-journal-entry.py")
    v = fresh(tmp, "nj")
    r = run(v, "new-journal-entry.py", "--date", "2024-03-05", "--slug", "old-entry",
            "--journal-type", "thought", "--original", "words", "--root", v)
    note = v / "02 Journal/2024/03/2024-03-05_old-entry.md"
    check("--date drives created", note.is_file() and
          frontmatter_line(note, "created") == "created: 2024-03-05", r.stdout + r.stderr)
    check("--date still drives date",
          note.is_file() and frontmatter_line(note, "date") == "date: 2024-03-05")
    check("a journal entry carries no invented field",
          not [f for f in findings_for(v, note.relative_to(v).as_posix())
               if f.get("metric") == "invented_fields"])


def inline_object_cases(tmp):
    """Inline objects (2026-12-04): an object made from a line of a note carries `from`, the link to that note,
    on every type (the schema's `shared`); a journal entry's title is the line, word for word; the fields a type shows
    while writing (`quick`) are its own."""
    print("inline objects: from, the journal's title, quick")
    v = fresh(tmp, "io")
    write(v, "01 Daily Notes/2026/12/2026-12-04.md", "Lunch with Ana: the plan?\n")
    r = run(v, "new-entity.py", "journal", "Lunch with Ana: the plan?", "--journal-type", "interaction", "--original", "words",
            "--date", "2026-12-04", "--from", "[[2026-12-04]]", "--root", v)
    entry = v / "02 Journal/2026/12/2026-12-04_lunch-with-ana-the-plan.md"
    check("new-entity: a journal entry from a line keeps the line as its title, colon and question mark included",
          entry.is_file() and frontmatter_line(entry, "title") == 'title: "Lunch with Ana: the plan?"', r.stdout + r.stderr)
    check("new-entity: the journal entry links the note it was made in",
          entry.is_file() and frontmatter_line(entry, "from") == 'from: "[[2026-12-04]]"')
    r = run(v, "new-entity.py", "note", "Plan for Ana", "--set", "note_type=idea", "--link", "[[Health]]", "--from", "2026-12-04", "--root", v)
    note = v / "04 Notes/Plan for Ana.md"
    check("new-entity: --from on any type writes from, the template untouched",
          note.is_file() and frontmatter_line(note, "from") == 'from: "[[2026-12-04]]"'
          and "from:" not in (v / "_System/Templates/note.md").read_text(encoding="utf-8"), r.stdout + r.stderr)
    r = run(v, "new-entity.py", "note", "Nowhere", "--set", "note_type=idea", "--link", "[[Health]]", "--from", "[[1999-01-01]]", "--root", v)
    check("new-entity: --from a note that does not exist is refused, nothing written",
          r.returncode != 0 and "does not exist" in r.stdout + r.stderr and not (v / "04 Notes/Nowhere.md").exists(), r.stdout + r.stderr)
    r = run(v, "new-entity.py", "note", "Via set", "--set", "note_type=idea", "--link", "[[Health]]", "--set", "from=[[2026-12-04]]", "--root", v)
    check("new-entity: from goes through --from, not --set", r.returncode != 0 and "--from" in r.stdout + r.stderr, r.stdout + r.stderr)
    r = run(v, "new-entity.py", "person", "Odd: name", "--root", v)
    check("new-entity: a colon is still refused in a name that names a file", r.returncode != 0 and "naming rule" in r.stdout + r.stderr)
    check("check-quality: from is no invented field on a journal entry or a note",
          not [f for rel in (entry, note) for f in findings_for(v, rel.relative_to(v).as_posix()) if f["metric"] == "invented_fields"])
    goal = write(v, "03 My Life/Goals/Cook more.md", "---\ntype: goal\nstatus: not-achieved\n---\n")
    r = run(v, "set-property.py", goal, "from", "[[2026-12-04]]", "--root", v)
    check("set-property: from may be set on any type, quoted like every link",
          r.returncode == 0 and frontmatter_line(goal, "from") == 'from: "[[2026-12-04]]"', r.stdout + r.stderr)

    write(v, "04 Notes/Odd from.md", "---\ntype: note\nnote_type: idea\nkey_elements: [\"[[Health]]\"]\nfrom: today\n---\nx\n")
    write(v, "04 Notes/Gone from.md", "---\ntype: note\nnote_type: idea\nkey_elements: [\"[[Health]]\"]\nfrom: \"[[1999-01-01]]\"\n---\nx\n")
    odd = findings_for(v, "04 Notes/Odd from.md")
    check("check-quality: a from that is no link is reported", any(f["metric"] == "enum_violations" and "`from`" in f["message"] for f in odd), odd)
    gone = findings_for(v, "04 Notes/Gone from.md")
    check("check-quality: a from whose note is gone is a dangling link", any(f["metric"] == "dangling_links" for f in gone), gone)

    import json
    sp = v / "_System/schema.json"
    schema = json.loads(sp.read_text(encoding="utf-8"))
    schema["types"]["topic"]["quick"] = ["related_topics", "colour"]
    sp.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    bad = findings_for(v, "_System/schema.json")
    check("check-quality: a quick field the type does not have is reported on the schema",
          any(f["metric"] == "invented_fields" and "`colour`" in f["message"] and "`topic`" in f["message"] for f in bad), bad)
    schema["shared"] = []
    sp.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    check("check-quality: without shared, from is an invented field (the schema is the law)",
          any(f["metric"] == "invented_fields" and "`from`" in f["message"] for f in findings_for(v, note.relative_to(v).as_posix())))


def stamp_name_cases(tmp):
    """3.0 (2026-11-23): a scratchpad is never stamped. Every name shape, a day or a quick note, is refused with
    a FAIL line and the note is left byte for byte as it was."""
    print("stamp-processed.py refuses a scratchpad")
    v = fresh(tmp, "sn")
    room = "01 Daily Notes/2026/11/"
    for name in ("202611021215.md", "202611021215 - a title.md", "2026-11-02.md", "my notes.md"):
        note = write(v, room + name, "typed\n")
        r = run(v, "stamp-processed.py", note, "--summary", "s", "--into", "[[Health]]")
        check("%s is refused and left as it was" % name,
              r.returncode == 1 and r.stderr.startswith("FAIL") and "never stamped" in r.stderr and no_traceback(r)
              and note.read_text(encoding="utf-8") == "typed\n", r.stdout + r.stderr)


def capture_fixture(v, name, folder="Scanner Inbox"):
    data = b"%PDF " + name.encode("utf-8")
    cap = v / "00 Inbox" / folder / name
    cap.parent.mkdir(parents=True, exist_ok=True)
    cap.write_bytes(data)
    (v / "10 Files/Documents").mkdir(parents=True, exist_ok=True)
    (v / "10 Files/Documents" / name).write_bytes(data)
    note = write(v, "04 Notes/%s wrapper.md" % name,
                 '---\ntype: document\ndoc_type: other\nsource_file: "[[%s]]"\n---\n' % name)
    return note, cap


def stamp_capture_cases(tmp):
    print("stamp-processed.py, --capture")
    v = fresh(tmp, "sc")
    for label, name, ref in (("a plain path", "a.pdf", None),
                             ("the slot form", "b.pdf", "concept:inbox/scanner/b.pdf"),
                             ("the folder-name form", "c.pdf", "concept:inbox/Scanner Inbox/c.pdf")):
        note, cap = capture_fixture(v, name)
        r = run(v, "stamp-processed.py", note, "--summary", "filed", "--into", "[[Health]]",
                "--capture", ref or cap)
        check("%s stamps the note and clears the inbox" % label,
              r.returncode == 0 and not cap.exists()
              and frontmatter_line(note, "processed") == "processed: true", r.stdout + r.stderr)
    note, cap = capture_fixture(v, "ow.pdf", "Outer World")
    r = run(v, "stamp-processed.py", note, "--summary", "filed", "--into", "[[Health]]",
            "--capture", "concept:inbox/outer_world/ow.pdf")
    check("the outer_world slot resolves", r.returncode == 0 and not cap.exists(), r.stderr)

    note, cap = capture_fixture(v, "d.pdf")
    for ref in ("concept:nosuch/d.pdf", "concept:", "concept:notes/d.pdf",
                "concept:inbox/../../secret.pdf", "concept:inbox/scanner/missing.pdf"):
        r = run(v, "stamp-processed.py", note, "--summary", "filed", "--into", "[[Health]]",
                "--capture", ref)
        check("%s is a FAIL line and touches nothing" % ref,
              r.returncode == 1 and r.stderr.startswith("FAIL") and no_traceback(r)
              and cap.exists() and frontmatter_line(note, "processed") is None,
              r.stdout + r.stderr)

    # Where myPKA shares the folder its resolver decides, so a member's own
    # home is honoured; a stub stands in for it here because this suite runs
    # in the public Scaffold too.
    v = fresh(tmp, "sr")
    note, cap = capture_fixture(v, "e.pdf", "My Scans")
    write(v, SCRIPTS + "/resolve.py",
          "from pathlib import Path\n"
          "HERE = Path(__file__).resolve().parents[3]\n"
          "class ResolveError(Exception):\n    pass\n"
          "def load(root):\n    return root\n"
          "def resolve_ref(ref, **kw):\n"
          "    if ref.endswith('bad.pdf'):\n"
          "        raise ResolveError('E_UNKNOWN_CONCEPT nosuch: not a concept')\n"
          "    return Path(kw['bindings']) / '00 Inbox/My Scans' / ref.rsplit('/', 1)[1]\n")
    r = run(v, "stamp-processed.py", note, "--summary", "filed", "--into", "[[Health]]",
            "--capture", "concept:inbox/scanner/bad.pdf")
    check("a resolver refusal is a FAIL line, not a traceback",
          r.returncode == 1 and "E_UNKNOWN_CONCEPT" in r.stderr and no_traceback(r), r.stderr)
    r = run(v, "stamp-processed.py", note, "--summary", "filed", "--into", "[[Health]]",
            "--capture", "concept:inbox/scanner/e.pdf")
    check("resolve.py beside the script decides", r.returncode == 0 and not cap.exists(),
          r.stdout + r.stderr)


def quality_cases(tmp):
    print("check-quality.py")
    v = fresh(tmp, "cq")
    head = ('---\ntype: pdf-highlight\nhighlight_id: h1\nsource_file: "[[paper.pdf]]"\npage: 1\n'
            "anchor: rect\nrects: %s\ncolor: yellow\ncreated: 2026-11-02\n"
            'canvases: []\nlinked_notes: []\ncssclasses: [icor-pdf-highlight]\n---\n\n%s\n')
    write(v, "10 Files/Documents/paper.pdf", "pdf")
    one = "04 Notes/Highlights/one.md"
    many = "04 Notes/Highlights/many.md"
    write(v, one, head % ("[[72.5, 400, 300, 520]]", "> a quote"))
    write(v, many, head % ("[[72.5, 400, 300, 520], [72.5, 380, 300, 396]]", "See [[Missing note]]."))
    dangling = lambda rel: [f for f in findings_for(v, rel) if f.get("metric") == "dangling_links"]
    check("one rect is no dangling link", not dangling(one), str(dangling(one)))
    got = dangling(many)
    check("a real dangling link beside two rects is still reported",
          len(got) == 1 and "Missing note" in got[0]["message"], str(got))

    q = "04 Notes/quoted.md"
    write(v, q, '---\ntype: note\nnote_type: other\ntopics: ["[[Gone topic]]"]\n---\n\ntext\n')
    check("a quoted frontmatter link to nothing is still reported",
          [f for f in dangling(q) if "Gone topic" in f["message"]], str(dangling(q)))

    CQ = load("cq_cq", v / SCRIPTS / "check-quality.py")
    LS = load("ls_cq", v / SCRIPTS / "life-snapshot.py")
    for raw, want in (("idea_status: open   # x", "open"),
                      ('k: "a # b"', "a # b"),
                      ("k: 'a # b'", "a # b"),
                      ('k: "a \\" # b" # c', 'a \\" # b'),
                      ("k: 'it''s # b' # c", "it''s # b"),
                      ("k: it's # b", "it's"),
                      ("k: a#b", "a#b"),
                      ("k: https://x.y/#z", "https://x.y/#z"),
                      ("k: [[Note#Heading]]", ["[Note#Heading]"]),
                      ('k: ["a # b", c] # d', ["a # b", "c"]),
                      ("k: # only a comment\n  - one\n  - two # x", ["one", "two"])):
        got = CQ.parse_front(raw)
        got = got.get("idea_status", got.get("k"))
        check("parse_front reads %r" % raw, got == want, repr(got))
        check("life-snapshot's fallback agrees on %r" % raw,
              LS._fb_parse_front(raw) == CQ.parse_front(raw), repr(LS._fb_parse_front(raw)))

    # Any note nothing links to yet is an orphan, whatever made it, so the
    # vault links to these two the way a member would.
    write(v, "03 My Life/Key Elements/Ideas.md",
          "---\ntype: key-element\n---\n\n[[My idea]], [[Inline]]\n")
    idea = "04 Notes/My idea.md"
    (v / idea).write_bytes((v / "_System/Templates/idea.md").read_bytes())
    check("a note made from the idea template has no findings",
          not findings_for(v, idea), str(findings_for(v, idea)))
    check("the idea template's idea_status is a clean enum",
          CQ.parse_front(CQ.split_front((v / idea).read_text(encoding="utf-8"))[0])
          .get("idea_status") == "open")
    note = "04 Notes/Inline.md"
    write(v, note, '---\ntype: note\nnote_type: idea\nidea_status: open   # open | parked\n'
                   'key_elements:                # the link rule\n  - "[[Health]]"\n---\n')
    check("an inline comment is no enum violation and hides no list",
          not findings_for(v, note), str(findings_for(v, note)))

    enum = lambda rel: [f for f in findings_for(v, rel) if f.get("metric") == "enum_violations"]
    days = "03 My Life/Habits/Ride three times a week.md"
    write(v, days, "---\ntype: habit\nname: Ride three times a week\nstatus: active\n"
                   "cadence: weekly\ncadence_days: [tue, thu, sat]\n---\n\nSee [[Ideas]].\n")
    check("a list of options is no enum violation when every item is one",
          not enum(days), str(enum(days)))
    odd = days.replace("Ride", "Run")
    write(v, odd, "---\ntype: habit\nname: Run\nstatus: active\n"
                  "cadence: weekly\ncadence_days: [tue, someday]\n---\n\nSee [[Ideas]].\n")
    got = enum(odd)
    check("an item outside the options is still reported, by itself",
          len(got) == 1 and "`someday`" in got[0]["message"], str(got))

    # a draft project may wait for its goal (2026-12-02); an active one may not
    draft = "03 My Life/Projects/Maybe a podcast.md"
    write(v, draft, "---\ntype: project\nstatus: draft\ngoal: \ncreated: 2026-12-02\n---\n\nSee [[Ideas]].\n")
    got = [f for f in findings_for(v, draft) if f.get("metric") in ("missing_required_fields", "notes_missing_link")]
    check("a draft project with no goal is neither missing its goal nor linked to nothing", not got, str(got))
    check("draft is one of the project's statuses", not enum(draft), str(enum(draft)))
    started = "03 My Life/Projects/Started podcast.md"
    write(v, started, "---\ntype: project\nstatus: active\ngoal: \ncreated: 2026-12-02\n---\n\nSee [[Ideas]].\n")
    got = [f for f in findings_for(v, started) if f.get("metric") == "missing_required_fields" and "`goal`" in f["message"]]
    check("an active project with no goal is still missing its goal", len(got) == 1, str(findings_for(v, started)))

    chat = "01 Daily Notes/2026/11/202611021215.md"
    write(v, chat, '---\ntype: scratchpad\ndate: 2026-11-02\nsource: icor-chat\n'
                   'session_ids: ["abc"]\nprocessed: true\nprocessed_summary: "s"\n'
                   'processed_into:\n  - "[[Health]]"\n---\n\nreply\n')
    check("a note saved from Chat carries no invented field",
          not [f for f in findings_for(v, chat) if f.get("metric") == "invented_fields"],
          str(findings_for(v, chat)))
    plant = chat.replace("1215", "1216")
    write(v, plant, "---\ntype: scratchpad\ndate: 2026-11-02\nsessionids: []\n---\n")
    check("a field the schema does not name is still invented",
          [f for f in findings_for(v, plant) if f.get("metric") == "invented_fields"],
          str(findings_for(v, plant)))


def scratchpad_queue_cases(tmp):
    """3.0 (2026-11-23): the scratchpad is never stamped. A written day, a quick note or an old one is no
    backlog: check-quality has no unprocessed-scratchpad queue any more, and no finding on a scratchpad for it."""
    print("check-quality.py, the scratchpad is no queue")
    v = fresh(tmp, "sq")
    for rel in ("01 Daily Notes/2026/01/2026-01-05.md", "01 Daily Notes/2026/01/202601051230.md"):
        write(v, rel, "a thought I may carry somewhere, or leave here\n")
    rep = all_findings(v)
    metrics = rep.get("metrics", rep) if isinstance(rep, dict) else {}
    names = json.dumps(rep)
    check("no unprocessed-scratchpad metric in the report", "unprocessed_scratchpad" not in names, names[:400])
    check("a written scratchpad has no finding about processing",
          not [f for f in rep.get("findings", []) if "Daily Notes" in f.get("file", f.get("path", ""))
               and "process" in f.get("message", "").lower()], str(rep.get("findings", [])[:3]))


def all_findings(vault):
    r = run(vault, "check-quality.py", vault, "--json")
    return json.loads(r.stdout)


def reading_queue_cases(tmp):
    """Member report on 2.2.1, item 3: a reference with no `consumed` field was counted as unread and left out of
    the Reading queue. Since 3.0 the queue is unread sources in 06 Sources; the rule is the same."""
    print("Reading queue vs unread sources")
    v = fresh(tmp, "rq")
    NB = load("nb_rq", v / SCRIPTS / "new-base.py")
    views = {x["name"]: x for x in NB.REGISTRY["source"]["views"]}
    queue = views["Reading queue"]["filters"]
    check("new-base's Reading queue keeps a source unless consumed is true",
          "note.consumed != true" in queue and not any("== false" in f for f in queue),
          str(queue))
    base = (v / "06 Sources/Sources.base").read_text(encoding="utf-8")
    check("the shipped Sources.base says the same", "- note.consumed != true\n" in base
          and "note.consumed == false" not in base)
    ref = "06 Sources/Test Source.md"
    write(v, ref, '---\ntype: source\nsource_type: article\n'
                  'topics: ["[[Knowledge Management]]"]\n---\n\nbody\n')
    unread = lambda rel: [f for f in findings_for(v, rel)
                          if f.get("metric") == "unconsumed_references"]
    check("a source with no consumed field counts as unread", unread(ref),
          str(findings_for(v, ref)))
    for value, want_unread in (("true", False), ("True", False), ("false", True),
                               ("yes", True), ("1", True)):
        rel = "06 Sources/Source %s.md" % value
        write(v, rel, '---\ntype: source\nsource_type: article\nconsumed: %s\n'
                      'topics: ["[[Knowledge Management]]"]\n---\n' % value)
        check("consumed: %s is %s, as the queue's `!= true` reads it"
              % (value, "unread" if want_unread else "read"),
              bool(unread(rel)) == want_unread, str(unread(rel)))


def subfolder_cases(tmp):
    """Member report on 2.2.1, items 4 and 6: the orphan and duplicate checks
    and the project and goal checks (validate-scaffold, now check-quality) looked at the top level
    of an entity folder only."""
    print("subfolders of an entity folder")
    v = fresh(tmp, "sub")
    lonely = "04 Notes/Sub/Lonely.md"
    write(v, lonely, '---\ntype: note\nnote_type: idea\n'
                     'topics: []\n---\n\nNobody links here, and it links nowhere.\n')
    carried = "03 My Life/Habits/Sub/Morning run.md"
    write(v, carried, '---\ntype: habit\ngoals: ["[[Run a marathon]]"]\n---\n')
    alex = "05 Contacts/People/Sub/Alex.md"
    write(v, alex, "---\ntype: person\nname: Alex Rivera\n---\n")
    hl = "04 Notes/Highlights/h1.md"
    write(v, "10 Files/Documents/paper.pdf", "pdf")
    write(v, hl, '---\ntype: pdf-highlight\nhighlight_id: h1\nsource_file: "[[paper.pdf]]"\n'
                 "page: 1\nanchor: rect\nrects: [[1, 2, 3, 4]]\ncolor: yellow\n"
                 "created: 2026-11-02\ncanvases: []\nlinked_notes: []\n"
                 "cssclasses: [icor-pdf-highlight]\n---\n")
    arch = "04 Notes/archive/Old.md"
    write(v, arch, '---\ntype: note\nnote_type: idea\ntopics: ["[[Health]]"]\n---\n')
    rep = all_findings(v)
    orphans = {f["path"] for f in rep["findings"] if f["metric"] == "orphans"}
    dupes = [f for f in rep["findings"] if f["metric"] == "duplicate_entities"]
    check("a note one subfolder down is an orphan", lonely in orphans, str(sorted(orphans)))
    check("a second Alex Rivera one subfolder down is a duplicate",
          any(alex in (f["path"] + f["message"]) for f in dupes), str(dupes))
    check("a habit that links out to the goal it carries is not an orphan", carried not in orphans,
          str(sorted(orphans)))
    check("a pdf-highlight in Notes/Highlights/ is not an orphan", hl not in orphans,
          str(sorted(orphans)))
    check("a note in an archive/ subfolder is not an orphan", arch not in orphans,
          str(sorted(orphans)))

    w = fresh(tmp, "vs")
    write(w, "03 My Life/Projects/Sub/No Goal.md", "---\ntype: project\n---\n")
    write(w, "03 My Life/Goals/Sub/Bad Status.md",
          "---\ntype: goal\nstatus: maybe\n---\n")
    # validate-scaffold.py is retired (3.0); the schema's rules are checked by check-quality.py
    rep_w = all_findings(w)
    found = lambda path: [f for f in rep_w["findings"] if f["path"].endswith(path)]
    check("check-quality: a project in a subfolder still needs a goal",
          any("goal" in (f["message"] + f.get("fix", "")).lower() for f in found("Sub/No Goal.md")), str(found("Sub/No Goal.md")))
    check("check-quality: a goal in a subfolder still has a checked status",
          any("status" in (f["message"] + f.get("fix", "")).lower() for f in found("Sub/Bad Status.md")), str(found("Sub/Bad Status.md")))


def gitignore_case(tmp):
    print(".gitignore")
    repo = Path(tmp) / "ignore"
    repo.mkdir()
    shutil.copy(ROOT / ".gitignore", repo / ".gitignore")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    r = subprocess.run(["git", "check-ignore", ".mypka/state/session.json"], cwd=repo,
                       capture_output=True, text=True)
    check("myPKA's session state is ignored", r.returncode == 0, r.stderr)


def pdf_source_cases(tmp):
    """R2-10 (qualification 2026-12-02): a source keeps its PDF in source_file, so the highlights find it."""
    print("a source with its PDF")
    v = fresh(tmp, "pdfsrc")
    write(v, "10 Files/Documents/A paper to read.pdf", "pdf")
    r = run(v, "new-entity.py", "source", "A paper to read", "--set", "source_type=paper",
            "--set", "source_file=[[A paper to read.pdf]]", "--link", "[[Knowledge Management]]", "--root", v)
    note = v / "06 Sources/A paper to read.md"
    check("new-entity.py makes a source with source_file", note.is_file()
          and frontmatter_line(note, "source_file") == 'source_file: "[[A paper to read.pdf]]"', r.stdout + r.stderr)
    write(v, "06 Sources/Clipped later.md", "---\ntype: source\nsource_type: article\ncreated: 2026-12-02\n"
          "topics: [\"[[Knowledge Management]]\"]\ntags: []\n---\nbody\n")
    r = run(v, "set-property.py", "06 Sources/Clipped later.md", "source_file", "[[A paper to read.pdf]]", "--root", v)
    check("set-property.py gives an existing source its source_file", r.returncode == 0
          and frontmatter_line(v / "06 Sources/Clipped later.md", "source_file") == 'source_file: "[[A paper to read.pdf]]"',
          r.stdout + r.stderr)
    cq = run(v, "check-quality.py", v, "--json")
    rep = json.loads(cq.stdout or "{}")
    bad = [f for f in rep.get("findings", []) if f["metric"] == "invented_fields" and "source_file" in f["message"]]
    check("check-quality takes source_file on a source as a schema field", bool(cq.stdout) and not bad, bad or cq.stderr[-300:])


def no_internal_ids_case(tmp):
    """R2-14: what check-quality tells a member or an AI names no internal SOP, GL or WS id."""
    print("no internal ids in what check-quality says")
    import re
    v = fresh(tmp, "ids")
    write(v, "00 Inbox/2026-11-01 an old capture.md", "---\ntype: note\nnote_type: other\ncreated: 2026-11-01\n---\nwords\n")
    out = run(v, "check-quality.py", v, "--json").stdout + run(v, "check-quality.py", v).stdout
    check("check-quality reports the waiting capture", "an old capture" in out, out[-300:])
    ids = re.findall(r"\b(?:SOP|GL|WS)-\d{3,4}\b", out)
    check("check-quality's report names no SOP, GL or WS id", not ids, ids)



def find_entity_accent_cases(tmp):
    """find-entity matches names accent-insensitively, like Obsidian 1.15.1's search (2 Dec 2026)."""
    v = Path(tmp) / "accents"
    shutil.copytree(ROOT, v, ignore=shutil.ignore_patterns(".git", "node_modules", "release", "tests"))
    (v / "05 Contacts/People/Zoë Café.md").write_text("---\ntype: person\nname: Zoë Café\n---\n", encoding="utf-8")
    for q in ("Zoe Cafe", "zoë café", "ZOE CAFÉ"):
        o = subprocess.run([sys.executable, "-B", str(v / "_System/Tools/find-entity.py"), q, "--root", str(v)],
                           capture_output=True, text=True)
        j = json.loads(o.stdout or "{}")
        check(f"find-entity finds Zoë Café for {q!r}", j.get("count") == 1, o.stdout[-300:] + o.stderr[-300:])


def main():
    with tempfile.TemporaryDirectory(prefix="test-note-scripts.") as tmp:
        set_property_cases(tmp)
        new_entity_cases(tmp)
        habit_checkin_cases(tmp)
        journal_cases(tmp)
        inline_object_cases(tmp)
        stamp_name_cases(tmp)
        stamp_capture_cases(tmp)
        quality_cases(tmp)
        scratchpad_queue_cases(tmp)
        reading_queue_cases(tmp)
        subfolder_cases(tmp)
        gitignore_case(tmp)
        pdf_source_cases(tmp)
        no_internal_ids_case(tmp)
        find_entity_accent_cases(tmp)
    if BREAK:
        check("--break-me: this assertion is wrong on purpose", False, "as planned")
    if fails:
        print("FAIL %d of %d cases" % (len(fails), checks))
        return 1
    print("OK %d cases held" % checks)
    return 0


if __name__ == "__main__":
    sys.exit(main())
