# Connected tools

Read this once, when AAWF tools are connected and the task needs more than the Skill's one opening `aawf_prepare_task` call and one save. Then open only the file that matches:

| Situation | Read |
| --- | --- |
| The user's usual way isn't found, or `aawf_prepare_task` needs more than the Skill says to send | [preparation](preparation.md) |
| Recalling or saving a note, a note by address, a note the answer left out, which project to name | [memory](memory.md) |
| A saved workflow: using, fetching, listing, drafting, its limits | [workflows](workflows.md) |
| A report or savings estimate the user or an approved workflow asks for, or a Learning report that was refused or needs more than the Skill says | [reporting](reporting.md) |
| The user turned on improvement reports | [learning](learning.md) |
| Another AAWF tool, archive, history or restore | the rest of this file |

A refused opening call: if `aawf_prepare_task` doesn't accept `memory` or `project`, make one `aawf_recall_context` call with the same project and query instead, and keep the workflow part of the answer.

## Other tools

Some AAWF tools are not listed directly. Run one with `aawf_use_tool(name, arguments)`, only when the task needs it. If unsure of the inputs, send the name alone and the exact inputs come back. Bad inputs also return them. IDs are UUIDs (use the `project_id` a save or recall result returned; never guess one), versions are 32 hex characters, and `?` marks an optional input.

- `aawf_get_context_bundle(project_id, documents:[{document_id, known_version_id|null}] 1-4)`: several notes at once
- `aawf_document_history(project_id, document_id)`: a note's versions
- `aawf_restore_document(project_id, document_id, version_id, expected_version_id)`: make an old version current
- `aawf_manage_memory(project_id, document_id, expected_version_id, action:archive|recover)`: hide a note from recall or bring it back
- `aawf_list_memory_projects()`: every memory project's name, keywords and ID, newest first
- `aawf_list_workflows()`: the user's saved workflows and AAWF's open suggestions, with their ids
- `aawf_draft_workflow(definition, workflow_id?, expected_revision?, suggestion_id?)`: save a workflow as a draft; it never turns one on
- `aawf_prepare_workflow(task, complexity:simple|moderate|complex|large, requested)`: older plan check
- `aawf_get_workflow_preferences(skill_context?)`: the user's approved preferences
- `aawf_calculate_impact(comparison)`: a requested savings estimate only; collect its inputs first
- `aawf_report_task`: older reporting call; use `aawf_finish_task` instead

Find only the tool you need (limit=1 where the host supports it) and reuse its definition.

## Advanced memory

- **Options when offered:** `aawf_get_saved_context` takes `materialize=true` for the full checked text and `include_checkpoint_warnings=true`; `aawf_recall_context` takes `max_content_bytes=8192` and `response_format="compact"`. `aawf_get_context_bundle` fetches several known notes, only those the task needs.
- **Checkpoints:** a good one holds the goal, the accepted state, exact constraints and numbers, decisions with their sources, the open issue and the next step. Keep sources and uncertainty in the text; put at most four `evidence_refs` in metadata. Give a bounded `ttl_seconds` only when a note should expire sooner than the default.
- **Archive and history:** `aawf_manage_memory` hides a note from normal recall or brings it back; `aawf_document_history` lists versions; `aawf_restore_document` makes an old version current. Deleted or expired notes can't be recovered. Don't renew a note only to keep it longer.
- **Exact changes since a version:** only with the exact earlier text in hand and a receiver that checks the result. Otherwise ask for the full note.
- **Other assistants:** every assistant connected to the same AAWF account shares the same notes and projects; each needs its own connection with the memory permissions. Chat histories, attachments and caches don't move between assistants.
