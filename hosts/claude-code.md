# Claude Code

Claude Code picks a Skill from its description, and on a short follow-up it can skip the Skill altogether. To make sure the AAWF method is used as soon as the user gives real work (and not on a greeting), setup adds one line to the user's own `~/.claude/CLAUDE.md` (create the file if it doesn't exist; never change a project's CLAUDE.md):

```
When a message gives you real work, load the matching AAWF Skill (aawf-coding for code) before your first other tool call. A greeting, casual chat or a message that only says work is coming needs none.
```

That line is about 45 tokens per session. Remove it to switch the behaviour off.
