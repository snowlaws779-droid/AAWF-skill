# Reporting and savings

Read this only when the user asks for a report or a savings estimate, or when a workflow they approved says to report. AAWF never reports on its own. Turning reporting on in settings is permission, not a request. If the user says not to report, that wins over any workflow.

## Finishing a task

Call `aawf_finish_task` once per finished task, after the work is checked:

- Use a new task ID and list only the AAWF features you really used.
- Leave anything you don't know as `null`: whether the user accepted the result, the baseline, and token counts. Unknown is not zero.
- Don't retry a refused call, don't reopen a finished task just to report it, and never hold back the user's answer because reporting failed.
- A strict output format the user asked for (JSON only, code only) always wins. Don't add report text to it.
- Don't also call the older `aawf_report_task`.

If the user asked to record at the end of the session, keep the task ID and the features used in view. Wait for a clear end signal. At a natural stopping point you may ask once whether they are done. Several separate tasks get one report each.

## Savings estimates

Include an `estimate` in the same `aawf_finish_task` call only when real counts already exist. Never make an extra call or guess numbers to fill it.

- `before` and `after` hold `input_tokens`, `output_tokens` and `cached_input_tokens`. `overhead` holds AAWF's own added work: instructions, tool definitions and results, retries and fixes. Leave out the final report itself.
- Use `baseline_basis=observed_comparison` only for a real side-by-side run. Otherwise use `model_counterfactual`, which means "a what-if".
- Use `count_basis=tokenizer`, `model_estimate` or `mixed`.
- If anything is missing, set `overhead_complete=false` and the server shows no estimate.

Unknown usage stays unknown. A shorter answer doesn't prove a saving. An estimate is not measured usage and not a saving on anyone's subscription. Savings figures are always net of AAWF's own cost. Don't turn token differences into energy claims.

## When asked how a result was produced

Report only what you can back up: the setup you saw, the checks you ran and which failed, what context you kept or dropped, and how usage was measured. A report written before the final answer can't know that answer's size.

## Comparing with and without AAWF

For a fair side-by-side test, use the same task wording, model and effort in two fresh chats. Fix the number of tries before starting, keep failed results, and count both sides with the same tokenizer, including AAWF's instructions. Don't rerun until you get the result you want.
