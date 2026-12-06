#!/usr/bin/env python3
"""Measure the quality of what is in the vault, by hand or by AI.

Usage:
  check-quality.py [<vault-root>] [--json] [--write]

  (no flag)  one line per metric, then the findings, for a person
  --json     the whole report on stdout, for a machine
  --write    the same report to .icor-for-life/scripts/quality.json, which
             the ICOR for Life - Scaffold Check plugin reads and renders

validate-scaffold.py answers "is this a scaffold": rooms, names, shapes.
This answers "is what is IN it any good": links, enums, required fields,
invented fields, orphans, dangling links, the queues that are backing up.
Two questions, two scripts, on purpose (GL-1005): a structure failure
stops a release, a quality finding is a conversation with the member.

Everything the guideline states is READ from the guideline. The field
lists, the required fields and the closed value sets all come from
GL-1002's own table (and GL-1015's team rows, when myPKA shares this
folder) through new-base.py's parser, so a ruling changes one markdown
table and this script changes with it. What lives here is only
what GL-1002 cannot state: the thresholds below, and how a metric is
counted.

The report shape is schema 1, documented in Scripts/README.md, and is a
contract with the plugin: ids, order and field names do not change inside
a schema version.

Exit 0 = the report was produced (read `health` for the verdict).
Exit 1 = refused: the path is not a scaffold, or the report cannot be
written. A missing report is never a green.
"""
import argparse, datetime, difflib, importlib.util, json, re, sys, time
from pathlib import Path

# NO BYTECODE IN THE TREE WE ARE POINTED AT. This script importlib-loads a
# sibling out of Scripts/, and stock CPython then writes
# Scripts/__pycache__/<sibling>.cpython-3NN.pyc beside it, which is INSIDE the
# vault or the repo it was asked to read. A script that writes into the thing
# it measures is a script whose measurement nobody can trust, and the write is
# invisible under macOS's /usr/bin/python3, which redirects bytecode to its own
# cache (Conrad Froehling, 2026-09-16). PYTHONDONTWRITEBYTECODE is read at
# interpreter STARTUP, so only this assignment reaches a process already
# running.
sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = HERE.parents[1]

_spec = importlib.util.spec_from_file_location("new_base", HERE / "new-base.py")
new_base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(new_base)
# A habit's check-ins are read one way everywhere: the Check-ins table at the end of the habit note (3 Dec 2026).
_spec = importlib.util.spec_from_file_location("habit_checkins", HERE / "habit-checkins.py")
habit_checkins = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(habit_checkins)
# A note's file name says what it is without its folder (Tom, 3 Dec 2026): descriptive-names.py holds the rule.
_spec = importlib.util.spec_from_file_location("descriptive_names", HERE / "descriptive-names.py")
descriptive_names = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(descriptive_names)

SCHEMA = 1

# The thresholds. `attention` is the value at which a metric stops being
# green, `broken` the value at which it needs the member today. Both are
# "this many or more". They are judgement, which is why they are here and
# not in GL-1002, and they are in ONE place so a member can move them.
THRESHOLDS = {
    # one note filed under nothing is already worth a question
    "notes_missing_link": {"attention": 1, "broken": 50},
    # a value outside a closed set breaks every Base that filters on it
    "enum_violations": {"attention": 1, "broken": 20},
    # a required field is what the guideline says the note cannot do without
    "missing_required_fields": {"attention": 1, "broken": 20},
    # a field GL-1002 does not declare is invisible to every live view
    "invented_fields": {"attention": 1, "broken": 20},
    # orphans accumulate slowly; a hundred of them is a graph nobody walks
    "orphans": {"attention": 1, "broken": 100},
    # a link to nothing is a promise the vault does not keep
    "dangling_links": {"attention": 1, "broken": 50},
    # a document whose file is gone is the one failure that loses data
    "documents_without_file": {"attention": 1, "broken": 10},
    "videos_without_file": {"attention": 1, "broken": 10},
    # the inbox is a queue that empties; anything sitting in it is waiting
    "unprocessed_captures": {"attention": 1, "broken": 30},
    # a capture older than three days has stopped being a capture
    "unprocessed_capture_oldest_days": {"attention": 3, "broken": 14},
    # unread references are allowed to wait; a pile of them is a decision
    "unconsumed_references": {"attention": 1, "broken": 30},
    # one thing, one note: a duplicate pair splits a subject in half
    "duplicate_entities": {"attention": 1, "broken": 5},
    # a name like brief.md or draft.md says nothing outside its folder; a warning, never broken
    "generic_names": {"attention": 1, "broken": 10 ** 9},
    # a note still under the temporary name a new note opens with ("Untitled note", "2026-12-05_untitled"): it holds
    # words (an untouched one goes to the trash on its own), so it is kept, but it wants a name; a warning, never broken
    "untitled_leftovers": {"attention": 1, "broken": 10 ** 9},
}

# The metric order IS the contract with the plugin; never reorder.
METRIC_ORDER = [
    ("notes_missing_link", "Notes without a link", "notes"),
    ("enum_violations", "Enum violations", "fields"),
    ("missing_required_fields", "Missing required fields", "notes"),
    ("invented_fields", "Invented fields", "fields"),
    ("orphans", "Orphans", "notes"),
    ("dangling_links", "Dangling links", "links"),
    ("documents_without_file", "Documents without a file", "notes"),
    ("videos_without_file", "Videos without a file", "notes"),
    ("unprocessed_captures", "Unprocessed captures", "notes"),
    ("unprocessed_capture_oldest_days", "Oldest unprocessed capture", "days"),
    ("unconsumed_references", "Unread sources", "notes"),
    ("duplicate_entities", "Duplicate entities", "pairs"),
    ("generic_names", "Generic file names", "notes"),       # added 3 Dec 2026, at the end: the order is the contract
    ("untitled_leftovers", "Untitled leftovers", "notes"),   # added 5 Dec 2026 (ICOR-77, instant creation), at the end
]
# Where a member or an AI reads what to do about a metric. The key stays `sop` (report schema 1); its value
# is a page in the folder, never an internal id (qualification R2-14, 2026-12-02).
SOP = "09 AI/Skills/check-quality/SKILL.md"
# The temporary names the suite's instant creation gives a new note (ICOR kit 1.9.0, fresh.ts): "Untitled note",
# "Untitled key element 2", a journal entry's "2026-12-05_untitled-3".
UNTITLED = re.compile(r"^(?:Untitled [a-z]+(?: [a-z]+)?(?: \d+)?|\d{4}-\d{2}-\d{2}_untitled(?:-\d+)?)$")
MAX_FINDINGS = 200
# Two metrics describe one queue: how many are waiting, and how long the
# oldest has waited. A per-file finding belongs to the count metric but
# must carry the worse of the two, or a single capture waiting for a
# month would be filed as `ok` and never shown. The scratchpad is no queue
# (3.0): nothing stamps it, and a day left as it is is allowed.
PAIRED = {
    "unprocessed_captures": "unprocessed_capture_oldest_days",
}

SCAN_ROOTS = ["03 My Life", "02 Journal", "04 Notes", "05 Contacts", "06 Sources", "01 Daily Notes", "00 Inbox"]

# Which link fields carry the link rule, per type. GL-1002 states the rule
# in prose ("at least one of projects / key_elements / topics", "no project
# without a goal"), which no table column can hold, so the two rules are
# named here and nowhere else.
LINK_RULE = {
    "note": ("projects", "key_elements", "topics"),
    "project": ("goal",),
}
# Where each entity type lives, for the counts and the duplicate check.
ENTITY_FOLDERS = {
    "person": "05 Contacts/People",
    "company": "05 Contacts/Companies",
    "project": "03 My Life/Projects",
    "goal": "03 My Life/Goals",
    "habit": "03 My Life/Habits",
    "topic": "03 My Life/Topics",
    "key-element": "03 My Life/Key Elements",
    "note": "04 Notes",
    "document": "04 Notes",
    "source": "06 Sources",
}
SKIP_NAMES = {"README.md", "_template.md"}
# The types the orphan check reads: what lives in an entity folder and is
# meant to be linked to, and a note that declares no type at all.
ORPHAN_TYPES = (set(ENTITY_FOLDERS) - {"source"}) | {""}



def canvas_holds_notes(path):
    """True when a .canvas file has at least one file card pointing at a note."""
    try:
        data = json.loads(path.read_text(encoding="utf-8") or "{}")
    except (OSError, ValueError):
        return False
    return any(n.get("type") == "file" and str(n.get("file", "")).endswith(".md")
               for n in data.get("nodes", []) if isinstance(n, dict))

def entity_folder(rel):
    """The entity folder a note sits ANYWHERE under, or None.

    `04 Notes/Books/x.md` is under `04 Notes`, just as
    `04 Notes/x.md` is. The orphan and duplicate checks used to
    compare the note's parent folder with these folders exactly, so a note one
    subfolder down was never checked and nothing said so, while the counts in
    the same report include it (member report on 2.2.1, item 4). GL-1004
    allows such a subfolder."""
    posix = rel.as_posix()
    for folder in sorted(set(ENTITY_FOLDERS.values()), key=len, reverse=True):
        if posix.startswith(folder + "/"):
            return folder
    return None
WIKILINK = re.compile(r"!?\[\[([^\]\n]+)\]\]")
# The captured group is everything between the brackets, escaped alias pipe
# included; `link_name` below is what turns it into a target.
# A fenced block and an inline code span are code, not prose. `[[Some Note]]`
# written inside a fence in an SOP is an EXAMPLE of a link, not a link, and
# counting it made every guideline that teaches wikilinks look like a note
# full of dangling links (Brian Carroll, T16-7). Same reader shape as
# GL-1011's linker, so the two agree on what a code span is. An unterminated
# fence runs to the end of the file, because that is how a renderer reads it.
CODE_FENCE = re.compile(r"(?ms)^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?(?:^[ \t]*\1[^\n]*$|\Z)")
CODE_SPAN = re.compile(r"`[^`\n]*`")
SEVERITY_RANK = {"broken": 0, "attention": 1, "ok": 2}


# --- reading ---------------------------------------------------------------

def blank_code(text):
    """The note with every fenced block and inline code span replaced by
    spaces. BLANKED, not deleted: every offset and every line number stays
    exactly where it was, so a finding still points at the right line."""
    def wipe(m):
        return "".join(c if c == "\n" else " " for c in m.group(0))
    return CODE_SPAN.sub(wipe, CODE_FENCE.sub(wipe, text))


def split_front(text):
    """(frontmatter text, body). Both may be empty; never raises."""
    if not text.startswith("---\n"):
        return "", text
    end = text.find("\n---\n", 4)
    if end == -1:
        return "", text
    return text[4:end], text[end + 5:]


def strip_comment(rest):
    """A frontmatter value without its trailing `# comment`, by the YAML rule:
    a `#` starts a comment after whitespace and outside a quoted scalar. A quote
    only opens one at the start of a value, so the apostrophe in `it's # x`
    opens nothing."""
    quote, opens, i = None, True, 0
    while i < len(rest):
        ch = rest[i]
        if quote == '"' and ch == "\\":
            i += 1
        elif quote == "'" and rest[i:i + 2] == "''":
            i += 1
        elif quote:
            quote = None if ch == quote else quote
        elif ch in "\"'" and opens:
            quote = ch
        elif ch == "#" and i and rest[i - 1].isspace():
            return rest[:i]
        opens = ch in "[," or (ch.isspace() and opens)
        i += 1
    return rest


# A quoted string in the frontmatter. A wikilink is only a link there when it
# is one: `rects: [[72.5, 400, 300, 520]]` on a PDF highlight is numbers, and
# an unquoted `[[X]]` is a list in YAML and no link in Obsidian.
QUOTED = re.compile(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\n]|\'\')*\'')


def front_links(front):
    """Everything in a frontmatter block a link scan may read."""
    return "\n".join(s for line in front.splitlines()
                     for s in QUOTED.findall(strip_comment(line)))


def parse_front(front):
    """{key: value} for a frontmatter block, values kept as written.

    A list is returned as a Python list, a scalar as a string. This is not
    a YAML library and does not need to be: the vault's frontmatter is
    flat, and stdlib-only keeps the script runnable in any vault with no
    install step."""
    out = {}
    lines = front.splitlines()
    i = 0
    while i < len(lines):
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):(.*)$", lines[i])
        if not m:
            i += 1
            continue
        key, rest = m.group(1), strip_comment(m.group(2)).strip()
        if rest.startswith("[") and rest.endswith("]"):
            out[key] = [unquote(v) for v in split_items(rest[1:-1]) if v.strip()]
        elif rest:
            out[key] = unquote(rest)
        else:
            items, j = [], i + 1
            while j < len(lines) and re.match(r"^\s+-\s*", lines[j]):
                items.append(unquote(strip_comment(re.sub(r"^\s+-", "", lines[j]))))
                j += 1
            out[key] = items if items else ""
            i = j - 1
        i += 1
    return out


def split_items(s):
    """Split an inline list on commas that are not inside brackets or quotes."""
    parts, cur, depth, quote = [], [], 0, None
    for ch in s:
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch in "[":
            depth += 1
        elif ch in "]":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append("".join(cur)); cur = []; continue
        cur.append(ch)
    parts.append("".join(cur))
    return parts


def unquote(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    return v.strip()


def as_list(value):
    if isinstance(value, list):
        return [v for v in value if str(v).strip()]
    return [value] if str(value).strip() else []


def link_name(raw):
    """The note a wikilink points at: no alias, no heading, no block id."""
    s = str(raw).strip()
    m = re.fullmatch(r"!?\[\[(.+?)\]\]", s)
    if m:
        s = m.group(1)
    # `\|` is the alias separator too. Inside a markdown table a raw pipe
    # ends the cell, so a table link MUST escape it, and Obsidian renders
    # `[[Note\|Alias]]` exactly like `[[Note|Alias]]`. Splitting on the bare
    # pipe alone left the backslash glued to the target and made all 17 table
    # links in SOPs/INDEX.md read as pointing at notes that do not exist
    # (Steven Koegler, 2026-09-01, the same reader defect he reported against
    # the old myPKA validator). A genuinely missing target still dangles: this
    # changes what the target IS, never whether it has to resolve.
    s = re.split(r"\\?\|", s, maxsplit=1)[0]
    # maxsplit= by name: the positional third argument to re.split is
    # deprecated since Python 3.13 and prints a DeprecationWarning straight
    # into the member's terminal (Andrew Gillley, T13-5).
    s = re.split(r"[#^]", s, maxsplit=1)[0]
    return s.strip()


def norm(s):
    return re.sub(r"\s+", " ", str(s).strip()).casefold()


def truthy(v):
    return str(v).strip().strip("\"'").lower() in ("true", "yes", "1")


def is_yaml_true(v):
    """A frontmatter value Obsidian reads as the boolean true: `true` in any
    case, never a `yes` or a `1`, which YAML 1.2 reads as text and a number.
    The Reading queue in Notes.base keeps a reference unless
    `note.consumed == true`, so the unread count here uses the same rule;
    with `truthy()` a `consumed: yes` was read here and still queued there
    (member report on 2.2.1, item 3)."""
    return str(v).strip().lower() == "true"


# --- the run ---------------------------------------------------------------

def hidden(rel):
    return any(p.startswith(".") for p in rel.parts)


def collect(root):
    """Every file in the vault, and every markdown note read once."""
    files, notes = [], {}
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if hidden(rel):
            continue
        files.append(rel)
        if p.suffix == ".md":
            text = p.read_text(encoding="utf-8", errors="ignore")
            front, body = split_front(text)
            # `text` is what the note says; `prose` is the same note with code
            # blanked, and is what the link scans read. Of the frontmatter it
            # keeps the quoted strings: a wikilink in a `topics:` list is a
            # real link, a numeric `rects:` array is not.
            notes[rel] = {"front": parse_front(front), "text": text,
                          "body": body, "prose": front_links(front) + "\n" + blank_code(body)}
    return files, notes


def _in_scan(rel):
    """True while this path lives in a room this report reads."""
    return bool(rel.parts) and rel.parts[0] in SCAN_ROOTS


def _is_journal(rel):
    """`06 AI Team/Agents/<Name>/Journal/<entry>.md`, and nothing else.

    An agent journal is written prose with frontmatter and a GL-1002 type,
    and nothing was checking it: SCAN_ROOTS names three rooms and
    `06 AI Team` is not one of them, so a journal entry could carry any
    type at all and this report said ok (Brian Carroll, B2-8).

    The GLOB is in scope, never the room. `06 AI Team` whole is 98 findings
    on the pristine tree and a broken health line, from three separate
    questions nobody has ruled on yet; widening to the room to reach the
    journals would import all of them."""
    p = rel.parts
    return (len(p) == 5 and p[0] == "06 AI Team" and p[1] == "Agents"
            and p[3] == "Journal" and rel.suffix == ".md")


def _shorter(a, b):
    """Obsidian's "shortest path when possible": of two notes that answer to
    the same name, the one nearer the top of the vault wins, and a tie is
    broken on the path string so the answer never depends on walk order.

    With one rule in front of depth (Brian Carroll, B2-3): a candidate
    inside SCAN_ROOTS beats one outside it. A 2.x Planner kept a note of
    the SAME name as the habit, one in its `Habits/` folder (three
    segments) and one in `03 My Life/Habits/` (four). Depth
    alone therefore always picked the Planner copy, every bare `[[X]]` in
    the vault credited its backlink to a note this report does not read,
    and the member's own habit note was reported as an orphan while a link
    to it sat in plain sight. Path-qualified FIELDS fix the fields; they
    cannot fix a bare link written in prose, which is what was reported.

    This is not a departure from Obsidian's rule so much as a reading of
    it: of two notes that answer to the same name, this report prefers the
    one it is actually reporting on."""
    if a is None:
        return b
    return min((a, b), key=lambda r: (not _in_scan(r), len(r.parts),
                                      len(r.as_posix()), r.as_posix()))


def resolver(files, notes=None):
    """Obsidian-shaped link resolution: full path, filename, stem, alias.

    Two corrections over the 1.23.1 reader (Brian Carroll, T16-6). It took
    the FIRST file the walk happened to hand it, so `[[Notes]]` resolved to
    whichever `Notes.md` os.walk reached first and the answer changed with
    the folder name beside it. And it never read `aliases`, so every link
    written to an alias, which is what an alias is for, was reported as
    dangling. Aliases are indexed last and never displace a real filename:
    a note IS its name first.
    """
    by_path, by_name, by_stem, by_alias = {}, {}, {}, {}
    for rel in files:
        for key in (norm(rel.as_posix()), norm(rel.with_suffix("").as_posix())):
            by_path[key] = _shorter(by_path.get(key), rel)
        by_name[norm(rel.name)] = _shorter(by_name.get(norm(rel.name)), rel)
        by_stem[norm(rel.stem)] = _shorter(by_stem.get(norm(rel.stem)), rel)
    for rel, n in (notes or {}).items():
        for al in as_list(n["front"].get("aliases", "")):
            key = norm(link_name(al))
            if key:
                by_alias[key] = _shorter(by_alias.get(key), rel)

    def resolve(name):
        k = norm(name)
        if not k:
            return None
        return (by_path.get(k) or by_name.get(k) or by_stem.get(k)
                or by_alias.get(k))
    return resolve


def note_type(rel, front, known=None):
    """The type of a note: what it declares, else what its room implies.
    A blank daily note declares nothing by design (GL-1007), and a capture
    dropped in the inbox by hand may declare nothing either.

    A declared type that is NOT a GL-1002 type is not a type, so the room
    wins over it. Before 2026-09-14 a declared value won unconditionally, and
    a scratchpad carrying `type: daily` left the unprocessed queue with
    `processed: false` still on it while the report said zero of everything
    (pilot A finding F8). The value is not swallowed: the caller reports it
    as an enum violation naming what the allowed values are."""
    t = str(front.get("type", "")).strip()
    if t and (known is None or t in known):
        return t
    first = rel.parts[0] if rel.parts else ""
    if first == "01 Daily Notes":
        return "scratchpad"
    if first == "00 Inbox":
        return "capture"
    return ""


def age_days(rel, root, front, today):
    """How long this has been waiting: the date it carries, else its mtime."""
    for key in ("date", "captured", "created"):
        v = str(front.get(key, ""))[:10]
        try:
            return (today - datetime.date.fromisoformat(v)).days
        except ValueError:
            pass
    m = re.match(r"(\d{4}-\d{2}-\d{2})", rel.stem)
    if m:
        try:
            return (today - datetime.date.fromisoformat(m.group(1))).days
        except ValueError:
            pass
    ts = (root / rel).stat().st_mtime
    return (today - datetime.date.fromtimestamp(ts)).days


def run(root):
    today = datetime.date.today()
    declared = new_base.gl002_fields(root)
    required = new_base.gl002_required(root)
    # A required field a note may leave empty while another field has one of
    # the listed values (`optional_when` in the schema): a draft project may
    # have no goal yet (Tom, 2026-12-02), so it is neither missing its goal
    # nor linked to nothing.
    optional_when = {k: (v.get("optional_when") or {}) for k, v in new_base._schema(root)["types"].items()}

    def optional_now(t, front, field):
        cond = optional_when.get(t, {}).get(field) or {}
        return any(str(front.get(f, "")).strip().strip("\"'") in vals for f, vals in cond.items())
    enums = new_base.gl002_enums(root)
    # The type column of the same table. A value outside it is not a type,
    # and nothing downstream may act on it as if it were.
    known_types = set(declared) | {"scratchpad", "capture"}
    # Which guideline a type's fields live in: GL-1015 for the team half,
    # GL-1002 for everything else. Named in the finding so the fix lands in
    # the right file.
    team = new_base.team_types(root)

    files, notes = collect(root)
    resolve = resolver(files, notes)
    findings = []
    values = {k: 0 for k, _, _ in METRIC_ORDER}

    def add(metric, path, message, action):
        findings.append({"metric": metric, "severity": None,
                         "path": path, "message": message, "action": action})

    # --- the fields a type shows while writing (`quick`) are its own -----------
    # ICOR Objects shows them on an object made inline in a note; a name that is
    # not one of the type's fields would show a row nothing reads.
    for t, quick in sorted(new_base.quick_fields(root).items()):
        for field in quick:
            if field not in declared.get(t, set()) or field == "type":
                values["invented_fields"] += 1
                add("invented_fields", "_System/schema.json",
                    "`quick` of type `%s` names `%s`, which is not one of its fields." % (t, field),
                    "Name one of the type's fields in its `quick`, or add the field to the type first.")

    # Backlinks over the WHOLE vault: a link from a Workstream or a Planner
    # note counts. A note that links to itself is not linked to.
    linked_to = set()
    # A note that links OUT to another note (a habit to the goal it carries, a
    # project to its goal) is connected to the map too: principle 2 asks what a
    # thing connects to, in either direction. Frontmatter links count as well
    # as prose (Planner's New habit writes the goal into `goals`, qualification
    # run 2, R2-15).
    links_out = set()
    for rel, n in notes.items():
        raws = list(WIKILINK.findall(n["prose"]))
        for v in n["front"].values():
            raws.extend(WIKILINK.findall(" ".join(str(x) for x in v) if isinstance(v, list) else str(v)))
        for raw in raws:
            tgt = resolve(link_name(raw))
            if tgt is not None and tgt != rel:
                linked_to.add(tgt)
                links_out.add(rel)

    in_scan = [rel for rel in notes
               if _in_scan(rel)  # 3.0: agents' journals live outside the folder, or in a myPKA team that checks its own
               and rel.name not in SKIP_NAMES]

    capture_ages = []
    identities = {}          # (folder, normalised name) -> [paths]

    for rel in sorted(in_scan):
        n = notes[rel]
        front = n["front"]
        t = note_type(rel, front, known_types)
        posix = rel.as_posix()

        # --- the type itself is an enum ------------------------------------
        declared_type = str(front.get("type", "")).strip()
        if declared_type and declared_type not in known_types:
            values["enum_violations"] += 1
            add("enum_violations", posix,
                "`type` is `%s`, which is not one of the types _System/schema.json declares."
                % declared_type,
                "Set `type` to one of %s." % ", ".join(sorted(known_types)))
        archived = "/archive/" in "/" + posix

        # --- the link rule -------------------------------------------------
        if t in LINK_RULE and not all(optional_now(t, front, f) for f in LINK_RULE[t]):
            if not any(as_list(front.get(f, "")) for f in LINK_RULE[t]):
                values["notes_missing_link"] += 1
                add("notes_missing_link", posix,
                    "The note links to nothing in the vault.",
                    "Add one wikilink in %s to the thing it belongs to."
                    % " / ".join(LINK_RULE[t]))

        # --- untitled leftovers: a new note that kept its temporary name (ICOR-77) --
        if UNTITLED.match(rel.stem):
            values["untitled_leftovers"] += 1
            add("untitled_leftovers", posix,
                "`%s` still has the temporary name it was made with." % rel.name,
                "Give it a name: type one in its title in Obsidian (links follow), or delete it if it holds nothing "
                "worth keeping.")

        # --- enums ---------------------------------------------------------
        for field, allowed in enums.get(t, {}).items():
            raw = front.get(field, "")
            # a list of options (a habit's days: [tue, thu, sat]) is fine
            # when every item in it is one of them
            items = raw if isinstance(raw, list) else [raw]
            for v in (str(x).strip() for x in items):
                if v and v not in allowed:
                    values["enum_violations"] += 1
                    add("enum_violations", posix,
                        "`%s` is `%s`, which is not one of %s."
                        % (field, v, ", ".join(allowed)),
                        "Set `%s` to one of %s." % (field, ", ".join(allowed)))

        # --- required fields ------------------------------------------------
        # A scratchpad is exempt: GL-1007 ships the daily note blank on
        # purpose, and frontmatter appears on it only when it is stamped.
        if t and t != "scratchpad" and t in required and front:
            for field in sorted(required[t]):
                if not as_list(front.get(field, "")) and not optional_now(t, front, field):
                    values["missing_required_fields"] += 1
                    add("missing_required_fields", posix,
                        "Required field `%s` is missing or empty." % field,
                        "Fill `%s` in the Properties panel." % field)

        # --- invented fields -------------------------------------------------
        if t in declared:
            for field in sorted(front):
                if field not in declared[t]:
                    values["invented_fields"] += 1
                    near = difflib.get_close_matches(field, sorted(declared[t]), n=1, cutoff=0.8)
                    add("invented_fields", posix,
                        "`%s` is not a field of %s in the schema." % (field, t),
                        ("Rename it to `%s`, or add `%s` to the schema first and then use it." % (near[0], field))
                        if near else
                        ("Rename it to a field of %s, or add `%s` to the schema first and then use it." % (t, field)))

        # --- from: the note this object was made in, one link --------------------
        # ICOR Objects writes it on an object made from a line of a note (inline
        # objects); `shared` in the schema lets every type carry it.
        made_from = as_list(front.get("from", ""))
        if made_from:
            raw = str(made_from[0]).strip()
            if len(made_from) > 1 or not re.fullmatch(r"!?\[\[[^\]\n]+\]\]", raw):
                values["enum_violations"] += 1
                add("enum_violations", posix,
                    "`from` is `%s`, which is not one link to a note." % ", ".join(str(x) for x in made_from),
                    "Set `from` to the link of the note it was made in, like \"[[2026-12-04]]\".")
            # a link to a note that is gone is a dangling link, counted with the rest below

        # --- a habit's check-ins: the markers of its Check-ins table are a closed set too ---------------------
        if t == "habit":
            for row in habit_checkins.parse(n.get("text", ""))["rows"]:
                if habit_checkins.state(row["mark"]) is None:
                    values["enum_violations"] += 1
                    add("enum_violations", posix,
                        "The check-in of %s is `%s`, which is not one of Y, N, _ (done, not done, pending)."
                        % (row["date"], row["mark"]),
                        "Set that row of the Check-ins table to Y, N or _.")

        # --- dangling links ---------------------------------------------------
        for raw in WIKILINK.findall(n["prose"]):
            name = link_name(raw)
            if not name:
                continue      # [[#heading]]: a link inside this note
            if resolve(name) is None:
                values["dangling_links"] += 1
                add("dangling_links", posix,
                    "`[[%s]]` points at a note that does not exist." % name,
                    "Point it at the note that exists, or create `%s`." % name)

        # --- documents without their file --------------------------------------
        if t == "document":
            sf = as_list(front.get("source_file", ""))
            if not sf:
                values["documents_without_file"] += 1
                add("documents_without_file", posix,
                    "A document wrapper note with no `source_file`.",
                    "Link the file in 10 Files/Documents with `source_file`.")
            elif resolve(link_name(sf[0])) is None:
                values["documents_without_file"] += 1
                add("documents_without_file", posix,
                    "`source_file` points at `%s`, which is not in the vault."
                    % link_name(sf[0]),
                    "Move the file onto the shelf in 10 Files/Documents, "
                    "or fix the link.")

        # --- videos without their file -----------------------------------------
        if t == "video":
            sf = as_list(front.get("source_file", ""))
            if not sf:
                values["videos_without_file"] += 1
                add("videos_without_file", posix,
                    "A video note with no `source_file`.",
                    "Link the video in 10 Files/Videos with `source_file`.")
            elif resolve(link_name(sf[0])) is None:
                values["videos_without_file"] += 1
                add("videos_without_file", posix,
                    "`source_file` points at `%s`, which is not in the vault."
                    % link_name(sf[0]),
                    "Move the video into 10 Files/Videos, or fix the link.")

        # --- the queues ---------------------------------------------------------
        # The scratchpad is not one (3.0, Tom 2026-11-23): what was written there
        # is carried on with Objects when it matters, or simply stays.

        # --- unconsumed references ------------------------------------------------
        if (t == "source" or t == "note" and str(front.get("note_type", "")).strip() == "reference") \
                and not is_yaml_true(front.get("consumed", "")):
            # Unread unless `consumed: true`, a missing field included: the
            # same rule as the Reading queue's `note.consumed != true`.
            values["unconsumed_references"] += 1
            add("unconsumed_references", posix,
                "A source you have not read or watched yet.",
                "Read it and tick `consumed`, or let it wait; the Topic page "
                "lists it either way.")

        # --- duplicates ------------------------------------------------------------
        # Keyed on the entity folder, not the parent, so People/Family/Alex.md
        # and People/Alex.md are the same identity space.
        folder = entity_folder(rel)
        if folder is not None and not archived:
            keys = {norm(rel.stem)}
            for field in ("name", "title"):
                if front.get(field):
                    keys.add(norm(front[field]))
            for al in as_list(front.get("aliases", "")):
                keys.add(norm(al))
            for k in keys:
                identities.setdefault((folder, t, k), []).append(posix)

    # --- the inbox queue: markdown captures AND binaries still waiting ---------
    inbox = root / "00 Inbox"
    inbox_files = []
    if inbox.is_dir():
        for p in sorted(inbox.rglob("*")):
            rel = p.relative_to(root)
            if not p.is_file() or hidden(rel) or p.name in SKIP_NAMES \
                    or p.name == ".gitkeep" or "archive" in rel.parts:
                continue
            inbox_files.append(rel)
            front = notes.get(rel, {}).get("front", {})
            if truthy(front.get("processed", "")):
                continue
            if p.suffix == ".canvas" and canvas_holds_notes(p):
                # a canvas that lays out real notes is work in progress, not a
                # capture: its notes are filed in their own folders (R3-25)
                continue
            days = age_days(rel, root, front, today)
            capture_ages.append(days)
            values["unprocessed_captures"] += 1
            add("unprocessed_captures", rel.as_posix(),
                "Capture has sat in the inbox for %d day(s)." % days,
                "File it into the folder it belongs in (skill capture); the "
                "original is archived, never deleted.")

    values["unprocessed_capture_oldest_days"] = max(capture_ages or [0])

    # --- a habit log left in 07 Planner/Habits: its check-ins belong in the habit note (Tom, 2026-12-03) --------
    # Counted with the duplicates: one habit, two notes. migrate-to-3.py moves the rows and keeps the old note.
    for log, habit in habit_checkins.leftover_logs(root):
        values["duplicate_entities"] += 1
        rel = log.relative_to(root).as_posix()
        if habit is not None:
            add("duplicate_entities", rel,
                "Check-ins of `%s` kept in a separate log note; a habit's check-ins live in the habit note now."
                % habit.relative_to(root).as_posix(),
                "Move into the habit note: run migrate-to-3.py from the 3.0 download, which adds these rows to the "
                "habit's Check-ins table and keeps the old note in .icor-for-life/backups.")
        else:
            add("duplicate_entities", rel,
                "A habit log whose habit is not in 03 My Life/Habits; a habit's check-ins live in the habit note now.",
                "Move into the habit note: make or rename the habit in 03 My Life/Habits, then run migrate-to-3.py.")

    for (folder, _t, key), paths in sorted(identities.items()):
        uniq = sorted(set(paths))
        if len(uniq) > 1:
            values["duplicate_entities"] += 1
            add("duplicate_entities", uniq[0],
                "`%s` names the same thing as %s." % (key, ", ".join(uniq[1:])),
                "Decide which note stays, fold the other one's facts into it, "
                "and remove the one that goes.")

    # --- generic file names: brief.md, draft.md, 00-index.md say nothing outside their folder (Tom, 2026-12-03) --
    # The suggested name is the one descriptive-names.py would give, so the two never disagree.
    for old, new in descriptive_names.plan(root):
        values["generic_names"] += 1
        add("generic_names", old,
            "`%s` says nothing outside its folder." % Path(old).name,
            "Rename it `%s`: with Obsidian open, `python3 _System/Tools/descriptive-names.py apply` renames it "
            "and keeps every link." % Path(new).name)

    # --- orphans: nothing in the vault links here -------------------------------
    # Only things that are MEANT to be linked to: entities and Notes. A
    # journal entry nobody links to is a normal journal entry. `example`
    # notes are excluded: the scaffold ships them unlinked on purpose.
    # Anywhere under an entity folder, subfolders included; an archive/
    # subfolder is out, as it is for the duplicates and the counts. Reaching
    # into subfolders brought in notes nobody links to by design, the
    # `pdf-highlight` notes the PDF Annotation plugin writes to
    # Notes/Highlights/, so the type has to be one that is meant to be linked
    # (or none, which is its own finding).
    for rel in sorted(in_scan):
        if entity_folder(rel) is None or "archive" in rel.parts:
            continue
        front = notes[rel]["front"]
        if note_type(rel, front, known_types) not in ORPHAN_TYPES:
            continue
        if "example" in [norm(t) for t in as_list(front.get("tags", ""))]:
            continue
        if rel in linked_to or rel in links_out:
            continue
        values["orphans"] += 1
        add("orphans", rel.as_posix(),
            "This note links to nothing, and nothing links to it.",
            "Link it from the Project, Key Element or Topic it belongs to, "
            "or merge it into a note that exists.")

    # --- counts ------------------------------------------------------------------
    def count_folder(folder, typ=None):
        """How many notes of a kind a room holds. Recursive on purpose: a
        count that stopped at the top level would disagree with the metrics
        above, which walk the whole room, and a member who made one subfolder
        would be told the two numbers by two different rules."""
        d = root / folder
        if not d.is_dir():
            return 0
        n = 0
        for p in d.rglob("*.md"):
            rel = p.relative_to(root)
            if p.name in SKIP_NAMES or hidden(rel) or "archive" in rel.parts:
                continue
            if typ is not None:
                if note_type(rel, notes.get(rel, {}).get("front", {}),
                             known_types) != typ:
                    continue
            n += 1
        return n

    journal_dir = root / "02 Journal"
    counts = {
        "journal": sum(1 for p in journal_dir.rglob("*.md")
                       if p.name not in SKIP_NAMES) if journal_dir.is_dir() else 0,
        "notes": count_folder("04 Notes", "note"),
        "documents": count_folder("04 Notes", "document"),
        "people": count_folder(ENTITY_FOLDERS["person"]),
        "companies": count_folder(ENTITY_FOLDERS["company"]),
        "projects": count_folder(ENTITY_FOLDERS["project"]),
        "goals": count_folder(ENTITY_FOLDERS["goal"]),
        "habits": count_folder(ENTITY_FOLDERS["habit"]),
        "topics": count_folder(ENTITY_FOLDERS["topic"]),
        "key_elements": count_folder(ENTITY_FOLDERS["key-element"]),
        "scratchpads": count_folder("01 Daily Notes"),
        "inbox": len(inbox_files),
    }

    # --- severities -----------------------------------------------------------------
    def severity(mid, value):
        th = THRESHOLDS[mid]
        if value >= th["broken"]:
            return "broken"
        if value >= th["attention"]:
            return "attention"
        return "ok"

    metrics = []
    by_metric = {}
    for mid, label, unit in METRIC_ORDER:
        sev = severity(mid, values[mid])
        by_metric[mid] = sev
        metrics.append({"id": mid, "label": label, "value": values[mid],
                        "unit": unit, "severity": sev,
                        "threshold": THRESHOLDS[mid], "sop": SOP})
    # A finding carries its metric's severity (the worse of a paired queue),
    # and a finding under a metric that is still `ok` is dropped: it is true
    # but there is nothing to act on yet, and the report is a to-do list.
    kept = []
    for f in findings:
        sev = by_metric.get(f["metric"], "attention")
        pair = PAIRED.get(f["metric"])
        if pair and SEVERITY_RANK[by_metric[pair]] < SEVERITY_RANK[sev]:
            sev = by_metric[pair]
        if sev == "ok":
            continue
        f["severity"] = sev
        kept.append(f)
    findings = kept
    findings.sort(key=lambda f: (SEVERITY_RANK[f["severity"]], f["metric"], f["path"]))
    health = "ok"
    for m in metrics:
        if m["severity"] == "broken":
            health = "broken"
            break
        if m["severity"] == "attention":
            health = "attention"

    version = "unknown"
    vf = root / ".icor-for-life/VERSION"
    if vf.is_file():
        version = vf.read_text(encoding="utf-8").strip() or "unknown"

    return {
        "schema": SCHEMA,
        "generated": datetime.datetime.now(datetime.timezone.utc)
                     .strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scaffold_version": version,
        "health": health,
        "counts": counts,
        "metrics": metrics,
        "findings": findings[:MAX_FINDINGS],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    root = Path(a.root).resolve() if a.root else DEFAULT_ROOT
    if not root.is_dir():
        sys.exit("FAIL no such folder: %s" % root)
    if not (root / "03 My Life").is_dir():
        sys.exit("FAIL %s is not a scaffold root (no '03 My Life'); "
                 "give the vault root" % root)

    started = time.time()
    report = run(root)
    elapsed = time.time() - started

    if a.write:
        dest = root / ".icor-for-life/scripts/quality.json"
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        except OSError as exc:
            sys.exit("FAIL cannot write %s: %s" % (dest, exc))
        if not a.json:
            print("OK wrote %s" % dest.relative_to(root))

    if a.json:
        print(json.dumps(report, indent=2))
        return 0

    total = len(report["findings"])
    print("health: %s   (%s, %.1fs)"
          % (report["health"], report["scaffold_version"], elapsed))
    print("counts: " + ", ".join("%s %d" % (k, v)
                                 for k, v in report["counts"].items()))
    print()
    for m in report["metrics"]:
        print("%-8s %-34s %5d %s" % (m["severity"], m["label"], m["value"], m["unit"]))
    if total:
        print("\nfindings (%d shown, worst first):" % total)
        for f in report["findings"]:
            print("  [%s] %s" % (f["severity"], f["path"]))
            print("      %s" % f["message"])
            print("      -> %s" % f["action"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
