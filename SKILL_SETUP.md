# Set up AAWF

AAWF helps the AI assistant you already use do tasks with less repeated work. There are three ways to set it up.

- **Let your agent do it:** copy this repository and ask your agent to set up AAWF. It installs the Skills itself. This works with agents that work with files on your computer, such as Claude Code, Codex and Antigravity.
- **Through the website:** an account, the Skill and a connection. You get everything: workflows, memory, AAWF preparation of the task, learning and savings.
- **Ask the Claude, ChatGPT or Gemini app:** give it a prompt and its skill creator adds the main Skill for you to save. You can also upload the Skill yourself.

You can use the Skills locally without an AAWF account. Connect later if you want saved workflows, Memory or reporting.

## The Skills

A Skill is a small folder of instructions your assistant reads when a task needs it. AAWF has seven. Each one works alone.

| Skill | Use it for |
| --- | --- |
| `aawf` | Multi-step work when the matching task Skill is missing. Includes the four task guides. |
| `aawf-coding` | Manual only for building, fixing and reviewing code |
| `aawf-research` | Research, sources and comparisons |
| `aawf-work` | Documents, plans and professional writing |
| `aawf-everyday` | Short requests that depend on saved preferences |
| `aawf-create-workflow` | Draft a workflow for review |
| `aawf-workflows` | List workflows and suggestions |

The two workflow Skills need an account connection. For multi-file projects, your assistant can use a project map in `AAWF-IGNORE/AAWF.md`. If that file is missing, it can use an existing `AAWF.md` in the project root. A map never grants permission to read files.

## Set up with your agent

1. Copy this repository: clone `https://github.com/snowlaws779-droid/AAWF-skill`, or download it as a ZIP from GitHub and extract it.
2. Open your agent in that folder, or anywhere else, and give it this prompt:

   ```text
   Set up AAWF for me. If this folder is not a copy of the AAWF-skill repository, clone https://github.com/snowlaws779-droid/AAWF-skill first. Then follow "Steps for the agent" in its SKILL_SETUP.md, and tell me what you installed and where.
   ```

3. Your agent asks before it writes to its Skills folder. Allow it, because that's where the Skills go.
4. When it's done, start a new session so the agent loads the Skills.

### Steps for the agent

Follow these steps exactly. Change nothing outside the Skills folder chosen in step 2, and its backup folder from step 3.

1. Use a copy of this repository: the current folder if it has `skills/aawf/SKILL.md`, otherwise a fresh clone of `https://github.com/snowlaws779-droid/AAWF-skill` in a temporary folder.
2. Pick your own Skills folder for the user. `~` is the user's home folder (`%USERPROFILE%` on Windows). Create the folder if it is missing.

   | Agent | Skills folder |
   | --- | --- |
   | Claude Code | `~/.claude/skills/` |
   | Codex | `~/.agents/skills/` |
   | Antigravity (app, CLI or IDE) | `~/.gemini/config/skills/` |
   | Gemini CLI | `~/.gemini/skills/` |
   | Another agent that reads Agent Skills | its own user Skills folder, from its documentation. If you can't tell, ask the user. |

   If the user asked for one project only, use that project's folder instead: `.claude/skills/` for Claude Code, `.agents/skills/` for Codex or Antigravity, or `.gemini/skills/` for Gemini CLI, at the project root.
3. Check all seven source folders in the table above before changing the installation. Each needs a top-level `SKILL.md` whose `name` matches its folder. If any is missing, stop and report which one.
4. Back up existing folders with those exact names to a new sibling of the Skills folder named `aawf-skills-backup-YYYY-MM-DD`. Use a fresh suffix if that backup exists. Leave unrelated Skills untouched.
5. Copy all seven folders from `skills/` in full. Verify each installed file against the source. On failure, restore the previous installation from this backup and report the problem.
6. Tell the user where the seven Skills and any backup are, and that a new session loads them. Connecting an account for workflows, memory and savings is optional.

Don't create AAWF.md, commit or push anything, or ask for or use a password or key during setup.

## Set up in the Claude, ChatGPT or Gemini app

These apps have a built-in skill creator that can add the main Skill from a chat.

1. Check that the app can make Skills. In Claude, code execution must be on (it is by default on Free, Pro and Max). ChatGPT Skills need a Business, Enterprise, Healthcare or Edu plan; on other plans, paste the AAWF instructions into a project instead, as [ChatGPT](#chatgpt) below shows. Gemini Skills need a personal Google Account aged 18 or over.
2. Start a new chat and give it this prompt:

   ```text
   Add the AAWF Skill to my Skills with your skill creator. Its files are in the folder skills/aawf of https://github.com/snowlaws779-droid/AAWF-skill. Keep every file in that folder, each one word for word: don't rewrite, shorten or merge anything. Name the Skill aawf, then let me save it. If you can't open GitHub, tell me, and I'll upload the Skill myself.
   ```

3. Save the Skill when the app offers it, make sure it's switched on, and start a new chat.

If the app can't reach GitHub or changes the files, use [Upload the Skill yourself](#upload-the-skill-yourself) instead.

## Through the website

1. Create an account on the AAWF website, confirm your email and sign in.
2. Open **Workflows**, then **Use AAWF in your assistant**, and pick Claude, ChatGPT or Gemini.
3. Follow the three steps shown: add the Skill, paste the AAWF address into your assistant's connection settings, then sign in and choose what AAWF may do. Saving notes stays off until you allow it.
4. Make a workflow, switch it on, and ask your assistant for that kind of task. Then press **Check my setup**.

## Upload the Skill yourself

Download a ZIP from the website's setup page, or use the `skills/` folder of this repository. Install one Skill folder per Skill. A file attached to a normal chat is not an installed Skill.

### Claude (web and desktop)

1. Open **Customize**, then **Skills**. (Some accounts show it under **Settings**, then **Capabilities**.)
2. Choose **Add skill** or **Upload skill** and select the ZIP, for example `aawf-skill.zip`.
3. Make sure the Skill is switched on, then start a new chat.
4. To update, replace the existing Skill with the new ZIP rather than adding a second copy.

### Claude Code

For one project, [download the Claude Code kit](https://github.com/snowlaws779-droid/AAWF-skill/raw/refs/heads/main/downloads/aawf-claude-code.zip) and choose how to use it. **Manual** lets you type `/aawf` when you want it. **Automatic** (preview) starts new chats in this project with AAWF. It can ask a read-only helper to review files when allowed. It may limit other connected tools. Use `/aawf-coding` yourself in either mode.

Extract `aawf-claude-code.zip`. From its extracted folder, run `python setup.py --project "PATH_TO_PROJECT" --mode manual` with Python 3.10 or newer. Choose `automatic` instead to start each chat with AAWF. Preview the changes, then repeat with `--apply` if you agree. Start a new chat. To switch back, repeat with `manual`. The seven Skills stay installed. Setup removes its local AAWF default and unchanged assistant files it added. If you already have a personal AAWF Skill, Claude Code may use it first. The preview lists any overlapping commands. Setup leaves personal files alone. Add `--keep-personal` only if you want the existing commands to keep their own behavior. Switching back from Automatic remains available.

For a standard installation without the project assistant, use [Set up with your agent](#set-up-with-your-agent). To do it by hand, copy the Skill folders you want into `~/.claude/skills/` (for all your projects) or `.claude/skills/` inside one project. Each folder keeps its own `SKILL.md` at the top. With a recent GitHub CLI (one that has `gh skill`), you can install them straight from this repository:

```
gh skill install snowlaws779-droid/AAWF-skill --all --agent claude-code --scope user
```

In version 0.8.18, Coding is manual in Claude Code and Codex. Start a new session after updating. Invoke `/aawf-coding` or `$aawf-coding` explicitly if desired. AAWF needs no line in `CLAUDE.md`. For a quick question, start normally without extra reader instructions. Keep your Skills and connection available.

For an unfamiliar public project, a trusted host can [prepare excerpts without a file list](hosts/claude-code.md#searching-an-unfamiliar-public-project). This requires permission to read and share the entire clean export. Choose a short read for a proposed edit or a wider read for an investigation. Follow missing details in the original files. These tools never write to the export.

For projects that only use local files, the Skills and reader work on their own. To use saved workflows, Memory or Learning, connect AAWF. For a new Claude Code MCP connection, [local scope](https://code.claude.com/docs/en/mcp#local-scope) keeps the connection in the current project. Check existing connections first to avoid adding a second copy.

The [optional project reader](hosts/claude-code.md#optional-local-project-reader) ships with Main, Research, Work and Coding. It can run independently. For an authorized project run `py -I -S PATH/setup_project.py` from the project root with the trusted scripts directory in place of PATH. Verify the local copy with `--check` before using it. Setup includes a plain-language `Description.txt` so project owners know they can leave the folder alone. Treat the ignored folder like other local files. Git ignore rules do not provide privacy, access control or protection for files already tracked.

For a targeted question across large files, a trusted host can [prepare numbered excerpts before the first turn](hosts/claude-code.md#preparing-source-excerpts). This is optional. Only share files you are allowed to send to the assistant. Setup never starts Claude or sends the files.

### ChatGPT

ChatGPT's Skills page (under **Plugins**, then **Skills**, then **+**, then **Upload from your computer**) expects its own `.skill` file. AAWF's ZIP has not been checked there yet. Until it is, use the instructions file: download `aawf-chatgpt-instructions.md` and paste it into a project's or a custom GPT's instructions.

### Gemini

1. Download the Gemini version, for example `aawf-gemini.zip`. It uses flat file names, which Gemini's uploader handles better.
2. On gemini.google.com open **Customize** (under **More** if you don't see it), then **Skills**.
3. Choose **Create**, then **Upload**, and select the ZIP or the extracted folder. Click **Open**, review, then **Create**.
4. To update, open the Skill, choose **More**, then **Replace skill**, and start a new chat.

Gemini Skills need an account aged 18 or over. Connecting AAWF to Gemini is a separate step through a custom connector, and depends on your account and region.

## Notes

- Use one copy of each Skill. Installing all seven is fine; they don't need each other.
- The downloads contain no keys or passwords.
- Menus change often. These steps were checked against each app's help pages on 6 December 2026, and the agents' Skills folders against the Codex, Antigravity and Gemini CLI documentation on 10 December 2026.
