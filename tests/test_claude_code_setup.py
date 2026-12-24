"""Exercise the actual Claude Code download without touching a personal install."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


class ClaudeCodeSetup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.project = self.base / "project with spaces"
        self.project.mkdir()
        self.local = self.project / ".claude"
        self.settings = self.local / "settings.local.json"
        self.kit = self.base / "aawf-claude-code"
        archive = Path(__file__).resolve().parents[1] / "downloads/aawf-claude-code.zip"
        with zipfile.ZipFile(archive) as files:
            files.extractall(self.base)

    def setup(self, mode, apply=True, fail=False, keep_personal=False):
        cmd = [sys.executable, "-B", str(self.kit / "setup.py"), "--project",
               str(self.project), "--mode", mode]
        if keep_personal:
            cmd.append("--keep-personal")
        env = dict(os.environ, CLAUDE_CONFIG_DIR=str(self.base / "personal"))
        proc = subprocess.run(cmd + (["--apply"] if apply else []), env=env,
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, int(fail), proc.stderr)

        return proc.stdout

    def test_personal_command_requires_a_choice_but_never_blocks_switching_back(self):
        skill = self.base / "personal/skills/aawf/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("private unchanged")
        self.assertIn("/aawf", self.setup("automatic", apply=False))
        self.setup("automatic", fail=True)
        self.setup("manual", fail=True)
        self.assertFalse(self.local.exists())
        self.setup("automatic", keep_personal=True)
        self.setup("manual")
        self.assertNotIn("agent", json.loads(self.settings.read_bytes()))
        self.assertEqual(skill.read_text(), "private unchanged")

    def test_personal_helper_conflict_blocks_automatic_only(self):
        agent = self.base / "personal/agents/aawf-helper.md"
        agent.parent.mkdir(parents=True)
        agent.write_text("independent")
        self.setup("automatic", fail=True)
        self.assertFalse(self.local.exists())
        self.setup("manual")
        self.assertEqual(agent.read_text(), "independent")

    def test_preview_and_manual_default(self):
        self.setup("automatic", apply=False)
        self.assertFalse(self.local.exists())
        self.setup("manual")
        self.assertFalse(self.settings.exists())
        self.assertFalse((self.local / "agents").exists())
        skills = list(self.local.glob("skills/*/SKILL.md"))
        self.assertEqual(len(skills), 7)
        for path in skills:
            header = path.read_text(encoding="utf8").split("---")[1]
            self.assertEqual(header.count("disable-model-invocation: true"), 1)

    def test_switch_modes_and_keep_other_settings(self):
        self.local.mkdir()
        original = {"permissions": {"deny": ["Read(.env)"]}, "language": "French"}
        self.settings.write_text(json.dumps(original))
        self.setup("manual")
        self.setup("automatic")
        self.setup("automatic")
        self.assertEqual(json.loads(self.settings.read_bytes()), dict(original, agent="aawf-auto"))
        agent = (self.local / "agents/aawf-auto.md").read_text(encoding="utf8")
        self.assertIn("Agent(aawf-helper)", agent)
        self.assertNotIn("hooks:", agent)
        self.setup("manual")
        self.assertEqual(json.loads(self.settings.read_bytes()), original)
        self.assertFalse(list((self.local / "agents").iterdir()))

    def test_manual_preserves_existing_and_edited_agents(self):
        agent = self.local / "agents/aawf-helper.md"
        agent.parent.mkdir(parents=True)
        original = (self.kit / "agents/aawf-helper.md").read_bytes()
        agent.write_bytes(original)
        self.setup("automatic")
        self.setup("manual")
        self.assertEqual(agent.read_bytes(), original)
        self.setup("automatic")
        custom = agent.parent / "aawf-auto.md"
        custom.write_text("custom")
        self.setup("manual", fail=True)
        self.assertEqual(custom.read_text(), "custom")
        self.assertEqual(json.loads(self.settings.read_bytes())["agent"], "aawf-auto")

    def test_conflicts_do_not_write_partial_changes(self):
        self.local.mkdir()
        for old in ('{"agent":"another"}', '{', '[]', '{"a":1,"a":2}'):
            self.settings.write_text(old)
            self.setup("automatic", fail=True)
            self.assertEqual(self.settings.read_text(), old)
            self.assertFalse((self.local / "skills").exists())
        self.settings.write_text('{}')
        conflict = self.local / "agents/aawf-helper.md"
        conflict.parent.mkdir()
        conflict.write_text("mine")
        self.setup("automatic", fail=True)
        self.assertEqual(conflict.read_text(), "mine")
        self.assertFalse((self.local / "skills").exists())

    def test_hardlinked_settings_are_untouched(self):
        self.local.mkdir()
        other = self.base / "settings.json"
        other.write_text("{}")
        os.link(other, self.settings)
        self.setup("automatic", fail=True)
        self.assertEqual(other.read_text(), "{}")
        self.assertFalse((self.local / "skills").exists())
