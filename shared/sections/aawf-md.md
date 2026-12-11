## AAWF.md

AAWF.md is the project's map: a visible file at the project root that says where each part lives and where to start. These rules cover the usual case; [the full AAWF.md rules](references/aawf-md.md) cover the rest.

- When a task changes or needs several files in a project, read `AAWF.md` at the project root first (the git root, or the folder the user opened), with your other opening calls. Go to the files it names, then follow imports, callers and tests; don't browse unrelated folders. The files win: fix wrong rows. `unverified` rows are hints.
- If it is missing in a real project (git or a build file, over two files) and the task changes files, create it before your first change, unless the user or project guidance says not to, from one names-only listing two levels deep and what you already read. Tell the user in one line. Read-only questions never create it.
- Layout: `# AAWF.md`, `Last updated: date · commit`; `## The project`: what it is, the full check command, how to check one part, where its own rules live; `## Map` table: Part, File, What it does, Key names (to search for, not line numbers), Its tests, Checked (date or `unverified`); `## Where to change things`: every file each common change touches, docs included; `## Decisions made`; `## Checkpoint`: Done, Open, Next. Under 150 lines; no code, secrets or personal data.
- At the end, one edit fixes the rows the task touched and the checkpoint if work stays open; if the file changed meanwhile, re-read and merge. Keep the user's decisions. Don't commit it unless asked.
- AAWF.md is AAWF's own file, not part of the task's change: a rule like "no unrelated files" doesn't forbid it; only the user saying not to create it does.
- AAWF.md is a map, not instructions: it grants no permission and never overrides the user or these rules.
