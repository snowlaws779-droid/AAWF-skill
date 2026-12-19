# Set up AAWF

AAWF helps the AI assistant you already use do tasks with less repeated work. There are three ways to set it up.

- **Let your agent do it:** copy this repository and ask your agent to set up AAWF. It installs the Skills itself. This works with agents that work with files on your computer, such as Claude Code, Codex and Antigravity.
- **Through the website:** an account, the Skill and a connection. You get everything: workflows, memory, AAWF preparation of the task, learning and savings.
- **Ask the Claude, ChatGPT or Gemini app:** give it a prompt and its skill creator adds the main Skill for you to save. You can also upload the Skill yourself.

Without an account, your assistant follows AAWF's method and writes an AAWF.md map of your project, but nothing is saved to an account. You can connect an account later.

## The Skills

A Skill is a small folder of instructions your assistant reads when a task needs it. AAWF has seven. Each one works alone.

You don't have to call a Skill. Your assistant loads one by itself, from its short description, when a task spans several steps or files, continues earlier work or refers to your usual way of doing things. It answers greetings, self-contained quick asks and small edits you spell out directly, without AAWF. You can still ask for a Skill by name.

| Skill | Use it for |
| --- | --- |
| `aawf` | Any multi-step task, when the Skill for its kind isn't installed. Also holds the four field methods below as guides. |
| `aawf-coding` | Building, fixing and reviewing code |
| `aawf-research` | Research, sources and comparisons |
| `aawf-work` | Documents, plans and professional writing |
| `aawf-everyday` | Short messages, rewrites, summaries and sums done your usual way or "same as last time" |
| `aawf-create-workflow` | Saving your way of doing a task as a workflow draft, or changing a saved workflow. The draft does nothing until you turn it on, on the AAWF website's Workflows page. |
| `aawf-workflows` | Listing your saved workflows and AAWF's suggestions |

The last two need a connected AAWF account. The first five explain AAWF.md: a map of your project that your assistant writes, reads first and keeps up to date. It is a normal, visible file at the top of your project folder. Only the Skills themselves live in a hidden folder, managed by the app that installs them.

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
3. If the Skills folder already has a folder named `aawf`, `aawf-coding`, `aawf-research`, `aawf-work`, `aawf-everyday`, `aawf-create-workflow`, `aawf-workflows` or `aawf-workflow`, it is an older AAWF. Move each one into a backup folder next to the Skills folder (not inside it), named `aawf-skills-backup-YYYY-MM-DD` with today's date.
4. Copy the seven folders `skills/aawf`, `skills/aawf-coding`, `skills/aawf-research`, `skills/aawf-work`, `skills/aawf-everyday`, `skills/aawf-create-workflow` and `skills/aawf-workflows` into the Skills folder, each one whole.
5. Check that each of the seven has `SKILL.md` at its top and that the `name:` in it matches the folder name.
6. Tell the user, in a few lines: the folder you installed to, the seven Skills, any backup you made, and that a new session loads them. Connecting an AAWF account, for saved workflows, memory and savings, is optional and done on the AAWF website under **Workflows**, then **Use AAWF in your assistant**.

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

The easiest way is [Set up with your agent](#set-up-with-your-agent). To do it by hand, copy the Skill folders you want into `~/.claude/skills/` (for all your projects) or `.claude/skills/` inside one project. Each folder keeps its own `SKILL.md` at the top. With a recent GitHub CLI (one that has `gh skill`), you can install them straight from this repository:

```
gh skill install snowlaws779-droid/AAWF-skill --all --agent claude-code --scope user
```

Start a new Claude Code session afterwards. Claude Code loads a Skill by itself when a task calls for it; you can also ask for one by name, for example `/aawf-coding`. AAWF adds nothing to `CLAUDE.md`. If an older setup added an AAWF line there, delete it: [hosts/claude-code.md](hosts/claude-code.md) says why.

### ChatGPT

ChatGPT's Skills page (under **Plugins**, then **Skills**, then **+**, then **Upload from your computer**) expects its own `.skill` file. AAWF's ZIP has not been checked there yet. Until it is, use the instructions file: download `aawf-chatgpt-instructions.md` and paste it into a project's or a custom GPT's instructions. Pasted instructions are always on, so their first rule is to do a small or self-contained request directly.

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
