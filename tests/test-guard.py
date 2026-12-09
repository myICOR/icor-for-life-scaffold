"""The top folder stays clear: Claude Code's hook (guard-paths.py) and the tools' shared writer refuse it. Stdlib only."""
import importlib.util, json, subprocess, sys, tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "_System/Tools/guard-paths.py"
fails, n = [], 0


def check(cond, msg):
    global n
    n += 1
    if not cond:
        fails.append(msg)


def hook(path, cwd):
    r = subprocess.run([sys.executable, "-B", str(GUARD)], input=json.dumps({"tool_name": "Write", "tool_input": {"file_path": path}, "cwd": str(cwd)}),
                       capture_output=True, text=True)
    return r.returncode, r.stderr


with tempfile.TemporaryDirectory() as tmp:
    v = Path(tmp) / "ICOR for Life"
    (v / "_System").mkdir(parents=True)
    (v / "_System/schema.json").write_text((ROOT / "_System/schema.json").read_text())
    for room in json.loads((ROOT / "_System/schema.json").read_text())["folders"]:
        (v / room).mkdir()
    refused = {"CleanShot 2026-11-21 at 00.30.03@2x.png": "10 Files/Images/", "memo.m4a": "10 Files/Audio/",
               "Invoice.pdf": "10 Files/Documents/", "Untitled.md": "00 Inbox", "board.canvas": "00 Inbox/", "Random/thing.md": "00 Inbox",
               # 3.0 (2026-11-23): no WiP, not even a 2.x one left in a migrated folder; the AI has no area of its own
               "03 WiP/draft.md": "00 Inbox",
               # videos have their own folder (2026-11-30): never at the top, never in Images
               "screen recording.mov": "10 Files/Videos/", "10 Files/Images/clip.mp4": "10 Files/Videos/",
               "10 Files/Audio/Invoice.pdf": "10 Files/Documents/",
               # an evergreen artifact's page lives in 10 Files/Artifacts (2026-12-09)
               "dashboard.html": "10 Files/Artifacts/"}
    for rel, home in refused.items():
        code, msg = hook(str(v / rel), v)
        check(code == 2, f"hook lets {rel} through")
        check(home in msg and "AGENTS.md" in msg, f"hook message for {rel} does not name {home} and AGENTS.md: {msg!r}")
    allowed = ["README.md", "AGENTS.md", "CLAUDE.md", ".gitignore", "04 Notes/A note.md", "02 Journal/2026/11/2026-11-21_x.md",
               "01 Daily Notes/2026/11/2026-11-21.md", "10 Files/Images/shot.png", "10 Files/Videos/clip.mp4",
               "10 Files/Images/Handwriting/page.svg", "00 Inbox/x.md", "_System/Templates/tool.md",
               "10 Files/Artifacts/Launch dashboard/Launch dashboard.html", "10 Files/Artifacts/Launch dashboard/logo.png", "10 Files/Artifacts/Launch dashboard/Launch dashboard.data.js", "08 Workbench/2026-12-09 Launch dashboard/Launch dashboard.html", "08 Workbench/2026-12-09 Launch dashboard/Launch dashboard.md", "10 Files/Artifacts/Launch dashboard/Launch dashboard.md",
               ".claude/skills/capture/SKILL.md", ".agents/skills/capture/SKILL.md", ".icor-for-life/scripts/quality.json", "06 AI Team/x.md"]
    for rel in allowed:
        code, msg = hook(str(v / rel), v)
        check(code == 0, f"hook refuses {rel}: {msg}")
    # release/ and tests/ are the scaffold repository's own folders: refused in a member's folder, allowed in the repository
    for rel in ["release/align.py", "tests/test-x.py"]:
        code, _ = hook(str(v / rel), v)
        check(code == 2, f"hook lets {rel} through in a member's folder")
    (v / "release").mkdir(); (v / "release/build-zip.py").write_text("# the scaffold repository\n")
    for rel in ["release/align.py", "tests/test-x.py"]:
        code, msg = hook(str(v / rel), v)
        check(code == 0, f"hook refuses {rel} in the scaffold repository: {msg}")
    code, _ = hook(str(v / "Random/thing.md"), v)
    check(code == 2, "the scaffold repository lets any other top folder through")
    (v / "release/build-zip.py").unlink(); (v / "release").rmdir()
    (v / "AboutMe.md").write_text("me\n")
    code, msg = hook(str(v / "AboutMe.md"), v)
    check(code == 2 and "read-only" in msg and "Memory.md" in msg, f"hook lets an AI change AboutMe.md: {msg!r}")
    code, msg = hook(str(v / "AboutMe.md"), Path(tmp))
    check(code == 2, "hook lets an AI change AboutMe.md from outside the folder's cwd")
    code, _ = hook("04 Notes/relative.md", v)
    check(code == 0, "hook refuses a relative path inside a room")
    code, _ = hook("stray.png", v)
    check(code == 2, "hook lets a relative top-level path through")
    code, _ = hook(str(Path(tmp) / "outside.md"), v)
    check(code == 0, "hook refuses a path outside the folder")
    # the tools' shared writer
    spec = importlib.util.spec_from_file_location("noteio", ROOT / "_System/Tools/noteio-icor.py")
    nio = importlib.util.module_from_spec(spec); spec.loader.exec_module(nio)
    try:
        nio.write_note(v / "stray.md", "x"); check(False, "write_note wrote in the top folder")
    except SystemExit as e:
        check("top folder" in str(e) and not (v / "stray.md").exists(), "write_note's refusal is unclear or it wrote anyway")
    nio.write_note(v / "00 Inbox/fine.md", "x")
    check((v / "00 Inbox/fine.md").read_text() == "x", "write_note no longer writes inside a room")

# the hook is wired for Claude Code
s = json.loads((ROOT / ".claude/settings.json").read_text())
cmds = [h["command"] for e in s["hooks"]["PreToolUse"] for h in e["hooks"] if "Write" in e["matcher"] and "Edit" in e["matcher"]]
check(any("guard-paths.py" in c and "$CLAUDE_PROJECT_DIR" in c for c in cmds), ".claude/settings.json does not run guard-paths.py on Write and Edit")
check("## Where files go" in (ROOT / "AGENTS.md").read_text() and "Never write in the top folder" in (ROOT / "AGENTS.md").read_text(), "AGENTS.md lacks the rule")
for sk in ("capture", "new-object"):
    check("top folder" in (ROOT / f"09 AI/Skills/{sk}/SKILL.md").read_text(), f"skill {sk} does not say where files go")

if fails:
    print("\n".join("FAIL " + f for f in fails)); sys.exit(1)
print(f"OK {n} cases held")
