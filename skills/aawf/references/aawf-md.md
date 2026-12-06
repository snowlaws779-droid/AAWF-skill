# AAWF.md: the project map

AAWF.md is a short note about a project that the assistant reads first, so a new chat does not start from zero. It is a plain, visible file at the project root. The user can open and edit it. AAWF never uploads it.

## Read it first

1. Before reading the project, look for `AAWF.md` at the project root.
2. Read only the entries the task needs. Use them as pointers, then open the real files they name.
3. The real files win. If an entry disagrees with the code or documents, trust what you just read and note the conflict. If the conflict is about a user decision, keep the user's note and ask.
4. An entry marked `unverified`, or one whose date or commit is older than the files it describes, is a hint to check, not a fact.

## Offer to create one

When the project has no AAWF.md and the work will span more than one chat, offer to create one. Ask first; the user can say no. Start from the [blank template](aawf-md-template.md). Fill in only what you actually checked and mark the rest `unverified`. Keep it to about 200 lines. Link to long detail instead of copying it.

## Update it at the end

At the end of a task, update only the entries the task changed, and the checkpoint: what is done, what is open, and the next step. Re-read the file just before saving, so you keep edits made meanwhile. Keep user notes and decisions. Give each changed entry a date and a commit, or file hashes when there is no commit. Leave the file alone when nothing in it changed. If you cannot write files, give the user the exact lines to change.

## What goes in it

| Section | What it records |
| --- | --- |
| Purpose and guidance | What the project is for, its limits, and links to its own guidance files. |
| Components and entry points | Main areas with their paths, what calls them, what they depend on, and their checks. |
| Constraints and decisions | Rules that must hold and choices the user made, with where they came from. |
| Approved workflows | Links or IDs of the workflows this project uses. Not their full text. |
| Checkpoint | What is done, what is open, and the next step. |
| Related projects | Only projects the user named, and how they connect. A link gives no access. |

## The hidden folder

Only installed Skills live in a hidden folder (for Claude Code, `~/.claude/skills/` or `.claude/skills/` in a project). The tool that installs them manages that folder. AAWF.md is not a Skill and stays visible at the project root.

Keep passwords, keys and private data out of AAWF.md. Reading and updating it needs no AAWF account or tool call.
