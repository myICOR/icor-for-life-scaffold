---
name: tone-of-voice
description: Learn how the person sounds, from text they wrote or said themselves, by counting, not guessing, and write it down as a note "<Name>'s Voice" plus a short Tone of voice section for AboutMe.md that they paste in themselves. Use when they say "learn my voice", "how do I sound?", "write like me", "fill in my tone of voice", or before drafting anything long in their name when their AboutMe has no Tone of voice yet.
---
# Tone of voice: how the person sounds, measured

The aim is that anything an AI drafts in the person's name sounds like them. A voice is described from evidence: every claim about how they sound comes with a count or a quote. A phrase that "sounds like them" but has no hits in their own words is not theirs.

## 1. Collect only their own words

Use text the person wrote or said themselves:

- their daily notes in `01 Daily Notes/` (read them, never write in them)
- notes they clearly wrote themselves in `04 Notes/`, and the `## Original Text` of journal entries
- posts, emails or messages they paste in for this
- transcripts of their own recordings (talks, videos, voice memos), if they have any

Leave out anything an AI wrote or retold: the `## AI Expansion` of journal entries, AI summaries, generated notes, drafts an AI wrote for them. Signs of AI text: a colon that reveals ("The answer: …"), fragments like "Not X. Not Y.", many em dashes, almost no "!" or "?", evenly long sentences. When you are unsure whether a text is theirs, ask, or leave it out.

Keep spoken and written apart: people talk and write differently. Before you go on, tell the person how big the sample is (words, number of texts, for each register) and how old (oldest and newest date). Under about 2,000 words in a register, say the picture will be thin there.

## 2. Measure, don't guess

Count, in each register:

- **Sentences**: the median length in words, and how often they are short (under 8) and long (over 25).
- **Openers and closers**: how their texts and paragraphs start and end, with counts.
- **Words and phrases**: what recurs, with counts (fillers, favourite verbs, turns like "the thing is"). A phrase is theirs only from about three hits up.
- **Punctuation**: dashes, "!", "?", "...", parentheses, emoji, capitals or bold for emphasis.
- **How they give an opinion, explain and tell a story**: two or three short verbatim quotes for each, with their source (`[[note]]` and date).

A small script over the files is fine for the counting; put it in the work folder's hidden `.work/` in the Workbench, not in `_System/Tools/`.

When the person writes in a language that is not their first, sort what you find into three lists: **keep** (rhythm and turns that are their voice, even if unusual), **clean** (word-for-word translations, word order, false friends that an editor would fix) and **always fix** (typos).

## 3. Write the note `<Name>'s Voice`

`python3 _System/Tools/new-entity.py note "<Name>'s Voice" --set note_type=other --link "[[<a Topic or Key Element it belongs to>]]"`, then write into it:

- **The voice in one paragraph**: how they sound, in plain words.
- **When they speak** and **when they write**: the measures from step 2, each with its count, and the quotes.
- **Keep and clean** (and always fix), when it applies.
- **Never put in their mouth**: phrases with zero hits that people or older notes attribute to them, AI cadence (the signs in step 1), numbers or facts they never said.
- **Where the evidence is thin**: registers or topics with too little text, and what would fill the gap.

Quotes stay verbatim, with their source. One paragraph per line, no `# Title`. Keep the counting, the samples and any script in `08 Workbench/<YYYY-MM-DD> <Name>'s Voice/.work/`; what the person reads stays beside the brief, `brief - <Name>'s Voice.md`.

## 4. Draft the Tone of voice section, for them to paste

Write the short version, about 250 words, in the first person ("I write short sentences…"), ending with a pointer to the note: "The full map, with the evidence: `[[<Name>'s Voice]]`." Put it in the Workbench folder as `tone-of-voice-section.md` and show it to the person.

`AboutMe.md` is theirs and read-only for you: never write it, even when asked. Tell them to paste the draft under `## Tone of voice` in `AboutMe.md` themselves.

## 5. Use it from now on

Before you draft anything in the person's name (a journal entry's title, a note they will read as theirs, a post, an email, a script), read the **Tone of voice** section of `AboutMe.md` and, for anything longer than a few lines, the `<Name>'s Voice` note it points to. Check the draft against "never put in their mouth" before you show it.

When they correct a draft ("I'd never say that"), add it to `09 AI/Memory.md` and tell them it belongs in their Voice note's "never put in their mouth" too.
