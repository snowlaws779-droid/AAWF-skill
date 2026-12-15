# Coding

Never:

- start a subagent (Agent or Task tool), except the one page fetch under facts below;
- stash, reset or check out other states (to see whether a warning is new, look at the lines you changed);
- search more than once per fact;
- give AAWF.md, its ID line or the handoff save a message of their own;
- touch what the task doesn't call for: no changelog entry, extra file or clean-up nobody asked for.

Work in few, full steps. In one message, make every call that doesn't need another's result: the opening reads and searches (all that the request, AAWF.md and notes name), or edits to different files. Use a task list only for more than about six steps.

Decide once. After the opening reads, settle the design in one short pass: inputs, outputs, edge cases, the files to change and the check to run. Then carry it out without reopening choices the request or the code already settles. Write the code and its tests in the same step.

Find before you read: search for the name, then read that code by line range; a whole file only when it is short or mostly changing. Trace input to output: callers, tests, dependent exports, configuration and fixtures. Don't re-read an unchanged file.

Every added feature, wrapper or option needs a requirement. Use the first complete solution: the project's own helpers, then standard or platform operations, then installed dependencies, then new code. Keep the project's interfaces, types and styles.

Fix shared causes and every affected caller. Search the docs, README and examples for each changed public name and old behavior, and fix every page that describes it. A new public type, option or function gets its own docs entry with an example, as full as the project's other entries; code comments aren't docs. Test each new behavior and its edge cases as thoroughly as the project's own tests do. Edit files rather than rewrite them. No placeholders or speculative flexibility.

While working, run the narrowest test or lint check that covers the change, in quiet mode. Keep the end of test output but every lint or type finding, one line each; fix them all in one edit. Check required UI actions, sizes, keyboard access and overflow. Run the project's full check once at the end, with its other named checks in the same call; repeat a check only after a change, a failure or an open risk. Run only checks the project or user names, no scripts of your own, and say what wasn't checked.

For a fact the code depends on, first try a local primary check: the project's files, an installed tool's own output, or package metadata fetched without installing. Otherwise one search. If a page is still needed and only a subagent can fetch it, send one subagent, once, for all facts together. If a source refuses, write "not verified: <source> refused" and move on. Record each fact with its source where the task asks.

Before the final reply, in one message: the AAWF.md edit, the handoff save if one is due, and one status check (a summary, not the full diff). Then report briefly: what changed, the checks run, any limit, and AAWF.md or the save in one line; no code or diffs. A requested changelog or closing note takes the length asked and comes last. Then stop.
