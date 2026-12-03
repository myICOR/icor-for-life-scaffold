---
name: quarterly-review
description: Run the ICOR quarterly review in the person's ICOR for Life folder - each goal anchored in its Key Element and carried by a project or a habit, up to three Topics in focus for the quarter, Topics retired or promoted, and one review note. Use when they say "quarterly review", "plan my quarter", "which topics should I focus on?", or when a new quarter starts.
---
# Quarterly review

Forty-five minutes, once a quarter (the first week of January, April, July and October), with the person. The weekly review keeps the week moving; this one checks the direction. Ask, do not decide for them.

1. **Where they stand**: `python3 _System/Tools/life-snapshot.py --json`. Read the last quarterly review in `09 AI/Reviews/` (`YYYY-Qn.md`) and the weekly reviews since, headlines only.
2. **Each open goal, one at a time** (`goals.open` in the snapshot):
   - **Anchored**: a goal sits in one Key Element (`key_elements`). None: ask which one and set it with `python3 _System/Tools/set-property.py "03 My Life/Goals/<Goal>.md" key_elements '["[[<Key Element>]]"]'`. More than one: ask which one is its home, and keep that one.
   - **Carried**: `carriers` lists the open projects that name the goal (`goal`) and the active habits that name it (`goals`). A goal nothing carries is a wish: ask whether to start a project or a habit for it (skill **new-object**), to let it wait, or to mark it achieved.
   - **Still wanted**: achieved, `python3 _System/Tools/set-property.py "03 My Life/Goals/<Goal>.md" status achieved`. No longer wanted: say so in the review; the goal note stays.
3. **Projects**: each active project serves an open goal. Done, dropped or paused: set `status`. A draft (`status: draft`, shown as Draft) is an idea for a project that has not started: it may have no goal yet, is never in focus and is not asked for one; ask only whether it is ready to start (`status active`, with its goal). The projects in focus for the quarter carry `focus_rank` 1 to 3 (skill **life-snapshot**); never more than three.
4. **Topics in focus**: list the Topics (`03 My Life/Topics/`, the `Topics.base` table) with their attention (`topics.hot` in the snapshot) and last quarter's choice (`topics.in_focus`). The person picks up to three for the coming quarter. Set each with `python3 _System/Tools/set-property.py "03 My Life/Topics/<Topic>.md" in_focus true`, and `in_focus false` on the ones that leave focus. The view "In focus" in `Topics.base` shows them.
5. **Retire or promote Topics**: a Topic that has gone quiet and that the person no longer follows is retired: it leaves focus and stays as it is, with everything linked to it (never delete it). A Topic that has turned into an outcome they want is promoted: make the goal or the project with skill **new-object**, linked to its Key Element, and add a link to it at the end of the Topic's note. Name both in the review.
6. **Keep it**: write the review to `09 AI/Reviews/YYYY/YYYY-Qn.md` (the quarter that starts): frontmatter `type: review`, `quarter: YYYY-Qn`, `week: YYYY-Www` (the week you hold it), `created`; then the goals (anchored, carried, achieved), the Topics in focus, what was retired or promoted, and what to refine. Anything the person decided that should hold goes into `09 AI/Decisions.md`, dated. Log it: `python3 _System/Tools/ai-log.py --who <you> --where "09 AI/Reviews" "quarterly review YYYY-Qn"`, and open it for the person: `python3 _System/Tools/in-obsidian.py open "09 AI/Reviews/YYYY/YYYY-Qn.md"`.
7. **Next**: the first weekly review of the quarter (skill **weekly-review**) sets the week's Weekly Goals from what was chosen here.

**How it is written:** no `# Title` in the review note, and one line per paragraph and per list item, never hard-wrapped.
