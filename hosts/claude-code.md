# Claude Code

The AAWF Skills are model-invoked: Claude Code, like the Claude, ChatGPT and Gemini apps, reads each Skill's description and loads the one that fits the task by itself. The user can still ask for one by name, for example `/aawf-coding`.

AAWF adds no line to `CLAUDE.md`, and setup must not write one. The Skills work by description alone, as in the apps.

## Delete the old line

Older versions of setup added a line to `~/.claude/CLAUDE.md`: a long one that began "When a message gives you multi-step work, load the one AAWF Skill for its kind in your first message", or the short optional one from round 15 that began "AAWF Skills: when I give multi-step work". Delete either one.

Why: text in CLAUDE.md is paid for in every session, whether AAWF is used or not. The long line was about 550 tokens. Measured on Claude Code with Opus 5.5 high (18 Dec, one set per family, cost against plain Claude, which got the saved workflows and notes pasted into its prompt):

| Family | Long line | No line | Short line |
| --- | --- | --- | --- |
| Self-contained quick asks (two families) | +28%, +20% | +11%, +6% | +19%, +11% |
| Small code change naming "my usual release checklist" | +44% | +40% | +39% |
| Everyday messages ("my usual sign-off", "same as last time") | +30% | +33% | +28% |
| Quick summary in "my usual format", for a manager | +25% | +43% | +31% |
| Review and fix | -21% | -23% | -12% |

Quality was about equal in every arm. One set each, so a single number is noisy; the clear result is that quick asks cost least with no line, and no family needs one.

What the lines used to say now lives where it is paid for only when used:

- Each Skill's description says when to load it and when not to: not for a self-contained ask, and not for a small code change the request spells out, even one that names a saved checklist.
- `aawf-everyday`'s description is the trigger for a short message, rewrite, summary or calculation that refers to the user's usual way, saved preferences or an earlier chat. Without it, one session made six recall calls instead of one `aawf_prepare_task`.
- The first lines of each Skill say to do a small task directly: no AAWF.md, no handoff note, and one `aawf_prepare_task` only when the request names saved work or a usual way. The handoff note is for multi-step work.
