# AAWF Skill

AAWF helps your existing assistant reuse approved work, preserve requirements and verify the result. The current release is **0.7.0-preview.65** for Main, Coding, Research, Work and Everyday. Lite is a separate compatibility option at **0.7.0-preview.22**.

## Install

For Codex, copy one complete folder from [skills/](skills/) into your project’s `.agents/skills/` directory, then select it in a fresh chat. For example, copy `skills/aawf-coding` and ask “Use $aawf-coding to fix this bug and verify the result.” Main is also available at the repository root for existing integrations that read `SKILL.md` there.

| Choose one | Folder | Standard archive | Gemini archive |
| --- | --- | --- | --- |
| Main | [aawf](skills/aawf/) | [ZIP](downloads/aawf-skill.zip) | [ZIP](downloads/aawf-gemini.zip) |
| Coding | [aawf-coding](skills/aawf-coding/) | [ZIP](downloads/aawf-coding.zip) | [ZIP](downloads/aawf-coding-gemini.zip) |
| Research | [aawf-research](skills/aawf-research/) | [ZIP](downloads/aawf-research.zip) | [ZIP](downloads/aawf-research-gemini.zip) |
| Work | [aawf-work](skills/aawf-work/) | [ZIP](downloads/aawf-work.zip) | [ZIP](downloads/aawf-work-gemini.zip) |
| Everyday | [aawf-everyday](skills/aawf-everyday/) | [ZIP](downloads/aawf-everyday.zip) | [ZIP](downloads/aawf-everyday-gemini.zip) |
| Lite | [aawf-lite](skills/aawf-lite/) | [ZIP](downloads/aawf-lite.zip) | [ZIP](downloads/aawf-lite-gemini.zip) |

Claude supports the individual upload archive. For Gemini, extract the Gemini archive and import its files together. A text-only host can use the [ChatGPT instructions](downloads/aawf-chatgpt-instructions.md). For host-specific steps and optional connections, read the [setup guide](SKILL_SETUP.md). The [five-Skill bundle](downloads/aawf-github-ready.zip) includes the complete selectable folders and setup guide.

## What it does

- **Task and workflow selection.** Main handles ordinary tasks directly and can use a field guide or an approved workflow when the task calls for it.
- **Context filtering.** An optional helper can prepare supplied material when counted future benefit covers the work. Required text and source associations are preserved.
- **Execution and verification.** The assistant reuses suitable work and checks the affected requirements. For ongoing projects it can maintain a single [project map](skills/aawf/references/project-map-template.md).
- **Shared task memory.** With an authorized connection, an assistant can save or recall a project checkpoint across participating hosts.
- **Usage measurement.** Requested reporting records the available evidence and its limits. A shorter response alone cannot establish savings.

Basic use works offline. Connected workflows, memory and reporting require the corresponding service and permissions. The host assistant writes the answer. See [validation](VALIDATION.md) for package checks and the limits of the evidence.
