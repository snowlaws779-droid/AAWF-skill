# Claude Code

The AAWF Skills are model-invoked: Claude Code, like the Claude, ChatGPT and Gemini apps, reads each Skill's description and loads the one that fits the task by itself. The user can still ask for one by name, for example `/aawf-coding`. The Skills work without anything on this page. Setup doesn't need to add anything to `CLAUDE.md`.

This optional line only covers the two things Claude Code's description matching got wrong in our runs. A user who sees either one can add it to their own `~/.claude/CLAUDE.md` (never a project's CLAUDE.md):

```
AAWF Skills: when I give multi-step work, even as a short follow-up, load the one Skill whose description fits, with your first reads. For a quick ask or a small edit I spell out, load none and call no AAWF tool, unless I name saved work or my usual way.
```

Why it exists, measured on Claude Code with Opus 5.5 high:

- On a short follow-up, Claude Code sometimes skipped the Skill and lost the coding method on real work. The first sentence is for that.
- On a small code change that named a saved checklist (a new command line flag with its test and a changelog message, 18 Dec), it loaded `aawf-coding` in both sessions, wrote a new AAWF.md and saved a handoff note each time: about half more than plain Claude on a task of about $0.5. The same Skill saved 15 to 34% on features, bug fixes and reviews. The second sentence is for that. Fetching the saved checklist with one `aawf_prepare_task` call was right, and stays.

Why the line is short and optional: text in CLAUDE.md is paid for in every session, whether AAWF is used or not. The line it replaces was about 2.2 KB (about 550 tokens) of the roughly 1,350 tokens AAWF added before the first reply, and self-contained quick asks (a rewrite, a conversion, a fact from a supplied file, a translation) cost 25% more with no Skill loaded and no AAWF call. This line is about 60 tokens. What the old line said now lives where it is paid for only when used: each Skill's description says when to load it, and the first lines of each Skill say to do a small or self-contained task directly, with no AAWF.md, no AAWF call and no save unless the user names saved work or asks to remember something.

Not measured yet: the round 15 descriptions and this line. If a bench run shows Claude Code loads the right Skill on follow-ups and none on small edits without the line, leave it out.

Older versions of setup added a long line that began "When a message gives you multi-step work, load the one AAWF Skill for its kind in your first message". Delete it, or replace it with the line above.
