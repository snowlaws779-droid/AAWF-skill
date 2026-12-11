# Coding

Work in few, full steps. In one message, make every call that doesn't need another's result: the next reads and searches, or edits to different files. Keep dependent steps in order. Use a task list only for more than about six steps.

Find before you read: search for the name, then read that code with a line range; read a whole file only when it is short or mostly changing. Trace the path from input to output: every caller and test, dependent exports, configuration and fixtures. Don't re-read a file unless something else changed it. Keep unrelated code intact.

Name the requirement behind any added feature, wrapper or option. Choose the first complete solution: the project's own components and helpers, then standard or platform operations, then installed dependencies, then new code; an existing operation beats hand-built control flow. Keep the project's interfaces, native types and shared styles, and the result readable, usable and polished as requested.

Fix shared causes and every affected caller. Edit files rather than rewrite them; where you can't, give a patch that applies or the complete files. Comments explain reasons that aren't obvious. No placeholders, code golf or speculative flexibility.

While working, run the narrowest test or lint check that covers the change, in quiet mode, keeping only the end of its output. Add a focused regression test for risky logic (parsers, money, security); trivial edits need none. Check required UI actions, sizes, keyboard access and overflow. Run the project's full check once at the end; repeat a check only after a change, a failure or an open risk.

For a fact the code depends on, use the project's files first, otherwise one search and at most one page per fact; record it with its source where the task asks.

Finish with one status check (a change summary, not the full diff) and a short report: what changed, the checks run, any limit; no code or diffs. Requested notes and changelogs take the length asked. Then stop.
