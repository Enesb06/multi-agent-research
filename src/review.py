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


# ---------------------------------------------------------------- headings
# Küçük modeller başlığı çoğu zaman "## Özet" yerine düz satır ("Özet", "**Bulgular**",
# "Sonuç:") yazar. Bilinen bölüm adlarını Markdown başlığına çeviriyoruz.
_KNOWN_HEADINGS = (
    "Öne Çıkan 3 Bulgu", "Açık Kalan Sorular", "Özet", "Bulgular", "Analiz", "Sonuç",
    "Sonuçlar", "Giriş", "Yöntem", "Tartışma", "Öneriler", "Sınırlılıklar", "Kaynaklar",
    "Key Takeaways", "Open Questions", "Summary", "Findings", "Analysis", "Conclusion",
    "Introduction", "Method", "Methodology", "Discussion", "Recommendations",
    "Limitations", "Sources",
)
_FOLD = {ord(a): b for a, b in zip("İıIÖöÜüŞşÇçĞğ", "iiioouussccgg" + "")}


def _fold(text: str) -> str:
    """Case- and diacritic-insensitive form (ÖZET == Özet == ozet)."""
    return text.translate(_FOLD).lower()


_FOLDED_HEADINGS = {_fold(h): h for h in _KNOWN_HEADINGS}


def _match_heading(candidate: str) -> bool:
    folded = _fold(candidate.strip())
    return any(folded == k or folded.startswith(k + " ") for k in _FOLDED_HEADINGS)


def normalize_headings(text: str) -> str:
    """Turn plain-text section titles into Markdown `## Heading` lines.

    Handles `Özet`, `ÖZET`, `**Özet**`, `1. Özet`, `Özet:` and `Sonuç: ilk cümle...`.
    Bullets and normal sentences are left alone.
    """
    out: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if (
            not stripped
            or re.match(r"^#{1,6}\s", stripped)           # zaten başlık
            or re.match(r"^([-•+]|\*(?!\*))\s", stripped)  # madde işareti
        ):
            out.append(line)
            continue

        core = re.sub(r"^\d+[.)]\s+", "", stripped).strip("*_ ")
        candidate = core.rstrip(":").strip("*_ ")

        if (
            len(candidate.split()) <= 6
            and not candidate.endswith((".", "!", "?", ";"))
            and _match_heading(candidate)
        ):
            out.extend(["", f"## {candidate}", ""])
            continue

        inline = re.match(r"^([^:]{2,40}?)\s*\**\s*:\s*\**\s*(\S.*)$", core)
        if inline and _fold(inline.group(1).strip("*_ ")) in _FOLDED_HEADINGS:
            out.extend(["", f"## {inline.group(1).strip('*_ ')}", "", inline.group(2)])
            continue

        out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


# ---------------------------------------------------------------- bulgular listesi
_FINDINGS_HEADINGS = {"bulgular", "findings"}
_BRACKET_LINE = re.compile(r"^\s*(?:[-*•]\s+)?\[(\d{1,2})\]\s*[:.\-–]?\s*(\S.*)$")


def _listify_findings(text: str, language: str) -> str:
    """`[1] metin` satırlarını `1. metin (Kaynak [1])` numaralı listesine çevirir.

    Küçük modeller Türkçede Bulgular'ı kaynak başına düz paragraf yazar; İngilizce
    çıktıdaki gibi numaralı liste görünümü için yalnızca Bulgular/Findings bölümünde uygulanır.
    """
    label = "Kaynak" if language == "Turkish" else "Source"
    out: list[str] = []
    in_findings, counter = False, 0
    for line in text.splitlines():
        heading = _HEADING.match(line)
        if heading:
            in_findings = _fold(heading.group(1).strip("*_ ")) in _FINDINGS_HEADINGS
            counter = 0
            out.append(line)
            continue
        if in_findings:
            match = _BRACKET_LINE.match(line)
            if match:
                counter += 1
                out.append(f"{counter}. {match.group(2).strip()} ({label} [{match.group(1)}])")
                continue
        out.append(line)
    return "\n".join(out)


def polish_report(text: str, language: str = "English") -> str:
    """Başlıkları düzelt + Bulgular'ı numaralı listeye çevir (deterministik, LLM yok)."""
    return _listify_findings(normalize_headings(text), language)