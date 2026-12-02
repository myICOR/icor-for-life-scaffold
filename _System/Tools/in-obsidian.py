#!/usr/bin/env python3
"""in-obsidian.py: work the folder through the running Obsidian, with the official Obsidian CLI.

    python3 _System/Tools/in-obsidian.py open "<path>" [--newtab]      show a note or file in Obsidian
    python3 _System/Tools/in-obsidian.py search "<text>" [--limit N]    find notes by their words; prints paths
    python3 _System/Tools/in-obsidian.py backlinks "<path>"            the notes that link to one note; prints paths
    python3 _System/Tools/in-obsidian.py daily                          open today's daily note; prints its path
    python3 _System/Tools/in-obsidian.py add-task "<title>" [--when "tomorrow morning"] [--link "<path>"]
                                                                         a task in ICOR Planner, through its API
    add --dry-run to any of them to print the command instead of running it.

Obsidian must be open on this folder: the folder's name is the vault's name. The CLI comes with the Obsidian
installer 1.12.7 and later (https://help.obsidian.md/cli). Paths are inside the folder, like
`03 My Life/Projects/Spain Holidays.md`.

Tasks: `07 Planner/` belongs to ICOR Planner, so a task is never written there by hand. add-task asks the Planner
to make it (`api.addTask`) and prints the path of the task note it made. When Obsidian or the Planner is not
running, it says so and makes nothing.

`open` falls back to the obsidian:// link when there is no CLI (as open-in-obsidian.py does); the other commands
need the CLI. Exit 0 OK, 1 Obsidian said no or is not running, 2 the path is not in the folder, 3 no Obsidian CLI.
"""
import unicodedata
import base64, importlib.util, json, os, subprocess, sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VAULT = ROOT.name
PLANNER = "icor-for-life-planner"
TIMEOUT = 30

_spec = importlib.util.spec_from_file_location("open_in_obsidian", HERE / "open-in-obsidian.py")
OIO = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(OIO)


class Fail(Exception):
    def __init__(self, msg, code=1):
        super().__init__(msg)
        self.code = code


def cli():
    """The Obsidian CLI: $ICOR_OBSIDIAN_CLI when set (the tests use it), else where open-in-obsidian.py finds it."""
    return os.environ.get("ICOR_OBSIDIAN_CLI") or OIO.find_cli()


def inside(rel):
    """A path inside the folder, as Obsidian names it (forward slashes), or Fail(2)."""
    rel = rel.replace("\\", "/").strip()
    p = (ROOT / rel).resolve()
    try:
        rel = p.relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        raise Fail(f"FAIL {rel} is not inside this folder", 2)
    if not p.exists():
        raise Fail(f"FAIL not in the folder: {rel}", 2)
    return rel


def obsidian(*args, dry=False):
    """Run one CLI command on this vault and return what it printed, or Fail with a plain reason."""
    exe = cli()
    if not exe:
        raise Fail("FAIL no Obsidian CLI found. Turn on the command line interface in Obsidian's settings "
                   "(it comes with the Obsidian installer 1.12.7 or later)", 3)
    cmd = [exe, f"vault={VAULT}", *args]
    if dry:
        print("DRY " + " ".join(cmd))
        return None
    try:
        run = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        raise Fail("FAIL Obsidian did not answer in time. Is it open on this folder?")
    out = (run.stdout or "").strip()
    err = (run.stderr or "").strip()
    if out.startswith("Vault not found"):
        raise Fail(f"FAIL Obsidian has no vault called {VAULT}. Open this folder in Obsidian and try again")
    if out.startswith("Error:"):
        raise Fail("FAIL Obsidian said: " + out[len("Error:"):].strip())
    if run.returncode != 0:
        raise Fail("FAIL Obsidian is not running, or the CLI could not reach it" + (f" ({err or out})" if err or out else ""))
    return out


def paths(out, key=None):
    """The paths in a CLI answer: a JSON list (of paths, or of {key: path}), or none for its 'No … found.'."""
    if not out or out.startswith("No ") and out.endswith("found."):
        return []
    try:
        data = json.loads(out)
    except ValueError:
        raise Fail("FAIL Obsidian answered something unexpected: " + out[:200])
    return [d[key] if key and isinstance(d, dict) else d for d in data]


def js_data(obj):
    """Data handed to JavaScript as base64 JSON: no quote or backslash in it, so no text can become code."""
    return base64.b64encode(json.dumps(obj, ensure_ascii=False).encode("utf-8")).decode("ascii")


ADD_TASK_JS = (
    "(async () => {"
    " const d = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob('%s'), c => c.charCodeAt(0))));"
    " const p = app.plugins.plugins['" + PLANNER + "'];"
    " if (!p) return JSON.stringify({ok: false, why: 'planner'});"
    " if (!p.api || typeof p.api.addTask !== 'function') return JSON.stringify({ok: false, why: 'api'});"
    " const r = await p.api.addTask(d);"
    " return JSON.stringify({ok: true, path: r && r.path || ''});"
    " })()")


def cmd_open(a):
    rel = inside(a.path)
    if not cli():
        code = OIO.open_one(rel, a.dry_run)       # the obsidian:// link, as open-in-obsidian.py does
        if code:
            raise Fail("FAIL could not open Obsidian", code)
        return
    obsidian("open", f"path={rel}", *(["newtab"] if a.newtab else []), dry=a.dry_run)
    if not a.dry_run:
        print(f"OK opened in Obsidian: {rel}")


def cmd_search(a):
    out = obsidian("search", f"query={a.text}", f"limit={a.limit}", "format=json", dry=a.dry_run)
    if a.dry_run:
        return
    found = rank(paths(out), a.text)
    for p in found:
        print(p)
    print(f"OK {len(found)} note(s) with \"{a.text}\"")


def fold(s):
    """Case- and accent-insensitive, like Obsidian 1.15.1's search."""
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).casefold()


def rank(found, text):
    """The Obsidian CLI returns search hits without its Relevance sort, so put
    them in an order a person would want: notes whose name holds every word
    first (the whole phrase before the words), then the rest, and the AI's own
    files (09 AI) and the system files (_System) last. Ties keep the CLI order."""
    words = [w for w in fold(text).split() if w]
    phrase = " ".join(words)

    def key(item):
        i, p = item
        name = fold(Path(p).stem)
        if phrase and phrase in name:
            tier = 0
        elif words and all(w in name for w in words):
            tier = 1
        elif p.startswith(("09 AI/", "_System/")):
            tier = 3
        else:
            tier = 2
        return (tier, i)

    return [p for _, p in sorted(enumerate(found), key=key)]


def cmd_backlinks(a):
    rel = inside(a.path)
    out = obsidian("backlinks", f"path={rel}", "format=json", dry=a.dry_run)
    if a.dry_run:
        return
    found = paths(out, "file")
    for p in found:
        print(p)
    print(f"OK {len(found)} note(s) link to {rel}")


def cmd_daily(a):
    obsidian("daily", dry=a.dry_run)
    if a.dry_run:
        return
    print(f"OK opened today's daily note: {obsidian('daily:path')}")


def cmd_add_task(a):
    title = a.title.strip()
    if not title:
        raise Fail("FAIL a task needs words: add-task \"<title>\"")
    data = {"title": title, "source": "ai"}
    if a.when:
        data["when"] = a.when.strip()
    if a.link:
        data["linkedNote"] = inside(a.link)
    out = obsidian("eval", "code=" + ADD_TASK_JS % js_data(data), dry=a.dry_run)
    if a.dry_run:
        return
    if not out.startswith("=>"):
        raise Fail("FAIL Obsidian answered something unexpected: " + out[:200])
    try:
        r = json.loads(out[2:].strip())
    except ValueError:
        raise Fail("FAIL ICOR Planner answered something unexpected: " + out[:200])
    if not r.get("ok"):
        if r.get("why") == "planner":
            raise Fail("FAIL ICOR Planner is not turned on in Obsidian, so no task was made. Turn it on in Settings, "
                       "Community plugins, and try again")
        raise Fail("FAIL this ICOR Planner cannot take tasks from outside yet, so no task was made. Update ICOR "
                   "Planner in Settings, Community plugins, and try again")
    print(f"OK task made by ICOR Planner: {r.get('path') or title}")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="in-obsidian.py", description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("open"); p.add_argument("path"); p.add_argument("--newtab", action="store_true")
    p.set_defaults(fn=cmd_open)
    p = sub.add_parser("search"); p.add_argument("text"); p.add_argument("--limit", type=int, default=50)
    p.set_defaults(fn=cmd_search)
    p = sub.add_parser("backlinks"); p.add_argument("path"); p.set_defaults(fn=cmd_backlinks)
    p = sub.add_parser("daily"); p.set_defaults(fn=cmd_daily)
    p = sub.add_parser("add-task"); p.add_argument("title"); p.add_argument("--when"); p.add_argument("--link")
    p.set_defaults(fn=cmd_add_task)
    for p in sub.choices.values():
        p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if not a.cmd:
        print(__doc__)
        return 1
    try:
        a.fn(a)
    except Fail as e:
        print(str(e))
        return e.code
    return 0


if __name__ == "__main__":
    sys.exit(main())
