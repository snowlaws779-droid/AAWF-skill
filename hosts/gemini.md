# AAWF in Gemini

## Install the Skill

Upload the AAWF Gemini ZIP as a Skill in Gemini's settings (Customize, then Skills), or extract it and select all its files together. Turn it on and check it is active before starting a new chat. Keep one copy of each Skill. To update it, replace the whole Skill and start a new chat. A file attached to a normal chat is not installed.

Gemini packages use flat file names (for example `references-memory.md`) and save the licence and workflow index as text files, because Gemini's uploader expects that.

## Use it

To use the Skill in a chat, pick it from the prompt's Skill picker, in its own paragraph before the task. Check it is still selected before sending. Where Gemini chooses Skills by itself, it goes by the Skill's description, which asks for multi-step work, continued work or work that refers to your usual way. Either way, the Skill's first lines tell Gemini to do a small or self-contained request directly.

If an uploaded reference can't be read, carry on from what is supplied. Never fetch a Skill file through AAWF's tools, and never say a file was read or a note was saved when it wasn't. A general Gemini error is a failed call, not proof of a missing permission; don't retry it automatically. When reporting is requested, include `host=gemini` if the tool accepts it.

## Connect AAWF

Add AAWF as a custom connector in Gemini's settings and enter the AAWF address from guided setup on the website. Copy the redirect link Gemini shows into AAWF's Gemini setup page; AAWF then gives you a Client ID to paste back into Gemini. Leave the client secret empty. Never enter a password or provider key. Connectors and Skills are installed separately, and availability depends on your account and region.

Without a connector, use this Skill and your downloaded approved workflows, and ask for missing facts directly.
