"""Offline whole-chunk filtering. Run before giving file contents to a model."""
from __future__ import annotations
import argparse
import importlib.util
import json
from pathlib import Path

# Resolve the packaged sibling explicitly, including in isolated Python mode.
_spec = importlib.util.spec_from_file_location("aawf_context_tools", Path(__file__).with_name("_context_tools.py"))
assert _spec and _spec.loader
_tools = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_tools)
reduce_optional_context = _tools.reduce_optional_context

MAX_INPUT_BYTES = 4 * 1024 * 1024


def prepare(path: Path, *, selection: bool = False, audit: bool = False) -> dict:
    with path.open("rb") as source:
        raw = source.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError("Input exceeds 4 MiB")
    value = json.loads(raw.decode("utf-8"))
    if type(value) is not dict or set(value) - {"main_prompt", "chunks", "exclude_ids"} or not {"main_prompt", "chunks"}.issubset(value):
        raise ValueError("Expected main_prompt, chunks and optional exclude_ids")
    if "exclude_ids" in value and type(value["exclude_ids"]) is not list:
        raise ValueError("exclude_ids must be a list")
    result = reduce_optional_context(value["main_prompt"], value["chunks"], exclude_ids=value.get("exclude_ids"))
    if audit:
        return result
    return {"status": result["status"], "delivery": "selection" if selection else "input",
        **({"retained_ids": [chunk["id"] for chunk in result["chunks"]]} if selection else
           {"main_prompt": result["main_prompt"], "chunks": result["chunks"]}),
        "removed_aliases": [{"chunk_id": item["chunk_id"], "alias_of": item["alias_of"]} for item in result["removed_aliases"]],
        "removed_exclusions": [{"chunk_id": item["chunk_id"], "text_sha256": item["text_sha256"]} for item in result.get("removed_exclusions", [])],
        "retained_exclusion_ids": result.get("retained_exclusion_ids", []),
        "usage": {"provider_tokens": None, "net_token_savings": None}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Local JSON file; no network or persistence")
    delivery = parser.add_mutually_exclusive_group()
    delivery.add_argument("--selection", action="store_true", help="IDs only when the caller retains the originals")
    delivery.add_argument("--audit", action="store_true", help="Full decisions and metadata for local review")
    args = parser.parse_args()
    try:
        result = prepare(args.input, selection=args.selection, audit=args.audit)
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        parser.exit(2, "Invalid or unreadable context file; no output generated.\n")
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
