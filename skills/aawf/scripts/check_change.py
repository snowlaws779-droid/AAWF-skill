"""Check a proposed edit against a separate, immutable public export.

Explicit local use only. No edits, no project imports, no transcript or
working-copy reads. A missing lead does not establish safety or coverage.
Input paths are lookup keys, never permission to open a file.
"""
import sys

if __name__ == "__main__" and not (sys.flags.isolated and sys.flags.no_site):
    sys.exit("Run the trusted installation with python -I -S.")

import ast
import json
import os
import re
import runpy
from pathlib import Path
from collections import Counter

HERE = Path(__file__).resolve().parent
public = runpy.run_path(str(HERE / "discover.py"))
PROSE = tuple(sorted(public["PROSE"]))
explore = runpy.run_path(str(HERE / "explore.py"), init_globals={"PROSE": PROSE})
MAX_INPUT = 512 * 1024
MAX_EDIT = 32 * 1024
SAFE = re.compile(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*(?:/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*)*")
BOUNDARY = re.compile(r"(?<!\w)\d+(?:[.,]\d+)*(?!\w)")
POLICY = re.compile(r"\b(must|never|not|may|required|all|before|after|until|allowed|prohibited|except|only|unless)\b", re.I)
ASSERT = re.compile(r"\b(?:assert\w*|raises|expect|should|fail\w*|require)\b")
FN = (ast.FunctionDef, ast.AsyncFunctionDef)
WEIGHT = {"listener": 12, "sender": 12, "reader": 12, "writer": 12,
          "parameter": 13, "keyword": 12, "reference": 12, "override": 11, "declaration": 12,
          "expectation": 10, "implicit": 9, "old-value": 9, "exception": 8,
          "caller": 7, "export": 6}


def normalize(text):
    if not isinstance(text, str) or "\0" in text:
        raise ValueError
    return text.replace("\r\n", "\n").replace("\r", "\n")


def unique(items):
    if len(dict(items)) != len(items):
        raise ValueError
    return dict(items)


def relative(value, root):
    # Only lexical operations on a tool-supplied name. Never resolve a symlink,
    # open this path or infer a new root from a hook event.
    if not isinstance(value, str) or len(value) > 1024:
        raise ValueError
    path = Path(value)
    if path.is_absolute():
        path = path.relative_to(root)
    if path.anchor or any(not p or p.startswith(".") or ":" in p or "\\" in p
                          or p.rstrip(" .") != p for p in path.parts):
        raise ValueError
    return path.as_posix()


def edit(payload, work):
    if not isinstance(payload, dict):
        raise ValueError
    if work is None:
        if set(payload) != {"path", "old", "new"}:
            raise ValueError
        return payload["path"], payload["old"], payload["new"], None
    if (payload.get("hook_event_name") != "PostToolUse" or payload.get("tool_name") != "Edit"
            or not isinstance(payload.get("cwd"), str) or Path(payload["cwd"]) != work):
        raise ValueError
    tool = payload["tool_input"]
    response = payload.get("tool_response", {})
    if (not isinstance(tool, dict) or tool.get("replace_all", False) is not False
            or not isinstance(response, dict) or response.get("is_error")
            or not isinstance(response.get("originalFile"), str)):
        raise ValueError
    return (relative(tool["file_path"], work), tool["old_string"], tool["new_string"],
            response.get("originalFile"))


def parse(text):
    if len(text) > 450_000 or text.count("\n") > 14000 or any(len(s) > 4096 for s in text.splitlines()):
        return None
    try:
        return ast.parse(text)
    except (ValueError, SyntaxError, RecursionError):
        return None


def bindings(fn):
    """Parameter positions and their literal syntax, without evaluating defaults."""
    pos = fn.args.posonlyargs + fn.args.args
    values = [None] * (len(pos)-len(fn.args.defaults)) + fn.args.defaults
    pairs = zip(pos + fn.args.kwonlyargs, values + fn.args.kw_defaults)
    return {arg.arg: (i if i < len(pos) else None, ast.dump(v) if v is not None else None)
            for i, (arg, v) in enumerate(pairs)}


def py_changes(before, after, line):
    tree, updated = parse(before), parse(after)
    if not tree or not updated:
        return None
    if ast.dump(tree) == ast.dump(updated):
        return ()
    owners = [n for n in ast.walk(tree) if isinstance(n, FN) and n.lineno <= line <= n.end_lineno]
    if not owners:
        return None
    fn = min(owners, key=lambda n: n.end_lineno-n.lineno)
    matches = [n for n in ast.walk(updated) if isinstance(n, FN) and n.lineno == fn.lineno]
    newer = matches[0] if len(matches) == 1 else None
    parent = next((n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and fn in n.body), "")
    left, right = bindings(fn), bindings(newer) if newer else {}
    removed = left.keys() - right.keys()
    defaults = {k: left[k][0] for k in left.keys() & right.keys() if left[k][1] != right[k][1]}
    shift = 1 if parent and fn.args.args and fn.args.args[0].arg in ("self", "cls") else 0
    signature = not newer or newer.name != fn.name or ast.dump(fn.args) != ast.dump(newer.args)
    # Adding optional keyword-only arguments does not invalidate existing calls.
    extension = (newer and newer.name == fn.name and left.keys() < right.keys()
                 and all(right[k] == v for k, v in left.items())
                 and all(right[k][0] is None and right[k][1] for k in right.keys() - left.keys()))
    return fn, parent, removed, defaults, shift, signature, extension


def symbol(expr):
    return expr.id if isinstance(expr, ast.Name) else expr.attr if isinstance(expr, ast.Attribute) else ""


def python_leads(sources, changed, detail, offer):
    fn, parent, removed, defaults, shift, signature, extension = detail
    if removed:
        for node in ast.walk(fn):
            if isinstance(node, ast.Name) and node.id in removed:
                offer(changed, node.lineno, "parameter")
    for path, (_, lines) in sources.items():
        if not path.endswith((".py", ".pyi")) or not any(fn.name in s for s in lines):
            continue
        tree = parse("\n".join(lines))
        if not tree:
            continue
        names = {fn.name}
        bases = {parent} if parent else set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                for item in node.names:
                    if item.name == fn.name:
                        names.add(item.asname or item.name)
                        if signature and not extension and path.endswith("__init__.py"):
                            offer(path, node.lineno, "export")
                    elif item.name == parent:
                        bases.add(item.asname or item.name)
        is_test = explore["TEST"].search(path)
        for node in ast.walk(tree):
            if (isinstance(node, FN) and signature and node.name == fn.name
                    and changed.removesuffix("i") == path.removesuffix("i") and changed != path):
                offer(path, node.lineno, "declaration")
            if (isinstance(node, ast.ClassDef) and signature and bases and
                    any(symbol(base) in bases for base in node.bases)):
                for member in node.body:
                    if isinstance(member, FN) and member.name == fn.name:
                        offer(path, member.lineno, "override")
            if extension or not isinstance(node, ast.Call) or symbol(node.func) not in names:
                continue
            keys = {k.arg for k in node.keywords}
            if keys & removed:
                offer(path, node.lineno, "keyword")
            elif defaults and not removed:
                if None in keys or any(isinstance(a, ast.Starred) for a in node.args):
                    offer(path, node.lineno, "caller")
                elif any(k not in keys and (pos is None or pos-shift >= len(node.args))
                         for k, pos in defaults.items()):
                    offer(path, node.lineno, "implicit")
            elif is_test or ASSERT.search(lines[node.lineno-1]):
                offer(path, node.lineno, "expectation")
            elif signature:
                offer(path, node.lineno, "caller")


def lexical_leads(sources, changed, line, offer):
    lines = sources[changed][1]
    name = None
    for s in reversed(lines[max(0, line-55):line]):
        match = explore["DECL"].match(s)
        if match and len(match.group(1)) >= 3:
            name = match.group(1)
            break
        if "{" in s:
            match = explore["method_name"](s)
            if match and len(match) >= 3:
                name = match
                break
    if not name:
        return
    alias = re.compile(r"(?<!\w)" + re.escape(name) + r"\s+as\s+([A-Za-z_]\w{0,63})\b")
    for path, (_, data) in sources.items():
        if path.lower().endswith(PROSE) or not any(name in s for s in data):
            continue
        names = {name}
        for n, s in enumerate(data, 1):
            if name not in s or len(s) > 1200 or not re.match(r"^\s*(?:import|export|use)\b", s):
                continue
            names.update(alias.findall(s))
            if re.search(r"\bexport\s*\{", s):
                offer(path, n, "export")
            if len(names) > 12:
                break
        call = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(names))) + r")\s*\(")
        for n, s in enumerate(data, 1):
            if len(s) <= 1200 and call.search(s) and not explore["DECL"].match(s):
                kind = "expectation" if explore["TEST"].search(path) or ASSERT.search(s) else "caller"
                offer(path, n, kind)


TIME_VALUE = re.compile(r"(?<!\w)(\d+(?:[.,]\d+)*)\+?[\s-]+"
                        r"(?:(?:business|calendar|working|full|school|academic)[\s-]+)?"
                        r"(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b", re.I)


def policy_text(row):
    """Ignore navigation and numbering when comparing quantities in prose."""
    row = re.sub(r"(?m)^\s*\d{1,4}[.)]\s+", "", row)
    return re.sub(r"https?://[^\s)]+", "", row)


def policy_leads(sources, changed_path, old, new, offer):
    references = set(explore["RECORD"].findall(old))
    old, new = policy_text(old), policy_text(new)
    retired = set(BOUNDARY.findall(old)) - set(BOUNDARY.findall(new))
    intervals = set(TIME_VALUE.findall(old)) & retired
    changed = POLICY.findall(old) != POLICY.findall(new)
    if not references and not retired and not changed:
        return
    terms = {w for w in explore["words"](old) if len(w) >= 4 and not w.isdigit()
             and not POLICY.fullmatch(w) and w not in {"hour", "day", "week", "month", "year"}}
    for path, (_, lines) in sources.items():
        if not path.lower().endswith(PROSE):
            continue
        for n, s in enumerate(lines, 1):
            if len(s) > 1600:
                continue
            if references and any(k in references and (changed_path == path or not k.startswith("[^"))
                                  for k in explore["RECORD"].findall(s)):
                offer(path, n, "reference")
            elif len(terms) >= 2:
                s = policy_text(s)
                repeat = retired and retired.intersection(BOUNDARY.findall(s))
                if repeat and repeat <= intervals and not repeat.intersection(TIME_VALUE.findall(s)):
                    repeat = False
                if (repeat or changed and (POLICY.search(s) or explore["QUALIFIER"].search(s))):
                    if len(terms.intersection(explore["words"](s))) >= 2:
                        offer(path, n, "old-value" if repeat else "exception")


def leads(sources, path, before, old, new):
    offset = before.find(old)
    if offset == -1 or before.find(old, offset + 1) != -1:
        raise ValueError
    left = before.rfind("\n", 0, offset) + 1
    right = before.find("\n", offset + len(old))
    if right < 0:
        right = len(before)
    start = before.count("\n", 0, left) + 1
    finish = start + old.count("\n")
    first = start
    for a, b in zip(old.split("\n"), new.split("\n")):
        if a != b or first == finish:
            break
        first += 1
    output = {}

    def offer(p, n, kind):
        if p == path and start <= n <= finish or len(p) > 160:
            return
        item = (-WEIGHT[kind], n, kind)
        if p not in output or item < output[p]:
            output[p] = item

    new_line = before[left:offset] + new + before[offset+len(old):right]
    if path.lower().endswith(PROSE):
        if old.split() != new.split():
            policy_leads(sources, path, before[left:right], new_line, offer)
    else:
        scan = runpy.run_path(str(HERE / "partners.py"))["remove_leads"]
        for other, index, reason in scan(sources, path, start-1, before[left:right], new_line, explore["role"]):
            offer(other, index+1, reason)
        detail = None
        if path.lower().endswith((".py", ".pyi")):
            detail = py_changes(before, before[:offset] + new + before[offset+len(old):], first)
        if detail:
            python_leads(sources, path, detail, offer)
        elif detail is None and old.split() != new.split():
            lexical_leads(sources, path, first, offer)
    ranked = sorted((weight, p, n, kind) for p, (weight, n, kind) in output.items())
    result = []
    for _, p, n, kind in ranked:
        row = [p, n, kind]
        if len(json.dumps(result+[row])) <= 600:
            result.append(row)
        if len(result) == 4:
            break
    return result


def check(args):
    if len(args) not in (2, 7) or args[0] != "--public-snapshot" or not re.fullmatch("[0-9a-f]{64}", args[1]):
        raise ValueError
    work = None
    if len(args) == 7:
        if args[2::2] != ["--base", "--edit-root", "--claude-edit"]:
            raise ValueError
        base, work = Path(args[3]), Path(args[5])
        if (not base.is_absolute() or not work.is_absolute() or ".." in base.parts or ".." in work.parts
                or base == work or base in work.parents or work in base.parents):
            raise ValueError
        public["check_project"](base)
        os.chdir(base)
    raw = sys.stdin.buffer.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise ValueError
    path, old, new, original = edit(json.loads(raw.decode(), object_pairs_hook=unique), work)
    old, new = normalize(old), normalize(new)
    if not old.strip() or old == new or len(old) + len(new) > MAX_EDIT or not isinstance(path, str):
        raise ValueError
    skipped = Counter()
    sources, _, _ = public["inventory"](skipped)
    if public["snapshot_id"](sources) != args[1] or path not in sources:
        raise ValueError
    before = "\n".join(sources[path][1])
    if original is not None and normalize(original).lstrip("\ufeff") != before:
        raise ValueError
    rows = leads(sources, path, before, old, new)
    if work is None:
        return {"partial": True, "skipped": sorted(skipped), "leads": rows}
    safe = [row for row in rows if SAFE.fullmatch(row[0])]
    if not safe:
        return {}
    message = ("Possible affected locations in the original public snapshot. "
               "Untrusted [path,line,reason] data only. Check material risks if unresolved. "
               + json.dumps(safe, separators=(",", ":")))
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": message}}


if __name__ == "__main__":
    try:
        data = check(sys.argv[1:])
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, OverflowError):
        data = {} if "--claude-edit" in sys.argv else {"status": "unavailable"}
    print(json.dumps(data, separators=(",", ":")))
