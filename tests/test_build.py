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

    def test_every_skill_has_its_aawf_md_rules_and_its_routing_section(self):
        own_kind = {
            "aawf-coding": "This Skill is for code: writing, fixing, reviewing or testing it, and setting up tools.",
            "aawf-research": "This Skill is for finding, checking and comparing facts, sources and numbers, including summaries that need sources.",
            "aawf-work": "This Skill is for documents, plans, reports, long rewrites and translations, and other multi-step work that isn't code.",
            "aawf-everyday": "This Skill is for short answers, messages, short rewrites and translations, and summaries of text the user supplied.",
        }
        for name in build.SKILLS:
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
        self.assertLessEqual(size, 9300, "trim repetition before adding text")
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
        for field, limit in (("research", 6750), ("work", 7500), ("everyday", 3800)):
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
        # Round 13: which short requests get the one recall call is tested with the fresh-chat rule.
        self.assertIn("No call for a self-contained ask", everyday)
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
        self.assertIn("call aawf_prepare_task (their sentence as task.description, kind everyday, "
                      "explicit_preparation true, memory with a query and the folder name as project)", line)
        self.assertIn("Save with aawf_save_material when asked to remember something.", line)
        skills = build.skill_files(ROOT)
        for name, limit in (("aawf", 6500), ("aawf-coding", 9300), ("aawf-research", 6750),
                            ("aawf-work", 7500), ("aawf-everyday", 3800)):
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
        skills = build.skill_files(ROOT)
        before = {"aawf": 8811, "aawf-coding": 9495, "aawf-research": 7747, "aawf-work": 8451,
                  "aawf-everyday": 6675}
        self.assertEqual(set(build.BODY_CAPS), set(build.SKILLS))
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
        # loads no Skill in Claude Code, and inside the Skill it skips the steps, the new map
        # and the note. The saved checklist the request names is still fetched, as kind coding.
        skills = build.skill_files(ROOT)
        coding = skills["aawf-coding"]["SKILL.md"].decode()
        method = coding.split("<!-- aawf:method -->\n", 1)[1].split("\n<!-- /aawf:method -->", 1)[0]
        small = method.split("\n\n")[1]
        self.assertTrue(small.startswith("Small change (the request states the edit and its place, a few lines; "
                                         "never a bug hunt or review): skip the steps."), small[:120])
        self.assertIn("Read the place, edit, run the nearest tests, report", small)
        self.assertIn("no new AAWF.md", small)
        self.assertIn("`aawf_prepare_task` only for saved work or a usual way the request names", small)
        self.assertIn("a save only for a decision worth keeping", small)
        self.assertLessEqual(len(small.encode()), 340)
        self.assertNotIn("small or large", coding)
        self.assertIn("Not for a few-line edit the request spells out", coding.split("---")[1])
        self.assertEqual(skills["aawf"]["guides/coding.md"].decode(), f"# Coding\n\n{method}\n")
        self.assertIn("neither does a small change (a few lines the request spells out)",
                      skills["aawf-coding"]["references/aawf-md.md"].decode())
        line = (ROOT / "hosts/claude-code.md").read_text(encoding="utf-8").split("```\n")[1]
        self.assertIn("Make a small code change the same way (the request states the edit and its place, a few "
                      "lines; never a bug hunt or review): read the place, edit, run the nearest tests, report.", line)
        # A coding workflow is not matched for an everyday task, so the lookup names its kind.
        self.assertIn("names the user's usual way or earlier work (kind coding for a code change)", line)
        # The same series: the review in round 13 moved the write after the formatting but looked
        # for what formatting can raise in two files, not the package, so the error went unreported.
        self.assertIn("In a review, trace each write or delete to every error an earlier call can raise, "
                      "package-wide: data must survive and the error be reported.", method)
        # What made room: wording and rules the ground rules already hold; the earners stay.
        for kept in ("Read in two rounds where you can", "Decide once, after the last read", "Check in one quiet call",
                     "never stash, reset or check out other states", "at most 100 words",
                     "Never edit a changelog file unless asked.", "(code comments aren't docs)"):
            self.assertIn(kept, method)
        self.assertLessEqual(len(skills["aawf-coding"]["SKILL.md"]), 9300)

    def test_round_13_a_fresh_chat_checks_saved_preferences_once_wherever_it_starts(self):
        # Round 13, from series M2: session 2 of the release-notes family asked for a "quick
        # summary ..., this one is for my manager" in a fresh chat, without the word "usual".
        # Round 12's rule (call only when the user refers to saved work) made no call, so neither
        # the saved format nor the manager rule came back: 3 of 9 checks. The rule now reads the
        # same in every place a session can start from, with the same two exceptions.
        skills = build.skill_files(ROOT)
        line = (ROOT / "hosts/claude-code.md").read_text(encoding="utf-8").split("```\n")[1]
        everyday = skills["aawf-everyday"]["SKILL.md"].decode()
        starts = {"Claude Code line": line, "aawf-everyday": everyday,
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
                self.assertRegex(flat, r"self-contained (short )?ask")
                # Exception 2: rules the server already put in its instructions need no call.
                self.assertRegex(flat, r"AAWF server instructions already show (the user's|their) saved rules")
                # The round-12 wording that waited for the user to mention saved work is gone.
                for narrow in ("only for the user's usual way", "Use an AAWF tool only if",
                               "use an AAWF tool only if", "only for a concrete need",
                               "Research alone isn't a reason to recall", "needs no remote call. "):
                    self.assertNotIn(narrow, text)
        for place in ("Claude Code line", "aawf-everyday", "Everyday guide"):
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
