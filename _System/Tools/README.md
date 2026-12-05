# Tools

The life scripts. Run from the folder's root with `python3 _System/Tools/<script> …`. Each prints `OK …` or `FAIL …` and knows the structure from `../schema.json` (`_System/schema.json`).

| Script | What it does |
| --- | --- |
| `new-entity.py` | creates one object (project, goal, person, note…) from its template, in its folder, linked: `new-entity.py note "Title" --link "[[Health]]" --set note_type=outline`; `--list` shows the types, also the ones you added; an artifact gets a folder of its own, `04 Notes/Artifacts/<Title>/<Title>.md`, with its page beside it; `--from "[[2026-12-04]]"` links the note it was made in (`from`, any type); a journal entry's title is the line word for word, in `title` |
| `ai-log.py` | adds an entry to today's AI log in `09 AI/Log/`: `ai-log.py --who Claude --where "08 Workbench/2026-11-28 Plan" "what changed"`; never edits an earlier entry |
| `new-journal-entry.py` | creates a journal entry with the person's words verbatim; `--title` fills `title` (the line it was made from), `--from` fills `from`; `## AI Expansion` comes by default (`--expansion` fills it), left out with `--no-expansion` or when `09 AI/Decisions.md` says "No AI Expansion" |
| `find-entity.py` | finds the note a name or alias belongs to, so one thing never gets two notes |
| `set-property.py` | sets or removes one property on one note, within the schema |
| `stamp-processed.py` | stamps an Inbox capture or a document note as processed and archives the capture (never a scratchpad) |
| `tidy-markdown.py` | tidies notes for Obsidian: no blank first line or title heading (`tops`, dry run first, backed up), one paragraph per line (`unwrap`, `check`) |
| `life-snapshot.py` | goals, focus projects, the week's Weekly Goals, today's Highlight, Key Elements, active habits with their last check-in, active topics |
| `planner-week.py` | the week's Weekly Goals (tasks with `weekly_goal`, up to five, one per workday) and today's Highlight, the Weekly Goal planned on today: `show` lists them with their day and the project or habit each links to, and the week's habit check-ins; `set-goal "<task>"` and `clear-goal "<task>"` change only the `weekly_goal` line of one task note in `07 Planner/`, the way ICOR Planner writes it (a sixth is refused without `--force`, a task linked to no project or habit gets a warning); a week note's priorities from before 3.0 are shown, never written |
| `check-quality.py` | links, required and invented fields, allowed values, orphans, waiting captures, file names that say nothing outside their folder; `from` (any type, the schema's `shared`) must be one link, and every field in a type's `quick` must be one of its fields |
| `descriptive-names.py` | gives every note a name that says what it is on its own: `plan` (the default) lists each rename, `brief.md` → `brief - <subject>.md` (the subject is the Workbench folder's name without its date, else the folder's name; a name that exists gets ` 2`); `apply` renames them through the running Obsidian with the Obsidian CLI, so every link follows, and refuses when Obsidian is not running; `--folder` limits it. Keeps README.md, AGENTS.md, CLAUDE.md, LICENSE.md, SKILL.md and hidden folders as they are |
| `link-dates-to-daily-notes.py` | turns written dates into links to that day's note |
| `new-base.py` | writes the Bases table view for a collection; also the schema reader the other scripts use |
| `in-obsidian.py` | works through the running Obsidian with the official Obsidian CLI: `open <path> [--newtab]`, `search "<words>"`, `backlinks <path>`, `daily`, and `add-task "<task>" [--when "tomorrow morning"] [--link <path>]`, which hands the task to ICOR Planner (never write a task file yourself); says plainly when Obsidian or the Planner is not running |
| `open-in-obsidian.py` | opens a file in Obsidian (the CLI, or the obsidian:// link when there is none); `in-obsidian.py open` does the same and more |
| `migrate-to-3.py` | brings a 2.x or early 3.0 folder to the 3.0 layout from this download (a 3.0 folder with the earlier folder order gets 00 Inbox, 01 Daily Notes, 02 Journal, 03 My Life; an old habit log in `07 Planner/Habits` gives its rows to the habit note's Check-ins and is kept in `.icor-for-life/backups`): a dry run first, `--live` to do it; never deletes, never overwrites; what inline objects read and your schema lacks (`from`, the journal's `title`, the `quick` lists) is reported, never added |
| `new-database.py` | makes an optional database in 11 Databases, empty, from its schema in _System/Databases (`health`, `finance`); never over one that exists |
| `habit-checkins.py` | reads a habit's check-ins, the Check-ins table at the end of its note (and an old log in `07 Planner/Habits` while one is left): `habit-checkins.py "Morning walk"`; the one reader the other tools use |
| `noteio-icor.py` | reads and writes notes without touching bytes it did not mean to (used by the others) |
