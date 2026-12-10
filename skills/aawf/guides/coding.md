# Coding

Trace the affected path from input to output and its callers, including dependent exports, configuration and fixtures. Keep unrelated code intact. Batch independent reads and group related code and test edits. Reuse unchanged findings; inspect only missing or changed material. Plan only when linked changes need coordination.

Before adding a feature, wrapper or option, name the requirement it meets. Choose the first complete solution: the project's own components and helpers, then standard or platform operations, then installed dependencies, then new code. Prefer an existing operation to hand-built control flow that does the same job. Keep the project's interfaces, native types and shared styles. Keep the code readable and the result usable and polished as requested.

Fix shared causes and every affected caller. Edit the accepted files; otherwise supply a patch that applies, or the complete files needed. Keep validation, security, protection against data loss and accessibility. Comments explain reasons that aren't obvious. No placeholders, code golf or speculative flexibility.

Check with the project's own test and lint commands; never install packages or tools only to verify. Keep a focused regression check for changed logic that is risky: parsers, money, security. Trivial edits need none. Reuse passing checks while their inputs are unchanged. Check required UI actions, sizes, keyboard access and overflow. Repeat a check only after a change, a failure or an open risk. State the checks you actually ran and their limits once, then stop.

Use local sources and checks directly. AAWF tools are for a remote fact or an authorized action that isn't available locally; the size of the task alone is not a reason.
