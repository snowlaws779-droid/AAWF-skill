#A user's no-report instruction overrides an approved-workflow reporting requirement.

 Requested completion and estimated savings

Reporting is explicit, not automatic. Only a user request or an already-approved workflow that explicitly requires it justifies one `aawf_finish_task` attempt, with reporting consent and the exposed tool. Enabling permission alone is not a request. Keep existing workflow requirements until a revised workflow is approved. Use a new task UUID and actual features; never invent assistance, usage or acceptance. Do not also issue the legacy report, retry a denial, resume a stopped task just to report or block delivery. Exact formats win. Final recording stays separate from operational costs.

Use null for unknown quality acceptance, baseline, operational tokens, and reporting tokens. Operational tokens include instructions, normal tool schemas/calls/results, decision help, retries, and corrections. Final reporting is excluded only from operational overhead and remains a separate usage category included in total observed usage when known. The call cannot know its own complete host-token cost in advance. Assistant reports remain provisional: no inferred subscription saving or net-savings badge. Record matched comparisons through the existing measurement controls only when complete comparable observations exist.

## Optional estimated savings

When reporting is enabled and the current finish schema exposes `estimate`, include it in that same final call only if actual counter counts are already available. Do not make a second reporting/AI call or invent a baseline, cache quantity or complete coverage. The ordinary report omits estimates. Legacy model-estimate fields remain compatibility data, not the current headline method.

If MCP discovery advertises `estimate` as a string, JSON-encode the complete object below once. The service decodes once and applies the unchanged canonical validator. Existing structured callers and REST keep the object contract; REST does not accept a JSON-text estimate. Unknown coverage cannot be made complete by encoding it. No extra tool call is needed.

Use `scope=visible_context` for supplied/retained text only; use `task_scenario` for estimated totals across the task's calls. `before` and `after` each contain uncached `input_tokens`, `output_tokens` and additional `cached_input_tokens`. `overhead` uses the same keys for added AAWF work not already counted in `after`: loaded instructions, tool schemas/results, estimation guidance, Respan decisions, retries and corrections as applicable. Counts are summed across calls; do not multiply them again by turns. Final MCP recording is excluded from all three objects. Set `overhead_complete=false` or unknown token fields to null when scope coverage is missing; the server leaves that estimate unavailable.

Supply difficulty plus available expected/observed turns, call counts, retries and corrections. These are context, not savings multipliers. Difficulty is the assistant's assessment, not a Respan difficulty output. Identify `baseline_basis=observed_comparison` only for an actual comparable baseline; otherwise use `model_counterfactual`, a hypothetical scenario. Use `count_basis=tokenizer`, `model_estimate` or `mixed`. Declare an assumed `model_class=small`, `frontier` or `reasoning` independently of difficulty, or `unknown` to omit environmental figures. Use a like-for-like class for both arms; mixed-model work is only a declared single-profile approximation. Include hidden output work only if supportable; otherwise mark task coverage incomplete or use visible scope. The final answer may still be a forecast when reporting occurs first.

The server computes local PharmaTools methodology 2026-10 estimates, with explicit assumptions and a broad range. Unknown quality remains unknown, and rejected/unfinished tasks do not enter estimated-benefit totals. Estimates are not measured usage, proven avoided calls, subscription-credit savings or measured water. Older clients can omit `estimate`; do not replace an already recorded task to backfill guesses.


## Requested session-end recording

A standing user request to record at session end is an explicit reporting request,
not permission to obtain new scopes. Keep the pending logical-task UUID, actual
features and report-attempt/receipt state in the visible task context. Do not read
or save memory just to maintain this flag. An existing checkpoint may carry it if
that checkpoint is already authorized and useful. Never reopen completed tasks.

Use an explicit user/host end signal. At a natural closure with an unresolved end,
ask once whether the session is finished. Do not infer an end from idle time or
ask after every answer. A refusal or unanswered question leaves reporting pending.
If the host cannot resume after closure, explain the limit once; no background
execution is implied. An exact-format response remains exact.

Once ready and confirmed, attempt aawf_finish_task once per eligible logical task,
after required actions and verification. A session may contain multiple distinct
tasks: do not combine unrelated baselines or resend an already recorded task. With
no actual qualifying feature, do not fabricate one to satisfy the schema.
Check the receipt. A failed or denied attempt is retained, not retried, and does
not prevent delivery. No live account scope or reporting preference is changed.

Recording and display are separate. Keep routine records quiet; display a brief
result when asked at closure or when meaningful new evidence warrants it. Missing
baseline, usage, quality acceptance, or coverage remains unknown. A stored
assistant report is provisional, not measured savings. The call cannot know its
own final host cost in advance. Include recording and the final response in a
separate complete matched measurement when actual usage becomes available; never
subtract them from the headline comparison or recursively report the report.

Generic Main execution, including its read/transform/write helper, is not feature `skill`. Use `memory` for actual checkpoint operations and `verification` for performed checks. Feature `skill` requires a distinct field method actually applied; never add it merely for following Main.
