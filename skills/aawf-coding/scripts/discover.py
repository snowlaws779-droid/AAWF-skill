"""Read-only search in a trusted host's explicitly authorized, static public export.

Run the installed copy with Python -I -S and --public-snapshot. Supply the
unchanged task on stdin. Returns candidate excerpts, never a coverage claim.
"""
import sys

if __name__ == "__main__" and not (sys.flags.isolated and sys.flags.no_site):
    sys.exit("Run the trusted installation with python -I -S.")

import hashlib
import functools
import json
import math
import os
import re
import runpy
import stat
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
reader = runpy.run_path(str(HERE / "aawf.py"))
check_project = runpy.run_path(str(HERE / "setup_project.py"))["check_project"]
PROSE = reader["PLAIN_DOCUMENTS"]
plain_document = reader["plain_document"]
EXCLUDE = {"node_modules", "venv", "vendor", "dist", "build", "target", "__pycache__",
           "aawf-ignore", "aawf.md", "claude.md", "agents.md", "gemini.md"}
MAX_BYTES = 12 * 1024 * 1024
MAX_LINES = 250_000
MAX_ENTRIES = 12_000
SURVEY_BYTES = 4 * MAX_BYTES
SURVEY_LINES = 4 * MAX_LINES
MAX_PACKET = 12_288
EXTRA_BYTES = 2_048
FOLLOW_LIMIT = 20 * 1024
BRIEF_LIMIT = 10 * 1024
STOP = set("""
a an and are as at be by for from had has have how i if in into is it its of on or our
should that the their then this to was we what when where which who will with would you
your do does did can could give cite exact line lines number numbers answer
return only please checkout evidence each use using one first no yes true false
value values based source file files implementation
""".split())


WORD = re.compile(r"[^\W_]+")
CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])")


def terms(text):
    for word in WORD.findall(CAMEL.sub(" ", text).casefold()):
        if len(word) < 2 or len(word) > 64 or word in STOP:
            continue
        if len(word) > 4 and word.endswith("ies"):
            word = word[:-3] + "y"
        elif word.endswith(("shes", "ches", "xes")):
            word = word[:-2]
        elif len(word) > 3 and word.endswith("s") and not word.endswith(("ss","us")):
            word = word[:-1]
        if len(word) > 6 and word.endswith("ing"):
            word = word[:-3]
            if word[-1] == word[-2]:
                word = word[:-1]
        elif len(word) > 7 and word.endswith("ation"):
            word = word[:-5]
        elif len(word) > 5 and word.endswith("ate"):
            yield word[:-3]
            word = word[:-1]
        yield word


def paths(skipped):
    # Traverse ordinary directories only. Never expand globs or consult Git,
    # project ignore files, configuration, build scripts or package imports.
    pending = [Path(".")]
    count = 0
    while pending:
        directory = pending.pop()
        for path in directory.iterdir():
            count += 1
            if count > MAX_ENTRIES or len(path.parts) > 32:
                raise ValueError
            name = path.name.casefold()
            if (name.startswith(".") or name.rstrip(" .") in EXCLUDE or ":" in name
                    or not name.isprintable() or reader["private_name"](path)):
                skipped["excluded"] += 1
                continue
            try:
                info = reader["checked_stat"](path)
            except (OSError, ValueError):
                skipped["unsafe"] += 1
                continue
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
            elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                skipped["unsafe"] += 1
            elif path.suffix.lower() not in reader["EXTENSIONS"] and not plain_document(path):
                skipped["format"] += 1
            elif not 0 < info.st_size <= reader["FILE_LIMIT"]:
                skipped["size"] += 1
            else:
                yield path


def decoded_lines(raw):
    return raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n").split("\n")


def inventory(skipped=None, *, capture=None, large=False):
    check_project(Path.cwd())
    if skipped is None:
        skipped = Counter()
    sources = {}
    size = count = 0
    for path in sorted(paths(skipped)):
        file = reader["checked_file"](path, document=plain_document(path))
        initial = reader["checked_stat"](file)
        if initial.st_nlink != 1:
            raise ValueError
        with file.open("rb") as stream:
            raw = stream.read(reader["FILE_LIMIT"] + 1)
            opened = os.fstat(stream.fileno())
        final = reader["checked_stat"](file)
        for info in (opened, final):
            if (not os.path.samestat(initial, info) or info.st_size != len(raw)
                    or info.st_nlink != 1 or info.st_mtime_ns != initial.st_mtime_ns):
                raise ValueError
        size += len(raw)
        if size > (SURVEY_BYTES if large else MAX_BYTES) or len(raw) > reader["FILE_LIMIT"]:
            raise ValueError
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeError:
            skipped["nontext"] += 1
            continue
        if re.search(r"[\x00-\x08\x0b\x0e-\x1f\x7f]", text):
            skipped["nontext"] += 1
            continue
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        line_count = normalized.count("\n") + 1
        count += line_count
        if count > (SURVEY_LINES if large else MAX_LINES):
            raise ValueError
        digest = hashlib.sha256(raw).hexdigest()
        # Never keep a million Python strings alive while screening.
        # Retain exactly the bytes checked above. Do not reopen a shortlist.
        sources[path.as_posix()] = ((digest, raw, line_count) if large else (digest, normalized.split("\n")))
        if capture is not None and not large:
            capture[path.as_posix()] = raw
    return sources, size, count


def snapshot_id(sources):
    """Bind the result to all eligible files, even those outside the packet."""
    digest = hashlib.sha256(b"AAWF public snapshot v1\0")
    for path in sorted(sources):
        digest.update(path.encode("utf-8") + b"\0" + bytes.fromhex(sources[path][0]))
    return digest.hexdigest()


def rank(sources, task, count):
    # Output schema instructions are weak search terms. Still send the complete
    # request to the assistant, including every formatting requirement.
    subject = re.split(r"(?i)(?<=[.?!])\s+(?:return|reply|respond|output|format)\b[^.!?]{0,60}\b(?:json|markdown|csv|yaml|table)\b", task, maxsplit=1)[0]
    sequence = list(terms(subject))
    query = set(sequence)
    if not 2 <= len(query) <= 160:
        return []
    # Include joined spellings for identifiers written as compounds.
    compounds = {a+b for a,b in zip(sequence, sequence[1:]) if len(a) >= 3 and len(b) >= 3}
    query.update(compounds)
    docs = bool(re.search(r"\b(guide|guidance|editorial|handbook|documentation|manual|article|report|book)\b", subject, re.I))
    if not re.search(r"\b(runtime|implementation|constructor|executable|function)\b", subject, re.I):
        docs = docs or sum(plain_document(Path(p)) for p in sources) > len(sources) * .75
    @functools.lru_cache(maxsize=8192)
    def match(line):
        return query.intersection(terms(line))
    frequency = Counter()
    matches = defaultdict(dict)
    for path, (_, lines) in sources.items():
        for i, line in enumerate(lines):
            if not line.strip() or len(line) > 1400:
                continue
            hit = match(line)
            if hit:
                matches[path][i] = hit
                frequency.update(hit)
    if len(frequency) < 2:
        return []
    weights = {w: min(8, math.log(1 + count / n)) for w, n in frequency.items()}
    ranked = []
    defaults = re.search(r"\b(defaults?|constructor|options?|limits?|initial)\b", task, re.I)
    declaration = re.compile(r"^\s*(?:async )?(?:def|class|function|func|fn) ")
    for path, hits in matches.items():
        lines = sources[path][1]
        prose = plain_document(Path(path))
        factor = 1 if docs == prose else 0.35
        if re.search(r"(^|/)(tests?|testing|examples?|fixtures?|benchmarks?)(/|_)", path, re.I):
            factor *= 0.38
        names = set(terms(path))
        for i, words in hits.items():
            nearby = set().union(*(hits.get(j, ()) for j in range(i-4, i+5))) - words
            if len(frequency) < 4 and len(words | nearby) < 2:
                continue
            score = sum(weights[w] * (1.13 if w in names else 1) for w in sorted(words))
            score += 0.32 * sum(weights[w] for w in sorted(nearby))
            if not prose and lines[i].lstrip().startswith(("//", "*", "#")):
                score *= 0.55
            if not prose and re.search(r"=|:\s*[\d'\"]|\breturn\b", lines[i]):
                score *= 1.24
                if defaults and re.search(r"(?:=|:)\s*(?:[0-9]|True|False|true|false|None|null|['\"])", lines[i]):
                    score *= 1.65
                if defaults and any("def __init__(" in s or "constructor(" in s for s in lines[max(0,i-24):i]):
                    score *= 1.4
            if not prose and any(word.isdigit() for word in words):
                score *= 1.7
            if defaults and not prose and re.search(r"^\s*[\w'\".-]+\s*[:=]\s*[\d'\"]", lines[i]):
                score *= 1.7
            if prose and re.search(r"\d", lines[i]):
                score *= 1.12
                if names & query:
                    # Numeric ranges in a matching chapter often answer
                    # duration, budget and capacity questions directly.
                    score *= 1.3
                    if len(re.findall(r"\d+", lines[i])) >= 2 and names & nearby:
                        score *= 1.8
            if prose and lines[i].startswith("#"):
                score *= 1.65
            if not prose and declaration.match(lines[i]):
                score *= 1.45
                if words & set(terms(lines[i].split("(")[0])) and names & query:
                    score *= 1.9
                if re.search(r"\breturn\s+-?\d+\b", "\n".join(lines[i+1:i+20])):
                    score *= 1.9
                if re.search(r"\b(?:return|default|parameter|argument|constructor|function)\b", subject, re.I) and (
                        "return " in "\n".join(lines[i+1:i+10]) or
                        re.search(r"=\s*(?:\d|False|True)", " ".join(lines[i:i+3]))):
                    score *= 1.7
            if not prose and re.search(r"['\"][a-z_]+['\"],\s*-?\d+\b", lines[i]):
                score *= 2.7
            if not prose and re.search(r"\b(?:var|let|const)\s+\w+\s*=\s*\d+", lines[i]):
                score *= 1.65
            # Favor literal settings with matching names over incidental references.
            if defaults and not prose and re.search(r"=\s*(?:\d|True|False|true|false)\b", lines[i]):
                score *= 1.25
            if defaults and not prose and "=" in lines[i]:
                field = lines[i].split("=", 1)[0].split(":", 1)[0].strip()
                if re.fullmatch(r"\w+", field) and field.casefold().replace("_", "") in compounds:
                    score *= 1.4
            if defaults and not prose and re.match(r"""^\s*["'][^"']+["']\s*:\s*["']""", lines[i]):
                score *= 1.8
            ranked.append((score * factor, path, i, words))
    return sorted(ranked, key=lambda x: (-x[0], x[1], x[2]))[:500]


def select(sources, ranked):
    # Spread the budget over distinct aspects of the question. Merge overlap
    # only after selection so no merged span invents intervening line numbers.
    covered = Counter()
    picked = defaultdict(set)
    budget = MAX_PACKET - 512
    for _ in range(32):
        def utility(item):
            score, path, i, words = item
            novelty = sum(1 / (1 + covered[w]) for w in sorted(words)) / len(words)
            return score * (0.36 + 0.64 * novelty) / (1 + len(picked.get(path, ())) / 110)
        if not ranked:
            break
        best = max(ranked, key=utility)
        _, path, i, words = best
        lines = sources[path][1]
        radius = 2
        region = set(range(max(i-radius, 0), min(len(lines), i+radius+3)))
        if plain_document(Path(path)) and sum(len(lines[j]) for j in region) > 850:
            # Keep a whole paragraph and its immediate heading instead of
            # spending the budget on long neighboring paragraphs.
            if len(lines[i]) > 160:
                region = {i} | {j for j in region if j < i and lines[j].startswith("#")}
            else:
                region = {j for j in region if abs(j-i) <= 1 or not lines[j].strip()}
                if lines[i].startswith("#") and i+2 < len(lines):
                    region.add(i+2)
        if path.endswith(".py"):
            # Include executable branches of short functions, even when
            # only their signature or docstring matched the vocabulary.
            for start in range(i, max(-1, i-10), -1):
                if re.match(r"^\s*(?:async )?def ", lines[start]):
                    indent = len(lines[start]) - len(lines[start].lstrip())
                    end = next((j for j in range(start+1, min(len(lines), start+46))
                                if lines[j].strip() and len(lines[j])-len(lines[j].lstrip()) <= indent
                                and not lines[j].lstrip().startswith(")")), len(lines))
                    if i < end <= start+22:
                        region.update(range(start, end))
                    break
        # Never strand a matching Markdown heading at a window boundary.
        if path.lower().endswith(".md"):
            for j in sorted(region):
                if lines[j].startswith("#"):
                    following = next((k for k in range(j+1, min(len(lines), j+4))
                                      if lines[k].strip()), None)
                    if following and len(lines[following]) <= 600:
                        region.add(following)
        # Keep short structured initializers intact, including nested arrays.
        for start in range(i, max(-1, i-40), -1):
            if re.search(r"[:=]\s*\{\s*$", lines[start]):
                end = next((j for j in range(start+1, min(len(lines), start+50))
                            if re.match(r"^\s*}\s*[,;]?\s*$", lines[j])), None)
                if end and end >= i:
                    region.update(range(start, end+1))
                break
        cost = len(path.encode()) + 28 + sum(len(lines[j].encode()) + 5 for j in region - picked[path])
        if cost > budget:
            ranked.remove(best)
            continue
        budget -= cost
        picked[path].update(region)
        covered.update(words)
        ranked = [x for x in ranked if (x[1] != path or x[2] not in region)
                  and (plain_document(Path(path))
                       or sources[x[1]][1][x[2]].strip() != lines[i].strip())]
    # Resolve a few unique constant definitions from the selected passages.
    # Follow one hop only, within this same immutable inventory.
    symbols = set()
    for path, indices in picked.items():
        if not plain_document(Path(path)):
            for i in sorted(indices):
                symbols.update(re.findall(r"\b[A-Z][A-Z0-9_]{3,63}\b", sources[path][1][i]))
    definitions = defaultdict(list)
    if symbols:
        for path, (_, lines) in sources.items():
            if plain_document(Path(path)):
                continue
            for i, line in enumerate(lines):
                m = re.match(r"^\s*(?:export\s+)?(?:const\s+)?([A-Z][A-Z0-9_]{3,63})\s*(?::[^=]+)?=(?!=)", line)
                if m and m[1] in symbols:
                    definitions[m[1]].append((path, i))
    spans = []
    for locations in definitions.values():
        if len(locations) == 1:
            path, i = locations[0]
            line = sources[path][1][i]
            if i not in picked[path] and len(line) < 200:
                spans.append([path, i+1, [line]])
                if len(spans) == 6:
                    break
    for path, indices in picked.items():
        # Omit whitespace-only edges. Preserve indentation and original
        # numbers for every included line, including interior blank lines.
        lines = sources[path][1]
        indices = {i for i in indices if lines[i].strip() or
                   (i-1 in indices and i+1 in indices)}
        for i in sorted(indices):
            if i-1 not in indices:
                spans.append([path, i+1, []])
            spans[-1][2].append(sources[path][1][i])
    while spans and len(numbered(spans).encode()) > MAX_PACKET:
        spans.pop()
    return spans


def supplement(sources, spans, task):
    """Fill gaps in related numeric facts, parameter lists and constant uses."""
    chosen = defaultdict(set)
    for path, start, lines in spans:
        chosen[path].update(range(start-1, start-1+len(lines)))
    quantity = re.compile(r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten)\s+\w+s\b|\d", re.I)
    remaining = EXTRA_BYTES
    query = set(terms(task))
    candidates = []
    for path, indices in chosen.items():
        lines = sources[path][1]
        nearby = {j for i in indices for j in range(max(0, i-12), min(len(lines), i+13))}
        # A long signature can have widely separated parameter defaults. Include
        # requested parameters together when a selected window falls inside it.
        if path.endswith(".py") and "constructor" in query:
            for j in sorted({k for i in indices for k in range(max(0,i-64), i+1)}):
                if not lines[j].lstrip().startswith("def __init__("):
                    continue
                stop = next((k for k in range(j, min(len(lines), j+65))
                             if re.search(r"\)\s*(?:->[^:]+)?:\s*$", lines[k])), None)
                if stop is None or not indices.intersection(range(j, stop+1)):
                    continue
                for k in range(j, stop+1):
                    if k not in indices and len(lines[k]) < 180 and "=" in lines[k] and (
                            quantity.search(lines[k]) and query.intersection(terms(lines[k]))):
                        candidates.append((-5, path, k))
        # An assignment gives the value. A use site shows which operation it controls.
        if path.endswith(".py") and "default" in query:
            constants = set()
            for j in indices:
                m = re.match(r"^([A-Z][A-Z0-9_]{3,63})\b[^=]*=\s*\d", lines[j])
                if m and len(query.intersection(terms(m[1]))) >= 2:
                    constants.add(m[1])
            constants = {name for name in constants if sum(name in lines[j] for j in indices) <= 1}
            if constants:
                for k,line in enumerate(lines):
                    if k not in indices and len(line) < 180 and any(c in line for c in constants):
                        candidates.append((-4, path, k))
        for i in nearby - indices:
            line = lines[i]
            if not 1 <= len(line) <= 250 or not quantity.search(line):
                continue
            if not plain_document(Path(path)) and not re.search(r"[:=]|\breturn\b", line):
                continue
            hits = len(query.intersection(terms(line)))
            if hits >= 2:
                candidates.append((-hits, path, i))
    emitted = set()
    for _, path, i in sorted(candidates):
        if (path, i) in emitted:
            continue
        line = sources[path][1][i]
        extra = [path, i+1, [line]]
        cost = len(numbered([extra]).encode())
        if cost <= remaining:
            emitted.add((path, i))
            spans.append(extra)
            remaining -= cost
    # Some configurations spread literal defaults throughout one module.
    # Match the setting name, including common abbreviations, rather than
    # requiring all of those declarations to occur next to the first hit.
    query.update(short for long, short in (("maximum", "max"), ("minimum", "min"),
                                           ("parameter", "param")) if long in query)
    named = re.compile(r"""^\s*([A-Za-z_]\w*)\s*=\s*(?:-?\d|['"])""")
    setting = re.compile(r"""^\s*(?:\w+\(\s*)?["'](\w+)["']\s*[:,]\s*(?:-?\d|['"]|$)""")
    options = []
    for path, indices in chosen.items():
        lines = sources[path][1]
        prose = plain_document(Path(path))
        if prose:
            for j in indices:
                if j and j-1 not in indices and len(lines[j-1]) < 140 and query.intersection(terms(lines[j-1])):
                    options.append((-1, path, j-1))
            continue
        if "default" not in query or re.search(r"(^|/)(tests?|testing|examples?)(/|_)", path):
            continue
        for j, line in enumerate(lines):
            if j in indices or not 1 <= len(line) <= 200:
                continue
            match = named.match(line) or setting.match(line)
            if not match:
                continue
            numeric_next = j+1 < len(lines) and re.match(r"^\s*-?\d", lines[j+1])
            if line.rstrip().endswith(("',", '",')) and not numeric_next and "=" not in line:
                continue
            key = re.sub(r"\b(max|min)(?=[a-z])", r"\1_", match[1].lower().replace("_"," "))
            words = set(terms(key))
            hits = len(words & query)
            if hits == 1 and any(len(w)>=3 and any(q.startswith(w) for q in query) for w in words-query):
                hits += 1
            if not hits or (hits < 2 and not (match[1].isupper() and words <= query | {"time", "count"})):
                continue
            options.append((-hits, path, j))
            if numeric_next and line.rstrip().endswith(","):
                options.append((-hits, path, j+1))
    remaining = MAX_PACKET + EXTRA_BYTES - len(numbered(spans).encode())
    for _, path, i in sorted(options):
        if (path,i) not in emitted:
            extra = [path, i+1, [sources[path][1][i]]]
            cost = len(numbered([extra]).encode())
            if cost <= remaining:
                spans.append(extra)
                remaining -= cost
                emitted.add((path,i))
    return spans


def focus_defaults(spans, task):
    """Remove peripheral context for source default lookups only.

    Preserve whole decision blocks and original line numbers. If the user
    also wants examples, documentation or test behavior, keep the wide view.
    """
    if not re.search(r"\bdefaults?\b", task, re.I) or re.search(
            r"\b(test[s]?|examples?|docs|documentation|handbook|guide|manual|review|edit|modify)\b", task, re.I):
        return spans
    query = set(terms(task))
    result = []
    for path, start, lines in spans:
        if plain_document(Path(path)) or re.search(
                r"(^|/)(tests?|testing|docs?|examples?|fixtures?|benchmarks?)(/|_)", path, re.I):
            continue
        if len(lines) <= 2 or any(re.match(r"\s*(if|elif|else|switch|case|throw)\b", line)
                                  for line in lines):
            result.append([path, start, lines])
            continue
        # Keep the smallest contiguous span covering matches, including
        # immediately following literal values in multi-line declarations.
        matches = [i for i, line in enumerate(lines) if query.intersection(terms(line))
                   or re.match(r"\s*return\s+(?:-?\d|None|True|False|\{|\[)", line)]
        if not matches:
            continue
        left, right = matches[0], matches[-1]+1
        if right < len(lines) and re.match(r"\s*(?:-?\d|True|False|true|false|None|null)", lines[right]):
            right += 1
        if any(re.search(r"[:=]\s*[\[{]\s*$", line) for line in lines):
            left, right = 0, len(lines)
        result.append([path, start+left, lines[left:right]])
    return result if result and len(numbered(result).encode()) <= MAX_PACKET+EXTRA_BYTES else spans


def numbered(spans):
    return json.dumps([[path, "\n".join(f"{i} {line}" for i, line in enumerate(lines, start))]
                       for path, start, lines in spans], ensure_ascii=False, separators=(",", ":"))


def declaration_context(sources, spans, task):
    """Pair repeated Python setting values with their own class or signature."""
    import ast

    query = set(terms(task))
    for word, short in (("maximum", "max"), ("minimum", "min"), ("parameter", "param")):
        if word in query:
            query.add(short)
    chosen = defaultdict(set)
    for path, start, lines in spans:
        chosen[path].update(range(start, start+len(lines)))
    groups = []
    for path, seen in chosen.items():
        lines = sources[path][1]
        if not path.endswith(".py") or len(lines) > 14000 or any(len(line)>4096 for line in lines):
            continue
        try:
            tree = ast.parse("\n".join(lines))
        except (SyntaxError, RecursionError, ValueError):
            continue
        file_score = len(query.intersection(terms(path)))
        for item in tree.body:
            if isinstance(item, ast.ClassDef):
                hits = len(query.intersection(terms(item.name)))
                for node in item.body:
                    if not isinstance(node, (ast.Assign, ast.AnnAssign)) or node.end_lineno > node.lineno+2:
                        continue
                    target = node.target if isinstance(node, ast.AnnAssign) else node.targets[0]
                    if isinstance(target, ast.Name) and target.id == "default" and (hits or node.lineno in seen):
                        groups.append((-hits-5, path, item.lineno, node.lineno, node.end_lineno))
            elif isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                args = item.args
                positional = args.posonlyargs + args.args
                defaults = zip(positional[len(positional)-len(args.defaults):] + args.kwonlyargs,
                               args.defaults + args.kw_defaults)
                for arg, value in defaults:
                    if value is None or value.end_lineno > arg.lineno+2:
                        continue
                    hits = len(query.intersection(terms(arg.arg)))
                    if hits and (file_score or hits >= 2 or arg.lineno in seen):
                        groups.append((-hits-file_score, path, item.lineno, arg.lineno, value.end_lineno))
            elif isinstance(item, (ast.Assign, ast.AnnAssign)) and item.lineno == item.end_lineno:
                target = item.target if isinstance(item, ast.AnnAssign) else item.targets[0]
                if isinstance(target, ast.Name) and target.id.isupper() and not reader["private_name"](target.id):
                    hits = len(query.intersection(terms(target.id)))
                    if hits >= 2:
                        groups.append((-hits-4, path, item.lineno, item.lineno, item.lineno))
    remaining = MAX_PACKET + EXTRA_BYTES - len(numbered(spans).encode())
    for _, path, parent, first, last in sorted(groups):
        additions = sorted(({parent} | set(range(first, last+1))) - chosen[path])
        if not additions or any(len(sources[path][1][i-1]) > 240 for i in additions):
            continue
        extra = [[path, i, [sources[path][1][i-1]]] for i in additions]
        cost = len(numbered(extra).encode())
        if cost <= remaining:
            chosen[path].update(additions)
            spans.extend(extra)
            remaining -= cost
    return spans


def navigation(sources, snapshot, spans, leads, stats, role, related=()):
    """For clients that need a native read before editing, avoid paying twice.

    Ranges are *unread*, including any gaps inside them. A navigation hint
    gives no edit or access permission. No project text is emitted.
    """
    blocks = defaultdict(list)
    for path, first, lines in spans:
        blocks[path].append((first, first + len(lines) - 1))
    choices = []
    for path, ranges in blocks.items():
        merged = []
        for a, b in sorted(ranges):
            if merged and a <= merged[-1][1] + 5 and b - merged[-1][0] < 105:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, min(b, a + 104)])
        for j, (a, b) in enumerate(sorted(merged, key=lambda r: r[0] - r[1])):
            choices.append((j, path, a, b, role(path)))
    choices.extend((1, path, n, n, kind) for path, n, kind in leads)
    for left, a, right, b, _ in related[:4]:
        for p, n in ((left, a), (right, b)):
            if not any(path == p and x <= n <= y for _, path, x, y, _ in choices):
                choices.append((0, p, max(1, n-3), min(len(sources[p][1]), n+6), role(p)))
    picked = []
    result = {"partial": True, "files_searched": len(sources), "unread_ranges": picked}
    if stats["skipped"]:
        result["skipped"] = sorted(stats["skipped"])
    order = sorted(choices, key=lambda row: row[0])
    representatives = {}
    for row in order:
        representatives.setdefault(row[-1], row)
    for _, path, a, b, kind in list(representatives.values()) + order:
        if any(p == path and x <= b and a <= y for p, x, y, _ in picked):
            continue
        picked.append([path, a, b, kind])
        encoded = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
        if len(encoded.encode()) > 2400:
            picked.pop()
        if len(picked) == 12:
            break
    for link in related[:4]:
        left, a, right, b, _ = link
        if all(any(p == path and x <= n <= y for path, x, y, _ in picked)
               for p, n in ((left, a), (right, b))):
            updated = {**result, "related_locations": result.get("related_locations", []) + [link]}
            if len(json.dumps(updated, ensure_ascii=False, separators=(",", ":")).encode()) <= 2400:
                result = updated
    text = json.dumps(result, ensure_ascii=False, separators=(",", ":")) if picked else "[]"
    return {"spans": [], "data": "[]", "packet": text, "leads": [],
            "sha256": {p: sources[p][0] for p, *_ in picked}, "snapshot": snapshot,
            "stats": stats, "mode": "navigation"}


def packet(spans, leads, sources, skipped, limit=MAX_PACKET + EXTRA_BYTES, *, brief=False, headings=(), unread=None,
           search_limits=(), screened=None, name_check=None):
    """Group hits by path without filling holes. Leads are *not* excerpts."""
    selected = defaultdict(dict)
    for path, start, lines in spans:
        selected[path].update(enumerate(lines, start))
    excerpts = [[path, "\n".join(f"{i} {line}" for i, line in sorted(rows.items()))]
                for path, rows in selected.items()]
    output = {"partial": True, "files_searched": len(sources), "excerpts": excerpts}
    if screened is not None:
        output["files_screened"] = screened
    if search_limits:
        output["search_limits"] = search_limits
    if brief:
        output["purpose"] = "localized change"
        if name_check is not None:
            output["exact_name_in_searched_files"] = name_check
        covered = [p for p, rows in selected.items() if len(sources[p][1]) <= 40
                   and all(i in rows for i, row in enumerate(sources[p][1], 1) if row.strip())]
        if covered:
            output["all_nonblank_lines"] = sorted(covered)
        # Only claim a heading-only file if the final packet still shows it
        # in full. A smaller guide may have discarded one of its blocks.
        visible_headings = sorted(set(headings).intersection(covered))
        if visible_headings:
            output["headings_only"] = visible_headings
    if skipped:
        output["skipped"] = sorted(skipped)
    if unread:
        output["unread_ranges"] = unread
    while True:
        if leads:
            output["unread_matches"] = leads
        else:
            output.pop("unread_matches", None)
        text = json.dumps(output, ensure_ascii=False, separators=(",", ":"))
        if len(text.encode()) <= limit:
            return text, leads
        if not leads:
            # Never trade the coverage warning for a few more lines.
            return "", []
        leads = leads[:-1]


def guide(sources, snapshot, spans, leads, stats, parser, extra, choose, question):
    """Clients requiring an editor read can request one likely location.
    Never treat that range as read or allow it in the proposal preview.
    """
    skipped = stats["skipped"]
    # A file with a long relative path may not fit even as a location.
    def empty():
        return {"spans": [], "data": "[]", "packet": "[]", "leads": [], "sha256": {},
                "snapshot": snapshot, "stats": stats, "mode": "guide"}
    full, pending, heading_only, focus = choose(sources, spans, [], leads, question, parser, extra, BRIEF_LIMIT-650)
    if not focus:
        return empty()
    path, first, last = focus
    rows = sources[path][1]
    if len(rows) <= 180 and sum(map(len, rows)) <= 6300:
        a, z = 1, len(rows)
    else:
        a, z = max(1, first-3), min(len(rows), last+4)
    limit = 4096
    if z-a > 180 or len(path.encode()) > limit-320:
        return empty()
    primary = [path, a, z, parser["role"](path)]
    def covered(p, n):
        return p == path and a <= n <= z
    view = parser["Selection"](sources)
    deferred = []
    for p, start, block in full:
        indices = [j-1 for j in range(start, start+len(block)) if not covered(p, j)]
        if indices and not view.add(p, indices, limit-450-len(path.encode()), blank=True):
            deferred.append([p, indices[0]+1, parser["role"](p)])
    hints = []
    for p, n, kind in deferred + list(pending):
        if (not covered(p, n) and n-1 not in view.seen.get(p, ())
                and not any(k == p for k, _, _ in hints)):
            hints.append([p, n, kind])
    support = view.spans()
    while True:
        text, shown = packet(support, hints[:5], sources, skipped, limit,
                             brief=True, headings=heading_only, unread=[primary])
        if text and len(numbered(support).encode()) <= limit:
            break
        if not support:
            return empty()
        p, n, _ = support.pop()
        hints.append([p, n, parser["role"](p)])
    selected = {path, *(p for p, _, _ in support + shown)}
    return {"spans": support, "data": numbered(support), "packet": text, "leads": shown,
            "sha256": {p: sources[p][0] for p in sorted(selected)}, "snapshot": snapshot,
            "stats": stats, "mode": "guide"}


def discover(*, check=False, for_change=False, fingerprint=False, follow=False, brief=False, review=False,
             request=None, capture=None, large=False):
    if large and (not (review or check or fingerprint) or for_change or follow or brief):
        raise ValueError
    skipped = Counter()
    sources, size, count = inventory(skipped, capture=capture, large=large)
    snapshot = snapshot_id(sources)
    if fingerprint:
        return {"snapshot": snapshot, "files": len(sources), "skipped": dict(sorted(skipped.items()))}
    if check:
        raw = sys.stdin.buffer.read(67)
        if not re.fullmatch(rb"[0-9a-f]{64}(?:\r?\n)?", raw):
            raise ValueError
        expected = raw[:64]
        return {"status": "current" if snapshot.encode("ascii") == expected else "stale"}
    task = sys.stdin.buffer.read(8193) if request is None else request
    if not 0 < len(task) <= 8192:
        raise ValueError
    question = task.decode()
    related = []
    explore = runpy.run_path(str(HERE / "explore.py"), init_globals={"PROSE": tuple(sorted(PROSE))})
    # Hash all eligible files above, even editions deferred from ranking.
    # Disclose the narrower search scope, including when returning ranges.
    inventory_size = len(sources)
    editions = explore["language_editions"](sources, question)
    if editions:
        skipped["parallel_editions"] = len(editions)
        sources = {p: item for p, item in sources.items() if p not in editions}
        if capture is not None:
            for path in editions:
                capture.pop(path, None)
    if review:
        orient = runpy.run_path(str(HERE / "orientation.py"))
        screened = None
        if large:
            screen = runpy.run_path(str(HERE / "survey.py"))["shortlist"]
            chosen = screen(sources, question, explore, orient, MAX_BYTES, MAX_LINES)
            if len(chosen) < len(sources):
                screened = len(sources)
                skipped["shortlist"] = len(sources)-len(chosen)
            deep_bytes = sum(len(sources[p][1]) for p in chosen)
            if capture is not None:
                capture.update((p, sources[p][1]) for p in chosen)
            sources = {p: (sources[p][0], decoded_lines(sources[p][1])) for p in chosen}
        spans, leads, limits = orient["review"](sources, question, explore, FOLLOW_LIMIT-1200)
        stats = {"files": len(sources), "bytes": size, "lines": count, "skipped": dict(sorted(skipped.items()))}
        if limits:
            stats["search_limits"] = limits
        if inventory_size != len(sources):
            stats["inventory_files"] = inventory_size
        if large:
            stats["deep_bytes"] = deep_bytes
            stats["deep_lines"] = sum(len(lines) for _,lines in sources.values())
        while spans:
            text, selected = packet(spans, leads, sources, skipped, FOLLOW_LIMIT,
                                    search_limits=limits, screened=screened)
            if text and len(numbered(spans).encode()) <= FOLLOW_LIMIT:
                leads = selected
                break
            spans.pop()
        if not spans:
            text, leads = "[]", []
        return {"spans": spans, "data": numbered(spans), "sha256": {s[0]: sources[s[0]][0] for s in spans + leads},
                "packet": text, "leads": leads, "snapshot": snapshot, "stats": stats,
                "mode": "large" if large else "review"}
    # "By default" inside a behavior question is not a request for a list
    # of settings. A separate request for literal defaults still counts.
    settings = re.sub(r"\bby\s+default\b", "", question, flags=re.I)
    if ((re.search(r"\bdefaults\b|\b(?:literal|numeric|executable) assignments?\b", settings, re.I)
         or len(re.findall(r"\bdefault\b", settings, re.I)) > 1
         or re.search(r"\b(?:list|give|show|what (?:is|are)) (?:the )?default\b", settings, re.I))
            and not re.search(r"\b(conflicts?|precedence|exceptions?|tradeoffs?|alternatives?|"
                              r"discrepanc\w*|contradict\w*|alias(?:es)?|affect\w*)\b|"
                              r"\b(?:why|how)\s+(?:does|do|will|would|can|could)\b", question, re.I)):
        ranked = rank(sources, question, count)
        spans = supplement(sources, select(sources, ranked), question)
        spans = declaration_context(sources, focus_defaults(spans, question), question)
        leads = []
    else:
        units = runpy.run_path(str(HERE / "regions.py"))
        variants = runpy.run_path(str(HERE / "variants.py"))
        partners = runpy.run_path(str(HERE / "partners.py"))
        spans, leads = explore["explore"](sources, question, count, MAX_PACKET + EXTRA_BYTES,
                                         rank_units=units["rank_units"], flow=units["flow"],
                                         connections=units["connections"], partners=partners["collect"],
                                         related_locations=related, variants=variants["collect"])
    while spans and len(numbered(spans).encode()) > MAX_PACKET + EXTRA_BYTES:
        spans.pop()
    stats = {"files": len(sources), "bytes": size, "lines": count, "skipped": dict(sorted(skipped.items()))}
    if editions:
        stats["inventory_files"] = inventory_size
    if for_change and not brief:
        return navigation(sources, snapshot, spans, leads, stats, explore["role"], related)
    text = ""
    while spans:
        text, selected = packet(spans, leads, sources, skipped)
        if text:
            leads = selected
            break
        spans.pop()
    if brief:
        # Explicit alternative to a full investigation. Do not reduce the
        # ordinary or extended evidence modes, or change navigation grants.
        module = runpy.run_path(str(HERE / "brief.py"))
        choose = module["select"]
        extra = runpy.run_path(str(HERE / "surroundings.py"))
        if for_change:
            return guide(sources, snapshot, spans, leads, stats, explore, extra, choose, question)
        # Excerpts alone cannot prove absence. For a proposed new identifier
        # report a bounded, case-sensitive count across the searched inventory.
        # Do not interpret the count as a guarantee about dynamic names or
        # dependencies outside the inventory. Never include unverified hits.
        name = module["suggested_member"](explore["intent"](question)[0])
        name_check = None
        if name:
            identifier = re.compile(r"(?<![\w$])" + re.escape(name) + r"(?![\w$])")
            matches = sum(1 for _, lines in sources.values() for line in lines
                          if name in line and identifier.search(line))
            name_check = {"name":name, "case_sensitive_matching_lines":matches}
        limit = BRIEF_LIMIT - 650
        while spans:
            chosen, pending, empty, _ = choose(sources, spans, related, leads, question, explore, extra, limit)
            text, pending = packet(chosen, pending, sources, skipped, BRIEF_LIMIT, brief=True,
                                   headings=empty, name_check=name_check)
            if text and chosen and len(numbered(chosen).encode()) <= BRIEF_LIMIT:
                spans, leads = chosen, pending
                break
            if limit <= 4000 or not chosen:
                spans = []
                break
            limit -= 1800
        if not spans:
            text, leads = "[]", []
        return {"spans": spans, "data": numbered(spans), "sha256": {s[0]: sources[s[0]][0] for s in spans + leads},
                "packet": text, "leads": leads, "snapshot": snapshot, "stats": stats, "mode": "brief"}
    if not spans:
        text, leads = "[]", []
    elif follow:
        extend = runpy.run_path(str(HERE / "surroundings.py"))["extend"]
        # Leave room for the search scope even when there are no leads.
        more, seen = extend(sources, spans, question, explore, FOLLOW_LIMIT - 384)
        remaining = [lead for lead in leads if lead[1]-1 not in seen.get(lead[0], ())]
        richer, pending = packet(more, remaining, sources, skipped, FOLLOW_LIMIT)
        if (richer and len(numbered(more).encode()) <= FOLLOW_LIMIT
                and all(n in seen.get(p, ()) for p, start, block in spans
                        for n in range(start-1, start-1+len(block)))):
            spans, leads, text = more, pending, richer
    return {"spans": spans, "data": numbered(spans), "sha256": {s[0]: sources[s[0]][0] for s in spans + leads},
            "packet": text, "leads": leads, "snapshot": snapshot,
            "stats": stats}


def verify(*, large=False):
    """Replay locally. The host supplies the request, mode and original result.

    Never open paths, follow links or act on arguments in a receipt. Compare the
    complete result including omissions and locations. An exact replay says
    nothing about completeness, the original author or task authorization.
    """
    def unique(pairs):
        data = dict(pairs)
        if len(data) != len(pairs):
            raise ValueError
        return data

    def reject(_):
        raise ValueError

    raw = sys.stdin.buffer.read(524289)
    if len(raw) > 524288:
        raise ValueError
    data = json.loads(raw.decode("utf8"), object_pairs_hook=unique,
                      parse_float=reject, parse_constant=reject)
    if not isinstance(data, dict) or set(data) != {"mode", "request", "result"}:
        raise ValueError
    mode, task, receipt = data["mode"], data["request"], data["result"]
    if (mode not in ("evidence", "follow", "navigation", "brief", "guide", "review", "large")
            or large != (mode == "large") or not isinstance(task, str)
            or not 0 < len(task.encode()) <= 8192 or not isinstance(receipt, dict)
            or not isinstance(receipt.get("snapshot"), str)
            or not re.fullmatch(r"[a-f0-9]{64}", receipt["snapshot"])):
        raise ValueError
    fresh = discover(request=task.encode(), for_change=mode in ("navigation", "guide"),
                     follow=mode == "follow", brief=mode in ("brief", "guide"),
                     review=mode in ("review", "large"), large=large)
    if fresh["snapshot"] != receipt["snapshot"]:
        return {"status": "stale"}
    # A Python comparison alone would accept true in place of 1.
    if json.dumps(fresh, sort_keys=True) != json.dumps(receipt, sort_keys=True):
        return {"status": "mismatch"}
    packet = json.loads(fresh["packet"])
    lines = {(p, n) for p, first, block in fresh["spans"] for n in range(first, first+len(block))}
    unread = len(fresh["leads"]) + (len(packet.get("unread_ranges", [])) if packet else 0)
    return {"status": "verified", "mode": mode, "partial": True, "snapshot": fresh["snapshot"],
            "packet_sha256": hashlib.sha256(fresh["packet"].encode()).hexdigest(),
            "files_searched": fresh["stats"]["files"], "lines_read": len(lines), "unread": unread}


if __name__ == "__main__":
    if sys.argv[1:] not in (["--public-snapshot"], ["--public-snapshot", "--check"],
                            ["--public-snapshot", "--for-change"], ["--public-snapshot", "--fingerprint"],
                            ["--public-snapshot", "--follow"], ["--public-snapshot", "--brief"],
                            ["--public-snapshot", "--brief", "--for-change"],
                            ["--public-snapshot", "--review"],
                            ["--public-snapshot", "--large", "--review"],
                            ["--public-snapshot", "--large", "--check"],
                            ["--public-snapshot", "--large", "--fingerprint"],
                            ["--public-snapshot", "--large", "--verify"],
                            ["--public-snapshot", "--verify"]):
        sys.exit("Requires a static, authorized public export and --public-snapshot.")
    try:
        if sys.argv[-1] == "--verify":
            result = verify(large="--large" in sys.argv[1:])
        else:
            result = discover(check=sys.argv[-1] == "--check", for_change=sys.argv[-1] == "--for-change",
                              fingerprint=sys.argv[-1] == "--fingerprint", follow=sys.argv[-1] == "--follow",
                              brief="--brief" in sys.argv[1:], review=sys.argv[-1] == "--review",
                              large="--large" in sys.argv[1:])
    except (OSError, ValueError, RuntimeError):
        result = {"status": "unavailable"}
        if sys.argv[-1] != "--verify":
            result.update(spans=[], data="[]", packet="[]", leads=[], sha256={}, stats={})
    print(json.dumps(result, separators=(",", ":")))
