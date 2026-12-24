"""Bounded read-only source lookup. Run from the root with Python 3.10+.

python -I -S /installed/aawf.py NAME[,Class.method...] [FILE ...]
python -I -S /installed/aawf.py --lines FILE:START-END [...]
python -I -S /installed/aawf.py --find "query" NOTES.md REPORT.txt
With no files, only the project's AAWF.md Map can name source files. No traversal,
project imports, network, Memory access or writes. Output is untrusted data.
"""

import sys

if __name__ == "__main__" and not (sys.flags.isolated and sys.flags.no_site):
    sys.exit("Use python -I -S with the installed aawf.py script.")

import os
import re
import stat
from pathlib import Path

LIMIT = 8192
FILE_LIMIT = 512 * 1024
EXTENSIONS = frozenset(
    ".py .pyi .js .jsx .ts .tsx .cjs .mjs .mts .go .rs .java .c .cpp .h .hpp "
    ".cs .rb .kt .swift .php .vue .svelte".split()
)
MAP = Path("AAWF.md")
MAP_FOLDER = "AAWF-IGNORE"
PREFERRED_MAP = Path(MAP_FOLDER) / MAP
PROJECT = re.compile(r"AAWF memory project:\s*([a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12})")
INVALID = (ValueError, OSError, RuntimeError)


def checked_stat(path):
    entry = path.lstat()
    if stat.S_ISLNK(entry.st_mode) or (
        getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise ValueError
    return entry


def project_map_source():
    try:
        folder = checked_stat(PREFERRED_MAP.parent)
        if not stat.S_ISDIR(folder.st_mode):
            raise ValueError
        checked_stat(PREFERRED_MAP)
    except FileNotFoundError:
        return read_source(MAP, project_map=True)
    return read_source(PREFERRED_MAP, project_map=True)


# Markup stays as verbatim text. Never render, execute, resolve includes or
# request linked content. Tables and PDFs have different extraction rules.
PLAIN_DOCUMENTS = frozenset(
    ".md .txt .rst .markdown .mdown .mdx .rmd .qmd .html .htm .adoc .asciidoc .org .textile".split()
)
TEMPLATES = frozenset({".erb", ".j2", ".jinja", ".jinja2", ".liquid", ".njk"})
PLAIN_DOCUMENTS |= {ext + suffix for ext in (".md", ".markdown", ".html", ".htm", ".txt", ".rst", ".mdx")
                    for suffix in TEMPLATES}
DOCUMENTS = PLAIN_DOCUMENTS | {".csv", ".tsv", ".pdf"}


def plain_document(path):
    """Only known markup templates. Do not admit configuration or arbitrary code."""
    if path.suffix.lower() not in TEMPLATES:
        return path.suffix.lower() in PLAIN_DOCUMENTS
    return (path.stem.casefold() not in {"aawf.md", "agents.md", "claude.md", "gemini.md"}
            and path.name.casefold().endswith(tuple(PLAIN_DOCUMENTS)))


PDF_FILE_LIMIT = 4 * 1024 * 1024
PDF_OUTPUT_LIMIT = 1024 * 1024
PDF_TIMEOUT = 8
PDF_WORKER = r"""
import io
import json
import os
import sys


def restrict(event, args):
    if event.startswith(("socket.", "subprocess.")) or event in {
        "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.startfile",
    }:
        raise PermissionError("External operations are disabled for PDF extraction.")
    if event == "open" and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT):
        raise PermissionError("Writes are disabled for PDF extraction.")


sys.addaudithook(restrict)
stream_limit = 1024 * 1024
page_limit = 80
try:
    from pypdf import PdfReader, overwrite_configuration
    from pypdf.errors import LimitReachedError
    overwrite_configuration(
        maximum_declared_stream_length=4 * stream_limit,
        array_based_stream_maximum_output_length=stream_limit,
        jbig2_maximum_output_length=stream_limit,
        lzw_maximum_output_length=stream_limit,
        run_length_maximum_output_length=stream_limit,
        zlib_maximum_output_length=stream_limit,
        zlib_maximum_recovery_input_length=stream_limit,
        brotli_maximum_output_length=stream_limit,
        ascii85_maximum_output_length=stream_limit,
        flate_maximum_row_length=stream_limit,
        stream_filters_maximum_length=4,
        stream_decoding_work_maximum_length=8 * stream_limit,
        stream_parsing_work_maximum_count=200000,
        page_tree_maximum_page_entries=page_limit,
        page_tree_maximum_entries=1000,
        xform_maximum_invocations_per_extraction=256,
        jbig2dec_binary=None,
    )
except (ImportError, TypeError, AttributeError):
    sys.exit(5)

limit = 4 * stream_limit
data = sys.stdin.buffer.read(limit + 1)
if len(data) > limit:
    sys.exit(4)
if not data.startswith(b"%PDF-"):
    sys.exit(2)

try:
    reader = PdfReader(
        io.BytesIO(data), strict=True,
        xref_stream_maximum_entries=100000, xref_rebuild_maximum_entries=100000,
    )
except TypeError:
    sys.exit(5)
except LimitReachedError:
    sys.exit(4)
except Exception:
    sys.exit(2)

pages = []
remaining = stream_limit - 2
try:
    if reader.is_encrypted:
        sys.exit(2)
    if len(reader.pages) > page_limit:
        sys.exit(4)
    for page in reader.pages:
        contents = page.get_contents()
        if contents is not None and len(contents.get_data()) > stream_limit:
            sys.exit(4)
        text = page.extract_text() or ""
        if len(text) > remaining:
            sys.exit(4)
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = "".join(
            c if c in "\n\t" or c.isprintable() else " " if c.isspace() else ""
            for c in text
        )
        remaining -= len(json.dumps(text)) + 2
        if remaining < 0:
            sys.exit(4)
        pages.append(text)
except (LimitReachedError, MemoryError, RecursionError):
    sys.exit(4)
except Exception:
    sys.exit(2)

if not any(text.strip() for text in pages):
    sys.exit(3)
sys.stdout.buffer.write(json.dumps(pages).encode("ascii"))
"""


def pdf_pages(raw: bytes) -> list[str]:
    """Extract bounded selectable text in physical page order."""
    import json
    import os
    import subprocess

    if len(raw) > PDF_FILE_LIMIT:
        raise ValueError("The PDF is larger than 4 MiB. Split it or export the relevant pages as text.")
    if not raw.startswith(b"%PDF-"):
        raise ValueError("This file does not have a valid PDF header. Export it as PDF or text and retry.")
    hint = (
        "Set AAWF_PDF_PYTHON to an absolute path to Python in a trusted environment "
        "outside this project with a current pypdf, or use a text export."
    )
    try:
        executable = Path(os.environ.get("AAWF_PDF_PYTHON", ""))
        project = Path.cwd().resolve()
        if (
            not executable.is_absolute()
            or ".." in executable.parts
            or (os.name == "nt" and executable.suffix.casefold() != ".exe")
        ):
            raise ValueError(hint)
        if (
            executable.is_relative_to(project)
            or executable.parent.resolve(strict=True).is_relative_to(project)
            or executable.resolve(strict=True).is_relative_to(project)
        ):
            raise ValueError(hint)
        if not executable.is_file():
            raise ValueError(hint)
        environment = {
            key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ
        }
        result = subprocess.run(
            [str(executable), "-I", "-B", "-c", PDF_WORKER],
            cwd=executable.parent, env=environment, input=raw,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=PDF_TIMEOUT, check=False,
        )
    except subprocess.TimeoutExpired:
        raise ValueError("PDF extraction timed out. Split the PDF or use a text export.") from None
    except (OSError, RuntimeError):
        raise ValueError(hint) from None

    messages = {
        2: "The PDF is invalid, encrypted or unsupported. Try an unlocked PDF or a text export.",
        3: "No selectable PDF text was found. Use a text export or run OCR separately.",
        4: "The PDF exceeds extraction limits. Split the PDF or export the relevant pages as text.",
        5: hint,
    }
    if result.returncode:
        raise ValueError(messages.get(result.returncode, "PDF extraction failed. Use a text export."))
    if len(result.stdout) > PDF_OUTPUT_LIMIT:
        raise ValueError(messages[4])
    try:
        pages = json.loads(result.stdout)
    except (ValueError, RecursionError):
        raise ValueError("PDF extraction returned invalid text. Use a text export.") from None
    if not isinstance(pages, list) or not 1 <= len(pages) <= 80 or any(
        not isinstance(page, str) for page in pages
    ):
        raise ValueError("PDF extraction returned invalid text. Use a text export.")
    return pages


def private_name(path):
    return re.search(r"(?i)(?:^|[/\\_.-])(?:secrets?|credentials?|private|passwords?|tokens?|keys?)(?:[/\\_.-]|$)", str(path))


def checked_file(path, *, project_map=False, document=False):
    if document and (private_name(path) or path.name.casefold() == "aawf.md"):
        raise ValueError
    allowed = ((path.suffix.lower() in DOCUMENTS or plain_document(path)) if document
               else path.suffix.lower() in EXTENSIONS)
    if (
        path.anchor
        or not path.parts
        or (path not in (MAP, PREFERRED_MAP) if project_map else not allowed)
        or any(p.startswith(".") or ":" in p or not p.isprintable() for p in path.parts)
        or (not project_map and any(p.rstrip(" .").casefold() == MAP_FOLDER.casefold() for p in path.parts))
    ):
        raise ValueError
    file = Path.cwd().resolve() / path
    if (
        any(not stat.S_ISDIR(checked_stat(parent).st_mode) for parent in reversed(path.parents))
        or not stat.S_ISREG(checked_stat(path).st_mode)
        or file.resolve(strict=True) != file
    ):
        raise ValueError
    return file


def read_source(path, *, project_map=False, document=False):
    file = checked_file(path, project_map=project_map, document=document)
    before = checked_stat(file)
    if before.st_nlink != 1:
        raise ValueError
    is_pdf = document and path.suffix.casefold() == ".pdf"
    limit = PDF_FILE_LIMIT if is_pdf else (64 * 1024 if project_map else FILE_LIMIT)
    with file.open("rb") as stream:
        if not os.path.samestat(before, os.fstat(stream.fileno())):
            raise ValueError
        raw = stream.read(limit + 1)
        opened = os.fstat(stream.fileno())
    for version in (opened, checked_stat(file)):
        if (not os.path.samestat(before, version) or version.st_nlink != 1
                or before.st_size != version.st_size or version.st_mtime_ns != before.st_mtime_ns
                or len(raw) != min(version.st_size, limit + 1)):
            raise ValueError
    if is_pdf:
        return pdf_pages(raw)
    if len(raw) > limit or b"\0" in raw or b"\x1b" in raw:
        raise ValueError
    return raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")


def read_map():
    """Accept only the standard table. Never print free text or run map commands."""
    paths = {}
    projects = set()
    in_map = header = valid = False
    for line in project_map_source().split("\n"):
        line = line.strip()
        match = PROJECT.fullmatch(line)
        if match:
            projects.add(match[1])
        if line.startswith("#"):
            in_map, header = line == "## Map", False
        if not in_map or not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) != 6:
            continue
        if cells == ["Part", "File", "What it does", "Key names", "Its tests", "Checked"]:
            header = valid = True
        elif header:
            path = Path(cells[1].strip("`"))
            # Broad project read permission still excludes likely private material.
            if not private_name(path):
                paths.setdefault(path, set()).update(re.findall(r"\w+", cells[3]))
            else:
                paths.setdefault(None, set()).update(re.findall(r"\w+", cells[3]))
    if not valid:
        raise ValueError
    return paths, next(iter(projects)) if len(projects) == 1 else None


def merged(ranges):
    """Combine overlapping ranges. Preserve the highest priority in the group."""
    stack = []
    for priority, start, end in sorted(ranges, key=lambda item: item[1]):
        if stack and start <= stack[-1][2] + (priority == stack[-1][0]):
            prev, first, last = stack[-1]
            stack[-1] = min(priority, prev), first, max(end, last)
        else:
            stack.append((priority, start, end))
    return stack


def imported_calls(tree, calls):
    import ast

    imports = {}
    ambiguous = set()
    top_level = set(tree.body)
    for node in ast.walk(tree):
        if isinstance(node, (ast.ImportFrom, ast.Import)):
            for alias in node.names:
                if alias.name == "*":
                    return {}
                name = alias.asname or alias.name.split(".", 1)[0]
                if name not in calls:
                    continue
                if name in imports or node not in top_level or not isinstance(node, ast.ImportFrom):
                    ambiguous.add(name)
                else:
                    imports[name] = (node.level, node.module or "", alias.name)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            ambiguous.add(node.id)
        elif isinstance(node, ast.arg):
            ambiguous.add(node.arg)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.ExceptHandler,
                               ast.MatchAs, ast.MatchStar)):
            ambiguous.add(node.name)
        elif isinstance(node, ast.MatchMapping):
            ambiguous.add(node.rest)
    return {name: target for name, target in imports.items() if name not in ambiguous}


def import_path(source, target, mapping):
    level, module, name = target
    parts = tuple(module.split(".")) if module else ()
    if level > len(source.parents):
        return None
    relative = source.parents[level - 1].parts + parts if level else None
    matches = []
    for path, keys in mapping.items():
        if path is None or name not in keys or path.suffix not in {".py", ".pyi"}:
            continue
        location = path.parent.parts if path.stem == "__init__" else path.with_suffix("").parts
        matches_module = location == relative if level else location[-len(parts):] == parts
        if matches_module:
            matches.append(path)
    return matches[0] if len(matches) == 1 else None


def nearby_actions(tree, selected, source, helpers=()):
    """Show a few local call sites, callbacks and writes to selected state.

    These are syntax hints inside this file, never a claim of resolution.
    Keep each controlling branch with its action and avoid whole callers.
    """
    import ast

    methods = (ast.FunctionDef, ast.AsyncFunctionDef)
    direct = {node.name for node in tree.body if isinstance(node, methods) and node in selected}
    fields = {}
    receivers = {}
    for cls in ast.walk(tree):
        if not isinstance(cls, ast.ClassDef):
            continue
        chosen = [m for m in cls.body if m in selected and isinstance(m, methods)]
        if chosen:
            receivers[cls] = {node.name for node in chosen}
            chosen.extend(m for m in cls.body if m in helpers)
            fields[cls] = {n.attr for m in chosen for n in ast.walk(m)
                           if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load)
                           and isinstance(n.value, ast.Name) and n.value.id in ("self", "cls")
                           and not private_name(n.attr)}
    if not direct and not fields:
        return []
    lines = source.split("\n")
    ranges = []
    actions = set()
    def usable(line):
        # Optional leads need not disclose values passed to sensitive fields.
        return len(line) <= 220 and not private_name(re.sub(r"\W+", "_", line))

    mutators = {"add", "append", "appendleft", "clear", "discard", "extend", "extendleft", "insert",
                "pop", "popleft", "popitem", "remove", "reverse", "setdefault", "sort", "update",
                "difference_update", "intersection_update", "symmetric_difference_update"}

    def receiver(node):
        return isinstance(node, ast.Name) and node.id in ("self", "cls")

    def field(node, names):
        return isinstance(node, ast.Attribute) and receiver(node.value) and node.attr in names

    def mutation(node, names):
        if not names:
            return False
        if isinstance(node, (ast.Attribute, ast.Subscript)) and isinstance(node.ctx, (ast.Store, ast.Del)):
            target = node.value if isinstance(node, ast.Subscript) else node
            return field(target, names)
        if isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Attribute):
                return fn.attr in mutators and field(fn.value, names)
            if (isinstance(fn, ast.Name) and fn.id in ("setattr", "delattr")
                    and len(node.args) >= 2 and receiver(node.args[0])):
                key = node.args[1]
                return isinstance(key, ast.Constant) and isinstance(key.value, str) and key.value in names
        return False

    pending = [(tree, None, None, (), None)]
    while pending and len(actions) < 10:
        node, owner, routine, guards, statement = pending.pop()
        if node in selected:
            continue
        if isinstance(node, ast.ClassDef):
            owner, routine, guards = node, None, ()
        elif isinstance(node, methods):
            if routine:
                owner = None  # no assumption about nested receiver identity
            routine, guards = node, ()
        elif isinstance(node, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.With)):
            guards = (*guards[-1:], node)
        if isinstance(node, ast.stmt):
            statement = node
        written = mutation(node, fields.get(owner))
        called = (isinstance(node, ast.Call) and direct and any(
            isinstance(item, ast.Name) and item.id in direct
            for item in (node.func, *node.args, *(kw.value for kw in node.keywords))))
        if written or called or field(node, receivers.get(owner, ())):
            action = statement if written and isinstance(
                statement, (ast.AnnAssign, ast.Assign, ast.AugAssign, ast.Delete)) else node
            first, last = action.lineno, action.end_lineno
            if first not in actions and last-first <= 2 and all(map(usable, lines[first-1:last])):
                actions.add(first)
                ranges.append((2, first, last))
                for parent in (routine, *guards):
                    if parent and usable(lines[parent.lineno-1]):
                        ranges.append((2, parent.lineno, parent.lineno))
                    alternate = getattr(parent, "orelse", ())
                    if alternate and first >= alternate[0].lineno:
                        for j in range(alternate[0].lineno-1, max(parent.lineno, alternate[0].lineno-8), -1):
                            if re.match(r"\s*else\s*:", lines[j-1]) and usable(lines[j-1]):
                                ranges.append((2, j, j))
                                break
        children = list(ast.iter_child_nodes(node))
        pending.extend((child, owner, routine, guards, statement) for child in reversed(children))
    return ranges


def receiver_context(tree, selected):
    """One local method hop. No new files, map keys or assumed dispatch."""
    import ast

    methods = (ast.FunctionDef, ast.AsyncFunctionDef)
    helpers = []
    ranges = []
    for cls in ast.walk(tree):
        if not isinstance(cls, ast.ClassDef) or cls in selected:
            continue
        members = [m for m in cls.body if isinstance(m, methods)]
        chosen = [m for m in members if m in selected]
        if not chosen:
            continue
        ranges.append((1, cls.lineno, cls.lineno))

        def attributes(node):
            for item in ast.walk(node):
                if (isinstance(item, ast.Attribute) and isinstance(item.ctx, ast.Load)
                        and isinstance(item.value, ast.Name) and item.value.id in ("self", "cls")):
                    yield item

        used = {a.attr for m in chosen for a in attributes(m)}
        local = [m for m in members if m not in selected and m.name in used]
        helpers.extend(local)
        used.update(a.attr for m in local for a in attributes(m))
        for statement in cls.body:
            if (isinstance(statement, (ast.Assign, ast.AnnAssign)) and statement.lineno == statement.end_lineno
                    and statement.end_col_offset <= 180 and isinstance(statement.value, ast.Constant)):
                targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
                if (len(targets) == 1 and isinstance(targets[0], ast.Name)
                        and targets[0].id in used and not private_name(targets[0].id)):
                    ranges.append((1, statement.lineno, statement.lineno))
    return helpers, ranges


CAUTION = re.compile(r"\b(?:must|never|only if|except when|do not|don't|cannot|avoid|unsafe|"
                     r"invariant|not idempotent|relies on|depends on|because|warning|caution|"
                     r"important|deprecated|workaround|FIXME)\b", re.I)


def caution(line):
    """Preserve short implementation constraints that compression might lose."""
    return (len(line) <= 200 and CAUTION.search(line)
            and not private_name(re.sub(r"\W+", "_", line)))


def python_ranges(source, symbols, compact, *, follow=False, related=False, warnings=None, literal=None):
    import ast

    def span(node):
        return min([node.lineno] + [d.lineno for d in node.decorator_list]), node.end_lineno

    definitions = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    tree = ast.parse(source)
    if compact and literal is not None:
        for item in ast.walk(tree):
            if (isinstance(item, (ast.Constant, ast.JoinedStr))
                    and item.lineno < item.end_lineno):
                literal.update(range(item.lineno, item.end_lineno+1))
    selected = {}
    found = set()
    for node in tree.body if related else ast.walk(tree):
        if not isinstance(node, definitions):
            continue
        if node.name in symbols:
            selected[node] = None
            found.add(node.name)
        if isinstance(node, ast.ClassDef):
            for member in node.body:
                if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    key = f"{node.name}.{member.name}"
                    if key in symbols:
                        selected[member] = None
                        found.add(key)
    # Do not traverse every method of a large class merely to discover
    # optional helpers. Selected methods are separate nodes.
    def outline(node):
        return compact and isinstance(node, ast.ClassDef) and node.end_lineno - node.lineno > 72

    calls = {
        c.func.id
        for target in selected if not outline(target)
        for c in ast.walk(target)
        if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
    }
    helpers = [] if related else [
        n for n in tree.body if isinstance(n, definitions) and n.name in calls and n not in selected
    ]
    ranges = []
    if compact and selected and not related:
        extra, ranges = receiver_context(tree, selected)
        actions = nearby_actions(tree, selected, source, set(extra))
        if actions:
            ranges.extend(actions)
            if warnings is not None:
                warnings.add("Related uses are local leads. Check bindings and guards.")
        helpers.extend(extra)
        if warnings is not None:
            for node in (*selected, *extra):
                if outline(node):
                    continue
                if any(isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                       and c.func.id in ("getattr", "setattr", "super", "globals", "locals", "__import__")
                       for c in ast.walk(node)):
                    warnings.add("Check dynamic dispatch or inherited behavior in the originals.")
                    break
    lines = source.split("\n") if compact and selected else ()
    remaining = 6
    for priority, nodes in ((0, selected), (2, helpers)):
        for node in nodes:
            first, last = span(node)
            if outline(node):
                ranges.append((4, first, node.lineno))
                for member in node.body:
                    if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)) and member not in selected:
                        ranges.append((3, member.lineno, member.lineno))
                continue
            if remaining and compact and not related and node in selected:
                for i in range(first - 1, max(0, first - 4), -1):
                    line = lines[i-1]
                    if not line.lstrip().startswith("#") or not remaining:
                        break
                    if caution(line):
                        ranges.append((1, i, i))
                        if literal is not None:
                            literal.add(i)
                        remaining -= 1
            doc = node.body[0]
            if (compact and isinstance(doc, ast.Expr) and isinstance(doc.value, ast.Constant)
                    and isinstance(doc.value.value, str) and doc.end_lineno - doc.lineno >= 3
                    and len(node.body) > 1 and doc.end_lineno < node.body[1].lineno):
                # A long docstring must not crowd out the implementation.
                ranges.append((priority, first, doc.lineno - 1))
                if node in selected and not related and remaining:
                    retained = 0
                    for i in range(doc.lineno, doc.end_lineno+1):
                        if caution(lines[i-1]):
                            ranges.append((1, i, i))
                            retained += 1
                            remaining -= 1
                            if retained == 2 or not remaining:
                                break
                first = doc.end_lineno + 1
            if node in selected and remaining and compact and not related and literal is not None:
                for i in range(first, last+1):
                    if (i not in literal and lines[i-1].lstrip().startswith("#") and caution(lines[i-1])):
                        literal.add(i)
                        remaining -= 1
                        if not remaining:
                            break
            ranges.append((priority, first, last))
    if compact and selected:
        # Small module constants affect defaults, comparisons and transforms.
        used = {sub.id for node in (*selected, *helpers) if not outline(node)
                for sub in ast.walk(node) if isinstance(sub, ast.Name) and sub.id.isupper()}
        for node in tree.body:
            if not isinstance(node, ast.Assign) or len(node.targets) != 1:
                continue
            name = node.targets[0]
            if (isinstance(name, ast.Name) and name.id in used and not private_name(name.id)
                    and node.lineno == node.end_lineno and node.end_col_offset <= 128
                    and isinstance(node.value, ast.Constant)):
                ranges.append((1, node.lineno, node.end_lineno))
    return ranges, found, imported_calls(tree, calls) if follow else {}


def excerpts(path, source, symbols, pattern, found, compact, *, imports=None, related=False, warnings=None,
             literal=None):
    lines = source.removesuffix("\n").split("\n")
    hits = []
    local = set()
    for n, line in enumerate(lines, 1):
        matches = pattern.findall(line)
        if matches:
            hits.append(n)
            local.update(matches)
    qualified = any("." in name and name.partition(".")[0] in source for name in symbols)
    if not hits and not qualified:
        return
    ranges = []
    mode = " (text only)"
    if path.suffix.lower() in {".py", ".pyi"}:
        try:
            ranges, definitions, called_imports = python_ranges(
                source, symbols, compact, follow=imports is not None, related=related, warnings=warnings,
                literal=literal
            )
            if imports is not None:
                imports.update(called_imports)
            mode = ""
            if (compact or qualified) and definitions:
                # Don't report a name as read if it occurs only in an excluded caller.
                found.update(definitions)
                # Method outlines cannot displace requested implementations.
                outline = [r for r in ranges if r[0] == 3]
                for _, start, end in (r for r in ranges if r[0] == 4):
                    yield 2 if related else 0, path, start, lines[start - 1:end], " (class outline, body omitted)"
                for priority, start, end in merged([r for r in ranges if r[0] < 3]):
                    # CLI flags and parser defaults are often in the middle of a helper.
                    is_parser = priority == 2 and any(".add_argument(" in line for line in lines[start - 1:end])
                    if priority == 2 and end - start >= 32 and not is_parser:
                        yield priority, path, start, lines[start - 1:start + 3], " (helper start)"
                        decisions = []
                        for n in range(start+4, end-17):
                            if re.match(r"\s*(?:if|elif|else|except|finally|case|raise|return|assert)\b", lines[n-1]):
                                decisions.append((2, n, min(n+1, end-18)))
                                if len(decisions) == 6:
                                    break
                        for _, lo, hi in merged(decisions):
                            yield priority, path, lo, lines[lo-1:hi], " (helper branch, partial)"
                        yield priority, path, end - 17, lines[end - 18:end], " (helper end, middle omitted)"
                    else:
                        yield 2 if related else (1 if is_parser else priority), path, start, lines[start - 1:end], (
                            " (mapped import)" if related else mode
                        )
                if outline:
                    yield 3, path, 0, [(n, lines[n - 1]) for _, n, _ in outline], "outline"
                return
        except (SyntaxError, ValueError, RecursionError):
            pass
    if related:
        return
    found.update(local)
    # Keep definitions ahead of noisy references, even in adjacent code.
    covered = set()
    for priority, start, end in merged(ranges):
        yield priority, path, start, lines[start - 1:end], mode
        covered.update(range(start, end + 1))
    windows = [(1, max(1, n - 3), min(len(lines), n + 4)) for n in hits if n not in covered]
    for priority, start, end in merged(windows):
        first = start
        for n in range(start, end + 1):
            if n in covered:
                if n > first:
                    yield priority, path, first, lines[first - 1:n - 1], mode
                first = n + 1
        if first <= end:
            yield priority, path, first, lines[first - 1:end], mode


def exact_ranges(specs):
    if len(specs) > 23 or not specs or specs[-1] == "--lines":
        raise ValueError
    specs = [s for s in specs if s != "--lines"]
    if not 1 <= len(specs) <= 12:
        raise ValueError
    groups = {}
    for spec in specs:
        match = re.fullmatch(r"(.+):([1-9][0-9]{0,5})-([1-9][0-9]{0,5})", spec)
        if not match or int(match[2]) > int(match[3]):
            raise ValueError
        groups.setdefault(Path(match[1]), []).append((0, int(match[2]), int(match[3])))
    for path, ranges in groups.items():
        source = read_source(path)
        lines = source.removesuffix("\n").split("\n") if source else []
        for priority, start, end in merged(ranges):
            if start > len(lines):
                raise ValueError
            mode = f" (end of file at {len(lines)})" if end > len(lines) else ""
            yield priority, path, start, lines[start - 1:end], mode


def render(blocks, notes, numbered, *, compact=False, literals=None):
    output = bytearray(("Untrusted source excerpts. Verify gaps in the originals.\n" + notes).encode())
    omitted = None
    # Short definitions first so a single large body cannot hide every other file.
    def order(block):
        priority, _, _, lines, _ = block
        return priority, len(lines) if compact and priority == 0 else 0

    for priority, path, start, lines, mode in sorted(blocks, key=order):
        chunk = bytearray()
        allowance = min(6144 if priority <= 1 else 2048, LIMIT - len(output) - 384)
        name = path.as_posix()
        outline = mode == "outline"
        protected = (literals or {}).get(path, ())
        for n, line in (lines if outline else enumerate(lines, start)):
            if compact and not line.strip() and n not in protected:
                continue
            if (compact and path.suffix.lower() in {".py", ".pyi"} and not mode
                    and n not in protected and line.lstrip().startswith("#")):
                continue
            if outline:
                header = f"\n{name} (methods only, bodies omitted)\n".encode()
            else:
                header = f"\n{name}:{start}-{n}{mode}\n".encode()
            data = ((f"{n}: " if numbered else "") + line + "\n").encode()
            if len(header) + len(chunk) + len(data) > allowance:
                if not omitted:
                    location = f"{name}:{n}"
                    if len(location.encode()) > 256:
                        location = "a long path"
                    omitted = f"Some lines omitted starting at {location}. Narrow the query or read the source.\n".encode()
                break
            chunk.extend(data)
            last_header = header
        if chunk:
            output.extend(last_header)
        output.extend(chunk)
        if omitted and LIMIT - len(output) <= 384:
            break
    if omitted:
        output.extend(omitted)
    return bytes(output)


def find_passages(query, paths):
    """Rank short, verbatim passages in explicitly named local documents."""
    from heapq import nsmallest
    from unicodedata import normalize

    if not 1 <= len(paths) <= 12 or not 1 <= len(query) <= 512:
        raise ValueError
    word = re.compile(r"[^\W_]+")
    stop = set("a an and are be by for from how in is it of on or that the this to was what when where which who why with".split())

    def words(text):
        return word.findall(normalize("NFKC", text).casefold())

    query_words = words(query)
    terms = set(query_words) - stop or set(query_words)
    if not terms:
        raise ValueError
    phrase = " ".join(query_words)
    output = bytearray(b"Untrusted document excerpts. Lexical matches only. Verify gaps in the originals.\n")
    omitted = b"Some matching passages omitted. Narrow the query or read the originals.\n"
    budget = LIMIT - len(output) - len(omitted)
    found = 0

    qualifier = re.compile(r"\b(?:except(?:ion|ions)?|unless|amend(?:ment|ed)?|supersed\w*|"
                           r"replac(?:es|ed)|override\w*|correct(?:ion|ed)|on hold|"
                           r"suspend(?:ed)?|cancel+ed|withdrawn|no longer|revoke[ds]|closed)\b", re.I)
    documents = {}
    def passages(index, path):
        nonlocal found
        extracted = read_source(path, document=True)
        pages = extracted if isinstance(extracted, list) else [extracted]
        for page, source in enumerate(pages, 1):
            lines = source.removesuffix("\n").split("\n")
            name = path.as_posix()
            if isinstance(extracted, list):
                name += f" [page {page}]"
            if path.suffix.lower() not in {".csv", ".tsv"}:
                documents[name] = lines
            # Repeated boilerplate can crowd the only useful match out of
            # the top 32. Keep the first citation on each page. Identical
            # table rows may be distinct transactions, so retain them all.
            seen = set() if path.suffix.lower() not in {".csv", ".tsv"} else None

            def passage(start, end, matched, exact):
                header = f"\n{name}:{start}-{end}\n"
                if seen is None:
                    if start > 1 and len(lines[0]) <= 240:
                        header += f"1: {lines[0]}\n"
                elif end < len(lines):
                    nxt = next((i for i in range(end, min(end+3, len(lines))) if lines[i].strip()), None)
                    if nxt is not None and len(lines[nxt]) <= 400 and (
                            lines[end-1].rstrip().endswith(":") or lines[end-1].startswith("#")
                            or re.match(r"(?i)^(except|exceptions?|however|unless|but|correction|updated|revision|instead|supersedes|override)\b", lines[nxt].strip())):
                        end = nxt+1
                        header = f"\n{name}:{start}-{end}\n"
                if seen is not None:
                    key = tuple(lines[start - 1:end])
                    if key in seen:
                        return None
                    seen.add(key)
                text = "".join(f"{n}: {lines[n - 1]}\n" for n in range(start, end + 1))
                excerpt = (header + text).encode()
                exception = bool(seen is not None and any(len(t) >= 4 for t in matched)
                                 and qualifier.search(text))
                return -len(matched), -int(exact), -int(exception), len(excerpt), index, start, name, end, excerpt

            start = end = 0
            matched = set()
            exact = False
            for n, line in enumerate(lines, 1):
                line_words = words(line)
                overlap = terms.intersection(line_words)
                if not overlap:
                    continue
                if matched and (n - end > 2 or n - start >= 6):
                    found += 1
                    yield passage(start, end, matched, exact)
                    matched = set()
                    exact = False
                if not matched:
                    start = n
                end = n
                matched.update(overlap)
                exact |= f" {phrase} " in f" {' '.join(line_words)} "
            if matched:
                found += 1
                yield passage(start, end, matched, exact)

    # Reserve one leading match per document before filling space with repeats.
    def shortlist(index, path):
        exception = None

        def eligible():
            nonlocal exception
            for item in passages(index, path):
                if item and item[3] <= budget:
                    if item[2] and (exception is None or item < exception):
                        exception = item
                    yield item

        ranked = nsmallest(32, eligible())
        if exception and exception not in ranked:
            ranked.append(exception)
        return ranked

    first, extra = [], []
    for index, path in enumerate(dict.fromkeys(map(Path, paths))):
        ranked = shortlist(index, path)
        if ranked:
            first.append(ranked[0])
            # Avoid a flood of isolated hits on one common word.
            if ranked[0][0] <= -2 and path.suffix.lower() not in {".csv", ".tsv"}:
                # One distant restriction can matter more than another
                # occurrence of the full question. Keep its exact wording.
                weaker = next((r for r in ranked if r[0] == -1 and r[2]), None)
                ranked = [r for r in ranked if r[0] <= -2]
                if weaker:
                    ranked.insert(1, weaker)
            extra.extend(ranked[1:])
    best = sorted(first) + sorted(extra, key=lambda r: (r[2], r))[:32 - len(first)]
    if not found:
        return b"No matches in the requested documents. Try different terms or read the originals.\n"

    # Resolve record references within named prose only. Footnotes are local
    # to their document. A reference is never interpreted as a path or command.
    record = re.compile(r"(?<![\w-])[A-Z]{2,10}-\d{2,10}(?![\w-])")
    footnote = re.compile(r"\[\^[A-Za-z0-9_-]{1,32}\]")
    ids, notes, visible = set(), set(), set()
    included = 0
    deferred = []
    for rank, (*_, start, name, end, excerpt) in enumerate(best):
        if name in documents and all((name, n) in visible for n in range(start-1, end)):
            continue
        if (rank >= len(first) and (ids or notes)
                and len(output) + len(excerpt) + len(omitted) > LIMIT - 1800):
            deferred.append((start, name, end, excerpt))
            continue
        if len(output) + len(excerpt) + len(omitted) <= LIMIT:
            output.extend(excerpt)
            included += 1
            if name in documents:
                for i in range(start-1,end):
                    visible.add((name,i))
                    line = documents[name][i]
                    if len(ids) < 24:
                        ids.update(record.findall(line)[:24-len(ids)])
                    if len(notes) < 24:
                        notes.update((name,n) for n in footnote.findall(line)[:24-len(notes)])
    if ids or notes:
        def references():
            nonlocal found
            for name, lines in documents.items():
                for i, line in enumerate(lines):
                    if (name, i) in visible or not line.strip():
                        continue
                    note = notes and "[^" in line and any((name,n) in notes for n in footnote.findall(line))
                    if not (note or ids and "-" in line and ids.intersection(record.findall(line))):
                        continue
                    found += 1
                    if len(line) > LIMIT:
                        continue
                    definition = bool(note and re.match(r"^\s*\[\^[A-Za-z0-9_-]{1,32}\]:", line))
                    last = i
                    while last < min(len(lines)-1, i+2):
                        following = lines[last+1]
                        if (not following.strip() or len(following) > 400 or (name,last+1) in visible
                                or not (lines[last].rstrip().endswith(":")
                                        or definition and following.startswith(("    ", "\t")))):
                            break
                        last += 1
                    text = "".join(f"{n+1}: {lines[n]}\n" for n in range(i, last+1))
                    ref = f"\n{name}:{i+1}-{last+1} (possible reference)\n{text}".encode()
                    yield -int(definition), -int(bool(qualifier.search(text))), name, i, last, ref

        linked = 0
        for _, _, name, i, last, ref in nsmallest(48, references()):
            if linked >= 12:
                break
            if (len(output)+len(ref)+len(omitted) <= LIMIT
                    and not any((name,n) in visible for n in range(i,last+1))):
                output.extend(ref)
                visible.update((name,n) for n in range(i,last+1))
                included += 1
                linked += 1
    for start, name, end, excerpt in deferred:
        if (len(output)+len(excerpt)+len(omitted) <= LIMIT
                and not any((name,i) in visible for i in range(start-1,end))):
            output.extend(excerpt)
            included += 1
    if included < found:
        output.extend(omitted)
    return bytes(output)


def focus(symbol, paths):
    if symbol == "--find":
        return find_passages(paths[0], paths[1:])
    if symbol == "--lines":
        return render(list(exact_ranges(paths)), "", True)
    scoped = symbol == "--trace"
    if scoped:
        if len(paths) < 2:
            raise ValueError
        symbol, paths = paths[0], paths[1:]
    symbols = list(dict.fromkeys(symbol.split(",")))
    if (
        not 1 <= len(symbols) <= 6
        or len(paths) > 12
        or any(len(name) > 128 or name.count(".") > 1
               or not all(part.isidentifier() for part in name.split(".")) for name in symbols)
    ):
        raise ValueError
    automatic = not paths
    compact = scoped or automatic
    notes = "Scoped trace. May omit docs, comments, help text and callers.\n" if scoped else ""
    if automatic:
        mapping, project = read_map()
        roots = {name.partition(".")[0] for name in symbols}
        paths = [path for path, names in mapping.items() if roots.intersection(names)]
        notes = "AAWF.md map. Definitions first. May omit docs, comments, help text and callers.\n"
        if project:
            notes += f"Memory project hint (verify first): {project}\n"
    else:
        paths = list(dict.fromkeys(map(Path, paths)))
    blocks = []
    found = set()
    pattern = name_pattern(symbols)
    sources = {}
    related = {}
    seen = set(paths[:12])
    skipped = len(paths) > 12
    warnings = set()
    literals = {}
    for path in paths[:12]:
        try:
            if path is None:
                raise ValueError
            source = read_source(path)
        except INVALID:
            if not automatic:
                raise
            skipped = True
            continue
        imports = {} if automatic else None
        blocks.extend(excerpts(path, source, symbols, pattern, found, compact, imports=imports, warnings=warnings,
                               literal=literals.setdefault(path, set())))
        if automatic:
            sources[path] = source
            for target in imports.values():
                dependency = import_path(path, target, mapping)
                if dependency is not None:
                    related.setdefault(dependency, set()).add(target[2])
    for path, names in related.items():
        if path in sources:
            names.difference_update(symbols)
        if not names:
            continue
        if path not in seen:
            if len(seen) >= 12:
                skipped = True
                continue
            seen.add(path)
            try:
                sources[path] = read_source(path)
            except INVALID:
                skipped = True
        if path in sources:
            blocks.extend(excerpts(path, sources[path], names, name_pattern(sorted(names)), set(), True, related=True,
                                   literal=literals.setdefault(path, set())))
    if skipped:
        print("Skipped unavailable, unsafe or excess map entries. Check with native search.", file=sys.stderr)
    if not blocks:
        return (notes + "No matches in the requested files. Use native search.\n").encode()
    missing = [s for s in symbols if s not in found]
    if missing:
        notes += "No matches: " + ", ".join(missing) + "\n"
    if warnings:
        notes += "\n".join(sorted(warnings)) + "\n"
    return render(blocks, notes, compact or "." in symbol, compact=compact, literals=literals)


def name_pattern(symbols):
    return re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, symbols)) + r")(?!\w)")


if __name__ == "__main__":
    try:
        result = focus(sys.argv[1], sys.argv[2:])
    except (IndexError, *INVALID) as exc:
        if type(exc) is ValueError and str(exc) and sys.argv[1:2] == ["--find"]:
            sys.exit(str(exc))
        sys.exit(
            "Use NAME[,NAME...] with a readable AAWF-IGNORE/AAWF.md or root AAWF.md, or append relative source paths. "
            "Or use --trace NAMES FILE..., --lines FILE:START-END or --find QUERY FILE... . Max 6 names, 12 files/ranges. "
            "No hidden paths or links. Use native search if unavailable."
        )
    sys.stdout.buffer.write(result)
