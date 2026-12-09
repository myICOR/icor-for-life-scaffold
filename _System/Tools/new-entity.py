#!/usr/bin/env python3
"""Create one entity note from its template, in its room, already linked.

Usage:
  new-entity.py <type> "<Title>" [--link "[[Target]]"]...
  new-entity.py journal "<Title>" --journal-type thought --original "..."
  new-entity.py <type> "<Title>" --from "[[2026-12-04]]"
  new-entity.py --list
  new-entity.py <type> "<Title>" --root <vault-root>

This is the script half of the by-hand walkthrough in
GL-1007 "Doing it by hand": right-click the room, New note, Templates:
Insert template, fill the properties, link it. The member may do every one
of those moves in Obsidian; this does the same moves with the same result,
so what the AI files and what the member files are the same note.

The frontmatter is NEVER written here. It comes from
_System/Templates/<type>.md, and the fields a type may carry come from
_System/schema.json. Adding a field means editing the schema and the
template, never this file.

Guards (GL-1005: a rule a machine can check is a check, not a sentence):
  - an unknown type is refused, with the list of known ones
  - a title that breaks GL-1004 is refused (empty, a character Obsidian
    cannot put in a filename, a leading or trailing dot or space)
  - an existing note is never overwritten
  - a --link whose target does not exist in the vault is refused: a
    wikilink to nothing is the dangling_links metric, created on purpose
  - a --link whose target type has no field on this type is refused,
    naming the fields that exist
  - `note` without at least one of projects / key_elements / topics is
    refused (GL-1007: a note that links to nothing failed the Capturing
    Beast and should not exist)
  - a --from whose note does not exist, or names more than one, is
    refused: `from` links to the note the object was made in (a line of
    a daily note), and is written for every type, the schema's `shared`
  - a journal entry's title is the person's line, word for word: it fills
    `title` and names the file by its slug, so it may hold a colon or a
    question mark that a file name cannot
  - `project` without a goal is refused (GL-1002: no project without a
    goal)
  - a --set names a field GL-1002 does not declare for this type, or a
    value outside a closed set GL-1002 states, is refused
  - a required field GL-1002 declares for this type that the template
    does not fill (note_type, doc_type, source_file) must be given with
    --set, or the note is not created: a note that fails
    validate-scaffold.py the moment it exists is not a created note
  - the room for every type is asserted against validate-scaffold.py's
    own required-folder list, so the two can never drift apart
"""
import argparse, ast, datetime, importlib.util, json, re, subprocess, sys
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

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = HERE.parents[1]
TEMPLATES = "_System/Templates"

# GL-1002's per-type table is parsed in one place, new-base.py, and read
# from there by every script that needs it. A second parser would be a
# second answer to "what does the guideline say".
_spec = importlib.util.spec_from_file_location("new_base", HERE / "new-base.py")
new_base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(new_base)

# Same loader shape for the shared byte-safe reader and writer. A missing
# noteio-icor.py is a half-upgraded Scripts/ folder and says so in one line.
if not (HERE / "noteio-icor.py").is_file():
    raise SystemExit("FAIL noteio-icor.py is missing from %s. Scripts/ is half "
                     "upgraded; restore noteio-icor.py beside this script and run "
                     "this again." % HERE)
_nio = importlib.util.spec_from_file_location("noteio", HERE / "noteio-icor.py")
noteio = importlib.util.module_from_spec(_nio)
_nio.loader.exec_module(noteio)

# The room each entity type is filed in. Every folder here is asserted
# against validate-scaffold.py's REQUIRED list at run time (rooms_check),
# so this map cannot name a folder the scaffold does not guarantee.
ROOMS = {
    "person":      "05 Contacts/People",
    "company":     "05 Contacts/Companies",
    "note":        "04 Notes",
    "document":    "04 Notes",
    "project":     "03 My Life/Projects",
    "goal":        "03 My Life/Goals",
    "habit":       "03 My Life/Habits",
    "topic":       "03 My Life/Topics",
    "key-element": "03 My Life/Key Elements",
    "source":      "06 Sources",
    "journal":     "02 Journal",   # delegated, see below
}

BUILT_IN = frozenset(ROOMS)

# Types whose schema `path` is "<Title>/<Title>.md": each note has a folder of its own, with its files beside it
# (an artifact and its page). Filled from the schema by add_schema_types.
NESTED = set()
# Types made in a work folder first (schema `made_in`, the artifact): <made_in>/<YYYY-MM-DD> <Title>/<Title>.md, and
# moved to their folder only when the person keeps them (file-artifact.py). {type: "08 Workbench"}
MADE_IN = {}

# Which frontmatter field carries a link to a target of a given type,
# per GL-1002. {new note's type: {target's type: field}}. A pair missing
# here is refused rather than guessed: putting a person in `topics` would
# pass YAML and fail meaning.
LINK_FIELDS = {
    "note":        {"project": "projects", "key-element": "key_elements",
                    "topic": "topics", "person": "people",
                    "company": "companies"},
    "document":    {"project": "projects", "key-element": "key_elements",
                    "topic": "topics", "person": "people",
                    "company": "companies"},
    "project":     {"goal": "goal", "key-element": "key_elements"},
    "goal":        {"key-element": "key_elements"},
    "key-element": {"person": "people", "goal": "goals"},
    "topic":       {"topic": "related_topics"},
    "person":      {"company": "companies"},
    "company":     {"person": "people"},
    "habit":       {"goal": "goals", "key-element": "key_elements"},
    "source":      {"project": "projects", "key-element": "key_elements",
                    "topic": "topics", "person": "people",
                    "company": "companies"},
}
# Fields that hold ONE wikilink rather than a list (GL-1002).
SINGLE_FIELDS = {"goal"}
# Fields whose wikilink is written FULL-PATH-QUALIFIED rather than as the bare
# note name. None today: the one there was, `planner_habit`, pointed at a
# second habit note in the Planner's folder, and a habit is one note now, its
# check-ins in its own Check-ins table (2026-11-29 and 2026-12-03).
QUALIFIED_FIELDS = set()
# The link rule per type: at least one link must land in one of these
# fields, or the note has no reason to exist (GL-1007, GL-1002).
LINK_RULE = {
    "note": ("projects", "key_elements", "topics"),
    "project": ("goal",),
}
# Characters Obsidian cannot carry in a note name, plus the shapes that
# break a wikilink. GL-1004: an entity note is its natural title.
BAD_TITLE_CHARS = set('[]#^|\\/:*?"<>')


def fail(msg):
    sys.exit("FAIL " + msg)


def add_schema_types(root):
    """Types someone added (the Objects plugin's New type, or by hand in _System/schema.json) join ROOMS and
    LINK_FIELDS from the schema: their folder, and a link field per target type. The built-in types above stay as
    they are; rooms_check holds them to the schema."""
    p = Path(root) / "_System/schema.json"
    if not p.is_file():
        p = HERE.parent / "schema.json"
    schema = json.loads(p.read_text(encoding="utf-8"))
    for t, spec in sorted(schema.get("types", {}).items()):
        # a type of the person's, or a type the AI makes that has a template and a folder per note (the artifact)
        nested = spec.get("path") == "<Title>/<Title>.md" and bool(spec.get("template"))
        if t in ROOMS or (spec.get("owner") != "you" and not nested) or not spec.get("folder") or t in ("scratchpad", "capture"):
            continue
        ROOMS[t] = spec["folder"]
        if nested:
            NESTED.add(t)
            if spec.get("made_in"):
                MADE_IN[t] = spec["made_in"]
        fields = {}
        for field, link in (spec.get("links") or {}).items():
            fields.setdefault(link.get("to"), field)
            if not link.get("many", True):
                SINGLE_FIELDS.add(field)
        LINK_FIELDS[t] = fields
    # a kind of another type (schema "extends": a restaurant is a kind of company) is linked wherever that type is:
    # a person's companies may hold a restaurant
    types = schema.get("types", {})
    def is_a(t, target):
        for _ in range(10):
            if t == target:
                return True
            t = (types.get(t) or {}).get("extends")
            if not t:
                return False
        return False
    for fields in LINK_FIELDS.values():
        for target, field in list(fields.items()):
            for kind in types:
                if kind != target and is_a(kind, target) and kind not in fields:
                    fields[kind] = field


def rooms_check(root):
    """Every room in ROOMS must be the folder _System/schema.json gives its type."""
    import json
    p = Path(root) / "_System/schema.json"
    if not p.is_file():
        p = HERE.parent / "schema.json"
    schema = json.loads(p.read_text(encoding="utf-8"))
    for t, folder in sorted(ROOMS.items()):
        want = (schema["types"].get(t) or {}).get("folder")
        if want != folder:
            fail("the folder for %r is %s here but %s in _System/schema.json; fix one of the two "
                 "before creating notes" % (t, folder, want))


def read_frontmatter(text):
    """{key: raw value string} for the top-level keys of a frontmatter
    block, plus the block's own text. Enough to read `type` and `aliases`;
    this is not a YAML parser and never needs to be."""
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}
    out = {}
    for line in text[4:end].splitlines():
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):(.*)$", line)
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


def link_target(raw):
    """The note name inside a --link value: `[[X]]`, `[[X|alias]]` or `X`."""
    s = raw.strip()
    m = re.fullmatch(r"\[\[(.+?)\]\]", s)
    if m:
        s = m.group(1)
    s = s.split("|", 1)[0].split("#", 1)[0].strip()
    return s


def find_note(root, name):
    """The one markdown file this link names, by filename stem or by an
    `aliases` entry, the way Obsidian resolves a wikilink. Returns the
    path, or None. More than one match is refused by the caller."""
    hits = []
    key = name.casefold()
    for p in root.rglob("*.md"):
        if any(part.startswith(".") for part in p.relative_to(root).parts):
            continue
        if p.stem.casefold() == key:
            hits.append(p)
            continue
        fm = read_frontmatter(p.read_text(encoding="utf-8", errors="ignore"))
        al = fm.get("aliases", "")
        if al.startswith("["):
            values = [v.strip().strip("'\"") for v in al.strip("[]").split(",")]
            if any(v.casefold() == key for v in values if v):
                hits.append(p)
    return hits


def slugify(title):
    s = re.sub(r"[^a-z0-9]+", "-", title.casefold()).strip("-")
    return s


def set_field(text, field, values):
    """Put wikilinks into one frontmatter field of the rendered template.
    The field must already be in the template: a template without it is
    drift between GL-1002 and Templates/, and is refused rather than
    patched around."""
    single = field in SINGLE_FIELDS
    if single:
        if len(values) > 1:
            fail("%s takes one link, got %d" % (field, len(values)))
        new = '%s: "[[%s]]"' % (field, values[0])
    else:
        new = "%s: [%s]" % (field, ", ".join('"[[%s]]"' % v for v in values))
    pat = re.compile(r"^%s:[ \t]*(\[\])?[ \t]*$" % re.escape(field), re.M)
    if not pat.search(text):
        fail("Templates/<type>.md has no empty %r field to fill; template and "
             "the schema have drifted apart" % field)
    return pat.sub(lambda _: new, text, count=1)


# --- filling a template line ------------------------------------------------
# A template line is `field:` followed by, optionally, a default the template
# ships, and, optionally, a trailing `# comment` that says which note_type the
# field belongs to. Until 2026-09-15 only the bare `field:` shape could be
# filled, so seven of note.md's own fields (source_url, consumed, idea_status,
# transcript, transcribed_by, ai_summary, audio_retained) were unreachable
# from --set and the script reported them as drift between GL-1002 and the
# template (community reports T15-B / T16-10).
TEMPLATE_LINE = re.compile(
    r"^(?P<field>[A-Za-z_][A-Za-z0-9_-]*):"
    r"(?P<value>[^\n#]*)"
    r"(?P<comment>#[^\n]*)?$", re.M)
# The defaults a template may ship that still mean "nobody has answered this":
# nothing, an empty list, and `false` on a boolean that only becomes true once
# the member does something.
UNANSWERED = {"", "[]", "false"}
# Which note_type each `# <type> only` comment in Templates/note.md belongs to.
# The comment in the template is the source: restating the map here would be a
# second answer to a question GL-1002 and the template already answer once.
ONLY_FOR = re.compile(r"#\s*(?P<types>[a-z][a-z ,/]*?)\s+only\b")


# A frontmatter value that is one wikilink goes in as a double-quoted string.
# Bare, `[[X]]` is a list holding a list, not a link, and Obsidian's Properties
# panel shows it as such. Only a WHOLE value that is a wikilink is quoted; every
# other value is written byte for byte. JSON is used because a JSON string is a
# valid YAML double-quoted scalar, escapes and all.
# set-property.py carries the same four lines and the fixture suite
# (test-note-scripts.py) asserts the two agree. It cannot live in
# noteio-icor.py: that file is a pinned byte-identical copy of myPKA's noteio.py.
WHOLE_WIKILINK = re.compile(r"^!?\[\[.*\]\]$")


def yaml_scalar(value):
    return json.dumps(value, ensure_ascii=False) if WHOLE_WIKILINK.match(value) else value


def template_line(text, field):
    """The whole template line for one field, or None."""
    for m in TEMPLATE_LINE.finditer(text):
        if m.group("field") == field:
            return m.group(0)
    return None


def fillable(line):
    """True while the template has not already answered this field itself."""
    m = TEMPLATE_LINE.fullmatch(line)
    return m is not None and m.group("value").strip() in UNANSWERED


def line_number(text, line):
    return text[:text.index(line)].count("\n") + 1


def render_set(field, line, value):
    """The replacement line. A field whose template default is a list is
    written as a list: `--set tags=pkm` used to land `tags: pkm`, a string
    where every reader expects a sequence (community report T15-B)."""
    m = TEMPLATE_LINE.fullmatch(line)
    if m.group("value").strip() == "[]":
        return '%s: ["%s"]' % (field, value)
    return "%s: %s" % (field, yaml_scalar(value))


def prune_by_note_type(text, note_type):
    """Drop the frontmatter lines a template marks `# <other type> only`.

    Templates/note.md carries the union of every note_type's fields, so a
    note copied straight from it arrives with four meeting keys, an idea key
    and two reference keys whatever it actually is. They are not invented
    fields, but they are noise in the Properties panel of every note in the
    vault (GL-1002: a field that cannot mean anything here does not belong
    here).
    """
    note_type = str(note_type).strip().strip("'\"")
    if not note_type or not text.startswith("---\n"):
        return text
    close = text.find("\n---\n", 3)
    if close == -1:
        return text
    front, rest = text[4:close], text[close:]
    out = []
    for line in front.split("\n"):
        m = TEMPLATE_LINE.fullmatch(line)
        only = ONLY_FOR.search(m.group("comment") or "") if m else None
        if only and m.group("value").strip() in UNANSWERED:
            types = {t for t in re.split(r"[ ,/]+", only.group("types")) if t}
            if note_type not in types:
                continue
        out.append(line)
    return "---\n" + "\n".join(out) + rest


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("type", nargs="?")
    ap.add_argument("title", nargs="?")
    ap.add_argument("--link", action="append", default=[],
                    help='a note to link, "[[Target]]" or Target; repeatable')
    ap.add_argument("--set", action="append", default=[], metavar="FIELD=VALUE",
                    dest="sets", help="fill a scalar field, e.g. --set note_type=outline")
    ap.add_argument("--from", dest="made_from", metavar="NOTE",
                    help='the note it was made in, "[[2026-12-04]]"; fills `from` (any type)')
    ap.add_argument("--in", dest="work_folder", metavar="FOLDER",
                    help="artifact only: an existing work folder in 08 Workbench to make it in (default: a new "
                         "'08 Workbench/<YYYY-MM-DD> <Title>/')")
    ap.add_argument("--page", choices=("html", "md"), default=None,
                    help="artifact only: html (default) for a page <Title>.html beside the note; md when the note "
                         "itself is the page, a Markdown dashboard")
    ap.add_argument("--list", action="store_true", help="show the types and their folders")
    ap.add_argument("--root", default=None)
    # journal only: new-entity.py hands these straight to new-journal-entry.py
    ap.add_argument("--journal-type", help="journal only: interaction|note|thought|milestone")
    ap.add_argument("--original", help="journal only: the user's exact words")
    ap.add_argument("--date", help="journal only: the entry's date (default today)")
    ap.add_argument("--format", help="journal only, where the schema gives the journal a `format` field")
    ap.add_argument("--expansion", help="journal only: what the AI adds, under ## AI Expansion")
    ap.add_argument("--no-expansion", action="store_true", help="journal only: leave ## AI Expansion out")
    a = ap.parse_args()
    root = Path(a.root).resolve() if a.root else DEFAULT_ROOT
    add_schema_types(root)

    if a.list:
        for t, folder in sorted(ROOMS.items()):
            print("%-12s -> %s" % (t, folder))
        return 0
    if not a.type or not a.title:
        fail("usage: new-entity.py <type> \"<Title>\" [--link \"[[X]]\"]... (or --list)")
    if a.type not in ROOMS:
        fail("unknown type %r; known types: %s" % (a.type, ", ".join(sorted(ROOMS))))

    rooms_check(root)

    title = a.title.strip()
    if not title:
        fail("empty title")
    # A journal entry is named by its slug, and its title is the person's line word for word (`title`), so a colon
    # or a question mark in it is theirs to keep. Every other type is named by its title.
    bad = sorted(set(title) & BAD_TITLE_CHARS) if a.type != "journal" else []
    if a.type == "journal" and "\n" in title:
        fail("a journal entry's title is one line")
    if bad:
        fail("title breaks the naming rule: %s cannot be in a note name (%r)"
             % (" ".join(repr(c) for c in bad), title))
    if title != a.title or (a.type != "journal" and (title.startswith(".") or title.endswith("."))):
        fail("title breaks the naming rule: no leading or trailing space or dot (%r)" % a.title)
    if a.type != "journal" and title.lower().endswith(".md"):
        fail("title breaks the naming rule: give the title, not the filename (%r)" % title)

    # --from: the note this object was made in, resolved like a --link before anything is written.
    made_from = None
    if a.made_from is not None:
        name = link_target(a.made_from)
        if not name:
            fail("empty --from")
        hits = find_note(root, name)
        if not hits:
            fail("--from note does not exist: [[%s]] (it names the note the object was made in)" % name)
        if len(hits) > 1:
            fail("--from [[%s]] matches %d notes: %s"
                 % (name, len(hits), ", ".join(str(h.relative_to(root)) for h in hits)))
        made_from = "[[%s]]" % hits[0].stem

    journal_only = {"--journal-type": a.journal_type, "--original": a.original,
                    "--date": a.date, "--format": a.format,
                    "--expansion": a.expansion, "--no-expansion": a.no_expansion}
    if a.type != "journal":
        used = [k for k, v in journal_only.items() if v]
        if used:
            fail("%s only apply to `journal`" % ", ".join(sorted(used)))
    else:
        # Journal entries have their own script: the date-nested path, the
        # slug rule and the sacred Original Text section live there and are
        # not reimplemented here (GL-1003).
        if a.link or a.sets:
            fail("--link and --set do not apply to a journal entry; its fields "
                 "come from new-journal-entry.py, and linked_people / "
                 "linked_topics / linked_projects are filled on the entry")
        if not a.journal_type or not a.original:
            fail("a journal entry needs --journal-type and --original "
                 "(they go straight to new-journal-entry.py)")
        slug = slugify(title)
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+){0,7}", slug):
            fail("title does not reduce to a valid slug: %r" % title)
        argv = [sys.executable, str(HERE / "new-journal-entry.py"),
                "--root", str(root),
                "--date", a.date or datetime.date.today().isoformat(),
                "--slug", slug, "--journal-type", a.journal_type,
                "--original", a.original, "--title", title]
        if made_from:
            argv += ["--from", made_from]
        if a.format:
            argv += ["--format", a.format]
        if a.expansion is not None:
            argv += ["--expansion", a.expansion]
        if a.no_expansion:
            argv += ["--no-expansion"]
        return subprocess.run(argv).returncode

    folder = root / ROOMS[a.type]
    if not folder.is_dir():
        if a.type in BUILT_IN:
            fail("folder missing: %s" % ROOMS[a.type])
        folder.mkdir(parents=True)   # an added type's folder appears with its first note
    # a type with its own folder per note (the artifact): <room>/<Title>/<Title>.md, its files go beside it
    home = folder / title if a.type in NESTED else folder
    dest = home / (title + ".md")
    if dest.exists() or (a.type in NESTED and home.exists()):
        fail("%s already exists; one thing, one note (open it instead)"
             % (home if a.type in NESTED else dest).relative_to(root))
    if (a.work_folder or a.page) and a.type not in MADE_IN:
        fail("--in and --page only apply to a type made in the Workbench (%s)" % (", ".join(sorted(MADE_IN)) or "none"))
    if a.type in MADE_IN:
        # made in the Workbench (2026-12-09): <made_in>/<YYYY-MM-DD> <Title>/<Title>.md, or in a work folder that is
        # already there; filed into `home` above only when the person keeps it (file-artifact.py)
        bench = root / MADE_IN[a.type]
        if a.work_folder:
            given = Path(a.work_folder)
            work = (given if given.is_absolute() else root / given).resolve()
            try:
                inside = work.relative_to(bench.resolve())
            except ValueError:
                inside = None
            if inside is None or not inside.parts or inside.parts[0] == "Done" or not work.is_dir():
                fail("--in must be a work folder that exists in %s/ (not Done), got %r" % (MADE_IN[a.type], a.work_folder))
            if any(p.startswith(".") for p in inside.parts):
                fail("--in %r is a hidden folder; the note and its page stay visible, only heavy files go in .work/"
                     % a.work_folder)
            home = bench / inside
        else:
            home = bench / ("%s %s" % (datetime.date.today().isoformat(), title))
            if home.exists():
                fail("%s already exists; make it there with --in \"%s\", or open it"
                     % (home.relative_to(root), home.relative_to(root).as_posix()))
        dest = home / (title + ".md")
        if dest.exists():
            fail("%s already exists; one thing, one note (open it instead)" % dest.relative_to(root))

    template = root / TEMPLATES / ("%s.md" % a.type)
    if not template.is_file():
        fail("no template for %r at %s/%s.md" % (a.type, TEMPLATES, a.type))

    # Resolve every link before writing anything: a half-written note with
    # one good link and one bad one is worse than no note.
    by_field = {}
    for raw in a.link:
        name = link_target(raw)
        if not name:
            fail("empty --link")
        hits = find_note(root, name)
        if not hits:
            fail("--link target does not exist: [[%s]] (create it first; a link "
                 "to nothing is a dangling link)" % name)
        if len(hits) > 1:
            fail("--link [[%s]] matches %d notes: %s"
                 % (name, len(hits),
                    ", ".join(str(h.relative_to(root)) for h in hits)))
        target = hits[0]
        tfm = read_frontmatter(target.read_text(encoding="utf-8", errors="ignore"))
        ttype = tfm.get("type", "").strip().strip("'\"")
        allowed = LINK_FIELDS.get(a.type, {})
        if ttype not in allowed:
            fail("a %s cannot link to a %s; %s links to: %s"
                 % (a.type, ttype or "note with no type", a.type,
                    ", ".join(sorted(allowed)) or "nothing"))
        field = allowed[ttype]
        # `.as_posix()`, not str(): a wikilink is forward-slashed on every
        # platform, and a Windows member would otherwise get backslashes
        # inside the brackets and a dangling link.
        by_field.setdefault(field, []).append(
            target.relative_to(root).with_suffix("").as_posix()
            if field in QUALIFIED_FIELDS else target.stem)

    rule = LINK_RULE.get(a.type)
    if rule and not any(f in by_field for f in rule):
        fail("a %s needs at least one --link landing in %s (a note "
             "that links to nothing should not exist)"
             % (a.type, " / ".join(rule)))

    # --set: scalar fields, checked against GL-1002 before anything is
    # written. A field the guideline does not declare for this type is the
    # invented_fields metric, created on purpose (the schema is the law, AGENTS.md).
    declared = new_base.gl002_fields(root).get(a.type, set())
    enums = new_base.gl002_enums(root).get(a.type, {})
    link_fields = set(LINK_FIELDS.get(a.type, {}).values())
    scalars = {}
    for pair in a.sets:
        if "=" not in pair:
            fail("--set takes FIELD=VALUE, got %r" % pair)
        field, value = pair.split("=", 1)
        field, value = field.strip(), value.strip()
        if field == "from":
            fail("`from` is the note the object was made in; use --from \"[[<note>]]\", not --set")
        if field not in declared:
            fail("%r is not a field in the schema for type %r; declared: %s"
                 % (field, a.type, ", ".join(sorted(declared))))
        if field in link_fields or field in SINGLE_FIELDS:
            # By name, not "did a --link happen to fill it": --set can reach a
            # `field: []` line since 2026-09-15, and `--set topics=Foo` would
            # otherwise write a bare name where every reader expects
            # "[[Foo]]", which is a dangling link the moment it is saved.
            fail("%r is a link field; use --link, not --set" % field)
        if field in enums and value not in enums[field]:
            fail("%s must be one of %s (the schema), got %r"
                 % (field, " | ".join(enums[field]), value))
        if not value:
            fail("--set %s= has no value" % field)
        scalars[field] = value

    today = datetime.date.today()
    # The template is read from bytes and then normalised to LF on purpose: a
    # note this script creates ships LF whatever the member's template picked
    # up from a sync (community report T15-A).
    text = noteio.read_note(template)[0]
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = (text.replace("{{title}}", title)
                .replace("{{date}}", today.isoformat())
                .replace("{{time}}", datetime.datetime.now().strftime("%H:%M")))
    for field, values in by_field.items():
        text = set_field(text, field, values)
    if a.type in MADE_IN and "entry" not in scalars:
        # the page beside the note, or the note itself for a Markdown dashboard
        scalars["entry"] = title + (".md" if a.page == "md" else ".html")
    for field, value in scalars.items():
        line = template_line(text, field)
        if line is None:
            fail("Templates/%s.md has no %r line to fill; template and schema "
                 "have drifted apart" % (a.type, field))
        if not fillable(line):
            fail("Templates/%s.md already fills %r on line %d and this script "
                 "does not overwrite a template's own answer:\n    %s"
                 % (a.type, field, line_number(text, line), line.strip()))
        text = text.replace(line, render_set(field, line, value), 1)

    text = prune_by_note_type(text, read_frontmatter(text).get("note_type", ""))

    # `from` is a shared field: no template carries it, so its line goes at the end of the properties.
    if made_from:
        end = text.find("\n---\n", 4) if text.startswith("---\n") else -1
        if end == -1:
            fail("Templates/%s.md has no properties to add `from` to" % a.type)
        if template_line(text, "from") is not None:
            fail("Templates/%s.md has a `from` line of its own; leave it out, --from writes it" % a.type)
        text = text[:end] + "\nfrom: %s" % json.dumps(made_from, ensure_ascii=False) + text[end:]

    # Every field GL-1002 marks required for this type must now carry a
    # value. Some arrive from the template (a project's status), some from
    # --link (its goal), the rest must come from --set.
    filled = read_frontmatter(text)
    empty = sorted(f for f in new_base.gl002_required(root).get(a.type, set())
                   if not filled.get(f, "").strip("[]\"' "))
    if empty:
        fail("%s is required for a %s and is still empty; pass %s"
             % (", ".join(empty), a.type,
                " ".join("--set %s=<value>" % f for f in empty)))

    # A habit's check-ins live in its note (2026-12-03). Where an old log of this habit is still in
    # 07 Planner/Habits (a folder not migrated yet), its rows come along, so the habit starts with its history.
    carried = []
    if a.type == "habit":
        hc = load_habit_checkins()
        for log in leftover_logs_for(hc, root, title):
            rows = hc.parse(hc.read_text(log) or "")
            text, n = hc.with_checkins(text, rows["rows"], rows["schema"])
            if n:
                carried.append((log.relative_to(root).as_posix(), n))

    home.mkdir(parents=True, exist_ok=True)
    noteio.write_note(dest, text)
    print("OK created %s" % dest.relative_to(root))
    if a.type in MADE_IN:
        entry = scalars.get("entry", "")
        if entry and entry != dest.name:
            print("OK next: write the page, %s" % (home / entry).relative_to(root).as_posix())
        else:
            print("OK next: write the dashboard in the note itself")
    for log, n in carried:
        print("OK carried %d check-in(s) from %s into its Check-ins; migrate-to-3.py moves the old note out" % (n, log))
    return 0


def load_habit_checkins():
    spec = importlib.util.spec_from_file_location("habit_checkins", HERE / "habit-checkins.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def leftover_logs_for(hc, root, title):
    """The old logs in 07 Planner/Habits that belong to a habit of this name: their `habit` link names it, or their
    name is it plus " log"."""
    out = []
    d = root / hc.LOGS_DIR
    if not d.is_dir():
        return out
    for log, _habit in hc.leftover_logs(root):
        linked = hc._front(hc.read_text(log) or "").get("habit", "")
        names = {log.stem[:-4].casefold() if log.stem.casefold().endswith(" log") else log.stem.casefold()}
        if linked:
            names = {hc._link(linked).casefold()}
        if title.casefold() in names:
            out.append(log)
    return out


if __name__ == "__main__":
    sys.exit(main())
