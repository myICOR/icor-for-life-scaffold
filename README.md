# ICOR for Life

**Beta.** ICOR for Life 3.0 is in beta: it shows how the ICOR methodology works in Obsidian, and it will change as we learn. An update can bring breaking changes; before a breaking update touches your notes, ICOR for Life tells you what changes, makes a backup and waits for your OK.

Your life and your work in one folder of plain markdown files, organised by ICOR (Input, Control, Output, Refine). Everything is ready in Obsidian, and any AI you point at the folder knows how to work with you here.

**The home of ICOR for Life is [myicor.com/obsidian](https://myicor.com/obsidian)**: this free folder, the ICOR plugins made for it, and how they work together. The plugins work best in this folder; in a vault without it, some of their features won't find what they expect.

## Start here

1. **Turn on the plugins.** Obsidian asks once whether you trust this folder's plugins: choose to trust them. They are the ICOR for Life plugins, made by myICOR.
2. **Write today.** Click **Today** in the navigation on the left and write whatever is on your mind. Type `@` to link a person, project, topic or book as you write, or create it on the spot: `@person/Maren Okafor`, `@project/Learn Spanish`, `@book/Deep Work`. Type ` #` at the end of a line to make it a task, a project, a journal entry or another object, right where it is. The **Context** tab on the right shows what is in front of you: its properties, its links and what you can do with it.
3. **Open your Journal** with **Journal** in the navigation: your entries as cards, your streak, and a question for today.
4. **Create something** with the command palette (Ctrl+P or Cmd+P) and **New object**: a goal, a project, a person, a book you are reading. It opens at once, with only the fields it needs, in the right folder. For a longer thought, **Write** in the navigation gives you a full-screen page. Missing a kind? `@tool` (or any word) adds it as a type of your own.
5. **Find your objects** in `11 Databases/Objects.base`: all of them in one table, and a view per type (Projects, People, your Tools…). Each type's folder has its own table with all its fields. Delete one with the command Delete this object.
6. **Bring in your AI.** Open this folder in Claude, Codex, Cursor, Gemini or another AI that works with files. It reads `AGENTS.md` and knows the folders, the rules and the skills.
7. **Bring your old notes.** Coming from myPKA, an older ICOR for Life folder, another Obsidian vault, Notion, Evernote, Tana or Apple Notes? Tell your AI (or your bot in ICOR Agents) "migrate my old notes from …" and where they are. It reads them without changing them, shows you how they map onto ICOR's objects, and only moves them, in batches you check, after your OK (skill `migrate-into-icor`).

## The folders, by ICOR stage

Each stage has its colour in the file tree: Input blue, Control green, Output pink, Refine orange. Goals and Projects are purple and Habits pink, the colours of their notes.

| Stage | Folder | What it holds |
| --- | --- | --- |
| Input | `00 Inbox` | scans and anything not yet sorted |
| Input | `01 Daily Notes` | your post-it: one note a day, deliberately messy, and quick scratch notes |
| Input | `02 Journal` | your journal entries, by date |
| Control | `03 My Life` | the map of your life: Key Elements, Goals, Projects, Topics and Habits |
| Control | `04 Notes` | your ideas, outlines, drafts, documents and meeting notes |
| Control | `05 Contacts` | people and companies |
| Control | `06 Sources` | what others made: books, articles, videos, podcasts, with your highlights |
| Output | `07 Planner` | your tasks, synced by the Planner plugin |
| Output | `08 Workbench` | where you work: one folder per piece of work, messy on purpose |
| Refine | `09 AI` | your AI's folder: its skills, what it did, what it learned about you, your weekly and quarterly reviews |
| | `10 Files` | images, videos, audio and documents |
| | `11 Databases` | the tables: `Objects.base` (every object), and data your notes cannot hold |

**My Life** is the map of your life. Everything you write connects to something on it, so you can find it again.

**Inner World and Outer World.** `02` to `05` are what went through you: your Inner World. `06 Sources` is what others made: the Outer World. The split is in the order of the folders, not in an extra level.

**Work in the Workbench, keep what lasts.** Start a folder in `08 Workbench` for anything you are working on: a plan, a draft, a sketch, research for a decision. Write a brief first, `brief - <name>.md` (what it is, what it serves, the next step), and give every file a name that says what it is on its own: `draft - Your data remains yours.md`, not `draft.md`. When it is done, what lasts becomes a note, a journal entry or a project update, and the folder moves to `Done/`.

**Your AI keeps a log.** Any AI that works here writes what it did in `09 AI/Log/`, one file a day, and keeps what it learned about you in `09 AI/Memory.md` and what you decided in `09 AI/Decisions.md`. The jobs it does again and again, like the daily inbox sort, the weekly review and the quarterly review, are described in `09 AI/Routines/`. `AGENTS.md` says what it may do on its own and what it asks you first. Change AI tools and the record stays with you.

**Tell your AI who you are.** `AboutMe.md`, in the top folder, is your page: who you are, what you do, your tone of voice, what you believe. Fill it in once and every AI that opens the folder writes and decides more like you.

The notes tagged `example` show how each kind of note looks. Keep them as long as they help, then delete them.

## What's core, what's optional

The core comes installed and turned on in every vault: the folder needs it to work. The rest is optional: remove any of it and nothing else breaks. The complete vault for myICOR members has every optional plugin installed and set up; each one is also free in the Obsidian directory (Settings, Community plugins), so you can add it yourself any time. `_System/parts.json` lists the same.

**Core.** The numbered folders, `AGENTS.md` and `_System`; Obsidian's own Daily notes, Templates, Properties and Bases; and six plugins: ICOR Objects (objects, typed links, the type badge, the top folder kept clear), ICOR Journal, ICOR Planner (your week in 07 Planner), ICOR Interface (the folders in their stage colours), ICOR Focus (where your attention went) and ICOR Connect (your app.myicor.com account in the vault). The ICOR for Life - INKLINE theme is how it looks; any other theme works too.

**Optional.** To remove a plugin: Settings, Community plugins, turn it off, then delete its folder in `.obsidian/plugins/`. To remove a database: delete the file.

| Optional | What it gives you | Without it |
| --- | --- | --- |
| ICOR Scratchpad | a floating window for today's note or a scratch note | Obsidian's Daily notes still opens today |
| ICOR Agents | a chat with your AI inside the vault | your AI still works with the folder from outside |
| ICOR Canvases | ink and shapes on canvases | Obsidian's own canvases still open |
| ICOR Handwriting | handwritten notes in a notebook or on a canvas, landing in your inbox | your handwritten notes stay notes; their ink stays a picture |
| ICOR Outliner | lists that behave like an outline | plain lists |
| ICOR PDF Annotation | highlights on PDFs as notes | the highlight notes you made stay |
| ICOR Terminal | a terminal inside the vault | no terminal tab |
| ICOR SQLite Viewer | opens the databases in 11 Databases | any SQLite tool still reads them |
| `11 Databases/Health.sqlite` | your health data, on this computer | nothing else changes |
| `11 Databases/Finance.sqlite` | your money, on this computer | nothing else changes |

Keeping your health or your finances here? The two databases stay on this computer, never in a note, and are yours to fill. `11 Databases/README.md` says what goes in each. Deleted one and want it back, empty: `python3 _System/Tools/new-database.py health` (or `finance`).

## Good to know

- **Your files stay yours.** Plain text in a folder on your computer (and, if you keep them, two SQLite files in 11 Databases): no account, no lock-in. Back it up like any folder; Obsidian Sync, iCloud and Dropbox all carry it.
- **The look:** Settings, ICOR Interface: Gradient or Flat, and where a note's properties show (on top, folded, under the note, or only in the right sidebar).
- **`_System`** holds the structure, templates and tools your AI and the plugins use. It is hidden in the file tree and kept out of search and the quick switcher; ICOR Interface shows it.
- **Everything is in the navigation on the left**: Today, Write, Inbox, Journal, Planner, My Life, Map, your notes and contacts, the Workbench, and Tools, where every other plugin's button lives. Your bots are in the **Bots** tab in the left sidebar, beside the navigation (ICOR Agents). ICOR Interface's settings bring Obsidian's ribbon and file tree buttons back if you want them.

## Learn the method

[myicor.com/obsidian](https://myicor.com/obsidian): the home of ICOR for Life, with this folder, the plugins and what is new.

[The ICOR Journey](https://app.myicor.com/journey) on myICOR: the courses this folder puts into practice.

ICOR for Life is an experiment from Tom's Tool Lab: it may change from one release to the next. Source available under the PolyForm Shield License 1.0.0 from 3.0.0 (earlier versions stay MIT), see `LICENSE.md`.
