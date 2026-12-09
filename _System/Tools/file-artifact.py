#!/usr/bin/env python3
"""file-artifact.py: file an evergreen artifact, from its work folder to 10 Files/Artifacts.

    python3 _System/Tools/file-artifact.py "<Title>"                 file it (status final)
    python3 _System/Tools/file-artifact.py "08 Workbench/2026-12-09 Launch dashboard/Launch dashboard.md"
    add --dry-run to print what would move and change nothing.

An artifact (a dashboard, a mini app, a small website, a mockup, an explainer, a chart) is made in a Workbench folder,
`08 Workbench/<YYYY-MM-DD> <Title>/`, as its note `<Title>.md` with its page beside it (`entry`, usually
`<Title>.html`; for a Markdown dashboard the note itself). When the person says it is evergreen (done, and it should last), this
moves it, unchanged, to `10 Files/Artifacts/<Title>/` (an artifact is a file, not a note; the schema's `folder`): the note, its page and the visible files named for it
(`<Title>.data.js`, `<Title>.json`…). Names stay the same, so every [[link]] by name still finds it. `status`
becomes `final`. When nothing visible is left in the work folder (only `.work/`), the folder moves to
`08 Workbench/Done/`; a folder with other work in it stays where it is.

It refuses, and moves nothing, when `10 Files/Artifacts/<Title>/` is there already, or when a note links to the
artifact by its Workbench path (such a link would break; it names the notes, so they can be changed first, or the
files moved through Obsidian). Exit 0 OK, 1 refused.
"""
import argparse, json, re, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = "08 Workbench"
FILED = "10 Files/Artifacts"


def fail(msg):
    print("FAIL " + msg)
    sys.exit(1)


def front(text):
    if not text.startswith("---\n"):
        return {}, -1
    end = text.find("\n---", 4)
    if end == -1:
        return {}, -1
    out = {}
    for line in text[4:end].split("\n"):
        m = re.match(r"([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m:
            out[m.group(1)] = m.group(2).strip().strip("'\"")
    return out, end


def schema_folders(root):
    """The artifact's filed folder and where it is made, from the schema (the defaults when it says nothing)."""
    p = root / "_System/schema.json"
    try:
        spec = json.loads(p.read_text(encoding="utf-8"))["types"]["artifact"]
        return spec.get("folder") or FILED, spec.get("made_in") or BENCH
    except (OSError, ValueError, KeyError):
        return FILED, BENCH


def find(root, bench, given):
    """The artifact note: a path, or a title looked up in the work folders (not Done)."""
    p = Path(given)
    if p.suffix == ".md" or "/" in given:
        note = p if p.is_absolute() else root / p
        if note.suffix != ".md":
            note = note.with_suffix(".md")
        if not note.is_file():
            fail(f"no note at {given}")
        return note
    hits = []
    base = root / bench
    for d in sorted(base.iterdir()) if base.is_dir() else []:
        if d.is_dir() and not d.name.startswith(".") and d.name != "Done" and (d / f"{given}.md").is_file():
            hits.append(d / f"{given}.md")
    if not hits:
        fail(f"no artifact called {given!r} in a work folder of {bench}/ (give the note's path instead)")
    if len(hits) > 1:
        fail(f"{given!r} is in {len(hits)} work folders: " + ", ".join(str(h.relative_to(root)) for h in hits)
             + "; give the note's path")
    return hits[0]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("artifact", help="the artifact's title, or the path of its note")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--root", default=None)
    a = ap.parse_args(argv)
    root = Path(a.root).resolve() if a.root else HERE.parent.parent
    filed, bench = schema_folders(root)

    note = find(root, bench, a.artifact).resolve()
    try:
        rel = note.relative_to((root / bench).resolve())
    except ValueError:
        fail(f"{note.relative_to(root) if note.is_relative_to(root) else note} is not in {bench}/; "
             "an artifact is filed from its work folder")
    if rel.parts[0] == "Done" or len(rel.parts) < 2:
        fail(f"{bench}/{rel.as_posix()} is not in a work folder of {bench}/")
    text = note.read_text(encoding="utf-8")
    fm, end = front(text)
    if fm.get("type") != "artifact":
        fail(f"{bench}/{rel.as_posix()} is not an artifact (type: {fm.get('type') or 'none'})")
    title = note.stem
    work = note.parent
    dest = root / filed / title
    if dest.exists():
        fail(f"{filed}/{title}/ is there already; one thing, one note (open it, or give this one another title)")

    # what moves: the note, its page, and the visible files named for it
    entry = fm.get("entry", "").strip()
    moving = [note]
    if entry and entry != note.name:
        page = work / entry
        if "/" in entry or "\\" in entry or not page.is_file():
            fail(f"the page `entry: {entry}` is not a file beside the note in {work.relative_to(root)}")
        moving.append(page)
    for f in sorted(work.iterdir()):
        if f.is_file() and not f.name.startswith(".") and f not in moving and (
                f.stem == title or f.name.startswith(title + ".")):
            moving.append(f)

    # a link by Workbench path would break: say which notes hold one, and move nothing
    old = work.relative_to(root).as_posix()
    olds = [f"{old}/{f.name}" for f in moving] + [f"{old}/{title}"]
    holders = []
    for md in root.rglob("*.md"):
        r = md.relative_to(root)
        if any(p.startswith(".") for p in r.parts) or md in moving:
            continue
        try:
            body = md.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if any(o in body or o.replace(" ", "%20") in body for o in olds):
            holders.append(r.as_posix())
    if holders:
        fail("these notes link to the artifact by its Workbench path, and the link would break: "
             + ", ".join(holders) + ". Link it by name ([[" + title + "]]) there first, or move the files "
             "through Obsidian; nothing was moved")

    left = [f.name for f in work.iterdir() if not f.name.startswith(".") and f not in moving]
    to_done = not left
    done_at = root / bench / "Done" / work.name
    if to_done and done_at.exists():
        to_done = False
    if a.dry_run:
        for f in moving:
            print(f"DRY {f.relative_to(root).as_posix()} → {filed}/{title}/{f.name}")
        print(f"DRY status: final")
        if to_done:
            print(f"DRY {old}/ → {bench}/Done/{work.name}/")
        return 0

    dest.mkdir(parents=True)
    for f in moving:
        shutil.move(str(f), str(dest / f.name))
        print(f"  {f.relative_to(root).as_posix()} → {filed}/{title}/{f.name}")
    moved = dest / note.name
    text = moved.read_text(encoding="utf-8")
    fm, end = front(text)
    if end != -1:
        head = text[:end]
        if re.search(r"(?m)^status:.*$", head):
            head = re.sub(r"(?m)^status:.*$", "status: final", head, count=1)
        else:
            head += "\nstatus: final"
        moved.write_text(head + text[end:], encoding="utf-8")
    if to_done:
        done_at.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(work), str(done_at))
        print(f"  {old}/ → {bench}/Done/{work.name}/ (its .work/ goes with it)")
    elif left:
        print(f"  {old}/ stays: it holds other work ({', '.join(sorted(left)[:5])})")
    print(f"OK filed {filed}/{title}/{note.name}, status final")
    return 0


if __name__ == "__main__":
    sys.exit(main())
