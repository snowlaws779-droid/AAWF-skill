"""Screen a larger *public*, immutable export before deep review.

Runs only after the same file checks and whole-export digest as discover.
The survey never opens a path. A rank can only nominate original bytes
for the ordinary reader. It is never an assertion of absence.
"""

from collections import Counter, defaultdict
import math
import re
import unicodedata

WORD = re.compile(r"[^\W_]{2,}")
PARTS = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+")
BLOCK = 4096


def signals(raw, path, lookup, orientation):
    """Use bounded chunks with a short overlap. Coarse roots allow partial
    matches here. Only the second pass can return actual evidence.
    """
    text = raw.decode("utf-8-sig")
    name = {w[:5] for w in orientation["vocabulary"](path)} & lookup
    title = {w[:5] for w in orientation["vocabulary"](text[:600])} & lookup
    words = set()
    peak = 0
    for start in range(0, len(text), BLOCK):
        chunk = text[max(0, start - 60) : start + BLOCK]
        if chunk.isascii():
            tokens = PARTS.findall(chunk)
        else:
            clean = unicodedata.normalize("NFKC", chunk)
            tokens = WORD.findall(orientation["SPLIT"].sub(" ", clean))
        local = lookup.intersection(token[:5].casefold() for token in tokens)
        peak = max(peak, len(local))
        words.update(local)
    return name, title, words, peak


def shortlist(sources, task, parser, orientation, byte_limit, line_limit):
    """One bounded deep read. Preserve every file when it fits. Reserve
    some space for different parts of the project and neighboring evidence.
    """
    if (
        sum(len(raw) for _, raw, _ in sources.values()) <= byte_limit
        and sum(n for _, _, n in sources.values()) <= line_limit
    ):
        return sorted(sources)
    subject = parser["intent"](task)[0]
    terms = orientation["sample"](orientation["vocabulary"](subject), set())
    lookup = {t[:5] for t in terms}
    if not lookup:
        return []
    features = {}
    frequency = Counter()
    preferred = orientation["preference"](subject, sources, parser)
    for path, (_, raw, _) in sorted(sources.items()):
        name, title, found, peak = features[path] = signals(raw, path, lookup, orientation)
        frequency.update(name | title | found)
    value = {w: 1 + math.log((len(sources) + 1) / (frequency[w] + 1)) for w in sorted(lookup)}

    def rank(path):
        name, title, found, peak = features[path]
        score = math.fsum(value[w] for w in found) + peak
        score += 1.8 * math.fsum(value[w] for w in name) + math.fsum(value[w] for w in title)
        if parser["role"](path) == preferred:
            score *= 1.25
        if parser["HISTORY"].search(path) and not orientation["CHRONO"].search(task):
            score *= 0.4
        return -score, path

    ordered = sorted(sources, key=rank)
    chosen = set()
    remaining_bytes, remaining_lines = byte_limit, line_limit

    def admit(path):
        nonlocal remaining_bytes, remaining_lines
        if path in chosen:
            return
        _, raw, lines = sources[path]
        if len(raw) <= remaining_bytes and lines <= remaining_lines:
            chosen.add(path)
            remaining_bytes -= len(raw)
            remaining_lines -= lines

    # The strongest direct matches always get the first half. Then give
    # each distinctive term or folder a chance before ordinary backfill.
    for path in ordered:
        if remaining_bytes * 2 < byte_limit or remaining_lines * 2 < line_limit:
            break
        if not any(features[path][:3]):
            break
        admit(path)
    covered = set()
    groups = defaultdict(int)
    for path in ordered:
        if path in chosen:
            covered.update(features[path][2])
            groups[path.rpartition("/")[0]] += 1
    for path in ordered:
        name, title, found, _ = features[path]
        if not (name or title or found):
            continue
        key = path.rpartition("/")[0]
        if path not in chosen and ((found | name | title) - covered or not groups[key]):
            admit(path)
            if path in chosen:
                covered.update(found)
                groups[key] += 1
    for path in ordered:
        admit(path)
    return sorted(chosen)
