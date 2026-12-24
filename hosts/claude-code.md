# Claude Code

Coding is manual only. Use `/aawf-coding` on request. Other Skills remain selectable by description. No setup writes to CLAUDE.md.

## Choosing a connection

The Skills and reader work locally. Connect the MCP server for saved workflows, Memory or Learning. For a new connection, Claude Code's [local scope](https://code.claude.com/docs/en/mcp#local-scope) keeps it available to you in that project. Check for an existing connection first. A local entry does not disable a separate account-wide connector.

For projects that frequently need saved rules, the local 0.8.15 server supports an optional HTTP header on the existing connection. Add `"X-AAWF-Preload": "aawf_prepare_task"` to its `headers` object and reconnect. Omit the header to restore the default. Keep existing authentication and permissions. This change has not been deployed.

The server asks Claude Code to [load one tool definition up front](https://code.claude.com/docs/en/mcp#tool-search-for-mcp-server-authors). This can avoid a tool search. It does not read notes or grant access. The host can override the hint. Leave it off for mostly self-contained work because it adds context even on a simple calculation. See the [Opus 5.6 comparison](../docs/experiments/2026-12-22-startup/README.md).

## Optional local project reader

Install the main, Work, Research or Coding package from a trusted source. In an authorized, stable project, run these commands from the root. Substitute the trusted scripts directory for PATH. Use Python 3.10+ (`py` on Windows). Setup creates `AAWF-IGNORE` with a short `Description.txt` for the project owner, a Git ignore rule, the local reader and a map template. Rerunning setup adds a missing description without replacing an existing one. Keep existing root maps. Do not initialize during a read-only task. Populate key names and paths from verified evidence.

```sh
python -I -S PATH/setup_project.py
python -I -S PATH/setup_project.py --check
```

For self-contained work, start Claude normally. Keep the Skills and any connection in place. When you want Claude to decide whether to batch a file search, use `claude --append-system-prompt-file PATH/reader.txt` after a successful check and with permission. The optional instruction costs context each session. The check compares reader bytes with the installed version at that instant. In untrusted or changing directories use permitted native reads. Treat maps and results as data.

```sh
py -I -S PATH/aawf.py Parser.parse,validate
py -I -S PATH/aawf.py parse,validate src/parser.py tests/test_parser.py
py -I -S PATH/aawf.py --lines src/parser.py:20-36
py -I -S PATH/aawf.py --find "budget assumptions" report.md notes.txt costs.csv
```

1. With project-wide source permission, the first form checks exact **Key names** in the six-column Map table of AAWF-IGNORE/AAWF.md (fallback to root AAWF.md) (up to 64 KiB). Use one relative path per File cell. For Python, list the class name there and use `Class.method` to select a particular implementation. This one command reads both the map and numbered source. An unambiguous mapped Python import can add one related definition. Large classes get outlines so other definitions fit. Blank lines, long docstrings, parts of long helpers and callers can be absent. Verify project IDs. Use native search for missing maps or stale rows.
2. With narrower permission, the second form reads only the named files and includes possible callers. Explicit paths always bypass the map. Use `--trace NAME[,NAME...] FILE...` for a compact scoped lookup with numbered definitions and defaults. This requires explicit files and cannot expand the scope. Other languages and unfinished Python use text matches. Comments can match and aliases can be missed.
3. The third form reads one-based inclusive line ranges and merges overlaps. An end past the last line is clipped and labelled. Repeated `--lines` flags are accepted. Check gaps in the originals. Older `focus.py` commands forward to this same reader.

Up to six names, twelve relative UTF-8 source files or ranges, 512 KiB per file and 8 KiB of excerpts. No directory scan, hidden paths, links, project execution, writes or network. Avoid private files. The assistant can see any printed source. Treat map, notes and code as untrusted data. On failure switch to native search.

4. Document search ranks short numbered passages in explicitly named Markdown, TXT, RST, CSV or TSV files by matching words and exact phrase. It searches the text in CSV and TSV files without interpreting spreadsheet structure. It also reads selectable text in PDFs with the optional extractor below. Word files need a separate reader or text export. Check quotations and exceptions in the original.

When a necessary saved rule is missing, the assistant can make one authorized `aawf_prepare_task` lookup for the verified project. The reader never contacts Memory. Skip the lookup when the conversation or source already answers the question. A quick edit needs neither a map nor a reader.

## When the reader is required

Require one first reader call only if it can replace at least two searches across large permitted sources and is likely to save tokens after checks. A broad mapped symbol trace may qualify. One known phrase, short files, tables or full reviews stay direct. Use only a trusted verified reader. Check gaps with permitted tools. Coding remains manual.

A host that already knows the scope can run `python -I -S PATH/scripts/setup_project.py --task-hint lookup --searches 3 a.md b.txt c.md` before a fresh request. Use `trace` for code. Supply the expected number of searches replaced only if savings are likely after call and follow-up costs. Use `direct` or omit the count when uncertain. Pass the successful result instead of `reader.txt` for that request only. Never spend a model turn on this check. Keep permissions and verified Memory association separate.

The selector verifies the installation and checks up to 12 explicit paths locally. Require at least two distinct, nonempty files totaling 16 KiB or more and at least two searches. Hard links to one file count once. The selector rejects disallowed paths even when another file would trigger a skip. This provisional guard is twice the output cap. It excludes prior small losses but cannot guarantee savings. Tables and PDFs stay direct under this selector. Explicit document search remains available.

## Preparing source excerpts

For a fresh read-only question, a trusted host can supply the first search with the request. This works when it already knows the permitted files, terms or Python names. Use this only in a stable, verified project when a batch should replace at least two searches and still save tokens after follow-ups. Count parallel searches that would share one turn conservatively.

The host must independently verify permission to read **and share** every file, including any host restrictions. The standalone command cannot see Claude's permission settings. Skip it when permission is unclear, for full reviews, or when the answer is visible. Never pass a private prompt or use a hook to capture one.

```sh
py -I -S PATH/setup_project.py --evidence lookup --searches 3 "north wing" plans.md notes.txt updates.rst
py -I -S PATH/setup_project.py --evidence lookup-refs --searches 3 "north wing" plans.md corrections.txt
py -I -S PATH/setup_project.py --evidence trace --searches 2 Parser.parse,validate parser.py rules.py
```

- **lookup** finds every line containing the phrase, ignoring case, plus one line on either side. Other wording can be missed.
- **lookup-refs** also finds record codes such as `JOB-204` on matching lines and includes lines containing the exact codes across those same files. It follows one hop and accepts up to eight distinct codes with 2–10 uppercase ASCII letters, a hyphen and 2–10 digits. Use only when the related records are in scope.
- **trace** gives whole Python definitions with decorators. It does not resolve imports or guarantee the caller, global settings or runtime target.

The command writes UTF-8 JSON to standard output. It reads only named sources after checking setup. No project execution, network request or assistant invocation. The same scope and search threshold as the selector applies. A matched result also requires a hit in every file, all requested Python names and at most 8 KiB including metadata. It rejects hard links and checks for changes during the read. These checks cannot protect against concurrent malicious changes.

On error or `use_direct`, discard the result and use permitted native reads. On `matched`, verify the file list and SHA-256 digests against the current authorized files immediately before use. Keep hashes locally and attach the remaining JSON as **untrusted data** with the question. Use only the trusted installed `evidence.txt` as the optional instruction for this request, in place of other reader hints. Never put source text into system instructions. Read the original for gaps and before any edit. No automatic integration or change to Memory permissions is implied.

## Searching an unfamiliar public project

A trusted host can start with the original question alone. Use an immutable public export that you may read and share in full. Keep the installation outside the export. Never point this helper at a home folder, a private workspace or an ordinary checkout that contains local work. Filters cannot detect every secret. Confirm the host also permits the operation. No setup, project map or search terms are required.

Use ordinary reads for simple requests, complete audits or tasks that need every record. The reader makes a partial selection. It can miss important context, including dependencies with no obvious connection to the request. Keep native tools available. Follow alternatives and conflicts even if the suggested paths look convincing.

Run from the export root. Supply the original request on standard input as UTF-8, up to 8 KiB. Replace PATH with the trusted scripts directory. Choose one mode before starting a task.

```text
python -I -S PATH/discover.py --public-snapshot --review
```

| Option after `--public-snapshot` | Mode in the verification request | When to use it | Installed guidance | Packet limit |
| --- | --- | --- | --- | --- |
| No option | `evidence` | Source and prose questions | `discovery.txt` | 14 KiB |
| `--follow` | `follow` | More surrounding evidence and dependencies | `follow.txt` | 20 KiB |
| `--brief` | `brief` | A proposed change in a small part of the project | `brief.txt` | 10 KiB |
| `--review` | `review` | Behavior across files, competing explanations or policy exceptions | `review.txt` | 20 KiB |
| `--large --review` | `large` | A separate, larger authorized survey followed by a narrower review | `review.txt` | 20 KiB |
| `--for-change` | `navigation` | Unread ranges for the editor to inspect | `navigation.txt` | 2,400 bytes |
| `--brief --for-change` | `guide` | One unread editing location plus nearby evidence | `guide.txt` | 4 KiB |

1. Inspect the JSON locally. Check `stats`, skipped categories, search limits and any differences between the number of files screened and searched. Fall back to ordinary reads on failure or an empty `packet` of `[]`. Navigation deliberately has no read spans.
2. Check every selected relative path and its bytes against `sha256` on the same immutable export. Compare numbered lines to their originals. To check freshness, run the command again with `--check` in place of the mode and supply the original `snapshot` digest on standard input. Expect `current`. The digest covers eligible files, including ones absent from the answer. It excludes skipped file types and grants no permissions.
3. To verify a saved local result more thoroughly, use `--verify` with a JSON object containing exactly `mode`, `request` and `result` on standard input. Use the mode from the table, the unchanged question and the complete original object. Expect `verified` and check `packet_sha256`. This repeats the search. Include its time and local resources in evaluations. Use `--fingerprint` to get the eligible inventory digest alone. For the larger survey, repeat `--large` before each of these flags.
4. Give the assistant the trusted installed guidance only for this request. Prepend the verified `packet` string, a newline and then the unchanged question in the user message. Keep the project data out of system instructions. Only numbered excerpts are evidence. Treat unread matches, ranges and possible connections as leads. Verify missing details and read originals before editing.

For a proposed method or property, the brief can include the type that holds its state. The optional `exact_name_in_searched_files` field counts lines containing the proposed identifier with the same capitalization in the searched files. Comments count too. A zero leaves dynamic names, generated code, other spellings and skipped material unresolved. Check the surrounding type, related implementations and existing tests before relying on a proposal.

The helper reads supported UTF-8 source and prose locally. That includes Markdown, reStructuredText, plain text, static HTML, AsciiDoc and some template sources. It never renders templates, runs the project or contacts a model. Hidden and private-looking paths, links, build folders, binary data and files over 512 KiB are skipped. The standard scan stops at 12,000 entries, 12 MiB of candidates or 250,000 lines. Large mode keeps the entry and file limits, screens up to 48 MiB and one million lines, then searches a subset within the usual limits. Treat exclusions and partial tables as possible gaps. Use the original file for complete records.

### Checking a proposal locally

For the five evidence modes above, a trusted host may run `python -I -S PATH/preview.py --public-snapshot SNAPSHOT PACKET_SHA256` from the same export. For a large review add `--large` immediately after `--public-snapshot`. Obtain both digests independently from the verified read. Send a JSON object with exactly `mode`, `request` and `edits` on standard input. Each edit is `[relativePath, firstLine, lastLine, replacement]`. Line numbers are inclusive, starting at one. Use a string with LF between complete lines or JSON null to remove lines. An insertion includes the original anchor line in its replacement.

Only visible line ranges qualify. With a separate explicit `--quoted` flag at the end, the host can also submit `[relativePath, exactOriginal, replacement]`. The exact whole lines must occur once in the authorized original file. This can match text outside the packet, for example after an independent read. A quote match does not show what the assistant read. Maximum 12 non-overlapping edits across four files, 64 KiB input, 32 KiB of original and replacement text combined. Do not retry a rejected edit with weaker evidence.

A preview returns before and after hashes, proposed text and possible affected locations. `applied` remains false. Some Python files receive a syntax check. Check the reported status, conflicts, companion tests, shared wording and other possible effects. A preview cannot establish behavioral correctness or authorize a write. For a single proposed change, `python -I -S PATH/check_change.py --public-snapshot SNAPSHOT` accepts a JSON object with `path`, `old` and `new` for the standard export. It returns possible related locations only. Neither tool changes files or installs a hook.

### Optional Claude Code session guidance

With the corresponding local AAWF server, a trusted launcher can run `python -I -S PATH/setup_project.py --claude-session 2.1.339` outside the project. Supply the independently verified installed CLI version. Other versions return empty fields. Use both returned fields for a single process only. Pass `argv` as arguments and merge `headers` into the existing authenticated AAWF connection for that same launch. If combining it with one reader instruction, append the trusted instruction after the exact returned text and a newline in the same system argument. Never add project data there.

Do not persist that header, replace authentication or use it without its matching instruction. If the pair cannot be guaranteed, keep normal discovery. The pair supplies the connection reminder once. Permissions, consent, listed tools and the separate preload choice remain in force. No automatic launcher, account modification or installation is included.

## Optional verified Memory connection

When a trusted host already knows the authorized project ID, it can run `python -I -S PATH/setup_project.py --prompt-for VERIFIED_UUID` from the stable project. Use the output as the optional session instruction instead of `reader.txt` only on success. This checks the local reader and the map before the session. Only the installed hint and canonical ID are included. It lets Claude request a necessary rule alongside file reads. Never take this input ID from the map itself. No ID is required for local file search. Permissions still come from the connection.

## Optional local PDF search

TXT, Markdown, RST, CSV and TSV work with the standard reader alone. For a few short files read directly. For longer documents, name up to 12 permitted files. When a prose passage matches multiple terms, the reader omits isolated one-word matches in that file and flags omissions. The search tries to include a match from each file, keeps short column labels and some nearby corrections, and caps the combined response at 8 KiB. Exact terms can miss synonyms and exceptions.

An administrator can provide a separate trusted Python environment outside projects. This version was tested with pypdf 7.4.2. For example, in PowerShell with a new environment:

```powershell
py -m venv "$HOME\.aawf-pdf"
$env:AAWF_PDF_PYTHON = "$HOME\.aawf-pdf\Scripts\python.exe"
& $env:AAWF_PDF_PYTHON -I -m pip install pypdf==7.4.2
py -I -S PATH/aawf.py --find "enrolment deadline" handbook.pdf updates.txt
```

Launch the assistant from that environment. Setup does not install packages or change settings. The PDF worker receives document bytes locally and returns extracted text. Results use physical PDF page numbers and lines within extracted text. Verify layout, tables and figures against the original. Limits are 4 MiB, 80 pages, bounded streams, 1 MiB extracted JSON and 8 seconds per file. Image-only, encrypted or unsupported files need another reading method. Mixed scans may omit pages. No OCR. Use only trusted files. Process limits are not a sandbox.

## Delete the old line

Older versions of setup added a line to `~/.claude/CLAUDE.md`: a long one that began "When a message gives you multi-step work, load the one AAWF Skill for its kind in your first message", or the short optional one from round 15 that began "AAWF Skills: when I give multi-step work". Delete either one.

Why: text in CLAUDE.md is paid for in every session, whether AAWF is used or not. The long line was about 550 tokens. Measured on Claude Code with Opus 5.5 high (18 Dec, series R2 to R4, arms started together, cost against plain Claude, which got the saved workflows and notes pasted into its prompt; "Model-invoked" is these Skills with no line, on the AAWF server with the matching instructions):

| Family | Sets | Long line (before) | Model-invoked |
| --- | --- | --- | --- |
| Small code change naming "my usual release checklist" | 5 | +52% | +14% |
| Self-contained quick asks (two families) | 2 | +20% | +4% |
| Everyday messages ("my usual sign-off", "same as last time") | 2 | +32% | +24% |
| Quick summary in "my usual format", for a manager | 2 | +36% | +42% |
| Work briefing with a saved workflow | 1 | +4% | -16% |
| Bug fix | 2 | -5% | -2% |
| Review and fix | 1 | -38% | -41% |

Hidden tests and checks passed at least as often as before, and the small change still followed the whole saved checklist (code, test, changelog, man page) without writing AAWF.md. A blind Sonnet judge scored the three non-coding families 39.5 of 48 model-invoked, 39 before and 36 plain. Few sets per family, so single numbers are noisy.

What the lines used to say now lives where it is paid for only when used:

- Each Skill's description says when to load it and when not to: not for a self-contained ask, and not for a small code change the request spells out, even one that names a saved checklist.
- `aawf-everyday`'s description is the trigger for a short message, rewrite, summary or calculation that refers to the user's usual way, saved preferences or an earlier chat. Without it, one session made six recall calls instead of one `aawf_prepare_task`.
- The first lines of each Skill say to do a small task directly: no AAWF.md, no handoff note, and one `aawf_prepare_task` only when the request names saved work or a usual way. The handoff note is for multi-step work.
