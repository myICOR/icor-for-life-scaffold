---
name: capture
description: Decide where something the person wants to keep belongs in their ICOR for Life folder, and put it there. Use when they say "save this", "note that", "where does this go?", paste a thought, a link or a fact, or hand you a file.
---
# Capture: put it where it will be found

Run from the folder's root. The structure is in `_System/schema.json`; read it when you need a type's fields.

## 1. Connect first (the Capturing Beast)

Ask, in this order, and stop at the first yes:
1. Does it serve a current **Project**? (`03 My Life/Projects/`)
2. Does it touch a **Key Element** of their life? (`My Life/Key Elements/`)
3. Does it belong to one of their **Topics**? (`My Life/Topics/`)
4. Is it about a **person** or **company**? (`05 Contacts/`)

Find the existing note before you link: `python3 _System/Tools/find-entity.py "<name>"` (by name), or `python3 _System/Tools/in-obsidian.py search "<words>"` (by what it says, when Obsidian is open). Never make a second note for the same thing. No yes at all: tell the person it connects to nothing yet, and offer to leave it in today's scratchpad or let it go.

## 2. Pick the home

| What it is | Home | How |
| --- | --- | --- |
| their words with a date as identity (what happened, what they thought) | `02 Journal/` | skill **write-journal-entry** |
| their knowledge with a subject that keeps changing (outline, meeting notes, idea, draft) | `04 Notes/` | `python3 _System/Tools/new-entity.py note "<Title>" --set note_type=<idea\|outline\|meeting\|draft\|other> --link "[[<Project/Key Element/Topic>]]"` |
| a fact about a person or company (phone, job, birthday) | their note in `05 Contacts/` | `python3 _System/Tools/set-property.py "05 Contacts/People/<Name>.md" <field> "<value>"` (fields: see schema `person`) |
| a file to keep | file in `10 Files/Documents/`, a `document` note | skill **new-object**, type `document` |
| a video to keep: a screen recording, a clip, a call | file in `10 Files/Videos/`, a `video` note in `04 Notes/Videos/` | skill **new-object**, type `video` |
| a new goal, project, topic, habit, Key Element, person, company | `03 My Life/` or `05 Contacts/` | skill **new-object** |
| a task, something to do | ICOR Planner, in `07 Planner/` | `python3 _System/Tools/in-obsidian.py add-task "<the task>" --when "<when>" --link "<the note it is for>"`; never write a task file yourself (Obsidian and the Planner must be open; the tool says when they are not) |
| someone else's work (a book, an article, a video, a podcast, a post) | a `source` in `06 Sources/` | `python3 _System/Tools/new-entity.py source "<Title>" --set source_type=<book\|article\|video\|podcast\|post\|paper\|other> --set source_url=<url> --link "[[<Project/Key Element/Topic>]]"`; when the person keeps its PDF, the file goes in `10 Files/Documents/` and you add `--set source_file="[[<file>.pdf]]"` (a source, not a `document` note: its PDF highlights then link to the source) |
| work not done yet: a draft in several files, a sketch, research for a decision | a dated folder in `08 Workbench/` | make `08 Workbench/<YYYY-MM-DD> <name>/brief - <name>.md` (what it is, the My Life item it serves as a link, the next step); what the person reads goes in beside it, each named for what it is (`draft - <working title>.md`, `plan - <name>.md`, never a bare `draft.md`), and heavy or generated files (frames, renders, audio or video work files, captures, caches, dependencies) in its hidden `.work/` folder |
| you are not sure, or the person is busy | `00 Inbox/` | write `00 Inbox/<YYYY-MM-DD> <a few words>.md` with `type: note`, `note_type: other`, `created` and the person's words verbatim; the Daily inbox sort routine files it later. Never write in `01 Daily Notes/`: the daily note is the person's own page, and only they (or the plugins at their click) write there |

Date or subject? Date: Journal. Subject: Notes.

A file goes in its folder, never in the top folder: pictures and screenshots in `10 Files/Images/`, videos and screen recordings in `10 Files/Videos/` (never in Images), voice memos and sounds in `10 Files/Audio/`, PDFs and office files in `10 Files/Documents/` (`files` in `_System/schema.json` lists the extensions), a scan to file later in `00 Inbox/Scanner Inbox/`. Nothing sorted yet: `00 Inbox/`. Never make a new folder next to the numbered folders.

## 3. Tell the person

One line: what you created or changed, where, and what it links to, as a `[[wikilink]]`. When Obsidian is open, show it: `python3 _System/Tools/in-obsidian.py open "<path>"`.

**In their voice:** before you write anything in the person's name (a title, a summary they will read as theirs, a draft), read the **Tone of voice** section of `AboutMe.md`, and for anything longer the Voice note it points to (skill **tone-of-voice**). When it is still empty, write plainly and offer to learn their voice.
