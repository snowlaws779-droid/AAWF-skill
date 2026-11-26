# Optional project map

Keep one `AAWF.md` at the project root. Use it to find entry points, dependencies and accepted project context for authorized work. Read only the entries relevant to the task when they can avoid rediscovery. Create the map for a requested or useful project handoff when project write scope covers it. Use the [blank template](project-map-template.md) when creating one.

## What goes in the map

| Section | Record |
| --- | --- |
| Purpose and guidance | The project's purpose and boundaries, its applicable `AGENTS.md` files, and links to authoritative design, setup or product docs. |
| Components and entry points | Short functional areas with repository-relative code paths, callers, dependencies, interfaces and relevant tests. Name how paths connect, such as a route calling a service that writes through a storage adapter. |
| Constraints and accepted decisions | Invariants, user choices and useful project notes with their provenance. Label proposals, uncertainty and unresolved conflicts separately. |
| Approved workflows | Stable links or identifiers and the relevant approved revision. Keep full instructions in their existing location. A link supplies context within existing permissions. |
| Checkpoint | Accepted state, open issue and next unfinished step. Link relevant evidence and distinguish local checks from live results. |
| Related projects | Only explicitly identified projects. Include their path or URL, the connection direction, the interface or artifact shared, and when that connection matters. |

For each inspected section or entry, record its verification date and the commit covering that evidence. If the workspace has uncommitted changes or lacks Git metadata, record hashes of the relevant files or link a scoped hash manifest. Mark uninspected entries `unverified`. Keep detailed history and workflow bodies in their source locations. Aim for roughly 200 lines. If the map grows beyond that, review it for duplication and replace long detail with precise links while preserving every requirement. Never truncate it automatically.

## Follow and maintain the map

1. Confirm the current task scope and applicable project guidance. Use the relevant map entries as pointers, then read the affected code, callers, tests and source decisions. Inspect further when correctness requires it. Current user instructions and applicable guidance govern the work. Actual source governs how the project behaves.
2. Compare each relevant verification marker with current files. Treat a mismatch or missing evidence as a cue to recheck that part. If the map conflicts with the source, rely on the verified source. If the conflict concerns a user decision, preserve the note and record the conflict until it is resolved.
3. After verified work changes a mapped fact, re-read the map before saving. Update only affected entries and their evidence markers within project write scope. Merge unrelated edits, preserve user-authored notes and accepted decisions, and leave a same-entry conflict for resolution if the intended text is unclear. Leave the map alone when its facts still hold. A read-only host can provide the proposed changes in the handoff.

## Follow related projects within their own scope

A link records a relationship, such as this project consuming another repository's schema at a pinned revision. Confirm that the task needs the dependency and that access is authorized for the target before opening it. Apply that project's own guidance and read/write limits. If the target is unavailable or outside scope, use supplied evidence and mark any unresolved dependency `unverified`. Keep credentials, private payloads and unrelated project contents out of the map. Record and verify a reverse link only when work in both projects is separately in scope.

Your existing assistant can read and maintain the map during authorized project work using its available file tools. A downloaded template gives it a starting structure. The host still needs actual project access. Map work does not require a paid AAWF call, periodic scans or a separate service. Scoped shared memory remains available through its own authorization rules.
