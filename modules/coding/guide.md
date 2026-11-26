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
