# AAWF preparation of the task

`aawf_prepare_task` gets the user's workflow and project notes ready in one call. It delivers an approved workflow and recalls the project's notes. It takes no pasted context and never sends the task text to another service.

## When to call it

Call it once, with your first reads:

- in a fresh chat, when a workflow, saved rule or missing project detail is relevant. Saved rules and preferences apply even when the user doesn't say "usual": a summary "for my manager" or a message to a colleague follows the format, reader rule or sign-off they saved in another chat, and a fresh chat can't see those without this call;
- later in the chat, only when the user refers to their usual way, checklist or workflow (that is a saved workflow, not a note) or to earlier work or rules not yet recalled.

A self-contained short ask needs no call: a calculation, conversion, translation or lookup, or a fix or rewrite whose rules are all in the message. Neither does a small code change the request spells out, unless it names saved work or the user's usual way. Nor does a task whose saved rules are already visible: if the AAWF server instructions already show the user's saved rules, follow those and call only for a workflow or note the task still needs. Don't call it for facts already visible, or only because a task is large, a chat is long or a connection exists. Don't call it just to get a route or a forecast. Reuse its result until something changes.

## What to send

- Give `task.description` a short factual description. Keep the user's workflow name and trigger words. Leave out names of people, secrets and unrelated text.
- Set `task.explicit_preparation` to true when the user asks for a saved workflow, usual way, format or checklist, even on a short task. If an index comes back, fetch by ID only when one entry clearly matches. Ask which one if still ambiguous.
- Add `memory` only for needed notes. Supply a focused `query` and a verified `project_id` or `project: {name, keywords}` (see [memory](memory.md)). Never invent IDs.
- `workflow_id`: only an ID from the approved workflow index, when the user named that workflow.

If the answer says `memory` or `project` isn't accepted, make one `aawf_recall_context` call with the same `project` and `query`, and keep using the workflow part of the answer.

## Reading the result

Use the result directly. Standing rules in it apply for the whole task. `features_used` lists what actually ran. `skipped` or `bypassed` means nothing changed. `unavailable` doesn't prove a note is missing. Keep any incomplete-search, omission or conflict warning and fetch only what is still needed. Preparation never saves, records, learns or edits a Skill by itself.
