# Learning

AAWF can learn from the user's feedback and suggest small improvements to a Skill. Read this only when the user has turned on improvement reports and the tools offer `skill_context`. It is not something to run on every task.

## What gets recorded

- Pick one stable agent ID for this assistant and keep it in the host's settings, not in a shared file.
- Record the host, model and effort when you know them. Leave the rest `null`.
- Name only the field Skill you used, and take a SHA-256 of the installed file's exact bytes. If you can't read the file, skip automatic reporting. Never make up a hash.
- Pass `skill_context` to `aawf_get_workflow_preferences` at the start of a task, and include it with a consented task report.

Feedback comes from the user on the website, never from the assistant rating itself. Five separate finished tasks with the same setup make a report. Retries of one task count once. Silence is not a yes.

## Turning feedback into a change

- All-positive feedback keeps the Skill as it is.
- The same specific problem three times can justify one small proposed change. Vague or mixed feedback means asking the user.
- A report is a guess to test, not a proven improvement.

Before editing anything, show the user the exact change and why it should help, keep a backup, and get their yes. Only edit a personal copy of the Skill, never AAWF's own rules, permissions or backend. Test the change on the same kind of task, counting the extra work it took. A change is worth keeping only if it holds up on new tasks with at least about 5% less total work and no drop in quality.

After an approved edit, record `skill_application` (report ID, hash before, hash after) with the next task report. To roll back, restore the backup first and then record it. Changing the file or the model starts a fresh round of feedback.
