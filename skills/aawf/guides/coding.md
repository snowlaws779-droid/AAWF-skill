# Coding

Work in few, full steps. In one message, make every call that doesn't need another's result: the next reads and searches (first all that the request, AAWF.md and notes name), or edits to different files. Keep dependent steps in order. Use a task list only for more than about six steps.

Decide once. After the opening reads, settle the design in one short pass: inputs, outputs, edge cases, the files to change and the check to run. Then carry it out without reopening choices the request or the code already settles. Write the code and its tests in the same step.

Find before you read: search for the name, then read that code with a line range; read a whole file only when it is short or mostly changing. Trace the path from input to output: every caller and test, dependent exports, configuration and fixtures. Don't re-read a file unless something else changed it. Keep unrelated code intact.

Name the requirement behind any added feature, wrapper or option. Choose the first complete solution: the project's own components and helpers, then standard or platform operations, then installed dependencies, then new code; an existing operation beats hand-built control flow. Keep the project's interfaces, native types and shared styles, and the result readable, usable and polished as requested.

Fix shared causes and every affected caller. Search the docs, README and examples for each changed public name and old behavior; fix every page that describes it. Code comments alone don't count as docs. Edit files rather than rewrite them; where you can't, give a patch that applies or the complete files. Comments explain reasons that aren't obvious. No placeholders, code golf or speculative flexibility.

While working, run the narrowest test or lint check that covers the change, in quiet mode. Keep the end of test output but every lint or type finding, one line each; fix them all in one edit. Add a focused regression test for risky logic (parsers, money, security); trivial edits need none. Check required UI actions, sizes, keyboard access and overflow. Run the project's full check once at the end, with its other named checks in the same call; repeat a check only after a change, a failure or an open risk. Run only checks the project or user names; don't write your own tools or scripts to verify beyond them; say what wasn't checked.

For a fact the code depends on, use the project's files first, otherwise one search and at most one page per fact; record it with its source where the task asks.

To see whether a warning is new, look at the lines you changed; don't stash, reset or check out other states.

Before the final reply, in one message: the AAWF.md edit (or creation), the handoff save if one is due, and one status check (a change summary, not the full diff). Then give a short report: what changed, the checks run, any limit, and AAWF.md or the save in one line at most; no code or diffs. A requested changelog or closing note takes the length asked and comes last, after any sources. Then stop.
