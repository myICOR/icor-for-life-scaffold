---
name: weekly-review
description: Run the ICOR weekly review in the person's ICOR for Life folder - leftovers in the inbox and scratchpad, the reading queue, the week's journal recap, and the priorities for the coming week. Use when they say "weekly review" or "plan my week".
---
# Weekly review

Fifteen minutes. Six looks back, one forward, and one page to keep it. Ask, do not decide for them.

Look things up with the fast tools, which run without asking: `python3 _System/Tools/in-obsidian.py search "<words>"` and `backlinks "<path>"` while Obsidian is open, `python3 _System/Tools/find-entity.py "<name>"` for a name, `python3 _System/Tools/planner-week.py show` for the week's priorities and habit check-ins, and the Glob and Grep tools for a folder (the week's journal entries: `02 Journal/YYYY/MM/`). Never a shell `grep` or `find`.

1. **Leftovers**: new sources in `06 Sources` that link to nothing yet (skill **process-outer-world**). Ask whether anything from the week's scratchpad days is worth carrying on (skill **process-scratchpad**); leaving it is fine.
2. **The Workbench**: each folder in `08 Workbench/` (not `Done/`). Read its `brief.md`: is it done, waiting, or still going? For finished work, file what lasts as objects (skill **new-object**: a note, a project update, a source) and move the folder, its hidden `.work/` with it, to `08 Workbench/Done/`. Update the "Next" line of the rest.
3. **What your AI did**: the week's files in `09 AI/Log/`, as a few lines: what got done, what was left half way. Anything the person wants done differently goes into `09 AI/Memory.md`.
4. **Quality**: skill **check-quality** over the week's notes.
5. **Reading queue**: sources in `06 Sources` with `consumed: false`. One line each: read it this week, mark it consumed, or let it wait.
6. **The week in the journal**: the week's entries as a short recap, headlines only, with links.
7. **Forward**: the person names the week's priorities. Draft projects (`status: draft`) are ideas not started: leave them out of the week unless the person starts one. Write each one: `python3 _System/Tools/planner-week.py ensure`, then `python3 _System/Tools/planner-week.py add-priority "<priority>"`. Today's highlight: `python3 _System/Tools/planner-week.py set-highlight "<highlight>"`. A task that came up on the way (a next step from the Workbench, a leftover) goes to ICOR Planner, never retyped into a note: `python3 _System/Tools/in-obsidian.py add-task "<the task>" --when "<when>" --link "<the note it is for>"`.
8. **Keep it**: write the review to `09 AI/Reviews/YYYY/YYYY-Www.md` (this week's ISO week): frontmatter `type: review`, `week: YYYY-Www`, `created`; then what happened, what worked, what to refine, the priorities. Log it in today's AI log, and open it for the person: `python3 _System/Tools/in-obsidian.py open "09 AI/Reviews/YYYY/YYYY-Www.md"`.
9. **Once a quarter** (the first week of January, April, July and October), offer the quarterly review as well (skill **quarterly-review**): it checks the goals and picks the Topics in focus the weekly priorities draw on.
