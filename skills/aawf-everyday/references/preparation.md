# AAWF preparation of the task

Before a bigger task, AAWF can get the user's workflow and notes ready in one call: `aawf_prepare_task`. It delivers an approved workflow and recalls project notes the task is missing. It takes no pasted context and never sends the task text to another service.

## When to call it

Call it only for a concrete need:

- the task needs the current version of an approved workflow, or
- the task is missing a project fact that a saved note should hold.

If no approved workflow matches the task and no needed note is missing, don't call it. Do not call it for facts already visible, for a self-contained task, or only because a task is large, a chat is long or a connection exists. Do not call it just to get a route or a forecast. Reuse its result until something changes.

## What to send

- `task.description`: a short, factual description. Add `kind`, `difficulty` and any turn, dependency or missing-context hints you know.
- `memory`: the `project_id` (or `project` with its name and keywords, see [memory](memory.md)) and a focused query for the missing fact. Set `required=true` when the task cannot be done without it. Never invent IDs.
- `workflow_id`: an ID from the approved workflow index, when the current workflow is needed.
- `workflow_format_version: 2` on every call. If the answer says v2 is not enabled (`compatibility_required`), retry once without it, and keep using v1 for the rest of the chat.

## Reading the result

Use the result directly. `features_used` lists what actually ran. `skipped` or `bypassed` means nothing changed. `unavailable` does not prove a note is missing. Keep any incomplete-search, omission or conflict warning and fetch only what is still needed. Preparation never saves, records, learns or edits a Skill by itself. See [memory](memory.md) for recall rules.
