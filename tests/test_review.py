"""Tests for the deterministic Critic helpers in src/review.py (no LLM, no network).

The fixture is a real saved run (09.12.2026 16:31) where the report said "%50'sinden
fazlası" while source [5] says "beşte biri" (one fifth), and the Critic missed it.
"""

import json
from pathlib import Path

import pytest

from src.review import (
    find_in_report,
    invalid_citations,
    issue_query,
    issue_sentence,
    parse_issues,
    remove_sentences,
    split_claims,
    strip_invalid_citations,
    support_overlap,
    triage_issues,
    unresolved_issues,
    unsupported_numbers,
    validate_revision,
)
from src.search import source_text

FIXTURE = Path(__file__).parent / "fixtures" / "critic_missed_number.json"


@pytest.fixture(scope="module")
def run():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    data["texts"] = [source_text(s) for s in data["sources"]]
    return data


# ---------------------------------------------------------------- sayı kontrolü
def test_number_not_in_source_is_flagged(run):
    issues = unsupported_numbers(run["draft"], run["texts"], run["topic"], "Turkish")
    flagged = " ".join(issues)
    assert "%50" in flagged
    assert "[5]" in flagged
    assert all(i.startswith('"') and "| REASON:" in i for i in issues)


def test_numbers_present_in_source_are_not_flagged(run):
    # [3]: "400 lisans öğrencisi ... 10 akademisyen", [1]/[6]: tarihler kaynakta var
    issues = unsupported_numbers(run["draft"], run["texts"], run["topic"], "Turkish")
    # yalnızca %50 içeren cümleler işaretlenmeli
    assert issues
    assert all("%50" in issue_sentence(i) for i in issues)


def test_number_formats():
    sources = ["Katılımcıların %12,5'i ve 1.200 kişi; 2024 raporu."]
    report = (
        "1. **A**: Katılımcıların %12.5'i bunu söyledi. (Kaynak [1])\n"
        "2. **B**: 1200 kişi katıldı. (Kaynak [1])\n"
        "3. **C**: 2024 raporuna göre oran %30. (Kaynak [1])\n"
    )
    issues = unsupported_numbers(report, sources, language="Turkish")
    assert len(issues) == 1 and "%30" in issues[0]


def test_numbers_from_topic_and_single_digits_are_ignored():
    report = "## Özet\n2026 yılında 3 temel eğilim öne çıkıyor. (Kaynak [1])"
    assert unsupported_numbers(report, ["eğilimler"], topic="İş imkanları 2026") == []


def test_uncited_sentence_checked_against_all_sources():
    report = "## Sonuç\nPazar 45 milyar dolara ulaştı."
    assert unsupported_numbers(report, ["pazar 45 milyar", "başka"]) == []
    assert len(unsupported_numbers(report, ["pazar büyüdü", "başka"])) == 1


# ---------------------------------------------------------------- Critic bulgularını süzme
def test_triage_dismisses_false_alarms_and_fake_quotes(run):
    kept, dismissed = triage_issues(run["issue_list"], run["draft"], run["texts"], "Turkish")
    reasons = [d["reason"] for d in dismissed]
    assert len(kept) + len(dismissed) == len(run["issue_list"])
    # [6] cümlesi kaynağın özetiyle neredeyse aynı: yanlış alarm
    assert any("örtüşüyor" in r for r in reasons)
    # SSCI cümlesi raporda hiç geçmiyor
    assert any("raporda yok" in r for r in reasons)
    # tutulan bulgular raporda gerçekten var olan cümleyi alıntılıyor
    for issue in kept:
        assert find_in_report(issue_sentence(issue), run["draft"])


def test_support_overlap():
    src = "Yapay zekânın eğitimde sunduğu kolaylıkların yanında bağımlılık, bilgi doğruluğu ve mahremiyet riskleri de var"
    same = "Yapay zekanın eğitime sunduğu kolaylıkların yanında bağımlılık, bilgi doğruluğu ve mahremiyet riskleri bulunuyor."
    other = "Üniversiteler yapay zekâ kullanımını tamamen yasaklamış durumda."
    assert support_overlap(same, src) >= 0.8
    assert support_overlap(other, src) < 0.5


def test_issue_fields():
    line = '"Oran %50." | REASON: kaynakta yok | FIX: remove | QUERY: Türkiye yapay zeka iş gücü oranı'
    assert issue_sentence(line) == "Oran %50."
    assert issue_query(line) == "Türkiye yapay zeka iş gücü oranı"
    assert issue_query('"X" | REASON: r | FIX: remove | QUERY: NONE') == ""
    assert issue_query('"X" | REASON: r | FIX: remove') == ""


def test_parse_issues_reads_query_lines():
    critique = (
        'ISSUE: "A cümlesi." | REASON: r | FIX: remove | QUERY: a sorgusu\n'
        '**ISSUE 2**: "B cümlesi." | REASON: r | FIX: soften | QUERY: NONE\n'
        "Some chatter"
    )
    issues = parse_issues(critique)
    assert len(issues) == 2
    assert issue_query(issues[0]) == "a sorgusu"


# ---------------------------------------------------------------- revizyon doğrulama
def test_unresolved_issues_detected_in_real_revision(run):
    kept, _ = triage_issues(run["issue_list"], run["draft"], run["texts"], "Turkish")
    # Kayıtlı çalıştırmada revised=True yazılmıştı ama bulgular hâlâ raporda
    assert unresolved_issues(kept, run["final"])


def test_remove_sentences_drops_empty_findings():
    report = (
        "## Bulgular\n"
        "1. **Oran**: Çalışanların %50'si etkileniyor. (Kaynak [5])\n"
        "2. **Tutum**: 400 öğrenciyle anket yapıldı. Akademisyenler temkinli. (Kaynak [3])\n"
    )
    new, removed = remove_sentences(report, ["Çalışanların %50'si etkileniyor."])
    assert removed == ["Çalışanların %50'si etkileniyor."]
    assert "%50" not in new and "**Oran**" not in new
    assert "400 öğrenciyle" in new

    new2, _ = remove_sentences(report, ["Akademisyenler temkinli."])
    assert "400 öğrenciyle anket yapıldı. (Kaynak [3])" in new2


def test_split_claims_inherits_line_citation():
    claims = split_claims("## Bulgular\n1. **T**: Birinci cümle burada. İkinci cümle de var. (Kaynak [2])")
    assert claims == [("Birinci cümle burada.", [2]), ("İkinci cümle de var.", [2])]


# ---------------------------------------------------------------- mevcut yardımcılar
def test_invalid_citations_and_strip():
    text = "A [1]. B [7]. C [2, 9]."
    assert invalid_citations(text, 3) == [7, 9]
    cleaned, removed = strip_invalid_citations(text, 3)
    assert removed == [7, 9] and "[7]" not in cleaned and "[2]" in cleaned


def test_validate_revision_rejects_lost_heading():
    original = "## Özet\nmetin metin metin\n\n## Analiz\nmetin metin metin"
    ok, reason = validate_revision(original, "## Özet\nmetin metin metin metin metin")
    assert not ok and "Analiz" in reason


def test_remove_sentences_renumbers_findings():
    from src.review import remove_sentences

    report = (
        "## Bulgular\n"
        "1. **A**: Çalışanların %50'sinden fazlası etkileniyor. (Kaynak [1])\n"
        "2. **B**: Ankete 400 öğrenci katıldı. (Kaynak [2])\n"
        "3. **C**: Öğrenciler yapay zekayı kullanıyor. (Kaynak [2])\n\n"
        "## Sonuç\nDaha fazla araştırma gerekli."
    )
    text, removed = remove_sentences(report, ["Çalışanların %50'sinden fazlası etkileniyor."])
    assert removed
    assert "1. **B**" in text and "2. **C**" in text and "3." not in text


def test_unbold_full_sentence_findings_but_keep_short_titles():
    from src.review import unbold_full_items

    text = (
        "1. **The integration of LLMs into software development has the potential to transform work**. (Source [1])\n"
        "2. **Hybrid workflows**: local models for routine tasks. (Source [2])"
    )
    out = unbold_full_items(text).splitlines()
    assert out[0].startswith("1. The integration") and "**" not in out[0]
    assert out[1].startswith("2. **Hybrid workflows**:")


def test_conclusion_does_not_repeat_summary():
    from src.review import drop_repeated_conclusion

    report = (
        "## Summary\nLocal LLMs are becoming practical for developers. They keep code private.\n\n"
        "## Findings\n1. **A**: b. (Source [1])\n\n"
        "## Conclusion\nLocal LLMs are becoming practical for developers. "
        "Their quality still lags behind cloud models.\n"
    )
    out = drop_repeated_conclusion(report)
    concl = out.split("## Conclusion")[1]
    assert "becoming practical" not in concl and "still lags" in concl
    assert out.split("## Conclusion")[0] == report.split("## Conclusion")[0]
