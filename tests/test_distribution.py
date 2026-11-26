import hashlib
import json
from pathlib import Path
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]
DOWNLOADS = ROOT / "downloads"
SKILLS = ("aawf", "aawf-coding", "aawf-research", "aawf-work", "aawf-everyday", "aawf-lite")


class DistributionTests(unittest.TestCase):
    def test_installable_archives_match_manifests_and_folders(self):
        assets = {"aawf-github-ready"}
        for name in SKILLS:
            assets.add("aawf-skill" if name == "aawf" else name)
            assets.add(name + "-gemini")
        self.assertEqual({p.stem for p in DOWNLOADS.glob("*.zip")}, assets)
        for asset in sorted(assets):
            with self.subTest(asset=asset):
                path = DOWNLOADS / (asset + ".zip")
                manifest = json.loads((DOWNLOADS / (asset + ".manifest.json")).read_text())
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), manifest["sha256"])
                with zipfile.ZipFile(path) as archive:
                    self.assertIsNone(archive.testzip())
                    members = archive.namelist()
                    self.assertEqual(len(members), len(set(members)))
                    entrypoints = [p for p in members if p.endswith("/SKILL.md")]
                    self.assertEqual(len(entrypoints), 5 if asset == "aawf-github-ready" else 1)
                    self.assertEqual({p.split("/", 1)[1] for p in members}, set(manifest["files"]))
                    for member in members:
                        folder, relative = member.split("/", 1)
                        content = archive.read(member)
                        self.assertEqual(hashlib.sha256(content).hexdigest(), manifest["files"][relative]["sha256"])
                        if asset.endswith("-gemini"):
                            continue
                        if asset == "aawf-github-ready":
                            if relative != "README.md":
                                self.assertEqual((ROOT / relative).read_bytes(), content)
                        else:
                            self.assertEqual((ROOT / "skills" / folder / relative).read_bytes(), content)
                            if asset == "aawf-skill":
                                self.assertEqual((ROOT / relative).read_bytes(), content)
