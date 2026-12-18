# Contributing

Edit only the sources, then rebuild:

- `skills/<name>/SKILL.md` and `skills/<name>/agents/openai.yaml`: each Skill's own text. Blocks between `<!-- aawf:shared:X -->` markers are filled from `shared/sections/X.md`, so edit those there.
- `shared/*.md`: the one copy of the reference files every Skill carries.
- A Skill's body is paid for in every session, a reference file only in the session that opens it. Keep in the body only what every session of that kind needs (the method and the rules that changed measured behaviour); put the rest in a reference and point to it with the situation that calls for it. `BODY_CAPS` in `scripts/build.py` holds each body's size limit.
- `hosts/*.md`: notes for ChatGPT and Gemini.

Run `python scripts/build.py` to copy the shared files into each Skill and rebuild `downloads/`. Then run `python -m unittest discover -s tests`. The tests fail if any copy differs from its source, a link points nowhere, or a generated file is left over.

Keep keys, private workflows and user data out of published files.
