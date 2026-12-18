# Claude Code

The AAWF Skills are model-invoked: Claude Code, like the Claude, ChatGPT and Gemini apps, reads each Skill's description and loads the one that fits the task by itself. The user can still ask for one by name, for example `/aawf-coding`.

AAWF adds no line to `CLAUDE.md`, and setup must not write one. The Skills work by description alone, as in the apps.

## Delete the old line

Older versions of setup added a line to `~/.claude/CLAUDE.md`: a long one that began "When a message gives you multi-step work, load the one AAWF Skill for its kind in your first message", or the short optional one from round 15 that began "AAWF Skills: when I give multi-step work". Delete either one.

Why: text in CLAUDE.md is paid for in every session, whether AAWF is used or not. The long line was about 550 tokens. Measured on Claude Code with Opus 5.5 high (18 Dec, series R2 to R4, arms started together, cost against plain Claude, which got the saved workflows and notes pasted into its prompt; "Model-invoked" is these Skills with no line, on the AAWF server with the matching instructions):

| Family | Sets | Long line (before) | Model-invoked |
| --- | --- | --- | --- |
| Small code change naming "my usual release checklist" | 5 | +52% | +14% |
| Self-contained quick asks (two families) | 2 | +20% | +4% |
| Everyday messages ("my usual sign-off", "same as last time") | 2 | +32% | +24% |
| Quick summary in "my usual format", for a manager | 2 | +36% | +42% |
| Work briefing with a saved workflow | 1 | +4% | -16% |
| Bug fix | 2 | -5% | -2% |
| Review and fix | 1 | -38% | -41% |

Hidden tests and checks passed at least as often as before, and the small change still followed the whole saved checklist (code, test, changelog, man page) without writing AAWF.md. A blind Sonnet judge scored the three non-coding families 39.5 of 48 model-invoked, 39 before and 36 plain. Few sets per family, so single numbers are noisy.

What the lines used to say now lives where it is paid for only when used:

- Each Skill's description says when to load it and when not to: not for a self-contained ask, and not for a small code change the request spells out, even one that names a saved checklist.
- `aawf-everyday`'s description is the trigger for a short message, rewrite, summary or calculation that refers to the user's usual way, saved preferences or an earlier chat. Without it, one session made six recall calls instead of one `aawf_prepare_task`.
- The first lines of each Skill say to do a small task directly: no AAWF.md, no handoff note, and one `aawf_prepare_task` only when the request names saved work or a usual way. The handoff note is for multi-step work.
