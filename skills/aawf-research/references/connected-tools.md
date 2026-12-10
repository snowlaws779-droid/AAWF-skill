# Connected tools

Some AAWF tools are not listed directly. Run one with `aawf_use_tool(name, arguments)`, only when the task needs it. If unsure of the inputs, send the name alone and the exact inputs come back. Bad inputs also return them. IDs are UUIDs, versions are 32 hex characters, and `?` marks an optional input.

- `aawf_get_context_bundle(project_id, documents:[{document_id, known_version_id|null}] 1-4)`: several notes at once
- `aawf_document_history(project_id, document_id)`: a note's versions
- `aawf_restore_document(project_id, document_id, version_id, expected_version_id)`: make an old version current
- `aawf_manage_memory(project_id, document_id, expected_version_id, action:archive|recover)`: hide a note from recall or bring it back
- `aawf_list_memory_projects()`: every memory project's name, keywords and ID, newest first
- `aawf_prepare_workflow(task, complexity:simple|moderate|complex|large, requested)`: older plan check
- `aawf_get_workflow_preferences(skill_context?)`: the user's approved preferences
- `aawf_calculate_impact(comparison)`: a requested savings estimate only; collect its inputs first
- `aawf_report_task`: older reporting call; use `aawf_finish_task` instead

Find only the tool you need (limit=1 where the host supports it) and reuse its definition.
