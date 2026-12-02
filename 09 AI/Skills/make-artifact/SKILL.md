---
name: make-artifact
description: Make an artifact in the ICOR for Life folder - one self-contained page (a dashboard, a small website, a mockup, an interactive explainer or a chart) a person asked for - and file it as an artifact note in its own folder, linked to what it serves. Use when the person says "make me a dashboard", "build a small page for…", "a mockup of…", "an explainer I can open", "a chart of…".
---
# Make an artifact

An artifact is one page you build on request, kept as an object: a note (`type: artifact`) with the page beside it in a folder of its own, `04 Notes/Artifacts/<Title>/`. The note says what the page is for and links to what it serves. The page opens in the system browser.

1. **Keeper or throwaway?** A mockup the person will look at once and pick from is work in progress: build it in `08 Workbench/<YYYY-MM-DD> <name>/` and file nothing. File only a page they will open again: a dashboard they use, an explainer they share, a site they keep improving. When unsure, ask.
2. **Connect before you file.** Ask what it serves: a project, a goal, a Key Element or a topic on their My Life map. Find it with `python3 _System/Tools/find-entity.py "<name>"`. If nothing fits, do not file it; keep it in the Workbench and say why.
3. **No health or money in the page.** Never put rows from the health or finance databases in `11 Databases/` in an artifact: a page is a file the person might send. Those databases are looked at where they live, on this computer (`11 Databases/README.md` says how). Offer that instead.
4. **Make the note**: `python3 _System/Tools/new-entity.py artifact "<Title>" --set artifact_type=<dashboard|website|mockup|explainer|chart|other> --link "[[<project, key element or topic>]]" --link "[[<your bot's name>]]"`. It creates `04 Notes/Artifacts/<Title>/<Title>.md` with `entry: index.html`, `version: 1` and `status: draft`. The bot link fills `made_by`; leave it out when you are not one of the person's bots. Never create the folder or the note by hand.
5. **Write the page** as `04 Notes/Artifacts/<Title>/index.html`, and make it self-contained:
   - one file: CSS in a `<style>` and JavaScript in a `<script>`, images as data URIs;
   - nothing from the web: no CDN, no web font, no `fetch`, no form that posts, no link that loads a script, a style or an image from outside. Use system fonts. A chart library is pasted in, not linked;
   - no build step. A page that needs one is built in `.work/` inside the folder (a name that starts with a dot, so Obsidian and Obsidian Sync leave it alone), and only the finished `index.html` stays visible;
   - it works when opened as a file, in a dark and a light browser, and at the width of a phone.
6. **Fill the note**: one or two plain lines on what the page is for, under the properties, and the history below it: `- YYYY-MM-DD, version 1: first version.` Link the people or sources it is about only if the schema gives the note a field for them.
7. **When it changes**: raise `version` with `python3 _System/Tools/set-property.py "04 Notes/Artifacts/<Title>/<Title>.md" version <n>`, and add a dated line at the end of the history saying what changed. Set `status` to `final` when the person says it is done, and to `retired` when they stop using it. Never delete an artifact.
8. **Say how to open it**: the page is `index.html` in the artifact's folder, and it opens in the system browser. In ICOR Holista AI the command "Open artifact" does it from the note.
9. **Write the log**: `python3 _System/Tools/ai-log.py --who <you> --where "04 Notes/Artifacts/<Title>" "<what you made or changed>"`.

**How it is written:** no `# Title` in the note, and one line per paragraph and per list item, never hard-wrapped.
