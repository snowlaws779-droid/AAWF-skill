# Workflows

A workflow is the user's saved way of doing one kind of task. The user writes and approves it on the AAWF website. Only the approved (active) version counts; drafts do not.

## Use a workflow

1. If a matching approved workflow is already visible in the chat or in this Skill's `workflows/index.json`, use it. Read the index only to find a match, then load just that workflow.
2. Fetch the current version only when the task needs it: the user asks for the latest version, or there is a concrete reason to think the copy is out of date. Never on every message.
3. To fetch it, call `aawf_prepare_task` once with a short `task.description`, the matching `workflow_id`, `task.explicit_preparation=true` and `workflow_format_version: 2`. If the answer says v2 is not enabled (`compatibility_required`), retry once without `workflow_format_version`. Keep the returned version visible and reuse it.

## Limits

- A workflow grants no permissions. Its steps run only through connections the host already has.
- Fetching workflows needs the `workflow:prepare` permission and the owner's workflow-sharing switch. Memory has its own permissions.
- A workflow ID is not a project or note address. Use a binding the user gave, or ask.
- Automatic actions are tied to the approved version, the named tool and the named resource. If the host cannot enforce those limits, ask before any outside change. After an unclear write, check before retrying.
- A paused, stopped or deactivated workflow allows nothing further.
- If AAWF is not connected, use a sufficient approved copy and say if it may be out of date. Never invent tools, notes or finished actions.

Report on a task only when the user asks or the approved workflow requires it. See [reporting](reporting.md).
