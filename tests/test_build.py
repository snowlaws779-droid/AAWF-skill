"""The Skills match their one source, every link resolves, and nothing dead is left."""
import importlib.util
import posixpath
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("build", ROOT / "scripts/build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
LINK = re.compile(r"\]\(([^)#]+)(?:#[^)]*)?\)")


class BuildTests(unittest.TestCase):
    def test_generated_files_are_current_and_nothing_dead_is_left(self):
        expected = build.outputs(ROOT)
        stale = [str(p.relative_to(ROOT)) for p, data in expected.items() if not p.exists() or p.read_bytes() != data]
        self.assertEqual(stale, [], "run python scripts/build.py")
        self.assertEqual(build.dead_files(expected, ROOT), [])

    def test_each_skill_has_one_skill_md_and_working_links(self):
        for name, files in build.skill_files(ROOT).items():
            self.assertEqual([p for p in files if p.endswith("SKILL.md")], ["SKILL.md"])
            self.assertNotIn("README.md", files)
            for path, value in files.items():
                if path.endswith(".md"):
                    for target in LINK.findall(value.decode()):
                        if "://" not in target:
                            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
                            self.assertIn(resolved, files, (name, path, target))

    def test_every_skill_has_the_aawf_md_section_and_its_routing_section(self):
        own_kind = {
            "aawf-coding": "This Skill is for code: writing, fixing, reviewing or testing it, and setting up tools.",
            "aawf-research": "This Skill is for finding, checking and comparing facts, sources and numbers, including summaries that need sources.",
            "aawf-work": "This Skill is for documents, plans, reports, long rewrites and translations, and other multi-step work that isn't code.",
            "aawf-everyday": "This Skill is for short answers, messages, short rewrites and translations, and summaries of text the user supplied.",
        }
        for name in build.SKILLS:
            with self.subTest(skill=name):
                text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn("## AAWF.md\n\nAAWF.md is the project's map, a visible file at the project root. "
                              "[The full AAWF.md rules](references/aawf-md.md) cover unusual cases.", text)
                self.assertIn("read `AAWF.md` at the project root first", text)
                routing = text.split("## Routing", 1)[1].split("\n## ", 1)[0].split("<!-- aawf:shared", 1)[0].strip()
                self.assertNotIn("<!--", routing)
                self.assertIn("Route silently.", routing)
                if name == "aawf":
                    for method in ("Coding", "Research", "Work", "Everyday"):
                        self.assertIn(f"| {method} |", routing)
                        self.assertIn(f"[{method}](guides/{method.lower()}.md)", routing)
                else:
                    self.assertTrue(routing.startswith(own_kind[name]), routing[:120])

    def test_skills_open_with_one_prepare_call_by_project_name(self):
        rule = "Ordinary work needs no AAWF tool or report. AAWF.md follows its own rules."
        skills = build.skill_files(ROOT)
        for name, files in skills.items():
            with self.subTest(skill=name):
                skill = files["SKILL.md"].decode()
                self.assertIn("call `aawf_prepare_task` once", skill)
                self.assertIn("`project: {name, keywords}`", skill)
                # Vihaan, 12 Dec: the AAWF.md ID line comes first; the name is the fallback.
                self.assertIn("`AAWF memory project:` ID", skill)
                self.assertIn("one `aawf_recall_context` call", skill)
                self.assertIn("load all the AAWF tools you need in one search", skill)
                self.assertIn("no subagents", skill)
                # Round 5 (15 Dec): the ID line is written with the file, from prepare's
                # project_id, and AAWF.md never costs a round trip of its own.
                self.assertIn("The ID line takes the `project_id` that `aawf_prepare_task` returned", skill)
                self.assertIn("AAWF.md never gets a message of its own", skill)
                self.assertIn("in the same message as your first change", skill)
                self.assertNotIn("after a save by name", skill)
                self.assertIn("(the user's Memory setting allows it)", skill)
                # Round 7: the handoff note is always saved when the tool is listed (Memory is
                # shared across apps), but it rides with the write, never alone, and is short:
                # in round 6 it repeated AAWF.md and the design note (about 450 tokens a time).
                self.assertIn("save one handoff note without asking, in the message that writes the result, "
                              "never one of its own", skill)
                self.assertIn("At most 60 words, only what AAWF.md and the files you changed don't say", skill)
                self.assertNotIn("no handoff note is saved", skill)
                self.assertIn("Update the file in the message that writes the change", skill)
                self.assertNotIn("At the end, one edit", skill)
                for path, value in files.items():
                    if path.endswith(".md"):
                        self.assertNotIn("workflow_format_version", value.decode(), path)
        for asset in ("aawf-chatgpt-instructions.md", "aawf-gemini-instructions.md"):
            with self.subTest(asset=asset):
                text = (build.downloads_dir(ROOT) / asset).read_text(encoding="utf-8")
                self.assertEqual(text.count(rule), 1)
                self.assertEqual(text.count("\n## AAWF.md\n"), 1)
                section = text.split("\n## AAWF.md\n", 1)[1].split("\n## ", 1)[0]
                self.assertIn("give only the changed lines", section)
                self.assertNotIn("offer", section)
                self.assertNotIn("file hashes", text)

    def test_coding_skill_stays_small(self):
        size = len(build.skill_files(ROOT)["aawf-coding"]["SKILL.md"])
        self.assertLessEqual(size, 9500, "trim repetition before adding text")
        skill = build.skill_files(ROOT)["aawf-coding"]["SKILL.md"].decode()
        method = skill.split("<!-- aawf:method -->\n", 1)[1].split("\n<!-- /aawf:method -->", 1)[0]
        self.assertTrue(method.startswith("You are a senior engineer:"), method[:80])
        self.assertEqual(re.findall(r"^(\d)\. ", method, re.M), list("123456"))
        # Round 5: a fact check starts with a local primary check. Round 6: no subagent at all.
        self.assertIn("first try a local primary check", method)
        self.assertIn("one page only if you can fetch it yourself", method)
        self.assertNotIn("subagent", method)
        self.assertNotIn("(or creation)", method)
        # Round 6 (15 Dec): each rule appears once, where it applies; the writing goes in one
        # message, and the full check, the AAWF.md update and the save share the last one.
        self.assertNotIn("Never:\n", method)
        self.assertIn("no row that passes for the same reason as another or that the suite already covers", method)
        # Round 7 (15 Dec): measured on the round-6 runs, AAWF bookkeeping took a round trip of
        # its own in every session, reads took 2 to 6 rounds and checks 1 to 4. So: two read
        # rounds, the AAWF.md update in the write message with the check as its last call, one
        # check call, and a 100-word report.
        self.assertIn("Read in two rounds where you can", method)
        self.assertIn("Check in one quiet call", method)
        self.assertIn("rerun only what failed", method)
        self.assertIn("at most 100 words", method)
        # Round 8 (15 Dec): round 7 wrote code, tests, docs and notes in one message. On the
        # larger test project that doubled the thinking in the first session (about 12.6k tokens
        # against 6.9k), and notes written before the check lost accuracy points. So:
        # a short decision with no drafting, code and tests first, docs and notes after the check.
        self.assertIn("Decide once, after the last read, in a few lines", method)
        self.assertIn("don't draft code, tests or wording before you write them", method)
        self.assertIn("Write the code, its tests and the AAWF.md update in one message, ending with the check; "
                      "docs and notes wait for step 6.", method)
        self.assertIn("write them in one message, with the handoff save", method)
        self.assertIn("claim nothing your reads and checks didn't show", method)
        self.assertIn("With neither, the save goes in the step 4 message.", method)
        self.assertIn("Then report, with no call in between", method)
        self.assertIn("a requested changelog or closing note, in full. It comes last, after any sources, "
                      "under its own label", method)

    def test_research_work_and_everyday_finish_in_few_round_trips(self):
        # Round 11: the round-trip rules that won for Coding, adapted. Each Skill stays no
        # larger than before the round, and keeps its quality rules.
        skills = build.skill_files(ROOT)
        method = {}
        for field, limit in (("research", 7796), ("work", 8502), ("everyday", 6833)):
            skill = skills[f"aawf-{field}"]["SKILL.md"].decode()
            self.assertLessEqual(len(skill.encode()), limit, f"{field}: trim repetition before adding text")
            method[field] = skill.split("<!-- aawf:method -->\n", 1)[1].split("\n<!-- /aawf:method -->", 1)[0]
            self.assertNotIn("subagent", method[field])
            self.assertEqual(skills["aawf"][f"guides/{field}.md"].decode(),
                             f"# {field.title()}\n\n{method[field]}\n")
        for field in ("research", "work"):
            self.assertIn("in the fewest messages", method[field])
            self.assertEqual(re.findall(r"^(\d)\. ", method[field], re.M), list("1234"))
            self.assertIn("Use a task list only past about six steps.", method[field])
        research, work, everyday = method["research"], method["work"], method["everyday"]
        self.assertIn("Search once: in one message, every search and read", research)
        self.assertIn("a second round only for open claims", research)
        self.assertIn("no page twice", research)
        self.assertIn("Stop when every required claim has a source or is marked unresolved", research)
        self.assertIn("Write once, undrafted, citing as you write", research)
        self.assertIn("Check once:", research)
        for kept in ("contrary evidence stay required", "Never invent citations",
                     "Never remove citations or caveats to save tokens", "If only supplied sources are allowed"):
            self.assertIn(kept, research)
        self.assertIn("In one message, make every call that doesn't need another's result.", work)
        self.assertIn("Decide in a few unprinted lines, drafting no wording", work)
        self.assertIn("Apply the user's format or workflow once", work)
        self.assertIn("Write the whole deliverable in one pass (a file in one write)", work)
        self.assertIn("Review once, fix in one edit, then stop", work)
        for kept in ("the same text in two places is not two sources", "No placeholders in a complete deliverable",
                     "Check spending + reserve + balance = ceiling", "Count every visible word against a stated limit"):
            self.assertIn(kept, work)
        self.assertTrue(everyday.startswith("Answer now, in one message, from what is supplied"), everyday[:80])
        self.assertIn("no plan, preamble, AAWF.md or tool call unless the request can't be met without it", everyday)
        self.assertIn("A short rewrite, translation or summary of supplied text needs none.", everyday)
        self.assertIn('words like "not"', everyday)
        for name, files in skills.items():
            for path, value in files.items():
                if path.endswith(".md"):
                    self.assertIsNone(re.search(r"teacher|school", value.decode(), re.I), (name, path))

    def test_claude_code_line_loads_the_skill_with_the_first_reads(self):
        note = (ROOT / "hosts/claude-code.md").read_text(encoding="utf-8")
        line = note.split("```\n")[1]
        self.assertIn("in your first message, without asking, together with your opening reads", line)
        self.assertIn("A greeting, casual chat or a message that only says work is coming needs none.", line)
        self.assertNotIn("before your first other tool call", line)

    def test_round_12_short_requests_load_no_skill_and_usual_way_is_quoted(self):
        # Round 12 (17 Dec), measured on series K1 and K2: on short everyday requests the Skill
        # load, the tool schemas and one AAWF round trip added 48 to 66% to the cost in 4 of 4
        # pairs, with no reliable gain. And "my usual format" was never found in 4 of 4 runs:
        # the description was a paraphrase, the kind was "work" for an everyday workflow and
        # difficulty "small" skipped the lookup. Each Skill stays no larger than before.
        note = (ROOT / "hosts/claude-code.md").read_text(encoding="utf-8")
        line = note.split("```\n")[1]
        self.assertNotIn("aawf-everyday", line)
        self.assertIn("Answer a short request (a quick answer, message, rewrite, translation or summary) directly, "
                      "with no Skill and no AAWF.md", line)
        self.assertIn("aawf_prepare_task with their sentence as task.description, kind everyday, "
                      "explicit_preparation true", line)
        self.assertIn("or asks you to remember something (aawf_save_material)", line)
        skills = build.skill_files(ROOT)
        for name, limit in (("aawf", 8815), ("aawf-coding", 9499), ("aawf-research", 7751),
                            ("aawf-work", 8455), ("aawf-everyday", 6681)):
            with self.subTest(skill=name):
                skill = skills[name]["SKILL.md"]
                self.assertLessEqual(len(skill), limit, "trim repetition before adding text")
                self.assertIn("For their usual way, `description` quotes the user's sentence, `kind` is what they "
                              "get back (`everyday` for a short answer), with `explicit_preparation: true`.",
                              skill.decode())
                self.assertIn("quote their own sentence in `description`",
                              skills[name]["references/preparation.md"].decode())
        everyday = skills["aawf-everyday"]["SKILL.md"].decode()
        self.assertIn("Use an AAWF tool only if the request names the user's usual way or earlier work "
                      "(`aawf_prepare_task`) or asks you to remember (`aawf_save_material`), nothing else.",
                      everyday)

    def test_every_description_fits_the_claude_ai_limit(self):
        for name, files in build.skill_files(ROOT).items():
            with self.subTest(skill=name):
                found = re.findall(r'^description: "(.*)"$', files["SKILL.md"].decode(), re.M)
                self.assertEqual(len(found), 1)
                self.assertLessEqual(len(found[0]), 200, "claude.ai rejects a longer description")

    def test_readme_gives_the_setup_prompt_and_its_links_resolve(self):
        setup = (ROOT / "SKILL_SETUP.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        agent, chat = (block.split("\n", 1)[0].strip() for block in setup.split("```text\n")[1:3])
        self.assertIn('follow "Steps for the agent" in its SKILL_SETUP.md', agent)
        self.assertIn("\n### Steps for the agent\n", setup)
        self.assertIn("skills/aawf", chat)
        self.assertIn(f"   {agent}\n", readme, "README.md and SKILL_SETUP.md give different agent prompts")
        self.assertIn(f"\n{chat}\n", readme, "README.md and SKILL_SETUP.md give different chat-app prompts")
        headings = {re.sub(r"[^a-z0-9 -]", "", line.lstrip("#").strip().lower()).replace(" ", "-")
                    for line in setup.splitlines() if line.startswith("#")}
        for text, name in ((readme, "README.md"), ((ROOT / "AGENTS.md").read_text(encoding="utf-8"), "AGENTS.md")):
            for link in re.findall(r"\]\(([^)]+)\)", text):
                if "://" in link:
                    continue
                target, _, anchor = link.partition("#")
                with self.subTest(file=name, link=link):
                    self.assertTrue((ROOT / target).exists())
                    if anchor:
                        self.assertEqual(target, "SKILL_SETUP.md")
                        self.assertIn(anchor, headings)

if __name__ == "__main__":
    unittest.main()
