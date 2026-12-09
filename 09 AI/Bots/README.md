Your bots, one folder each. A bot is a chat with a name, a face, a role and a memory, and one conversation that never ends. ICOR Agents shows them in its Bots tab, in the left sidebar beside the navigation; without it, any AI can be one of them.

| In a bot's folder | What it holds |
| --- | --- |
| `<Name>.md` | the bot itself, `type: bot`: `name`, `description` (one line), `face` (its shape), `section`, `pinned`, `lead`, `model`, `voice`, `voice_speed`, `voice_language`; the body is its role in plain words. Because the note is named after the bot, `[[Holista]]` anywhere is a link to it. It reads like a Claude Code subagent file, so other tools can use the same bot. |
| `<Name> memory.md` | what only this bot keeps: facts that stay true across conversations. `09 AI/Memory.md` is shared by every bot. |

**Its conversation** is in `09 AI/Conversations/YYYY/MM/`, one note a day, `YYYY-MM-DD <Name> conversation.md`, `type: conversation` with a `bot` property that links to the bot (`bot: "[[Holista]]"` for Holista), written as you talk and never rewritten. The notes you named with `@` and the notes it worked on are links in it. `Bots.base` here shows every bot; `09 AI/Conversations/Conversations.base` every conversation.

**Bots talk to each other without blocking you** (ICOR Agents 2.1). A bot or session sends another a message (`message_bot`) and carries on; the answer comes back later as a folded side thread in its chat. Your own messages always go first. What you must decide or should know from such an exchange (a question only you can answer, a blocker, a change to anything live, a finished result) shows as a card in the chat where it began. Work handed over stays open until the session it went to reports it finished. A thread carries 8 messages before you're asked whether they go on.

**Promises are kept in sight.** When a bot says it will do or report something later, it records the promise (`track_promise`) and closes it with its report. A session that owes something and goes quiet for 15 minutes gets a reminder; if it stays quiet, you get a card. After a reload, sessions that owe something carry on by themselves. The command "Open the sessions board" shows every session of every bot, what it is doing and what it promised.

**A bot starts a nested session on its own** when a job needs its own focus or will run over many turns (a build, a launch, a long research), as Claude Desktop does, and tells you its name. When a conversation drifts into a second topic, it proposes one.

**One bot is the lead** (`lead: true`): you talk to it first, it knows the other bots, and it is the only one that makes new ones. Yours is **Holista**, myICOR's guide, ready in `Holista/`: rename her, change her face or rewrite her role any time. To get a new bot, ask Holista (the **+** in the Bots tab opens her chat).

**Any AI can be a bot.** Read its note, its memory and the end of its last conversation note, then answer as that bot, add to its conversation note what was said, and write a bot's name and the notes you mean as wikilinks.

The order of your sections is kept in this note's `sections` property.
