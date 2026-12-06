#!/usr/bin/env python3
"""new-base.py's views and --restamp (ICOR-69, INKLINERL for Bases). Stdlib only.

The shipped bases are exactly what the registry renders; every grouped view keeps the notes with no value (a
groupOrder hides what it does not list); and --restamp rewrites a base only when it is still a version the scaffold
shipped (also after Obsidian re-saved it without comments and without `note.`), never one the person changed."""
import importlib.util, json, re, shutil, sys, tempfile, subprocess
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "_System/Tools/new-base.py"
spec = importlib.util.spec_from_file_location("nb_restamp", TOOL)
NB = importlib.util.module_from_spec(spec)
spec.loader.exec_module(NB)
fails = cases = 0


def check(name, ok, info=None):
    global fails, cases
    cases += 1
    if not ok:
        fails += 1
        print(f"  FAIL {name}: {info}")


shipped = json.loads((ROOT / "_System/Tools/bases-shipped.json").read_text())["bases"]
for entity, e in NB.REGISTRY.items():
    rel = "%s/%s" % (e["folder"], e["base"])
    text = (ROOT / rel).read_text(encoding="utf-8")
    check("%s is what the registry renders" % rel, text == NB.render(entity))
    check("%s's hash is in bases-shipped.json" % rel, NB.canonical_hash(text) in shipped.get(rel, []))
    check("%s's registry matches the schema" % rel, not NB.registry_problems(ROOT, entity),
          NB.registry_problems(ROOT, entity))
    for v in e["views"]:
        if v.get("group"):
            check("%s / %s keeps the notes with no value (groupOrder ends in null)" % (rel, v["name"]),
                  v.get("groupOrder") and v["groupOrder"][-1] is None, v.get("groupOrder"))
            check("%s / %s does not repeat the group as a column" % (rel, v["name"]), v["group"][0] not in v["order"])
        if v["type"] == "table" and e.get("identity", "file.name"):
            check("%s / %s starts with the name" % (rel, v["name"]), v["order"][0] == "file.name", v["order"][:1])

goals = NB.REGISTRY["goal"]["views"]
check("Goals opens grouped Open, Achieved, sorted by target",
      goals[0]["group"][0] == "note.status" and goals[0]["groupOrder"][:2] == ["not-achieved", "achieved"]
      and goals[0]["sort"] == [("note.target_date", "ASC")], goals[0])
check("Goals has a Board of cards and a Compact list", [v["type"] for v in goals] == ["table", "cards", "list"])
check("Projects groups Started, Paused, Draft, Finished, Dropped",
      NB.REGISTRY["project"]["views"][0]["groupOrder"][:5] == ["active", "paused", "draft", "done", "dropped"])
check("People opens on Recent, last contact first",
      NB.REGISTRY["person"]["views"][0]["sort"] == [("note.last_contact", "DESC")])
check("long names get room", NB.REGISTRY["goal"]["views"][0]["columnSize"]["file.name"] >= 300)

# the canonical form: what Obsidian changes on a re-save is no change of meaning
old = subprocess.run(["git", "-C", str(ROOT), "show", "565130f:03 My Life/Goals/Goals.base"],
                     capture_output=True, text=True).stdout
resaved = "\n".join(l for l in old.splitlines() if not l.startswith("#")) + "\n"
resaved = re.sub(r"(\n\s+- |property: )note\.([a-z_]+)(?=\n)", r"\1\2", resaved)   # as Obsidian writes it
check("a re-save by Obsidian (no comments, no note.) has the hash of the version without its comments",
      old and NB.canonical_hash(NB.strip_comments(old)) == NB.canonical_hash(resaved))
for name, entity in (("Goals", "goal"), ("Projects", "project")):
    real = (ROOT / ("tests/fixtures/obsidian-saved-%s.base.txt" % name)).read_text()   # saved by Obsidian 1.15.1 itself (two column widths raised since, by hand)
    check("a real Obsidian save of %s.base reads as the shipped version" % name,
          NB.canonical_hash(real) == NB.canonical_hash(NB.strip_comments(NB.render(entity))), NB.canonical(real)[:200])
    check("... and is not mistaken for a change of meaning", real != NB.render(entity))
cur = NB.render("goal")
check("a comment the person changed is a change", NB.canonical_hash(cur.replace("then re-stamp.", "then re-stamp. Mine!"))
      != NB.canonical_hash(cur))
check("a comment the person added is a change", NB.canonical_hash(cur + "# keep my columns\n") != NB.canonical_hash(cur))
check("an inline comment after a value is a change",
      NB.canonical_hash(cur.replace("file.name: 340", "file.name: 340  # wide")) != NB.canonical_hash(cur))
try:
    weird = [NB.canonical("a:\n  1: x\n  b: y\n"), NB.canonical("a: |\n  # mine\n  text\n"), NB.canonical("\tbad"),
             NB.canonical("views:\n  - type: table\n   oops: 1\n"), NB.canonical("")]
    check("canonical() never raises, and a | block is compared as text", weird[1].startswith("raw:") and "# mine" in weird[1])
    dup = cur.replace("    cardSize: 280\n", "    cardSize: 280\n    cardSize: 400\n", 1)
    check("a duplicate key is compared as text, never read as one of its values",
          NB.canonical(dup).startswith("raw:") and NB.canonical_hash(dup) != NB.canonical_hash(cur))
except Exception as exc:
    check("canonical() never raises", False, repr(exc))
schema = NB.gl002_enums(ROOT)
for entity, e in NB.REGISTRY.items():
    for v in e["views"]:
        if v.get("group"):
            field = v["group"][0][5:]
            allowed = schema.get(e["type_value"], {}).get(field)
            check("%s / %s lists every %s value, so no note hides" % (e["base"], v["name"], field),
                  allowed is not None and set(allowed) <= set(v["groupOrder"]), (allowed, v["groupOrder"]))
docs = subprocess.run(["git", "-C", str(ROOT), "show", "565130f:04 Notes/Documents.base"], capture_output=True, text=True).stdout
moved = docs.replace("    image: note.preview_image\n", "") + "    image: note.preview_image\n"   # the cards view is last
check("Obsidian's own key order is the same meaning", docs != moved and NB.canonical_hash(docs) == NB.canonical_hash(moved))
check("a wider column is not", NB.canonical_hash(NB.render("goal")) != NB.canonical_hash(
    NB.render("goal").replace("file.name: 340", "file.name: 400")))
check("a moved column does not", NB.canonical_hash(old) != NB.canonical_hash(old.replace(
    "      - note.status\n      - note.target_date", "      - note.target_date\n      - note.status")))


def run(root, *args):
    r = subprocess.run([sys.executable, "-B", str(root / "_System/Tools/new-base.py"), "--restamp", *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


with tempfile.TemporaryDirectory() as td:
    v = Path(td) / "Vault"
    shutil.copytree(ROOT / "_System", v / "_System")
    for e in NB.REGISTRY.values():
        (v / e["folder"]).mkdir(parents=True, exist_ok=True)
    g, p, pe, tk = (v / "03 My Life/Goals/Goals.base", v / "03 My Life/Projects/Projects.base",
                    v / "05 Contacts/People/People.base", v / "07 Planner/Tasks.base")
    g.write_text(resaved)                                    # an old stamp, re-saved by Obsidian
    p.write_text(subprocess.run(["git", "-C", str(ROOT), "show", "565130f:03 My Life/Projects/Projects.base"],
                                capture_output=True, text=True).stdout)   # an old stamp, as shipped
    mine = (ROOT / "05 Contacts/People/People.base").read_text().replace("        direction: DESC", "        direction: ASC", 1)
    noted = v / "03 My Life/Topics/Topics.base"
    noted.write_text(NB.render("topic").replace("views:\n", "# my own note about these views\nviews:\n"))
    pe.write_text(mine)                                      # the person flipped a sort
    before = {f: f.read_bytes() for f in (g, p, pe, noted)}
    rc, out = run(v, "--dry-run")
    check("a dry run writes nothing", rc == 0 and all(f.read_bytes() == b for f, b in before.items())
          and not tk.exists(), out)
    rc, out = run(v)
    check("the re-saved old Goals is updated", g.read_text() == NB.render("goal"), out)
    check("the old Projects is updated", p.read_text() == NB.render("project"), out)
    check("the person's People stays byte for byte", pe.read_bytes() == before[pe], out)
    check("and is listed as left", "SKIP 05 Contacts/People/People.base" in out, out)
    check("a base with a comment the person wrote stays byte for byte", noted.read_bytes() == before[noted], out)
    check("a missing base is stamped", tk.read_text() == NB.render("task"), out)
    rc, out = run(v)
    check("a second run changes nothing", "updated" not in out and "OK up to date 03 My Life/Goals/Goals.base" in out, out)

print("OK %d cases held" % cases if not fails else "FAIL %d of %d cases" % (fails, cases))
sys.exit(1 if fails else 0)
