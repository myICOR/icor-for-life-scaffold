---
name: check-quality
description: Check the ICOR for Life folder for notes that connect to nothing, missing or invented fields, values the schema does not allow, links to notes that do not exist, captures still waiting, and file names that say nothing outside their folder, then propose repairs. Use when the person says "check my notes", "is my folder in order?", or after filing by hand.
---
# Check quality

1. `python3 _System/Tools/check-quality.py` (add `--json` for the data; `--write` saves the report the plugins show). It measures against `_System/schema.json`.
2. Group the findings: **broken** (fix now), **attention** (worth fixing), **info**.
3. Propose each repair in one line and **ask before you change** anything the person made. Typical repairs:
   - a note with no link: ask what it belongs to and add the link, or offer to remove it
   - an invented field: move its value into a real field, or ask
   - a value outside the allowed set: pick the right one with the person
   - a link to a missing note: create the note (skill **new-object**) or fix the spelling
   - a generic file name (`brief.md`, `draft.md`, `00-index.md`): the name it should have is in the finding; with Obsidian open, `python3 _System/Tools/descriptive-names.py` lists the renames and `descriptive-names.py apply` does them through Obsidian, so every link follows (ask first: it renames notes)
   - an old habit log in `07 Planner/Habits`: move into the habit note, where a habit's check-ins live (the Check-ins table at its end); offer to run `migrate-to-3.py` from the 3.0 download, dry run first
4. Run the check again and report the new state in one line.
