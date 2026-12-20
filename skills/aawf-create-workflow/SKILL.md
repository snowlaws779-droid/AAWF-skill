---
name: aawf-create-workflow
description: "Draft or change an AAWF workflow: the user types /aawf-create-workflow, says \"save this as a workflow\", or accepts AAWF's offer to save one. Not for running or listing workflows."
---

# AAWF Create Workflow

Write the user's way of doing one kind of task as a workflow and save it as a draft on their AAWF website. A draft does nothing until the user turns it on there. A change to a saved workflow is a draft too.

## Write it

Take it from this chat (the steps that worked, not first attempts), from the user's description, or from an AAWF suggestion the user accepted. A suggestion's steps are a starting point: rewrite them as commands with placeholders. Write it straight away. Ask at most one question, only for something that changes the workflow and can't be inferred, such as who the output is for.

Every later task that uses the workflow reads all of it, so keep it short. The server rejects anything over these limits, counted in characters:

- `name`: 64.
- `trigger`: 180. The words a later request would use, not one task's details: "weekly update from meeting notes".
- `kind`: `coding`, `research`, `work`, `everyday` or `mixed`.
- `instructions`: 600. The standing rules: format, length, reader, sources to use or avoid.
- `steps`: 1 to 6, each 320, in the order that worked. Each is a command, with placeholders such as `<notes>` for one task's details. A step is a string or `{instruction, tool?, resource?, skip_if?}`.
- `output`: 240. What is produced and where it goes.
- Optional: `checks` (what to verify before finishing) and `required_inputs`, each up to 6 items of 160; `fallback`, 240, which the server fills if left out.

Never include secrets, personal data, people's names or pasted file contents.

## Save it

If AAWF tools are connected, call `aawf_use_tool` in the same turn. Don't ask first: a draft changes nothing.

```json
{"name": "aawf_draft_workflow", "arguments": {"definition": {
  "name": "Weekly update",
  "trigger": "weekly update from meeting notes",
  "kind": "work",
  "instructions": "For the team. Plain text, under 200 words.",
  "steps": [
    "List the decisions and open actions in <notes>.",
    {"instruction": "Add the dates that changed since <last update>.", "skip_if": "no earlier update is given"}],
  "output": "The update in the chat, ready to send.",
  "required_inputs": ["The meeting notes"]
}}}
```

Inside `arguments`, next to `definition`, add:

- `suggestion_id`, when the workflow comes from an AAWF suggestion.
- `workflow_id` and `expected_revision`, to change a saved workflow or draft. Both come with a save result. If the user names a workflow whose ids aren't in this chat, get them first with `{"name": "aawf_list_workflows", "arguments": {}}`. A change replaces every field, and that list holds no workflow text: when the text isn't in this chat, ask the user to paste it from the Workflows page. Never guess it.

Then tell the user in one or two lines what was saved, and that it does nothing until they turn it on at the AAWF website, Workflows page. Never say it is active or try to turn it on. If the result says it was not saved (draft limit, workflow limit, out of date, not found), say so plainly and do what it says.

If AAWF is not connected, or the tool is missing or refused, show the workflow as short labelled text with the same fields, for the user to paste into "New workflow" on the AAWF website.

A workflow grants no permissions. A step that uses an outside tool still asks before any outside change; the server refuses automatic steps from an assistant.
