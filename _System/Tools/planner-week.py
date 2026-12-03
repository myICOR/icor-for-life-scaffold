#!/usr/bin/env python3
"""The week, the ICOR way: Weekly Goals and the Highlight of the Day.

Usage:
  planner-week.py show                       [--week YYYY-Www] [--date YYYY-MM-DD] [--root R]
  planner-week.py set-goal   "<task>"        [--force] [--date YYYY-MM-DD] [--root R]
  planner-week.py clear-goal "<task>"        [--date YYYY-MM-DD] [--root R]

`<task>` is a task note in `07 Planner/` (its path), or words from its title.
`--date` is the day the tool takes as today (default: today).

The method (ICOR Journey, lessons 29 "Weekly Goals and Highlight of the Day"
and 44 "What is PEA?"; Tom, 2026-12-03):
  - A Weekly Goal is a TASK, already linked to the project or habit it moves
    (and so to a Goal). It is marked `weekly_goal: true` on its task note.
  - Up to five a week, one per workday. They are the week's highest
    priorities; there is no other list of weekly priorities.
  - The Highlight of the Day is the Weekly Goal planned on today. There is no
    free-text highlight.
  - PEA (Plan, Execute, Align) replaces priority labels. A Weekly Goal does
    not repeat its Goal or Project: the task already links to them.

show (read-only, on the allow-list: it never writes and never creates a
note): the week's Weekly Goals (title, planned day, done, the project or habit
each links to, or "not linked"), the count against five, today's Highlight,
the week's habit check-ins, and, from before 3.0, a week note's old priority
and highlight lines, read as they were written (never written again).

set-goal / clear-goal: set or clear `weekly_goal` on ONE task note.
`07 Planner/` is ICOR Planner's folder, and the Planner owns every task note in
it. These two commands touch exactly one frontmatter line, `weekly_goal`, with
the value the Planner itself writes (`weekly_goal: true` or `weekly_goal:
false`), the way the Planner's own "Mark as Weekly Goal" does; every other
byte of the note stays as it was. They never plan a day, never rename a task,
never link it: the person does that on the Planner's board. When Obsidian is
open the Planner picks the change up at once.
  - set-goal refuses a sixth Weekly Goal in the week the task counts in (the
    week of its planned day; not planned yet, this week), unless --force.
  - set-goal warns when the task links to no project or habit (Align), when it
    is not planned on a day yet, and when its day already has a Weekly Goal.

The week counts the way ICOR Planner counts it (1.10.0, `weeklyGoalWeekOf`):
a Weekly Goal counts in the week of its planned day; open and not planned
yet, in this week; done and not planned, in the week it was done.

Exit 0 = the task is in the state the command asked for (including "it
already was"), or the week was shown. Exit 1 = refused, with the reason and
the next action. Nothing is written on a refusal.
"""
import argparse
import datetime
import importlib.util
import json
import os
import re
import sys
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

PLANNER_DIR = "07 Planner"
WEEKS_DIR = "07 Planner/Weeks"

# Up to five Weekly Goals a week, one per workday (ICOR Planner's
# WEEKLY_GOAL_LIMIT).
WEEKLY_GOAL_LIMIT = 5
GOAL_KEY = "weekly_goal"

# A Weekly Goal is aligned when the note its task links to is a project or a
# habit, or a type the schema says is a kind of one (`extends`).
ALIGNED_TYPES = ("project", "habit")

# The week note's two blocks from before 3.0 (ICOR Planner before 1.10.0).
# Read only, as legacy: nothing writes them any more.
PRIORITIES_SENTINEL = "<!-- weekly-priorities: schema=checklist -->"
HIGHLIGHTS_SENTINEL = "<!-- daily-highlights: schema=highlight -->"

# The marker set a habit's Check-ins table already uses (habit-checkins.py). One vocabulary, not two.
MARKERS = {"Y": "done", "N": "not done", "_": "pending"}

ISO_WEEK = re.compile(r"^\d{4}-W\d{2}$")
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CHECKBOX = re.compile(r"^(\s*-\s*\[)([ xX])(\]\s*)(.*\S)\s*$")
FRONT_KEY = re.compile(r"^([A-Za-z_][\w-]*):\s*(.*?)\s*$")
SKIP_DIRS = {".obsidian", ".git", ".trash", ".icor-for-life", ".agents", ".claude", "node_modules"}

# The secret shapes, IDENTICAL to the tuple in life-snapshot.py, which
# lifted it verbatim from `_SECRET_PATTERNS` in write-guard.py so no two
# of the three can disagree about what a secret is (Vex F1, 2026-09-15).
# test-life-snapshot.py asserts the three lists match; when the guard's
# list moves, all three move in the same change. Here they keep a
# secret-shaped line of an old week note out of what `show` prints.
SECRET_SHAPES = (
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("supabase_secret", re.compile(r"\bsb_secret_[A-Za-z0-9_-]{16,}")),
    ("resend_key", re.compile(r"\bre_[A-Za-z0-9]{4,32}_[A-Za-z0-9]{16,}")),
    ("resend_key_ctx", re.compile(
        r"(?i)(?:resend[a-z0-9_\-]*\s*[:=]\s*[\"']?|bearer\s+)(re_[A-Za-z0-9_]{16,})")),
    # `(?!ant-)` so an Anthropic key is not also reported as an OpenAI one:
    # the shapes overlap, and a hit naming the wrong vendor sends whoever
    # reads it to rotate the wrong credential.
    ("openai_key", re.compile(r"\bsk-(?!ant-)(?:proj-)?[A-Za-z0-9_-]{24,}")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{24,}")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{12,}")),
    ("stripe_key", re.compile(r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{20,}")),
    ("telegram_token", re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{33,}")),
    ("google_refresh", re.compile(r"\b1//[A-Za-z0-9_-]{25,}")),
    ("pg_dsn_password", re.compile(r"\bpostgres(?:ql)?://[^\s:/@]+:[^\s@'\"]{6,}@")),
    ("private_key_block", re.compile(
        r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("generic_secret_assignment", re.compile(
        r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*_"
        r"(?:KEY|SECRET|TOKEN|PASSWORD|PASSWD|PWD|DSN|CREDENTIALS|APIKEY)"
        r"\s*[=:]\s*[\"']?([A-Za-z0-9_\-./+]{16,})")),
    # This script's own two, kept: the guard does not carry either.
    ("aws_access_key_id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("bearer_header", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{24,}")),
)


# noteio-icor.py sits beside this script in the public Scaffold and is loaded
# by path, not by name, so the import needs nothing on sys.path. Where it
# does NOT (the private vault, whose Scripts/ folder predates it) the
# identical fallback below runs, the same shape life-snapshot.py uses for
# check-quality.py's readers. The fixture suite asserts the two agree.
def _load_noteio():
    path = HERE / "noteio-icor.py"
    if not path.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location("noteio", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for name in ("FM_CLOSE", "read_note", "write_note", "detect_eol"):
            if not hasattr(mod, name):
                return None
        return mod
    except Exception:
        return None


class _NoteIOFallback:
    """Byte-faithful read and write. Python's text mode is
    universal-newlines on the way in, so the ordinary read-edit-write
    shape silently rewrites the line endings of every note it touches.
    Nothing here translates anything."""
    FM_CLOSE = re.compile(r"\n---\r?\n")

    @staticmethod
    def detect_eol(data):
        crlf = data.count(b"\r\n")
        lf = data.count(b"\n") - crlf
        cr = data.count(b"\r") - crlf
        best = max((crlf, "\r\n"), (lf, "\n"), (cr, "\r"), key=lambda t: t[0])
        return best[1] if best[0] else "\n"

    @classmethod
    def read_note(cls, path):
        data = Path(path).read_bytes()
        return data.decode("utf-8"), cls.detect_eol(data)

    @staticmethod
    def write_note(path, text):
        Path(path).write_bytes(text.encode("utf-8"))


noteio = _load_noteio() or _NoteIOFallback


def habit_week(root, monday):
    """[(habit name, [marker or · for each day Monday to Sunday])] for the active habits, read from the Check-ins
    table at the end of each habit note (and an old 07 Planner/Habits log while one is left). Read-only; [] where
    habit-checkins.py is not beside this script."""
    path = HERE / "habit-checkins.py"
    if not path.is_file():
        return []
    spec = importlib.util.spec_from_file_location("habit_checkins", path)
    hc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hc)
    d = root / hc.HABITS_DIR
    if not d.is_dir():
        return []
    logs = hc.leftover_logs(root)
    days = [(monday + datetime.timedelta(days=i)).isoformat() for i in range(7)]
    out = []
    for p in sorted(d.glob("*.md")):
        front = hc._front(hc.read_text(p) or "")
        if front.get("type", "").strip("\"'") != "habit" or front.get("status", "").strip("\"'") not in ("", "active"):
            continue
        marks = {r["date"]: r["mark"] or "_" for r in hc.read(root, p, logs)["rows"]}
        out.append((front.get("name", "").strip("\"'") or p.stem, [marks.get(day, "·") for day in days]))
    return out


def show_habits(root, monday):
    rows = habit_week(root, monday)
    if rows:
        print("  habits, Monday to Sunday:")
        for name, marks in rows:
            print("    %s  %s" % (" ".join(marks), name))



# --- weeks and dates --------------------------------------------------------

def week_of(d):
    """The ISO week a date falls in, as `YYYY-Www`. ISO, not calendar:
    the 1st of January can belong to last year's week 52 and the week has
    to say so honestly."""
    y, w, _ = d.isocalendar()
    return "%04d-W%02d" % (y, w)


def week_bounds(week):
    y, w = int(week[:4]), int(week[6:])
    monday = datetime.date.fromisocalendar(y, w, 1)
    return monday, monday + datetime.timedelta(days=6)


def iso_day(value):
    """The day a frontmatter value names (`2026-12-03`, `2026-12-03T09:00:00Z`), or None."""
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", str(value or "").strip().strip("\"'"))
    if not m:
        return None
    try:
        return datetime.date.fromisoformat(m.group(1))
    except ValueError:
        return None


def day_label(d):
    return "%s %s" % (d.strftime("%a"), d.isoformat()) if d else "not planned on a day yet"


def scrub(value):
    """A line from a note, or a stand-in when it is secret-shaped: what `show`
    prints reaches a model's context."""
    for name, rx in SECRET_SHAPES:
        if rx.search(value):
            return "(a secret-shaped line, not shown: %s)" % name
    return value


# --- notes ------------------------------------------------------------------

def unquote(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    return v.strip()


def front_span(text):
    """(start, end) of the frontmatter lines, between the fences, in `text`
    as read (any line ending), or None when the note has none."""
    if not text.startswith("---"):
        return None
    first = text.find("\n")
    if first == -1 or text[:first].rstrip("\r") != "---":
        return None
    m = noteio.FM_CLOSE.search(text, first)
    if m is None:
        return None
    return first + 1, m.start() + 1


def parse_front(text):
    """{key: value} for the flat keys of a note's frontmatter, values unquoted.
    A key written twice keeps its first value, the one YAML readers warn about."""
    span = front_span(text)
    out = {}
    if span is None:
        return out
    for line in text[span[0]:span[1]].splitlines():
        m = FRONT_KEY.match(line)
        if m and m.group(1) not in out:
            out[m.group(1)] = unquote(m.group(2))
    return out


def read_text(path):
    """A note's text with its line endings as they are, or None (a symlink is never followed)."""
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        return None
    try:
        return noteio.read_note(p)[0]
    except (OSError, UnicodeDecodeError):
        return None


def walk_md(root, rel_dir):
    base = Path(root) / rel_dir
    if not base.is_dir() or base.is_symlink():
        return
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")
                             and not os.path.islink(os.path.join(dirpath, d)))
        for f in sorted(filenames):
            if f.endswith(".md"):
                p = Path(dirpath) / f
                if not p.is_symlink():
                    yield p


def title_of(front, stem):
    """The task's title: `title`, else the file name without the Planner's
    ` (<source>-<id>)` ending."""
    t = front.get("title", "").strip()
    if t and t != "null":
        return t
    return re.sub(r"\s*\((?:[a-z]+)-[^()]+\)(?:-\d+)?$", "", stem).strip() or stem


def truthy(v):
    return str(v).strip().lower() == "true"


def task_of(root, path, text=None):
    """One task note as the Planner reads it, or None when the note is not a
    task (`type: planner-item` with a source and an external_id)."""
    text = read_text(path) if text is None else text
    if text is None:
        return None
    fm = parse_front(text)
    if fm.get("type") != "planner-item" or not fm.get("source") or fm.get("external_id", "") in ("", "null"):
        return None
    return {
        "path": Path(path).relative_to(root).as_posix(),
        "title": title_of(fm, Path(path).stem),
        "weekly_goal": truthy(fm.get(GOAL_KEY, "")),
        "has_key": GOAL_KEY in fm,
        "done": fm.get("status") == "done" or truthy(fm.get("done_local", "")),
        "planned_day": iso_day(fm.get("planned_day")),
        "half": 1 if fm.get("planned_half") == "pm" else 0,
        "order": int(fm["planned_order"]) if re.match(r"^-?\d+$", fm.get("planned_order", "")) else 0,
        "done_at": iso_day(fm.get("done_at")),
        "linked_note": "" if fm.get("linked_note", "") in ("", "null") else fm.get("linked_note", ""),
    }


def all_tasks(root):
    out = []
    for p in walk_md(root, PLANNER_DIR):
        t = task_of(root, p)
        if t:
            out.append(t)
    return out


# --- the Weekly Goals, counted the way ICOR Planner counts them -------------

def goal_week(task, today):
    """The ISO week a Weekly Goal counts in, or None (it is no Weekly Goal,
    or done with no day and no date)."""
    if not task["weekly_goal"]:
        return None
    if task["planned_day"]:
        return week_of(task["planned_day"])
    if not task["done"]:
        return week_of(today)
    return week_of(task["done_at"]) if task["done_at"] else None


def board_order(t):
    """The day, the morning before the afternoon, the order on the board; not planned yet last."""
    return (t["planned_day"] or datetime.date.max, t["half"], t["order"], t["title"].lower())


def goals_in(tasks, week, today):
    return sorted((t for t in tasks if goal_week(t, today) == week), key=board_order)


def highlight_on(goals, day):
    """The Highlight of the Day: the Weekly Goal planned on `day`, the first on the board, or None."""
    on = [g for g in goals if g["planned_day"] == day]
    return on[0] if on else None


# --- what a task links to -----------------------------------------------------

def link_target(raw):
    s = str(raw or "").strip().strip("\"'")
    m = re.match(r"^\[\[([^\]]+)\]\]$", s)
    inner = (m.group(1) if m else s).split("|")[0].split("#")[0]
    t = re.sub(r"\.md$", "", inner.strip().replace("\\", "/").strip("/"), flags=re.I)
    return t or None


class Linker:
    """Resolves a task's `linked_note` the way Obsidian does (a path, else a
    file name, a note in 03 My Life first) and says whether it is a project
    or a habit, or a type the schema makes a kind of one."""

    def __init__(self, root):
        self.root = Path(root)
        self._stems = None
        self.extends = {}
        try:
            schema = json.loads((self.root / "_System/schema.json").read_text(encoding="utf-8"))
            for name, t in (schema.get("types") or {}).items():
                if isinstance(t, dict) and t.get("extends"):
                    self.extends[name] = t["extends"]
        except (OSError, ValueError):
            pass

    def stems(self):
        if self._stems is None:
            self._stems = {}
            for dirpath, dirnames, filenames in os.walk(self.root):
                dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")
                                     and not os.path.islink(os.path.join(dirpath, d)))
                for f in sorted(filenames):
                    if f.endswith(".md"):
                        p = Path(dirpath) / f
                        self._stems.setdefault(p.stem.casefold(), []).append(p)
        return self._stems

    def find(self, target):
        if "/" in target:
            p = self.root / (target + ".md")
            if p.is_file() and not p.is_symlink():
                return p
            target = target.rsplit("/", 1)[-1]
        hits = [p for p in self.stems().get(target.casefold(), []) if not p.is_symlink()]
        hits.sort(key=lambda p: (not p.relative_to(self.root).as_posix().startswith("03 My Life/"),
                                 p.relative_to(self.root).as_posix()))
        return hits[0] if hits else None

    def aligned_type(self, typ):
        seen = 0
        while typ and seen < 10:
            if typ in ALIGNED_TYPES:
                return True
            typ, seen = self.extends.get(typ), seen + 1
        return False

    def link(self, raw):
        """{"name", "path", "type", "aligned"} for a task's link, or None when it has none."""
        target = link_target(raw)
        if not target:
            return None
        p = self.find(target)
        if p is None:
            return {"name": target.rsplit("/", 1)[-1], "path": None, "type": None, "aligned": False}
        fm = parse_front(read_text(p) or "")
        typ = fm.get("type") or None
        name = fm.get("name") or fm.get("title") or p.stem
        return {"name": name, "path": p.relative_to(self.root).as_posix(), "type": typ,
                "aligned": self.aligned_type(typ)}


def week_report(root, week, today):
    """The week's Weekly Goals and today's Highlight, for `show` and for
    life-snapshot.py (one reader, not two)."""
    root = Path(root)
    linker = Linker(root)
    goals = []
    for t in goals_in(all_tasks(root), week, today):
        g = dict(t)
        g["link"] = linker.link(t["linked_note"])
        g["aligned"] = bool(g["link"] and g["link"]["aligned"])
        goals.append(g)
    monday, sunday = week_bounds(week)
    hl = highlight_on(goals, today) if monday <= today <= sunday else None
    return {"week": week, "goals": goals, "limit": WEEKLY_GOAL_LIMIT, "highlight": hl,
            "legacy": legacy_of(root, week)}


# --- the week note from before 3.0: read only -------------------------------

def note_path(root, week):
    return Path(root) / WEEKS_DIR / ("%s.md" % week)


def lines_of(text):
    return text.splitlines(keepends=True)


def bare(line):
    return line.rstrip("\r\n")


def sentinel_at(lines, sentinel):
    for i, line in enumerate(lines):
        if bare(line).strip() == sentinel:
            return i
    return -1


def block_end(lines, start):
    """Where the block that begins after `start` stops: the next heading,
    or the end of the file. A blank line does NOT end it."""
    i = start + 1
    while i < len(lines) and not bare(lines[i]).startswith("#"):
        i += 1
    return i


def read_priorities(lines):
    s = sentinel_at(lines, PRIORITIES_SENTINEL)
    if s == -1:
        return []
    out = []
    for i in range(s + 1, block_end(lines, s)):
        m = CHECKBOX.match(bare(lines[i]))
        if m:
            out.append((i, m.group(4).strip(), m.group(2).lower() == "x"))
    return out


def highlight_rows(lines):
    s = sentinel_at(lines, HIGHLIGHTS_SENTINEL)
    if s == -1:
        return -1, []
    rows = []
    for i in range(s + 1, block_end(lines, s)):
        b = bare(lines[i]).strip()
        if not b.startswith("|"):
            continue
        cells = [c.strip() for c in b.strip("|").split("|")]
        if not cells or not ISO_DATE.match(cells[0]):
            continue                       # the header row and the rule
        rows.append((i, cells))
    return s, rows


def legacy_of(root, week):
    """A week note's priorities and daily highlights from before 3.0, as
    written, or None when the week has no note. Never written again."""
    p = note_path(root, week)
    text = read_text(p)
    if text is None:
        return None
    lines = lines_of(text)
    _s, rows = highlight_rows(lines)
    return {
        "path": p.relative_to(root).as_posix(),
        "priorities": [{"text": t, "done": d} for _i, t, d in read_priorities(lines)],
        "highlights": [{"date": c[0], "text": c[1] if len(c) > 1 else "",
                        "marker": (c[2] if len(c) > 2 and c[2] else "_")} for _i, c in rows],
    }


# --- show -------------------------------------------------------------------

def link_words(g):
    ln = g["link"]
    if ln is None:
        return "not linked"
    if ln["path"] is None:
        return "not linked (%s is not in the folder)" % ln["name"]
    if not ln["aligned"]:
        return "not linked (%s is not a project or habit)" % ln["name"]
    return "%s (%s)" % (ln["name"], ln["type"])


def show(root, week, today):
    """Read-only. It is on the vault's allow-list (.claude/settings.json) and
    AGENTS.md and the weekly-review skill call it read-only: it opens notes
    for reading and nothing else."""
    monday, sunday = week_bounds(week)
    rep = week_report(root, week, today)
    goals = rep["goals"]
    print("%s (%s to %s)" % (week, monday, sunday))
    print("  Weekly Goals: %d of %d%s" % (len(goals), WEEKLY_GOAL_LIMIT,
                                         ", more than one per workday" if len(goals) > WEEKLY_GOAL_LIMIT else ""))
    if not goals:
        print("    none yet: mark up to five tasks as Weekly Goals (set-goal, or the star in ICOR Planner)")
    for g in goals:
        print("    [%s] %s  %s  -> %s" % ("x" if g["done"] else " ", day_label(g["planned_day"]),
                                          scrub(g["title"]), link_words(g)))
    if monday <= today <= sunday:
        h = rep["highlight"]
        if h:
            print("  Highlight of the Day (%s): %s%s" % (today.isoformat(), scrub(h["title"]), " (done)" if h["done"] else ""))
        else:
            print("  Highlight of the Day (%s): none, no Weekly Goal is planned on today" % today.isoformat())
    lg = rep["legacy"]
    if lg and (lg["priorities"] or lg["highlights"]):
        print("  from before 3.0 (%s, read only):" % lg["path"])
        for it in lg["priorities"]:
            print("    priority [%s] %s" % ("x" if it["done"] else " ", scrub(it["text"])))
        for row in lg["highlights"]:
            print("    highlight %s  %s  %s" % (row["date"], scrub(row["text"]), row["marker"]))
    show_habits(Path(root), monday)
    return 0


# --- set-goal and clear-goal: one frontmatter line on one task note --------

def find_task(root, ref):
    """The task note `ref` names: a path to a note in 07 Planner/, or words
    from one task's title (the exact title first, else the only title that
    holds them). Exits with FAIL when it is no task or more than one."""
    root = Path(root)
    planner = (root / PLANNER_DIR).resolve()
    cand = Path(ref)
    cand = cand if cand.is_absolute() else root / ref
    if ref.endswith(".md") or cand.is_file():
        if cand.is_symlink():
            sys.exit("FAIL %s is a symlink; nothing was written" % ref)
        try:
            cand.resolve().relative_to(planner)
        except ValueError:
            sys.exit("FAIL %s is not in %s/. A Weekly Goal is a task, and the tasks are ICOR Planner's notes there."
                     % (ref, PLANNER_DIR))
        if not cand.is_file():
            sys.exit("FAIL no note at %s" % ref)
        t = task_of(root, cand)
        if t is None:
            sys.exit("FAIL %s is not a task (`type: planner-item` with a source); nothing was written" % ref)
        return cand, t
    tasks = all_tasks(root)
    want = ref.strip().casefold()
    hits = [t for t in tasks if t["title"].casefold() == want]
    if not hits:
        hits = [t for t in tasks if want and want in t["title"].casefold()]
    if len(hits) > 1:
        open_hits = [t for t in hits if not t["done"]]
        hits = open_hits if len(open_hits) == 1 else hits
    if not hits:
        sys.exit("FAIL no task in %s/ matches %r. Give the task note's path, or make the task first: "
                 "in-obsidian.py add-task \"<task>\" --link \"<project or habit>\"" % (PLANNER_DIR, ref))
    if len(hits) > 1:
        sys.exit("FAIL %r matches %d tasks; give the task note's path:\n%s"
                 % (ref, len(hits), "\n".join("  %s" % t["path"] for t in hits[:10])))
    return root / hits[0]["path"], hits[0]


def write_goal_key(path, on):
    """Set `weekly_goal` to true or false on one note, in place. Only that one
    line changes (or one line is added at the end of the frontmatter, where
    the key was missing); the line ending is the note's own."""
    text, eol = noteio.read_note(path)
    span = front_span(text)
    if span is None:
        sys.exit("FAIL %s has no frontmatter; nothing was written" % path)
    value = "%s: %s" % (GOAL_KEY, "true" if on else "false")
    start, end = span
    lines = lines_of(text[start:end])
    for i, line in enumerate(lines):
        m = FRONT_KEY.match(bare(line))
        if m and m.group(1) == GOAL_KEY:
            lines[i] = value + line[len(bare(line)):]
            break
    else:
        lines.append(value + eol)
    noteio.write_note(path, text[:start] + "".join(lines) + text[end:])


def set_goal(root, ref, today, force=False):
    path, task = find_task(root, ref)
    tasks = all_tasks(root)
    week = week_of(task["planned_day"]) if task["planned_day"] else week_of(today)
    others = [t for t in goals_in(tasks, week, today) if t["path"] != task["path"]]
    if task["weekly_goal"]:
        print("OK already a Weekly Goal in %s: %s" % (week, task["title"]))
    else:
        if len(others) >= WEEKLY_GOAL_LIMIT and not force:
            sys.exit("FAIL %s has %d Weekly Goals already, one per workday:\n%s\n"
                     "Make one of them no longer a Weekly Goal first (clear-goal), or pass --force; nothing was written."
                     % (week, len(others), "\n".join("  %s" % t["title"] for t in others)))
        write_goal_key(path, True)
        print("OK a Weekly Goal in %s (%d of %d): %s"
              % (week, len(others) + 1, WEEKLY_GOAL_LIMIT, task["title"]))
        if len(others) >= WEEKLY_GOAL_LIMIT:
            print("WARN %s now has %d Weekly Goals, more than one per workday (--force)" % (week, len(others) + 1))
    link = Linker(root).link(task["linked_note"])
    if link is None:
        print("WARN it links to no project or habit: link it to the one it moves (its menu in ICOR Planner), "
              "so it serves a Goal (Align)")
    elif not link["aligned"]:
        print("WARN it links to %s, which is not a project or habit: link it to the one it moves (Align)"
              % link["name"])
    if not task["planned_day"]:
        print("WARN it is not planned on a day yet: give it its workday on the Planner's board")
    else:
        same = [t for t in others if t["planned_day"] == task["planned_day"]]
        if same:
            print("WARN %s already has the Weekly Goal \"%s\": one per workday" % (day_label(task["planned_day"]), same[0]["title"]))
    return 0


def clear_goal(root, ref):
    path, task = find_task(root, ref)
    if not task["weekly_goal"]:
        print("OK already not a Weekly Goal: %s" % task["title"])
        return 0
    write_goal_key(path, False)
    print("OK no longer a Weekly Goal: %s" % task["title"])
    return 0


GONE = {
    "ensure": "the week note is not written any more",
    "add-priority": "a weekly priority is a Weekly Goal now: set-goal \"<task>\"",
    "done-priority": "tick the Weekly Goal's task in ICOR Planner",
    "set-highlight": "the Highlight of the Day is the Weekly Goal planned on today: set-goal \"<task>\", then plan it on today in ICOR Planner",
    "mark-highlight": "tick the Highlight's task in ICOR Planner",
}


def main():
    ap = argparse.ArgumentParser(
        description="The week's Weekly Goals and the Highlight of the Day. show reads; set-goal and clear-goal "
                    "change only the `weekly_goal` line of one task note in 07 Planner/, ICOR Planner's folder, "
                    "the way the Planner writes it, and nothing else.")
    ap.add_argument("command", choices=["show", "set-goal", "clear-goal"] + sorted(GONE))
    ap.add_argument("task", nargs="?", help="a task note in 07 Planner/ (its path), or words from its title")
    ap.add_argument("--week", default=None, help="show this ISO week (YYYY-Www) instead of today's")
    ap.add_argument("--date", default=None, help="the day taken as today (YYYY-MM-DD)")
    ap.add_argument("--force", action="store_true", help="set-goal: allow more than five in a week")
    ap.add_argument("--root", default=None)
    a = ap.parse_args()

    if a.command in GONE:
        sys.exit("FAIL `%s` is gone since 3.0: Weekly Goals replace weekly priorities and the free-text highlight; "
                 "%s. Nothing was written." % (a.command, GONE[a.command]))

    root = Path(a.root).resolve() if a.root else DEFAULT_ROOT
    if not (root / "03 My Life").is_dir():
        sys.exit("FAIL %s is not an ICOR for Life folder (no `03 My Life`)" % root)

    if a.date and not ISO_DATE.match(a.date):
        sys.exit("FAIL --date must be YYYY-MM-DD; got %r" % a.date)
    today = datetime.date.fromisoformat(a.date) if a.date else datetime.date.today()
    week = a.week or week_of(today)
    if not ISO_WEEK.match(week):
        sys.exit("FAIL --week must be YYYY-Www; got %r" % a.week)

    if a.command == "show":
        return show(root, week, today)
    if not a.task or not a.task.strip():
        sys.exit("FAIL %s needs the task: a task note's path, or words from its title" % a.command)
    if a.command == "set-goal":
        return set_goal(root, a.task, today, force=a.force)
    return clear_goal(root, a.task)


if __name__ == "__main__":
    sys.exit(main())
