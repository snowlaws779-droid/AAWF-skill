# Contributing

Edit only the sources, then rebuild:

- `skills/<name>/SKILL.md` and `skills/<name>/agents/openai.yaml`: each Skill's own text. Blocks between `<!-- aawf:shared:X -->` markers are filled from `shared/sections/X.md`, so edit those there.
- `shared/*.md`: the one copy of the reference files every Skill carries.
- `hosts/*.md`: notes for ChatGPT and Gemini.

Run `python scripts/build.py` to copy the shared files into each Skill and rebuild `downloads/`. Then run `python -m unittest discover -s tests`. The tests fail if any copy differs from its source, a link points nowhere, or a generated file is left over.

Keep keys, private workflows and user data out of published files.
