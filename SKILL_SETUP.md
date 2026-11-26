# Set up AAWF skills

For cross-assistant continuation, use the same AAWF account and select the same saved workspace connection in both apps. Choose the memory-enabled address in guided setup, explicitly approve memory read/write in each assistant, enable Shared task memory in Preferences and allow saving for that connection. Use the same workflow for the same project. Save a compact checkpoint before the host limit stops work; the other assistant can recall that checkpoint. Native chats and attachments are not automatically synchronized. Different workspace connection records remain isolated.

Main, Coding, Research, Work and Everyday use `0.7.0-preview.65`. The standalone Lite compatibility Skill uses `0.7.0-preview.22`. The five complete Skills include project-map guidance and a blank template. Each individual upload archive contains exactly one `SKILL.md`.

Install the full folder and select it in a fresh chat to verify your own installation. The recorded Claude and Gemini native checks used preview.50. The offline Python helper requires an already-admitted unread file and an available Python tool.

AAWF gives your existing assistant focused instructions. Choose the main skill or one specialist skill for a task. Main answers self-contained tasks directly and loads one bundled guide only for a useful missing method/check. Standalone skills remain independent. Large/continuing work uses optional MCP only for a concrete preparation need, considering expected conversation length and missing context.

| Skill | Choose it for |
| --- | --- |
| `aawf` | General or mixed work |
| `aawf-coding` | Building, fixing or reviewing code |
| `aawf-research` | Research, source checks and comparisons |
| `aawf-work` | Documents, professional writing and plans |
| `aawf-everyday` | Everyday questions, messages and summaries |

## Install in Codex

1. Open the GitHub repository or download and extract `aawf-github-ready.zip`.
2. Open `skills/` in the repository or `aawf-selectable/skills/` in the extracted bundle.
3. Copy the skill folders you want into your project's `.agents/skills/` folder. Keep each whole folder, including `SKILL.md`, `agents`, `references`, `scripts` and Main's `modules` task guides.
4. Open that project in Codex. If the skills do not appear, restart Codex.
5. Select one skill from the picker or type its name with `$`, for example: `Use $aawf-coding to improve this landing page.`

You may install all five, but use one at a time. Main now uses explicit selection on hosts honoring `allow_implicit_invocation: false`. This metadata does not control Claude/Gemini activation. The four specialist packages remain explicit choices; Main already includes their compact task guides. Do not combine Main, a specialist and Lite in the same task.

Main reads a field guide only for a useful missing method/check and reuses it. Specialists stay within their field. Neither task length nor choosing a Skill requires MCP: supplied context/local files are enough when complete. A text-only editor uses self-contained instructions; it cannot load module files that were not installed. Necessary connected facts/actions and qualified optional preparation remain permissioned.

Individual ZIPs contain one skill folder and can be installed the same way. A normal chat attachment is not an installed skill. Other apps have their own import and installation requirements; this download does not install a plugin in ChatGPT or Claude automatically.

For authorized project work, the five complete Skills include optional guidance and a blank template for one root `AAWF.md`. Use it to map entry points, meaningful dependencies, decisions, approved workflows and the current checkpoint. Your existing assistant follows relevant entries and maintains verified changes when it has project access. The website's template download gives you the same blank file. Map work uses the assistant's existing file access and requires no paid AAWF call.

## Install in Gemini

1. Choose Gemini in **Workflows and setup**. Download your personal Gemini ZIP or the public `aawf-gemini.zip`.
2. Extract the download. In Gemini open **Customize → Skills → Create → Upload → files** and select every file inside the extracted skill folder together, or choose **folder** and select that folder. Gemini does not import the ZIP directly. Review and activate it. For reference-file updates replace the whole Skill, then start a new chat.
3. Use Main or one independent specialist. Gemini variants include uploaded references and no networking scripts. Lite is a separate alternative.
4. For connected workflows, open **Customize → Connectors → Create custom app**, enter the displayed AAWF address and expand **Additional settings**. Copy the redirect URI into the AAWF setup page. If needed enter `aawf` temporarily as Client ID to reveal the copy button. AAWF prepares your account-specific public Client ID; replace the temporary value with it and leave Client secret empty.
5. Review the Google warning and AAWF scopes, enable workflows for the selected workspace, then explicitly ask Gemini to fetch your approved workflow. **Check my setup** separates service availability, this assistant's grant and a recorded workflow call. It does not inspect the installed Skill.

Shared memory uses a separate address and matching callback registration. Approve read/write and enable saving separately. Existing grants are not expanded. Skills do not require a Google AI subscription where available; custom apps have separate account/region requirements. Without custom apps use the Skill and approved snapshots; remote memory and reporting remain unavailable.

## Optional MCP

Start in the website's **Workflows and setup** page. Choose your assistant, download the main skill, add the displayed AAWF connection address when your app supports it, and select **Check my setup**. Standard guidance works without provider accounts. Saving project memory and sharing workflows are separate choices.

Use **Save draft**, review the instructions, then **Activate reviewed workflow**. Your personal download includes only approved active snapshots. Draft edits do not replace active instructions until activated. A connected assistant can obtain the current approved workflow with `aawf_prepare_task`, together with useful context preparation. `aawf_finish_task` records a task only when requested or explicitly required by an approved workflow, with reporting consent. Enabling consent does not request automatic reports.

Choose AAWF Standard for ordinary task guidance and connected tools, or AAWF AI for optional Respan decision help inside MCP. Standard also disables website AI drafting. At signup, AI requires permission to send a short task summary and hints to Respan. Change this in Dashboard → Workflows → Your AAWF edition. Both use the same compact instructions and connection. Follow the separate [Standard guide](https://aawf-engine.vercel.app/setup/standard) or [AI guide](https://aawf-engine.vercel.app/setup/ai). Five minutes is a guide target, not a measured setup guarantee.

New public and personal downloads contain no provider keys. AAWF automatically creates a separate temporary Respan key after an AI user confirms their email or selects AI and renews expired keys when needed. Keys are encrypted on the MCP server; users need no provider account. Per-user and shared limits apply. One free-model attempt is allowed for eligible preparation; Standard continues on failure without paid fallback or retries. Set `allow_external_classification=false` for a private task. Old private downloads may still contain readable keys: revoke those in Respan. Do not use a direct classifier alongside managed MCP scoring.

OpenRouter sign-in and verified free-only Groq access remain optional for website workflow drafting. These are separate user-owned connections and are not required for Respan or Standard.

AAWF does not automatically create Groq/OpenRouter accounts. Groq drafting passed for the verified free test account. OpenRouter connected but its draft failed validation; use the editor when generation is unavailable. Respan's separate keys share the operator allowance and deterministic guidance continues when that allowance is unavailable. Extra savings from AI have not been demonstrated.

In Claude web, open **Customize → Skills → Yours**. For a first install, choose **Add skill**, upload the main ZIP and enable it. To update, open the existing **aawf → More options → Replace**, upload the new ZIP and keep it enabled. Refresh Contents if it still shows the previous revision; start a new chat and explicitly choose `/aawf` for the first check. Enable code execution if requested. Do not stack copies. Keep an existing AAWF connector. For a first connection, add the AAWF address in the custom connector settings; the observed Claude Free account permits one custom connector. Memory permissions remain separate.

In ChatGPT accounts with the native Skill editor, open **Plugins → Skills → Add → Create with editor**. Name it `aawf` and use this description: “AAWF guidance for substantial tasks and approved workflows. Skip small self-contained questions, translations, calculations and short edits unless explicitly requested.” Use **Copy for Skill editor** on AAWF's setup page, paste into Instructions, and select **Create**. To update an existing Skill, open **aawf → Edit**, replace Instructions and the description, then **Save changes**. Refresh ChatGPT and start a new **Work** chat so its picker loads the update. Type `@aawf` and select the lowercase Skill; **AAWF workflows** is the separate tested MCP connection. Keep one Skill copy and the existing approved connection. This self-contained variant includes compact workflow triggers and, when selected, one approved workflow; it does not load standalone skill files. A chat attachment alone is not an installation. If the editor is unavailable, use supported project/instruction settings. Availability and automatic selection depend on the account.

Main's description focuses on revisions and authorized project continuation. Use it deliberately when it supplies a useful method. Loading a full Skill can cost more than it saves; host selection and instruction execution remain behaviors to verify.

The verified existing ChatGPT Work connection is named **AAWF workflows**; the older AAWF plugin retains context-only permissions. Both the ChatGPT Pro workflow connection and Claude Free AAWF connection selected an approved synthetic workflow and recorded a completion. That does not prove a new teacher account can install/connect without help. Fresh OAuth clients still require operator registration; automatic client registration is not implemented. Never paste a client secret or API key into a Skill to work around this.

MCP sees its own calls. It cannot automatically measure all ChatGPT or Claude tokens or subscription allowance. Final recording is excluded from the requested operational savings figure and retained separately in total observed work. The 48.02% combined result in [the evidence summary](https://aawf-engine.vercel.app/product#evidence) is an older synthetic API-preprocessing cohort, not the current package's or teachers' end-to-end savings. Native overall usage remains unknown.

## Put the skills on GitHub

Extract `aawf-github-ready.zip` and upload the contents of `aawf-selectable` to your repository: `skills/`, `README.md`, `SKILL_SETUP.md` and `LICENSE`. Commit them together. Your repository can then distribute all five folders; users choose which ones to install. You do not need to upload the AAWF application, private configuration or this workspace's evaluation history.

Official setup: [ChatGPT and Codex skills](https://learn.chatgpt.com/docs/build-skills), [Claude skills](https://support.claude.com/en/articles/12512198-how-to-create-custom-skills), [Claude connections](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp).

For an older connection, refresh tools first: **Claude → Customize → Connectors → AAWF → More options → Refresh tools list**, or **ChatGPT → Plugins → AAWF workflows → Manage → Refresh tools**. Reconnect only if workflow preparation or task reporting permission is missing. A context-only grant cannot provide those features, and enabling sharing on AAWF cannot expand OAuth permission. Keep memory read/write unchecked unless separately wanted.

To check actual connection use, activate a workflow and ask: “Use the AAWF connection to get the current approved version of my [workflow name] workflow. Tell me its name and revision.” Replace the bracketed words. This explicitly needs a server lookup; a matching ordinary task may correctly reuse its downloaded snapshot without MCP. **Check my setup** checks availability and permissions, not the files installed in your assistant. Small self-contained tasks should answer directly.

Current downloads use managed Respan inside MCP only, with no direct-classifier scripts or private-key template. Key creation limits, exhausted usage or provider failure retain Standard guidance. Existing compatibility source and old test evidence remain outside current downloads. Public Setup and Connections both lead to Workflows and setup. In Claude, if asked, use the public OAuth client ID shown by that guide and leave the optional client secret empty. For ChatGPT, a new custom client may still need operator registration; Standard instructions remain usable while that connection is unavailable.
