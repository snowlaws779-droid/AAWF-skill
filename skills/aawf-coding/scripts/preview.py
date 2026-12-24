"""Build review-only line replacements against an approved public snapshot.

Only the host supplies the request, mode, snapshot digest, packet digest and
optional permission to check exact quotes. Only the edits array comes from
the assistant. No shell, writes, project imports or project tests. The output
is untrusted data, never an edit grant.
"""
import sys

if __name__ == "__main__" and not (sys.flags.isolated and sys.flags.no_site):
    sys.exit("Run the trusted installation with python -I -S.")

import ast
import codecs
import hashlib
import json
import re
import runpy
import warnings
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
impact = runpy.run_path(str(HERE / "check_change.py"))
public = impact["public"]
DIGEST = re.compile(r"[0-9a-f]{64}")
MAX_INPUT = 64 * 1024
MAX_CHANGED = 32 * 1024
MAX_EDITS = 12
MAX_FILES = 4
BAD = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069\ufeff]")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def locate(raw, old):
    """Locate a single exact whole-line block. No fuzzy or first-match edits."""
    if not isinstance(old, str) or not old.strip() or BAD.search(old) or len(old.encode()) > MAX_CHANGED:
        raise ValueError
    _, sep, terminated = endings(raw)
    original = raw.decode("utf-8-sig").replace(sep, "\n")
    if terminated:
        original = original[:-1]
    # Frame both ends to distinguish the final newline from a blank line.
    # Advance one character to detect even overlapping occurrences.
    text = "\n" + original + "\n"
    block = "\n" + old + "\n"
    offset = text.find(block)
    if offset < 0 or text.find(block, offset+1) >= 0:
        raise ValueError
    first = 1 + text.count("\n", 0, offset)
    return first, first + old.count("\n")


def validate(edits, spans, *, originals=None, quoted=None):
    """Coordinates require visible lines. The optional second form requires
    the full original block, independently matched in the authorized export.
    """
    if not isinstance(edits, list) or not 1 <= len(edits) <= MAX_EDITS:
        raise ValueError
    visible = defaultdict(set)
    for name, first, rows in spans:
        visible[name].update(range(first, first+len(rows)))
    changes = defaultdict(list)
    for edit in edits:
        if not isinstance(edit, list) or len(edit) not in (3, 4):
            raise ValueError
        name, new = edit[0], edit[-1]
        if not isinstance(name, str) or (new is not None and (not isinstance(new, str) or BAD.search(new))):
            raise ValueError
        if len(edit) == 3:
            if originals is None or quoted is None or name not in originals:
                raise ValueError
            first, last = locate(originals[name], edit[1])
            quoted.add((name, first, last))
        else:
            first, last = edit[1:3]
            if (name not in visible or type(first) is not int or type(last) is not int
                    or first < 1 or first > last or last-first+1 > len(visible[name])
                    or any(i not in visible[name] for i in range(first, last+1))):
                raise ValueError
        changes[name].append((first, last, new))
    if len(changes) > MAX_FILES:
        raise ValueError
    return changes


def endings(raw):
    initial = codecs.BOM_UTF8 if raw.startswith(codecs.BOM_UTF8) else b""
    text = raw[len(initial):].decode("utf-8")
    styles = set(re.findall(r"\r\n?|\n", text))
    if len(styles) > 1:
        raise ValueError
    sep = next(iter(styles), "\n")
    return initial, sep, text.endswith(sep)


def sources_of(capture):
    return {name: (sha(raw), impact["normalize"](raw.decode("utf-8-sig")).split("\n"))
            for name, raw in capture.items()}


def edition(path):
    """Group matching localized paths without following references."""
    p = PurePosixPath(path)
    def locale(text):
        return (re.fullmatch(r"[a-z]{2}(?:[-_][A-Za-z]{2})?", text)
                and text[:2] in impact["explore"]["LOCALES"])
    stem, split, suffix = p.stem.rpartition(".")
    base = stem if split and locale(suffix) else p.stem
    return tuple(part for part in p.parts[:-1] if not locale(part)) + (base+p.suffix,)


ANCHOR = re.compile(r"\{#([A-Za-z][\w:.-]{1,90})\}|\bid=[\"']([A-Za-z][\w:.-]{1,90})[\"']", re.I)
LINK = re.compile(r"(?:\]\(\s*<?|\bhref=[\"'])([^()<>\s\"'#]{0,320})#([\w:.-]{2,91})", re.I)


def document_links(sources, changes, edited):
    """Match explicit anchors as text. Never load or resolve a link target."""
    if not edited:
        return []
    owners, titles = defaultdict(set), {}
    weights = defaultdict(int)
    candidates = []
    for p, (_, lines) in sources.items():
        if not p.lower().endswith(impact["PROSE"]):
            continue
        family = edition(p)
        titles[p] = family
        first_heading = True
        active = None
        for i, row in enumerate(lines, 1):
            if not 3 <= len(row) <= 1600:
                continue
            if "{#" in row or "id=" in row.lower():
                for a, b in ANCHOR.findall(row):
                    owners[a or b].add(family)
                    if p in changes:
                        active = a or b
                        if first_heading:
                            weights[active] = 1
                            first_heading = False
                        if any(start-1 <= i <= end+2 for start, end, _ in changes[p]):
                            weights[active] = 3
            if active and any(start <= i <= end for start, end, _ in changes[p]):
                weights[active] = max(weights[active], 2)
            if p not in changes and family not in edited and "#" in row:
                for dest, fragment in LINK.findall(row):
                    if len(candidates) < 12000:
                        candidates.append((p, i, dest, fragment))
    linked = {}
    for p, i, dest, fragment in candidates:
        found = owners.get(fragment, set()) & edited
        if not found:
            continue
        if not dest:
            if len(owners[fragment]) != 1:
                continue
        else:
            leaf = PurePosixPath(dest).name
            # Some publication systems use the chapter anchor as a slug.
            # This remains a search lead, never a resolved citation.
            if not any(leaf == family[-1] or (
                    leaf.endswith(".html") and (leaf[:-5] == PurePosixPath(family[-1]).stem
                    or family in owners.get(leaf[:-5], ()))) for family in found):
                continue
        terms = set(impact["explore"]["words"](titles[p][-1]))
        overlap = any(terms.intersection(impact["explore"]["words"](name[-1])) - {
            PurePosixPath(name[-1]).suffix.lstrip(".").lower()} for name in found)
        score = 5 + weights[fragment] + int(overlap)
        linked[p] = min(linked.get(p, (0, i)), (-score, i))
    families = {titles[p] for p in linked}
    result = [(strength, p, i, "document-link") for p, (strength, i) in linked.items()]
    for p, family in titles.items():
        if p not in linked and p not in changes and family in families:
            result.append((-4, p, 1, "linked-edition"))
    return result


def caller_tests(sources, changes, pattern):
    """A test can exercise the caller and never name its implementation."""
    if pattern is None:
        return set()
    callers = set()
    for path, (_, lines) in sources.items():
        if path in changes or impact["explore"]["role"](path) != "code":
            continue
        module = PurePosixPath(path).stem
        if len(module) < 3 or module in ("main", "index", "base", "core", "lib", "utils"):
            continue
        for s in lines:
            if (len(s) <= 1200 and "(" in s and not s.lstrip().startswith(("#","//","*"))
                    and any(s[m.end():].lstrip().startswith("(") for m in pattern.finditer(s))):
                callers.add(module)
                break
        if len(callers) > 12:
            return set()
    return callers


OPTION_NOTE = re.compile(r"^\s*(?:[-*+]\s+)?\x60([a-zA-Z_]\w{2,68})\x60(?:\s*[:,-]|\s+)")


def option_links(sources, changes, definitions):
    """A public wrapper can forward a group of options to a private helper.
    Report review candidates only. Keep distinct option sets per definition.
    """
    groups = []
    for path, edits in changes.items():
        if not path.endswith(".py"):
            continue
        functions = definitions.get(path, ())
        for start, end, _ in edits:
            enclosing = [f for f in functions if f.lineno <= start <= end <= f.end_lineno]
            if not enclosing:
                continue
            fn = min(enclosing, key=lambda f: f.end_lineno - f.lineno)
            named = {p.arg for p in fn.args.args + fn.args.kwonlyargs
                     if len(p.arg) >= 4 and p.arg not in {"self", "args", "kwargs", "data", "text", "name"}}
            if len(named) < 2 or len(named) > 48:
                continue
            focus = {a.id for a in ast.walk(fn) if isinstance(a, ast.Name)
                     and start-5 <= a.lineno <= end+1 and a.id in named}
            for guard in ast.walk(fn):
                if isinstance(guard, (ast.If, ast.While)) and guard.lineno <= start <= guard.end_lineno:
                    focus.update(a.id for a in ast.walk(guard.test)
                                 if isinstance(a, ast.Name) and a.id in named)
            if focus:
                groups.append((named, focus))
    if not groups:
        return
    fields = set().union(*(focus for _, focus in groups))
    left = 1200000
    for path, (_, rows) in sources.items():
        if path in changes:
            continue
        if path.lower().endswith(impact["PROSE"]):
            for i, row in enumerate(rows, 1):
                if len(row) > 840:
                    continue
                item = OPTION_NOTE.match(row)
                if item and item[1] in fields and ("_" in item[1] or len(item[1]) >= 8):
                    yield -6, path, i, "option-guide"
                    break
            continue
        if not path.endswith(".py") or impact["explore"]["role"](path) != "test":
            continue
        size = len(rows) + sum(map(len, rows))
        if size > left:
            continue
        left -= size
        tree = impact["parse"]("\n".join(rows))
        if not tree:
            continue
        best = 0, 0
        for call in ast.walk(tree):
            if not isinstance(call, ast.Call) or len(call.keywords) < 2:
                continue
            if isinstance(call.func, ast.Name) and call.func.id in ("dict", "set", "tuple", "list"):
                continue
            keys = {k.arg for k in call.keywords if k.arg}
            for names, focus in groups:
                if len(names & keys) < 2 or not focus.intersection(keys):
                    continue
                score = 5 + min(3, len(keys & names)) + min(3, len(keys & focus))
                if impact["ASSERT"].search(rows[call.lineno-1]):
                    score += 2
                if all(isinstance(k.value, ast.Constant) for k in call.keywords if k.arg in focus):
                    score += 1
                if score > best[0]:
                    best = score, call.lineno
        if best[0]:
            yield -best[0], path, best[1], "option-test"


def companions(sources, changes, spans):
    """Look separately for other editions and tests of changed behavior.

    Only paths in the selected inventory are candidates. Never imply that
    every affected consumer or translation has been identified.
    """
    parser = impact["explore"]
    visible = {(p, n) for p, first, rows in spans for n in range(first, first+len(rows))}
    editions, names, modules = set(), set(), set()
    definitions = {}
    for path, edits in changes.items():
        if path.lower().endswith(impact["PROSE"]):
            editions.add(edition(path))
            continue
        base = PurePosixPath(path).stem
        if len(base) >= 3 and base not in ("main", "index", "api", "utils", "lib", "core", "base"):
            modules.add(base)
        lines = sources[path][1]
        if path.endswith(".py"):
            tree = impact["parse"]("\n".join(lines))
            if tree is not None:
                definitions[path] = [f for f in ast.walk(tree) if isinstance(f, impact["FN"])]
                for first, _, _ in edits:
                    candidates = [f for f in definitions[path] if f.lineno <= first <= f.end_lineno]
                    if candidates:
                        owner = min(candidates, key=lambda f: f.end_lineno-f.lineno)
                        if len(owner.name) >= 4 and owner.name not in ("main", "init", "__init__"):
                            names.add(owner.name)
                continue
        for first, _, _ in edits:
            for line in reversed(lines[max(first-81, 0):first]):
                name = parser["method_name"](line)
                decl = parser["DECL"].match(line)
                if not name and decl:
                    name = decl[1]
                if name and len(name) >= 4 and name not in ("main", "init", "__init__", "constructor"):
                    names.add(name)
                    break
    rows = document_links(sources, changes, editions)
    rows.extend(option_links(sources, changes, definitions))
    omitted = {"test_files": 0, "documents": 0, "other_source_files": 0}
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(names))) + r")(?!\w)") if names else None
    callers = caller_tests(sources, changes, pattern)
    for p, (_, lines) in sources.items():
        if p in changes:
            continue
        if p.lower().endswith(impact["PROSE"]):
            omitted["documents"] += 1
            if editions and edition(p) in editions:
                rows.append((-10, p, 1, "parallel-edition"))
            continue
        if parser["role"](p) != "test":
            omitted["other_source_files"] += 1
            continue
        omitted["test_files"] += 1
        if not names and not modules:
            continue
        related = any(re.search(r"(?:^|[/_.-])"+re.escape(name)+r"([/_.-]|$)",p) for name in modules)
        best = (1, 1) if related else (0, 1)
        if pattern:
            for i, line in enumerate(lines, 1):
                if len(line) > 1200 or not pattern.search(line):
                    continue
                strength = 3 + 2*related + 3*bool(impact["ASSERT"].search(line)) + int("(" in line)
                if strength > best[0]:
                    best = strength, i
        if best[0]:
            rows.append((-best[0], p, best[1], "companion-test"))
        elif callers:
            base = PurePosixPath(p).stem
            if any(base in ("test_"+name, name+"_test", name+".test", name+".spec")
                   for name in callers):
                rows.append((-3, p, 1, "caller-test"))
    # One spot per file leaves room for independent review targets.
    unique = {}
    for row in sorted(rows):
        unique.setdefault(row[1], row)
    rows = list(unique.values())
    selected = []
    for _, path, n, reason in rows[:10]:
        selected.append({"path": path, "line": n, "reason": reason, "in_packet": (path, n) in visible})
    return {"outside_changes": omitted, "related_review": selected, "related_omitted": len(rows)-len(selected)}


DEST = re.compile(r"\]\([^\n)]{1,512}\)|https?://[^\s)]+|<[^>\n]{1,300}>", re.I)


def phrases(lines, excluded, limits):
    """Consecutive content words. Retain link labels and physical positions.

    A phrase can straddle a single line wrap, never a section break, a
    skipped line or another document. Treat every link as inert text.
    """
    words = impact["explore"]["words"]
    tail = ()
    for n, line in enumerate(lines, 1):
        if limits["left"] <= 0:
            limits["limited"] = True
            return
        limits["left"] -= len(line)+1
        if n in excluded or not line.strip() or len(line) > 1600:
            if len(line) > 1600:
                limits["limited"] = True
            tail = ()
            continue
        parts = words(DEST.sub(" ", line))
        start = line.lstrip()
        if start.startswith(("#", "-", "*", ">", "|", "\x60\x60\x60")):
            tail = ()
        tokens = tail + parts
        for i in range(len(tokens) - 3):
            yield tokens[i:i+4], n - (i < len(tail)), n
        tail = () if start.startswith(("#", "|", "\x60\x60\x60")) else parts[-3:]


def repeated_text(sources, changes, spans):
    """Second pass over approved prose, independent of the model's answer.

    A matching phrase may be a valid exception, a historical note or a
    second copy to update. Never turn a match into a proposed edit.
    """
    keys = set()
    excluded = defaultdict(set)
    limits = {"left": 4_000_000, "limited": False}
    for path, edits in changes.items():
        if not path.lower().endswith(impact["PROSE"]):
            continue
        for a, b, replacement in edits:
            excluded[path].update(range(a, b+1))
            old = sources[path][1][a-1:b]
            unchanged = set((replacement or "").split("\n"))
            omit = {i for i, s in enumerate(old, 1) if s in unchanged}
            for group, _, _ in phrases(old, omit, limits):
                if len(set(group)) >= 3 and sum(map(len, group)) >= 15 and any(t.isalpha() for t in group):
                    keys.add(group)
    if not excluded:
        return {}
    candidates = []
    counts = Counter()
    if keys:
        for path, (_, rows) in sources.items():
            if not path.lower().endswith(impact["PROSE"]):
                continue
            if len(path) > 200 or limits["left"] <= 0:
                limits["limited"] = True
                continue
            for key, first, last in phrases(rows, excluded.get(path, ()), limits):
                if key not in keys:
                    continue
                counts[key] += 1
                if counts[key] <= 32 and len(candidates) < 8192:
                    candidates.append((path, first, last, key))
                else:
                    limits["limited"] = True
    # Coalesce overlapping windows, keeping distant copies in one file.
    # Suppress site-wide boilerplate. Rank distinct, uncommon phrases first.
    groups = []
    for path, first, last, key in candidates:
        if counts[key] > 32:
            continue
        if groups and path == groups[-1][0] and first <= groups[-1][2]:
            groups[-1][2] = max(groups[-1][2], last)
            groups[-1][3].add(key)
        else:
            groups.append([path, first, last, {key}])
    visible = {(p, n) for p, first, rows in spans for n in range(first, first+len(rows))}
    def rank(g):
        return -len(g[3]), min(counts[k] for k in g[3]), g[0], g[1]
    result = [{"path": p, "first": a, "last": b, "reason": "shared-phrase",
               "in_packet": all((p, i) in visible for i in range(a, b+1))}
              for p, a, b, _ in sorted(groups, key=rank)[:8]]
    return {"similar_passages": result, "similar_omitted": len(groups) - len(result),
            "similar_scan_limited": limits["limited"]}


def prose_count(text):
    """Count words in this replacement only. Never a total for the whole page."""
    plain = re.sub(r"\[([^\]\n]{1,500})\]\([^()\n]{1,1500}\)", r"\1", text or "")
    return sum(bool(re.search(r"\w", token)) for token in plain.split())


def build(capture, changes, spans):
    sources = sources_of(capture)
    files = []
    leads = []
    size = 0
    incomplete = False
    for name in sorted(changes):
        initial, sep, terminated = endings(capture[name])
        digest, rows = sources[name]
        lines = rows[:-1] if terminated else rows
        cursor = 0
        updated, edits = [], []
        for first, last, new in sorted(changes[name], key=lambda e: e[0]):
            if first <= cursor or last > len(lines):
                raise ValueError
            old = "\n".join(lines[first-1:last])
            size += len(old.encode()) + len((new or "").encode())
            if size > MAX_CHANGED or old == new or BAD.search(old):
                raise ValueError
            edits.append({"first": first, "last": last, "old": old, "replacement": new})
            if name.lower().endswith(impact["PROSE"]):
                edits[-1]["word_counts"] = {"old": prose_count(old), "replacement": prose_count(new)}
            updated.extend(lines[cursor:first-1])
            if new is not None:
                updated.extend(new.split("\n"))
            cursor = last
        updated.extend(lines[cursor:])
        result = sep.join(updated) + (sep if terminated else "")
        raw = initial + result.encode()
        if not result.strip() or sha(raw) == digest or len(raw) > public["reader"]["FILE_LIMIT"]:
            raise ValueError
        syntax = "unchecked"
        if name.lower().endswith((".py", ".pyi")):
            # Parse as Unicode without importing, compiling to bytecode or
            # executing project code. Warnings may contain untrusted source.
            if len(updated) <= 14000 and all(len(row) <= 4096 for row in updated):
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    ast.parse(impact["normalize"](result))
                syntax = "parsed"
        files.append({"path": name, "before_sha256": digest, "after_sha256": sha(raw),
                      "syntax": syntax, "edits": edits})
    # Hints are independent of preview validity. An ambiguous old string
    # cannot be used by the separate change checker. Report that limitation.
    for file in files:
        path = file["path"]
        original = "\n".join(sources[path][1])
        for edit in file["edits"]:
            if not edit["old"].strip() or len(leads) >= 8:
                incomplete = True
                continue
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    found = impact["leads"](sources, path, original, edit["old"], edit["replacement"] or "")
            except (ValueError, SyntaxError, RuntimeError, OverflowError):
                incomplete = True
                continue
            for row in found:
                if row not in leads:
                    leads.append(row)
    return {"status": "preview", "applied": False, "partial": True, "changes": files,
            **companions(sources, changes, spans),
            **repeated_text(sources, changes, spans),
            "possible_impact": leads[:8], "impact_checks_skipped": incomplete or len(leads) > 8}


def preview(args):
    large = args[:2] == ["--public-snapshot", "--large"]
    if large:
        args = [args[0], *args[2:]]
    allow_quotes = len(args) == 4 and args[-1] == "--quoted"
    if allow_quotes:
        args = args[:-1]
    if len(args) != 3 or args[0] != "--public-snapshot" or not all(DIGEST.fullmatch(a) for a in args[1:]):
        raise ValueError
    raw = sys.stdin.buffer.read(MAX_INPUT+1)
    if len(raw) > MAX_INPUT:
        raise ValueError
    data = json.loads(raw.decode(), object_pairs_hook=impact["unique"])
    if (not isinstance(data, dict) or set(data) != {"mode", "request", "edits"}
            or data["mode"] not in ("evidence", "follow", "brief", "review", "large")
            or large != (data["mode"] == "large") or not isinstance(data["request"], str)
            or not 0 < len(data["request"].encode()) <= 8192):
        raise ValueError
    capture = {}
    fresh = public["discover"](request=data["request"].encode(), follow=data["mode"] == "follow",
                               brief=data["mode"] == "brief", review=data["mode"] in ("review", "large"),
                               capture=capture, large=large)
    if fresh["snapshot"] != args[1]:
        return {"status": "stale"}
    if sha(fresh["packet"].encode()) != args[2]:
        return {"status": "mismatch"}
    quoted = set()
    changes = validate(data["edits"], fresh["spans"], originals=capture if allow_quotes else None,
                       quoted=quoted)
    result = build(capture, changes, fresh["spans"])
    if allow_quotes:
        for file in result["changes"]:
            for edit in file["edits"]:
                key = (file["path"], edit["first"], edit["last"])
                edit["basis"] = "quoted-original" if key in quoted else "numbered-excerpt"
    result.update(snapshot=fresh["snapshot"], packet_sha256=args[2], skipped=fresh["stats"]["skipped"])
    return result


if __name__ == "__main__":
    try:
        output = preview(sys.argv[1:])
    except SyntaxError:
        output = {"status": "invalid-syntax"}
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, OverflowError):
        output = {"status": "unavailable"}
    print(json.dumps(output, separators=(",", ":")))
