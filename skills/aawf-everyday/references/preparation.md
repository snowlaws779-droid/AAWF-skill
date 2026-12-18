# AAWF preparation of the task

`aawf_prepare_task` gets the user's workflow and project notes ready in one call. It delivers an approved workflow and recalls the project's notes. It takes no pasted context and never sends the task text to another service.

## When to call it

Call it once, with your first reads:

- in a fresh chat, for the first task that isn't a self-contained short ask. Saved rules and preferences apply even when the user doesn't say "usual": a summary "for my manager" or a message to a colleague follows the format, reader rule or sign-off they saved in another chat, and a fresh chat can't see those without this call;
- later in the chat, only when the user refers to their usual way, checklist or workflow (that is a saved workflow, not a note) or to earlier work or rules not yet recalled.

A self-contained short ask needs no call: a calculation, conversion, translation or lookup, or a fix or rewrite whose rules are all in the message. Neither does a small code change the request spells out, unless it names saved work or the user's usual way. Nor does a task whose saved rules are already visible: if the AAWF server instructions already show the user's saved rules, follow those and call only for a workflow or note the task still needs. Don't call it for facts already visible, or only because a task is large, a chat is long or a connection exists. Don't call it just to get a route or a forecast. Reuse its result until something changes.

## What to send

- `task`: a short, factual `description`, its `kind` and `difficulty`, and any turn, dependency or missing-context hints you know.
- When the user names their usual way, format, checklist or process: quote their own sentence in `description` (a workflow is matched on its name and trigger words, and a paraphrase can drop them), set `kind` to what they get back (`everyday` for a short answer or summary, `research` for checked facts or a review, `work` for a document or plan, `coding` for code) and set `explicit_preparation: true`. Without it a `small` task gets no workflow lookup at all. If the reply lists the workflow but didn't match it, call once more with its `workflow_id`.
- `memory`: `project: {name, keywords}` (see [memory](memory.md)) and a focused `query`. Set `required=true` when the task can't be done without the notes. Never invent IDs.
- `workflow_id`: only an ID from the approved workflow index, when the user named that workflow.

If the answer says `memory` or `project` isn't accepted, make one `aawf_recall_context` call with the same `project` and `query`, and keep using the workflow part of the answer.

## Reading the result

Use the result directly. Standing rules in it apply for the whole task. `features_used` lists what actually ran. `skipped` or `bypassed` means nothing changed. `unavailable` doesn't prove a note is missing. Keep any incomplete-search, omission or conflict warning and fetch only what is still needed. Preparation never saves, records, learns or edits a Skill by itself.
