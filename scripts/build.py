"""Build the AAWF Skills and their downloads from one source; no runtime credentials.

Sources (edit these):
  skills/<name>/SKILL.md            each Skill's own text. Blocks between
                                    <!-- aawf:shared:X --> markers are filled from
                                    shared/sections/X.md; everything else is kept.
                                    A body holds only what every session of its kind
                                    needs: a section with a full and a short form
                                    (aawf-md, aawf-md-short) keeps the rest in a
                                    reference file that the short form points to.
  skills/<name>/agents/openai.yaml  host metadata
  skills/aawf-coding/scripts/aawf.py  optional local source reader (focus.py forwards)
  shared/*.md                       the one copy of the shared reference files
                                    (features.md goes to the main Skill only)
  hosts/*.md                        ChatGPT and Gemini notes
  workflows/index.json, LICENSE, NOTICE

Everything else under skills/ and downloads/ is generated.
`--check` fails when any generated file differs or a dead file is left behind.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import posixpath
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.8.18"
FIELDS = ("coding", "research", "work", "everyday")
METHOD_SKILLS = ("aawf", *(f"aawf-{field}" for field in FIELDS))
# Skills for one AAWF action. They carry no method, shared sections or reference files.
ACTION_SKILLS = ("aawf-create-workflow", "aawf-workflows")
SKILLS = METHOD_SKILLS + ACTION_SKILLS
SHARED = ("aawf-md.md", "aawf-md-template.md", "memory.md", "workflows.md",
          "preparation.md", "connected-tools.md", "reporting.md", "learning.md")
MAIN_ONLY = ("features.md",)  # links to the main Skill's guides
SOURCE_NAMES = ("SKILL.md", "agents/openai.yaml")
# The most a built SKILL.md may weigh, in bytes. A body is paid for in every session
# (measured in round 12: as a cache write), a reference only in the session that opens it,
# so text for a situation most sessions don't meet belongs in references/.
# 19 Dec 2026: the Learning report rule in the shared connected section added 195 bytes.
BODY_CAPS = {"aawf": 6695, "aawf-coding": 2600, "aawf-research": 6945,
             "aawf-work": 7695, "aawf-everyday": 3800,
             "aawf-create-workflow": 3650, "aawf-workflows": 1400}
DOWNLOADS = "website/public/downloads"


def downloads_dir(root: Path) -> Path:
    """The AAWF app keeps downloads in the website; the AAWF-skill repo in downloads/."""
    return root / DOWNLOADS if (root / "website").is_dir() else root / "downloads"
SHARED_BLOCK = re.compile(r"(<!-- aawf:shared:([a-z-]+) -->\n).*?(<!-- /aawf:shared:\2 -->)", re.S)
METHOD_BLOCK = re.compile(r"<!-- aawf:method -->\n(.*?)\n<!-- /aawf:method -->", re.S)
ZIP_TIME = (2026, 12, 7, 0, 0, 0)


def read_source(path: Path) -> str:
    """Normalize supported line endings without hiding doubled-CR corruption."""
    raw = path.read_bytes()
    if b"\r\r\n" in raw:
        raise ValueError(f"Doubled carriage-return newline in {path.name}; save UTF-8 with LF or CRLF.")
    return raw.decode("utf-8").replace("\r\n", "\n")


def sync_sections(text: str, root: Path = ROOT) -> str:
    """Fill every shared block from shared/sections/, keeping the rest of the text."""
    def fill(match: re.Match) -> str:
        source = root / "shared/sections" / f"{match.group(2)}.md"
        if not source.is_file():
            raise ValueError(f"Unknown shared section: {match.group(2)}")
        return match.group(1) + read_source(source).strip() + "\n" + match.group(3)
    return SHARED_BLOCK.sub(fill, text)


def field_guide(field: str, root: Path = ROOT) -> str:
    """The method part of a field Skill, used as the main Skill's guide."""
    text = read_source(root / f"skills/aawf-{field}/SKILL.md")
    match = METHOD_BLOCK.search(text)
    if not match:
        raise ValueError(f"aawf-{field}/SKILL.md has no aawf:method block")
    return f"# {field.title()}\n\n{match.group(1).strip()}\n"


def skill_files(root: Path = ROOT) -> dict[str, dict[str, bytes]]:
    """Every installable file of every Skill, keyed by Skill name and path."""
    common = {f"references/{name}": read_source(root / "shared" / name).encode() for name in SHARED}
    common["LICENSE"] = (root / "LICENSE").read_bytes()
    common["NOTICE"] = (root / "NOTICE").read_bytes()
    common["workflows/index.json"] = read_source(root / "workflows/index.json").encode()
    skills = {}
    for name in SKILLS:
        files = dict(common) if name in METHOD_SKILLS else {key: common[key] for key in ("LICENSE", "NOTICE")}
        files["SKILL.md"] = sync_sections(read_source(root / f"skills/{name}/SKILL.md"), root).encode()
        if len(files["SKILL.md"]) > BODY_CAPS[name]:
            raise ValueError(f"{name}/SKILL.md is {len(files['SKILL.md'])} bytes, over its cap of "
                             f"{BODY_CAPS[name]}: move rare-case text to a reference file")
        files["agents/openai.yaml"] = read_source(root / f"skills/{name}/agents/openai.yaml").encode()
        if name in {"aawf", "aawf-work", "aawf-research", "aawf-coding"}:
            scripts = ["scripts/aawf.py", "scripts/setup_project.py", "scripts/reader.txt",
                       "scripts/evidence.txt", "scripts/Description.txt",
                       "scripts/discover.py", "scripts/discovery.txt", "scripts/explore.py",
                       "scripts/regions.py", "scripts/partners.py", "scripts/navigation.txt",
                       "scripts/variants.py", "scripts/check_change.py",
                       "scripts/surroundings.py", "scripts/follow.txt", "scripts/preview.py",
                       "scripts/brief.py", "scripts/brief.txt", "scripts/guide.txt",
                       "scripts/crosscheck.py", "scripts/orientation.py", "scripts/links.py",
                       "scripts/parallel_cases.py", "scripts/survey.py", "scripts/review.txt"]
            if name == "aawf-coding":
                scripts.append("scripts/focus.py")
            for script in scripts:
                files[script] = read_source(root / "skills/aawf-coding" / script).encode()
        if name == "aawf":
            files.update({f"references/{extra}": read_source(root / "shared" / extra).encode()
                          for extra in MAIN_ONLY})
            files.update({f"guides/{field}.md": field_guide(field, root).encode() for field in FIELDS})
        skills[name] = files
    return skills


def archive_files(name: str, files: dict[str, bytes], **extra) -> tuple[bytes, dict]:
    buffer = io.BytesIO()
    # zlib and zlib-ng emit different streams. These small downloads must have
    # identical SHA-256 hashes on Windows, macOS and Linux.
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        for path, data in sorted(files.items()):
            entry = zipfile.ZipInfo(f"{name}/{path}", date_time=ZIP_TIME)
            entry.create_system = 3
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, data)
    content = buffer.getvalue()
    return content, {"schema_version": 2, "skill_version": VERSION, "name": name, **extra,
                     "sha256": hashlib.sha256(content).hexdigest(),
                     "files": {path: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
                               for path, data in sorted(files.items())}}


def gemini_files(files: dict[str, bytes], root: Path = ROOT) -> dict[str, bytes]:
    """Gemini's uploader takes one flat folder of TXT/MD files.

    Paths become unique flat names (references/memory.md -> references-memory.md),
    and links are rewritten to match. Agent metadata is for other hosts.
    """
    result = {path: value for path, value in files.items() if not path.startswith(("agents/", "scripts/"))}
    result["SKILL.md"] = re.sub(rb"<!-- aawf:local -->\n.*?<!-- /aawf:local -->\n\n", b"", result["SKILL.md"], flags=re.S)
    result["LICENSE.txt"] = result.pop("LICENSE")
    result["NOTICE.txt"] = result.pop("NOTICE")
    if "workflows/index.json" in result:
        result["workflows/index.txt"] = result.pop("workflows/index.json")
    result["references/gemini.md"] = read_source(root / "hosts/gemini.md").encode()
    result["SKILL.md"] = result["SKILL.md"].rstrip() + b"\n\nNotes for this host: [Gemini](references/gemini.md).\n"
    names = {path: path.replace("/", "-") for path in result}
    if len(set(names.values())) != len(names):
        raise ValueError("Gemini upload filenames collide")

    adapted = {}
    for path, value in result.items():
        if path.endswith(".md"):
            def upload_link(match: re.Match) -> bytes:
                target = match.group(1).decode()
                base, separator, anchor = target.partition("#")
                resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), base))
                if not base or "://" in base or resolved not in names:
                    return match.group(0)
                return b"](" + (names[resolved] + separator + anchor).encode() + b")"
            value = re.sub(rb"\]\(([^)]+)\)", upload_link, value)
            value = value.replace(b"workflows/index.json", b"workflows-index.txt")
            for source in sorted(names, key=len, reverse=True):
                value = value.replace(f"`{source}`".encode(), f"`{names[source]}`".encode())
        adapted[names[path]] = value
    return adapted


def github_bundle(skills: dict[str, dict[str, bytes]], root: Path = ROOT) -> tuple[bytes, dict]:
    """The files that make up the AAWF-skill repository, minus its README."""
    files = {"SKILL_SETUP.md": (root / "SKILL_SETUP.md").read_bytes(),
             "LICENSE": (root / "LICENSE").read_bytes(), "NOTICE": (root / "NOTICE").read_bytes()}
    for name, content in skills.items():
        files.update({f"skills/{name}/{path}": value for path, value in content.items()})
    return archive_files("aawf-skills", files)


def json_bytes(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def outputs(root: Path = ROOT) -> dict[Path, bytes]:
    """Every generated file and its exact bytes."""
    skills = skill_files(root)
    out: dict[Path, bytes] = {}
    downloads = downloads_dir(root)
    app = (root / "website").is_dir()
    for name, files in skills.items():
        for path, data in files.items():
            out[root / "skills" / name / path] = data
        asset = "aawf-skill" if name == "aawf" else name
        packed, manifest = archive_files(name, files)
        out[downloads / f"{asset}.zip"] = packed
        out[downloads / f"{asset}.manifest.json"] = json_bytes(manifest)
        adapted = gemini_files(files, root)
        packed, manifest = archive_files(name, adapted, assistant="gemini")
        gemini_asset = "aawf-gemini" if name == "aawf" else f"{name}-gemini"
        out[downloads / f"{gemini_asset}.zip"] = packed
        out[downloads / f"{gemini_asset}.manifest.json"] = json_bytes(manifest)
        if name == "aawf" and app:
            out[root / "website/skill-template.json"] = json_bytes(
                {f"aawf/{path}": data.decode() for path, data in sorted(files.items())})
            out[root / "website/gemini-skill-template.json"] = json_bytes(
                {f"aawf/{path}": data.decode() for path, data in sorted(adapted.items())})
            if (root / "src/aawf_gateway").is_dir():
                out[root / "src/aawf_gateway/AAWF_SKILL.md"] = files["SKILL.md"]
    if app or (root / "integrations/claude-code").is_dir():
        kit = root / "integrations/claude-code"
        files = {path: (kit / path).read_bytes() for path in
                 ("setup.py", "agents/aawf-auto.md", "agents/aawf-helper.md")}
        for name, content in skills.items():
            for path, data in content.items():
                if path == "SKILL.md" and b"disable-model-invocation: true" not in data.split(b"---")[1]:
                    data = data.replace(b"---\n", b"---\ndisable-model-invocation: true\n", 1)
                files[f"skills/{name}/{path}"] = data
        for path in ("LICENSE", "NOTICE"):
            files[path] = (root / path).read_bytes()
        packed, manifest = archive_files("aawf-claude-code", files)
        out[downloads / "aawf-claude-code.zip"] = packed
        out[downloads / "aawf-claude-code.manifest.json"] = json_bytes(manifest)
    if app:
        packed, manifest = github_bundle(skills, root)
        out[downloads / "aawf-github-ready.zip"] = packed
        out[downloads / "aawf-github-ready.manifest.json"] = json_bytes(manifest)
    chatgpt = read_source(root / "hosts/chatgpt.md")
    out[downloads / "aawf-chatgpt-instructions.md"] = chatgpt.encode()
    how_to = chatgpt[chatgpt.index("## How to work"):]
    gemini_instructions = read_source(root / "hosts/gemini.md").rstrip() + "\n\n" + how_to
    out[downloads / "aawf-gemini-instructions.md"] = gemini_instructions.encode()
    if app:
        out[root / "website/host-instructions.json"] = json_bytes({"chatgpt": chatgpt, "gemini": gemini_instructions})
        out[downloads / "AAWF-SKILL-SETUP.md"] = (root / "SKILL_SETUP.md").read_bytes()
        out[downloads / "AAWF-map-template.md"] = skills["aawf"]["references/aawf-md-template.md"]
    return out


def dead_files(expected: dict[Path, bytes], root: Path = ROOT) -> list[Path]:
    """Files left in a generated place that the build no longer makes."""
    found = []
    for name in SKILLS:
        folder = root / "skills" / name
        found += [path for path in folder.rglob("*") if path.is_file()
                  and path.relative_to(folder).as_posix() not in SOURCE_NAMES]
    for skill_dir in (root / "skills").iterdir():
        if skill_dir.is_dir() and skill_dir.name not in SKILLS:
            found += [path for path in skill_dir.rglob("*") if path.is_file()]
    downloads = downloads_dir(root)
    if downloads.is_dir():
        found += [path for path in downloads.iterdir() if path.is_file() and path.name.startswith(("aawf", "AAWF"))]
    gateway = root / "src/aawf_gateway"
    for folder in ("references", "modules", "scripts", "workflows"):
        found += [path for path in (gateway / folder).rglob("*") if path.is_file() and "__pycache__" not in path.parts]
    return sorted(path for path in found if path not in expected)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if anything generated is out of date")
    args = parser.parse_args()
    expected = outputs()
    for path in sorted(expected):
        if not path.resolve().is_relative_to(ROOT.resolve()):
            raise SystemExit("Generated path leaves the workspace")
    stale = [path for path, data in expected.items() if not path.exists() or path.read_bytes() != data]
    dead = dead_files(expected)
    synced = [ROOT / "skills" / name / "SKILL.md" for name in SKILLS]
    if args.check:
        problems = [f"Out of date: {p.relative_to(ROOT)}" for p in stale]
        problems += [f"Dead file: {p.relative_to(ROOT)}" for p in dead]
        if problems:
            raise SystemExit("\n".join(problems))
        print("Skills and downloads are up to date")
        return
    for path in stale:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(expected[path])
    for path in dead:
        path.unlink()
    for folder in sorted({p.parent for p in dead}, key=lambda p: len(p.parts), reverse=True):
        while folder != ROOT and folder.exists() and not any(folder.iterdir()):
            folder.rmdir()
            folder = folder.parent
    print(f"Built {len(SKILLS)} Skills: {len(stale)} files written, {len(dead)} dead files removed"
          + (" (SKILL.md shared blocks synced)" if any(p in stale for p in synced) else ""))


if __name__ == "__main__":
    main()
