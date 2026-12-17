# Claude Code

Claude Code picks a Skill from its description, and on a short follow-up it can skip the Skill altogether. To make sure the AAWF method is used as soon as the user gives multi-step work (and not on a greeting or a short request), setup adds one line to the user's own `~/.claude/CLAUDE.md` (create the file if it doesn't exist; never change a project's CLAUDE.md):

```
When a message gives you multi-step work, load the one AAWF Skill for its kind in your first message, without asking, together with your opening reads (AAWF.md first) and, if AAWF tools are connected, one ToolSearch for aawf_prepare_task and aawf_save_material: aawf-coding for code, aawf-research for facts and sources, aawf-work for documents and plans; if that Skill isn't installed, aawf. Never load two for one request. Answer a short request (a quick answer, message, rewrite, translation or summary) directly, with no Skill and no AAWF.md; use an AAWF tool only if it names the user's usual way or earlier work (aawf_prepare_task with their sentence as task.description, kind everyday, explicit_preparation true) or asks you to remember something (aawf_save_material). A greeting, casual chat or a message that only says work is coming needs none.
```

The Skill loads alongside the first reads instead of taking a round trip of its own. A short request loads no Skill: measured on short everyday requests, loading one added about half to the cost for no reliable gain. `aawf-everyday` remains for apps without this line, and as the Everyday guide of `aawf`. The line is about 170 tokens per session. Remove it to switch the behaviour off.

Older versions of this line said "before your first other tool call" or loaded `aawf-everyday` for short requests. Replace them with the line above.
