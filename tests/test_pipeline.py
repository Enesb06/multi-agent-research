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
