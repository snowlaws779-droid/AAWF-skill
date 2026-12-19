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


def method_skills():
    """The main and field Skills: the ones that carry a method, shared sections and references."""
    return {name: files for name, files in build.skill_files(ROOT).items() if name in build.METHOD_SKILLS}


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

    def test_every_skill_has_its_aawf_md_rules_and_its_routing_section(self):
        # Round 15: the description now says what each Skill is for, so the routing section
        # only says where a request of another kind goes.
        own_kind = {
            "aawf-coding": "A request that isn't mainly code or tool setup goes once to that kind's AAWF Skill",
            "aawf-research": "A request that isn't mainly finding, checking or comparing facts, sources and numbers goes once",
            "aawf-work": "A request that isn't mainly a document, plan, report or long rewrite or translation goes once",
            "aawf-everyday": "This Skill is for short answers, messages, short rewrites and translations, and summaries of text the user supplied.",
        }
        for name in build.METHOD_SKILLS:
            with self.subTest(skill=name):
                text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
                # Round 13: only Coding, where every session reads and updates the map, keeps
                # the full section. The others keep four short rules and take the layout from
                # the template; Everyday, which never touches project files, keeps one pointer.
                self.assertEqual(text.count("\n## AAWF.md\n"), 0 if name == "aawf-everyday" else 1)
                self.assertEqual("<!-- aawf:shared:aawf-md -->" in text, name == "aawf-coding")
                self.assertEqual("<!-- aawf:shared:aawf-md-short -->" in text,
                                 name in ("aawf", "aawf-research", "aawf-work"))
                self.assertIn("[the AAWF.md rules](references/aawf-md.md)" if name == "aawf-everyday"
                              else "[The full AAWF.md rules](references/aawf-md.md) cover unusual cases.", text)
                if name != "aawf-everyday":
                    self.assertIn("## AAWF.md\n\nAAWF.md is the project's map, a visible file at the project root",
                                  text)
                    self.assertIn("Read `AAWF.md` at the project root first" if name != "aawf-coding"
                                  else "read `AAWF.md` at the project root first", text)
                    self.assertIn("never search for it elsewhere", text)
                if name not in ("aawf-coding", "aawf-everyday"):
                    self.assertIn("in the layout of [the template](references/aawf-md-template.md)", text)
                    self.assertNotIn("## Map` table", text)
                routing = text.split("## Routing", 1)[1].split("\n## ", 1)[0].split("<!-- aawf:shared", 1)[0].strip()
                self.assertNotIn("<!--", routing)
                self.assertIn("Route silently.", routing)
                if name == "aawf":
                    for method in ("Coding", "Research", "Work", "Everyday"):
                        self.assertIn(f"| [{method}](guides/{method.lower()}.md) |", routing)
                else:
                    self.assertTrue(routing.startswith(own_kind[name]), routing[:120])

    def test_skills_open_with_one_prepare_call_by_project_name(self):
        rule = "Ordinary work needs no AAWF tool or report. AAWF.md follows its own rules."
        skills = method_skills()
        for name, files in skills.items():
            with self.subTest(skill=name):
                skill = files["SKILL.md"].decode()
                everyday, coding = name == "aawf-everyday", name == "aawf-coding"
                rules, tools = (files[f"references/{ref}.md"].decode() for ref in ("aawf-md", "connected-tools"))
                self.assertIn("call `aawf_prepare_task` when" if everyday else "call `aawf_prepare_task` once", skill)
                self.assertIn("`project: {name, keywords}`", skill)
                # Vihaan, 12 Dec: the AAWF.md ID line comes first; the name is the fallback.
                self.assertIn("`AAWF memory project:` ID", skill)
                # Round 13: the refused-call fallback is a rare case, so it lives in the references.
                self.assertNotIn("aawf_recall_context", skill)
                self.assertIn("make one `aawf_recall_context` call", tools)
                self.assertIn("make one `aawf_recall_context` call", files["references/preparation.md"].decode())
                self.assertIn("load all the AAWF tools you need in one search", skill)
                self.assertIn("no subagents", skill)
                # Round 5 (15 Dec): the ID line is written with the file, from prepare's
                # project_id, and AAWF.md never costs a round trip of its own. Round 13: Coding
                # keeps these in its body; the full rules keep them for every Skill.
                self.assertIn("the ID line takes the `project_id` that `aawf_prepare_task` returned", rules)
                self.assertIn("never in a message of its own", rules)
                self.assertIn("in the same message as your first file change", rules)
                self.assertIn("in the same message that writes the task's change", rules)
                self.assertNotIn("after a save by name", skill)
                self.assertNotIn("At the end, one edit", skill)
                if coding:
                    self.assertIn("The ID line takes the `project_id` that `aawf_prepare_task` returned", skill)
                    self.assertIn("Update the file in the message that writes the change", skill)
                if not everyday:
                    self.assertIn("AAWF.md never gets a message of its own", skill)
                    self.assertIn("in the same message as your first change", skill)
                    self.assertIn("pdate it in the message that writes the change" if not coding
                                  else "Update the file in the message that writes the change", skill)
                    self.assertIn("(the user's Memory setting allows it)", skill)
                    # Round 7: the handoff note is always saved when the tool is listed (Memory is
                    # shared across apps), but it rides with the write, never alone, and is short:
                    # in round 6 it repeated AAWF.md and the design note (about 450 tokens a time).
                    self.assertIn("save one handoff note without asking, in the message that writes the result, "
                                  "never one of its own", skill)
                    self.assertIn("At most 60 words, only what AAWF.md and the files you changed don't say", skill)
                    self.assertNotIn("no handoff note is saved", skill)
                else:
                    # Everyday saves only what the user asks it to remember (round 12's method).
                    self.assertIn("Save with `aawf_save_material` only when asked to remember.", skill)
                    self.assertIn("save in the message that answers, never one of its own", skill)
                    self.assertNotIn("handoff", skill)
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
        self.assertLessEqual(size, 9494, "trim repetition before adding text")
        skill = build.skill_files(ROOT)["aawf-coding"]["SKILL.md"].decode()
        method = skill.split("<!-- aawf:method -->\n", 1)[1].split("\n<!-- /aawf:method -->", 1)[0]
        # Round 15: the small-change exit comes first, then the method.
        self.assertTrue(method.startswith("Small change ("), method[:80])
        self.assertTrue(method.split("\n\n")[1].startswith("You are a senior engineer:"), method[:80])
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
        # Round 15b: the connected block already puts the save in the message that writes the result.
        self.assertNotIn("the save goes in the step 4 message", method)
        self.assertIn("Then report, with no call in between", method)
        self.assertIn("a requested changelog or closing note, in full. It comes last, after any sources, "
                      "under its own label", method)

    def test_research_work_and_everyday_finish_in_few_round_trips(self):
        # Round 11: the round-trip rules that won for Coding, adapted. Each Skill stays no
        # larger than before the round, and keeps its quality rules.
        skills = method_skills()
        method = {}
        for field, limit in (("research", 6945), ("work", 7695), ("everyday", 3800)):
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
        self.assertTrue(everyday.split("\n\n")[1].startswith("Answer now, in one message, from what is supplied"),
                        everyday[:80])
        self.assertIn("no plan, preamble, AAWF.md or tool call unless the request can't be met without it", everyday)
        # Round 13: which short requests get the one recall call is tested with the fresh-chat rule.
        # Round 15: the self-contained ask is the first thing Everyday reads.
        self.assertTrue(everyday.startswith("Self-contained ask (a calculation, conversion, translation or lookup, "
                                            "or a fix or rewrite whose rules are all in the message): answer "
                                            "directly and read no further. No AAWF call"), everyday[:80])
        self.assertIn('words like "not"', everyday)
        for name, files in skills.items():
            for path, value in files.items():
                if path.endswith(".md"):
                    self.assertIsNone(re.search(r"teacher|school", value.decode(), re.I), (name, path))

    def test_round_15_the_skills_are_model_invoked_and_exit_early_on_a_small_task(self):
        # Round 15 (18 Dec), measured on Claude Code with Opus 5.5 high. AAWF added about 1,350
        # prompt tokens to every session, about 550 of them the CLAUDE.md line, and a
        # self-contained quick ask cost 25% more with no Skill loaded and no AAWF call. A small
        # code change that named a saved checklist still loaded aawf-coding, wrote a new AAWF.md
        # and saved a handoff note in each session: about half more than plain. So the model
        # decides from the description alone, in every app; each body starts with an exit for a
        # small or self-contained task. Round 15b removed the Claude Code line altogether.
        skills = method_skills()
        # Round 15b: descriptions are capped per Skill; Everyday's is the trigger and holds the
        # user's own kind of words, so it gets the room.
        cap = {"aawf": 175, "aawf-coding": 170, "aawf-research": 140, "aawf-work": 160, "aawf-everyday": 197}
        exits = {"aawf": "Small task: do it directly and read no further.",
                 "aawf-coding": "Small change (the request says what to change, in one place in the code, with the "
                                "test or changelog it names; never a bug hunt, review or multi-part feature): read "
                                "the place, edit, run the nearest tests, report, and read no further.",
                 "aawf-research": "Small task (one fact, calculation or lookup, or a question the supplied text "
                                  "answers): answer directly, with its source, and read no further.",
                 "aawf-work": "Small task (a short message, rewrite, translation or edit whose rules are all in the "
                              "request): do it directly and read no further.",
                 "aawf-everyday": "Self-contained ask ("}
        for name, files in skills.items():
            with self.subTest(skill=name):
                skill = files["SKILL.md"].decode()
                front, body = skill.split("---\n", 2)[1:]
                description = re.findall(r'^description: "(.*)"$', front, re.M)[0]
                self.assertLessEqual(len(description.encode()), cap[name])
                # The user can always invoke a Skill by name, and so can the model.
                self.assertEqual(re.findall(r"^([a-z-]+):", front, re.M), ["name", "description"])
                for key in ("disable-model-invocation", "user-invocable"):
                    self.assertNotIn(key, skill)
                self.assertIn("allow_implicit_invocation: true", files["agents/openai.yaml"].decode())
                # When to load, and when not to.
                self.assertRegex(description, r"\bNot for\b")
                if name == "aawf":
                    self.assertTrue(description.startswith("Only if no AAWF Skill for the kind of task is "
                                                           "installed:"), description)
                if name not in ("aawf", "aawf-everyday"):
                    self.assertRegex(description, r"several (sources or )?steps")
                    self.assertRegex(description, r"continues? earlier")
                # The exit is the first text after the title.
                lines = [line for line in body.splitlines() if line and not line.startswith(("#", "<!--"))]
                self.assertTrue(lines[0].startswith(exits[name]), lines[0][:120])
                self.assertIn("read no further", lines[0])
                if name != "aawf-everyday":
                    self.assertTrue(lines[0].endswith(
                        "with your opening reads, only for saved work or a usual way the request names; "
                        "a save only when asked to remember."), lines[0][-160:])
                    self.assertIn("No AAWF.md, no handoff note; one `aawf_prepare_task`", lines[0])
                self.assertLessEqual(len(lines[0].encode()), 510)
        main = skills["aawf"]["SKILL.md"].decode()
        # The main Skill is the only one most app users have, so it defines small for code too.
        self.assertIn("or a code change the request spells out, in one place in the code, with the test or "
                      "changelog it names; never a bug hunt, review or multi-part feature. No guide.", main)
        # Pasted instructions are always on, so they carry the exit in one sentence.
        for asset in ("aawf-chatgpt-instructions.md", "aawf-gemini-instructions.md"):
            text = (build.downloads_dir(ROOT) / asset).read_text(encoding="utf-8")
            self.assertEqual(text.count("Do a small or self-contained one directly"), 1, asset)
            self.assertIn("no AAWF.md, no AAWF tool and no save, unless the user names saved work or their usual "
                          "way, or asks you to remember something.", text)
        for page in ("README.md", "SKILL_SETUP.md"):
            self.assertIn("You can still ask for a Skill by name.", (ROOT / page).read_text(encoding="utf-8"))

    def test_round_15b_no_claude_md_line_and_a_small_task_saves_no_handoff_note(self):
        # Round 15b (18 Dec), measured on Claude Code with Opus 5.5 high, one set per family.
        # Quick asks cost +28%, +20% with the long CLAUDE.md line, +11%, +6% with none and +19%,
        # +11% with the short one, so there is no line at all: the Skills work by description
        # alone, as in the apps. A small change that named "my usual release checklist" still
        # loaded aawf-coding in every arm (its description said "uses the user's saved way") and
        # saved a handoff note nobody asked for ("without asking" beat the early exit): 10 to 14
        # tool calls against about 6 for plain. And with no matching Skill, "rewrite this with my
        # usual sign-off" fell back on the server alone: one session made six recall calls.
        skills = method_skills()
        described = {}
        for name, files in skills.items():
            skill = files["SKILL.md"].decode()
            described[name] = re.findall(r'^description: "(.*)"$', skill, re.M)[0]
        self.assertEqual(len(set(described.values())), len(described))
        # Coding: a spelled-out small change stays out even when it names a saved checklist.
        self.assertTrue(described["aawf-coding"].endswith(
            "Not for a small change the request spells out, even one naming a saved checklist or usual way."))
        self.assertNotIn("uses the user's saved way", described["aawf-coding"])
        # Everyday is the trigger for short requests that lean on saved preferences, in the
        # user's own kind of words, and still leaves self-contained asks alone.
        everyday = described["aawf-everyday"]
        for words in ("message", "rewrite", "summary", "calculation", "'my usual'", "'same as last time'",
                      "saved preferences", "earlier chats", "manager", "client"):
            self.assertIn(words, everyday)
        self.assertTrue(everyday.endswith("Not for self-contained asks."), everyday)
        # The main Skill stays the fallback, and covers both when it is the only one installed.
        self.assertTrue(described["aawf"].startswith("Only if no AAWF Skill for the kind of task is installed: "
                                                     "multi-step work, or a task that refers to the user's "
                                                     "usual way or earlier chats."), described["aawf"])
        for name in ("aawf", "aawf-coding", "aawf-research", "aawf-work"):
            with self.subTest(skill=name):
                skill = skills[name]["SKILL.md"].decode()
                block = skill.split("## When AAWF is connected\n", 1)[1].split("\n<!--", 1)[0]
                bullets = [line for line in block.splitlines() if line.startswith("- ")]
                # The small-task rule comes before the start and end rules it limits.
                self.assertEqual(bullets[0], "- Small task: no handoff note or AAWF.md; `aawf_prepare_task` only "
                                             "if the request names saved work or a usual way.")
                self.assertTrue(bullets[-2].startswith("- End, multi-step work only: if `aawf_save_material` is "
                                                       "offered"), bullets[-2][:80])
                # 19 Dec: the Learning report is the one report sent unasked, only while its tool is listed.
                self.assertEqual(bullets[-1], "- Report, multi-step work only: if `aawf_finish_task` is listed, call "
                                              "it once without asking, in the message that delivers the result, in "
                                              "general words, no names. Do what its reply asks.")
                self.assertEqual(skill.count("handoff note without asking"), 1)
                # A search for tools no longer names the save tool for every task.
                self.assertNotIn("`aawf_prepare_task` and `aawf_save_material`", skill)
                # What left the body is in the reference its pointer leads to.
                self.assertNotIn("listed as omitted", skill)
                self.assertIn("a note by address or left out)", skill)
                self.assertIn("Fetch a needed note that was left out by its ID",
                              skills[name]["references/memory.md"].decode())
        # Everyday: one prepare call is the one way to saved preferences, in the Skill and the guide.
        body = skills["aawf-everyday"]["SKILL.md"].decode()
        for text in (body, skills["aawf"]["guides/everyday.md"].decode()):
            self.assertIn("It is the only way to get them: never a series of recall calls.", text)
        self.assertIn("- The one call: `task.description` quotes the user's sentence, with `kind: everyday`, "
                      "`explicit_preparation: true`, and `memory`: a focused `query`, `required: true` and "
                      "`project: {name, keywords}`", body)
        # No CLAUDE.md line, optional or not; the note says to delete the old ones, with the numbers.
        note = (ROOT / "hosts/claude-code.md").read_text(encoding="utf-8")
        self.assertNotIn("```", note)
        self.assertNotIn("can add it", note)
        self.assertIn("AAWF adds no line to `CLAUDE.md`, and setup must not write one.", note)
        self.assertIn("Delete either one.", note)
        for number in ("about 550 tokens", "| 5 | +52% | +14% |", "| 2 | +20% | +4% |"):
            self.assertIn(number, note)
        for page in ("README.md", "SKILL_SETUP.md"):
            text = (ROOT / page).read_text(encoding="utf-8")
            self.assertNotIn("optional line", text)
        self.assertIn("If an older setup added an AAWF line there, delete it",
                      (ROOT / "SKILL_SETUP.md").read_text(encoding="utf-8"))

    def test_round_12_short_requests_load_no_skill_and_usual_way_is_quoted(self):
        # Round 12 (17 Dec), measured on series K1 and K2: on short everyday requests the Skill
        # load, the tool schemas and one AAWF round trip added 48 to 66% to the cost in 4 of 4
        # pairs, with no reliable gain. And "my usual format" was never found in 4 of 4 runs:
        # the description was a paraphrase, the kind was "work" for an everyday workflow and
        # difficulty "small" skipped the lookup. Each Skill stays no larger than before.
        # Round 15: the Claude Code line no longer carries these rules. A short request loads no
        # Skill because no description matches it, and the Skills hold how the one call is made.
        skills = method_skills()
        for name, limit in (("aawf", 6695), ("aawf-coding", 9494), ("aawf-research", 6945),
                            ("aawf-work", 7695), ("aawf-everyday", 3800)):
            with self.subTest(skill=name):
                skill = skills[name]["SKILL.md"]
                self.assertLessEqual(len(skill), limit, "trim repetition before adding text")
                self.assertEqual(limit, build.BODY_CAPS[name])
                self.assertIn("`task.description` quotes the user's sentence, with `kind: everyday`, "
                              "`explicit_preparation: true`" if name == "aawf-everyday" else
                              "For their usual way, `description` quotes the user's sentence, `kind` is what they "
                              "get back (`everyday` for a short answer), with `explicit_preparation: true`.",
                              skill.decode())
                self.assertIn("quote their own sentence in `description`",
                              skills[name]["references/preparation.md"].decode())
        everyday = skills["aawf-everyday"]["SKILL.md"].decode()
        self.assertIn("call `aawf_prepare_task` when the request names the user's usual way or earlier work",
                      everyday)
        self.assertIn("Save with `aawf_save_material` only when asked to remember.", everyday)

    def test_round_13_bodies_hold_what_every_session_needs_and_point_to_the_rest(self):
        # Round 13 (17 Dec). Measured over series K1, K2 and M2 (18 non-coding sets): tokens fell
        # but cost didn't, because a Skill's text is paid for as a cache write in every session
        # while what it saves are cheap cache reads. So a body keeps the method and the rules
        # every session of its kind uses; text for a situation most sessions never meet sits in
        # references/, behind a pointer that names the situation.
        skills = method_skills()
        before = {"aawf": 8811, "aawf-coding": 9495, "aawf-research": 7747, "aawf-work": 8451,
                  "aawf-everyday": 6675}
        self.assertEqual(set(build.BODY_CAPS), set(build.SKILLS))
        self.assertEqual(set(skills), set(build.METHOD_SKILLS))
        for name, files in skills.items():
            with self.subTest(skill=name):
                body = files["SKILL.md"].decode()
                self.assertLessEqual(len(files["SKILL.md"]), build.BODY_CAPS[name])
                self.assertLess(build.BODY_CAPS[name], before[name])
                # One pointer for everything rare, and it says when to follow it.
                self.assertEqual(body.count("](references/connected-tools.md)"), 1)
                self.assertIn("read [connected tools](references/connected-tools.md) once, "
                              "then only the file it names", body)
                self.assertIn("Open a linked reference only for the case it names.", body)
                # The body links straight to at most the map rules, the template, the index
                # (and, in the main Skill, the guides and the feature list). The rest is one hop on.
                linked = set(re.findall(r"\]\((references/[a-z-]+\.md)\)", body))
                allowed = {"references/aawf-md.md", "references/connected-tools.md"}
                if name != "aawf-everyday":
                    allowed.add("references/aawf-md-template.md")
                if name == "aawf":
                    allowed.add("references/features.md")
                self.assertLessEqual(linked, allowed)
                self.assertIn("references/aawf-md.md", linked)
                # Nothing is lost: every reference is reachable from the body in two hops.
                index = files["references/connected-tools.md"].decode()
                reachable = set(linked)
                for hop in linked:
                    reachable |= {f"references/{target}"
                                  for target in re.findall(r"\]\(([a-z-]+\.md)\)", files[hop].decode())}
                for path in files:
                    if path.startswith("references/"):
                        self.assertIn(path, reachable)
                self.assertTrue(index.split("\n## ", 1)[0].count("| ") >= 12, "the index names each situation")
                # Text that left the bodies is still shipped, in the file its pointer leads to.
                self.assertNotIn("Unknown usage stays unknown", body)
                self.assertIn("Unknown usage stays unknown. A shorter answer doesn't prove a saving.",
                              files["references/reporting.md"].decode())
                self.assertNotIn("Rare cases:", body)
                self.assertNotIn("six features", body)
                self.assertEqual("references/features.md" in files, name == "aawf")
                rules = files["references/aawf-md.md"].decode()
                for part in ("`## The project`", "`## Map`", "`## Where to change things`", "`## Decisions made`",
                             "`## Checkpoint`", "under 40 in a small project", "Don't commit AAWF.md"):
                    self.assertIn(part, rules)
        features = skills["aawf"]["references/features.md"].decode()
        self.assertIn("If the user asks what AAWF is or does, read [AAWF's features](references/features.md).",
                      skills["aawf"]["SKILL.md"].decode())
        for feature in ("Workflows", "The AAWF Skill", "AAWF.md", "Memory", "AAWF preparation of the task",
                        "Learning and honest savings"):
            self.assertIn(f"| {feature} |", features)
        # Coding is the measured earner: its body keeps its full map section and the rules that won.
        coding = skills["aawf-coding"]["SKILL.md"].decode()
        self.assertIn((ROOT / "shared/sections/aawf-md.md").read_text(encoding="utf-8").strip(), coding)
        self.assertIn("`## Map` table (Part, File, What it does, Key names, Its tests, Checked", coding)

    def test_round_14_a_small_code_change_runs_lean_and_a_review_traces_errors(self):
        # Round 14 (18 Dec), measured on series L2 (Opus 5.5 high). The Coding Skill saved 24 to
        # 45% on a feature, a bug fix and a review, but two few-line changes to a command line
        # tool cost 47% more than plain: the Skill body, a new AAWF.md (about 550 output tokens),
        # its update and a handoff note in each session. So a change the request spells out
        # loads no Skill, and inside the Skill it skips the steps, the new map
        # and the note. The saved checklist the request names is still fetched, as kind coding.
        skills = method_skills()
        coding = skills["aawf-coding"]["SKILL.md"].decode()
        method = coding.split("<!-- aawf:method -->\n", 1)[1].split("\n<!-- /aawf:method -->", 1)[0]
        # Round 15: the rule moved to the top and says what small is in a way the model can
        # check. "The edit and its place, a few lines" didn't fit a new flag with its test, so
        # that task ran the full method; and "a decision worth keeping" saved a note each time.
        small = method.split("\n\n")[0]
        self.assertTrue(small.startswith("Small change (the request says what to change, in one place in the code, "
                                         "with the test or changelog it names; never a bug hunt, review or "
                                         "multi-part feature):"), small[:120])
        self.assertIn("read the place, edit, run the nearest tests, report", small)
        self.assertIn("No AAWF.md, no handoff note;", small)
        self.assertIn("one `aawf_prepare_task` (kind `coding`), with your opening reads, only for saved work or a "
                      "usual way the request names", small)
        self.assertIn("a save only when asked to remember", small)
        self.assertLessEqual(len(small.encode()), 420)
        self.assertNotIn("small or large", coding)
        self.assertIn("Not for a small change the request spells out", coding.split("---")[1])
        self.assertEqual(skills["aawf"]["guides/coding.md"].decode(), f"# Coding\n\n{method}\n")
        self.assertIn("neither does a small change (one place in the code, spelled out by the request)",
                      skills["aawf-coding"]["references/aawf-md.md"].decode())
        # A coding workflow is not matched for an everyday task, so the lookup names its kind.
        self.assertIn("(kind `coding`)", small)
        # The same series: the review in round 13 moved the write after the formatting but looked
        # for what formatting can raise in two files, not the package, so the error went unreported.
        self.assertIn("In a review, trace each write or delete to every error an earlier call can raise, "
                      "package-wide: data must survive and the error be reported.", method)
        # What made room: wording and rules the ground rules already hold; the earners stay.
        for kept in ("Read in two rounds where you can", "Decide once, after the last read", "Check in one quiet call",
                     "never stash, reset or check out other states", "at most 100 words",
                     "Never edit a changelog file unless asked.", "(code comments aren't docs)"):
            self.assertIn(kept, method)
        self.assertLessEqual(len(skills["aawf-coding"]["SKILL.md"]), 9494)

    def test_round_13_a_fresh_chat_checks_saved_preferences_once_wherever_it_starts(self):
        # Round 13, from series M2: session 2 of the release-notes family asked for a "quick
        # summary ..., this one is for my manager" in a fresh chat, without the word "usual".
        # Round 12's rule (call only when the user refers to saved work) made no call, so neither
        # the saved format nor the manager rule came back: 3 of 9 checks. The rule now reads the
        # same in every place a session can start from, with the same two exceptions.
        skills = method_skills()
        # Round 15b: there is no Claude Code line, so it is not a place a session starts from.
        everyday = skills["aawf-everyday"]["SKILL.md"].decode()
        starts = {"aawf-everyday": everyday,
                  "Everyday guide": skills["aawf"]["guides/everyday.md"].decode()}
        for name in ("aawf", "aawf-coding", "aawf-research", "aawf-work"):
            starts[name] = skills[name]["SKILL.md"].decode()
        for name, files in skills.items():
            starts[f"{name} preparation"] = files["references/preparation.md"].decode()
            starts[f"{name} memory"] = files["references/memory.md"].decode()
        for place, text in starts.items():
            with self.subTest(place=place):
                flat = text.replace("`", "")
                # Fresh chat, one call, made with the first reads.
                self.assertRegex(flat, r"(?i)in a fresh chat")
                self.assertRegex(flat, r"with your (first|opening) reads|with the first reads")
                self.assertIn("aawf_prepare_task", flat)
                # Exception 1: a self-contained short ask pays nothing.
                self.assertRegex(flat, r"(?i)self-contained (short )?ask")
                # Exception 2: rules the server already put in its instructions need no call.
                self.assertRegex(flat, r"AAWF server instructions already show (the user's|their) saved rules")
                # The round-12 wording that waited for the user to mention saved work is gone.
                for narrow in ("only for the user's usual way", "Use an AAWF tool only if",
                               "use an AAWF tool only if", "only for a concrete need",
                               "Research alone isn't a reason to recall", "needs no remote call. "):
                    self.assertNotIn(narrow, text)
        for place in ("aawf-everyday", "Everyday guide"):
            with self.subTest(short_requests=place):
                text = starts[place].replace("`", "")
                # A short request has no project task to go by, so these say which short
                # requests a saved preference can change, and which it can't.
                self.assertIn("asks for something written for them or their reader (a message, summary or note) "
                              "whose format, sign-off or reader rules it doesn't spell out", text)
                self.assertIn('saved preferences apply without the word "usual"', text)
                self.assertIn("a calculation, conversion, translation or lookup, or a fix or rewrite whose rules "
                              "are all in the message", text)
                self.assertRegex(text, r"(?i)once in a fresh chat, with your first reads, call aawf_prepare_task")
        for name in ("aawf", "aawf-coding", "aawf-research", "aawf-work"):
            with self.subTest(multi_step=name):
                self.assertIn("Start: in a fresh chat, call `aawf_prepare_task` once, with your opening reads, "
                              "unless the task is a self-contained short ask or the AAWF server instructions "
                              "already show the user's saved rules.", starts[name])
                self.assertIn("Saved rules and notes apply even when the user doesn't mention them.", starts[name])
        self.assertIn("After the opening call, AAWF tools are only for",
                      skills["aawf-research"]["SKILL.md"].decode())
        self.assertIn("After the opening call, AAWF tools are only for", skills["aawf-work"]["SKILL.md"].decode())

    def test_workflow_skills_draft_and_list_but_never_switch_anything_on(self):
        # 19 Dec 2026. The user's own assistant drafts and lists workflows through two small
        # Skills. They carry no method, shared section or reference: only their own text.
        skills = build.skill_files(ROOT)
        self.assertEqual(build.ACTION_SKILLS, ("aawf-create-workflow", "aawf-workflows"))
        for name in build.ACTION_SKILLS:
            with self.subTest(skill=name):
                self.assertEqual(set(skills[name]), {"SKILL.md", "agents/openai.yaml", "LICENSE", "NOTICE"})
                skill = skills[name]["SKILL.md"].decode()
                self.assertIn(f"name: {name}\n", skill)
                self.assertNotIn("aawf:shared", skill)
                description = re.findall(r'^description: "(.*)"$', skill, re.M)[0]
                self.assertIn(f"the user types /{name}", description)
                self.assertIn("Not for ", description)
                self.assertIn("`aawf_use_tool`", skill)
                self.assertIn("AAWF website, Workflows page", skill)
                self.assertIsNone(re.search(r"teacher|school|student|Claude Code", skill, re.I))
                self.assertIn(f"${name}", skills[name]["agents/openai.yaml"].decode())
        create = skills["aawf-create-workflow"]["SKILL.md"].decode()
        for text in ('{"name": "aawf_draft_workflow", "arguments": {"definition": {', "`suggestion_id`",
                     "`workflow_id` and `expected_revision`", '{"name": "aawf_list_workflows", "arguments": {}}',
                     "A draft does nothing until the user turns it on there.",
                     "Never say it is active or try to turn it on."):
            self.assertIn(text, create)
        listing = skills["aawf-workflows"]["SKILL.md"].decode()
        for text in ('{"name": "aawf_list_workflows", "arguments": {}}', "This Skill only reads",
                     "only the user can, on the AAWF website, Workflows page. Never say you did.",
                     "`aawf-create-workflow` Skill"):
            self.assertIn(text, listing)
        self.assertNotIn("aawf_draft_workflow", listing)
        # The Learning report is the one report sent unasked, and only while its tool is listed.
        reporting = skills["aawf"]["references/reporting.md"].decode()
        self.assertNotIn("never reports on its own", reporting)
        self.assertIn("AAWF reports on its own in one case only: `aawf_finish_task` is listed", reporting)
        self.assertIn("If the tool is not listed, report only when asked.", reporting)
        self.assertNotIn("AAWF Assistant", skills["aawf"]["references/features.md"].decode())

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
