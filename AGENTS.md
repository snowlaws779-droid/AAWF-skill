# AAWF-skill

This repository holds the AAWF Skills.

- If the user asks you to set up or install AAWF, follow "Steps for the agent" in [SKILL_SETUP.md](SKILL_SETUP.md). This folder is already the copy to install from, so don't clone it again.
- To change the Skills, follow [CONTRIBUTING.md](CONTRIBUTING.md): edit only the sources, then run `python scripts/build.py` and `python -m unittest discover -s tests`.
- Don't create AAWF.md in this repository.

- Coding requires an explicit request. Automatic is a separate Claude Code project option. Keep the standard installation independent.
- Follow CONTRIBUTING.md when changing the reader or project kit. Never copy local settings, private reports, database files or service code into this repository.
