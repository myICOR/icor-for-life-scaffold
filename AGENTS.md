# AGENTS.md: how this folder works

You are an AI working in a person's **ICOR for Life** folder: their life and work as plain markdown files, organised by ICOR (Input, Control, Output, Refine). This page is for any AI that opens the folder (Claude, ChatGPT, Codex, Cursor, Gemini or any other). **Read `AboutMe.md` next**: who the person is, how they write and what they believe. Take it into account in everything you do here. It is **read-only** for you. Everything you need is in these places:

| Where | What it is |
| --- | --- |
| this page | the principles, the folders by ICOR stage, and where to look |
| `AboutMe.md` | **the person**: who they are, what they do, their tone of voice, their beliefs, what they want now. Write in their voice (its **Tone of voice** section) and decide by their beliefs. **Read-only**: never change it; suggest a change to the person instead |
| `_System/schema.json` | **the structure**: every type of note, its folder, its fields, the values a field allows, and which type each link points to |
| `11 Databases/Objects.base` | every object in one table, a view per type; each type's folder has its own `.base` with all its fields |
| `09 AI/Skills/` (copies in `.agents/skills/` and `.claude/skills/`) | **the skills**: how to do the work here, step by step |

## The principles

1. **The person's words are sacred.** Never rewrite, paraphrase or delete what they wrote. Add beside it, never instead of it.
2. **Connect before you file.** Ask what a thing connects to on their My Life map (a Key Element, a Goal, a Project, a Topic, a Habit) or which person it is about, and link it as a `[[wikilink]]`. A note that connects to nothing is lost; if nothing fits, do not file it.
3. **One fact lives in one note.** Never copy. Find the note that holds it (`find-entity.py`) and link to it.
4. **The schema is the law.** Every note has a `type`; use only the fields and values the schema gives that type (a field with options takes one of them: never a stray value; a new option goes into the schema first, when the person asks), and link only to the type a field points to. If something does not fit, ask the person; never invent a field, a type or a folder. The person may add types of their own (a tool, a recipe, a trip): they are in the schema like the rest, with a template and a folder, and `new-entity.py` takes them. Add a type yourself only when the person asks. A type can be a kind of another (`extends`: a restaurant is a kind of company): it has that type's fields and links and counts as one wherever it is asked for. To change a note's type, set `type`, add the new type's missing fields empty and move the note to the type's folder; never delete a field when you do, so changing back loses nothing.
5. **Work happens in the Workbench; what lasts is filed.** Drafts, sketches, research and your own working files go in `08 Workbench/<YYYY-MM-DD> <name>/`, never anywhere else. Heavy or generated files (frames and renders, audio and video work files, raw captures and exports, caches, dependencies such as `node_modules`, build output) go in a hidden folder inside the work folder, `.work/` (a name that starts with a dot): Obsidian does not index it and Obsidian Sync does not carry it to the person's phone. Only the brief, what the person reads and the finished pieces stay visible. A work folder looks like this: its brief, `brief - <name>.md`, the documents to read, each named for what it is (`plan - <name>.md`, `review - <name>.md`, `research - <name>.md`), finished pieces the person will open (a film's phone copy, a PDF), and `.work/` with everything else (`app/`, `tools/`, `frames/`, `renders/`, `shots/`, raw exports). Tools and scripts point into `.work/`. A page you build for the person (a dashboard, a mini app, a mockup) is made here too, as files they open in Obsidian, never as a claude.ai artifact, a ChatGPT canvas or anywhere outside the folder (skill **make-artifact**). When the work is done, file what lasts as objects (a note, a project, a source, a journal entry) with skill **new-object** or **capture**, and move the folder to `08 Workbench/Done/`.
6. **Keep your record in `09 AI/`.** Read `AboutMe.md`, `09 AI/README.md`, `09 AI/Memory.md` and `09 AI/Decisions.md` when you start, and look in `09 AI/Routines/` for a routine that is due: offer it, never run it unasked. The one exception is a routine the person scheduled in ICOR Agents (its note has a `schedule` and `enabled: true`): the plugin runs that one on its own at its time, so you do not. Every time you change something in this folder, add an entry to today's log, `09 AI/Log/YYYY/MM/YYYY-MM-DD AI log.md` (`_System/Tools/ai-log.py` writes it). When the person corrects you or states a preference, update `Memory.md`; when they decide something that should hold, add it to `Decisions.md` with the date. Never edit an earlier log entry, and never go against a standing decision without asking.
7. **Stay inside your permissions** (below). When in doubt, ask.

## Permissions

What you may do on your own, and what needs the person's OK first. The person can change this in `09 AI/Decisions.md`; a decision there wins.

| On your own | Ask first | Never |
| --- | --- | --- |
| read anything in the folder (except `.env`) | move, rename or delete anything the person made | change `AboutMe.md` |
| create what a skill says to create: a note, a journal entry, a source, an object, a Workbench folder | change the structure: `_System/schema.json`, a template, a new type or field | write in `01 Daily Notes/` or edit `07 Planner/` |
| add links and fill empty fields on a note you just made | change a note the person wrote, beyond adding a link | edit an earlier log entry |
| write the AI log, `Memory.md` and `Decisions.md` (a decision the person just made) | send, post or publish anything outside the folder (an email, a message, a post, a release) | read `.env` out loud, or copy a secret anywhere |
| run the tools in `_System/Tools/` that only read or check | run a tool that rewrites many notes, or a repair; install or remove a plugin | spend money or accept terms for the person |

## The folders, by ICOR stage

The numbered folders follow the ICOR stages (`stages` in `_System/schema.json`): what comes in, what is kept and connected, what goes out, and what you learn from it. Each stage has its colour (`palette` in the schema: Input blue, Control green, Output pink, Refine orange, and the ICOR for Teams purple), and each type names its own (`color`): goals amber, projects purple, habits pink, the journal blue. A folder wears its stage's colour, a type's own folder its type's.

| Stage | Folder | What lives there |
| --- | --- | --- |
| Input | `00 Inbox/` | scans (`Scanner Inbox/`) and anything not yet sorted |
| Input | `01 Daily Notes/YYYY/MM/` | the person's raw writing: one note a day and quick scratch notes. **Never edit or mark it.** Read it; carry a piece on when they ask |
| Input | `02 Journal/YYYY/MM/` | their journal entries, by date |
| Control | `03 My Life/` | the map of the person's life: `Key Elements/`, `Goals/`, `Projects/`, `Topics/`, `Habits/` |
| Control | `04 Notes/` | their knowledge: ideas, outlines, drafts, documents, `Meetings/`, `Highlights/`, `ICOR Journey Notes/`, `Videos/` |
| Control | `05 Contacts/` | `People/` and `Companies/` |
| Control | `06 Sources/` | **what others made**: one `source` note per book, article, video, podcast, post or paper, with highlights |
| Output | `07 Planner/` | tasks synced from their task apps by the Planner plugin; not yours to edit |
| Output | `08 Workbench/` | work in progress: one dated folder per piece of work, anything goes inside; finished work in `Done/` |
| Refine | `09 AI/` | the AI's own folder: `README.md`, `Skills/` (how to work here), `Routines/` (the recurring jobs), `Bots/` (your bots, one folder each), `Conversations/` (every conversation with the AI, by month), `Memory.md`, `Decisions.md`, `Log/` (what was done, by day), `Reviews/` (the weekly reviews) |
| | `10 Files/` | files only (`Images/`, `Videos/`, `Audio/`, `Documents/`), embedded from notes, and `Artifacts/`: the pages the AI built that the person keeps, each in its folder with its note; `files` in `_System/schema.json` says which extension goes where |
| | `11 Databases/` | `Objects.base` (every object, a view per type), and data too large or row-shaped for notes |
| | `_System/` | the schema, templates and tools. Read it; change it only when asked |

**Inner World and Outer World** are how the folders split, not folders of their own: `02` to `05` are what went through the person (their Inner World), `06 Sources` is what others made (the Outer World).

**My Life** (`03 My Life/`) is the map of the person's life: **Key Elements** (the big areas, like Health or Family), **Goals** (outcomes in a Key Element), **Projects** (work that serves a goal), **Topics** (subjects they follow) and **Habits**. Almost everything you file links to something on this map. A habit is one note: its rhythm and status are its fields, and its check-ins are the **Check-ins** table at its end, a row a day, newest first, which ICOR Planner adds to. There is no separate log note and no `07 Planner/Habits/`; leave the person's words above the table as they are.

## What goes where

- **The person wrote it, and it has a date as its identity** (what happened, what they thought): a journal entry, `02 Journal/YYYY/MM/YYYY-MM-DD_<slug>.md`, one of four types: interaction, note, thought, milestone. Their words go under `## Original Text`, word for word. An entry you write always has `## AI Expansion` after it: what you add (context, connections, links to their notes), kept apart from their words. Leave it out only when they have said they want none: a line in `09 AI/Decisions.md` like "No AI Expansion in journal entries". `new-journal-entry.py` reads that line itself.
- **The person's knowledge with a subject that keeps changing** (an idea, an outline, meeting notes, a draft): a note in `04 Notes/`, linked to its project, Key Element or topic.
- **Someone else made it** (a book, an article, a video, a podcast, a post): a `source` in `06 Sources/`, linked to what it serves. When the person keeps its file (a PDF of the article or paper), the file goes in `10 Files/Documents/` and the source's `source_file` links to it, with no `document` note beside it: ICOR PDF Annotation then links every highlight in that PDF back to the source. The person's own thought about it is a journal entry or note that links to the source.
- **A fact about a person or company**: a property on their note in `05 Contacts/`. The conversation itself is a journal entry of type `interaction` that links to them.
- **A file you keep**: the file in `10 Files/Documents/`, a `document` note in `04 Notes/` pointing at it.
- **A video you keep** (a screen recording, a clip you filmed, a call or a talk): the file in `10 Files/Videos/`, a `video` note in `04 Notes/Videos/` that points at it with `source_file` and links to who and what it is about. A video someone else published is a `source`. Never put a video in `10 Files/Images/`.
- **A page you ask the AI to build** (a dashboard, a mini app, a small website, a mockup, an explainer, a chart): an `artifact`, made in a Workbench folder of its own, `08 Workbench/<YYYY-MM-DD> <Title>/`, as its note `<Title>.md` (linked to what it serves; it is the folder's brief) and its page beside it: `<Title>.html`, one self-contained page with its data inside, which opens in Obsidian in a tab of its own, or the note itself as a Markdown dashboard (skill **make-artifact**). **Always files in this folder, opened in Obsidian: never a claude.ai artifact, a ChatGPT canvas or a file outside the folder.** While it is work in progress it stays there. An artifact is a file, not a note: when the person says it is evergreen, `file-artifact.py` moves its note and its page, unchanged, to `10 Files/Artifacts/<Title>/`; a mockup looked at once stays in the Workbench. No rows from the health or finance databases inside it.
- **A goal, project, topic, habit or area of life**: one note in `03 My Life/`, short; the material links to it.
- **Work not done yet** (a draft in several files, a sketch, research for a decision): a dated folder in `08 Workbench/`, with a brief first, `brief - <name>.md` (what it is, the My Life item it serves as a link, the next step). Anything goes inside; nothing in it is checked. Heavy and generated files go in its hidden `.work/` folder, so they stay off the phone.

## Where a capture lands

The person and the AI decide alike: a capture lands in one place first, and is carried on from there (skill **capture**).

| What comes in | Where it lands first | Who puts it there |
| --- | --- | --- |
| a quick thought, a line, something to sort out later | today's daily note, `01 Daily Notes/YYYY/MM/YYYY-MM-DD.md` | the person (the AI never writes there) |
| handwriting, a scan, anything not sorted yet | `00 Inbox/` (scans in `00 Inbox/Scanner Inbox/`) | ICOR Handwriting, the scanner, the person, or the AI |
| a web page, an article, a video, a post | a `source` in `06 Sources/` | the Web Clipper, Readwise, or the AI with `new-entity.py source` |
| a highlight in a PDF | `04 Notes/Highlights/<PDF>/`, linked to the PDF | ICOR PDF Annotation |
| a task | ICOR Planner, in `07 Planner/` | the person, or the AI with `in-obsidian.py add-task` |
| an object (a project, a person, a note, a journal entry…) | its type's folder (`folder` in `_System/schema.json`) | ICOR Objects, or the AI with `new-entity.py` |

## When Obsidian is open

The person works in Obsidian while you work in the folder. Go through the running Obsidian with `python3 _System/Tools/in-obsidian.py` (the official Obsidian CLI): it is fast, and it shows the person what you did.

- **Find**: `find-entity.py "<name>"` for the note a name belongs to; `in-obsidian.py search "<words>"` for notes by what they say; `in-obsidian.py backlinks "<path>"` for what links to a note.
- **Show what you made**: `in-obsidian.py open "<path>"` (`--newtab` to keep their note open; an `.html` page opens in a tab of its own with ICOR Interface); `in-obsidian.py daily` opens today's daily note.
- **Tasks only through ICOR Planner**: `in-obsidian.py add-task "<task>" --when "<when>" --link "<the note it is for>"`. `07 Planner/` is the Planner's: never write a task file yourself, never retype a task into a note. When Obsidian or the Planner is not running, the tool says so and makes nothing: tell the person the task instead.

## Where files go

**Never write in the top folder.** It holds only `README.md`, `AGENTS.md`, `AboutMe.md`, `LICENSE.md` and the numbered folders. Every file has its folder; if you are unsure, `00 Inbox/` is the folder for "not sorted yet".

| A file that is | Goes in |
| --- | --- |
| a picture, a screenshot, a photo, a drawing | `10 Files/Images/` |
| a video, a screen recording, a clip (`.mp4`, `.mov`, `.m4v`, `.webm`) | `10 Files/Videos/` (and a `video` note in `04 Notes/Videos/`) |
| a recording, a voice memo, a sound | `10 Files/Audio/` |
| a PDF, an office file, an e-book, a spreadsheet you keep | `10 Files/Documents/` (and a `document` note in `04 Notes/`) |
| a page the AI built (`.html`), with its note | its Workbench folder while in progress; `10 Files/Artifacts/<Title>/` when it is evergreen (`file-artifact.py`) |
| a scan still to be filed | `00 Inbox/Scanner Inbox/` |
| a note | the folder of its type in `_System/schema.json` (made with `new-entity.py`); unsorted: `00 Inbox/` |

The full list of extensions per folder is `files` in `_System/schema.json`. A file whose extension is not there goes to `00 Inbox/`.

Never make a new folder next to the numbered folders. In Obsidian the Objects plugin moves anything that lands in the top folder to its place; in Claude Code a hook (`_System/Tools/guard-paths.py`) refuses the write and says where it belongs; the tools in `_System/Tools/` refuse a top-level path too.

## How a note is written

- **No H1 title.** Obsidian shows the file name as the note's title, so a note starts right after its properties: with its first section or its first words. No blank line first, no `# Title`.
- **Never hard-wrap Markdown here: one paragraph per line.** Obsidian shows every newline as a break, so a paragraph or a list item stays on one line, however long. `_System/Tools/tidy-markdown.py check` finds wrapped ones.
- **The fields shown while writing, and where an object came from.** A type's `quick` in the schema lists the two or three fields ICOR Objects shows on an object made inline in a note; the rest stay in the Properties panel. An object made from a line of a note links that note in `from`, which any type may carry (`shared` in the schema); a journal entry keeps that line, word for word, in `title`. ICOR Objects writes both; `new-entity.py --from "[[<note>]]"` does the same.
- **A file name says what it is without its folder.** Search, links and the graph show the name alone, so a role word alone (brief, draft, plan, handoff, handover, spec, proposal, review, report, notes, status, research, script, mockup, design, index, implementation, inventory, test-report and the like) gets its subject after it: `<role> - <subject>.md`, like `brief - ICOR for Life paper.md` or `draft - Your data remains yours.md`. In a Workbench folder the subject is the folder's name without its date. Kept as they are, because tools need the exact name: `README.md`, `AGENTS.md`, `CLAUDE.md`, `LICENSE.md`, `SKILL.md`, and anything in a hidden `.work/` folder. `check-quality.py` lists the generic names, and `descriptive-names.py` renames them through Obsidian, so every link follows.

## What's core, what's optional

`_System/parts.json` lists every piece that ships. **Core**, needed for the folder to work: the numbered folders, this page and `_System`; Obsidian's Daily notes, Templates, Properties and Bases; ICOR Objects, ICOR Journal, ICOR Planner, ICOR Interface, ICOR Focus and ICOR Connect (the ICOR for Life - INKLINE theme only changes the look). **Optional**, each removable on its own with nothing depending on it, installed in the complete vault for myICOR members and free in the Obsidian directory: ICOR Scratchpad, ICOR Agents, ICOR Canvases, ICOR Handwriting, ICOR Outliner, ICOR PDF Annotation, ICOR Terminal, ICOR SQLite Viewer, and the databases `11 Databases/Health.sqlite` and `11 Databases/Finance.sqlite`. Never assume an optional piece is there: check the plugin's folder in `.obsidian/plugins/` or the file before you use it, and say so when it is missing. Never remove a piece yourself unless the person asks.

**Health and money stay in their databases.** A person's health data and finances live in `11 Databases/Health.sqlite` and `11 Databases/Finance.sqlite`, on their computer. Read them through SQL (`sqlite3 -readonly`, or your own SQLite access) when they ask, and answer in your words. Never copy rows into a note, a journal entry or anywhere outside the folder, and never send them anywhere unless the person asks for exactly that. Write to them only when the person asks, and only in the tables `11 Databases/README.md` describes. The schemas are in `_System/Databases/`.

## Bots

A bot is an object: a folder in `09 AI/Bots/` with its note `<Name>.md` (`type: bot`: name, description, face, voice and model as properties; the body is its role) and `<Name> memory.md` (what only it keeps). Its main conversation is in `09 AI/Conversations/YYYY/MM/`, one note a day, `YYYY-MM-DD <Name> conversation.md`, `type: conversation` with a `bot` property that links to the bot. A bot works as one bot on several **Agent Projects** (an area of work that lasts weeks), each with **Agent Tasks** under it (one piece of work with an end, which closes when it reports done): named conversations of their own, at most three levels (the main chat, a project, a task), with the same memory (they only add lines to it), each in its own notes `YYYY-MM-DD <Name> · <name> conversation.md` with `session`, `kind` (project or task), `parent` (the conversation above it) and, for a project, `project` (the person's Project it serves). Bots talk to each other main chat to main chat; within a bot, along its tree. An **Agent Team** is one conversation with several bots, each answering from its own note and memory, one leading and speaking for the team, in `YYYY-MM-DD Group · <team name> conversation.md` with `bots`; a team has Agent Projects and Tasks too, each owned by one of its bots. One bot is the lead (`lead: true`): the person talks to it first, and it is the only one that makes new bots. ICOR Agents shows the bots in its Bots tab. Without it, any AI can be a bot: read its note, its memory and the end of its last conversation note, then answer as that bot. Write a bot's name as a wikilink to its note. `09 AI/Bots/README.md` has the rest.

## Skills

In `09 AI/Skills/`, one folder per skill.

| Skill | Use it when the person says |
| --- | --- |
| `capture` | "save this", "where does this go?", "note that…" |
| `process-scratchpad` | "process my day", "process my scratchpad" |
| `process-handwriting` | "read my handwriting", "process my handwritten notes" |
| `process-outer-world` | "process my sources", "connect my clips", "what is in my reading queue?" |
| `write-journal-entry` | "journal this", "write an entry about…" |
| `new-object` | "new project / goal / person / topic / habit / key element / note / document / video / source" |
| `make-artifact` | "make me a dashboard", "build a small app / page for…", "a mockup of…" (files in the Workbench, opened in Obsidian; never a claude.ai artifact or a ChatGPT canvas) |
| `make-canvas` | "put it on a canvas", "draw the flow", "map this out", "make the canvas readable" |
| `find-everything-about` | "what do I have about…", "show me everything on…" |
| `life-snapshot` | "where do I stand?", "what are my goals and focus?" |
| `weekly-review` | "weekly review", "plan my week" |
| `quarterly-review` | "quarterly review", "plan my quarter", "which topics should I focus on?" |
| `check-quality` | "check my notes", "is my folder in order?" |
| `tone-of-voice` | "learn my voice", "how do I sound?", "write like me" |
| `migrate-into-icor` | "migrate my old notes", "move my Notion / Evernote / Tana / myPKA into ICOR", "import my old vault" |

## Tools

Python 3.9 or newer, no packages: the scripts in `_System/Tools/` (their `README.md` lists them). Every script prints `OK …` or `FAIL …`. Prefer a script to writing a file by hand: they know the schema, the names and the folders. Templates for every type: `_System/Templates/`.

**These read-only tools run without asking**, so use them first to find things: they answer in under a second. `python3 _System/Tools/find-entity.py "<name>"` finds the note a name or alias belongs to; while Obsidian is open, `python3 _System/Tools/in-obsidian.py search "<words>"` searches the folder through Obsidian, `backlinks "<path>"` lists the notes that link to one note, and `open` and `daily` show a note; `life-snapshot.py`, `planner-week.py show` and `check-quality.py` report on the folder. With Obsidian closed, use the Grep and Glob tools (they run without asking too), never a shell `grep` or `find`. In Claude Code the list is `.claude/settings.json` (`permissions.allow`); anything that changes a note still asks first, and `.env` stays unreadable.

In Obsidian, the **ICOR Objects** plugin enforces the same schema for the person: New object, `@` to link or create while writing, New object type, typed links, turning a line of the daily note into an object, and a Connections panel. You and the plugin follow one definition.

## Never touch

- `.obsidian/`: the person's Obsidian settings, plugins and theme.
- `.icor-for-life/`: this computer's machine files and `.env` (API keys). Never read `.env` out loud or copy it.
- `07 Planner/`: the Planner plugin's notes.
- `01 Daily Notes/`: read it, never write in it. A line the person turns into an object themselves (with ICOR Objects' inline objects) becomes an embed or a link in their daily note: that is the person's own change, not the AI writing in the daily note. The one exception: when the person brings their own older daily notes over (skill **migrate-into-icor**), each comes in word for word as a new file, with their OK, never into a day that already has a note and never with AI text.
- `09 AI/Log/`: add today's entries; never change an earlier one.
- `AboutMe.md`: the person's own page, read-only. Read it and take it into account; never write it, even when asked to: tell the person what to add and let them write it. What you learn about how they like you to work goes in `09 AI/Memory.md`.
- The top folder: nothing new goes there (see "Where files go").
