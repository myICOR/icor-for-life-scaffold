#!/usr/bin/env python3
"""Stamp a house-shaped Obsidian .base file for one entity collection.

Usage:
  new-base.py <entity>            entity: person | company | document | note
                                  | goal | project | key-element | topic | habit
                                  | source | bot | conversation | artifact
                                  | video | task
  new-base.py --list              show the registry
  new-base.py --restamp [--dry-run]
                                  update every base that is still a version the
                                  scaffold shipped; leave and list the ones the
                                  person changed (see restamp())
  new-base.py <entity> --root X   operate on another scaffold root

Bases are VIEWS over frontmatter and are generated, never hand-authored. Guards (code, not prose):
  - refuses an entity type that is not in the registry
  - refuses to overwrite an existing .base (--restamp overwrites only a base
    whose canonical SHA-256 is one the scaffold shipped, bases-shipped.json)
  - refuses a registry column, view property or group value that
    _System/schema.json does not declare (a drifted registry must lose to the
    guideline, never win)
  - refuses when the target folder does not exist

One folder can hold more than one collection when the notes differ by
`type`: 04 Notes carries Documents.base (type document, the
file wrappers) and Notes.base (type note). A collection is therefore
(folder, type), and check-bases.py keys its one-Base-per-collection rule
the same way.
"""
import argparse, importlib.util, re, sys
from pathlib import Path

# NO BYTECODE IN THE TREE WE ARE POINTED AT. This script importlib-loads a
# sibling out of Scripts/, and stock CPython then writes
# Scripts/__pycache__/<sibling>.cpython-3NN.pyc beside it, which is INSIDE the
# vault or the repo it was asked to read. A script that writes into the thing
# it measures is a script whose measurement nobody can trust, and the write is
# invisible under macOS's /usr/bin/python3, which redirects bytecode to its own
# cache (a community report, 2026-09-16). PYTHONDONTWRITEBYTECODE is read at
# interpreter STARTUP, so only this assignment reaches a process already
# running.
sys.dont_write_bytecode = True

# noteio-icor.py sits beside this script and is loaded by path, not by name, so
# the import needs nothing on sys.path, which is what lets this script run
# under the `-I -B -X utf8` the rendered hooks carry, with its own folder
# dropped from sys.path. A missing noteio-icor.py is a half-upgraded Scripts/
# folder and says so in one line, because a traceback out of an import
# teaches the member nothing about what to do next.
_nio_path = Path(__file__).resolve().parent / "noteio-icor.py"
if not _nio_path.is_file():
    raise SystemExit("FAIL noteio-icor.py is missing from %s. Scripts/ is half "
                     "upgraded; restore noteio-icor.py beside this script and run "
                     "this again." % _nio_path.parent)
_nio = importlib.util.spec_from_file_location("noteio", _nio_path)
noteio = importlib.util.module_from_spec(_nio)
_nio.loader.exec_module(noteio)

DEFAULT_ROOT = Path(__file__).resolve().parents[2]
# The registry: which collections earn a Base, and how each one opens.
#
# "columns" are the collection's GL-1002 note properties with the words a column head shows (displayName); file.name is
# the identity column ("Name") and is added by render(), unless "identity" says otherwise (Tasks shows the task's
# title). "views" are the views in the order the toolbar lists them; the first one is what the base opens on.
#
# The views follow the INKLINERL research for Bases (ICOR-69, 5 Dec 2026, "research - INKLINERL for Bases"): the work
# in the order it matters (grouped by status with a fixed group order, sorted by what is due), the long names of goals
# and projects given room (columnSize), a "Board" of cards and a "Compact" list for a sidebar where a type is worked
# from a sidebar. One sort per grouped view, so every group runs the same way. Row height stays Obsidian's "short":
# the theme sets it (32 px, 44 px on touch) through --bases-table-row-height, which Obsidian's scroller reads.
#
# A view is a dict:
#   type        table | cards | list
#   name        the view's name in the toolbar
#   filters     optional, a list of Bases expressions (and-ed)
#   order       the columns or the card and list lines, in order (full ids: file.name, note.status)
#   sort        a list of (property, ASC|DESC)
#   group       optional (property, ASC|DESC); groupOrder optional, the schema's values in the order shown
#   columnSize  optional (table), {property: px}
#   cardSize, image  optional (cards)
#
# The same registry also knows every version of each file it ever shipped (bases-shipped.json beside this script), so
# `--restamp` can bring a base up to date only where the person has not changed it (see restamp()).
# A groupOrder shows ONLY the groups it lists (Obsidian 1.15.1 hides the rest), so every one ends in None (`null`,
# the group with no value): a note whose status is still empty stays in the view, under "None", last.
GOAL_GROUPS = ["not-achieved", "achieved", None]
PROJECT_GROUPS = ["active", "paused", "draft", "done", "dropped", None]

REGISTRY = {
    "person": {
        "folder": "05 Contacts/People",
        "base": "People.base",
        "type_value": "person",
        "columns": [
            ("role", "Role"),
            ("companies", "Companies"),
            ("relation", "Relation"),
            ("last_contact", "Last contact"),
            ("next_action", "Next action"),
            ("email", "Email"),
        ],
        "views": [
            # Who you last spoke to first. Email stays on the person's note: it is looked up, not scanned.
            {"type": "table", "name": "Recent",
             "order": ["file.name", "note.role", "note.companies", "note.relation", "note.last_contact",
                       "note.next_action"],
             "sort": [("note.last_contact", "DESC")],
             "columnSize": {"file.name": 220, "note.role": 200, "note.next_action": 260}},
            {"type": "table", "name": "A–Z",
             "order": ["file.name", "note.role", "note.companies", "note.relation", "note.email",
                       "note.last_contact"],
             "sort": [("file.name", "ASC")],
             "columnSize": {"file.name": 220, "note.role": 200}},
            {"type": "cards", "name": "Cards",
             "order": ["file.name", "note.role", "note.companies", "note.last_contact"],
             "sort": [("file.name", "ASC")], "cardSize": 240},
        ],
    },
    "company": {
        "folder": "05 Contacts/Companies",
        "base": "Companies.base",
        "type_value": "company",
        "columns": [
            ("industry", "Industry"),
            ("people", "People"),
            ("website", "Website"),
        ],
        "views": [
            {"type": "table", "name": "Companies",
             "order": ["file.name", "note.industry", "note.people", "note.website"],
             "sort": [("file.name", "ASC")],
             "columnSize": {"file.name": 240}},
            {"type": "cards", "name": "Cards",
             "order": ["file.name", "note.industry", "note.people"],
             "sort": [("file.name", "ASC")], "cardSize": 240},
        ],
    },
    "document": {
        "folder": "04 Notes",
        "base": "Documents.base",
        "type_value": "document",
        "columns": [
            ("doc_type", "Kind"),
            ("issued_on", "Issued"),
            ("expiry_date", "Expires"),
            ("amount", "Amount"),
            ("currency", "Currency"),
            ("source_file", "File"),
        ],
        "views": [
            {"type": "table", "name": "Recent",
             "order": ["file.name", "note.doc_type", "note.issued_on", "note.expiry_date", "note.amount",
                       "note.currency", "note.source_file"],
             "sort": [("note.issued_on", "DESC")],
             "columnSize": {"file.name": 300}},
            # What runs out next: only documents that expire, the soonest first.
            {"type": "table", "name": "Expiring",
             "filters": ['file.hasProperty("expiry_date")'],
             "order": ["file.name", "note.doc_type", "note.expiry_date", "note.source_file"],
             "sort": [("note.expiry_date", "ASC")],
             "columnSize": {"file.name": 300}},
            {"type": "cards", "name": "Gallery", "image": "note.preview_image",
             "order": ["file.name", "note.doc_type", "note.issued_on", "note.expiry_date"],
             "sort": [("note.issued_on", "DESC")]},
        ],
    },
    # The videos you keep (2026-11-30): the file in 10 Files/Videos, a note each in 04 Notes/Videos.
    "video": {
        "folder": "04 Notes/Videos",
        "base": "Videos.base",
        "type_value": "video",
        "columns": [
            ("video_type", "Kind"),
            ("recorded_on", "Recorded"),
            ("duration", "Length"),
            ("people", "People"),
            ("projects", "Projects"),
            ("source_file", "File"),
        ],
        "views": [
            {"type": "table", "name": "Recent",
             "order": ["file.name", "note.video_type", "note.recorded_on", "note.duration", "note.people",
                       "note.projects", "note.source_file"],
             "sort": [("note.recorded_on", "DESC")],
             "columnSize": {"file.name": 300}},
            {"type": "cards", "name": "Gallery", "image": "note.preview_image",
             "order": ["file.name", "note.video_type", "note.recorded_on", "note.duration"],
             "sort": [("note.recorded_on", "DESC")]},
        ],
    },
    # The pages the bots make on request (2026-11-30): one note each in its own folder, with the page beside it. The
    # evergreen ones live in 10 Files/Artifacts (2026-12-09: an artifact is a file, not a note).
    "artifact": {
        "folder": "10 Files/Artifacts",
        "base": "Artifacts.base",
        "type_value": "artifact",
        "columns": [
            ("artifact_type", "Kind"),
            ("status", "Status"),
            ("version", "Version"),
            ("made_by", "Made by"),
            ("projects", "Projects"),
            ("key_elements", "Key Elements"),
            ("topics", "Topics"),
        ],
        "views": [
            {"type": "table", "name": "By status",
             "order": ["file.name", "note.artifact_type", "note.version", "note.made_by", "note.projects",
                       "note.key_elements", "note.topics"],
             "sort": [("file.name", "ASC")],
             "group": ("note.status", "ASC"), "groupOrder": ["final", "draft", "retired", None],
             "columnSize": {"file.name": 280}},
            {"type": "cards", "name": "Gallery", "image": "note.preview_image",
             "order": ["file.name", "note.artifact_type", "note.status", "note.version"],
             "sort": [("file.name", "ASC")]},
        ],
    },
    # The five My Life rooms. Promoted from GL-1006's "later candidates" on
    # 2026-09-15: these are the rooms that answer "what are my goals",
    # "which projects am I focused on" and "what are my key elements", and
    # they are edited as rows, which is exactly the decision test.
    "goal": {
        "folder": "03 My Life/Goals",
        "base": "Goals.base",
        "type_value": "goal",
        "columns": [
            ("status", "Status"),
            ("target_date", "Target"),
            ("key_elements", "Key Elements"),
        ],
        "views": [
            # The answer to "what are my goals": open ones first, each group by when, so a goal past its target is
            # at the top of Open without anybody sorting by hand. The status column goes: the group head says it.
            {"type": "table", "name": "All goals",
             "order": ["file.name", "note.target_date", "note.key_elements"],
             "sort": [("note.target_date", "ASC")],
             "group": ("note.status", "ASC"), "groupOrder": GOAL_GROUPS,
             "columnSize": {"file.name": 340, "note.target_date": 180}},
            {"type": "cards", "name": "Board",
             "order": ["file.name", "note.target_date", "note.key_elements"],
             "sort": [("note.target_date", "ASC")],
             "group": ("note.status", "ASC"), "groupOrder": GOAL_GROUPS,
             "cardSize": 280},
            # For a sidebar: the open goals, by when.
            {"type": "list", "name": "Compact",
             "filters": ['note.status != "achieved"'],
             "order": ["file.name", "note.target_date"],
             "sort": [("note.target_date", "ASC")]},
        ],
    },
    "project": {
        "folder": "03 My Life/Projects",
        "base": "Projects.base",
        "type_value": "project",
        "columns": [
            ("status", "Status"),
            ("goal", "Goal"),
            ("key_elements", "Key Elements"),
            ("end_date", "Ends"),
            # `focus_rank` is your decision about what matters now (1, 2 or 3, absent means not in focus).
            ("focus_rank", "Focus"),
            ("start_date", "Started"),
        ],
        "views": [
            # Grouped by status, started work first, each group by when it ends. Started stays on the note: it is
            # the least urgent fact and costs the room the names need. Finished and Dropped can be folded once:
            # Obsidian keeps a fold per base, a .base file cannot say which groups start folded.
            {"type": "table", "name": "By status",
             "order": ["file.name", "note.goal", "note.key_elements", "note.end_date", "note.focus_rank"],
             "sort": [("note.end_date", "ASC")],
             "group": ("note.status", "ASC"), "groupOrder": PROJECT_GROUPS,
             "columnSize": {"file.name": 340, "note.goal": 280, "note.end_date": 150, "note.focus_rank": 80}},
            # The answer to "which projects should I focus on". Started work only, your ranks at the top. Obsidian
            # sorts an empty property last, so the unranked projects fall below the three you chose.
            {"type": "table", "name": "Focus",
             "filters": ['note.status == "active"'],
             "order": ["file.name", "note.focus_rank", "note.goal", "note.end_date", "note.key_elements"],
             "sort": [("note.focus_rank", "ASC")],
             "columnSize": {"file.name": 340, "note.focus_rank": 80, "note.goal": 280}},
            {"type": "cards", "name": "Board",
             "order": ["file.name", "note.goal", "note.end_date", "note.focus_rank"],
             "sort": [("note.end_date", "ASC")],
             "group": ("note.status", "ASC"), "groupOrder": PROJECT_GROUPS,
             "cardSize": 280},
            # For a sidebar: started work, by when it ends.
            {"type": "list", "name": "Compact",
             "filters": ['note.status == "active"'],
             "order": ["file.name", "note.end_date"],
             "sort": [("note.end_date", "ASC")]},
        ],
    },
    # The AI's own two collections (ICOR Agents 0.22, 2026-11-29): the bots,
    # one note each, and every conversation with the AI, a bot's day or a
    # saved chat. Both are written by the AI, never by hand, so a Base is how
    # the person sees them as rows.
    "bot": {
        "folder": "09 AI/Bots",
        "base": "Bots.base",
        "type_value": "bot",
        "columns": [
            ("description", "What it does"),
            ("face", "Face"),
            ("section", "Section"),
            ("lead", "Lead"),
            ("model", "Model"),
            ("voice", "Voice"),
            ("voice_language", "Language"),
        ],
        "views": [
            {"type": "table", "name": "Bots",
             "order": ["file.name", "note.description", "note.face", "note.section", "note.lead", "note.model",
                       "note.voice", "note.voice_language"],
             "sort": [("file.name", "ASC")]},
        ],
    },
    "conversation": {
        "folder": "09 AI/Conversations",
        "base": "Conversations.base",
        "type_value": "conversation",
        "columns": [
            ("date", "Date"),
            ("bot", "Bot"),
            ("provider", "Engine"),
        ],
        "views": [
            {"type": "table", "name": "Conversations",
             "order": ["file.name", "note.date", "note.bot", "note.provider"],
             "sort": [("note.date", "DESC")]},
            {"type": "table", "name": "With a bot", "filters": ['file.hasProperty("bot")'],
             "order": ["file.name", "note.date", "note.bot"], "sort": [("note.date", "DESC")]},
            {"type": "table", "name": "Saved chats", "filters": ['note.source == "icor-chat"'],
             "order": ["file.name", "note.date", "note.provider"], "sort": [("note.date", "DESC")]},
        ],
    },
    "key-element": {
        "folder": "03 My Life/Key Elements",
        "base": "Key Elements.base",
        "type_value": "key-element",
        "columns": [
            ("goals", "Goals"),
            ("people", "People"),
        ],
        "views": [
            {"type": "table", "name": "Key Elements",
             "order": ["file.name", "note.goals", "note.people"],
             "sort": [("file.name", "ASC")],
             "columnSize": {"file.name": 240}},
            {"type": "cards", "name": "Cards",
             "order": ["file.name", "note.goals", "note.people"],
             "sort": [("file.name", "ASC")], "cardSize": 240},
        ],
    },
    "topic": {
        "folder": "03 My Life/Topics",
        "base": "Topics.base",
        "type_value": "topic",
        "columns": [
            ("in_focus", "In focus"),
            ("related_topics", "Related"),
        ],
        "views": [
            {"type": "table", "name": "Topics",
             "order": ["file.name", "note.in_focus", "note.related_topics"],
             "sort": [("file.name", "ASC")],
             "columnSize": {"file.name": 240}},
            # The quarter's Topics in focus (skill quarterly-review): up to three carry `in_focus: true`.
            {"type": "table", "name": "In focus", "filters": ["note.in_focus == true"],
             "order": ["file.name", "note.related_topics"],
             "sort": [("file.name", "ASC")]},
        ],
    },
    "habit": {
        "folder": "03 My Life/Habits",
        "base": "Habits.base",
        "type_value": "habit",
        "columns": [
            # One object per habit (2026-11-29): its cadence and the Goals
            # it carries live on it; the Planner tracks its check-ins from here.
            ("status", "Status"),
            ("cadence", "Cadence"),
            ("goals", "Goals"),
            ("key_elements", "Key Elements"),
            ("started_on", "Started"),
        ],
        "views": [
            {"type": "table", "name": "Habits",
             "order": ["file.name", "note.cadence", "note.goals", "note.key_elements", "note.started_on"],
             "sort": [("file.name", "ASC")],
             "group": ("note.status", "ASC"), "groupOrder": ["active", "paused", "abandoned", None],
             "columnSize": {"file.name": 260}},
        ],
    },
    # The Outer World (3.0): what others made, one source each. The reading queue is unread sources: `!= true`, not
    # `== false`, because in Bases a missing property is not equal to false, and check-quality.py counts a source
    # with no `consumed` as unread (member report on 2.2.1, item 3).
    "source": {
        "folder": "06 Sources",
        "base": "Sources.base",
        "type_value": "source",
        "columns": [
            ("source_type", "Kind"),
            ("author", "Author"),
            ("topics", "Topics"),
            ("projects", "Projects"),
            ("key_elements", "Key Elements"),
            ("consumed", "Read"),
            ("source_file", "File"),
        ],
        "views": [
            {"type": "table", "name": "Reading queue", "filters": ["note.consumed != true"],
             "order": ["file.name", "note.source_type", "note.author", "note.topics"],
             "sort": [("file.name", "ASC")],
             "columnSize": {"file.name": 340}},
            {"type": "table", "name": "By kind",
             "order": ["file.name", "note.author", "note.topics", "note.projects", "note.key_elements",
                       "note.consumed", "note.source_file"],
             "sort": [("file.name", "ASC")],
             "group": ("note.source_type", "ASC"),
             "groupOrder": ["book", "article", "video", "podcast", "post", "paper", "other", None],
             "columnSize": {"file.name": 340}},
            {"type": "cards", "name": "Cards",
             "order": ["file.name", "note.source_type", "note.author", "note.topics"],
             "sort": [("file.name", "ASC")], "cardSize": 260},
        ],
    },
    "note": {
        "folder": "04 Notes",
        "base": "Notes.base",
        "type_value": "note",
        "columns": [
            ("note_type", "Kind"),
            ("projects", "Projects"),
            ("key_elements", "Key Elements"),
            ("topics", "Topics"),
            ("source_url", "Source"),
        ],
        "views": [
            # The note you worked on last first.
            {"type": "table", "name": "Recent",
             "order": ["file.name", "note.note_type", "note.projects", "note.key_elements", "note.topics",
                       "note.source_url"],
             "sort": [("file.mtime", "DESC")],
             "columnSize": {"file.name": 320}},
            # Ideas you have not decided on yet. An idea with no status is
            # open; one that is promoted, parked or dropped leaves this list.
            {"type": "table", "name": "Open ideas",
             "filters": ['note.note_type == "idea"', 'note.idea_status == "open"'],
             "order": ["file.name", "note.key_elements", "note.projects", "note.topics"],
             "sort": [("file.name", "ASC")],
             "columnSize": {"file.name": 320}},
            {"type": "list", "name": "Compact",
             "order": ["file.name", "note.note_type"],
             "sort": [("file.mtime", "DESC")]},
        ],
    },
    # Your tasks in plain Obsidian, beside ICOR Planner (which reads and writes the same fields). The task's title is
    # its name here: Planner files carry an id as their file name.
    "task": {
        "folder": "07 Planner",
        "base": "Tasks.base",
        "type_value": "planner-item",
        "identity": None,
        "header": ['# Your tasks, in plain Obsidian (Bases). Made by ICOR Planner; edit freely.',
                   '# Tick "Done" to finish a task; the Planner reads the same field.'],
        "columns": [
            ("title", "Task"),
            ("done_local", "Done"),
            ("planned_day", "Day"),
            ("duration_minutes", "Minutes"),
            ("linked_note", "Project"),
            ("kind", "Kind"),
            ("due", "Due"),
        ],
        "views": [
            {"type": "table", "name": "Open tasks",
             "filters": ["note.done_local != true", 'note.status != "done"'],
             "order": ["note.done_local", "note.title", "note.planned_day", "note.duration_minutes",
                       "note.linked_note", "note.kind", "note.due"],
             "sort": [("note.planned_day", "ASC")],
             "columnSize": {"note.done_local": 56, "note.title": 340}},
            {"type": "table", "name": "Done",
             "filters": {"or": ["note.done_local == true", 'note.status == "done"']},
             "order": ["note.done_local", "note.title", "note.planned_day", "note.linked_note"],
             "sort": [("note.planned_day", "DESC")],
             "columnSize": {"note.done_local": 56, "note.title": 340}},
            {"type": "list", "name": "Compact",
             "filters": ["note.done_local != true", 'note.status != "done"'],
             "order": ["note.title", "note.planned_day"],
             "sort": [("note.planned_day", "ASC")]},
        ],
    },
}

# --- the per-type table, from _System/schema.json ------------------------------------------------------------------
# The schema holds the field table as data. These four keep the names the other scripts import (gl002_*), so every
# script that imports them is unchanged.
SCHEMA = "_System/schema.json"
COMMON_FIELDS = {"type", "created", "tags"}   # every note carries them (the schema's "common")


def _schema(root):
    import json
    p = Path(root) / SCHEMA
    if not p.is_file():
        p = Path(__file__).resolve().parent.parent / "schema.json"
    return json.loads(p.read_text(encoding="utf-8"))


def gl002_fields(root):
    # A type's own fields, the ones every note has (`common`) and the ones any type may carry when they apply
    # (`shared`: `from`, the note an object was made in). A schema from before `shared` has none.
    s = _schema(root)
    return {t: set(v["fields"]) | set(s["common"]) | set(s.get("shared") or []) for t, v in s["types"].items()}


def shared_fields(root):
    """The fields any type may carry without listing them (`shared` in the schema): `from`."""
    return set(_schema(root).get("shared") or [])


def quick_fields(root):
    """Per type, the fields shown while writing (`quick` in the schema), in order; a type without one is left out."""
    return {t: list(v["quick"]) for t, v in _schema(root)["types"].items() if v.get("quick")}


def gl002_required(root):
    return {t: set(v["required"]) for t, v in _schema(root)["types"].items()}


def gl002_enums(root):
    return {t: dict(v["values"]) for t, v in _schema(root)["types"].items() if v["values"]}


def team_types(root):
    return set()


def _filters(L, f, indent):
    """A filter block: a list is and-ed; {"or": [...]} is or-ed."""
    pad = " " * indent
    if isinstance(f, dict):
        (op, items), = f.items()
    else:
        op, items = "and", f
    L.append("%sfilters:" % pad)
    L.append("%s  %s:" % (pad, op))
    for x in items:
        L.append("%s    - %s" % (pad, x))


def render(entity):
    e = REGISTRY[entity]
    identity = e.get("identity", "file.name")
    L = list(e.get("header") or [
        "# Generated by _System/Tools/new-base.py",
        "# Columns are fields from _System/schema.json. To change them: the schema,",
        "# then the registry in new-base.py, then re-stamp.",
    ])
    L.append("filters:")
    L.append("  and:")
    L.append('    - file.inFolder("%s")' % e["folder"])
    L.append('    - file.ext == "md"')
    L.append('    - note.type == "%s"' % e["type_value"])
    L.append("properties:")
    if identity == "file.name":
        L.append("  file.name:")
        L.append("    displayName: Name")
    for prop, disp in e["columns"]:
        L.append("  note.%s:" % prop)
        L.append("    displayName: %s" % disp)
    L.append("views:")
    # Named views over the SAME collection. A collection is (folder, type)
    # per GL-1006, so a second kind inside one type is a VIEW, never a second
    # Base and never a second folder. This is what makes "the outer world
    # library" a filter rather than a room.
    for v in e["views"]:
        L.append("  - type: %s" % v["type"])
        L.append("    name: %s" % v["name"])
        if v.get("filters"):
            _filters(L, v["filters"], 4)
        if v.get("group"):
            L.append("    groupBy:")
            L.append("      property: %s" % v["group"][0])
            L.append("      direction: %s" % v["group"][1])
        if v.get("groupOrder"):
            L.append("    groupOrder:")
            for g in v["groupOrder"]:
                L.append("      - %s" % ("null" if g is None else g))
        L.append("    order:")
        for prop in v["order"]:
            L.append("      - %s" % prop)
        if v.get("sort"):
            L.append("    sort:")
            for prop, direction in v["sort"]:
                L.append("      - property: %s" % prop)
                L.append("        direction: %s" % direction)
        if v.get("columnSize"):
            L.append("    columnSize:")
            for prop, px in v["columnSize"].items():
                L.append("      %s: %d" % (prop, px))
        if v.get("image"):
            L.append("    image: %s" % v["image"])
        if v.get("cardSize"):
            L.append("    cardSize: %d" % v["cardSize"])
    return "\n".join(L) + "\n"


def registry_problems(root, entity):
    """What in one registry entry the schema does not hold: a column, a view's property or a group the type does not
    declare. A drifted registry must lose to the schema, never win."""
    e = REGISTRY[entity]
    declared = gl002_fields(root).get(e["type_value"], COMMON_FIELDS)
    values = gl002_enums(root).get(e["type_value"], {})
    out = ["column %s" % p for p, _ in e["columns"] if p not in declared]
    for v in e["views"]:
        used = list(v["order"]) + [p for p, _ in v.get("sort") or []] + list((v.get("columnSize") or {}))
        if v.get("group"):
            used.append(v["group"][0])
        if v.get("image"):
            used.append(v["image"])
        for p in used:
            if p.startswith("note.") and p[5:] not in declared:
                out.append("%s uses %s" % (v["name"], p))
        if v.get("groupOrder"):
            field = v["group"][0][5:]
            allowed = values.get(field)
            for g in v["groupOrder"]:
                if g is not None and allowed is not None and g not in allowed:
                    out.append("%s groups by %s, which has no value %r" % (v["name"], field, g))
    return out


# --- re-stamping: only what the person has not changed ----------------------------------------------------------------
# A .base is the person's as soon as they touch it: a column moved or widened, a sort, a view added from the toolbar,
# and Obsidian writes it into the file. So `--restamp` rewrites a base only when it is still one of the versions the
# scaffold shipped, and lists the rest for the person to choose.
#
# How "still a shipped version" is decided: bases-shipped.json beside this script holds, per base, the SHA-256 of the
# canonical form of every version of that file the scaffold ever shipped (built from the repository's history with
# `--record`), each both as shipped and as Obsidian saves it back (without its comment lines). The canonical form is
# the file parsed, `note.` dropped from property ids, keys sorted and its comment lines kept word for word: what
# Obsidian changes when it saves a base whose meaning nobody touched (it drops comments, writes `status` for
# `note.status` and puts a view's keys in its own order) is no change; anything else, a value or a comment the person
# wrote, is the person's and the file is left as it is. The one case it cannot tell apart: a person who only deleted
# the shipped comments looks like an Obsidian re-save, and gets the new version.
SHIPPED_HASHES = "bases-shipped.json"


def _scalar(raw):
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1]
    low = raw.lower()
    if low in ("null", "~", ""):
        return None
    if low in ("true", "false"):
        return low == "true"
    if re.fullmatch(r"-?\d+", raw):
        return int(raw)
    if raw.startswith("[") and raw.endswith("]"):
        return [_scalar(x) for x in raw[1:-1].split(",") if x.strip()]
    return raw


def _parse(lines, i, indent):
    """The block-YAML subset a .base file is written in (mappings, sequences, scalars). Returns (value, next line)."""
    item = lambda l: l == "-" or l.startswith("- ")        # Obsidian writes a null item as a bare "- "
    if i < len(lines) and lines[i][0] == indent and item(lines[i][1]):
        out = []
        while i < len(lines) and lines[i][0] == indent and item(lines[i][1]):
            body = lines[i][1][2:]
            if re.match(r"^[^\s\"'][^:]*:(\s|$)", body):          # a mapping inside the sequence
                lines[i] = (indent + 2, body)
                val, i = _parse(lines, i, indent + 2)
            else:
                val, i = _scalar(body), i + 1
            out.append(val)
        return out, i
    out = {}
    while i < len(lines) and lines[i][0] == indent:
        key, _, rest = lines[i][1].partition(":")
        key, rest = _scalar(key), rest.strip()
        if key in out:
            raise ValueError("duplicate key %r" % key)       # YAML readers disagree on which one wins: compare as text
        i += 1
        if rest:
            out[key] = _scalar(rest)
        elif i < len(lines) and lines[i][0] > indent:
            out[key], i = _parse(lines, i, lines[i][0])
        elif i < len(lines) and lines[i][0] == indent and item(lines[i][1]):
            out[key], i = _parse(lines, i, indent)
        else:
            out[key] = None
    return out, i


def _short(v):
    """note.status and status are one property: Obsidian writes the short form in order, sort and groupBy."""
    if isinstance(v, str) and re.fullmatch(r"note\.[A-Za-z0-9_-]+", v):
        return v[5:]
    if isinstance(v, list):
        return [_short(x) for x in v]
    if isinstance(v, dict):
        return {str(_short(k)): _short(x) for k, x in v.items()}   # str: a key like `1:` beside `a:` must not break sorting
    return v


def strip_comments(text):
    """The file as Obsidian writes it back: it keeps no comment lines."""
    return "\n".join(l for l in text.replace("\r\n", "\n").split("\n") if not l.lstrip().startswith("#")) + "\n"


def canonical(text):
    """A base's meaning, as text. Parsed, `note.` dropped from property ids, keys sorted; the comment lines are kept,
    word for word and in order. So what Obsidian changes when it re-saves a base nobody touched (`status` for
    `note.status`, keys in its own order, whitespace) is no change, and a moved column, a new sort, a widened column,
    another view or a comment the person wrote is. A file outside the subset this reads (a `|` or `>` block, a tab, a
    line it cannot place) is compared as its text with only trailing spaces and blank lines left out. Never raises."""
    import json
    raw = text.replace("\r\n", "\n").split("\n")
    plain = "raw:" + "\n".join(l.rstrip() for l in raw if l.strip())
    comments = [l.strip() for l in raw if l.lstrip().startswith("#")]
    lines = [(len(l) - len(l.lstrip(" ")), l.strip()) for l in raw if l.strip() and not l.lstrip().startswith("#")]
    if any("\t" in l for l in raw) or any(re.search(r":\s*[|>][-+0-9]*\s*$", l) for _, l in lines):
        return plain
    try:
        doc, end = _parse(lines, 0, 0)
        if end != len(lines):
            return plain
        return json.dumps({"doc": _short(doc), "comments": comments}, sort_keys=True, ensure_ascii=False)
    except Exception:
        return plain


def canonical_hash(text):
    import hashlib
    return hashlib.sha256(canonical(text).encode("utf-8")).hexdigest()


def shipped_hashes():
    import json
    p = Path(__file__).resolve().parent / SHIPPED_HASHES
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8")).get("bases", {})


def restamp(root, dry_run=False):
    """Bring every registry base up to date where the person has not changed it. Returns (rows, exit code)."""
    shipped = shipped_hashes()
    rows, rc = [], 0
    for entity, e in REGISTRY.items():
        rel = "%s/%s" % (e["folder"], e["base"])
        dest = root / rel
        probs = registry_problems(root, entity)
        if probs:
            rows.append("FAIL %s: the registry does not match the schema (%s)" % (rel, "; ".join(probs)))
            rc = 1
            continue
        new = render(entity)
        if not dest.exists():
            if not dest.parent.is_dir():
                rows.append("SKIP %s: its folder is not here" % rel)
                continue
            if not dry_run:
                noteio.write_note(dest, new)
            rows.append("OK stamped %s (it was missing)" % rel)
            continue
        old = dest.read_text(encoding="utf-8")
        h = canonical_hash(old)
        if h in (canonical_hash(new), canonical_hash(strip_comments(new))):   # also as Obsidian saved it back
            rows.append("OK up to date %s" % rel)
        elif h in shipped.get(rel, []):
            if not dry_run:
                noteio.write_note(dest, new)
            rows.append("OK %s %s (it was a shipped version, unchanged)" % ("would update" if dry_run else "updated", rel))
        else:
            rows.append("SKIP %s: changed since it was shipped, so it stays as you have it "
                        "(delete it and run this again for the new version)" % rel)
    return rows, rc


def record(root):
    """Maintainers: write bases-shipped.json from every version of every registry base on a release line (tags, main,
    the release candidate), plus the files as they are now. Run after a re-stamp, before the release."""
    import json, subprocess
    want = {"%s/%s" % (e["folder"], e["base"]) for e in REGISTRY.values()}
    found = {rel: set() for rel in want}
    # Shipped = released: every tag, the main line and the release candidate, never a work branch (a version that
    # only lived on a branch was never in anybody's folder, and must not count as untouched).
    git = lambda *a: subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True)
    refs = git("tag", "--list").stdout.split()
    refs += [r for r in ("main", "origin/main", "scaffold/release-candidate", "origin/scaffold/release-candidate")
             if git("rev-parse", "--verify", "--quiet", r).returncode == 0]
    objs = git("rev-list", "--objects", *refs).stdout.splitlines() if refs else []
    for line in objs:
        sha, _, path = line.partition(" ")
        if path in want:
            blob = subprocess.run(["git", "-C", str(root), "cat-file", "-p", sha],
                                  capture_output=True, check=True).stdout.decode("utf-8")
            found[path].add(canonical_hash(blob))
            found[path].add(canonical_hash(strip_comments(blob)))   # the same version as Obsidian saves it back
    for rel in want:
        if (root / rel).is_file():
            now = (root / rel).read_text(encoding="utf-8")
            found[rel].update({canonical_hash(now), canonical_hash(strip_comments(now))})
    data = {"about": "SHA-256 of the canonical form (new-base.py canonical()) of every version of each base ICOR "
                     "for Life shipped. new-base.py --restamp rewrites a base only when its hash is here.",
            "bases": {rel: sorted(found[rel]) for rel in sorted(want)}}
    out = Path(__file__).resolve().parent / SHIPPED_HASHES
    noteio.write_note(out, json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("entity", nargs="?")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--restamp", action="store_true",
                    help="update every base that is still a shipped version; list the ones you changed")
    ap.add_argument("--dry-run", action="store_true", help="with --restamp: say what would change, write nothing")
    ap.add_argument("--record", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--root", default=None)
    a = ap.parse_args()
    root = Path(a.root).resolve() if a.root else DEFAULT_ROOT

    if a.list:
        for name, e in REGISTRY.items():
            print("%-12s -> %s/%s" % (name, e["folder"], e["base"]))
        return 0
    if a.record:
        print("OK recorded -> %s" % record(root))
        return 0
    if a.restamp:
        rows, rc = restamp(root, a.dry_run)
        print("\n".join(rows))
        skipped = sum(r.startswith("SKIP") for r in rows)
        print("%s %d bases checked, %d left as you have them" % ("FAIL" if rc else "OK", len(rows), skipped))
        return rc

    if not a.entity:
        sys.exit("FAIL name an entity type (or --list, --restamp)")
    if a.entity not in REGISTRY:
        sys.exit("FAIL unknown entity type %r; registry knows: %s"
                 % (a.entity, ", ".join(sorted(REGISTRY))))

    e = REGISTRY[a.entity]
    probs = registry_problems(root, a.entity)
    if probs:
        sys.exit("FAIL the registry for %r does not match the schema: %s "
                 "(update _System/schema.json first)" % (a.entity, "; ".join(probs)))

    folder = root / e["folder"]
    if not folder.is_dir():
        sys.exit("FAIL target folder missing: %s" % e["folder"])
    dest = folder / e["base"]
    if dest.exists():
        sys.exit("FAIL %s exists, refusing to overwrite "
                 "(run --restamp to update an untouched one, or delete it first)"
                 % dest.relative_to(root))

    noteio.write_note(dest, render(a.entity))
    print("OK stamped -> %s" % dest.relative_to(root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
