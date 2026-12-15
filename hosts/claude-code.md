# Claude Code

Claude Code picks a Skill from its description, and on a short follow-up it can skip the Skill altogether. To make sure the AAWF method is used as soon as the user gives real work (and not on a greeting), setup adds one line to the user's own `~/.claude/CLAUDE.md` (create the file if it doesn't exist; never change a project's CLAUDE.md):

```
When a message gives you real work, load the one AAWF Skill for its kind in your first message, without asking, together with your opening reads (AAWF.md first) and, if AAWF tools are connected, one ToolSearch for aawf_prepare_task and aawf_save_material: aawf-coding for code, aawf-research for facts and sources, aawf-work for documents and plans, aawf-everyday for short requests; if that Skill isn't installed, aawf. Never load two for one request. A greeting, casual chat or a message that only says work is coming needs none.
```

The Skill loads alongside the first reads instead of taking a round trip of its own. That line is about 110 tokens per session. Remove it to switch the behaviour off.

An older version of this line said "before your first other tool call". Replace it with the line above: the old one costs one extra round trip per session.
