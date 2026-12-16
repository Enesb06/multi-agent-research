"""End-to-end test of the pixel pipeline with a fake LLM and fake web search.

No Ollama, no internet, no Pixel Office: `_run_single_agent` returns canned answers
based on which task it receives. This checks the orchestration: the Critic's fake
quote is dismissed, the follow-up search adds sources, and a wrong number that the
Writer fails to fix is removed by code.
"""

import src.crew as crew

SOURCES = [
    {"title": "EDAM raporu", "href": "https://a.org/1", "body": "Çalışanlarımızın beşte birinin işi yapay zekayla örtüşüyor."},
    {"title": "Anket", "href": "https://b.org/2", "body": "Veriler 400 lisans öğrencisinden toplandı."},
]
NEW_SOURCE = {"title": "Ek kaynak", "href": "https://c.org/3", "body": "Öğrenciler yapay zekayı ödevlerde kullanıyor."}

REPORT = (
    "## Özet\nYapay zekâ yükseköğretimi etkiliyor ve riskler taşıyor.\n\n"
    "## Bulgular\n"
    "1. **Oran**: Çalışanların %50'sinden fazlasının işi yapay zekayla örtüşüyor. (Kaynak [1])\n"
    "2. **Anket**: Araştırmaya 400 lisans öğrencisi katıldı. (Kaynak [2])\n"
    "3. **Kullanım**: Öğrencilerin çoğu yapay zekayı ödevlerde kullanıyor. (Kaynak [2])\n\n"
    "## Analiz\nKaynaklar sınırlı ve çoğu özet düzeyinde.\n\n"
    "## Sonuç\nDaha fazla araştırma gerekli."
)


def fake_agent(agent, task):
    d = task.description
    if "research questions (one per line" in d:
        return "1. Yapay zekâ öğrencileri nasıl etkiliyor\n2. Yükseköğretimde riskler neler"
    if "A fact-checker could not verify" in d:
        return "- Yeni kaynak [3] öğrencilerin ödevlerde yapay zekâ kullandığını söylüyor."
    if "Compare the report with the sources" in d:
        return (
            'ISSUE: "Öğrencilerin çoğu yapay zekayı ödevlerde kullanıyor." | REASON: kaynakta yok | FIX: cite [n] | QUERY: öğrenciler ödev yapay zeka\n'
            'ISSUE: "Bu cümle raporda hiç yok ve uydurma bir alıntıdır." | REASON: r | FIX: remove | QUERY: NONE'
        )
    if "Rewrite the report fixing ONLY" in d:
        # Writer kullanım cümlesini düzeltiyor ama %50'yi unutuyor
        return REPORT.replace(
            "Öğrencilerin çoğu yapay zekayı ödevlerde kullanıyor. (Kaynak [2])",
            "Öğrenciler yapay zekayı ödevlerde kullanıyor. (Kaynak [3])",
        )
    if "Extract supported findings" in d:
        return "- [1] beşte bir\n- [2] 400 öğrenci"
    if "Identify themes" in d:
        return "Kaynaklar sınırlı."
    if "Write a structured report" in d:
        return REPORT
    raise AssertionError(f"unexpected task: {d[:80]}")


def test_pipeline_with_fake_llm(monkeypatch):
    monkeypatch.setattr(crew, "_run_single_agent", fake_agent)
    monkeypatch.setattr(crew, "search_web", lambda q, max_results=6: [dict(NEW_SOURCE)] if "ödev" in q else [dict(s) for s in SOURCES])
    monkeypatch.setattr(crew, "enrich_with_page_text", lambda results, top_n=3, max_chars=1800: [dict(r) for r in results])
    steps = []

    out = crew.run_research(
        "Yapay zekanın yükseköğretime etkileri",
        mode="pixel",
        on_step=lambda stage, state, note: steps.append((stage, state, note)),
    )
    review = out.review

    # Critic'in raporda olmayan alıntısı elendi
    assert len(review["dismissed"]) == 1
    # Geri besleme döngüsü yeni kaynak ekledi ve numaralandırma devam etti
    assert review["followup_queries"] == ["öğrenciler ödev yapay zeka"]
    assert review["followup_sources"] == 1 and len(out.sources) == 3
    assert "(Kaynak [3])" in out.body
    # Writer'ın düzeltmediği %50 cümlesi kodla silindi, doğru bulgular duruyor
    assert "%50" not in out.body
    assert review["auto_removed"]
    assert "400 lisans öğrencisi" in out.body
    assert review["revised"] is True and review["unresolved"] == []
    assert "## Analiz" in out.body
    assert any(stage == "critic" and state == "done" for stage, state, _ in steps)


def test_loose_citations_and_bloated_revision(monkeypatch):
    """Writer uses '(1)' citations and the revision balloons: both are handled in code."""
    loose = REPORT.replace("(Kaynak [1])", "(1)").replace("(Kaynak [2])", "(2)")
    bloated = loose.replace(
        "## Analiz\n", "## Analiz\n" + "Bu konuda çok fazla ek açıklama yapılabilir. " * 120 + "\n"
    )

    def agent(a, task):
        d = task.description
        if "Write a structured report" in d:
            return loose
        if "Rewrite the report fixing ONLY" in d:
            assert "keep it between" in d  # revizyon promptunda uzunluk sınırı var
            return bloated
        if "Condense this report" in d:
            return loose.replace("Öğrencilerin çoğu yapay zekayı ödevlerde kullanıyor. (2)", "Öğrenciler yapay zekayı ödevlerde kullanıyor. (3)")
        return fake_agent(a, task)

    monkeypatch.setattr(crew, "_run_single_agent", agent)
    monkeypatch.setattr(crew, "search_web", lambda q, max_results=6: [dict(NEW_SOURCE)] if "ödev" in q else [dict(s) for s in SOURCES])
    monkeypatch.setattr(crew, "enrich_with_page_text", lambda results, top_n=3, max_chars=1800: [dict(r) for r in results])

    out = crew.run_research("Yapay zekanın yükseköğretime etkileri", mode="pixel")
    review = out.review

    assert "(1)" not in out.body and "(Kaynak [2])" in out.body   # atıflar normalize edildi
    assert review["revised"] is True                              # şişen revizyon kısaltılıp kabul edildi
    assert "shorten" in out.step_timings
    assert len(out.body.split()) < 200
    assert "%50" not in out.body                                  # sayı kontrolü (1) biçiminde de çalıştı


def test_standard_mode_stops_without_sources(monkeypatch):
    """Standart mod da arama sonucu yoksa uydurma rapor yazmamalı."""
    import pytest

    monkeypatch.setattr(crew, "search_web", lambda q, max_results=6: [])
    with pytest.raises(RuntimeError, match="sonuç alınamadı"):
        crew.run_research("Yapay zekanın yükseköğretime etkileri", mode="standard")


def test_collect_sources_drops_same_paper_from_other_sites(monkeypatch):
    batches = {
        "a": [{"title": "Impact of LLMs on Team Collaboration in Software Development", "href": "https://arxiv.org/html/1"}],
        "b": [
            {"title": "(PDF) Impact of LLMs on Team Collaboration in Software Development - ResearchGate", "href": "https://researchgate.net/x"},
            {"title": "Large language model - Wikipedia", "href": "https://en.wikipedia.org/wiki/LLM"},
        ],
    }
    monkeypatch.setattr(crew, "search_web", lambda q, max_results=6: batches[q])
    out = crew._collect_sources(["a", "b"], max_results=6)
    assert [r["href"] for r in out] == ["https://arxiv.org/html/1", "https://en.wikipedia.org/wiki/LLM"]
