Your bots, one folder each. A bot is a chat with a name, a face, a role and a memory, and one conversation that never ends. ICOR AI Chat shows them in its Bots tab, in the left sidebar beside Files; without it, any AI can be one of them.

| In a bot's folder | What it holds |
| --- | --- |
| `BOT.md` | who it is: `name`, `description` (one line), `face` (its shape), `section`, `pinned`, `lead`; the body is its role in plain words. It reads like a Claude Code subagent file, so other tools can use the same bot. |
| `Memory.md` | what only this bot keeps: facts that stay true across conversations. `09 AI/Memory.md` is shared by every bot. |
| `Conversation/YYYY/MM/YYYY-MM-DD <Bot> conversation.md` | its conversation, one note a day, written as you talk and never rewritten. |

**One bot is the lead** (`lead: true`): you talk to it first, it knows the other bots, and it is the only one that makes new ones. Yours is **Larry**, ready in `Larry/`: rename him, change his face or rewrite his role any time. To get a new bot, ask Larry (the **+** in the Bots tab opens his chat).

**Any AI can be a bot.** Read its `BOT.md`, its `Memory.md` and the end of its last conversation note, then answer as that bot, and add to its conversation note what was said.

The order of your sections is kept in this note's `sections` property.
