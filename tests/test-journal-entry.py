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

tpl = (ROOT / "_System/Templates/journal.md").read_text(encoding="utf-8")
check("the template has title, right under type", tpl.startswith("---\ntype: journal\ntitle: \n"), tpl[:60])
check("the template starts its body right under the properties", tpl.split("\n---\n", 1)[1].startswith("## Original Text\n"), tpl)
check("the template's AI section is AI Expansion", "\n## AI Expansion\n" in tpl and "\n## Expansion\n" not in tpl, tpl)
journal = json.loads((ROOT / "_System/schema.json").read_text(encoding="utf-8"))["types"]["journal"]
check("the schema names the sections", journal["sections"] == ["## Original Text", "## AI Expansion"], journal["sections"])
check("pinned is an optional journal field", "pinned" in journal["fields"] and "pinned" not in journal["required"], journal)

print(f"FAIL {fails} of {cases} cases" if fails else f"OK {cases} cases held")
sys.exit(1 if fails else 0)
