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

    def test_every_skill_keeps_an_empty_routing_section_for_the_owner(self):
        for name in build.SKILLS:
            text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("## Routing\n\n<!-- Written by Vihaan, left empty on purpose:", text)


if __name__ == "__main__":
    unittest.main()
