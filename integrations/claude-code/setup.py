"""Set up the downloaded AAWF kit in one Claude Code project. Preview by default."""
import argparse
import json
import os
from pathlib import Path
import tempfile


KIT = Path(__file__).resolve().parent
AGENT = "aawf-auto"
SKILLS = {"aawf", "aawf-coding", "aawf-research", "aawf-work", "aawf-everyday",
          "aawf-create-workflow", "aawf-workflows"}


def check_path(base, path):
    current = base
    for part in path.relative_to(base).parts:
        current /= part
        if current.is_symlink() or (os.name == "nt" and current.exists()
                                    and current.lstat().st_file_attributes & 1024):
            raise ValueError(f"Linked path. Review it first: {current}")
        if current != path and current.exists() and not current.is_dir():
            raise ValueError(f"Expected a folder: {current}")
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError(f"Expected a single regular file: {path}")


def unique_keys(items):
    if len(dict(items)) != len(items):
        raise ValueError("Duplicate keys in Claude settings. Review them first.")
    return dict(items)


def configure(project, mode, apply, keep_personal=False):
    root = project.resolve(strict=True)
    if not root.is_dir() or root in (Path.home().resolve(), Path(root.anchor)):
        raise ValueError("Choose a specific project folder.")
    folder = root / ".claude"
    settings = folder / "settings.local.json"
    check_path(root, settings)
    before = settings.read_bytes() if settings.exists() else None
    config = json.loads(before, object_pairs_hook=unique_keys) if before is not None else {}
    if not isinstance(config, dict):
        raise ValueError("Expected a settings object.")
    automatic = mode == "automatic"
    if automatic and "agent" in config and config["agent"] != AGENT:
        raise ValueError("This project already has a different default assistant.")
    if not (KIT / "skills").is_dir() or {p.name for p in (KIT / "skills").iterdir()} != SKILLS:
        raise ValueError("Use the complete extracted Claude Code download.")
    # A personal Skill can take precedence over a same-name project command.
    # Check only known names. Never open or change personal files.
    personal = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    overlap = [name for name in sorted(SKILLS)
               if (personal / "skills" / name / "SKILL.md").is_file()
               or (personal / "commands" / (name + ".md")).is_file()]
    if overlap:
        print("Personal commands may take priority and keep their own activation rules: "
              + ", ".join("/" + name for name in overlap))
        print("Setup never changes personal files. Only use --keep-personal if you accept that behavior.")
        if apply and not keep_personal and (automatic or config.get("agent") != AGENT):
            raise ValueError("Choose whether to keep the existing personal commands first.")
    if automatic and any((personal / "agents" / (name + ".md")).is_file()
                         for name in (AGENT, "aawf-helper")):
        raise ValueError("A personal assistant uses an AAWF profile name. Review it before switching.")
    sources = []
    for name in sorted(SKILLS):
        skill = KIT / "skills" / name
        if not (skill / "SKILL.md").is_file():
            raise ValueError(f"Missing Skill: {name}")
        sources.extend(sorted(p for p in skill.rglob("*") if p.is_file()))
    agents = ("aawf-auto.md", "aawf-helper.md")
    receipt = folder / "agents" / ".aawf-installed.json"
    check_path(root, receipt)
    owned = json.loads(receipt.read_bytes()) if receipt.exists() else []
    if not isinstance(owned, list) or any(name not in agents for name in owned):
        raise ValueError("Review the existing AAWF installation record.")
    remove = []
    if automatic:
        sources.extend(KIT / "agents" / name for name in agents)
    elif receipt.exists():
        for name in sorted(set(owned)):
            path = folder / "agents" / name
            check_path(root, path)
            if path.exists():
                if path.read_bytes() != (KIT / "agents" / name).read_bytes():
                    raise ValueError(f"Agent was edited. Review it first: {path}")
                remove.append((path, path.read_bytes()))
        remove.append((receipt, receipt.read_bytes()))
    changes = []
    for source in sources:
        check_path(KIT, source)
        target = folder / source.relative_to(KIT)
        check_path(root, target)
        data = source.read_bytes()
        if target.exists():
            if target.read_bytes() != data:
                raise ValueError(f"Different file already exists. Review it first: {target}")
        else:
            changes.append((target, data))
    if automatic and not receipt.exists():
        created = [p.name for p, _ in changes if p.parent == receipt.parent]
        if created:
            changes.append((receipt, json.dumps(created).encode()))
    change_agent = automatic != (config.get("agent") == AGENT)
    if change_agent:
        if automatic:
            config["agent"] = AGENT
        else:
            del config["agent"]
    print(f"{mode.title()} in {root}. Add {len(changes)} files under {folder}.")
    for path, _ in remove:
        print(f"Remove unchanged setup file: {path}")
    if change_agent:
        print(("Set" if automatic else "Remove") + f" the AAWF default in {settings}.")
    if not apply:
        print("Preview only. Run again with --apply to confirm.")
        return
    for path, data in changes:
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as out:
            out.write(data)
    if change_agent:
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
            tmp.write((json.dumps(config, ensure_ascii=False, indent=2) + "\n").encode())
        try:
            check_path(root, settings)
            if (settings.read_bytes() if settings.exists() else None) != before:
                raise ValueError("Claude settings changed. Preview again.")
            os.replace(tmp.name, settings)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    for path, previous in remove:
        check_path(root, path)
        if path.read_bytes() != previous:
            raise ValueError(f"File changed during setup. Review it first: {path}")
        path.unlink()
    print("Start a new Claude Code chat in this project.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--mode", choices=("manual", "automatic"), required=True)
    parser.add_argument("--keep-personal", action="store_true",
                        help="Allow existing personal commands to keep their own behavior.")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        configure(args.project, args.mode, args.apply, args.keep_personal)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Setup stopped. {error}\n")
