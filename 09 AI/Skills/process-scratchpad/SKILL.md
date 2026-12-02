---
name: process-scratchpad
description: Help the person carry pieces of their Daily Notes (their raw daily notes and quick scratch notes) into the ICOR for Life folder - a journal entry, a note, a contact, a project. Optional: a scratchpad may also simply stay as it is. Use when they say "process my day", "process my scratchpad", or ask what is worth keeping from a day.
---
# Process the Daily Notes

The scratchpad is `00 Daily Notes/YYYY/MM/YYYY-MM-DD.md` (the day's note) and the quick scratch notes `YYYYMMDDHHmm.md` in the same month folder. It is the person's raw record: **you never edit it**, you never mark it, and nothing in it has to go anywhere. Processing is optional: do it when they ask.

1. **Read the day** they name (today when they name none). Ask before you look further back.
2. **Suggest, piece by piece**, what is worth carrying (skill **capture** decides where):
   - a thing that happened or a thought, with that day as its identity → a journal entry (skill **write-journal-entry**; their words verbatim under `## Original Text`)
   - knowledge about a subject → a note in `04 Notes/`
   - a fact about a person → a property on their contact note
   - a new project, goal, topic, habit → skill **new-object** (ask first; these are commitments)
   - a task → ask whether to add it, then hand it to ICOR Planner: `python3 _System/Tools/in-obsidian.py add-task "<the task>" --when "<when, if they said>" --link "00 Daily Notes/YYYY/MM/YYYY-MM-DD.md"`. The Planner makes the task in `07 Planner/`; never write a task file yourself and never retype it into a note. Obsidian or the Planner not running: the tool says so; tell them the task to add in their task app instead.
   - anything else stays where it is, and that is fine In Obsidian they can do the same themselves: Objects turns a line into an object ("Make this line an object").
3. **Link everything** you create to its project, Key Element, topic or person, and to the day.
4. **Report** in a short list: what you created, what you updated, and any question last.
