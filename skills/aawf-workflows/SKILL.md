---
name: aawf-workflows
description: "Show the user's saved AAWF workflows and AAWF's suggestions for new ones: the user types /aawf-workflows or asks to see or list them. Not for writing, changing or running a workflow."
---

# AAWF Workflows

Show the user their saved AAWF workflows and AAWF's open suggestions. This Skill only reads: it never saves, changes or switches anything.

If AAWF tools are connected, call `aawf_use_tool` once, straight away:

```json
{"name": "aawf_list_workflows", "arguments": {}}
```

Answer with one compact list, in the order returned, adding nothing:

- Workflows: one line each, with the name, the state (on; draft, not on yet; or on, with a newer draft not on yet) and what it is used for.
- Suggestions: one line each, with the title and why AAWF suggests it. If there are none, say so in a few words.

Leave the ids out of the answer. End with one line of next steps, only those that apply:

- Draft a suggestion, or change a workflow: you can do it when the user says which one, with the `aawf-create-workflow` Skill and that row's ids.
- Turn a workflow on or off: only the user can, on the AAWF website, Workflows page. Never say you did.

If AAWF is not connected, or the tool is missing or refused, say so in one line and that the list is on the AAWF website, Workflows page. Never show workflows from earlier in the chat as the current list.
