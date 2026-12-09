# Set up AAWF

AAWF helps the AI assistant you already use do tasks with less repeated work. There are two ways to set it up.

- **Through the website:** an account, the Skill and a connection. You get everything: workflows, memory, AAWF preparation of the task, learning and savings.
- **Skill only, no account:** just the Skill. Your assistant follows AAWF's method and writes an AAWF.md map of your project, but nothing is saved to an account.

## The Skills

A Skill is a small folder of instructions your assistant reads when a task needs it. AAWF has five. Each one works alone.

| Skill | Use it for |
| --- | --- |
| `aawf` | Any task. Also holds the four field methods below as guides. |
| `aawf-coding` | Building, fixing and reviewing code |
| `aawf-research` | Research, sources and comparisons |
| `aawf-work` | Documents, plans and professional writing |
| `aawf-everyday` | Short questions, messages and summaries |

Every Skill explains AAWF.md: a map of your project that your assistant writes, reads first and updates at the end. It is a normal, visible file at the top of your project folder. Only the Skills themselves live in a hidden folder, managed by the app that installs them.

## Route 1: through the website

1. Create an account on the AAWF website, confirm your email and sign in.
2. Open **Workflows**, then **Use AAWF in your assistant**, and pick Claude, ChatGPT or Gemini.
3. Follow the three steps shown: add the Skill, paste the AAWF address into your assistant's connection settings, then sign in and choose what AAWF may do. Saving notes stays off until you allow it.
4. Make a workflow, switch it on, and ask your assistant for that kind of task. Then press **Check my setup**.

## Route 2: Skill only

Download a ZIP from the website's setup page, or use the `skills/` folder of this repository. Install one Skill folder per Skill. A file attached to a normal chat is not an installed Skill.

### Claude (web and desktop)

1. Open **Customize**, then **Skills**. (Some accounts show it under **Settings**, then **Capabilities**.)
2. Choose **Add skill** or **Upload skill** and select the ZIP, for example `aawf-skill.zip`.
3. Make sure the Skill is switched on, then start a new chat.
4. To update, replace the existing Skill with the new ZIP rather than adding a second copy.

### Claude Code

Copy the Skill folders you want into `~/.claude/skills/` (for all your projects) or `.claude/skills/` inside one project. Each folder keeps its own `SKILL.md` at the top. With a recent GitHub CLI (one that has `gh skill`), you can install them straight from this repository:

```
gh skill install snowlaws779-droid/aawf-skill --all --agent claude-code --scope user
```

Start a new Claude Code session afterwards, or ask for a Skill by name, for example `/aawf-coding`.

### ChatGPT

ChatGPT's Skills page (under **Plugins**, then **Skills**, then **+**, then **Upload from your computer**) expects its own `.skill` file. AAWF's ZIP has not been checked there yet. Until it is, use the instructions file: download `aawf-chatgpt-instructions.md` and paste it into a project's or a custom GPT's instructions.

### Gemini

1. Download the Gemini version, for example `aawf-gemini.zip`. It uses flat file names, which Gemini's uploader handles better.
2. On gemini.google.com open **Customize** (under **More** if you don't see it), then **Skills**.
3. Choose **Create**, then **Upload**, and select the ZIP or the extracted folder. Click **Open**, review, then **Create**.
4. To update, open the Skill, choose **More**, then **Replace skill**, and start a new chat.

Gemini Skills need an account aged 18 or over. Connecting AAWF to Gemini is a separate step through a custom connector, and depends on your account and region.

## Notes

- Use one copy of each Skill. Installing all five is fine; they don't need each other.
- The downloads contain no keys or passwords.
- Menus change often. These steps were checked against each app's help pages on 6 December 2026.
