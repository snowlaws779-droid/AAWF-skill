# Optional personal skill improvement

Evaluate a proposed change on the same task rubric, agent, module, host/model/effort and verified baseline file. Include primary work, retries, failed and rejected attempts, and all skill/tool/evaluation overhead without overlap. Both outputs must be owner-accepted without critical regressions. Unknown or self-estimated usage preserves the current skill. A verified net improvement of at least 5% justifies further held-out evaluation, not activation from a single pair. Keep existing held-out gates, approval for the exact diff and a rollback backup. Account for instruction overhead under the host's actual usage rules; never assume it applies only once.

Load only when the owner enables skill-improvement reports and the live tool schemas expose skill_context. This is not another sub-skill or a routine per-turn tool call. The server cannot see native thumbs ratings, wake a chat, edit host files or train the underlying provider model merely through MCP.

## Capture the exact scope

Use one stable, user-selected agent UUID for this personal assistant profile. Retain it through the host's supported settings, not a shared skill file. Record the actual host, model and effort when known; leave unavailable labels null. Select only the module used. Compute SHA-256 from the exact installed target file bytes; do not substitute the ZIP hash, a remembered hash or a guess. If agent identity, module or file bytes are unavailable, skip automatic scoped reporting and use a manual report/proposal. Never fabricate installation evidence.

At a justified task boundary, pass skill_context in aawf_get_workflow_preferences only if supported. Reuse that receipt for the task. Include the same context with a consented aawf_report_task completion, matching host/model/effort. No extra report-only generation is needed. If the schema is older, omit the optional fields. Website owner feedback, not assistant self-rating, supplies the observations. Five distinct completed tasks in one exact scope create a report when enabled; manual generation also requires five. Retries or revisions of one task count once. Silence is not acceptance.

## Review before editing

All-positive reports preserve the current skill. Three repeated, specific issues can justify one targeted proposal. Mixed or vague feedback asks for clarification. Reports are hypotheses, not verified improvements.

An owner-approved report may be returned by the existing preferences tool; only the exact connection, agent, host/model/effort, module and baseline hash receives it. Approval of a report authorizes preparing a proposal, not applying an unseen diff. Verify the local hash again. Work in a personal copy, show the narrow diff and its expected benefit, preserve successful behavior, and get approval before editing. Do not rewrite AAWF's backend, global skill, safety rules or permissions from feedback. Test affected requirements and count edit/evaluation overhead. Preserve a backup and decline a stale target. If the host cannot edit an installed skill, provide a small manual patch and supported upload/update instructions.

After an actual approved edit, record supported skill_application fields (report_id, before_sha256, after_sha256) with a valid task report using the prior context baseline. Do not report unchanged files as applied. The website labels this as an agent declaration; an owner can confirm or record rollback. Neither declaration proves deployment, improved quality, credit savings or environmental savings. Restore the local backup through the host before recording completed rollback; the website cannot restore a remote/local skill file.

Changing file hash or model/effort starts a separate feedback cohort. Disabling improvement reports deletes their batches/reports; learning withdrawal and reset stop collection and retrieval. Reports expire no later than their source tasks. Re-enabling begins with future feedback, without replaying earlier ratings.
