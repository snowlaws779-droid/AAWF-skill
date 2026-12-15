# Claude Code

Claude Code picks a Skill from its description, and on a short follow-up it can skip the Skill altogether. To make sure the AAWF method is used for coding, setup adds one line to the user's own `~/.claude/CLAUDE.md` (create the file if it doesn't exist; never change a project's CLAUDE.md):

```
When a message asks for code work now (write, change, fix, review or test code), call the aawf-coding Skill in your first message, together with your opening reads (AAWF.md first) and, if AAWF tools are connected, one ToolSearch for aawf_prepare_task and aawf_save_material. A message that only announces work needs no Skill.
```

The Skill loads alongside the first reads instead of taking a round trip of its own. That line is about 80 tokens per session. Remove it to switch the behaviour off.

An older version of this line ended "before your first other tool call". Replace it with the line above: the old one costs one extra round trip per session.
