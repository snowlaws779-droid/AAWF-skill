# Claude Code

Claude Code picks a Skill from its description, and on a short follow-up it can skip the Skill altogether. To make sure the AAWF method is used for coding, setup adds one line to the user's own `~/.claude/CLAUDE.md` (create the file if it doesn't exist; never change a project's CLAUDE.md):

```
For any task that writes, changes, fixes, reviews or tests code, load the aawf-coding Skill before your first other tool call.
```

That line is about 30 tokens per session. Remove it to switch the behaviour off.
