#!/usr/bin/env python3
"""Create a journal entry skeleton in the right place with the right name.

Usage:
  new-journal-entry.py --date 2026-08-27 --slug morning-run-in-the-rain \
      --journal-type thought --original "the user's exact words"
  ... --title "Morning run in the rain" --from "[[2026-08-27]]"
  ... --expansion "what the AI adds"     (fills ## AI Expansion)
  ... --no-expansion                     (no ## AI Expansion at all)

`--title` fills the entry's `title` (the line it was made from, word for
word); `--from` fills `from`, the link to the note it was made in.

THE AI EXPANSION IS A STANDING RULE (Tom, 2026-12-05). An entry an AI writes
always gets `## AI Expansion` after `## Original Text`: what the AI adds,
marked as its own, so the person's words stay apart from it. `--expansion`
fills it; without it the heading waits empty for the model. The person can
say they want none: a line in `09 AI/Decisions.md` (or `09 AI/Memory.md`)
like "No AI Expansion in journal entries". This script reads that itself,
warns, and leaves the section out; the newest line that names AI Expansion
wins, so a later "AI Expansion in journal entries again" turns it back on.
`--no-expansion` leaves it out for this one entry.

Deterministic parts owned here: path (YYYY/MM/), filename, frontmatter
skeleton per GL-1002, the Original Text section written verbatim.
Judgement parts NOT here: choosing the journal_type (GL-1003 teaches the
four), the expansion and the connections; the model adds those to the
created file afterwards.
"""
import argparse, datetime, importlib.util, json, re, sys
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
TYPES = {"interaction", "note", "thought", "milestone"}

ap = argparse.ArgumentParser()
ap.add_argument("--date", required=True)
ap.add_argument("--slug", required=True)
ap.add_argument("--journal-type", required=True)
ap.add_argument("--format", help="how the entry arrived, only where this folder's schema gives the journal a `format` field (it ships without one since 3.0)")
ap.add_argument("--original", required=True)
ap.add_argument("--title", help="the entry's title, word for word (the line it was made from); fills `title`")
ap.add_argument("--from", dest="made_from", help='the note it was made in, as a wikilink ("[[2026-08-27]]"); fills `from`')
ap.add_argument("--expansion", help="what the AI adds: fills ## AI Expansion (left out when the person said they want none)")
ap.add_argument("--no-expansion", action="store_true", help="leave ## AI Expansion out of this entry")
ap.add_argument("--root", help="operate on another scaffold root (new-entity.py and the red tests pass it)")
ap.add_argument("--mtime-from", help="source file whose modification time this entry must carry (imports: ALWAYS pass it; recency surfaces read filesystem mtime)")
a = ap.parse_args()
ROOT = Path(a.root).resolve() if a.root else DEFAULT_ROOT

try:
    d = datetime.date.fromisoformat(a.date)
except ValueError:
    sys.exit(f"FAIL not an ISO date: {a.date}")
if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+){0,7}", a.slug):
    sys.exit(f"FAIL slug must be lowercase-hyphenated: {a.slug}")
if a.journal_type not in TYPES:
    sys.exit(f"FAIL journal-type must be one of {sorted(TYPES)}; never invent a fifth")
if a.format is not None:
    # `format` left the journal in 3.0 (Tom, 2026-12-06: a meeting has its own object, a note is its own object); a
    # person who adds it back to their schema gets it written again, with the values their schema gives
    try:
        _j = json.loads((ROOT / "_System" / "schema.json").read_text(encoding="utf-8"))["types"]["journal"]
    except (OSError, ValueError, KeyError):
        _j = {}
    if "format" not in _j.get("fields", []):
        sys.exit("FAIL this folder's schema gives the journal no `format` field; leave --format out "
                 "(or add the field to _System/schema.json first, when the person asks)")
    _formats = _j.get("values", {}).get("format")
    if _formats and a.format not in _formats:
        sys.exit(f"FAIL format must be one of {sorted(_formats)}")
if not a.original.strip():
    sys.exit("FAIL empty --original; the user's words are required")
if a.title is not None and (not a.title.strip() or "\n" in a.title):
    sys.exit("FAIL --title is one line of words, not empty")
if a.made_from is not None and not re.fullmatch(r"\[\[[^\[\]\n]+\]\]", a.made_from.strip()):
    sys.exit(f"FAIL --from is a wikilink to the note it was made in, like \"[[2026-08-27]]\": {a.made_from}")

if a.no_expansion and a.expansion is not None:
    sys.exit("FAIL --expansion and --no-expansion together; pick one")


def expansion_opt_out(root):
    """The person's standing choice about AI Expansions, or None when they made none. Decisions.md is where it
    belongs (a standing decision, dated, that no AI goes against without asking); Memory.md is read too, in case
    an AI filed it there as a preference. In each file the newest line that names AI Expansion wins; Decisions.md
    is asked first. Returns (True, line) for an opt-out, (False, line) for an opt-in again, None for no word."""
    no = re.compile(r"\b(no|without|never|don['’]?t|do not|stop|off)\b[^.\n]{0,40}\bAI[ -]?Expansions?\b"
                    r"|\bAI[ -]?Expansions?\b[^.\n]{0,20}\b(off|no more)\b", re.I)
    for name in ("Decisions.md", "Memory.md"):
        f = root / "09 AI" / name
        if not f.is_file():
            continue
        lines = [ln.strip() for ln in f.read_text(encoding="utf-8").splitlines()
                 if re.match(r"\s*(?:[-*+]|\d+\.)\s+", ln) and re.search(r"\bAI[ -]?Expansions?\b", ln, re.I)]
        if lines:
            return (bool(no.search(lines[-1])), f"09 AI/{name}: {lines[-1]}")
    return None


choice = expansion_opt_out(ROOT)
with_expansion = not a.no_expansion
if with_expansion and choice and choice[0]:
    with_expansion = False
    print(f"WARN the person wants no AI Expansion ({choice[1]}); the entry has none", file=sys.stderr)

dest = ROOT / "02 Journal" / f"{d:%Y}" / f"{d:%m}" / f"{d}_{a.slug}.md"
if dest.exists():
    sys.exit(f"FAIL entry already exists: {dest}")
dest.parent.mkdir(parents=True, exist_ok=True)
format_line = f"format: {a.format}\n" if a.format else ""
# The title is the person's line word for word, so it is written as a JSON string, which YAML reads as the same
# string whatever it holds (a colon, a #, quotes). `from` is a wikilink, double-quoted like every link value.
title_line = f"title: {json.dumps(a.title, ensure_ascii=False)}\n" if a.title is not None else ""
from_line = f"from: {json.dumps(a.made_from.strip(), ensure_ascii=False)}\n" if a.made_from else ""
# a.original lands EXACTLY as the member said it. Until 2026-09-15 it was
# written through .strip(), which quietly ate a deliberate leading indent or
# a trailing blank line out of the one section GL-1003 calls sacred (Brian
# Carroll, T16-4). The .strip() survives only in the empty-input guard above,
# where it is asking a question rather than changing the text. The AI
# Expansion comes after it and never touches it.
expansion = ""
if with_expansion:
    expansion = "\n## AI Expansion\n\n" + (a.expansion.rstrip("\n") + "\n" if a.expansion else "")
noteio.write_note(dest, f"""---
type: journal
{title_line}date: {d}
journal_type: {a.journal_type}
{format_line}created: {d}
linked_people: []
linked_topics: []
linked_projects: []
{from_line}---
## Original Text

{a.original}
{expansion}""")
if a.mtime_from:
    import os, pathlib
    ref = pathlib.Path(a.mtime_from).expanduser()
    if not ref.exists():
        sys.exit(f"FAIL --mtime-from does not exist: {ref}")
    st = ref.stat()
    os.utime(dest, (st.st_atime, st.st_mtime))
print(f"OK created {dest}")
