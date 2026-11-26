# Lean execution attribution

AAWF preview.49 adapts solution-selection and change-completeness ideas from
[Ponytail](https://github.com/DietrichGebert/ponytail/blob/main/skills/ponytail/SKILL.md),
reviewed on 21 October 2026: prefer suitable existing code, standard/platform
features and installed dependencies before new implementation; trace affected
callers and preserve correctness boundaries. The AAWF wording and cross-field
integration are adapted for its existing scope and permissions.

Preview.50 extends the decision approach to Research, Work and Everyday using
AAWF's own field-specific rules. Source sufficiency, targeted revision and direct
everyday completion are adaptations for those fields, not Ponytail benchmark results.

Preview.52 rechecks the upstream Skill and 7 October agentic benchmark on 23 October:
take the first complete solution, retain native value types and avoid speculative
wrappers. AAWF additionally batches independent reads/checks and reuses unchanged
evidence to address observed tool-round-trip overhead. These are hypotheses until
tested. Ponytail's headline token reduction measures output tokens; its benchmark
disables agent Bash and evaluates delivered code afterwards. It is not directly
comparable to AAWF's total-input-plus-output execution accounting. See
[upstream methodology](https://github.com/DietrichGebert/ponytail/blob/main/benchmarks/results/2026-10-07-agentic.md).

Preview.54 uses the recorded Sol pilot to reduce routine guide loading and split
implementation/test steps. Memory guidance resumes accepted state at the next
unfinished action instead of repeating discovery. These AAWF-specific changes are
local candidates; contract checks and smaller instructions do not prove model savings.

This reference is attribution, not another Skill or mandatory reading. No Ponytail
plugin, hook, mode, telemetry, automatic audit or benchmark claim is installed.
Its Claude Code results do not establish AAWF consumer-chat allowance savings.

## Ponytail license notice

MIT License

Copyright (c) 2026 DietrichGebert

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
