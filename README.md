# AAWF Skill

AAWF helps the AI assistant you already use do tasks with less repeated work. This repository holds its seven Skills, version 0.8.18.

## Claude Code in one project

[Download the Claude Code kit](downloads/aawf-claude-code.zip) and follow the [setup steps](SKILL_SETUP.md#claude-code). Choose **Manual** to type `/aawf` when you want help. Choose **Automatic** (preview) to start each new chat in this project with AAWF. Some connected tools may be unavailable, and Claude can ask a helper to review files when permitted. Repeat setup with Manual to switch back.

In both modes, use `/aawf-coding` yourself for coding help. Choosing a mode does not change other projects. If setup finds personal AAWF commands, it warns you before installing. Those commands can take priority. Results vary by task and savings are not guaranteed.

## Standard installation

The quickest way is to let your agent do it. This works with agents that work with files on your computer, such as Claude Code, Codex and Antigravity.

1. Copy this repository: clone it, or choose **Code**, then **Download ZIP**, and extract it.
2. Open your agent and give it this prompt:

   ```text
   Set up AAWF for me. If this folder is not a copy of the AAWF-skill repository, clone https://github.com/snowlaws779-droid/AAWF-skill first. Then follow "Steps for the agent" in its SKILL_SETUP.md, and tell me what you installed and where.
   ```

3. Your agent asks before it writes to its Skills folder. Allow it, because that's where the Skills go.
4. When it's done, start a new session so the agent loads the Skills.

The agent copies the seven Skills into its own Skills folder and tells you where. You can read the steps it follows first, in [Steps for the agent](SKILL_SETUP.md#steps-for-the-agent).

In the Claude, ChatGPT or Gemini app, start a new chat and give it this prompt instead. The app's skill creator builds the main Skill, and you save it when it asks:

```text
Add the AAWF Skill to my Skills with your skill creator. Its files are in the folder skills/aawf of https://github.com/snowlaws779-droid/AAWF-skill. Keep every file in that folder, each one word for word: don't rewrite, shorten or merge anything. Name the Skill aawf, then let me save it. If you can't open GitHub, tell me, and I'll upload the Skill myself.
```

What each app needs first is in [Set up in the Claude, ChatGPT or Gemini app](SKILL_SETUP.md#set-up-in-the-claude-chatgpt-or-gemini-app). You can also [upload the Skill yourself](SKILL_SETUP.md#upload-the-skill-yourself). For saved workflows, memory and savings, connect an AAWF account on the AAWF website: see [Through the website](SKILL_SETUP.md#through-the-website).

## The Skills

Each Skill works alone. Installing all seven is fine.

In a standard installation your assistant can select a relevant Skill when a task needs it. Coding is manual. Ask for `/aawf-coding` in Claude Code or `$aawf-coding` in Codex. Quick questions can go straight to the assistant. Workflow drafts stay inactive until you approve and enable them.

| Skill | Use it for | Folder | ZIP | Gemini ZIP |
| --- | --- | --- | --- | --- |
| `aawf` | Any multi-step task, when the Skill for its kind isn't installed. Also holds the four field methods as guides. | [aawf](skills/aawf/) | [ZIP](downloads/aawf-skill.zip) | [ZIP](downloads/aawf-gemini.zip) |
| `aawf-coding` | Building, fixing and reviewing code | [aawf-coding](skills/aawf-coding/) | [ZIP](downloads/aawf-coding.zip) | [ZIP](downloads/aawf-coding-gemini.zip) |
| `aawf-research` | Research, sources and comparisons | [aawf-research](skills/aawf-research/) | [ZIP](downloads/aawf-research.zip) | [ZIP](downloads/aawf-research-gemini.zip) |
| `aawf-work` | Documents, plans and professional writing | [aawf-work](skills/aawf-work/) | [ZIP](downloads/aawf-work.zip) | [ZIP](downloads/aawf-work-gemini.zip) |
| `aawf-everyday` | Short messages, rewrites, summaries and sums done your usual way or "same as last time" | [aawf-everyday](skills/aawf-everyday/) | [ZIP](downloads/aawf-everyday.zip) | [ZIP](downloads/aawf-everyday-gemini.zip) |
| `aawf-create-workflow` | Saving your way of doing a task as a workflow draft, or changing a saved workflow. Needs an AAWF account to save. | [aawf-create-workflow](skills/aawf-create-workflow/) | [ZIP](downloads/aawf-create-workflow.zip) | [ZIP](downloads/aawf-create-workflow-gemini.zip) |
| `aawf-workflows` | Listing your saved workflows and AAWF's suggestions. Needs an AAWF account. | [aawf-workflows](skills/aawf-workflows/) | [ZIP](downloads/aawf-workflows.zip) | [ZIP](downloads/aawf-workflows-gemini.zip) |

A text-only assistant can use the [ChatGPT instructions](downloads/aawf-chatgpt-instructions.md) or the [Gemini instructions](downloads/aawf-gemini-instructions.md) instead. Pasted instructions are always on, so they carry the same rule: a small or self-contained request is done directly.

## What it does

- **Task and workflow selection.** A small or self-contained request is done directly. For larger work, Main uses a field guide or an approved workflow when the task calls for it.
- **Context filtering.** An optional helper can prepare supplied material when counted future benefit covers the work. Required text and source associations are preserved.
- **Execution and verification.** The assistant reuses suitable work and checks the affected requirements. For ongoing projects it keeps [AAWF.md](skills/aawf/references/aawf-md-template.md), a project map in `AAWF-IGNORE/` when enabled. Existing maps at the project root are supported.
- **Shared task memory.** With an authorized connection, an assistant can save or recall a project checkpoint across participating hosts.
- **Usage measurement.** Requested reporting records the available evidence and its limits. A shorter response alone cannot establish savings.

The local reader works offline. Your AI assistant may need an internet connection. Connected workflows, memory and reporting require the corresponding service and permissions. The host assistant writes the answer.

## Change the Skills

Edit the sources, then rebuild and test, as [CONTRIBUTING.md](CONTRIBUTING.md) explains.
