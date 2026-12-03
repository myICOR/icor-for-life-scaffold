#!/usr/bin/env python3
"""descriptive-names.py: give every note a file name that says what it is without its folder.

    python3 _System/Tools/descriptive-names.py [plan] [--folder "<folder>"]     list the renames (changes nothing)
    python3 _System/Tools/descriptive-names.py apply [--folder "<folder>"]      do them, through the running Obsidian
    add --dry-run to apply to print the Obsidian commands instead of running them.

A role word alone (brief, draft, plan, handoff, notes, review, index, test-report…, also numbered like `00-index`
or `draft 2`) says nothing outside its folder, and fills search and the graph with notes of one name. It gets the
subject after it: `brief.md` → `brief - <subject>.md`. In a Workbench folder the subject is the folder's name
without its date (`08 Workbench/2026-11-28 Webinar outline/brief.md` → `brief - Webinar outline.md`), elsewhere the
name of the folder the note is in. A name another note already has gets ` 2` (` 3`…), so no two notes share a name.

Kept as they are, because tools need the exact name: README.md, AGENTS.md, CLAUDE.md, LICENSE.md, SKILL.md, anything
in a hidden folder (`.work/`, `.obsidian/`…), `_System/`, `01 Daily Notes/`, `07 Planner/`, `09 AI/Log/` and a myPKA
team's `06 AI Team/`. Only the numbered folders are read.

`apply` renames through the running Obsidian with the official Obsidian CLI (`obsidian move`), which updates every
link to the note. It refuses when Obsidian is not running on this folder, or when Obsidian's "Automatically update
internal links" is off: a rename outside Obsidian would break the links. Exit 0 OK, 1 refused or a rename failed,
3 no Obsidian CLI.
"""
import argparse, importlib.util, json, os, re, shutil, subprocess, sys, time
from pathlib import Path, PurePosixPath

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = HERE.parents[1]
TIMEOUT = 30

# The role words: a file named only one of these says what it is for, never what it is about.
ROLE_WORDS = {
    "brief", "draft", "drafts", "plan", "plans", "handoff", "handover", "spec", "specs", "specification", "proposal",
    "review", "report", "note", "notes", "status", "research", "script", "mockup", "design", "index",
    "implementation", "inventory", "test report", "outline", "summary", "overview", "agenda", "checklist", "todo",
    "to do", "ideas", "analysis", "findings", "feedback", "memo", "transcript", "storyboard", "untitled", "scratch",
    "sketch", "requirements", "questions", "next steps",
}
# Names tools look for, kept exactly (case-insensitive).
KEEP_NAMES = {"readme.md", "agents.md", "claude.md", "license.md", "skill.md"}
# Folders whose names belong to a tool or a plugin: the schema's templates and tools, the person's daily notes,
# the Planner's notes, the AI log (dated names already) and a myPKA team's room, whose files its tools name.
SKIP_PREFIXES = ("_System/", "01 Daily Notes/", "07 Planner/", "09 AI/Log/", "06 AI Team/")
NUMBERED = re.compile(r"^\d\d ")
DATE_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[ _.-]+|$)")


def _words(s):
    return re.sub(r"[\s._-]+", " ", s.strip().lower()).strip()


def generic_role(stem):
    """The role word a file name is made of alone (`brief`, `00-index` → `index`, `Draft v2` → `draft`), or None."""
    s = re.sub(r"^\d+ ", "", _words(stem))           # a number in front: 00-index, 01 draft
    s = re.sub(r" ?(?:v ?)?\d+$", "", s)              # a number after: draft 2, draft-v3, notes2
    return s if s in ROLE_WORDS else None


def is_generic(rel):
    """True when a note at this path (inside the folder, forward slashes) has a generic name and may be renamed."""
    rel = PurePosixPath(rel)
    posix = rel.as_posix()
    if rel.suffix.lower() != ".md" or len(rel.parts) < 2:
        return False
    if any(p.startswith(".") for p in rel.parts):
        return False
    if not NUMBERED.match(rel.parts[0]) or posix.startswith(SKIP_PREFIXES):
        return False
    if rel.name.lower() in KEEP_NAMES:
        return False
    return generic_role(rel.stem) is not None


def _clean(folder):
    """A folder's name as a subject: without a leading date or a folder number."""
    s = DATE_PREFIX.sub("", folder).strip()
    s = NUMBERED.sub("", s).strip() if NUMBERED.match(s) else s
    return s


def subject_for(rel):
    """What the note is about, from where it is: its Workbench folder's name without the date, else the nearest
    folder whose name is not itself a role word."""
    parts = PurePosixPath(rel).parts
    folders = list(parts[:-1])
    if folders and folders[0] == "08 Workbench":
        i = 2 if len(folders) > 2 and folders[1] == "Done" else 1
        if len(folders) > i:
            s = _clean(folders[i])
            if s and not generic_role(s):
                return s
    for folder in reversed(folders):
        s = _clean(folder)
        if s and not generic_role(s):
            return s
    return _clean(folders[-1]) if folders else ""


def descriptive_name(stem, subject, n=1):
    return f"{stem} - {subject}{'' if n == 1 else ' ' + str(n)}.md"


def note_paths(root):
    """Every file in the numbered folders, not hidden, as paths inside the folder."""
    root = Path(root)
    out = []
    for top in sorted(p for p in root.iterdir() if p.is_dir() and NUMBERED.match(p.name)):
        for dirpath, dirnames, filenames in os.walk(top):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            for f in sorted(filenames):
                if not f.startswith("."):
                    out.append(PurePosixPath(Path(dirpath, f).relative_to(root).as_posix()))
    return out


def plan(root, folder=None):
    """[(old, new)] for every note with a generic name, in path order. `folder` limits it to one folder (and
    everything in it). A new name never repeats a note name the folder has (case-insensitive) or another rename."""
    paths = note_paths(root)
    taken = {p.name.casefold() for p in paths if p.suffix.lower() == ".md"}
    prefix = folder.strip().strip("/") + "/" if folder else None
    renames = []
    for rel in paths:
        if prefix and not rel.as_posix().startswith(prefix):
            continue
        if not is_generic(rel):
            continue
        subject = subject_for(rel)
        n = 1
        while descriptive_name(rel.stem, subject, n).casefold() in taken:
            n += 1
        new = rel.parent / descriptive_name(rel.stem, subject, n)
        taken.add(new.name.casefold())
        renames.append((rel.as_posix(), new.as_posix()))
    return renames


# --- apply: through the running Obsidian --------------------------------------------------------------------------

class Fail(Exception):
    def __init__(self, msg, code=1):
        super().__init__(msg)
        self.code = code


def cli():
    """The Obsidian CLI: $ICOR_OBSIDIAN_CLI when set (the tests use it), else where open-in-obsidian.py finds it."""
    if os.environ.get("ICOR_OBSIDIAN_CLI"):
        return os.environ["ICOR_OBSIDIAN_CLI"]
    oio = HERE / "open-in-obsidian.py"
    if oio.is_file():
        spec = importlib.util.spec_from_file_location("open_in_obsidian", oio)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.find_cli()
    return shutil.which("obsidian")


def obsidian(exe, vault, *args):
    try:
        run = subprocess.run([exe, f"vault={vault}", *args], capture_output=True, text=True, encoding="utf-8",
                             timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        raise Fail("FAIL Obsidian did not answer in time. Is it open on this folder?")
    out = (run.stdout or "").strip()
    if out.startswith("Vault not found"):
        raise Fail(f"FAIL Obsidian has no vault called {vault}. Open this folder in Obsidian and try again; nothing "
                   "was renamed")
    if out.startswith("Error:"):
        raise Fail("FAIL Obsidian said: " + out[len("Error:"):].strip())
    if run.returncode != 0:
        raise Fail("FAIL Obsidian is not running, or the CLI could not reach it, so nothing was renamed: a rename "
                   "outside Obsidian would break the links. Open this folder in Obsidian and try again")
    return out


def apply(root, renames, dry=False):
    root = Path(root).resolve()
    vault = root.name
    exe = cli()
    if not exe:
        raise Fail("FAIL no Obsidian CLI found, so nothing was renamed. Turn on the command line interface in "
                   "Obsidian's settings (it comes with the Obsidian installer 1.12.7 or later)", 3)
    if dry:
        for old, new in renames:
            print("DRY " + " ".join([exe, f"vault={vault}", "move", f"path={old}", f"to={new}"]))
        return 0
    where = obsidian(exe, vault, "vault", "info=path")
    if not where or Path(where).expanduser().resolve() != root:
        raise Fail(f"FAIL the vault Obsidian calls {vault} is not this folder ({where or 'no path'}); nothing was "
                   "renamed")
    links = obsidian(exe, vault, "eval", "code=app.vault.getConfig('alwaysUpdateLinks')")
    if links.lstrip("=> ").strip() != "true":
        raise Fail("FAIL Obsidian does not update links on a rename here, so nothing was renamed. Turn on Settings, "
                   "Files and links, Automatically update internal links, and try again")
    done = 0
    for old, new in renames:
        if not (root / old).is_file():
            print(f"  skip {old}: not there any more")
            continue
        if (root / new).exists():
            print(f"  skip {old}: {new} is there already")
            continue
        obsidian(exe, vault, "move", f"path={old}", f"to={new}")
        for _ in range(50):                 # Obsidian writes the move a moment later
            if (root / new).exists() and not (root / old).exists():
                break
            time.sleep(0.1)
        else:
            raise Fail(f"FAIL Obsidian did not move {old}; {done} rename(s) done before it")
        print(f"  {old} → {new}")
        done += 1
    print(f"OK {done} note(s) renamed through Obsidian; their links follow")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="descriptive-names.py", description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", default="plan", choices=("plan", "apply"))
    ap.add_argument("--folder", help="only notes in this folder, like \"08 Workbench\"")
    ap.add_argument("--root", help=argparse.SUPPRESS)        # another folder to read (plan only; the tests use it)
    ap.add_argument("--json", action="store_true", help="the plan as JSON")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve() if a.root else DEFAULT_ROOT
    if not (root / "03 My Life").is_dir():
        print(f"FAIL {root} is not an ICOR for Life folder (no 03 My Life)")
        return 1
    if a.folder and not (root / a.folder.strip().strip("/")).is_dir():
        print(f"FAIL no such folder: {a.folder}")
        return 1
    renames = plan(root, a.folder)
    if a.cmd == "plan":
        if a.json:
            print(json.dumps([{"old": o, "new": n} for o, n in renames], ensure_ascii=False, indent=1))
            return 0
        for old, new in renames:
            print(f"{old} → {new}")
        print(f"OK {len(renames)} rename(s) planned" + ("; run `descriptive-names.py apply` with Obsidian open to "
                                                       "do them" if renames else ": every note's name says what it is"))
        return 0
    if a.root and not a.dry_run and root != DEFAULT_ROOT:
        print("FAIL apply renames the folder this tool is in, through its Obsidian; --root is for plan")
        return 1
    if not renames:
        print("OK nothing to rename: every note's name says what it is")
        return 0
    try:
        return apply(root, renames, a.dry_run)
    except Fail as e:
        print(str(e))
        return e.code


if __name__ == "__main__":
    sys.exit(main())
