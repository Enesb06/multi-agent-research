"""Deterministic helpers for the Critic stage: parse issues, check citations, validate revisions.

These functions never call an LLM. A small local model can be a sloppy reviewer, so
everything that *can* be checked with plain code (does [7] exist? did the revision
destroy the report?) is checked here instead of trusting the model.
"""

import re
from difflib import SequenceMatcher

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


def polish_report(text: str, language: str = "English", n_sources: int = 0) -> str:
    """Başlıkları düzelt + Bulgular'ı numaralı listeye çevir (deterministik, LLM yok).

    `n_sources` verilirse '(1)', '(2, 5)', '(Source 3)' gibi atıflar da '[n]' biçimine çevrilir.
    """
    text = _listify_findings(normalize_headings(text), language)
    if n_sources:
        text = normalize_citations(text, n_sources, language)
    text = unbold_full_items(text)
    return drop_repeated_conclusion(text)


# Model bazen "**kısa başlık**: açıklama" yerine bütün cümleyi kalın yazıyor; okunmuyor.
_FULL_BOLD_ITEM = re.compile(
    r"^(\s*\d+[.)]\s+)\*\*([^*]{40,})\*\*(\s*[.:;]?\s*(?:\((?:Kaynak|Source)[^)]*\))?\s*\.?)\s*$"
)


def unbold_full_items(text: str) -> str:
    """'1. **Uzun bir cümlenin tamamı.** (Source [1])' -> kalınlığı kaldır."""
    out = []
    for line in text.splitlines():
        m = _FULL_BOLD_ITEM.match(line)
        if m and ":" not in m.group(2):
            line = f"{m.group(1)}{m.group(2)}{m.group(3)}"
        out.append(line)
    return "\n".join(out)


_SUMMARY_HEADS = {"özet", "summary", "ozet"}
_CONCLUSION_HEADS = {"sonuç", "conclusion", "sonuc"}


def drop_repeated_conclusion(text: str, min_ratio: float = 0.85) -> str:
    """Sonuç bölümünde Özet'teki bir cümleyi neredeyse aynen tekrar eden cümleleri çıkar.

    Bölümde en az bir cümle kalır; başka hiçbir yere dokunulmaz.
    """
    lines = text.splitlines()
    heads = [(i, l[3:].strip().casefold()) for i, l in enumerate(lines) if l.startswith("## ")]
    def section(names):
        for k, (i, name) in enumerate(heads):
            if name in names:
                end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
                return i + 1, end
        return None
    summ, concl = section(_SUMMARY_HEADS), section(_CONCLUSION_HEADS)
    if not summ or not concl:
        return text
    summary_sents = [_norm_sentence(x) for x in _SENTENCE_SPLIT.split(" ".join(lines[summ[0]:summ[1]])) if x.strip()]
    body = " ".join(l.strip() for l in lines[concl[0]:concl[1]] if l.strip())
    sents = [x for x in _SENTENCE_SPLIT.split(body) if x.strip()]
    keep = [x for x in sents if not any(
        SequenceMatcher(None, _norm_sentence(x), s2).ratio() >= min_ratio for s2 in summary_sents)]
    if not keep or len(keep) == len(sents):
        return text
    new_lines = lines[:concl[0]] + [" ".join(keep), ""] + lines[concl[1]:]
    return "\n".join(new_lines).rstrip() + "\n"


# Küçük modeller bazen '(Kaynak [1])' yerine '(1)', '(2, 5)' veya '(Source: 3)' yazıyor.
# O zaman atıf kontrolleri cümlenin kaynağını bulamıyor (09.12 22:18 çalıştırması).
_LOOSE_CITATION = re.compile(
    r"\(\s*(?:(?:Kaynak(?:lar)?|Sources?|Refs?\.?)\s*:?\s*)?"
    r"(\d{1,2}(?:\s*(?:,|;|&|\band\b|\bve\b)\s*\d{1,2})*)\s*\)",
    re.IGNORECASE,
)


def normalize_citations(text: str, n_sources: int, language: str = "English") -> str:
    """'(1)', '(2, 5)', '(Source 3)' -> '(Kaynak [1])' / '(Source [2, 5])'.

    Only parentheses that contain nothing but small numbers, all of which are valid
    source numbers, are changed; '(2025)' or '(45)' with 6 sources stay as they are.
    """
    label = "Kaynak" if language == "Turkish" else "Source"

    def repl(match: re.Match) -> str:
        nums = [int(n) for n in re.findall(r"\d+", match.group(1))]
        if not nums or not all(1 <= n <= n_sources for n in nums):
            return match.group(0)
        return f"({label} [{', '.join(str(n) for n in dict.fromkeys(nums))}])"

    return _LOOSE_CITATION.sub(repl, text)

# ================================================================ Critic doğrulama yardımcıları
# Aşağıdaki fonksiyonlar da LLM çağırmaz. Kayıtlı bir çıktıda rapor, kaynağı "beşte biri"
# derken "%50'den fazlası" yazmış ve Critic bunu kaçırmıştı; tersine kaynakta birebir geçen
# cümleleri "desteksiz" diye işaretlemişti. Kodla kontrol edilebilen her şey burada.

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[\"'(*A-ZÇĞİÖŞÜ0-9])")
_LIST_PREFIX = re.compile(r"^\s*(?:\d+[.)]|[-*•+])\s+")
_BOLD_TITLE = re.compile(r"^\*\*[^*]{1,120}\*\*\s*:?\s*")
_CITE_TAIL = re.compile(r"\(\s*(?:Kaynak|Source|Kaynaklar|Sources)?\s*(\[[\d,;\s\]\[]+\])\s*\)", re.IGNORECASE)
# %50, 50%, % 12,5, 1.200, 2025, 3.5
_NUMBER = re.compile(r"%\s?\d+(?:[.,]\d+)*|\d+(?:[.,]\d+)*\s?%|\d+(?:[.,]\d+)*")
_WORD = re.compile(r"[^\W\d_]{3,}", re.UNICODE)
_STEM = 5

_FOLD_FULL = {**_FOLD, **{ord(a): b for a, b in zip("âÂîÎûÛ", "aaiiuu")}}

_CONTENT_STOP = {
    "bir", "bu", "şu", "ve", "ile", "için", "olan", "olarak", "gibi", "daha", "çok", "ise",
    "de", "da", "ki", "ne", "her", "bazı", "tüm", "kadar", "göre", "üzere", "ayrıca",
    "the", "and", "for", "that", "with", "this", "from", "are", "was", "were", "has",
    "have", "its", "their", "which", "also", "into", "than", "more", "such",
}


def _fold_full(text: str) -> str:
    return text.translate(_FOLD_FULL).casefold()


def _norm_sentence(text: str) -> str:
    text = re.sub(r"[*_`]", "", text)
    text = _CITE_TAIL.sub("", text)
    text = _CITATION_GROUP.sub("", text)
    text = re.sub(r"\s+", " ", _fold_full(text))
    return text.strip(" .,:;\"'“”")


def _number_forms(token: str) -> set[str]:
    """'%12,5' -> {'12,5', '12.5', '125'}; '1.200' -> {'1.200', '1,200', '1200'}."""
    core = token.replace("%", "").replace(" ", "")
    forms = {core, core.replace(",", "."), core.replace(".", ","), re.sub(r"[.,]", "", core)}
    return {f for f in forms if f}


def _numbers_in(text: str) -> set[str]:
    found: set[str] = set()
    for m in _NUMBER.finditer(text):
        found |= _number_forms(m.group(0))
    return found


def _is_checkable_number(token: str) -> bool:
    """Single digits ('3 bulgu') are too often written as words in sources; skip them."""
    if "%" in token:
        return True
    digits = re.sub(r"\D", "", token)
    return len(digits) >= 2


def split_claims(report: str) -> list[tuple[str, list[int]]]:
    """Split a report into (sentence, cited source numbers).

    A sentence without its own [n] inherits the citations of its line, because the
    Writer puts one '(Kaynak [n])' at the end of each finding.
    Headings are skipped.
    """
    claims: list[tuple[str, list[int]]] = []
    for raw in report.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        line_cites = [int(n) for g in _CITATION_GROUP.findall(line) for n in re.findall(r"\d+", g)]
        content = _BOLD_TITLE.sub("", _LIST_PREFIX.sub("", line))
        content = _CITE_TAIL.sub("", content).strip()
        for sentence in _SENTENCE_SPLIT.split(content):
            sentence = sentence.strip()
            if len(sentence) < 8:
                continue
            own = [int(n) for g in _CITATION_GROUP.findall(sentence) for n in re.findall(r"\d+", g)]
            claims.append((sentence, own or line_cites))
    return claims


def unsupported_numbers(
    report: str,
    source_texts: list[str],
    topic: str = "",
    language: str = "English",
) -> list[str]:
    """Issues for numbers/percentages/years in the report that the cited sources do not contain.

    `source_texts[i]` is the full text we have for source [i+1]. A sentence with no
    citation is checked against all sources. Numbers that appear in the topic itself
    (e.g. '2026') are not flagged. Returns Critic-format issue strings.
    """
    turkish = language == "Turkish"
    topic_numbers = _numbers_in(topic)
    source_numbers = [_numbers_in(t) for t in source_texts]
    all_numbers = set().union(*source_numbers) if source_numbers else set()

    issues: list[str] = []
    for sentence, cites in split_claims(report):
        clean = _CITATION_GROUP.sub(" ", sentence)
        valid = [n for n in cites if 1 <= n <= len(source_texts)]
        pool = set().union(*(source_numbers[n - 1] for n in valid)) if valid else all_numbers
        missing = []
        for m in _NUMBER.finditer(clean):
            token = m.group(0).strip()
            if not _is_checkable_number(token):
                continue
            forms = _number_forms(token)
            if forms & topic_numbers or forms & pool:
                continue
            missing.append(token)
        if not missing:
            continue
        where = ", ".join(f"[{n}]" for n in valid) if valid else ("hiçbir kaynakta" if turkish else "any source")
        nums = ", ".join(dict.fromkeys(missing))
        reason = (
            f"{nums} {where} kaynağında geçmiyor (kod kontrolü)" if turkish and valid
            else f"{nums} {where} geçmiyor (kod kontrolü)" if turkish
            else f"{nums} not found in {where} (code check)"
        )
        issues.append(f'"{sentence}" | REASON: {reason} | FIX: remove or correct the number')
    return issues


# ---------------------------------------------------------------- Critic çıktısını süzme
_ISSUE_SENTENCE = re.compile(r'^\s*["“](.+?)["”]\s*(?:\||$)')
_ISSUE_QUERY = re.compile(r"\|\s*QUERY\s*:\s*(.+?)\s*(?:\||$)", re.IGNORECASE)


def issue_sentence(issue: str) -> str:
    """The quoted report sentence at the start of an issue line ('' if none)."""
    m = _ISSUE_SENTENCE.match(issue)
    return m.group(1).strip() if m else ""


def issue_query(issue: str) -> str:
    """The follow-up search query the Critic suggested ('' if none / NONE)."""
    m = _ISSUE_QUERY.search(issue)
    if not m:
        return ""
    q = m.group(1).strip().strip("\"'“”")
    return "" if q.upper() in {"NONE", "YOK", "-", ""} else q[:150]


def find_in_report(sentence: str, report: str, min_ratio: float = 0.85) -> str:
    """Return the report sentence that `sentence` quotes ('' if the quote is not in the report).

    Small models often 'quote' a sentence that is not actually in the report. Exact
    (normalised) containment wins; otherwise the closest sentence above `min_ratio`.
    """
    from difflib import SequenceMatcher

    target = _norm_sentence(sentence)
    if not target:
        return ""
    best, best_ratio = "", 0.0
    for candidate, _ in split_claims(report):
        norm = _norm_sentence(candidate)
        if not norm:
            continue
        if target == norm or (len(target) > 25 and (target in norm or norm in target)):
            return candidate
        ratio = SequenceMatcher(None, target, norm).ratio()
        if ratio > best_ratio:
            best, best_ratio = candidate, ratio
    return best if best_ratio >= min_ratio else ""


def _content_stems(text: str) -> set[str]:
    words = (_fold_full(w) for w in _WORD.findall(text))
    stop = {_fold_full(w) for w in _CONTENT_STOP}
    return {w[:_STEM] for w in words if w not in stop}


def support_overlap(sentence: str, source: str) -> float:
    """Share of the sentence's content-word stems that also occur in the source (0-1)."""
    stems = _content_stems(_CITATION_GROUP.sub(" ", sentence))
    if not stems:
        return 0.0
    return len(stems & _content_stems(source)) / len(stems)


def triage_issues(
    issues: list[str],
    report: str,
    source_texts: list[str],
    language: str = "English",
    overlap_threshold: float = 0.8,
) -> tuple[list[str], list[dict[str, str]]]:
    """Split Critic issues into (kept, dismissed).

    Dismissed when (a) the quoted sentence is not in the report at all, or
    (b) the sentence's wording is almost entirely contained in the source it cites
    — a likely false alarm. Kept issues are rewritten to quote the real report
    sentence so the Writer (and the later check) can find it.
    """
    turkish = language == "Turkish"
    claims = dict(split_claims(report))
    kept: list[str] = []
    dismissed: list[dict[str, str]] = []
    for issue in issues:
        quoted = issue_sentence(issue)
        if not quoted:
            kept.append(issue)
            continue
        actual = find_in_report(quoted, report)
        if not actual:
            dismissed.append({
                "issue": issue,
                "reason": "alıntılanan cümle raporda yok" if turkish else "quoted sentence is not in the report",
            })
            continue
        cites = [n for n in claims.get(actual, []) if 1 <= n <= len(source_texts)]
        cited_text = " ".join(source_texts[n - 1] for n in cites)
        has_numbers = any(_is_checkable_number(m.group(0)) for m in _NUMBER.finditer(_CITATION_GROUP.sub(" ", actual)))
        if (
            cited_text
            and not has_numbers  # sayılı cümleleri unsupported_numbers kontrol eder
            and len(_content_stems(actual)) >= 5
            and support_overlap(actual, cited_text) >= overlap_threshold
        ):
            dismissed.append({
                "issue": issue,
                "reason": (
                    "cümle kaynak metniyle büyük ölçüde örtüşüyor (muhtemel yanlış alarm)" if turkish
                    else "sentence closely matches its cited source (likely false alarm)"
                ),
            })
            continue
        kept.append(issue.replace(quoted, actual, 1) if quoted != actual else issue)
    return kept, dismissed


# ---------------------------------------------------------------- revizyon doğrulama
def unresolved_issues(issues: list[str], revised: str) -> list[str]:
    """Issues whose flagged sentence is still (almost) unchanged in the revised report."""
    left = []
    for issue in issues:
        sentence = issue_sentence(issue)
        if sentence and find_in_report(sentence, revised, min_ratio=0.93):
            left.append(issue)
    return left


def remove_sentences(report: str, sentences: list[str]) -> tuple[str, list[str]]:
    """Delete the given sentences from the report (used for code-detected problems).

    A finding whose text becomes empty (only its bold title / citation left) is
    dropped as a whole. Returns (new report, sentences actually removed).
    """
    removed: list[str] = []
    text = report
    for sentence in sentences:
        actual = find_in_report(sentence, text, min_ratio=0.93)
        if not actual:
            continue
        idx = text.find(actual)
        if idx < 0:
            continue
        end = idx + len(actual)
        while end < len(text) and text[end] in " \t":
            end += 1
        text = text[:idx] + text[end:]
        removed.append(actual)

    lines = []
    for line in text.splitlines():
        core = _CITE_TAIL.sub("", _BOLD_TITLE.sub("", _LIST_PREFIX.sub("", line.strip()))).strip(" :.")
        if line.strip() and _LIST_PREFIX.match(line) and not core:
            continue  # içi boşalan madde
        lines.append(re.sub(r"[ \t]{2,}", " ", line).rstrip())
    return renumber_lists("\n".join(lines)), removed


_NUMBERED_ITEM = re.compile(r"^(\s*)\d+([.)])\s+")


def renumber_lists(text: str) -> str:
    """Renumber each numbered list from 1 (a removed item must not leave '2. 3. 5.')."""
    out: list[str] = []
    counter = 0
    for line in text.splitlines():
        m = _NUMBERED_ITEM.match(line)
        if m:
            counter += 1
            line = f"{m.group(1)}{counter}{m.group(2)} " + line[m.end():]
        elif line.strip().startswith("#"):
            counter = 0
        out.append(line)
    return "\n".join(out)
