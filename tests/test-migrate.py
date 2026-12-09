#!/usr/bin/env python3
"""test-migrate.py: migrate-to-3.py carries a 2.3 folder, an early 3.0 folder and a stage-numbered 3.0 folder to the Workbench layout.

Each case builds a small vault in a temporary folder, runs the script from this repository (the "3.0 download") dry
and live, and checks what moved, what was rewritten and what was left alone. Exit 0 when every case holds."""
import json, subprocess, sys, tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
SHIPPED = (ROOT / ".icor-for-life/VERSION").read_text().strip()   # the version this download brings
SCRIPT = ROOT / "_System/Tools/migrate-to-3.py"
fails, checks = [], 0


def check(name, ok, detail=""):
    global checks
    checks += 1
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f": {detail}"))
    if not ok:
        fails.append(name)


def write(root: Path, rel: str, text: str):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def run(vault: Path, *args):
    return subprocess.run([sys.executable, str(SCRIPT), str(vault), *args], capture_output=True, text=True)


def vault_2x(root: Path, version: str, outer: bool, team: bool):
    """The old layout: 00 Daily Scratchpad, 02 Planner, 04 Inner World, 05 Assets (and 06 Outer World, 07 Databases on
    an early 3.0; 03 WiP and 06 AI Team on a 2.3)."""
    write(root, ".icor-for-life/VERSION", version + "\n")
    write(root, "00 Daily Scratchpad/2026/11/2026-11-02.md", "a day\n")
    write(root, "02 Planner/Manual/Call Ana.md", "---\ntype: planner-item\n---\n")
    write(root, "04 Inner World/Notes/Trip.md", "![[05 Assets/Images/map.png]] and [[04 Inner World/Notes/Other|other]]\n"
                                                 "In 04 Inner World-ish words nothing changes: 04 Inner Worlds.\n")
    write(root, "04 Inner World/Notes/Trip.base", 'filters:\n  and:\n    - file.inFolder("04 Inner World/Notes")\n')
    write(root, "05 Assets/Images/map.png", "png")
    write(root, ".obsidian/daily-notes.json", json.dumps({"folder": "00 Daily Scratchpad", "format": "YYYY/MM/YYYY-MM-DD"}))
    write(root, ".obsidian/app.json", json.dumps({"attachmentFolderPath": "05 Assets/Images"}))
    write(root, ".obsidian/plugins/icor-for-life-planner/data.json", json.dumps({"folder": "02 Planner"}))
    write(root, ".obsidian/plugins/icor-for-life-planner/main.js", 'const DEFAULT = "02 Planner";')
    if outer:
        write(root, "06 Outer World/Book.md", "---\ntype: source\n---\n")
        write(root, "07 Databases/Objects.base", "views: []\n")
    if team:
        write(root, "03 WiP/draft.md", "work in 04 Inner World\n")
        write(root, "06 AI Team/Agents/Penn/notes.md", "files into 04 Inner World/Journal\n")
        write(root, ".mypka/state.json", json.dumps({"inbox": "00 Daily Scratchpad"}))


def vault_30(root: Path):
    """The first 3.0 layout (the ICOR stage numbers, 2026-11-23): 02 Inner World with its folders, 03 Outer World,
    04 Assets, 05 Databases, 06 Planner, and a type of the person's own (Restaurants) in the Inner World."""
    write(root, ".icor-for-life/VERSION", "3.0.0\n")
    write(root, "01 Daily Notes/2026/11/2026-11-27.md", "a day with [[02 Inner World/Contacts/People/Ana|Ana]]\n")
    write(root, "02 Inner World/README.md", "# 02 Inner World\n")
    write(root, "02 Inner World/My Life/Projects/Trip.md", "---\ntype: project\n---\n![[04 Assets/Images/map.png]]\n")
    write(root, "02 Inner World/Journal/2026/11/2026-11-27_walk.md", "---\ntype: journal\n---\n")
    write(root, "02 Inner World/Notes/Idea.md", "see [[03 Outer World/Book]]\n")
    write(root, "02 Inner World/Contacts/People/Ana.md", "---\ntype: person\n---\n")
    write(root, "02 Inner World/ICOR Journey Notes/r1.md", "reflection\n")
    write(root, "02 Inner World/Restaurants/Noma.md", "---\ntype: restaurant\n---\n")
    write(root, "03 Outer World/Book.md", "---\ntype: source\n---\n")
    write(root, "04 Assets/Images/map.png", "png")
    write(root, "05 Databases/Objects.base", 'filters:\n  or:\n    - file.inFolder("02 Inner World/Restaurants")\n')
    write(root, "06 Planner/Manual/Call Ana.md", "---\ntype: planner-item\n---\n")
    write(root, "_System/schema.json", json.dumps({"types": {"restaurant": {"folder": "02 Inner World/Restaurants"}}}))
    write(root, ".obsidian/app.json", json.dumps({"attachmentFolderPath": "04 Assets/Images"}))
    write(root, ".obsidian/plugins/icor-for-life-journal/data.json", json.dumps({"folder": "02 Inner World/Journal"}))


def cases(tmp: Path):
    print("a 2.3 folder with a myPKA team")
    v = tmp / "two"
    vault_2x(v, "2.3.0", outer=False, team=True)
    r = run(v)
    check("the dry run names each folder it would move",
          all(f"folder {a} → {b}" in r.stdout for a, b in (("00 Daily Scratchpad", "01 Daily Notes"), ("02 Planner", "07 Planner"),
                                                         ("04 Inner World/Notes", "04 Notes"), ("05 Assets", "10 Files"))),
          r.stdout + r.stderr)
    check("the dry run changes nothing", (v / "04 Inner World").is_dir() and not (v / "04 Notes").exists(), r.stdout)
    check("the report counts the generic names and points at descriptive-names.py (a team's notes.md not among them)",
          "1 note(s) have a name that says nothing outside their folder (draft.md" in r.stdout
          and "descriptive-names.py apply" in r.stdout, r.stdout)
    r = run(v, "--live")
    check("a generic name is never renamed by the migration", (v / "03 WiP/draft.md").is_file())
    check("the live run ends OK", r.returncode == 0 and "OK done" in r.stdout, r.stdout + r.stderr)
    for name in ("01 Daily Notes", "04 Notes", "10 Files", "07 Planner", "08 Workbench", "09 AI"):
        check(f"{name} exists", (v / name).is_dir())
    for name in ("00 Daily Scratchpad", "02 Planner", "04 Inner World", "05 Assets"):
        check(f"{name} is gone", not (v / name).exists())
    check("09 AI arrives with its README and Memory.md", (v / "09 AI/README.md").is_file() and (v / "09 AI/Memory.md").is_file())
    trip = (v / "04 Notes/Trip.md").read_text()
    check("an embed path and a link path follow", "![[10 Files/Images/map.png]]" in trip and "[[04 Notes/Other|other]]" in trip, trip)
    check("a name that only starts like a folder is left", "04 Inner World-ish" in trip and "04 Inner Worlds" in trip, trip)
    check("a base's folder filter follows", 'file.inFolder("04 Notes")' in (v / "04 Notes/Trip.base").read_text())
    check("Daily notes opens 01 Daily Notes", json.loads((v / ".obsidian/daily-notes.json").read_text())["folder"] == "01 Daily Notes")
    check("attachments go to 10 Files/Images", json.loads((v / ".obsidian/app.json").read_text())["attachmentFolderPath"] == "10 Files/Images")
    check("a plugin's saved settings follow", json.loads((v / ".obsidian/plugins/icor-for-life-planner/data.json").read_text())["folder"] == "07 Planner")
    check("a plugin's code is never rewritten", '"02 Planner"' in (v / ".obsidian/plugins/icor-for-life-planner/main.js").read_text())
    check("the myPKA team's files are left as they are",
          "04 Inner World/Journal" in (v / "06 AI Team/Agents/Penn/notes.md").read_text()
          and "00 Daily Scratchpad" in (v / ".mypka/state.json").read_text())
    check("06 AI Team stays beside the new 06 Sources", (v / "06 AI Team").is_dir())
    check("03 WiP is pointed at the Workbench", "08 Workbench" in r.stdout and (v / "03 WiP").is_dir(), r.stdout)
    r = run(v, "--live")
    check("a second run finds nothing to do", "already" in r.stdout + r.stderr and not (v / "04 Inner World").exists(), r.stdout + r.stderr)

    print("an early 3.0 folder (2.x numbers)")
    v = tmp / "early"
    vault_2x(v, "3.0.0", outer=True, team=False)
    r = run(v, "--live")
    check("an early 3.0 folder is not turned away", r.returncode == 0 and "already" not in r.stdout, r.stdout + r.stderr)
    for was, now in (("06 Outer World", "06 Sources"), ("07 Databases", "11 Databases")):
        check(f"{was} → {now}", (v / now).is_dir() and not (v / was).exists())
    r = run(v)
    check("a folder already in the 3.0 layout is left alone", f"already {SHIPPED}" in r.stdout + r.stderr, r.stdout + r.stderr)

    print("a 3.0 folder on the stage numbers, with a type of its own")
    v = tmp / "stages"
    vault_30(v)
    r = run(v, "--live")
    check("the live run ends OK", r.returncode == 0 and "OK done" in r.stdout, r.stdout + r.stderr)
    for rel in ("03 My Life/Projects/Trip.md", "02 Journal/2026/11/2026-11-27_walk.md", "04 Notes/Idea.md",
                "05 Contacts/People/Ana.md", "04 Notes/ICOR Journey Notes/r1.md", "04 Notes/Restaurants/Noma.md",
                "06 Sources/Book.md", "10 Files/Images/map.png", "11 Databases/Objects.base", "07 Planner/Manual/Call Ana.md"):
        check(f"{rel} is there", (v / rel).is_file())
    check("02 Inner World is gone", not (v / "02 Inner World").exists())
    check("its old README is kept in a backup", (v / ".icor-for-life/backups/migrate-to-3/02 Inner World/README.md").is_file())
    check("a daily note's link follows (the daily note's words stay)",
          (v / "01 Daily Notes/2026/11/2026-11-27.md").read_text() == "a day with [[05 Contacts/People/Ana|Ana]]\n")
    check("a link into the Outer World follows", "[[06 Sources/Book]]" in (v / "04 Notes/Idea.md").read_text())
    check("a type of your own: the schema's folder follows",
          json.loads((v / "_System/schema.json").read_text())["types"]["restaurant"]["folder"] == "04 Notes/Restaurants")
    check("a type of your own: the base filter follows", '"04 Notes/Restaurants"' in (v / "11 Databases/Objects.base").read_text())
    check("the Journal plugin's saved folder follows",
          json.loads((v / ".obsidian/plugins/icor-for-life-journal/data.json").read_text())["folder"] == "02 Journal")
    r = run(v)
    tool = v / "_System/Tools/migrate-to-3.py"
    check("a second run leaves the tool's own table alone", not tool.is_file() or '("00 Daily Notes", "01 Daily Notes")' in tool.read_text())
    check("a second run finds nothing to do", "already" in r.stdout + r.stderr, r.stdout + r.stderr)

    print("a Workbench folder from before the skills moved to 09 AI")
    v = tmp / "workbench"
    for d in ("03 My Life", "02 Journal", "04 Notes", "05 Contacts", "06 Sources", "07 Planner", "08 Workbench", "09 AI", "10 Files", "11 Databases"):
        (v / d).mkdir(parents=True)
    write(v, ".icor-for-life/VERSION", "3.0.0\n")
    write(v, "_System/Skills/capture/SKILL.md", "my own capture\n")
    r = run(v, "--live")
    check("it is not turned away as already done", r.returncode == 0 and "already" not in r.stdout, r.stdout + r.stderr)
    check("the skills moved, with the person's change", (v / "09 AI/Skills/capture/SKILL.md").read_text() == "my own capture\n"
          and not (v / "_System/Skills").exists())
    check("the shipped version waits beside it", (v / "09 AI/Skills/capture/SKILL.md.update").is_file())
    check("AboutMe.md is added", (v / "AboutMe.md").read_text() == (ROOT / "AboutMe.md").read_text())
    write(v, "AboutMe.md", "me\n")
    r = run(v, "--live")
    check("a second run leaves it alone", "already" in r.stdout + r.stderr and (v / "AboutMe.md").read_text() == "me\n", r.stdout + r.stderr)

    print("a run that stopped part way is finished by the next one")
    v = tmp / "resumed"
    vault_30(v)
    (v / "03 Outer World").rename(v / "06 Sources")
    r = run(v, "--live")
    check("the resumed run ends OK", r.returncode == 0 and "OK done" in r.stdout, r.stdout + r.stderr)
    check("a link into a folder the stopped run had moved still follows", "[[06 Sources/Book]]" in (v / "04 Notes/Idea.md").read_text())

    print("the new name exists already")
    v = tmp / "both"
    vault_2x(v, "2.3.0", outer=False, team=False)
    write(v, "04 Notes/New.md", "new\n")
    r = run(v, "--live")
    check("the old folder is left and the person is told",
          (v / "04 Inner World/Notes").is_dir() and "Both 04 Inner World/Notes and 04 Notes exist" in r.stdout, r.stdout + r.stderr)
    check("the paths of a folder that did not move are not rewritten", "[[04 Inner World/Notes/Other" in (v / "04 Inner World/Notes/Trip.md").read_text())


    print("a 3.0 folder with artifacts in 04 Notes (2026-12-09: an artifact is a file, it lives in 10 Files/Artifacts)")
    v = tmp / "artifacts"
    write(v, ".icor-for-life/VERSION", "3.0.3\n")
    for d in ("00 Inbox", "01 Daily Notes", "02 Journal", "03 My Life", "05 Contacts", "06 Sources", "07 Planner", "08 Workbench",
              "09 AI/Skills", "10 Files", "11 Databases"):
        (v / d).mkdir(parents=True, exist_ok=True)
    write(v, "AboutMe.md", "me\n")
    write(v, "04 Notes/Artifacts/Launch dashboard/Launch dashboard.md", "---\ntype: artifact\nentry: index.html\n---\nWhat.\n")
    write(v, "04 Notes/Artifacts/Launch dashboard/index.html", "<!doctype html>\n")
    write(v, "04 Notes/Artifacts/Artifacts.base", 'filters:\n  and:\n    - file.inFolder("04 Notes/Artifacts")\n')
    write(v, "04 Notes/Launch.md", "See [[04 Notes/Artifacts/Launch dashboard/Launch dashboard|the dashboard]] and [[Launch dashboard]].\n")
    r = run(v, "--live")
    check("artifacts: not turned away as already done", r.returncode == 0 and "already" not in r.stdout, r.stdout + r.stderr)
    check("artifacts: the note, its page and the base move to 10 Files/Artifacts",
          (v / "10 Files/Artifacts/Launch dashboard/Launch dashboard.md").is_file() and (v / "10 Files/Artifacts/Launch dashboard/index.html").is_file()
          and (v / "10 Files/Artifacts/Artifacts.base").is_file() and not (v / "04 Notes/Artifacts").exists(), r.stdout)
    check("artifacts: a link by path follows, a link by name stays",
          "[[10 Files/Artifacts/Launch dashboard/Launch dashboard|the dashboard]] and [[Launch dashboard]]" in (v / "04 Notes/Launch.md").read_text(),
          (v / "04 Notes/Launch.md").read_text())
    check("artifacts: the base looks in the new folder", '"10 Files/Artifacts"' in (v / "10 Files/Artifacts/Artifacts.base").read_text())

    print("a 3.0 folder in the earlier folder order (2026-12-02: 00 Inbox, 01 Daily Notes, 02 Journal, 03 My Life)")
    v = tmp / "order"
    write(v, ".icor-for-life/VERSION", "3.0.0\n")
    for d in ("04 Notes", "05 Contacts", "06 Sources", "07 Planner", "08 Workbench", "09 AI/Skills", "10 Files", "11 Databases"):
        (v / d).mkdir(parents=True, exist_ok=True)
    write(v, "AboutMe.md", "me\n")
    write(v, "00 Daily Notes/2026/12/2026-12-02.md", "today: [[02 My Life/Goals/Run a marathon|the marathon]] and ![[01 Inbox/Scanner Inbox/scan.pdf]]\n")
    write(v, "01 Inbox/Scanner Inbox/scan.pdf", "pdf")
    write(v, "00 Daily Scratchpad/Clipped post.md", "a 2.x leftover beside the 3.0 daily notes\n")
    write(v, "09 AI/Log/2026/12/2026-12-01 AI log.md", "## 09:00 · Claude\n- filed a scan from 01 Inbox into 02 My Life/Projects\n")
    write(v, "02 My Life/Goals/Run a marathon.md", "---\ntype: goal\nkey_elements: [\"[[02 My Life/Key Elements/Health]]\"]\n---\n")
    write(v, "02 My Life/Projects/Spring training.md", "---\ntype: project\nstatus: active\ngoal: \"[[02 My Life/Goals/Run a marathon]]\"\n---\n")
    write(v, "02 My Life/Projects/Projects.base", 'filters:\n  and:\n    - file.inFolder("02 My Life/Projects")\n')
    write(v, "03 Journal/2026/12/2026-12-02_run.md", "---\ntype: journal\nlinked_projects: [\"[[02 My Life/Projects/Spring training]]\"]\n---\nRan.\n")
    write(v, "04 Notes/Plan.md", "In 03 Journal-ish words and 02 My Lifeline nothing changes. See [[03 Journal/2026/12/2026-12-02_run]].\n")
    write(v, "_System/schema.json", json.dumps({"stages": {"input": {"color": "#5271FC", "folders": ["00 Daily Notes", "01 Inbox"]},
                                                           "control": {"color": "#52F49A", "folders": ["02 My Life", "03 Journal", "04 Notes"]}},
                                                "types": {"goal": {"folder": "02 My Life/Goals", "icon": "target"},
                                                          "journal": {"folder": "03 Journal", "icon": "notebook-pen"},
                                                          "habit": {"folder": "02 My Life/Habits", "color": "#123456"}}}))
    write(v, "_System/Tools/my-tool.py", 'FOLDER = "02 My Life/Projects"\n')
    write(v, ".obsidian/daily-notes.json", json.dumps({"folder": "00 Daily Notes", "format": "YYYY/MM/YYYY-MM-DD"}))
    write(v, ".obsidian/plugins/icor-for-life-planner/data.json", json.dumps({"projectsFolder": "02 My Life/Projects", "inbox": "01 Inbox"}))
    write(v, ".obsidian/plugins/icor-for-life-planner/main.js", 'const P = "02 My Life/Projects";')
    write(v, ".obsidian/plugins/icor-for-life-journal/data.json", json.dumps({"folder": "03 Journal"}))
    r = run(v)
    check("the dry run lists the four renames and changes nothing",
          all(f"folder {a} → {b}" in r.stdout for a, b in (("00 Daily Notes", "01 Daily Notes"), ("01 Inbox", "00 Inbox"),
                                                            ("02 My Life", "03 My Life"), ("03 Journal", "02 Journal")))
          and (v / "02 My Life").is_dir() and not (v / "03 My Life").exists() and "OK nothing changed" in r.stdout, r.stdout + r.stderr)
    check("the dry run names the plugin settings it would rewrite",
          ".obsidian/plugins/icor-for-life-planner/data.json" in r.stdout and ".obsidian/plugins/icor-for-life-journal/data.json" in r.stdout, r.stdout)
    check("beside a leftover 00 Daily Scratchpad, the dry run moves the daily notes themselves",
          "folder 00 Daily Scratchpad" not in r.stdout
          and "00 Daily Scratchpad is left as it is: 01 Daily Notes comes from 00 Daily Notes" in r.stdout, r.stdout)
    check("the dry run reports what inline objects read and the schema lacks: from, the journal's title, quick lists",
          "Inline objects (ICOR Objects) read the shared field `from`; the journal's `title`; a `quick` list for goal, habit, journal" in r.stdout
          and "Nothing was added" in r.stdout, r.stdout)
    r = run(v, "--live")
    check("the live run ends OK", r.returncode == 0 and "OK done" in r.stdout, r.stdout + r.stderr)
    check("the leftover 00 Daily Scratchpad stays as it is", (v / "00 Daily Scratchpad/Clipped post.md").is_file())
    check("an earlier log entry keeps the folder names it had", "from 01 Inbox into 02 My Life/Projects" in (v / "09 AI/Log/2026/12/2026-12-01 AI log.md").read_text())
    for rel in ("00 Inbox/Scanner Inbox/scan.pdf", "01 Daily Notes/2026/12/2026-12-02.md", "02 Journal/2026/12/2026-12-02_run.md",
                "03 My Life/Goals/Run a marathon.md", "03 My Life/Projects/Spring training.md"):
        check(f"{rel} is there", (v / rel).is_file())
    for old in ("00 Daily Notes", "01 Inbox", "02 My Life", "03 Journal"):
        check(f"{old} is gone (renamed, nothing deleted)", not (v / old).exists())
    check("the daily note's link and embed follow",
          (v / "01 Daily Notes/2026/12/2026-12-02.md").read_text()
          == "today: [[03 My Life/Goals/Run a marathon|the marathon]] and ![[00 Inbox/Scanner Inbox/scan.pdf]]\n")
    check("a property with a path follows", '"[[03 My Life/Goals/Run a marathon]]"' in (v / "03 My Life/Projects/Spring training.md").read_text()
          and '"[[03 My Life/Projects/Spring training]]"' in (v / "02 Journal/2026/12/2026-12-02_run.md").read_text())
    check("words that only look like a folder stay", "In 03 Journal-ish words and 02 My Lifeline nothing changes. See [[02 Journal/2026/12/2026-12-02_run]]."
          in (v / "04 Notes/Plan.md").read_text(), (v / "04 Notes/Plan.md").read_text())
    check("a base's filter follows", '"03 My Life/Projects"' in (v / "03 My Life/Projects/Projects.base").read_text())
    sch = json.loads((v / "_System/schema.json").read_text())
    check("the schema's folders follow", sch["types"]["journal"]["folder"] == "02 Journal")
    check("the schema learns the stages of 2 December: Inbox, Daily Notes and Journal are Input",
          sch["stages"]["input"]["folders"] == ["00 Inbox", "01 Daily Notes", "02 Journal"]
          and sch["stages"]["control"]["folders"] == ["03 My Life", "04 Notes"], sch["stages"])
    check("the schema learns the palette and the types' colours, and keeps a colour the person set",
          sch.get("palette", {}).get("teams") == "#8863F3" and sch["types"]["goal"]["color"] == "refine"
          and sch["types"]["journal"]["color"] == "input" and sch["types"]["habit"]["color"] == "#123456", sch)
    check("the shipped schema still waits beside it", (v / "_System/schema.json.update").is_file())
    check("inline objects' fields are reported, never added: no shared, no quick, no journal title",
          "shared" not in sch and not any("quick" in t_ for t_ in sch["types"].values())
          and "title" not in sch["types"]["journal"].get("fields", []), sch)
    check("the live run reports them too", "Inline objects (ICOR Objects) read" in r.stdout, r.stdout[-600:])
    check("the folder's own tools follow", 'FOLDER = "03 My Life/Projects"' in (v / "_System/Tools/my-tool.py").read_text())
    check("Daily notes opens 01 Daily Notes", json.loads((v / ".obsidian/daily-notes.json").read_text())["folder"] == "01 Daily Notes")
    pl = json.loads((v / ".obsidian/plugins/icor-for-life-planner/data.json").read_text())
    check("the Planner's saved folders follow", pl == {"projectsFolder": "03 My Life/Projects", "inbox": "00 Inbox"}, pl)
    check("a plugin's code is never rewritten", '"02 My Life/Projects"' in (v / ".obsidian/plugins/icor-for-life-planner/main.js").read_text())
    log = (v / ".icor-for-life/migrate-to-3.log").read_text()
    check("the report lists the rewritten files, the plugin settings among them",
          "rewritten: .obsidian/plugins/icor-for-life-planner/data.json" in log and "rewritten: 03 My Life/Projects/Spring training.md" in log, log)
    r = run(v)
    tool = v / "_System/Tools/migrate-to-3.py"
    check("a second run leaves the tool's own table alone", not tool.is_file() or '("00 Daily Notes", "01 Daily Notes")' in tool.read_text())
    check("a second run finds nothing to do", "already" in r.stdout + r.stderr, r.stdout + r.stderr)

    habit_cases(tmp)


LOG_HEAD = "---\ntype: habit-log\nhabit: \"[[%s]]\"\ncreated: 2026-11-01\n---\n## Log\n<!-- habit-log: schema=streak -->\n| Date | Y/N | Note |\n|---|---|---|\n"


def habit_cases(tmp: Path):
    print("a 3.0 folder whose habit check-ins are still in 07 Planner/Habits (2026-12-03: they live in the habit note)")
    v = tmp / "habits"
    write(v, ".icor-for-life/VERSION", "3.0.0\n")
    for d in ("00 Inbox", "01 Daily Notes", "02 Journal", "04 Notes", "05 Contacts", "06 Sources", "08 Workbench", "09 AI/Skills",
              "10 Files", "11 Databases"):
        (v / d).mkdir(parents=True, exist_ok=True)
    write(v, "AboutMe.md", "me\n")
    # a habit note of the person's, no Check-ins yet, ending without a newline: every byte of it must stay
    walk = "---\ntype: habit\nname: Morning walk\nstatus: active\ncadence: daily\n---\n## Why it matters\nFresh air before the inbox. | not a table\n\n## How it's going\nWell, mostly."
    (v / "03 My Life/Habits").mkdir(parents=True)
    (v / "03 My Life/Habits/Morning walk.md").write_bytes(walk.encode("utf-8"))
    write(v, "07 Planner/Habits/Morning walk log.md", LOG_HEAD % "03 My Life/Habits/Morning walk"
          + "| 2026-11-30 | Y | |\n| 2026-11-29 | N | rain |\n| 2026-11-28 | Y | |\n")
    # a habit the Planner 1.9 already writes into: one date in both, with a note on each side, and a date twice in the log
    read = ("---\ntype: habit\nstatus: active\n---\nTwenty pages a night.\n\n## Check-ins\n<!-- habit-log: schema=streak -->\n\n"
            "| Date | Y/N | Note |\n| --- | --- | --- |\n| 2026-12-02 | Y |  |\n| 2026-11-30 | _ | late |\n")
    write(v, "03 My Life/Habits/Read.md", read)
    write(v, "07 Planner/Habits/Read log.md", LOG_HEAD % "Read"
          + "| 2026-11-30 | Y | in bed |\n| 2026-11-29 | N | tired |\n| 2026-11-29 | N | tired |\n| 2026-11-27 | Y | |\n")
    # a log whose habit is not there
    write(v, "07 Planner/Habits/Swim log.md", LOG_HEAD % "Swim" + "| 2026-11-30 | Y | |\n")
    write(v, "09 AI/Log/2026/12/2026-12-01 AI log.md", "## 09:00 · Claude\n- read 07 Planner/Habits/Read log.md\n")
    before = {p.relative_to(v).as_posix(): p.read_bytes() for p in v.rglob("*") if p.is_file()}

    r = run(v)
    check("the dry run lists each log it would move into its habit note",
          "check-ins: 07 Planner/Habits/Morning walk log.md → the Check-ins of 03 My Life/Habits/Morning walk.md" in r.stdout
          and "check-ins: 07 Planner/Habits/Read log.md → the Check-ins of 03 My Life/Habits/Read.md" in r.stdout, r.stdout + r.stderr)
    check("the dry run says the log without a habit stays", "07 Planner/Habits/Swim log.md names no habit" in r.stdout, r.stdout)
    check("the dry run changes nothing", before == {p.relative_to(v).as_posix(): p.read_bytes() for p in v.rglob("*") if p.is_file()})

    r = run(v, "--live")
    check("the live run ends OK", r.returncode == 0 and "OK done" in r.stdout, r.stdout + r.stderr)
    got = (v / "03 My Life/Habits/Morning walk.md").read_bytes()
    check("the habit note stays byte for byte above the new section", got.startswith(walk.encode("utf-8")), got)
    check("the Check-ins section is added at the end, newest first",
          got.decode() == walk + "\n\n## Check-ins\n<!-- habit-log: schema=streak -->\n\n| Date | Y/N | Note |\n| --- | --- | --- |\n"
          "| 2026-11-30 | Y |  |\n| 2026-11-29 | N | rain |\n| 2026-11-28 | Y |  |\n", got.decode())
    rd = (v / "03 My Life/Habits/Read.md").read_text()
    check("into an existing Check-ins: no date twice, the note's own marker wins, both notes kept, newest first",
          rd == read.replace("| 2026-11-30 | _ | late |\n", "| 2026-11-30 | _ | late; in bed |\n| 2026-11-29 | N | tired |\n| 2026-11-27 | Y |  |\n"), rd)
    check("the text above the Check-ins is unchanged", rd.startswith("---\ntype: habit\nstatus: active\n---\nTwenty pages a night.\n\n## Check-ins\n"))
    keep = v / ".icor-for-life/backups/migrate-to-3/07 Planner/Habits"
    for name in ("Morning walk log.md", "Read log.md"):
        check(f"{name} is kept in the backups, byte for byte", (keep / name).read_bytes() == before[f"07 Planner/Habits/{name}"])
        check(f"{name} is gone from 07 Planner/Habits", not (v / "07 Planner/Habits" / name).exists())
    check("the log without a habit stays where it is", (v / "07 Planner/Habits/Swim log.md").is_file())
    check("so the folder stays", (v / "07 Planner/Habits").is_dir())
    check("09 AI/Log is never touched", (v / "09 AI/Log/2026/12/2026-12-01 AI log.md").read_bytes() == before["09 AI/Log/2026/12/2026-12-01 AI log.md"])
    check("the run is in its log", "check-ins: 07 Planner/Habits/Read log.md" in (v / ".icor-for-life/migrate-to-3.log").read_text())
    cq = subprocess.run([sys.executable, "-B", str(ROOT / "_System/Tools/check-quality.py"), str(v), "--json"], capture_output=True, text=True)
    left = [f for f in json.loads(cq.stdout or "{}").get("findings", []) if f["path"] == "07 Planner/Habits/Swim log.md"]
    check("check-quality flags the log that is left: move into the habit note",
          len(left) == 1 and left[0]["action"].startswith("Move into the habit note"), cq.stdout[-800:] + cq.stderr)

    write(v, "03 My Life/Habits/Swim.md", "---\ntype: habit\nstatus: active\n---\n")
    r = run(v, "--live")
    check("once its habit is there, the next run moves the last log", r.returncode == 0 and (keep / "Swim log.md").is_file()
          and "| 2026-11-30 | Y |  |" in (v / "03 My Life/Habits/Swim.md").read_text(), r.stdout + r.stderr)
    check("and removes the empty 07 Planner/Habits", not (v / "07 Planner/Habits").exists() and (v / "07 Planner").is_dir())
    check("a second move adds no row twice", (v / "03 My Life/Habits/Read.md").read_text() == rd)
    r = run(v)
    check("then there is nothing left to do", "already" in r.stdout + r.stderr, r.stdout + r.stderr)


def main():
    with tempfile.TemporaryDirectory(prefix="test-migrate.") as tmp:
        cases(Path(tmp))
    if fails:
        print("FAIL %d of %d cases" % (len(fails), checks))
        return 1
    print("OK %d cases held" % checks)
    return 0


if __name__ == "__main__":
    sys.exit(main())
