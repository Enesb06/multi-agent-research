"""Deterministic helpers for the Critic stage: parse issues, check citations, validate revisions.

These functions never call an LLM. A small local model can be a sloppy reviewer, so
everything that *can* be checked with plain code (does [7] exist? did the revision
destroy the report?) is checked here instead of trusting the model.
"""

import re

# [1], [1, 2], [1;2]  (yıl gibi 3+ haneli sayıları kasıtlı olarak eşleştirmez)
_CITATION_GROUP = re.compile(r"\[(\d{1,2}(?:\s*[,;]\s*\d{1,2})*)\]")
_ISSUE_LINE = re.compile(r"^[\s>*\-•\d.)]*\**\s*ISSUE\s*\d*\s*\**\s*:\s*(.+)$", re.IGNORECASE)
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", re.MULTILINE)

MAX_ISSUES = 5


def invalid_citations(text: str, source_count: int) -> list[int]:
    """Citation numbers used in `text` that do not match any of the `source_count` sources."""
    bad: set[int] = set()
    for match in _CITATION_GROUP.finditer(text):
        for num in re.findall(r"\d+", match.group(1)):
            if not 1 <= int(num) <= source_count:
                bad.add(int(num))
    return sorted(bad)


def strip_invalid_citations(text: str, source_count: int) -> tuple[str, list[int]]:
    """Remove citation numbers that point to non-existent sources. Returns (text, removed)."""
    removed: set[int] = set()

    def fix(match: re.Match) -> str:
        nums = [int(n) for n in re.findall(r"\d+", match.group(1))]
        good = [n for n in nums if 1 <= n <= source_count]
        removed.update(n for n in nums if n not in good)
        if len(good) == len(nums):
            return match.group(0)
        return f"[{', '.join(map(str, good))}]" if good else ""

    cleaned = _CITATION_GROUP.sub(fix, text)
    cleaned = re.sub(r"[ \t]+([.,;:!?])", r"\1", cleaned)  # silinen atıfın bıraktığı boşluk
    return cleaned, sorted(removed)


def parse_issues(critique: str, limit: int = MAX_ISSUES) -> list[str]:
    """Extract `ISSUE: ...` lines from the Critic's answer (empty list = no problems found)."""
    issues: list[str] = []
    for line in critique.splitlines():
        match = _ISSUE_LINE.match(line.strip())
        if match:
            text = re.sub(r"\s+", " ", match.group(1)).strip(" *")
            if text and text not in issues:
                issues.append(text)
    return issues[:limit]


def validate_revision(
    original: str,
    revised: str,
    min_ratio: float = 0.6,
    max_ratio: float = 1.5,
) -> tuple[bool, str]:
    """Accept a revised report only if it is still recognisably the same report.

    `min_ratio`/`max_ratio` bound new_length / old_length (defaults suit small fixes;
    a deliberate shortening pass passes a lower `min_ratio`).
    """
    revised = revised.strip()
    if not revised:
        return False, "revizyon boş döndü"
    if re.search(r"^\W*(ISSUE|NO_ISSUES)\b", revised, re.IGNORECASE | re.MULTILINE):
        return False, "revizyon eleştirmen formatını içeriyor"

    old_words, new_words = len(original.split()), len(revised.split())
    if old_words and not min_ratio <= new_words / old_words <= max_ratio:
        return False, f"uzunluk çok değişti ({old_words} → {new_words} kelime)"

    new_text = revised.casefold()
    missing = [h for h in _HEADING.findall(original) if h.casefold().strip("* ") not in new_text]
    if missing:
        return False, f"bölüm başlığı kayboldu: {missing[0]}"
    return True, ""