#!/usr/bin/env python3
"""test-life-snapshot.py: the fixture suite behind life-snapshot.py.

Builds a throwaway vault in a temp folder, one fixture per rule the script
claims, and asserts the script says what it claims. Every negative control
here is a signal the score must NOT count (a session log, an mtime, a
processed scratchpad counted twice), and the suite fails if the score moves.

Run it with --break-me to prove the suite itself can go red: it asserts the
opposite of one held rule and the run must end in FAIL.

Usage:  test-life-snapshot.py [--break-me]
Exit 0 = every case held. Exit 1 = a case did not.
"""
import datetime
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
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

HERE = Path(__file__).resolve().parent.parent / "_System" / "Tools"
SCRIPT = HERE / "life-snapshot.py"
PY = sys.executable
BREAK = "--break-me" in sys.argv[1:]

_spec = importlib.util.spec_from_file_location("life_snapshot", SCRIPT)
LS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(LS)

# The two writers this suite also covers: the Weekly Goal on a task note and
# the frontmatter setter. Loaded by path for their constants; run as subprocesses for their
# behaviour, the same way life-snapshot.py is.
PW_SCRIPT = HERE / "planner-week.py"
SP_SCRIPT = HERE / "set-property.py"
_pwspec = importlib.util.spec_from_file_location("planner_week", PW_SCRIPT)
PW = importlib.util.module_from_spec(_pwspec)
_pwspec.loader.exec_module(PW)
_spspec = importlib.util.spec_from_file_location("set_property", SP_SCRIPT)
SP = importlib.util.module_from_spec(_spspec)
_spspec.loader.exec_module(SP)

TODAY = datetime.date.today()
fails = []
checks = 0


def check(name, ok, detail=""):
    global checks
    checks += 1
    if ok:
        print("  ok   %s" % name)
    else:
        fails.append("%s: %s" % (name, detail))
        print("  FAIL %s: %s" % (name, detail))


# ---------------------------------------------------------------------------
# PLANTING A SYMLINK IS NOT SOMETHING EVERY PLATFORM LETS US DO
# ---------------------------------------------------------------------------
#
# Six cases below plant a symlink in order to prove that life-snapshot.py
# refuses to follow one. Windows refuses to create one at all for an
# unprivileged shell with Developer Mode off, which is the default, and the
# first of those calls raised OSError 1314 and took the whole fixture suite
# down with it. run-red-tests.py then reported that as a life-snapshot guard
# failure, which is a red pointing at the wrong thing (Conrad Froehling,
# 2026-09-16).
#
# Where nothing can plant a symlink these cases have nothing to measure, so
# they skip BY NAME and the run says how many skipped. A skip is never a green:
# the summary line carries the count either way.
skipped = []
_symlink_why = None


def can_symlink():
    """True when this process may create a symlink here. Probed once, for real."""
    global _symlink_why
    if _symlink_why is None:
        with tempfile.TemporaryDirectory() as _d:
            _t = Path(_d) / "target"
            _t.write_text("x\n", encoding="utf-8")
            try:
                os.symlink(_t, Path(_d) / "link")
                _symlink_why = ""
            except (OSError, NotImplementedError, AttributeError) as exc:
                _symlink_why = ("this platform will not let this process create "
                                "a symlink (%s), so there is nothing to plant "
                                "and the case is skipped on this platform" % exc)
    return not _symlink_why


def skip_symlink_case(name):
    skipped.append(name)
    print("  SKIP %s: %s" % (name, _symlink_why))


def day(offset):
    return (TODAY - datetime.timedelta(days=offset)).isoformat()


def write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def rooms(root, planner=True, scratchpad=True, goals=True, notes=True):
    made = ["03 My Life/Projects",
            "03 My Life/Key Elements",
            "03 My Life/Topics",
            "02 Journal"]
    if goals:
        made.append("03 My Life/Goals")
    if notes:
        made.append("04 Notes")
    if planner:
        made.append("07 Planner/Todoist")
    if scratchpad:
        made.append("01 Daily Notes")
    for d in made:
        (root / d).mkdir(parents=True, exist_ok=True)


def journal(root, offset, slug, front_extra="", body=""):
    d = day(offset)
    y, m = d[:4], d[5:7]
    write(root, "02 Journal/%s/%s/%s-%s.md" % (y, m, d, slug),
          "---\ntype: journal\ndate: %s\n%s---\n%s\n" % (d, front_extra, body))


def run(root, *args):
    return subprocess.run([PY, str(SCRIPT), str(root)] + list(args),
                          capture_output=True, text=True)


def pw(root, *args):
    return subprocess.run([PY, str(PW_SCRIPT)] + list(args)
                          + ["--root", str(root)], capture_output=True, text=True)


def sp(root, *args):
    return subprocess.run([PY, str(SP_SCRIPT)] + list(args)
                          + ["--root", str(root)], capture_output=True, text=True)


def snap(root, *args):
    r = run(root, "--json", *args)
    if r.returncode != 0:
        return None, r
    return json.loads(r.stdout), r


def by_name(items, name):
    for i in items:
        if i["name"] == name:
            return i
    return None

def task(root, title, planned_day=None, weekly_goal=False, status="open", linked_note=None, key=True, eol="\n",
         folder="Manual"):
    """A task note the way ICOR Planner writes one (manualItemText), in 07 Planner/<folder>/."""
    slug = "manual-" + "".join(c for c in title.lower() if c.isalnum())[:20]
    lines = ["---", "type: planner-item", "source: manual", 'external_id: "%s"' % slug, "title: %s" % json.dumps(title),
             "status: %s" % status, "due: null", "priority: 5", "url: null", "tags: []", "source_status: null",
             "planned_day: %s" % (planned_day or "null"), "planned_half: am", "planned_order: 0"]
    if key:
        lines.append("weekly_goal: %s" % ("true" if weekly_goal else "false"))
    lines += ["done_local: false", "linked_note: %s" % (json.dumps(linked_note) if linked_note else "null"),
              "duration_minutes: null", "kind: task", "created_at: 2026-12-01T09:00:00.000Z", "---", "",
              "What it is about.", ""]
    p = root / "07 Planner" / folder / ("%s (%s).md" % (title, slug))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(eol.join(lines).encode("utf-8"))
    return p


with tempfile.TemporaryDirectory() as td:
    TD = Path(td)

    # === case group 1: the attention score ================================
    print("attention")
    V = TD / "attention"
    rooms(V)
    for t in ("Topic A", "Topic B", "Topic C", "Topic D"):
        write(V, "03 My Life/Topics/%s.md" % t,
              "---\ntype: topic\n---\n")
    journal(V, 3, "a-one", "linked_topics: [\"[[Topic A]]\"]\n")
    journal(V, 10, "a-two", "linked_topics: [\"[[Topic A]]\"]\n")
    journal(V, 40, "a-old", "linked_topics: [\"[[Topic A]]\"]\n")
    # one entry naming the same topic five times is ONE event
    journal(V, 3, "a-many", "linked_topics: [\"[[Topic B]]\"]\n",
            "[[Topic B]] [[Topic B]] [[Topic B]] [[Topic B]]\n")
    # negative control: the team's own record is not the user's attention
    write(V, "06 AI Team/AI Team Knowledge/Session Logs/2026/09/log.md",
          "---\ndate: %s\n---\nWorked on [[Topic C]] all day.\n" % day(1))
    # negative control: a touched file is not an attended file
    p = write(V, "03 My Life/Topics/Topic D.md",
              "---\ntype: topic\n---\n")
    os.utime(p, (time.time(), time.time()))

    rep, r = snap(V)
    check("exit 0 on a populated vault", rep is not None, r.stderr)
    tops = {t["name"]: t["attention"] for t in
            [x for x in rep["topics"]["hot"]]} if rep else {}
    a = tops.get("Topic A")
    check("Topic A: 3d and 10d counted, 40d not (n7 1, n14 2, n30 2, score 5)",
          a == {"n7": 1, "n14": 2, "n30": 2, "score": 5,
                "last_seen": day(3)}, str(a))
    b = tops.get("Topic B")
    check("five mentions in one entry are ONE event (n30 1, score 3)",
          b and b["n30"] == 1 and b["score"] == 3, str(b))
    allranked = {t["name"] for t in rep["topics"]["hot"]} if rep else set()
    check("session-log mention scores 0 (Topic C is not ranked hot)",
          "Topic C" not in allranked, str(allranked))
    check("mtime alone scores 0 (Topic D is not ranked hot)",
          "Topic D" not in allranked, str(allranked))
    # three of the four entries are inside the window; the 40-day one is not
    # counted and does not appear in the source count either
    check("sources_counted names the journal only, window respected",
          rep["topics"]["sources_counted"]["journal"] == 3
          and rep["topics"]["sources_counted"]["notes"] == 0,
          str(rep["topics"]["sources_counted"]))

    # === case group 2: the scratchpad is never counted twice ==============
    print("double counting")
    V = TD / "scratchpad"
    rooms(V)
    write(V, "03 My Life/Topics/Topic B.md", "---\ntype: topic\n---\n")
    write(V, "01 Daily Notes/%s.md" % day(2), "thinking about [[Topic B]]\n")
    journal(V, 2, "from-the-pad", "linked_topics: [\"[[Topic B]]\"]\n")
    rep, r = snap(V)
    b = by_name(rep["topics"]["hot"], "Topic B") if rep else None
    # 3.0: nothing stamps a scratchpad any more; a journal entry of the same day naming the same thing is the same
    # moment, so the pair counts once
    check("a scratchpad plus its journal entry of that day is ONE event",
          b and b["attention"]["n30"] == 1 and b["attention"]["score"] == 3,
          str(b))

    V = TD / "scratchpad-raw"
    rooms(V)
    write(V, "03 My Life/Topics/Topic B.md", "---\ntype: topic\n---\n")
    write(V, "01 Daily Notes/%s.md" % day(2), "thinking about [[Topic B]]\n")
    rep, r = snap(V)
    b = by_name(rep["topics"]["hot"], "Topic B") if rep else None
    check("an UNPROCESSED scratchpad is counted while it is raw",
          b and b["attention"]["n30"] == 1, str(b))
    check("sources_counted names the scratchpad",
          rep["topics"]["sources_counted"]["scratchpad"] == 1,
          str(rep["topics"]["sources_counted"]))

    # === case group 3: both value shapes ==================================
    print("link shapes")
    V = TD / "shapes"
    rooms(V)
    write(V, "03 My Life/Topics/scaffold-over-model.md",
          "---\nname: Scaffold over model\n---\n")
    journal(V, 1, "slug-shape", "linked_topics:\n  - scaffold-over-model\n")
    journal(V, 2, "wikilink-shape",
            "linked_topics: [\"[[scaffold-over-model]]\"]\n")
    rep, r = snap(V)
    t = by_name(rep["topics"]["hot"], "Scaffold over model") if rep else None
    check("a slug and a quoted wikilink resolve to the same topic",
          t and t["attention"]["n30"] == 2 and t["attention"]["score"] == 6,
          str(t))

    # === case group 4: focus_rank =========================================
    print("focus")
    V = TD / "focus"
    rooms(V)
    for i, rank in enumerate((1, 2, 3, 3), start=1):
        write(V, "03 My Life/Projects/P%d.md" % i,
              "---\ntype: project\nstatus: active\nfocus_rank: %d\n---\n" % rank)
    rep, r = snap(V)
    ids = [f["id"] for f in rep["findings"]] if rep else []
    check("four ranked projects raise focus_over_max",
          "focus_over_max" in ids, str(ids))
    check("the script reports all four, it does not censor",
          len(rep["projects"]["focus"]) == 4, str(len(rep["projects"]["focus"])))
    check("focus[] is in rank order",
          [p["focus_rank"] for p in rep["projects"]["focus"]] == [1, 2, 3, 3],
          str([p["focus_rank"] for p in rep["projects"]["focus"]]))
    check("a repeated rank raises focus_duplicate_rank",
          "focus_duplicate_rank" in ids, str(ids))
    check("a vault WITH ranks has no focus_rank degraded entry",
          "focus_rank" not in [d["source"] for d in rep["degraded"]],
          str(rep["degraded"]))

    V = TD / "focus-none"
    rooms(V)
    write(V, "03 My Life/Projects/P1.md",
          "---\ntype: project\nstatus: active\n---\n")
    rep, r = snap(V)
    check("no rank anywhere: focus[] empty and degraded names focus_rank",
          rep["projects"]["focus"] == []
          and "focus_rank" in [d["source"] for d in rep["degraded"]],
          str(rep["degraded"]))

    V = TD / "focus-paused"
    rooms(V)
    write(V, "03 My Life/Projects/P1.md",
          "---\ntype: project\nstatus: paused\nfocus_rank: 1\n---\n")
    rep, r = snap(V)
    check("focus_rank_not_active fires on a paused project",
          "focus_rank_not_active" in [f["id"] for f in rep["findings"]],
          str(rep["findings"]))

    # === case group 5: goals ==============================================
    print("goals")
    V = TD / "goals"
    rooms(V)
    write(V, "03 My Life/Goals/Late.md",
          "---\ntype: goal\nstatus: active\ntarget_date: %s\n---\n" % day(30))
    write(V, "03 My Life/Goals/Later.md",
          "---\ntype: goal\nstatus: active\ntarget_date: %s\n---\n" % day(-10))
    write(V, "03 My Life/Goals/Someday.md",
          "---\ntype: goal\nstatus: active\ntarget_date:\n---\n")
    write(V, "03 My Life/Goals/Done.md",
          "---\ntype: goal\nstatus: achieved\n---\n")
    rep, r = snap(V)
    check("a closed goal is not open", len(rep["goals"]["open"]) == 3,
          str([g["name"] for g in rep["goals"]["open"]]))
    check("order is target_date ascending, nulls last",
          [g["name"] for g in rep["goals"]["open"]] == ["Late", "Later", "Someday"],
          str([g["name"] for g in rep["goals"]["open"]]))
    check("an active goal past its target date is a finding",
          "goal_overdue_active" in [f["id"] for f in rep["findings"]],
          str(rep["findings"]))
    check("achieved_90d is empty, never guessed",
          rep["goals"]["achieved_90d"] == [], str(rep["goals"]["achieved_90d"]))

    # === case group 5b: the three carrier shapes (GL-002 v1.52) ===========
    print("goal carriers")
    V = TD / "carriers"
    rooms(V)
    write(V, "03 My Life/Goals/Floor.md",
          "---\ntype: goal\nstatus: active\n"
          "linked_projects:\n  - podcast-relaunch\n"
          "linked_habits:\n  - weekly-cadence\n"
          "linked_workstreams:\n  - WS-013-video-publishing-lifecycle\n"
          "linked_topics:\n  - revenue-growth\n---\n")
    write(V, "03 My Life/Goals/Public.md",
          "---\ntype: goal\nstatus: not-achieved\n"
          "workstreams: [\"[[WS-1002-weekly-review|WS-1002]]\"]\n---\n")
    write(V, "03 My Life/Goals/Plain.md",
          "---\ntype: goal\nstatus: active\n---\n")
    rep, r = snap(V)
    floor = by_name(rep["goals"]["open"], "Floor")
    check("carriers carries the three shapes: projects, habits, workstreams",
          floor is not None
          and sorted(floor["carriers"]) == ["habits", "projects", "workstreams"],
          str(floor and floor["carriers"]))
    check("the private `linked_workstreams` stem is read verbatim",
          floor is not None
          and floor["carriers"]["workstreams"] == ["WS-013-video-publishing-lifecycle"],
          str(floor and floor["carriers"]))
    check("a Topic is never a carrier (negative control)",
          floor is not None
          and "revenue-growth" not in json.dumps(floor["carriers"]),
          str(floor and floor["carriers"]))
    pub = by_name(rep["goals"]["open"], "Public")
    check("the public `workstreams` wikilink shape resolves to the WS stem",
          pub is not None
          and pub["carriers"]["workstreams"] == ["WS-1002-weekly-review"],
          str(pub and pub["carriers"]))
    plain = by_name(rep["goals"]["open"], "Plain")
    check("a goal with no carrier field carries three empty lists, never a missing key",
          plain is not None
          and plain["carriers"] == {"projects": [], "habits": [], "workstreams": []},
          str(plain and plain["carriers"]))

    print("no goals room")
    V = TD / "no-goals"
    rooms(V, goals=False)
    rep, r = snap(V)
    check("a missing Goals room is degraded, not a crash",
          rep is not None and rep["goals"]["open"] == []
          and "goals" in [d["source"] for d in rep["degraded"]],
          (r.stderr or str(rep["degraded"] if rep else None)))
    check("exit 0 with a missing room", r.returncode == 0, str(r.returncode))

    # === case group 6: Weekly Goals and the Highlight of the Day ==========
    # Since 3.0 a Weekly Goal is a task marked `weekly_goal: true` in 07 Planner, up to five a week; the Highlight of
    # the Day is the Weekly Goal planned on today (Tom, 2026-12-03). A week note from before 3.0 is legacy, read only.
    print("weekly goals")
    V = TD / "no-week"
    rooms(V)
    rep, r = snap(V)
    check("no Weekly Goals: weekly_goals.reason is filled",
          rep["weekly_goals"]["reason"] and rep["weekly_goals"]["items"] == [], str(rep["weekly_goals"]))
    check("no Weekly Goals: highlight.reason is filled",
          rep["highlight"]["reason"] and rep["highlight"]["text"] is None, str(rep["highlight"]))
    check("no Weekly Goals is not a degraded source (no week note is needed any more)",
          not {"planner_week", "weekly_goals"} & {d["source"] for d in rep["degraded"]},
          str(rep["degraded"]))
    check("no Weekly Goals: exit is still 0", r.returncode == 0, str(r.returncode))

    V = TD / "week"
    rooms(V)
    y, w, _ = TODAY.isocalendar()
    week_id = "%04d-W%02d" % (y, w)
    monday = TODAY - datetime.timedelta(days=TODAY.weekday())
    other = monday if monday != TODAY else monday + datetime.timedelta(days=1)
    write(V, "03 My Life/Projects/Garden Shed.md", "---\ntype: project\nstatus: active\n---\n")
    write(V, "03 My Life/Habits/Morning walk.md", "---\ntype: habit\nstatus: active\n---\n")
    task(V, "Record episode 3", planned_day=TODAY.isoformat(), weekly_goal=True, linked_note="[[Garden Shed]]")
    task(V, "Venue review call", planned_day=other.isoformat(), weekly_goal=True, status="done",
         linked_note="[[Morning walk]]")
    task(V, "Not a goal", planned_day=TODAY.isoformat())
    task(V, "Next week's goal", planned_day=(monday + datetime.timedelta(days=8)).isoformat(), weekly_goal=True)
    # a week note from before 3.0: read as legacy, never counted as a Weekly Goal
    write(V, "07 Planner/Weeks/%s.md" % week_id,
          "---\ntype: planner-week\nweek: %s\n---\n\n"
          "## Weekly priorities\n%s\n"
          "- [ ] Ship the explainer video\n"
          "- [x] Book the sleep lab follow-up\n"
          "a plain line that is not a priority\n\n"
          "## Daily highlights\n%s\n"
          "| Date | Highlight | Done |\n|---|---|---|\n"
          "| %s | An old highlight | Y |\n"
          % (week_id, LS.PRIORITIES_SENTINEL, LS.HIGHLIGHTS_SENTINEL, TODAY.isoformat()))
    rep, r = snap(V)
    wg = rep["weekly_goals"]
    check("this week's Weekly Goals are the tasks marked weekly_goal in this week: 2, 1 done",
          [i["text"] for i in wg["items"]] == sorted(["Record episode 3", "Venue review call"],
                                                     key=lambda t: (TODAY if t.startswith("Record") else other))
          and wg["done_count"] == 1 and wg["count"] == 2 and wg["limit"] == 5, str(wg))
    check("each Weekly Goal says its day and the project or habit it links to",
          {(i["text"], i["planned_day"], i["linked"], i["linked_type"], i["aligned"]) for i in wg["items"]}
          == {("Record episode 3", TODAY.isoformat(), "Garden Shed", "project", True),
              ("Venue review call", other.isoformat(), "Morning walk", "habit", True)}, str(wg["items"]))
    check("the old priority lines are legacy, read as written, and never Weekly Goals",
          wg["legacy"] and [p["text"] for p in wg["legacy"]["priorities"]]
          == ["Ship the explainer video", "Book the sleep lab follow-up"]
          and wg["legacy"]["note"] == "from before 3.0, read only"
          and wg["legacy"]["highlights"] == [{"date": TODAY.isoformat(), "text": "An old highlight", "done": True}],
          str(wg["legacy"]))
    h = rep["highlight"]
    check("the Highlight of the Day is the Weekly Goal planned on today",
          h["text"] == "Record episode 3" and h["done"] is False and h["path"].startswith("07 Planner/"), str(h))
    check("recent holds the Weekly Goals of earlier days this week",
          h["recent"] == ([{"date": other.isoformat(), "text": "Venue review call", "done": True}] if other < TODAY else []),
          str(h["recent"]))
    check("aligned Weekly Goals raise no finding",
          "weekly_goal_not_linked" not in [f["id"] for f in rep["findings"]], str(rep["findings"]))
    r = run(V, "--brief")
    check("the brief names the Weekly Goals and the Highlight of the Day",
          ("Weekly Goals %s (2 of 5, 1 done)" % week_id) in r.stdout
          and "Highlight of the Day: Record episode 3 (open)" in r.stdout
          and ("From before 3.0: 2 weekly priorities in 07 Planner/Weeks/%s.md (read only)" % week_id) in r.stdout,
          r.stdout)
    check("the brief never calls them priorities any more",
          "Weekly priorities" not in r.stdout and "Daily highlight" not in r.stdout, r.stdout)

    V = TD / "week-over-max"
    rooms(V)
    for i in range(1, 8):
        task(V, "goal %d" % i, planned_day=TODAY.isoformat(), weekly_goal=True)
    rep, r = snap(V)
    ids = [f["id"] for f in rep["findings"]]
    check("more than five Weekly Goals is a finding", "weekly_goals_over_max" in ids, str(ids))
    check("two Weekly Goals on one day is a finding: one per workday", "weekly_goals_same_day" in ids, str(ids))
    check("a Weekly Goal linked to no project or habit is a finding (Align)",
          ids.count("weekly_goal_not_linked") == 7, str(ids))

    # === case group 7: the planner ========================================
    print("planner")
    V = TD / "no-planner"
    rooms(V, planner=False)
    rep, r = snap(V)
    srcs = [d["source"] for d in rep["degraded"]]
    check("a missing 07 Planner is degraded, exit 0",
          r.returncode == 0 and "planner" in srcs, str(srcs))

    V = TD / "planner-unlinked"
    rooms(V)
    write(V, "07 Planner/Todoist/Task.md",
          "---\ntype: planner-item\nstatus: open\nplanned_day: %s\n"
          "weekly_goal: false\n---\n" % TODAY.isoformat())
    rep, r = snap(V)
    check("planner items with no link field raise the planner_link gap",
          "planner_link" in [d["source"] for d in rep["degraded"]],
          str(rep["degraded"]))

    # === case group 8: the empty vault ====================================
    print("empty vault")
    V = TD / "empty"
    rooms(V)
    rep, r = snap(V)
    check("empty vault: exit 0", r.returncode == 0, r.stderr)
    check("empty vault: schema 1", rep and rep["schema"] == 1, str(rep and rep["schema"]))
    check("empty vault: every list is empty",
          rep["goals"]["open"] == [] and rep["projects"]["active"] == []
          and rep["key_elements"] == [] and rep["topics"]["hot"] == [],
          json.dumps({"g": rep["goals"]["open"], "p": rep["projects"]["active"]}))
    check("empty vault: nothing is degraded, the week needs no week note any more",
          [d["source"] for d in rep["degraded"]] == [],
          str(rep["degraded"]))
    check("empty vault: no findings", rep["findings"] == [], str(rep["findings"]))

    # === case group 9: refusals ===========================================
    print("refusals")
    V = TD / "not-a-vault"
    V.mkdir()
    r = run(V, "--json", "--write")
    check("a root without '03 My Life' exits 1", r.returncode == 1,
          str(r.returncode))
    check("and writes no file",
          not (V / ".icor-for-life/scripts/snapshot.json").exists())

    V = TD / "secret"
    rooms(V)
    write(V, "03 My Life/Goals/Ship it.md",
          "---\ntype: goal\nstatus: active\n"
          "name: \"ship with sk-abcdefghijklmnopqrstuvwxyz012345\"\n---\n")
    r = run(V, "--write")
    check("a secret-shaped value refuses the whole write", r.returncode == 1,
          str(r.returncode) + r.stdout)
    check("and says so", "secret-shaped" in (r.stderr + r.stdout), r.stderr)
    check("and no file is left behind",
          not (V / ".icor-for-life/scripts/snapshot.json").exists())
    check("and no temp file is left behind",
          not list((V / ".icor-for-life/scripts").glob("*.tmp"))
          if (V / ".icor-for-life/scripts").is_dir() else True)

    # === case group 10: the write, the brief and staleness ================
    print("write, brief, staleness")
    V = TD / "write"
    rooms(V)
    write(V, "03 My Life/Goals/Run a marathon.md",
          "---\ntype: goal\nstatus: not-achieved\nkey_elements: [\"[[Health]]\"]\n---\n")
    write(V, "03 My Life/Key Elements/Health.md",
          "---\ntype: key-element\n---\n")
    r = run(V, "--write")
    dest = V / ".icor-for-life/scripts/snapshot.json"
    check("--write writes the file", dest.is_file(), r.stderr)
    written = json.loads(dest.read_text(encoding="utf-8"))
    check("the written file carries schema, generated_at, degraded, findings",
          all(k in written for k in ("schema", "generated_at", "degraded",
                                     "findings")), str(sorted(written)))
    check("the public `not-achieved` status counts as an open goal",
          len(written["goals"]["open"]) == 1, str(written["goals"]["open"]))
    check("the public `key_elements` wikilink shape resolves to the key element",
          written["key_elements"][0]["open_goals"] == 1,
          str(written["key_elements"]))
    r = run(V, "--brief")
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    check("--brief is short enough to read (<= 25 lines)",
          0 < len(lines) <= 25, str(len(lines)))
    check("--brief names the six answers",
          all(k in r.stdout for k in ("Goals (", "Focus (", "Weekly Goals",
                                      "Highlight of the Day", "Key elements (",
                                      "Hot topics")), r.stdout)
    check("--brief says whether it is fresh or stale",
          "(fresh)" in r.stdout or "(stale)" in r.stdout, r.stdout)

    fresh = dict(written)
    fresh["generated_at"] = datetime.datetime.now(datetime.timezone.utc) \
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    fresh["generated_local_date"] = TODAY.isoformat()
    check("a snapshot written just now is not stale", not LS.is_stale(fresh))
    old = dict(fresh)
    old["generated_at"] = (datetime.datetime.now(datetime.timezone.utc)
                           - datetime.timedelta(days=1)) \
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    old["generated_local_date"] = day(1)
    check("a snapshot backdated by a day is stale", LS.is_stale(old))
    broken = dict(fresh)
    broken["generated_at"] = "not a date"
    check("a snapshot whose stamp cannot be read is stale, never fresh",
          LS.is_stale(broken))

    # === case group 11: one reader, not two ===============================
    print("reader parity")
    if (HERE / "check-quality.py").is_file():
        check("the shared readers are imported from check-quality.py",
              LS.READER_SOURCE == "check-quality.py", LS.READER_SOURCE)
        sample = "---\nname: x\ntopics: [\"[[A]]\", b]\n---\nbody [[C|alias]]\n"
        f1, b1 = LS.split_front(sample)
        f2, b2 = LS._fb_split_front(sample)
        check("imported and fallback split_front agree", (f1, b1) == (f2, b2))
        check("imported and fallback parse_front agree",
              LS.parse_front(f1) == LS._fb_parse_front(f2))
        check("imported and fallback link_name agree",
              LS.link_name("[[C|alias]]") == LS._fb_link_name("[[C|alias]]")
              == "C")
    else:
        check("no check-quality.py here, so the fallback readers run",
              LS.READER_SOURCE == "built-in fallback", LS.READER_SOURCE)


    # === case group 12: the secret scan, one red case per family =========
    # Vex F1, 2026-09-15. Every sample is ASSEMBLED AT RUNTIME from pieces,
    # so this file never carries a secret-shaped string of its own and the
    # outbound guard has nothing to fire on. Each case is a RED control:
    # the writer must refuse, exit 1, and write no file.
    print("secret scan")
    A = "A" * 40
    D = "7" * 9
    samples = {
        "jwt":                       "ey" + "J" + A[:12] + "." + A[:12] + "." + A[:12],
        "supabase_secret":           "sb" + "_secret_" + A[:24],
        "resend_key":                "re" + "_" + A[:8] + "_" + A[:24],
        "openai_key":                "sk" + "-" + A[:30],
        "anthropic_key":             "sk" + "-ant-" + A[:30],
        "github_token":              "gh" + "p_" + A[:36],
        "slack_token":               "xo" + "xb-" + A[:20],
        "stripe_key":                "sk" + "_live_" + A[:26],
        "telegram_token":            D + ":" + A[:36],
        "google_refresh":            "1" + "//" + A[:30],
        "pg_dsn_password":           "postgres" + "://user:" + A[:12] + "@host/db",
        "private_key_block":         "-----BEGIN " + "PRIVATE KEY-----",
        "aws_access_key_id":         "AK" + "IA" + "B" * 16,
        "bearer_header":             "Bear" + "er " + A[:30],
        "generic_secret_assignment": "SOME" + "_API_KEY" + "=" + A[:24],
    }
    families = [n for n, _rx in LS.SECRET_SHAPES]
    check("the scan carries every write-guard family",
          all(f in families for f in
              ("jwt", "supabase_secret", "resend_key", "resend_key_ctx",
               "openai_key", "anthropic_key", "github_token", "slack_token",
               "stripe_key", "telegram_token", "google_refresh",
               "pg_dsn_password", "private_key_block",
               "generic_secret_assignment")), str(families))
    for family, sample in samples.items():
        check("unit: %s is recognised" % family,
              family in LS.secret_findings(sample),
              str(LS.secret_findings(sample)))

    y, w, _ = TODAY.isocalendar()
    week_id = "%04d-W%02d" % (y, w)
    for family, sample in sorted(samples.items()):
        V = TD / ("secret-" + family)
        rooms(V)
        # the likeliest real paste: a checklist line in the week note
        write(V, "07 Planner/Weeks/%s.md" % week_id,
              "---\ntype: planner-week\nweek: %s\n---\n\n"
              "## Weekly priorities\n%s\n- [ ] rotate %s\n"
              % (week_id, LS.PRIORITIES_SENTINEL, sample))
        r = run(V, "--write")
        wrote = (V / ".icor-for-life/scripts/snapshot.json").exists()
        check("end to end: %s in a priority line refuses and writes nothing"
              % family, r.returncode == 1 and not wrote,
              "exit %s, wrote %s" % (r.returncode, wrote))
        check("end to end: %s refusal names the family, never the value"
              % family, family in r.stderr and sample not in r.stderr,
              r.stderr)

    check("the three writers carry the SAME pattern list",
          [n for n, _ in LS.SECRET_SHAPES] == [n for n, _ in PW.SECRET_SHAPES]
          == [n for n, _ in SP.SECRET_SHAPES],
          "life-snapshot %d, planner-week %d, set-property %d"
          % (len(LS.SECRET_SHAPES), len(PW.SECRET_SHAPES),
             len(SP.SECRET_SHAPES)))

    # === case group 13: the write path stays inside the vault ============
    # Vex F2 and F6.
    print("write path")
    outside = TD / "outside"
    outside.mkdir(exist_ok=True)

    if not can_symlink():
        skip_symlink_case("G: a planted snapshot.json.tmp symlink does not "
                          "overwrite its target")
    else:
        V = TD / "symlink-tmp"
        rooms(V)
        victim = outside / "victim-tmp.txt"
        victim.write_text("untouched\n", encoding="utf-8")
        (V / ".icor-for-life/scripts").mkdir(parents=True, exist_ok=True)
        os.symlink(victim, V / ".icor-for-life/scripts/snapshot.json.tmp")
        r = run(V, "--write")
        check("G: a planted snapshot.json.tmp symlink does not overwrite its target",
              victim.read_text(encoding="utf-8") == "untouched\n",
              victim.read_text(encoding="utf-8")[:40])

    if not can_symlink():
        skip_symlink_case("H: a symlinked scripts/ folder refuses, exit 1")
    else:
        V = TD / "symlink-dir"
        rooms(V)
        elsewhere = outside / "elsewhere"
        elsewhere.mkdir(exist_ok=True)
        (V / ".icor-for-life").mkdir(parents=True, exist_ok=True)
        os.symlink(elsewhere, V / ".icor-for-life/scripts")
        r = run(V, "--write")
        check("H: a symlinked scripts/ folder refuses, exit 1",
              r.returncode == 1, "exit %s: %s" % (r.returncode, r.stderr))
        check("H: nothing was written outside the vault",
              not (elsewhere / "snapshot.json").exists(),
              str(list(elsewhere.iterdir())))

    V = TD / "replace-fails"
    rooms(V)
    (V / ".icor-for-life/scripts/snapshot.json").mkdir(parents=True,
                                                       exist_ok=True)
    r = run(V, "--write")
    leftovers = [f.name for f in (V / ".icor-for-life/scripts").iterdir()
                 if f.name.endswith(".tmp")]
    check("I: a failed swap exits 1", r.returncode == 1, r.stderr)
    check("I: a failed swap leaves no .tmp behind", leftovers == [],
          str(leftovers))

    V = TD / "write-ok"
    rooms(V)
    r = run(V, "--write")
    check("the ordinary write still lands", r.returncode == 0 and
          (V / ".icor-for-life/scripts/snapshot.json").is_file(), r.stderr)

    # === case group 14: VERSION is validated, not copied =================
    # Vex F3.
    print("scaffold_version")
    V = TD / "version-good"
    rooms(V)
    write(V, ".icor-for-life/VERSION", "1.24.1\n")
    rep, _r = snap(V)
    check("a semver VERSION is carried through",
          rep["scaffold_version"] == "1.24.1", str(rep["scaffold_version"]))

    V = TD / "version-junk"
    rooms(V)
    write(V, ".icor-for-life/VERSION",
          "SOME" + "_API_TOKEN" + "=" + "B" * 30 + "\nsecond line\n")
    rep, r = snap(V)
    check("E: a VERSION that is not a version becomes `unknown`",
          rep is not None and rep["scaffold_version"] == "unknown",
          str(rep["scaffold_version"]) if rep else r.stderr)
    check("E: and the reason is in degraded",
          "scaffold_version" in [d["source"] for d in rep["degraded"]],
          str(rep["degraded"]))

    if not can_symlink():
        skip_symlink_case("F: a symlinked VERSION is never read")
    else:
        V = TD / "version-symlink"
        rooms(V)
        target = outside / "some-file.txt"
        target.write_text("9.9.9\n", encoding="utf-8")
        (V / ".icor-for-life").mkdir(parents=True, exist_ok=True)
        os.symlink(target, V / ".icor-for-life/VERSION")
        rep, _r = snap(V)
        check("F: a symlinked VERSION is never read",
              rep["scaffold_version"] == "unknown", str(rep["scaffold_version"]))

    # === case group 15: planner-week.py, Weekly Goals on the Planner's task notes ===
    # It sets or clears ONE frontmatter line, `weekly_goal`, on one task note in 07 Planner, the way ICOR Planner
    # writes it; `show` reads the week. Nothing writes a week note any more (Tom, 2026-12-03).
    print("planner-week.py")
    V = TD / "pw"
    rooms(V)
    write(V, "03 My Life/Projects/Garden Shed.md", "---\ntype: project\nstatus: active\n---\n")
    write(V, "03 My Life/Habits/Morning walk.md", "---\ntype: habit\nstatus: active\n---\n")
    write(V, "04 Notes/Loose idea.md", "---\ntype: idea\n---\n")
    monday = TODAY - datetime.timedelta(days=TODAY.weekday())
    wd = [(monday + datetime.timedelta(days=i)).isoformat() for i in range(7)]

    def tree(root):
        return sorted(str(q.relative_to(root)) for q in root.rglob("*"))

    def bytes_of(root):
        return {str(q.relative_to(root)): q.read_bytes() for q in root.rglob("*") if q.is_file()}

    # show: read-only, on the allow-list, on a folder with no Weekly Goals and no week note
    before_tree = tree(V)
    r = pw(V, "show")
    check("show with no Weekly Goals exits 0 and says 0 of 5",
          r.returncode == 0 and r.stdout.startswith(week_id) and "Weekly Goals: 0 of 5" in r.stdout
          and ("Highlight of the Day (%s): none" % TODAY.isoformat()) in r.stdout, r.stdout + r.stderr)
    check("show creates nothing, not even the Weeks folder", tree(V) == before_tree,
          sorted(set(tree(V)) - set(before_tree)))

    t1 = task(V, "Record episode 3", planned_day=TODAY.isoformat(), linked_note="[[Garden Shed]]")
    t2 = task(V, "Walk five kilometres", planned_day=wd[0] if wd[0] != TODAY.isoformat() else wd[1],
              linked_note="[[Morning walk]]")
    t3 = task(V, "Ship the draft", planned_day=wd[4], linked_note=None)
    t4 = task(V, "Sketch the idea", planned_day=wd[2], linked_note="[[Loose idea]]")
    t5 = task(V, "Book the venue", key=False)                       # an older note with no weekly_goal key
    t6 = task(V, "Call the plumber", planned_day=wd[3], linked_note="[[Garden Shed]]")
    t7 = task(V, "Sixth one", planned_day=wd[5], linked_note="[[Garden Shed]]")

    # set-goal: exactly one line changes, to what the Planner writes
    before = t1.read_bytes()
    r = pw(V, "set-goal", "Record episode 3")
    after = t1.read_bytes()
    check("set-goal by title says OK, 1 of 5",
          r.returncode == 0 and ("OK a Weekly Goal in %s (1 of 5): Record episode 3" % week_id) in r.stdout,
          r.stdout + r.stderr)
    check("set-goal writes `weekly_goal: true`, the Planner's own line",
          b"\nweekly_goal: true\n" in after and b"weekly_goal: false" not in after, after.decode())
    check("set-goal changes that one line and no other byte",
          before.replace(b"weekly_goal: false", b"weekly_goal: true") == after, after.decode())
    check("a task linked to a project gets no Align warning", "WARN" not in r.stdout, r.stdout)
    r = pw(V, "set-goal", str(t1.relative_to(V)))
    check("set-goal by path on a Weekly Goal is OK and writes nothing",
          r.returncode == 0 and "OK already a Weekly Goal" in r.stdout and t1.read_bytes() == after, r.stdout + r.stderr)

    r = pw(V, "set-goal", "walk five")
    check("a task linked to a habit is aligned too", r.returncode == 0 and "WARN" not in r.stdout, r.stdout + r.stderr)
    r = pw(V, "set-goal", "Ship the draft")
    check("a task linked to nothing is set, with the unlinked warning",
          r.returncode == 0 and "WARN it links to no project or habit" in r.stdout
          and b"weekly_goal: true" in t3.read_bytes(), r.stdout + r.stderr)
    r = pw(V, "set-goal", "Sketch the idea")
    check("a task linked to a note that is no project or habit warns too",
          r.returncode == 0 and "WARN it links to Loose idea, which is not a project or habit" in r.stdout, r.stdout)
    body5 = t5.read_bytes()
    r = pw(V, "set-goal", "Book the venue")
    txt5 = t5.read_text(encoding="utf-8")
    check("a note without the key gets one line at the end of its frontmatter",
          r.returncode == 0 and "\nweekly_goal: true\n---\n" in txt5
          and t5.read_bytes().replace(b"weekly_goal: true\n", b"", 1) == body5, txt5)
    check("a task with no day yet is set, with the warning to plan it",
          "WARN it is not planned on a day yet" in r.stdout and ("(5 of 5)" in r.stdout), r.stdout)

    # the limit: five a week, one per workday
    before7 = t7.read_bytes()
    r = pw(V, "set-goal", "Sixth one")
    check("a sixth Weekly Goal is refused, exit 1, nothing written",
          r.returncode == 1 and "has 5 Weekly Goals already" in r.stderr and t7.read_bytes() == before7,
          r.stdout + r.stderr)
    r = pw(V, "set-goal", "Sixth one", "--force")
    check("--force lets the sixth in, and says it is more than one per workday",
          r.returncode == 0 and b"weekly_goal: true" in t7.read_bytes() and "WARN" in r.stdout
          and "more than one per workday" in r.stdout, r.stdout + r.stderr)

    # clear-goal
    r = pw(V, "clear-goal", "Sixth one")
    check("clear-goal writes `weekly_goal: false`, the line the Planner writes, and only that",
          r.returncode == 0 and "OK no longer a Weekly Goal: Sixth one" in r.stdout and t7.read_bytes() == before7,
          r.stdout + r.stderr)
    r = pw(V, "clear-goal", "Sixth one")
    check("clear-goal on a task that is no Weekly Goal is OK and writes nothing",
          r.returncode == 0 and "OK already not a Weekly Goal" in r.stdout and t7.read_bytes() == before7, r.stdout)

    # show reads what set-goal wrote
    r = pw(V, "show")
    out = r.stdout
    check("show counts the week's Weekly Goals against five", "Weekly Goals: 5 of 5" in out, out)
    check("show gives each its day, its title and the project or habit it links to",
          ("Record episode 3  -> Garden Shed (project)" in out) and ("Walk five kilometres  -> Morning walk (habit)" in out)
          and ("Ship the draft  -> not linked" in out) and ("Sketch the idea  -> not linked (Loose idea is not a project or habit)" in out)
          and ("not planned on a day yet  Book the venue" in out), out)
    check("show names today's Highlight: the Weekly Goal planned on today",
          ("Highlight of the Day (%s): Record episode 3" % TODAY.isoformat()) in out, out)
    t1.write_bytes(t1.read_bytes().replace(b"status: open", b"status: done"))
    out = pw(V, "show").stdout
    check("show marks a done Weekly Goal and a done Highlight",
          "[x] %s %s  Record episode 3" % (TODAY.strftime("%a"), TODAY.isoformat()) in out
          and ("Highlight of the Day (%s): Record episode 3 (done)" % TODAY.isoformat()) in out, out)
    rep, _r = snap(V)
    check("life-snapshot reads what planner-week wrote",
          rep["weekly_goals"]["count"] == 5 and rep["weekly_goals"]["done_count"] == 1
          and rep["highlight"]["text"] == "Record episode 3" and rep["highlight"]["done"] is True
          and sum(1 for f in rep["findings"] if f["id"] == "weekly_goal_not_linked") == 3, str(rep["weekly_goals"]))

    # what the tool refuses
    r = pw(V, "set-goal", "04 Notes/Loose idea.md")
    check("a note outside 07 Planner is refused", r.returncode == 1 and "is not in 07 Planner/" in r.stderr, r.stderr)
    write(V, "07 Planner/README.md", "---\ntype: folder-readme\n---\nThe Planner's folder.\n")
    r = pw(V, "set-goal", "07 Planner/README.md")
    check("a note in 07 Planner that is no task is refused", r.returncode == 1 and "is not a task" in r.stderr, r.stderr)
    task(V, "Ship the draft v2", planned_day=wd[4])
    r = pw(V, "set-goal", "ship the")
    check("words that match two open tasks are refused, with both paths",
          r.returncode == 1 and "matches 2 tasks" in r.stderr, r.stderr)
    r = pw(V, "set-goal", "no such task at all")
    check("words that match no task are refused", r.returncode == 1 and "no task" in r.stderr, r.stderr)
    snapshot_bytes = bytes_of(V)
    for gone in ("ensure", "add-priority", "done-priority", "set-highlight", "mark-highlight"):
        r = pw(V, gone, "x")
        check("`%s` is gone since 3.0: exit 1, nothing written" % gone,
              r.returncode == 1 and "gone since 3.0" in r.stderr and bytes_of(V) == snapshot_bytes, r.stderr)

    # a CRLF task note stays CRLF
    tc = task(V, "A CRLF task", planned_day=wd[6], eol="\r\n", folder="Todoist")
    pw(V, "clear-goal", "Walk five kilometres")
    r = pw(V, "set-goal", "A CRLF task")
    raw = tc.read_bytes()
    check("CRLF: set-goal writes `weekly_goal: true` and not one lone LF",
          r.returncode == 0 and b"\r\nweekly_goal: true\r\n" in raw and raw.count(b"\n") == raw.count(b"\r\n"),
          repr(raw[:200]) + r.stdout + r.stderr)

    # the week note from before 3.0: shown as legacy, never written
    note = V / "07 Planner/Weeks" / ("%s.md" % week_id)
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text("---\ntype: planner-week\nweek: %s\n---\n\n"
                    "## Weekly priorities\n%s\n- [x] An old priority\n- [ ] rotate %s\n"
                    "a plain line that is not a priority\n\n"
                    "## Daily highlights\n%s\n| Date | Highlight | Done |\n|---|---|---|\n| %s | An old highlight | Y |\n"
                    % (week_id, PW.PRIORITIES_SENTINEL, "sk" + "_live_" + "C" * 26, PW.HIGHLIGHTS_SENTINEL,
                       TODAY.isoformat()), encoding="utf-8")
    week_before = note.read_bytes()
    out = pw(V, "show").stdout
    check("show lists an old week note's lines as from before 3.0",
          ("from before 3.0 (07 Planner/Weeks/%s.md, read only):" % week_id) in out
          and "priority [x] An old priority" in out
          and ("highlight %s  An old highlight  Y" % TODAY.isoformat()) in out
          and "a plain line" not in out, out)
    check("show never prints a secret-shaped old line", "sk_live_" not in out and "secret-shaped" in out, out)
    pw(V, "set-goal", "Sixth one", "--force")
    pw(V, "clear-goal", "Sixth one")
    check("nothing writes the week note any more", note.read_bytes() == week_before)

    # === case group 16: set-property.py, the closed set ==================
    print("set-property.py")
    V = TD / "sp"
    rooms(V)
    proj = write(V, "03 My Life/Projects/Alpha.md",
                 "---\ntype: project\nstatus: active\ngoal: \"[[G]]\"\n---\nbody\n")
    r = sp(V, str(proj), "focus_rank", "1")
    check("focus_rank 1 is written",
          r.returncode == 0 and "focus_rank: 1" in proj.read_text(encoding="utf-8"),
          r.stderr + proj.read_text(encoding="utf-8"))
    r = sp(V, str(proj), "focus_rank", "4")
    check("focus_rank 4 is refused, and the note is unchanged",
          r.returncode == 1 and "focus_rank: 1" in proj.read_text(encoding="utf-8"),
          r.stderr)
    r = sp(V, str(proj), "focus_rank", "0")
    check("focus_rank 0 is refused: absence is how a project leaves focus",
          r.returncode == 1, r.stderr)
    r = sp(V, str(proj), "focus_rank", "2")
    check("an existing focus_rank is replaced in place, once",
          proj.read_text(encoding="utf-8").count("focus_rank:") == 1
          and "focus_rank: 2" in proj.read_text(encoding="utf-8"),
          proj.read_text(encoding="utf-8"))
    check("the body is untouched", proj.read_text(encoding="utf-8").endswith("body\n"),
          proj.read_text(encoding="utf-8"))
    r = sp(V, str(proj), "focus_rank", "--unset")
    check("--unset removes the line",
          "focus_rank" not in proj.read_text(encoding="utf-8"), r.stderr)
    r = sp(V, str(proj), "external_id", "123456")
    check("a source-owned field is refused", r.returncode == 1, r.stderr)
    r = sp(V, str(proj), "focus_rank", "1", "--dry")
    check("--dry writes nothing",
          "focus_rank" not in proj.read_text(encoding="utf-8"), r.stdout)

    crlf_proj = V / "03 My Life/Projects/Beta.md"
    crlf_proj.write_bytes(b"---\r\ntype: project\r\nstatus: active\r\n---\r\nbody\r\n")
    sp(V, str(crlf_proj), "focus_rank", "3")
    raw = crlf_proj.read_bytes()
    check("set-property preserves CRLF byte for byte",
          raw.count(b"\n") == raw.count(b"\r\n") and b"focus_rank: 3" in raw,
          str(raw))


    # === case group 17: the two LOW follow-ups ===========================
    # Vex F5 and the temp-file leak on the dest-symlink refusal.
    print("symlinked notes and the refusal path")
    if not can_symlink():
        skip_symlink_case("F5: a symlinked note in a room is never read")
        skip_symlink_case("F5: a symlinked journal entry is not counted as today's")
        skip_symlink_case("a symlinked destination refuses, exit 1")
    else:
        V = TD / "symlink-note"
        rooms(V)
        smuggled = outside / "smuggled-goal.md"
        smuggled.write_text("---\ntype: goal\nname: Text from outside the vault\n"
                            "status: not-achieved\n---\nbody\n", encoding="utf-8")
        os.symlink(smuggled, V / "03 My Life/Goals/Innocent.md")
        write(V, "03 My Life/Goals/Real.md",
              "---\ntype: goal\nname: A real goal\nstatus: not-achieved\n---\n")
        rep, r = snap(V)
        names = [g["name"] for g in rep["goals"]["open"]]
        check("F5: a symlinked note in a room is never read",
              names == ["A real goal"], str(names))
        check("F5: and its text reaches neither the JSON nor the brief",
              "outside the vault" not in json.dumps(rep), "it did")

        V = TD / "symlink-journal"
        rooms(V)
        d = TODAY.isoformat()
        month = V / "02 Journal" / d[:4] / d[5:7]
        month.mkdir(parents=True, exist_ok=True)
        os.symlink(smuggled, month / ("%s-smuggled.md" % d))
        rep, r = snap(V)
        check("F5: a symlinked journal entry is not counted as today's",
              rep["today"]["journal_entries"] == [],
              str(rep["today"]["journal_entries"]))

        V = TD / "dest-symlink"
        rooms(V)
        victim = outside / "victim-dest.txt"
        victim.write_text("untouched\n", encoding="utf-8")
        (V / ".icor-for-life/scripts").mkdir(parents=True, exist_ok=True)
        os.symlink(victim, V / ".icor-for-life/scripts/snapshot.json")
        r = run(V, "--write")
        leftovers = [f.name for f in (V / ".icor-for-life/scripts").iterdir()
                     if f.name.endswith(".tmp")]
        check("a symlinked destination refuses, exit 1", r.returncode == 1, r.stderr)
        check("and the target is untouched",
              victim.read_text(encoding="utf-8") == "untouched\n",
              victim.read_text(encoding="utf-8")[:40])
        check("and the refusal leaves no .tmp behind", leftovers == [],
              str(leftovers))

    # === a goal's carriers as 3.0 writes them: the project names its goal, the habit its goals (2026-12-02) =====
    print("carriers")
    V = TD / "carriers"
    rooms(V)
    write(V, "03 My Life/Goals/Run a marathon.md", "---\ntype: goal\nstatus: not-achieved\nkey_elements: [\"[[Health]]\"]\n---\n")
    write(V, "03 My Life/Goals/Learn Spanish.md", "---\ntype: goal\nstatus: not-achieved\n---\n")
    write(V, "03 My Life/Projects/Spring training.md", "---\ntype: project\nstatus: active\ngoal: \"[[Run a marathon]]\"\n---\n")
    write(V, "03 My Life/Projects/Old plan.md", "---\ntype: project\nstatus: dropped\ngoal: \"[[Run a marathon]]\"\n---\n")
    write(V, "03 My Life/Habits/Morning run.md", "---\ntype: habit\nstatus: active\ngoals: [\"[[Run a marathon]]\"]\n---\n")
    write(V, "03 My Life/Habits/Stretching.md", "---\ntype: habit\nstatus: abandoned\ngoals: [\"[[Run a marathon]]\"]\n---\n")
    write(V, "03 My Life/Projects/Someday plan.md", "---\ntype: project\nstatus: draft\ngoal: \"[[Run a marathon]]\"\nfocus_rank: 2\n---\n")
    rep, r = snap(V)
    g = {x["name"]: x["carriers"] for x in rep["goals"]["open"]} if rep else {}
    check("an open project that names the goal carries it; a dropped one does not",
          g.get("Run a marathon", {}).get("projects") == ["Spring training"], str(g))
    check("an active habit that names the goal carries it; an abandoned one does not",
          g.get("Run a marathon", {}).get("habits") == ["Morning run"], str(g))
    check("a draft project carries no goal, is not active, and a focus_rank on it is a finding",
          rep and "Someday plan" not in g.get("Run a marathon", {}).get("projects", [])
          and "Someday plan" not in [p["name"] for p in rep["projects"]["active"]]
          and any(f.get("id", f.get("code")) == "focus_rank_not_active" or "focus_rank_not_active" in json.dumps(f) for f in rep.get("findings", [])),
          json.dumps(rep.get("findings") if rep else None)[:400])
    check("a goal nothing names is carried by nothing",
          g.get("Learn Spanish") == {"projects": [], "habits": [], "workstreams": []}, str(g))

    # === the Topics in focus for the quarter (skill quarterly-review, 2026-12-02) =========================
    print("topics in focus")
    V = TD / "in-focus"
    rooms(V)
    write(V, "03 My Life/Topics/Running.md", "---\ntype: topic\nin_focus: true\n---\n")
    write(V, "03 My Life/Topics/Cooking.md", "---\ntype: topic\nin_focus: false\n---\n")
    write(V, "03 My Life/Topics/Gardening.md", "---\ntype: topic\n---\n")
    rep, r = snap(V)
    tif = [t["name"] for t in rep["topics"]["in_focus"]] if rep else None
    check("a topic with in_focus: true is in focus; false or missing is not", tif == ["Running"], str(tif))
    r = run(V, "--brief")
    check("the brief names the Topics in focus", "Topics in focus this quarter: Running" in r.stdout, r.stdout)
    for t in ("Cooking", "Gardening", "Reading"):
        write(V, "03 My Life/Topics/%s.md" % t, "---\ntype: topic\nin_focus: true\n---\n")
    rep, r = snap(V)
    check("four in focus: all reported, and a finding says at most three",
          rep and len(rep["topics"]["in_focus"]) == 4
          and any(f["id"] == "topics_in_focus_over_max" for f in rep["findings"]), str(rep and rep["findings"]))
    V = TD / "no-focus"
    rooms(V)
    write(V, "03 My Life/Topics/Running.md", "---\ntype: topic\n---\n")
    r = run(V, "--brief")
    check("none chosen: the brief points at the quarterly review", "none chosen (skill quarterly-review)" in r.stdout, r.stdout)

    # === a habit's check-ins: the Check-ins table at the end of its note (Tom, 2026-12-03) ========================
    print("habit check-ins")
    V = TD / "checkins"
    rooms(V)
    monday = TODAY - datetime.timedelta(days=TODAY.weekday())
    write(V, "03 My Life/Habits/Morning walk.md",
          "---\ntype: habit\nstatus: active\ncadence: daily\n---\nWhy.\n\n## Check-ins\n<!-- habit-log: schema=streak -->\n\n"
          "| Date | Y/N | Note |\n| --- | --- | --- |\n| %s | Y | felt great |\n| %s | N |  |\n| %s | Y |  |\n"
          % (day(0), day(1), day(9)))
    # a folder not migrated yet: the old log in 07 Planner/Habits still counts, the note's own row winning a date
    write(V, "03 My Life/Habits/Read.md", "---\ntype: habit\nstatus: active\n---\n")
    write(V, "07 Planner/Habits/Read log.md",
          "---\ntype: habit-log\nhabit: \"[[Read]]\"\n---\n## Log\n<!-- habit-log: schema=streak -->\n| Date | Y/N | Note |\n|---|---|---|\n"
          "| %s | Y | |\n| %s | Y | |\n" % (day(2), day(3)))
    write(V, "03 My Life/Habits/Old.md", "---\ntype: habit\nstatus: abandoned\n---\n")
    rep, r = snap(V)
    hb = {h["name"]: h for h in rep["habits"]["active"]} if rep else {}
    check("the snapshot lists the active habits only", sorted(hb) == ["Morning walk", "Read"], str(hb))
    check("check-ins are read from the habit note: last done today, 1 of the last 7 days",
          hb.get("Morning walk", {}).get("last_done") == day(0) and hb.get("Morning walk", {}).get("done_7d") == 1
          and hb.get("Morning walk", {}).get("check_ins") == 3, str(hb.get("Morning walk")))
    check("and from an old log while one is left", hb.get("Read", {}).get("last_done") == day(2)
          and hb.get("Read", {}).get("done_7d") == 2, str(hb.get("Read")))
    check("a check-in's note never reaches the snapshot", rep is not None and "felt great" not in json.dumps(rep))
    check("the old log is a finding: move into the habit note",
          rep is not None and any(f["id"] == "habit_log_left" and f["path"] == "07 Planner/Habits/Read log.md"
                                  and f["action"].startswith("Move into the habit note") for f in rep["findings"]),
          json.dumps(rep and rep["findings"])[:400])
    r = run(V, "--brief")
    check("the brief names the habits and their last check-in",
          "Habits (2 active): Morning walk (last done %s, 1 of the last 7 days)" % day(0) in r.stdout, r.stdout)
    r = pw(V, "show")
    want = ["·"] * 7
    want[TODAY.weekday()] = "Y"
    if TODAY.weekday() >= 1:
        want[TODAY.weekday() - 1] = "N"
    check("planner-week show lists the week's check-ins from the habit note",
          "habits, Monday to Sunday:" in r.stdout and ("    %s  Morning walk" % " ".join(want)) in r.stdout, r.stdout)
    check("planner-week show still creates nothing", not (V / "07 Planner/Weeks").exists())

    if BREAK:
        check("DELIBERATE: a session-log mention must score (it must not)",
              "Topic C" in allranked, "the suite is proving it can go red")

print()
if fails:
    print("FAIL %d of %d cases" % (len(fails), checks), file=sys.stderr)
    for f in fails:
        print("  " + f, file=sys.stderr)
    sys.exit(1)
# The skip count rides on the summary line, never off it: a run that could not
# plant a symlink proved six fewer things and has to say so where the result is
# read, not only where it happened.
print("OK %d cases held%s"
      % (checks, ", %d skipped (%s)" % (len(skipped), _symlink_why)
         if skipped else ""))
sys.exit(0)
