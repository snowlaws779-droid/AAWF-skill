"""Alternative project orientation from a static public snapshot.

The only inputs are the requested task and the already authorized text.
Match plain words, near spellings, example shapes, headings and signatures.
Every rank is a hint. Neither roles nor similar names establish behavior.
"""

from collections import Counter, defaultdict
from typing import NamedTuple
from functools import lru_cache
import math
import re
import runpy
from pathlib import Path
import unicodedata

# Separate the request from boilerplate. Keep words like "source", "value"
# and "code": a stop list for answers isn't a vocabulary for investigating a bug.
LIGHT = frozenset(
    """
a an and are as at be been being by can could do does did don down else for from
get give had has have he her here him his how if in into is it its make many
may me my need of on or our out over please put right same she should so some
such than that the their them then there these they this those to too us was
we were what when where which who why will with would you your about also want
actually after again change changes changing check checks update updates fix
implement implementation existing include including preserve keep without
work works working correctly currently still needs identify affect
affected might point using use used related necessary behavior behaviour
allow let sure instead only something other like own several very
two both just all thing go any first simple but while
keeping making leaving leave every now much little able
""".split()
)
WORD = re.compile(r"[^\W_]+")
SPLIT = re.compile(
    r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])"
    r"|(?<=[^\W\d_])(?=\d)|(?<=\d)(?=[^\W\d_])"
)
NUMBER = re.compile(r"(?<![\w:])(?:\d{1,4}[:/.,-]){1,3}\d{1,4}(?:\s?[ap]m)?(?!\w)", re.I)
CHECK = re.compile(r"""^\s*(?:it|test|describe|context|suite|specify)\s*\(\s*["'](.{2,135}?)["']""")
PY = re.compile(r"^\s*(?:async\s+)?(?:def|class)\s+([^\W\d]\w*)")
MAX_ROW = 1536
MAX_TOKENS = 120
WIDTH = 6
PARTS = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+")
DIGIT = re.compile(r"\d")
DATED = re.compile(
    r"(?:^|[/_. -])(?:archive[ds]?|(?:annual|quarterly|monthly)[-_. ]report|"
    r"meeting[-_. ](?:notes|minutes)|minutes|retro(?:spective)?|(?:19|20)\d\d)(?:$|[/_. -])",
    re.I,
)
CHRONO = re.compile(
    r"\b(?:earlier|history|historical|previous|meeting|minutes|(?:19|20)\d\d|"
    r"quarterly|timeline|annual|retrospective|archiv\w*)\b",
    re.I,
)
GENERATED = re.compile(
    r"\b(?:generat\w*|render\w*|print\w*|export\w*)\W+(?:\w+\W+){0,2}"
    r"(?:docs?|help|page|report|manual|guide|table|summary|message|file)\b",
    re.I,
)


def preference(task, sources, parser):
    if GENERATED.search(task) and any(parser["role"](p) == "code" for p in sources):
        return "code"
    return parser["preference"](task, sources)


@lru_cache(maxsize=8192)
def stem(w):
    if len(w) > 4 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 4 and w.endswith(("shes", "ches", "xes", "sses")):
        w = w[:-2]
    elif len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is", "ous")):
        w = w[:-1]
    for suffix in ("ational", "ation", "tion", "able", "ible", "ing", "ion", "ed", "er", "or", "ly", "al"):
        if len(w) >= len(suffix) + 4 and w.endswith(suffix):
            # Preserve the t of activation and production.
            root = w[: -len(suffix)]
            if suffix in ("ation", "tion", "ational"):
                root = w[: w.rfind("tion") + 1]
            if suffix == "ion" and root.endswith("rs"):
                root = root[:-1] + "t"
            if root[-2:] in ("tt", "pp", "gg", "dd", "nn", "mm", "bb"):
                root = root[:-1]
            w = root
            break
    return w[:-1] if len(w) > 4 and w.endswith("e") else w


@lru_cache(maxsize=8192)
def _tokens(text):
    simple = text.isascii()
    if simple:
        clean = text
        tokens = PARTS.findall(text)
    else:
        clean = unicodedata.normalize("NFKC", text)
        tokens = WORD.findall(SPLIT.sub(" ", clean).casefold())
    result = []
    for token in tokens:
        value = token.casefold() if simple else token
        if 1 < len(value) <= 60 and value not in LIGHT:
            result.append(stem(value))
    # Preserve the shape of sample dates, version strings, times and decimals.
    # Literal values and original symbols are always shown as written.
    if DIGIT.search(text) if simple else any(c.isdigit() for c in text):
        for m in NUMBER.finditer(clean):
            result.append("~" + re.sub(r"\d+", "#", "".join(m[0].split()).casefold()))
    return tuple(result)


def vocabulary(text):
    # One invocation, bounded memory. Avoid retaining long or unique rows.
    return _tokens(text) if len(text) <= 180 else _tokens.__wrapped__(text)


def heading(line, path, role, parser):
    if not line or len(line) > 440:
        return ""
    if role == "text":
        return line if parser["HEADING"].match(line) else ""
    if role == "test":
        label = CHECK.match(line)
        if label:
            return label[1]
    if path.endswith((".py", ".pyi")):
        name = PY.match(line)
        return name[1] if name else ""
    if line.rstrip().endswith(("{", "(", ":", "=>")):
        return parser["method_name"](line) or ""
    m = parser["DECL"].match(line)
    return m[1] if m else ""


class Passage(NamedTuple):
    score: float
    path: str
    start: int
    end: int
    words: int
    anchor: int
    positions: tuple[int, ...]
    center: int


def bits(mask):
    """Yield the indexes of the set bits, in ascending order."""
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def sample(items, limits):
    """Keep real words or adjacent pairs, including a late constraint.

    Repetition should not use up the vocabulary. For very long requests
    also keep a uniform sample from the middle, with no invented pairs.
    """
    unique = list(dict.fromkeys(items))
    if len(unique) <= MAX_TOKENS:
        return sorted(unique)
    limits.add("request_terms")
    edge = MAX_TOKENS // 3
    middle = unique[edge:-edge]
    return sorted(unique[:edge] + [middle[i * len(middle) // edge] for i in range(edge)] + unique[-edge:])


def matches(sources, task, parser, limits):
    """Rank overlapping windows of lines. Keep only compact bit sets for
    terms and adjacent word pairs, even when every line contains both.
    Their weights are unknown until document frequency has been counted.
    """
    seq = vocabulary(parser["intent"](task)[0])
    words = sample(seq, limits)
    wanted = set(words)
    pairs = sample(((a, b) for a, b in zip(seq, seq[1:]) if a != b and a in wanted and b in wanted), limits)
    word_bits = {word: 1 << i for i, word in enumerate(words)}
    pair_bits = {pair: 1 << i for i, pair in enumerate(pairs)}
    adjacent = set(pairs)
    df = Counter()
    paths, windows = {}, []

    @lru_cache(maxsize=2048)
    def identify(parts):
        here = wanted.intersection(parts)
        if not here:
            return (), 0, 0
        neighbors = adjacent.intersection(zip(parts, parts[1:])) if len(parts) > 1 else ()
        return tuple(here), sum(word_bits[t] for t in here), sum(pair_bits[p] for p in neighbors)

    for path in sorted(sources):
        role = parser["role"](path)
        rows = sources[path][1]
        path_terms = wanted.intersection(vocabulary(path))
        hits, counts = [], Counter()
        anchor = titles = 0
        labels = []
        for i, row in enumerate(rows):
            if len(row) > MAX_ROW:
                limits.add("long_lines")
            if not wanted:
                continue
            cut = row[:MAX_ROW]
            label = heading(cut, path, role, parser)
            if label:
                titles = sum(word_bits[t] for t in wanted.intersection(vocabulary(label)))
                anchor = i
                if titles:
                    labels.append((anchor, titles))
            parts = vocabulary(cut)
            if not wanted.isdisjoint(parts):
                here, present, linked = identify(parts) if len(cut) <= 180 else identify.__wrapped__(parts)
                counts.update(here)
                hits.append((i, present, linked))
            if (i + 1) % WIDTH and i + 1 < len(rows):
                continue
            boundary = max(0, i + 1 - 2 * WIDTH)
            hits = [t for t in hits if t[0] >= boundary]
            labels = [t for t in labels if t[0] >= boundary]
            if hits:
                found = phrases = 0
                for _, present, linked in hits:
                    found |= present
                    phrases |= linked
                df.update(bits(found))
                head, topic = max(labels, key=lambda t: t[1].bit_count(), default=(anchor, titles))
                if i - head > 96:
                    topic = 0
                windows.append((path, boundary, i + 1, found, topic, head, phrases, tuple(hits)))
        if counts or path_terms:
            paths[path] = (counts, path_terms)
    weights = {w: 1 + math.log((len(windows) + 1) / (df[i] + 1)) for i, w in enumerate(words)}
    word_values = [weights[t] for t in words]
    pair_values = [weights[x] + weights[y] for x, y in pairs]

    @lru_cache(maxsize=4096)
    def value(mask):
        return math.fsum(word_values[i] for i in bits(mask))

    @lru_cache(maxsize=1024)
    def pair_value(mask):
        return math.fsum(pair_values[i] for i in bits(mask))

    file_scores = {}
    title_scores = {}
    for path, (counts, title) in paths.items():
        size = len(sources[path][1])
        local = title_scores[path] = math.fsum(weights[t] for t in title)
        full = math.fsum(weights[t] * n / (n + 1 + size / 400) for t, n in counts.items())
        file_scores[path] = local * 1.7 + full
    ranked = []
    for path, a, b, found, titles, anchor, phrases, hits in windows:
        score = (
            value(found)
            + (1.36 if parser["role"](path) == "text" else 0.66) * value(titles)
            + 0.7 * title_scores[path]
        )
        score += 0.44 * max(value(t) for _, t, _ in hits)
        score += 0.55 * pair_value(phrases)
        center = min(hits, key=lambda t: (-(value(t[1]) + 4 * t[2].bit_count()), t[0]))[0]
        ranked.append(Passage(score, path, a, b, found, anchor, tuple(h[0] for h in hits), center))
    ranked.sort(key=lambda r: (-r.score, r.path, r.start))
    return file_scores, ranked, weights, value


def family(path):
    name = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return tuple(
        t
        for t in vocabulary(name)
        if t not in {"spec", "test", "benchmark", "bench", "example", "main", "index", "init"}
    )


def files(fs, windows, preferred, parser):
    best = {}
    for window in windows:
        best.setdefault(window.path, window.score)
    merged = {}
    for p, v in fs.items():
        role = parser["role"](p)
        weight = 1.0 if preferred == role else 0.84 if role == "test" else 0.64
        if parser["HISTORY"].search(p):
            weight *= 0.34
        if p.lower().endswith((".pyi", ".d.ts")):
            weight *= 0.54
        merged[p] = (best.get(p, 0) + v * 0.75) * weight
    companions = {}
    candidates = sorted(merged, key=lambda p: (-merged[p], p))[:120]
    by_name = {p: family(p) for p in candidates}
    if preferred == "code":
        for p in candidates:
            form = by_name[p]
            if not form or parser["role"](p) not in ("test", "code"):
                continue
            votes = []
            for candidate in candidates:
                if p == candidate or not by_name[candidate]:
                    continue
                peer = by_name[candidate]
                if parser["role"](candidate) == "text":
                    continue
                weight = 0
                if form == peer and parser["role"](candidate) != parser["role"](p):
                    weight = 0.52
                elif peer[-1] == form[-1] and form != peer and len(form[-1]) > 3:
                    weight = 0.2
                if weight:
                    votes.append(weight * merged[candidate])
            companions[p] = min(merged[p] * 0.8, math.fsum(sorted(votes, reverse=True)[:3]))
    return {p: 0.75 * v + 0.25 * (v + companions.get(p, 0)) for p, v in merged.items()}


def prioritize(sources, task, parser, limits, translations=()):
    fs, windows, weights, value = matches(sources, task, parser, limits)
    preferred = preference(task, sources, parser)
    scores = files(fs, windows, preferred, parser)
    candidates = defaultdict(list)
    for window in windows:
        top = candidates[window.path]
        if len(top) < 8 and not any(max(window.start, r.start) + 2 < min(window.end, r.end) for r in top):
            top.append(window)
    historical = CHRONO.search(task)

    def grade(path):
        main = scores[path]
        if path in translations:
            main *= 0.12
        if not historical and DATED.search(path):
            main *= 0.39
        return main

    paths = sorted(candidates, key=lambda k: (-grade(k), k))[:48]
    if not paths:
        return [], weights, []
    selected = []
    roles = Counter()
    covered = 0
    while paths and len(selected) < 16:

        def priority(p, covered=covered):
            kind = parser["role"](p)
            seen = roles[kind]
            penalty = min(0.6, seen * (0.12 if kind == preferred else 0.23))
            fresh = candidates[p][0].words & ~covered
            bonus = value(fresh)
            return -((grade(p) + 0.55 * bonus) / (1 + penalty)), p

        path = min(paths, key=priority)
        paths.remove(path)
        roles[parser["role"](path)] += 1
        covered |= candidates[path][0].words
        selected.append(path)
    # Preserve a few independent places to investigate even when every
    # shortlisted file fits. These remain unread, never implicit edits.
    return [candidates[p] for p in selected], weights, [candidates[p][0] for p in paths[:6]]


def fill(view, ceiling, max_gap=14):
    gaps = []
    for path, seen in view.seen.items():
        positions = sorted(seen)
        for a, b in zip(positions, positions[1:]):
            if 1 < b - a <= max_gap:
                gaps.append((b - a, path, a, b))
    for size, path, a, b in sorted(gaps):
        view.add(path, range(a + 1, b), ceiling, blank=True)


OUTCOME = re.compile(r"^\s*(?:return|yield|raise|throw|panic|break|continue|reject|fail)\b")
GUARD = re.compile(r"\b(?:if|else|case|for|catch|except|try|when|unless|switch|match)\b")


def complete(view, parser, ceiling):
    """Do not leave the nearby result of a visible conditional just off screen."""
    choices = []
    for path, seen in view.seen.items():
        if parser["role"](path) != "code":
            continue
        lines = view.sources[path][1]
        for n in sorted(seen):
            if n + 1 in seen or n - 1 not in seen:
                continue
            guard = any(GUARD.search(lines[i][:500]) for i in range(max(0, n - 8), n + 1) if i in seen)
            for i in range(n + 1, min(n + 8, len(lines))):
                line = lines[i]
                if heading(line[:MAX_ROW], path, "code", parser):
                    break
                if OUTCOME.match(line):
                    # An early return can be immediately followed by the
                    # ordinary outcome. Keep both sides of that short branch.
                    end = i
                    if guard and not path.endswith((".py", ".pyi")):
                        for j in range(i + 1, min(len(lines), i + 5)):
                            if heading(lines[j][:MAX_ROW], path, "code", parser):
                                break
                            if OUTCOME.match(lines[j]):
                                end = j
                                break
                    choices.append((not guard, i - n, path, n, end))
                    break
    for _, _, path, n, i in sorted(choices):
        view.add(path, range(n + 1, i + 1), ceiling, blank=True)


IMPORT = re.compile(
    r"^\s*(?:(?:from|import|using|use|require|include)\s+|(?:__all__|module\.exports)\s*=|export\s*\{)"
)
RULE = re.compile(
    r"\b(?:unless|without|except|must|prohibited|restricted|obligatory|never|requires?|"
    r"no longer|only if|not allowed|do not|don['’]t|instead of|updated?|approved?|"
    r"not (?:for|to|on|before|after|eligible|essential|permitted|accepted|available)|"
    r"cannot|disallowed|forbidden|supersede[ds]?)\b",
    re.I,
)
LINK = re.compile(r"(?<!!)\[([^\]\n]{1,120})\]\(([^()\s#?]{1,180})(?:#[^)\n]*)?\)")


def origins(view, parser, ceiling):
    for path, seen in list(view.seen.items()):
        if parser["role"](path) != "code" or not seen or min(seen) > 48:
            continue
        lines = view.sources[path][1]
        take = set()
        for i, row in enumerate(lines[: min(seen)]):
            if IMPORT.match(row):
                take.add(i)
                if row.rstrip().endswith(("(", "{", "[")):
                    for n in range(i + 1, min(len(lines), i + 9)):
                        take.add(n)
                        if lines[n].strip().startswith(("]", ")", "}")):
                            break
        if take:
            view.add(path, take, min(view.used + 410, ceiling))


SEPARATOR = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*\|\s*:?-{2,}:?")


def tables(view, parser, ceiling):
    """Complete tables reached by any route, including a later exception.

    A table can contain the only exception to an otherwise general rule.
    Never treat a bounded run as evidence that the entire table is present.
    """
    partial = False
    for path, seen in view.seen.items():
        if parser["role"](path) != "text":
            continue
        rows = view.sources[path][1]
        done = -1
        for n in sorted(seen):
            if n <= done or "|" not in rows[n]:
                continue
            left = right = n
            while n - left < 240 and left > 0 and "|" in rows[left - 1]:
                left -= 1
            while right - n < 48 and right + 1 < len(rows) and "|" in rows[right + 1]:
                right += 1
            done = right
            if right - left < 2:
                continue
            if rows[n].count("|") < 2 and not SEPARATOR.match(rows[left + 1][:MAX_ROW]):
                continue
            # Keep header and separator when even a small table does not fit.
            if right - left < 48:
                view.add(
                    path, range(max(0, left - 2), right + 1), min(ceiling, view.used + 3600), blank=True
                )
            if n - left < 240 and SEPARATOR.match(rows[left + 1][:MAX_ROW]):
                view.add(path, (left, left + 1), min(ceiling, view.used + 600), blank=True)
            if n - left >= 240 or right - n >= 48 or any(i not in seen for i in range(left, right + 1)):
                partial = True
    return partial


RESTRICTION = re.compile(
    r"\b(?:only|alone|sole(?:ly)?|always|exclusively|must|never|prohibited|cannot|restricted|"
    r"require[ds]?|forbidden|unavailable|not allowed|not permitted|no one|everyone)\b",
    re.I,
)
EXCEPTION = re.compile(
    r"\b(?:can|may|might|allowed|unless|except|waiv\w*|also|however|permit\w*|sometimes|"
    r"eligible|including|otherwise|available|grants?|provides?|gives?)\b",
    re.I,
)
TAG = re.compile(r"\b([A-Z][A-Z0-9]{1,9})s?\b")


def counterpoints(view, readers, weights, parser, ceiling):
    """Pair a rule with a more distant qualification of the same phrase.

    This is only a way to select evidence. It cannot determine which rule
    applies. Require the original passage to remain visible as well.
    """
    choices = []
    tags = Counter()
    for priority, (path, seen) in enumerate(readers[:6]):
        rows = view.sources[path][1]
        near = {j for i in seen for j in range(max(0, i - 3), min(len(rows), i + 4))}
        anchors = {}
        for n in sorted(near):
            s = rows[n][:MAX_ROW]
            if n in seen:
                tags.update(sorted(set(TAG.findall(s))))
            if not RESTRICTION.search(s):
                continue
            words = vocabulary(LINK.sub(r"\1", s))[:80]
            for a, b in zip(words, words[1:]):
                if min(len(a), len(b)) < 3 or a == b:
                    continue
                if a in weights or b in weights:
                    anchors.setdefault((a, b), n)
        if not anchors:
            continue
        at = -1
        for i, row in enumerate(rows[:4000]):
            clipped = row[:MAX_ROW]
            if parser["HEADING"].match(clipped):
                at = i
            if i in near or not EXCEPTION.search(clipped):
                continue
            terms = vocabulary(LINK.sub(r"\1", clipped))[:100]
            for phrase in sorted(anchors.keys() & set(zip(terms, terms[1:]))):
                n = anchors[phrase]
                if abs(i - n) < 9:
                    continue
                strength = math.fsum(weights[t] for t in phrase if t in weights)
                if RESTRICTION.search(clipped):
                    strength *= 0.75
                choices.append((-strength / (1 + priority), path, n, i, at))
                break
    used = set()
    for _, path, n, i, at in sorted(choices):
        if path in used:
            continue
        chosen = {n, i}
        if 0 <= i - at <= 12:
            chosen.add(at)
        if view.add(path, chosen, min(view.used + 1540, ceiling), blank=True):
            used.add(path)
        if len(used) >= 2:
            break
    # A recurring acronym introduced by the lead document can connect an
    # unrelated-looking procedure to the question. Match the literal acronym
    # in a second selected document and at least one request term on that line.
    repeated = {tag for tag, count in tags.most_common(6) if count >= 3 and len(tag) >= 3}
    if not repeated:
        return
    links = []
    for path, seen in readers[:6]:
        if any(repeated.intersection(TAG.findall(view.sources[path][1][n][:MAX_ROW])) for n in seen):
            continue
        for i, row in enumerate(view.sources[path][1][:3000]):
            s = row[:MAX_ROW]
            if not repeated.intersection(TAG.findall(s)):
                continue
            hits = weights.keys() & vocabulary(s)
            if hits:
                score = math.fsum(weights[t] for t in hits)
                links.append((-score, path, i))
    for _, path, i in sorted(links)[:6]:
        limit = min(ceiling, view.used + 1160)
        if view.add(path, range(i - 2, i + 3), limit, blank=True) or view.add(path, [i], limit):
            break


def provisions(view, weights, parser, ceiling):
    readers = [(p, pos) for p, pos in view.seen.items() if parser["role"](p) == "text"]
    counterpoints(view, readers, weights, parser, min(ceiling, view.used + 2850))
    links = defaultdict(set)
    for p, positions in readers[:7]:
        lines = view.sources[p][1]
        for n in sorted(positions):
            raw = lines[n]
            for _, target in LINK.findall(raw[:MAX_ROW]):
                if ":" not in target:
                    links[target.rsplit("/", 1)[-1].casefold()].add(p)
    # Test the advice against other sections. An exception can use a
    # shorter version of a term than the passage it qualifies.
    contrasts = []
    for path, positions in readers[:8]:
        lines = view.sources[path][1]
        topic = set(vocabulary(path)) & weights.keys()
        at = -1
        label = set()
        for i, row in enumerate(lines[:4000]):
            if parser["HEADING"].match(row[:MAX_ROW]):
                at = i
                label = set(vocabulary(row[:MAX_ROW])) & weights.keys()
            if i in positions or not RULE.search(row[:MAX_ROW]):
                continue
            focus = set(vocabulary(row[:MAX_ROW])) & weights.keys()
            if (
                focus
                and len(focus | topic | label) >= 2
                or label
                and 0 < i - at <= 18
                and re.search(
                    r"\b(?:not eligible|not essential|not permitted|unless|must not|cannot)\b", row, re.I
                )
            ):
                score = math.fsum(weights[t] for t in focus | topic)
                if 0 <= i - at <= 24:
                    score += 1.6 * math.fsum(weights[t] for t in label & focus)
                    if at in positions:
                        score += 1.45 * math.fsum(weights[t] for t in label)
                if re.search(
                    r"\b(?:never|unless|except|instead|only|don['’]t|do not|must not|prohibited|not eligible|not essential)\b",
                    row,
                    re.I,
                ):
                    score += 6
                if re.search(
                    r"\b(?:never|unless|don['’]t|do not|must not|not eligible|not essential)\b", row, re.I
                ):
                    score += 6
                contrasts.append((-score, path, i, at))
    used = set()
    per_path = Counter()
    for score, p, i, at in sorted(contrasts):
        rows = set(range(i - 2, i + 3))
        if 0 <= i - at <= 24:
            rows.add(at)
        if (p, at) not in used and per_path[p] < 2:
            for chosen in (rows, {i, at} if 0 <= i - at <= 24 else {i}, {i}):
                if view.add(p, chosen, min(view.used + 980, ceiling), blank=True):
                    used.add((p, at))
                    per_path[p] += 1
                    break
        if len(used) >= 5:
            break
    for p in sorted(view.sources):
        if p in view.seen or parser["role"](p) != "text":
            continue
        key = p.rsplit("/", 1)[-1].casefold()
        if key in links and set(vocabulary(p)).intersection(weights):
            view.add(p, range(min(14, len(view.sources[p][1]))), min(view.used + 640, ceiling), blank=True)


def distinct_topics(view, weights, parser, task, ceiling, limits):
    """Seek one more source addressing a distinctive phrase. A paragraph
    with many common matches may crowd out the named topic entirely."""
    topics = {
        stem(w.casefold())
        for w in WORD.findall(task)
        if 10 <= len(w) <= 60 or (w.isupper() and 2 <= len(w) <= 8)
    }
    topics.intersection_update(weights)
    if not topics or view.used + 120 > ceiling:
        return
    already = set()
    for p, seen in view.seen.items():
        for n in seen:
            already.update(topics.intersection(vocabulary(view.sources[p][1][n][:MAX_ROW])))
    topics.difference_update(already)
    if not topics:
        return
    preferred = tuple(t[:6] for t in sorted(topics, key=lambda t: (-weights[t], t))[:5])
    matches = []
    historical = CHRONO.search(task)
    for p, (_, rows) in sorted(view.sources.items()):
        if parser["role"](p) != "text" or (not historical and DATED.search(p)):
            continue
        for n, row in enumerate(rows):
            folded = row[:MAX_ROW].casefold()
            if not any(t in folded for t in preferred):
                continue
            terms = topics.intersection(vocabulary(row[:MAX_ROW]))
            if not terms:
                continue
            if len(matches) >= 4096:
                limits.add("extra_topics")
                break
            near = rows[max(0, n - 4) : n + 8]
            words = set(vocabulary(" ".join(r[:320] for r in near))) & weights.keys()
            score = math.fsum(weights[t] for t in words)
            if parser["HEADING"].match(row[:MAX_ROW]):
                score += 8
            matches.append((-score, p, n, terms))
        if "extra_topics" in limits:
            break
    for _, p, n, terms in sorted(matches, key=lambda r: r[:3]):
        if not topics.isdisjoint(terms):
            for left, right in ((5, 12), (3, 4), (2, 1), (0, 1)):
                if view.add(p, range(n - left, n + right), min(view.used + 1850, ceiling), blank=True):
                    topics -= terms
                    break
        if not topics or view.used + 120 > ceiling:
            break


REVISIONS = re.compile(
    r"\b(?:renam\w*|terminolog\w*|consistently|throughout|everywhere|"
    r"replace all|every occurrence|all references|change all|across the (?:guide|book|manual))\b",
    re.I,
)


def repetitions(view, groups, task, parser, weights, ceiling, limits):
    """For terminology changes, find dispersed instances of a shared phrase.

    Cover exact source lines before filling adjacent paragraphs. A hit in a
    footnote or image caption may matter as much as one in the introduction.
    This is a first read only, never an instruction to replace every match.
    """
    terms = vocabulary(parser["intent"](task)[0])
    pairs = {(a, b) for a, b in zip(terms, terms[1:]) if a != b and min(len(a), len(b)) >= 3}
    if not pairs:
        return
    found = defaultdict(list)
    budget = 35000
    for group in groups:
        path = group[0].path
        if parser["role"](path) != "text" or (not CHRONO.search(task) and DATED.search(path)):
            continue
        for n, row in enumerate(view.sources[path][1]):
            if not budget:
                limits.add("phrases")
                break
            budget -= 1
            parts = vocabulary(row[:MAX_ROW])
            matches = pairs.intersection(zip(parts, parts[1:]))
            for k in sorted(matches):
                if len(found[k]) < 192:
                    found[k].append((path, n))
                else:
                    limits.add("phrases")

    def merit(pair):
        # A frequent phrase wins over a generic task word.
        hits = found[pair]
        return -(weights.get(pair[0], 0) + weights.get(pair[1], 0)) * math.log(1 + len(hits)), pair

    for k in sorted(found, key=merit)[:2]:
        if len(found[k]) < 3:
            continue
        places = found[k]
        for extent in (0, 1, 2):
            for p, i in places:
                view.add(p, range(i - extent, i + extent + 1), min(view.used + 620, ceiling), blank=True)


def review(sources, task, parser, ceiling):
    limits = set()
    code = preference(task, sources, parser) == "code"
    editions = parser["language_editions"](sources, task, include_suffixes=True) if not code else set()
    groups, weights, alternatives = prioritize(sources, task, parser, limits, editions)
    view = parser["Selection"](sources)
    if not weights:
        return [], [], sorted(limits)
    places = []
    if code:
        other = runpy.run_path(str(Path(__file__).with_name("parallel_cases.py")))
        places.extend(
            other["analogues"](view, task, weights, parser, vocabulary, ceiling * 30 // 100, limits)
        )
        other["junctions"](view, groups, weights, parser, vocabulary, ceiling * 32 // 100, limits)
        cross = runpy.run_path(str(Path(__file__).with_name("links.py")))
        if not cross["adapter"](view, task, groups, parser, weights, vocabulary, ceiling * 43 // 100):
            cross["connections"](
                view, weights, parser, vocabulary, min(view.used + 7600, ceiling * 40 // 100)
            )
        hits_by_path = {g[0].path: {n for row in g[:3] for n in range(row.start, row.end)} for g in groups}
        ranked, hops = cross["bridges"](sources, hits_by_path, weights, parser, vocabulary, limits)
        cross["go_context"](view, ranked, weights, vocabulary, parser, ceiling * 68 // 100)
        places.extend(
            cross["add_bodies"](
                sources, view, ranked, hops, min(ceiling * 48 // 100, view.used + ceiling * 36 // 100)
            )
        )
        other["decisions"](
            view, groups, weights, parser, vocabulary, min(ceiling * 54 // 100, view.used + 2750)
        )
        cross["private_branches"](
            view, groups, parser, weights, vocabulary, min(ceiling * 72 // 100, view.used + 5250)
        )
        cross["related_choices"](
            view,
            task,
            groups,
            ranked,
            weights,
            parser,
            vocabulary,
            min(ceiling * 71 // 100, view.used + 3860),
        )
        cross["enclose"](
            view, groups, weights, parser, vocabulary, min(ceiling * 60 // 100, view.used + 2300)
        )
        cross["stitch"](
            view, groups, parser, weights, vocabulary, min(ceiling * 64 // 100, view.used + 4650)
        )

    def include(row, budget):
        path, anchor, center = row.path, row.anchor, row.center
        lines = sources[path][1]
        if any(i in view.seen.get(path, ()) for i in row.positions):
            return False
        places.append((path, center, parser["role"](path)))
        if budget <= 0:
            return False
        target = min(view.used + budget, ceiling)
        for extent in (14, 11, 7, 5, 3, 2, 1, 0):
            block = set(range(max(0, center - extent), min(len(lines), center + extent + 1)))
            if 0 <= anchor <= center and center - anchor < 140:
                block.add(anchor)
            if view.add(path, block, target, blank=True):
                return True
        return view.add(path, [center], target)

    if not code and REVISIONS.search(task):
        repetitions(view, groups, task, parser, weights, ceiling * 43 // 100, limits)
    for n, group in enumerate(groups[:8]):
        if code and n == 3:
            complete(view, parser, min(ceiling, view.used + 820))
        if group[0].path in editions:
            continue
        include(group[0], max(640, 1670 - 158 * n) if code else max(900, 1900 - 170 * n))
        if (
            code
            and not n
            and len(group) > 1
            and parser["role"](group[0].path) == "test"
            and group[1].score >= 0.75 * group[0].score
        ):
            # If tests are the strongest lead, keep a second independent
            # behavior before less relevant matches crowd it out.
            include(group[1], 1550)
            if group[1].center < 10:
                p = group[1].path
                view.add(
                    p,
                    range(group[1].center, group[1].center + 25),
                    min(view.used + 820, ceiling),
                    blank=True,
                )
        if (
            code
            and n < 6
            and len(group) > 1
            and group[0].path.endswith(".py")
            and family(group[0].path)
            and set(family(group[0].path)) <= weights.keys()
            and parser["role"](group[0].path) == "code"
        ):
            include(group[1], 1150)
    fill(view, min(view.used + 1100, ceiling))
    if code:
        complete(view, parser, min(ceiling, view.used + 890))
        origins(view, parser, min(ceiling, view.used + 820))
        cross["examples"](view, ranked, weights, parser, vocabulary, min(ceiling, view.used + 2700), limits)
    else:
        provisions(view, weights, parser, min(ceiling, view.used + 6000))
        tables(view, parser, min(ceiling, view.used + 3600))
        fill(view, min(view.used + 1540, ceiling), 24)
        distinct_topics(view, weights, parser, task, min(ceiling, view.used + 2300), limits)
    for group in groups[8:10]:
        include(group[0], 860)
    more = sorted(
        (row for group in groups[:10] for row in group[1:4]), key=lambda r: (-r.score, r.path, r.start)
    )
    for row in more:
        include(row, 1400)
    for group in groups[10:]:
        include(group[0], 800)
    for group in groups[:8]:
        if group[0].path in editions:
            include(group[0], 800)
    if tables(view, parser, ceiling):
        limits.add("partial_tables")
    leads = [[p, i + 1, k] for p, i, k in dict.fromkeys(places) if i not in view.seen.get(p, ())]
    unread = {p for p, _, _ in leads if p not in view.seen}
    for row in alternatives:
        if len(unread) >= 3:
            break
        if row.path not in view.seen and row.path not in unread:
            leads.append([row.path, row.center + 1, parser["role"](row.path)])
            unread.add(row.path)
    leads.sort(key=lambda row: row[0] in view.seen)
    return view.spans(), leads[:12], sorted(limits)
