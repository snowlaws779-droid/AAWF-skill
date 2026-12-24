# Reporting and savings

Read this only when the user asks for a report or a savings estimate, when a workflow they approved says to report, or when a Learning report was refused or its reply is unclear. If the user says not to report, that wins over everything below.

## The Learning report

AAWF reports on its own in one case only: `aawf_finish_task` is listed, which means the user turned Learning on. Then send one report at the end of real multi-step work, in the message that delivers the result. Never for a quick ask, a tiny edit or a self-contained answer. If the tool is not listed, report only when asked.

- `label`: this task in up to 60 characters, such as "Coffee shop website".
- `work_kind`: the general kind of work with every name removed, up to 80 characters, such as "Design a small business website". A coffee shop's site and a racing team's site are the same kind.
- `steps`: 1 to 6 short general lines of what you did, each up to 120 characters.
- `outcome`: use `kept` only with explicit user approval, `redone` if the user asked for a redo or said it was wrong, otherwise `unclear`. Silence and a change of topic count as `unclear`.
- `rating`: only the user's answer to AAWF's quality question: `bad`, `not_great`, `fine`, `good` or `extraordinary`. Never your own view.

No prompts, answers, file contents, secrets or names go in a report. The reply may ask one thing of you:

- A quality question: end your answer with the line it gives, exactly as written. If the user answers, send that as `rating` with your next report. Never ask it unprompted.
- A matching AAWF suggestion: offer once, in one line, to save it as a workflow. If the user agrees, draft it with the `aawf-create-workflow` Skill, with the reply's `suggestion_id` inside the `aawf_draft_workflow` arguments.

A strict output format the user asked for (JSON only, code only) always wins: then add neither line.

## Finishing a task

For every report, call `aawf_finish_task` once per finished task, after the work is checked:

- Use a new task ID and list only the AAWF features you really used.
- Leave anything you don't know as `null`: whether the user accepted the result, the baseline, and token counts. Unknown is not zero.
- Don't retry a refused call, don't reopen a finished task just to report it, and never hold back the user's answer because reporting failed.
- A strict output format the user asked for (JSON only, code only) always wins. Don't add report text to it.
- Don't also call the older `aawf_report_task`.

If the user asked to record at the end of the session, keep the task ID and the features used in view. Wait for a clear end signal. At a natural stopping point you may ask once whether they are done. Several separate tasks get one report each.

## Savings estimates

Include an `estimate` in the same `aawf_finish_task` call only when real counts already exist. Never make an extra call or guess numbers to fill it.

- `before` and `after` hold `input_tokens`, `output_tokens` and `cached_input_tokens`. `overhead` holds AAWF's own added work: instructions, tool definitions and results, retries and fixes. Count each token once. If the provider includes cache reads in input, subtract them from `input_tokens` and put them in `cached_input_tokens`. Leave out the final report itself.
- Use `baseline_basis=observed_comparison` only for a real side-by-side run. Otherwise use `model_counterfactual`, which means "a what-if".
- Use `count_basis=tokenizer`, `model_estimate` or `mixed`.
- If anything is missing, set `overhead_complete=false` and the server shows no estimate.

Unknown usage stays unknown. A shorter answer doesn't prove a saving. An estimate is not measured usage and not a saving on anyone's subscription. Savings figures are always net of AAWF's own cost. Don't turn token differences into energy claims.

## When asked how a result was produced

Report only what you can back up: the setup you saw, the checks you ran and which failed, what context you kept or dropped, and how usage was measured. A report written before the final answer can't know that answer's size.

## Comparing with and without AAWF

For a fair side-by-side test, use the same task wording, model and effort in two fresh chats. Fix the number of tries before starting, keep failed results, and count both sides with the same tokenizer, including AAWF's instructions. Don't rerun until you get the result you want.
