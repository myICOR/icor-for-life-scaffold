---
name: make-canvas
description: Draw or tidy an Obsidian canvas the person can read at a glance - a flow, a customer journey, a process, a map of ideas - with lanes, a few colours that mean one thing each, notes as cards, short lines and nothing overlapping. Use when the person says "put it on a canvas", "draw the flow", "map this out", "make the canvas readable", "continue my flow", or selects cards and asks you to build on them.
---
# Make a canvas

A canvas is read, not searched: the person should understand it at a glance. Work on an open canvas through the live view (ICOR Agents' `canvas_edit`), never by writing the `.canvas` file, so they see each change and nothing they have not saved is lost. Without ICOR Agents, or when the canvas is not open, edit the file itself (below).

## Before you draw
1. **Look first.** Read the board (`read_open`, or `on_screen` for what is selected). Note what the person made themselves: their cards, their wording, their colours. Their cards are sacred: move them only when they ask for a new layout, never rewrite or delete them.
2. **Pick one reading direction.** Flows read left to right, steps over time read top to bottom. Never both in one flow.
3. **Pick the colours and write the key first.** At most four meanings, one colour each, the same on the whole board, for example: purple = trigger (an event that starts or moves something), blue = something that gets sent or produced, red = missing or not built, plain = what a person does. The key is one small card at the top left. A colour that means nothing is noise: leave cards plain.

## Lay it out
4. **Lanes for anything with stages.** One row per lane, read left to right: the actor's step in the first column, its trigger in the second, what follows in the next columns. Everything that belongs to one lane stays on its line, so lines stay short and horizontal.
5. **One column per role.** Every card of one kind sits in the same column on the whole board: all the person's steps in one column, all triggers in the next, the emails after them. Never shift a few cards sideways to dodge a line; move the whole column to give the line space instead.
6. **Centre each lane on one line.** The cards of a lane share a horizontal centre: a small step or trigger card sits at the vertical middle of the taller cards next to it, not at their top edge. Then every arrow in the lane is straight. (Card's y = lane centre − its height ÷ 2.)
7. **A card that leads into two lanes sits between them.** A choice ("free or $9") or a step that starts two things (the download starts the email track and the work in the vault) goes in the gap between the lanes it feeds, so both arrows are equally short.
8. **Sections get more air than lanes.** Lanes that belong together are 40 to 60 px apart; a new section (the paid path after the free one) starts after a clearly bigger gap, about 150 to 200 px, so the eye sees the break without a box.
9. **A grid, not a pile.** Same width for cards of one kind, the same gap everywhere inside a section, columns that line up. Size each card to its text so no card is half empty; long text belongs in a note, not a card.
10. **Notes as cards, not copies.** When a card stands for something that has its own note (an email, a lesson, a project), put the note on the board (`add_note`), so editing it on the canvas edits the note. Never paste a note's text into a text card: one fact lives in one note.
11. **Short lines, few labels.** Connect only neighbours. A line that would cross other cards means the layout is wrong: move the cards instead. Label a line only when the label says something the cards don't ("day 3", "$9", "no").
12. **Continue the person's style.** When you build on their cards, write like them: the same casing, length and point of view.

## Check before you say it's done
13. **Read the board back** and check: no two cards overlap (compare x, y, width and height), no line passes through a card, every colour matches the key, nothing the person made has changed except where they asked.
14. **Show it:** `zoom` to what you made. Say in one or two lines what is where; never say a card was added unless the tool said so.

## Without ICOR Agents: the `.canvas` file
Any AI can follow this skill by editing the file, as long as the canvas is **not open** in Obsidian (an open board saves over the file). A `.canvas` file is JSON Canvas (jsoncanvas.org): `{"nodes": [...], "edges": [...]}`.
- **A card** is a node: `{"id", "type": "text" | "file" | "link" | "group", "x", "y", "width", "height"}`, plus `text` for a text card, `file` (the note's path in the vault) for a note card, `url` for a link, `label` for a group. Ids are unique; make new ones (16 hex characters), never reuse one.
- **Colour** is `"color": "1"` to `"6"` (red, orange, yellow, green, cyan, purple) or a `#hex`; no `color` means plain.
- **A line** is an edge: `{"id", "fromNode", "toNode", "fromSide", "toSide"}`, sides `top`, `right`, `bottom`, `left`; for left-to-right lanes use `"fromSide": "right", "toSide": "left"`. An optional `label`.
- **Size text cards to their text**: about 260 px wide, and a height of 60 px for one line plus 24 px for each further line, so nothing spills over the card below.
- **Keep what you did not make**: change only the nodes and edges you add or were asked to change, keep everything else byte for byte, and write valid JSON (read the file back and parse it before you say it is done).
