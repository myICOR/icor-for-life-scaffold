#!/usr/bin/env python3
"""A new journal entry (new-journal-entry.py and the template): the body starts right under the properties, the person's
words go under Original Text verbatim, and what an AI adds goes under AI Expansion (Tom, 2026-11-28). Stdlib only."""
import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
fails = cases = 0


def check(name, ok, info=None):
    global fails, cases
    cases += 1
    if not ok:
        fails += 1
        print(f"  FAIL {name}: {info}")


with tempfile.TemporaryDirectory() as td:
    v = Path(td)
    (v / "_System").mkdir()
    shutil.copy2(ROOT / "_System/schema.json", v / "_System/schema.json")
    (v / "02 Journal").mkdir()
    words = "  A walk, indented on purpose.\n\nTwo paragraphs."
    r = subprocess.run([sys.executable, "-B", str(ROOT / "_System/Tools/new-journal-entry.py"), "--root", str(v), "--date", "2026-11-28",
                        "--slug", "a-walk", "--journal-type", "thought", "--original", words], capture_output=True, text=True)
    check("the tool says OK", r.returncode == 0 and r.stdout.startswith("OK"), r.stdout + r.stderr)
    text = (v / "02 Journal/2026/11/2026-11-28_a-walk.md").read_text(encoding="utf-8")
    body = text.split("\n---\n", 1)[1]
    check("the body starts right under the properties", body.startswith("## Original Text\n"), body[:40])
    check("the words, verbatim", f"## Original Text\n\n{words}\n" in body, body)
    check("the AI's section is AI Expansion", re.search(r"^## AI Expansion$", body, re.M) and not re.search(r"^## Expansion$", body, re.M), body)

    # made from a line of a daily note (inline objects, 2026-12-04): the line is the title, the daily note is `from`
    line = 'Lunch with Ana: "the plan", #2?'
    r = subprocess.run([sys.executable, "-B", str(ROOT / "_System/Tools/new-journal-entry.py"), "--root", str(v), "--date", "2026-12-04",
                        "--slug", "lunch-with-ana", "--journal-type", "interaction", "--original", "words",
                        "--title", line, "--from", "[[2026-12-04]]"], capture_output=True, text=True)
    text = (v / "02 Journal/2026/12/2026-12-04_lunch-with-ana.md").read_text(encoding="utf-8") if r.returncode == 0 else r.stderr
    front = text.split("\n---\n", 1)[0]
    m = re.search(r"^title: (.*)$", front, re.M)
    check("--title lands as the line, word for word", bool(m) and json.loads(m.group(1)) == line, front)
    check("--from lands as a quoted link", 'from: "[[2026-12-04]]"' in front, front)
    try:
        import yaml
    except ImportError:
        pass
    else:
        y = yaml.safe_load(front[4:])
        check("a YAML reader reads the same title and from", y.get("title") == line and y.get("from") == "[[2026-12-04]]", y)
    r = subprocess.run([sys.executable, "-B", str(ROOT / "_System/Tools/new-journal-entry.py"), "--root", str(v), "--date", "2026-12-04",
                        "--slug", "bad-from", "--journal-type", "note", "--original", "words", "--from", "2026-12-04"],
                       capture_output=True, text=True)
    check("--from that is no wikilink is refused", r.returncode != 0 and "FAIL" in r.stdout + r.stderr, r.stdout + r.stderr)
    r = subprocess.run([sys.executable, "-B", str(ROOT / "_System/Tools/new-journal-entry.py"), "--root", str(v), "--date", "2026-12-04",
                        "--slug", "no-title", "--journal-type", "note", "--original", "words"], capture_output=True, text=True)
    plain = (v / "02 Journal/2026/12/2026-12-04_no-title.md").read_text(encoding="utf-8")
    check("without --title and --from, neither line is written", "\ntitle:" not in plain and "\nfrom:" not in plain, plain)

    # `format` left the journal (Tom, 2026-12-06): --format is refused while the schema has no such field, and written
    # again once the person adds it back
    _cmd = [sys.executable, "-B", str(ROOT / "_System/Tools/new-journal-entry.py"), "--root", str(v), "--date", "2026-12-06",
            "--journal-type", "note", "--original", "words", "--format", "voice"]
    r = subprocess.run(_cmd + ["--slug", "voice-memo"], capture_output=True, text=True)
    check("--format is refused while the schema has no format field", r.returncode != 0 and "format" in r.stdout + r.stderr
          and not (v / "02 Journal/2026/12/2026-12-06_voice-memo.md").exists(), r.stdout + r.stderr)
    check("an entry has no format line", "\nformat:" not in plain, plain)
    _s = json.loads((v / "_System/schema.json").read_text(encoding="utf-8"))
    _s["types"]["journal"]["fields"].append("format")
    _s["types"]["journal"]["values"]["format"] = ["text", "voice"]
    (v / "_System/schema.json").write_text(json.dumps(_s), encoding="utf-8")
    r = subprocess.run(_cmd + ["--slug", "voice-memo-2"], capture_output=True, text=True)
    _txt = (v / "02 Journal/2026/12/2026-12-06_voice-memo-2.md").read_text(encoding="utf-8") if r.returncode == 0 else r.stdout + r.stderr
    check("with format back in the schema, --format is written", "\nformat: voice\n" in _txt, _txt)
    r = subprocess.run(_cmd[:-1] + ["photo", "--slug", "photo-memo"], capture_output=True, text=True)
    check("a format the schema does not list is refused", r.returncode != 0, r.stdout + r.stderr)

# The AI Expansion is a standing rule (Tom, 2026-12-05): on by default, filled by --expansion, left out by
# --no-expansion or by the person's own line in 09 AI/Decisions.md (or Memory.md); the newest line wins.
TOOL = str(ROOT / "_System/Tools/new-journal-entry.py")


def entry(v, slug, *extra):
    r = subprocess.run([sys.executable, "-B", TOOL, "--root", str(v), "--date", "2026-12-05", "--slug", slug,
                        "--journal-type", "thought", "--original", WORDS, *extra], capture_output=True, text=True)
    f = v / f"02 Journal/2026/12/2026-12-05_{slug}.md"
    return r, (f.read_text(encoding="utf-8") if f.exists() else "")


WORDS = "  My words: *exactly* these.\n\n## Not a heading of the AI\n\nLast line, no full stop"
with tempfile.TemporaryDirectory() as td:
    v = Path(td)
    (v / "02 Journal").mkdir()
    (v / "09 AI").mkdir()
    (v / "09 AI/Decisions.md").write_text((ROOT / "09 AI/Decisions.md").read_text(encoding="utf-8"), encoding="utf-8")
    (v / "09 AI/Memory.md").write_text((ROOT / "09 AI/Memory.md").read_text(encoding="utf-8"), encoding="utf-8")

    r, t = entry(v, "default-on")
    body = t.split("\n---\n", 1)[1] if t else ""
    check("default: the shipped Decisions and Memory turn nothing off", r.returncode == 0 and "WARN" not in r.stderr, r.stderr)
    check("default: AI Expansion comes after Original Text", body.startswith("## Original Text\n") and
          body.index("## Original Text") < body.rindex("\n## AI Expansion\n"), body)
    check("default: the words, verbatim", body.startswith(f"## Original Text\n\n{WORDS}\n\n## AI Expansion\n"), body)

    exp = "This links to [[Running]] and [[2026-12-04]].\n\n- a connection"
    r, t = entry(v, "with-text", "--expansion", exp)
    body = t.split("\n---\n", 1)[1] if t else ""
    check("--expansion fills the section", body.endswith(f"\n## AI Expansion\n\n{exp}\n"), body)
    check("--expansion leaves the words verbatim", body.startswith(f"## Original Text\n\n{WORDS}\n\n## AI Expansion\n"), body)

    r, t = entry(v, "no-flag", "--no-expansion")
    check("--no-expansion: no AI Expansion", r.returncode == 0 and "## AI Expansion" not in t, t)
    check("--no-expansion: the words, verbatim, to the end", t.endswith(f"## Original Text\n\n{WORDS}\n"), t)

    r, _ = entry(v, "both", "--no-expansion", "--expansion", "x")
    check("--expansion with --no-expansion is refused", r.returncode != 0 and "FAIL" in r.stdout + r.stderr, r.stdout + r.stderr)

    # the person said no, in Decisions.md: the tool reads it itself, warns, and leaves it out even when asked to fill it
    with open(v / "09 AI/Decisions.md", "a", encoding="utf-8") as f:
        f.write("- 2026-12-05: No AI Expansion in journal entries (only my words)\n")
    r, t = entry(v, "opted-out", "--expansion", "the AI's words")
    check("opt-out in Decisions.md: the entry is made", r.returncode == 0 and r.stdout.startswith("OK"), r.stdout + r.stderr)
    check("opt-out in Decisions.md: a warning names the line", "WARN" in r.stderr and "Decisions.md" in r.stderr, r.stderr)
    check("opt-out in Decisions.md: no AI Expansion and none of the AI's words", "AI Expansion" not in t and "the AI's words" not in t, t)
    check("opt-out in Decisions.md: the words, verbatim, to the end", t.endswith(f"## Original Text\n\n{WORDS}\n"), t)

    # a later line turns it back on: the newest line that names AI Expansion wins
    with open(v / "09 AI/Decisions.md", "a", encoding="utf-8") as f:
        f.write("- 2026-12-06: AI Expansion in journal entries again (I miss the links)\n")
    r, t = entry(v, "back-on")
    check("a newer line turns it back on", "WARN" not in r.stderr and "\n## AI Expansion\n" in t, r.stderr + t)

    # the opt-out in Memory.md is honoured too, when Decisions.md says nothing about it
    (v / "09 AI/Decisions.md").write_text((ROOT / "09 AI/Decisions.md").read_text(encoding="utf-8"), encoding="utf-8")
    with open(v / "09 AI/Memory.md", "a", encoding="utf-8") as f:
        f.write("- I don’t want AI Expansions in my journal entries.\n")
    r, t = entry(v, "memory-out")
    check("opt-out in Memory.md is honoured", "WARN" in r.stderr and "Memory.md" in r.stderr and "AI Expansion" not in t, r.stderr + t)

    # prose that only mentions AI Expansion is no opt-out (a heading or a sentence, not a list line)
    (v / "09 AI/Memory.md").write_text("Notes about the AI Expansion card.\n\n## No AI Expansion heading\n", encoding="utf-8")
    r, t = entry(v, "prose-only")
    check("a sentence or a heading is no opt-out", "WARN" not in r.stderr and "\n## AI Expansion\n" in t, r.stderr + t)

    # new-entity.py journal hands --no-expansion on
    (v / "_System").mkdir()
    shutil.copy2(ROOT / "_System/schema.json", v / "_System/schema.json")
    r = subprocess.run([sys.executable, "-B", str(ROOT / "_System/Tools/new-entity.py"), "journal", "Quiet entry", "--root", str(v),
                        "--date", "2026-12-05", "--journal-type", "note", "--original", "mine", "--no-expansion"],
                       capture_output=True, text=True)
    f = v / "02 Journal/2026/12/2026-12-05_quiet-entry.md"
    t = f.read_text(encoding="utf-8") if f.exists() else r.stdout + r.stderr
    check("new-entity.py journal hands --no-expansion on", "## AI Expansion" not in t and t.endswith("## Original Text\n\nmine\n"), t)

skill = (ROOT / "09 AI/Skills/write-journal-entry/SKILL.md").read_text(encoding="utf-8")
check("the skill makes the AI Expansion a standing rule and says where the opt-out lives",
      "standing rule" in skill and "09 AI/Decisions.md" in skill and "--no-expansion" in skill, skill)
agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
check("AGENTS.md names the rule and the opt-out", "always has `## AI Expansion`" in agents and "No AI Expansion in journal entries" in agents)

tpl = (ROOT / "_System/Templates/journal.md").read_text(encoding="utf-8")
check("the template has title, right under type", tpl.startswith("---\ntype: journal\ntitle: \n"), tpl[:60])
check("the template starts its body right under the properties", tpl.split("\n---\n", 1)[1].startswith("## Original Text\n"), tpl)
check("the template's AI section is AI Expansion", "\n## AI Expansion\n" in tpl and "\n## Expansion\n" not in tpl, tpl)
journal = json.loads((ROOT / "_System/schema.json").read_text(encoding="utf-8"))["types"]["journal"]
check("the schema names the sections", journal["sections"] == ["## Original Text", "## AI Expansion"], journal["sections"])
check("pinned is an optional journal field", "pinned" in journal["fields"] and "pinned" not in journal["required"], journal)

print(f"FAIL {fails} of {cases} cases" if fails else f"OK {cases} cases held")
sys.exit(1 if fails else 0)
