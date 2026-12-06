---
name: process-handwriting
description: Help the person process a handwritten note from ICOR Handwriting (type `handwriting`, waiting in 00 Inbox) - read the handwriting word for word, describe sketches, diagrams and pictures, write that under `## AI Expansion`, then link the note as context to the note or Workbench project it belongs to, or archive it. Only when they ask. Use when they say "read my handwriting", "process my handwritten notes", "what did I write here?", or ICOR Holista AI hands over a handwritten note.
---
# Process a handwritten note

A handwritten note is a note of type `handwriting` (`_System/schema.json`): new ones wait in `00 Inbox/`, archived ones live in `04 Notes/Handwriting/`. The note's `ink_file` links to an SVG in `10 Files/Images/Handwriting/` that holds the strokes; ICOR Handwriting's Read with AI also leaves a PNG of the ink beside it. **The strokes are the person's words: you never change, redraw or delete them**, and you never edit the SVG. What you add goes under `## AI Expansion` in the note, beside the ink, never instead of it. Processing happens only when they ask.

1. **Find the notes.** The one they name or the one handed over; else list the unprocessed ones (`type: handwriting`, `processed` not true) and ask which. Never read further than they asked.
2. **Look at the ink.** Read the PNG beside the SVG (`<ink file name>.png`). No PNG: ask them to press Process, Read with AI in ICOR Handwriting, or read the SVG as an image if your tools can.
3. **Write under `## AI Expansion`**, in this order, and nothing above the heading. If it already has text, add below it with today's date; never replace what is there.
   - **Text**: the handwriting word for word, in its language and order, lines kept. A word you cannot read is `[?]`, a guess `[word?]`. Never smooth it into your own wording.
   - **Drawings**: each sketch, diagram, chart or picture in one or two plain lines: what it shows, what is connected to what, any labels in it.
   - **What it connects to**: the Key Element, Goal, Project, Topic, Habit or person it is about (skill **capture** decides), as suggestions with `[[wikilinks]]` only to notes that exist (`find-entity.py`).
4. **Ask, then carry it on** (one question, their choice), and fill the note's own `projects`, `key_elements`, `topics`, `people` with the links they agreed to:
   - **link as context**: the note or running Workbench project it serves (`08 Workbench/<date> <name>/brief - <name>.md`) gets `![[<handwritten note>]]` at its end, and the handwritten note's `processed_into` gets that note's link, and set `processed: true`; ICOR Handwriting then files the note in `04 Notes/Handwriting/` (don't move it yourself).
   - **turn it into objects**: a journal entry (skill **write-journal-entry**), a note, a task (tell them; it belongs in their task app), a new project or topic (skill **new-object**, ask first);
   - **archive**: `processed: true`, a one-line `processed_summary`, and the note moved to `04 Notes/Handwriting/` (in Obsidian, Process, Archive in ICOR Handwriting does exactly this);
   - or it stays in the inbox for later, and that is fine.
5. **Report** in a short list: what you read (how many words, how many drawings, what you could not read), what you linked or created, and any question last. Log it with `_System/Tools/ai-log.py`.

By hand, without AI, the person does the same in Obsidian: Process, Open beside a note puts the ink on the left and the note they type into on the right.
