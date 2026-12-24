"""Verify the seven Skills, shared sources and downloadable packages."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import posixpath
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("package_builder", ROOT / "scripts/build.py")
assert spec and spec.loader
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)

LINK = re.compile(r"\]\(([^)#]+)(?:#[^)]*)?\)")
# Retired features and wording that must not come back into any Skill or host file.
RETIRED = re.compile(r"respan|rag filter|rag_filter|aawf lite|aawf-lite|luna|student|tutor|teach|school|"
                     r"water|context_filter|aawf_prepare_context|six small tools|sustainab", re.I)


def local_links(path: str, text: str) -> list[str]:
    return [posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
            for target in LINK.findall(text) if "://" not in target]


class SkillPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skills = builder.skill_files()

    def test_seven_skills_each_install_alone(self):
        self.assertEqual(set(self.skills), {"aawf", "aawf-coding", "aawf-research", "aawf-work", "aawf-everyday",
                                            "aawf-create-workflow", "aawf-workflows"})
        for name, files in self.skills.items():
            with self.subTest(skill=name):
                self.assertEqual([p for p in files if p.endswith("SKILL.md")], ["SKILL.md"])
                text = files["SKILL.md"].decode()
                self.assertEqual(re.search(r"^name: (.+)$", text, re.M).group(1), name)
                # Skills uploaded to claude.ai allow at most 200 characters of description.
                self.assertLessEqual(len(json.loads(re.search(r"^description: (.+)$", text, re.M).group(1))), 200)
                implicit = "false" if name == "aawf-coding" else "true"
                self.assertIn("allow_implicit_invocation: " + implicit, files["agents/openai.yaml"].decode())
                for path, value in files.items():
                    if path.endswith(".md"):
                        for target in local_links(path, value.decode()):
                            self.assertIn(target, files, (name, path, target))

    def test_setup_lists_each_installable_skill_once(self):
        guide = (ROOT / "SKILL_SETUP.md").read_text(encoding="utf-8")
        self.assertCountEqual(re.findall(r"^\| `(aawf[\w-]*)` \|", guide, re.M), self.skills.keys())

    def test_local_reader_is_independent_of_coding(self):
        for name, files in self.skills.items():
            scripts = [p for p in files if p.startswith("scripts/")]
            expected = ["scripts/aawf.py", "scripts/setup_project.py", "scripts/reader.txt",
                        "scripts/evidence.txt", "scripts/Description.txt",
                        "scripts/discover.py", "scripts/discovery.txt", "scripts/explore.py",
                        "scripts/regions.py", "scripts/partners.py", "scripts/navigation.txt",
                        "scripts/variants.py", "scripts/check_change.py",
                        "scripts/surroundings.py", "scripts/follow.txt", "scripts/preview.py",
                        "scripts/brief.py", "scripts/brief.txt", "scripts/guide.txt",
                        "scripts/crosscheck.py", "scripts/orientation.py", "scripts/links.py",
                        "scripts/parallel_cases.py", "scripts/survey.py", "scripts/review.txt"]
            if name == "aawf-coding":
                expected.append("scripts/focus.py")
            self.assertEqual(scripts, expected if name in {"aawf", "aawf-work", "aawf-research", "aawf-coding"} else [])
            for script in scripts:
                self.assertEqual(files[script], self.skills["aawf-coding"][script])
            reader = name in {"aawf", "aawf-coding", "aawf-research", "aawf-work"}
            self.assertEqual(b"scripts/aawf.py" in files["SKILL.md"], reader)
            if reader:
                self.assertIn(b"MUST", files["SKILL.md"])
                self.assertIn(b"MUST", files["scripts/reader.txt"])
                if name != "aawf-coding":
                    self.assertIn(b'--find "specific terms"', files["SKILL.md"])
                    self.assertIn(b"calculations needing every row", files["SKILL.md"])
            adapted = builder.gemini_files(files)
            self.assertFalse(any(p.endswith(".py") for p in adapted))
            self.assertNotIn(b"scripts/aawf.py", adapted["SKILL.md"])
        self.assertNotIn(b"scripts/aawf.py", self.skills["aawf"]["guides/coding.md"])

    def test_reader_rule_requires_net_savings_and_multiple_searches(self):
        for name in ("aawf", "aawf-work", "aawf-research", "aawf-coding"):
            files = self.skills[name]
            for path in ("SKILL.md", "scripts/reader.txt"):
                with self.subTest(skill=name, path=path):
                    text = files[path].decode()
                    self.assertRegex(text, r"2\+ searches and likely saves tokens including follow-ups, .*MUST")
                    self.assertNotIn("8 KiB or more combined", text)
                    if path == "scripts/reader.txt":
                        self.assertLessEqual(len(files[path]), 450)
                        self.assertIn("Skip tables", text)
                        self.assertIn("Check only gaps", text)

    def test_coding_entry_point_requires_explicit_invocation(self):
        text = self.skills["aawf-coding"]["SKILL.md"].decode()
        description = json.loads(re.search(r"^description: (.+)$", text, re.M).group(1))
        self.assertIn("Manual only", description)
        self.assertIn("disable-model-invocation: true", text)
        self.assertIn("unless the user or project forbids it", text)
        self.assertIn("Skip read-only work", text)

    def test_every_shared_file_is_reachable_from_skill_md(self):
        for name, files in self.skills.items():
            reached, queue = set(), ["SKILL.md"]
            while queue:
                path = queue.pop()
                if path in reached:
                    continue
                reached.add(path)
                queue += [t for t in local_links(path, files[path].decode()) if t.endswith(".md")]
            markdown = {p for p in files if p.endswith(".md")}
            self.assertEqual(markdown - reached, set(), name)

    def test_shared_copies_match_their_one_source(self):
        for name in builder.METHOD_SKILLS:
            files = self.skills[name]
            for shared in builder.SHARED:
                self.assertEqual(files[f"references/{shared}"], (ROOT / "shared" / shared).read_bytes(), (name, shared))

    def test_main_guides_are_the_field_skills_methods(self):
        main = self.skills["aawf"]
        for field in builder.FIELDS:
            source = self.skills[f"aawf-{field}"]["SKILL.md"].decode()
            method = source.split("<!-- aawf:method -->\n", 1)[1].split("\n<!-- /aawf:method -->", 1)[0]
            self.assertEqual(main[f"guides/{field}.md"].decode(), f"# {field.title()}\n\n{method.strip()}\n")
            self.assertNotIn("guides/", "\n".join(self.skills[f"aawf-{field}"]))

    def test_no_retired_feature_or_wording_in_any_skill_or_host_file(self):
        for name, files in self.skills.items():
            for path, value in files.items():
                if path.endswith(".md") and path != "NOTICE":
                    self.assertIsNone(RETIRED.search(value.decode()), (name, path))
        for host in (ROOT / "hosts").glob("*.md"):
            self.assertIsNone(RETIRED.search(host.read_text(encoding="utf-8")), host.name)
        self.assertNotIn(b"#A user", b"".join(self.skills["aawf"].values()))

    def test_generated_files_are_current_and_nothing_dead_is_left(self):
        expected = builder.outputs()
        stale = [str(p.relative_to(ROOT)) for p, data in expected.items() if not p.exists() or p.read_bytes() != data]
        self.assertEqual(stale, [], "run scripts/build.py")
        self.assertEqual(builder.dead_files(expected), [])

    def test_archives_are_deterministic_and_match_the_downloads(self):
        public = builder.downloads_dir(ROOT)
        for name, files in self.skills.items():
            packed, manifest = builder.archive_files(name, files)
            self.assertEqual((packed, manifest), builder.archive_files(name, files))
            self.assertEqual(manifest["sha256"], hashlib.sha256(packed).hexdigest())
            self.assertEqual(manifest["skill_version"], builder.VERSION)
            asset = "aawf-skill" if name == "aawf" else name
            self.assertEqual((public / f"{asset}.zip").read_bytes(), packed)
            self.assertEqual(json.loads((public / f"{asset}.manifest.json").read_text()), manifest)
            with zipfile.ZipFile(io.BytesIO(packed)) as archive:
                self.assertTrue(all(entry.create_system == 3 and entry.compress_type == zipfile.ZIP_STORED
                                    for entry in archive.infolist()))
                self.assertEqual(set(archive.namelist()), {f"{name}/{p}" for p in files})
                self.assertIsNone(archive.testzip())

    def test_github_bundle_holds_only_the_skills_and_setup(self):
        packed, _ = builder.github_bundle(self.skills)
        expected = {f"aawf-skills/{p}" for p in ("SKILL_SETUP.md", "LICENSE", "NOTICE")}
        for name, files in self.skills.items():
            expected.update(f"aawf-skills/skills/{name}/{p}" for p in files)
        with zipfile.ZipFile(io.BytesIO(packed)) as archive:
            self.assertEqual(set(archive.namelist()), expected)

    def test_gemini_packages_are_flat_with_working_links(self):
        for name, files in self.skills.items():
            with self.subTest(skill=name):
                adapted = builder.gemini_files(files)
                self.assertEqual([p for p in adapted if p.endswith("SKILL.md")], ["SKILL.md"])
                self.assertFalse(any("/" in p for p in adapted))
                self.assertTrue(all(Path(p).suffix in (".md", ".txt") for p in adapted))
                if name in builder.METHOD_SKILLS:
                    self.assertEqual(json.loads(adapted["workflows-index.txt"]), json.loads(files["workflows/index.json"]))
                    self.assertIn("references-gemini.md", adapted)
                for path, value in adapted.items():
                    if path.endswith(".md"):
                        self.assertNotIn(b"\r", value)
                        for target in local_links(path, value.decode()):
                            self.assertIn(target, adapted, (name, path, target))
                packed, _ = builder.archive_files(name, adapted, assistant="gemini")
                asset = "aawf-gemini" if name == "aawf" else f"{name}-gemini"
                self.assertEqual((builder.downloads_dir(ROOT) / f"{asset}.zip").read_bytes(), packed)

    def test_skills_and_host_notes_ask_for_workflow_format_2(self):
        # The Skills open with one aawf_prepare_task call (v1 delivery); only the
        # ChatGPT and Gemini host notes still ask for workflow format 2.
        sentence = "When you call `aawf_prepare_task`, pass `workflow_format_version: 2`."
        rule = "Ordinary work needs no AAWF tool or report. AAWF.md follows its own rules."
        expected = builder.outputs()
        for asset in ("aawf-chatgpt-instructions.md", "aawf-gemini-instructions.md"):
            with self.subTest(asset=asset):
                text = expected[builder.downloads_dir(ROOT) / asset].decode()
                self.assertEqual(text.count(sentence), 1)
                self.assertEqual(text.count(rule), 1)
                self.assertEqual(text.count("\n## AAWF.md\n"), 1)
                section = text.split("\n## AAWF.md\n", 1)[1].split("\n## ", 1)[0]
                self.assertIn("give only the changed lines", section)
                self.assertNotIn("offer", section)
                self.assertNotIn("file hashes", text)

    def test_source_reading_rejects_corruption_and_keeps_text(self):
        value = "---\nname: source\n---\n\nKeep ≤4 and ≥2; لا تغيّر.\n"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "SKILL.md"
            for newline in ("\n", "\r\n"):
                path.write_bytes(value.replace("\n", newline).encode())
                self.assertEqual(builder.read_source(path), value)
            path.write_bytes(b"a\r\r\nb")
            with self.assertRaisesRegex(ValueError, "Doubled carriage-return"):
                builder.read_source(path)
        with self.assertRaisesRegex(ValueError, "Unknown shared section"):
            builder.sync_sections("<!-- aawf:shared:missing -->\n<!-- /aawf:shared:missing -->")



    def test_workflow_skills_draft_and_list_but_never_switch_anything_on(self):
        # 19 Dec 2026. The user's own assistant drafts and lists workflows through two small
        # Skills. They carry no method, shared section or reference: only their own text.
        skills = builder.skill_files(ROOT)
        self.assertEqual(builder.ACTION_SKILLS, ("aawf-create-workflow", "aawf-workflows"))
        for name in builder.ACTION_SKILLS:
            with self.subTest(skill=name):
                self.assertEqual(set(skills[name]), {"SKILL.md", "agents/openai.yaml", "LICENSE", "NOTICE"})
                skill = skills[name]["SKILL.md"].decode()
                self.assertIn(f"name: {name}\n", skill)
                self.assertNotIn("aawf:shared", skill)
                description = re.findall(r'^description: "(.*)"$', skill, re.M)[0]
                intent = {"aawf-create-workflow": "Draft or revise workflows.",
                          "aawf-workflows": "List workflows or suggestions."}
                self.assertEqual(description, intent[name])
                self.assertNotIn("activate", description.casefold())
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
        for name, files in builder.skill_files(ROOT).items():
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
