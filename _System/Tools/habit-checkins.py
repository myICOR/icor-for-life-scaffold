#!/usr/bin/env python3
"""A habit's check-ins: the Check-ins table at the end of its note in 03 My Life/Habits.

Usage:
  habit-checkins.py "<habit>" [--json] [--root R]     (read-only)

Since 3 December 2026 a habit's check-ins live in the habit note itself, a section at its end that ICOR Planner adds a
row to, newest first:

    ## Check-ins
    <!-- habit-log: schema=streak -->

    | Date | Y/N | Note |
    | --- | --- | --- |
    | 2026-11-30 | Y |  |

Before that, ICOR Planner kept them in a separate note, `07 Planner/Habits/<Name> log.md` (`type: habit-log`, a
`habit` link, the same marker and table under `## Log`). A folder not yet migrated may still have one: every reader
here takes its rows too, the habit note's own row winning a date both have. `migrate-to-3.py` moves such a log into
its habit note and keeps the old note in `.icor-for-life/backups/`.

This file is also the one reader the other tools load (life-snapshot.py, planner-week.py, check-quality.py,
new-entity.py, migrate-to-3.py), so the table is parsed one way everywhere. It reads; only `with_checkins` returns a
changed text, and the caller decides whether to write it.
"""
import argparse, datetime, json, re, sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = HERE.parents[1]

HEADING = "## Check-ins"
SENTINEL = "habit-log"
MARKER = re.compile(r"^\s*<!--\s*habit-log:\s*schema=([A-Za-z]+)\s*-->\s*$")
HEADERS = {"streak": "| Date | Y/N | Note |", "process": "| Date | Y/N | Trigger |"}
RULE = "| --- | --- | --- |"
# The marker set, both schemas (the Planner writes Y on check, _ on uncheck, N when a row already carries a note).
DONE, NOT_DONE, PENDING = {"Y", "✓", "G"}, {"N", "R", "–"}, {"_", "—", ""}
MARKS = DONE | NOT_DONE | PENDING
HABITS_DIR = "03 My Life/Habits"
LOGS_DIR = "07 Planner/Habits"
_PIPE = re.compile(r"(?<!\\)\|")
_ISO = re.compile(r"^\[?\[?(\d{4}-\d{2}-\d{2})(?:\|[^\]]*)?\]?\]?$")


def state(mark):
    """`done`, `not done`, `pending`, or None for a marker outside the set."""
    m = mark.strip()
    return "done" if m in DONE else "not done" if m in NOT_DONE else "pending" if m in PENDING else None


def iso(cell):
    """The ISO date a Date cell holds (`2026-11-30` or the day's link `[[2026-11-30]]`), or None."""
    m = _ISO.match(cell.strip())
    if not m:
        return None
    try:
        return datetime.date.fromisoformat(m.group(1)).isoformat()
    except ValueError:
        return None


def _eol(text):
    return "\r\n" if "\r\n" in text else "\n"


def _cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in _PIPE.split(s)]


def find(lines):
    """Where the check-ins are in a note's lines: (marker index or None, schema, first and last+1 table line, heading
    index or None). The table is the run of `|` lines after the marker, blank lines between them allowed."""
    heading = next((i for i, l in enumerate(lines) if l.strip() == HEADING), None)
    marker = next((i for i, l in enumerate(lines) if MARKER.match(l)), None)
    if marker is None:
        return None, None, None, None, heading
    schema = MARKER.match(lines[marker]).group(1).lower()
    i = marker + 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    start = i
    while i < len(lines) and lines[i].strip().startswith("|"):
        i += 1
    if i == start:
        return marker, schema, None, None, heading
    return marker, schema, start, i, heading


def parse(text):
    """{"schema", "rows": [{"date", "mark", "note", "line"}], "found"} from a note's text. Rows are in the table's
    order; the header, the rule and any line without a date are not rows. `line` is the row as written."""
    lines = text.replace("\r\n", "\n").split("\n")
    marker, schema, start, end, _h = find(lines)
    rows = []
    if start is not None:
        for line in lines[start:end]:
            c = _cells(line)
            d = iso(c[0]) if c else None
            if d is None:
                continue
            rows.append({"date": d, "mark": c[1] if len(c) > 1 else "",
                         "note": "; ".join(x for x in c[2:] if x), "line": line})
    return {"schema": schema, "rows": rows, "found": marker is not None}


def row_line(row):
    return "| %s | %s | %s |" % (row["date"], row["mark"], row["note"])


def merge(own, extra):
    """One row per date, newest first. A date in both keeps the habit note's own marker and both notes; a row of the
    note's that gains nothing keeps the line it had, byte for byte."""
    out = {}
    for r in own:
        out.setdefault(r["date"], dict(r))
    for r in extra:
        mine = out.get(r["date"])
        if mine is None:
            out[r["date"]] = {k: v for k, v in r.items() if k != "line"}
            continue
        if r["note"] and r["note"] not in mine["note"].split("; "):
            mine["note"] = "; ".join(x for x in (mine["note"], r["note"]) if x)
            mine.pop("line", None)
    return [out[d] for d in sorted(out, reverse=True)]


def section(rows, schema, eol="\n"):
    schema = schema if schema in HEADERS else "streak"
    lines = [HEADING, "<!-- %s: schema=%s -->" % (SENTINEL, schema), "", HEADERS[schema], RULE]
    lines += [r.get("line") or row_line(r) for r in rows]
    return eol.join(lines) + eol


def with_checkins(text, extra, schema=None):
    """The note's text with `extra` rows merged into its Check-ins, and how many rows were new or changed. Where the
    note has the section, only its table changes; where it has none, the section is added at the end, and every byte
    above it stays as it was."""
    eol = _eol(text)
    lines = text.split(eol)
    marker, have_schema, start, end, heading = find(lines)
    cur = parse(text)
    rows = merge(cur["rows"], extra)
    before = {r["date"]: r.get("line") for r in cur["rows"]}
    changed = sum(1 for r in rows if r["date"] not in before or "line" not in r)
    if marker is None and heading is not None:
        # a Check-ins heading with no marker under it: the marker and the table go right under the heading
        block = section(rows, have_schema or schema, eol).split(eol)[1:-1]
        lines[heading + 1:heading + 1] = block
        return eol.join(lines), changed
    if marker is None:
        tail = "" if text.endswith(eol) or not text else eol
        gap = "" if not text or (text + tail).endswith(eol + eol) else eol
        return text + tail + gap + section(rows, schema, eol), changed
    if not changed:
        return text, 0
    head = HEADERS.get(have_schema, HEADERS["streak"])
    table = [lines[start], lines[start + 1]] if start is not None and end - start >= 2 and iso(_cells(lines[start])[0]) is None \
        else [head, RULE]
    table += [r.get("line") or row_line(r) for r in rows]
    if start is None:
        lines[marker + 1:marker + 1] = [""] + table
    else:
        lines[start:end] = table
    return eol.join(lines), changed


def read_text(path):
    """A note's text with its line endings as they are, or None (a symlink is never followed)."""
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        return None
    try:
        return p.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _front(text):
    t = text.replace("\r\n", "\n")
    if not t.startswith("---\n"):
        return {}
    end = t.find("\n---", 4)
    out = {}
    for line in t[4:end if end > 0 else 4].split("\n"):
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


def _link(v):
    s = v.strip().strip("\"'")
    m = re.search(r"\[\[([^\]]+)\]\]", s)
    s = m.group(1) if m else s
    return s.split("|", 1)[0].split("#", 1)[0].strip().rsplit("/", 1)[-1]


def _key(s):
    return s.strip().casefold()


def habit_for_log(log_path, habits_dir):
    """The habit note an old log belongs to: the one its `habit` field links to, else the one its name is the log's
    name less " log". Matched by file name, `name` or an alias; None when no habit note answers."""
    habits_dir = Path(habits_dir)
    if not habits_dir.is_dir():
        return None
    text = read_text(log_path) or ""
    wants = []
    linked = _front(text).get("habit", "")
    if linked:
        wants.append(_link(linked))
    stem = Path(log_path).stem
    wants.append(stem[:-4] if stem.casefold().endswith(" log") else stem)
    notes = [p for p in sorted(habits_dir.glob("*.md")) if not p.is_symlink()]
    for want in (w for w in wants if w):
        for p in notes:
            if _key(p.stem) == _key(want):
                return p
        for p in notes:
            fm = _front(read_text(p) or "")
            names = [fm.get("name", "")] + [a.strip().strip("\"'") for a in fm.get("aliases", "").strip("[]").split(",")]
            if any(_key(n) == _key(want) for n in names if n.strip()):
                return p
    return None


def leftover_logs(root, logs_dir=LOGS_DIR, habits_dir=HABITS_DIR):
    """[(log path, habit path or None)] for every old `<Name> log.md` still in 07 Planner/Habits."""
    root = Path(root)
    d = root / logs_dir
    if not d.is_dir():
        return []
    out = []
    for p in sorted(d.glob("*.md")):
        if not p.is_file() or p.is_symlink():
            continue
        if p.name.casefold().endswith(" log.md") or _front(read_text(p) or "").get("type", "").strip("\"'") == "habit-log":
            out.append((p, habit_for_log(p, root / habits_dir)))
    return out


def read(root, habit_path, logs=None):
    """{"rows", "schema", "from_log"}: the habit note's check-ins, with the rows of an old log of it while one is
    left (the note's own row wins a date both have). `logs` is leftover_logs(root), passed in to read it once."""
    root, habit_path = Path(root), Path(habit_path)
    got = parse(read_text(habit_path) or "")
    rows, from_log = got["rows"], []
    for log, habit in (leftover_logs(root) if logs is None else logs):
        if habit is not None and habit.resolve() == habit_path.resolve():
            old = parse(read_text(log) or "")
            rows = merge(rows, old["rows"])
            from_log.append(log.relative_to(root).as_posix())
            got["schema"] = got["schema"] or old["schema"]
    return {"rows": [{k: r[k] for k in ("date", "mark", "note")} for r in rows], "schema": got["schema"],
            "from_log": from_log}


def find_habit(root, name):
    d = Path(root) / HABITS_DIR
    hit = habit_for_log(d / (name + " log.md"), d) if d.is_dir() else None
    return hit


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("habit")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--root", default=None)
    a = ap.parse_args()
    root = Path(a.root).resolve() if a.root else DEFAULT_ROOT
    habit = find_habit(root, a.habit)
    if habit is None:
        sys.exit("FAIL no habit %r in %s" % (a.habit, HABITS_DIR))
    got = read(root, habit)
    if a.json:
        print(json.dumps({"habit": habit.relative_to(root).as_posix(), **got}, indent=2, ensure_ascii=False))
        return 0
    print("OK %s: %d check-in(s)%s" % (habit.relative_to(root).as_posix(), len(got["rows"]),
                                       " (also from %s: move it into the habit note)" % ", ".join(got["from_log"])
                                       if got["from_log"] else ""))
    for r in got["rows"]:
        print("  %s  %s  %s" % (r["date"], r["mark"] or "_", r["note"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
