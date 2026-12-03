---
name: life-snapshot
description: Show where the person stands in their ICOR for Life folder - their goals, the projects in focus, this week's Weekly Goals, today's Highlight, their Key Elements and the topics with recent attention. Use when they ask "where do I stand?", "what are my goals?", "what should I focus on?".
---
# Life snapshot

`python3 _System/Tools/life-snapshot.py --brief` answers the everyday questions from the folder itself: goals (with the projects and habits that carry each one), the projects in focus (`focus_rank` 1 to 3), this week's Weekly Goals (up to five tasks, each with its day and the project or habit it moves), today's Highlight of the Day (the Weekly Goal planned on today), Key Elements, the active habits with their last check-in (from the Check-ins table at the end of each habit note), the quarter's Topics in focus (`in_focus`, at most three) and the topics with recent attention. `--json` for the data, `--write` to save the report for the plugins.

Read it, then tell the person in a few lines, with `[[links]]`. To look one thing up on the way, use the fast tools of skill **find-everything-about** (`find-entity.py`, `in-obsidian.py search` and `backlinks`), never a shell search. Do not invent Weekly Goals or a Highlight; if the week has none, ask the person to pick them and use skill **weekly-review**. A Weekly Goal linked to no project or habit is a finding: offer to link it.

Set a project's focus: `python3 _System/Tools/set-property.py "03 My Life/Projects/<Project>.md" focus_rank 1` (at most three projects carry one). The Topics in focus, and whether each goal is anchored and carried, are chosen in skill **quarterly-review**; offer it when no Topic is in focus or a goal is carried by nothing.
