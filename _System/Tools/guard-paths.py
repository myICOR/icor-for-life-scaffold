#!/usr/bin/env python3
"""guard-paths.py: Claude Code's PreToolUse hook for Write, Edit and MultiEdit in an ICOR for Life folder.

It refuses, with the reason and where the file belongs:
  - a file in the folder's top level, except its own pages (README.md, AGENTS.md, AboutMe.md, CLAUDE.md, LICENSE.md, SECURITY.md)
    and dot files;
  - a change to AboutMe.md, the person's own page: an AI reads it and never writes it;
  - a file inside the folder but outside its folders (the numbered folders in _System/schema.json, _System, and dot
    folders such as .claude, .agents, .obsidian, .icor-for-life).
In the scaffold's own repository, recognised by release/build-zip.py (a member's folder never has it: the zip leaves
release/ out), its repository folders release/ and tests/ are allowed too (2026-11-28).
Paths outside the folder are not this hook's business. Wired in .claude/settings.json; reads the hook's JSON on stdin.
Exit 0 lets the write through; exit 2 refuses it and Claude reads the message.

    python3 _System/Tools/guard-paths.py --check "<path>"     the same verdict for one path, for people and tests
"""
import json, os, sys
from pathlib import Path

sys.dont_write_bytecode = True
KEEP = {"readme.md", "agents.md", "aboutme.md", "claude.md", "license.md", "security.md"}
REPO_ONLY = {"release", "tests"}   # the scaffold repository's own folders; build-zip.py leaves them out of the zip
LEGACY = {"06 AI Team"}       # a 2.x room a migrated folder may still hold (a myPKA team lives there); 03 WiP is gone in 3.0
# Which file goes in which folder of 10 Files, by extension: `files` in _System/schema.json; this is the fallback for a
# schema from before it (2026-11-30, when videos got their own folder).
FILES = {
    "Images": {"png", "jpg", "jpeg", "gif", "webp", "heic", "heif", "avif", "svg", "bmp", "tif", "tiff"},
    "Videos": {"mp4", "mov", "m4v", "webm", "mkv", "avi"},
    "Audio": {"mp3", "m4a", "wav", "aac", "flac", "ogg", "opus", "aif", "aiff", "caf"},
    "Documents": {"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "odt", "ods", "odp", "rtf", "pages", "numbers", "key",
                  "epub", "txt", "csv"},
}


def vault_of(start: Path):
    """The ICOR for Life folder a path is in: the nearest folder above it with _System/schema.json."""
    for d in [start, *start.parents]:
        if (d / "_System/schema.json").is_file():
            return d
    return None


def schema_of(vault: Path):
    try:
        return json.loads((vault / "_System/schema.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def rooms_of(vault: Path):
    s = schema_of(vault)
    return list(s.get("folders") or s.get("rooms") or {})      # `rooms` in a schema from before the ICOR stages


def files_of(vault: Path):
    """folder in 10 Files → its extensions, from the schema's `files` map, else the fallback."""
    m = schema_of(vault).get("files") or {}
    got = {k: {e.lower() for e in v.get("extensions", [])} for k, v in m.items() if isinstance(v, dict)}
    return got or FILES


def any_file_kinds(vault: Path):
    """The folders of 10 Files that take any file (`any_file` in the schema's `files`: Artifacts, 2026-12-09)."""
    m = schema_of(vault).get("files") or {}
    return {k for k, v in m.items() if isinstance(v, dict) and v.get("any_file")}


def kind_of(name: str, files):
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return next((k for k, exts in files.items() if ext in exts), None)


def assets_of(rooms):
    return next((r for r in rooms if r.lower().endswith((" files", " assets"))), "10 Files")


def home_for(name: str, rooms, files=None):
    """Where a file of this kind belongs (the same rule as the Objects plugin's top-folder guard)."""
    inbox = next((r for r in rooms if "inbox" in r.lower()), "00 Inbox")
    assets = assets_of(rooms)
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    kind = kind_of(name, files or FILES)
    if kind: return f"{assets}/{kind}/"
    if ext == "md": return f"the folder the note belongs in (a typed note: its type's folder in _System/schema.json; unsorted: {inbox}/)"
    return f"{inbox}/"


def verdict(path_text: str, cwd: str):
    """None when the write may go ahead, else the message that refuses it."""
    p = Path(path_text)
    if not p.is_absolute():
        p = Path(cwd) / p
    p = Path(os.path.normpath(str(p)))
    vault = vault_of(p.parent if p.parent.exists() else next((a for a in p.parents if a.exists()), p.parent))
    if not vault:
        return None
    rel = p.relative_to(vault)
    parts = rel.parts
    if not parts:
        return None
    rooms = rooms_of(vault)
    files = files_of(vault)
    # a file in the wrong folder of 10 Files: a video in Images/, a PDF in Audio/ … (subfolders like Images/Handwriting count too)
    # a kind with `any_file` (10 Files/Artifacts: an artifact's note, its page and what the page uses) takes any file
    if len(parts) >= 3 and parts[0] == assets_of(rooms) and parts[1] in files and parts[1] not in any_file_kinds(vault):
        kind = kind_of(parts[-1], files)
        if kind and kind != parts[1]:
            return (f"Refused: {parts[-1]} is not for {parts[0]}/{parts[1]}/. Put it in {parts[0]}/{kind}/ instead "
                    f"(`files` in _System/schema.json says which extension goes where; AGENTS.md, \"Where files go\").")
    if len(parts) == 1:
        name = parts[0]
        if name.lower() == "aboutme.md" and (vault / name).exists():
            return ("Refused: AboutMe.md is the person's own page, read-only for an AI. Take it into account; to change it, "
                    "tell the person what you would add and let them write it. What you learn about how they work goes in "
                    "09 AI/Memory.md. AGENTS.md has the rule.")
        if name.startswith(".") or name.lower() in KEEP:
            return None
        return (f"Refused: {name} would land in the top folder of this ICOR for Life folder, which holds only README.md, "
                f"AGENTS.md and the numbered folders. Put it in {home_for(name, rooms, files)} instead. AGENTS.md (\"Where files go\") has the rule.")
    top = parts[0]
    if top.startswith(".") or top == "_System" or top in rooms or top in LEGACY:
        return None
    if top in REPO_ONLY and (vault / "release" / "build-zip.py").is_file():
        return None                       # the scaffold repository itself, never a member's folder
    return (f"Refused: {top}/ is not one of this vault's folders ({', '.join(rooms)}). Put {parts[-1]} in "
            f"{home_for(parts[-1], rooms, files)} instead. AGENTS.md (\"Where files go\") has the rule.")


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--check":
        v = verdict(sys.argv[2], os.getcwd())
        print(v or "OK it may be written there")
        sys.exit(2 if v else 0)
    try:
        event = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)                       # nothing readable: not ours to stop
    tool_input = event.get("tool_input") or {}
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not path:
        sys.exit(0)
    v = verdict(path, event.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    if v:
        print(v, file=sys.stderr)
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
