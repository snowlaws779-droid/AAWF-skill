# Direct shared-task continuation

Reuse visible checkpoints. Resume the next unfinished action; do not reconstruct project history, reopen accepted choices or repeat checks on unchanged inputs merely because the chat/assistant changed. Refresh specific stale/conflicting facts or affected checks after changes. Stored assertions remain unverified.

For essential missing text, call `aawf_get_saved_context` once at existing UUID project_id/document_id: response_format=compact, known_version_id=null without retained text. When exposed, materialize=true returns full `context.content` with server hash verification, provenance and warnings. That verifies stored bytes, not source claims or host receipt. Otherwise use the documented delivery receiver; never hand-write cryptography. A version alone is no baseline. Reuse the result; bundle only independently required records. Discover only the needed tool, limit=1 where supported. No search before an addressed read.

Require the same account/shared workspace connection, each host's scopes and enabled saving. Preserve addresses; workflow IDs are not destinations. Clarify missing addresses. Set include_checkpoint_warnings=true when exposed; pass only delivery to exact receivers. Preserve source validity, conflicts, incompleteness and expiry; null validity is unknown.

Save an authorized useful changed handoff once: goal, accepted state, exact constraints/numbers, decisions/sources, open issue and next action. Include reusable checks with actual scope/status. Preserve required records verbatim and source uncertainty. Paths/links do not replace essential text or prove destination access. Use a new event UUID, bounded TTL, latest expected_version_id and real receipt. No periodic/unchanged save. Advanced deltas/permissions need [details](mcp-workflow.md).

Checkpoint metadata accepts at most four `evidence_refs`: use parent-source labels, such as the dossier filename. Keep every item-level source ID/citation in the saved text; do not duplicate that full list in metadata or drop provenance after an argument error.

Required recall/save needs no Respan vote. An unattempted/unavailable/partial read cannot prove absence; disclose the limitation and request a pasted handoff when blocked. No blind retries. Histories, attachments, reasoning, caches and quotas do not synchronize. No routine report. Count construction, instructions, schemas, saves/reads and failures across actual reuse against a concise handoff; no predicted reuse credit or savings guarantee.
