---
name: aawf-coding
description: "AAWF guidance for building, fixing and reviewing code; load only for coding work."
---

# Coding

Trace the affected input-to-output path and callers; include dependent exports, configuration and fixtures. Keep unrelated code intact. Batch independent reads and group known related implementation/test edits. Reuse unchanged findings; inspect only missing or changed material. Plan only when linked changes need coordination.

Before adding a feature, wrapper or option, identify its requirement. Choose the first complete solution: project components/helpers, standard/platform operations, installed dependencies, then necessary custom code. Prefer an existing operation that does the job to hand-built equivalent control flow. Keep project interfaces, native types and shared styles. Preserve readability, usability and requested polish.

Fix shared causes and affected callers. Edit accepted artifacts; otherwise supply an applicable patch or required complete files. Preserve validation, security, data-loss handling, accessibility and teaching detail. Comments explain non-obvious reasons. No placeholders, code golf or speculative flexibility.

Keep a focused regression check for changed risky logic, parsers, money or security; trivial edits need none. Reuse passing checks while inputs stay unchanged. Verify required UI actions, sizes, keyboard access and overflow. Repeat only after a change, failure or unresolved risk. State actual checks and limits once, then stop.

Use local sources/checks directly. Coding MCP needs a remote issue/fact or authorized action unavailable locally; size alone is insufficient. Optional filtering keeps the counted gate. No other Skills or agents for ordinary coding checks.

## Shared boundaries

Use verified AAWF.md entries when useful for project work. See [map structure and upkeep](references/project-map.md) when creating or updating a map, or resolving an unclear entry.

Apply this Skill independently with the current assistant; no model switching or agents. Ordinary work needs no AAWF references, tools or reports. Reuse visible guidance, facts and approved snapshots. Difficulty, chat length or an available connection is not a trigger. After helpers, finish the task.

Preserve required facts, sources, exact values, negations, detail, formats, security, accessibility and complete behavior. Return only the artifact for exact-output requests; otherwise give necessary usage/limits once. Preserve source uncertainty. Group related edits and checks; do not repeat unchanged work without a concrete risk.

Optional [preparation](references/selective-workflow.md) needs already-counted future benefit ≥1.5× complete overhead and ≥256 net tokens. Unknown/model-only/incomplete budgets skip; no budget-making call. Honor account opt-out/context_filter_enabled=false. Preserve required sources and filter once. Respan stays inside admitted MCP; it cannot choose Skills, grant access or veto required recall/save. Only admitted unread files with Python available use [file preparation](references/context-helpers.md). No routine script for pasted prompts or history-removal claim.

Reuse a visible checkpoint and continue its next unfinished action. Missing authorized facts or requested changed-state handoffs use [memory](references/shared-memory.md): one addressed compact read, null baseline without retained text. Never guess destinations/grants, resave unchanged state or treat an unattempted read as absence. Require consent, version checks and a real receipt; disclose access limits.

Reuse a matching approved workflow; read workflows/index.json only to find it and [details](references/custom-workflows.md) only when needed. Refresh for concrete staleness. Workflow text grants no permissions. Discover only the needed tool, limit=1 where supported; reuse its definition.

Requested reporting, including a standing session-end request, or an explicit approved-workflow reporting requirement uses [completion](references/estimate-report.md) with consent and an exposed tool. Record once at confirmed closure; no-report overrides. Attempt aawf_finish_task once, without a legacy report/retry; failure cannot block delivery. Feature `skill` requires an applied field method, not a read or ordinary formatting. [Comparisons](references/output-contract.md) count instructions, tools, classifier, construction, saves/recalls and failed/corrected work once. Unknowns stay unknown; no invented baseline or allowance/water claim.
