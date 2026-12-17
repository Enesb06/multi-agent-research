"""Research Team UI with Streamlit, CrewAI, Ollama and Pixel Office events.

Run: python -m streamlit run app_pixel.py
"""

import streamlit as st

from src.config import (
    CRITIC_MODEL,
    MAX_SEARCH_RESULTS,
    OLLAMA_MODEL,
    PIXEL_OFFICE_WEB_URL,
    WRITER_MODEL,
)
from src.crew import ResearchOutput, run_research
from src.history import clear_history, list_history, save_history
from src.pdf_report import make_pdf, save_pdf
from src.pixel_bridge import is_pixel_office_online
from src.review import polish_report
from src.search import search_engine_name
from src.tasks import ReportOptions
from src.ui import (
    apply_editorial_theme,
    render_agent_traces,
    render_header,
    render_metadata_bar,
    render_pipeline_stepper,
    render_review_panel,
    render_sources,
    render_visual_analytics,
)

st.set_page_config(
    page_title="Multi-Agent Research Assistant",
    layout="centered",
    initial_sidebar_state="expanded",
)
apply_editorial_theme()


@st.cache_data(show_spinner=False, max_entries=16)
def _pdf_bytes(topic: str, markdown: str, language: str) -> bytes:
    """PDF yalnızca içerik değişince yeniden üretilir (Streamlit her etkileşimde scripti baştan çalıştırır)."""
    return make_pdf(topic, markdown, language)


SUGGESTIONS = [
    "Türkiye'de yazılım mühendisliği iş imkanları 2026",
    "Yapay zekanın yükseköğretime etkileri ve riskleri",
    "Impact of local LLMs on software development workflows",
]


def _set_topic(value: str) -> None:
    st.session_state["topic_input"] = value


def _clear_report() -> None:
    st.session_state.pop("research_result", None)
    st.session_state.pop("saved_pdf_path", None)


def _load_history_record(record: dict) -> None:
    st.session_state["research_result"] = ResearchOutput(
        topic=record.get("topic", ""),
        language=record.get("language", "Turkish"),
        body=polish_report(record.get("body", ""), record.get("language", "Turkish")),
        sources=record.get("sources", []),
        full_markdown=record.get("full_markdown", ""),
        duration_seconds=float(record.get("duration_seconds", 0.0)),
        agent_traces=record.get("agent_traces", {}),
        step_timings=record.get("step_timings", {}),
        tone=record.get("tone", "academic"),
        target_words=int(record.get("target_words", 500)),
        focus_note=record.get("focus_note", ""),
        review=record.get("review", {}),
        pages_read=int(record.get("pages_read", 0)),
    )
    st.session_state["topic_input"] = record.get("topic", "")
    st.session_state.pop("saved_pdf_path", None)


with st.sidebar:
    st.markdown("### Çalışma Ayarları")
    lang_choice = st.selectbox(
        "Rapor Dili",
        options=["auto", "Turkish", "English"],
        format_func=lambda v: {
            "auto": "Otomatik algıla",
            "Turkish": "Türkçe",
            "English": "English",
        }[v],
    )
    max_sources = st.slider(
        "Maksimum Web Kaynağı",
        min_value=2,
        max_value=8,
        value=MAX_SEARCH_RESULTS,
    )
    use_subqueries = st.checkbox(
        "Planner alt sorularıyla derin ara",
        value=True,
    )
    use_critic = st.checkbox(
        "Critic ajanı: raporu kaynaklarla denetle",
        value=True,
        help="Writer'dan sonra 5. ajan raporu kaynaklarla karşılaştırır; sorun bulursa Writer bir tur düzeltir (+1-2 dk).",
    )
    st.caption(f"Aktif LLM: `{OLLAMA_MODEL}`")
    st.caption(f"Web araması: {search_engine_name()}")
    if CRITIC_MODEL != OLLAMA_MODEL or WRITER_MODEL != OLLAMA_MODEL:
        st.caption(f"Writer: `{WRITER_MODEL}` · Critic: `{CRITIC_MODEL}`")

    st.divider()
    st.markdown("### Araştırma Geçmişi")
    history_items = list_history(limit=10)
    if not history_items:
        st.caption("Henüz kaydedilmiş araştırma yok.")
    else:
        st.caption(f"Son {len(history_items)} araştırma · açmak için tıklayın")
        # Liste kendi içinde kayar; kenar çubuğu uzamaz ve alttaki buton hep görünür.
        with st.container(height=360, border=False):
            for idx, item in enumerate(history_items):
                short_topic = item.get("topic", "Adsız")
                if len(short_topic) > 36:
                    short_topic = short_topic[:35] + "…"
                st.button(
                    f"{short_topic}\n({item.get('created_at', '')})",
                    key=f"hist_{idx}",
                    use_container_width=True,
                    on_click=_load_history_record,
                    args=(item,),
                )
        if st.button("Geçmişi Temizle", use_container_width=True):
            clear_history()
            st.rerun()

office_online, _ = is_pixel_office_online()
render_header(
    kicker="Multi-Agent Research Assistant",
    title="Çok Ajanlı Araştırma Asistanı",
    subtitle=(
        "Web kaynaklarından kanıt toplayan, bulguları karşılaştıran ve "
        "yapılandırılmış rapor üreten yerel araştırma ekibi."
    ),
    office_online=office_online,
    office_web_url=PIXEL_OFFICE_WEB_URL,
    model_name=OLLAMA_MODEL,
)

col_input, col_btn = st.columns([4.2, 1], vertical_alignment="bottom")
with col_input:
    topic = st.text_input(
        "Araştırma konusu",
        key="topic_input",
        placeholder="Örn: Türkiye'de yazılım mühendisliği iş imkanları 2026",
    )
with col_btn:
    start_clicked = st.button(
        "Araştır",
        type="primary",
        use_container_width=True,
        disabled=not bool(topic.strip()),
    )

p1, p2 = st.columns([1.2, 1.8], vertical_alignment="center")
with p1:
    tone = st.selectbox(
        "Anlatım Tonu",
        options=["academic", "clear", "technical"],
        format_func=lambda v: {
            "academic": "Akademik / Resmi",
            "clear": "Sade / Öğretici",
            "technical": "Teknik / Analitik",
        }[v],
    )
with p2:
    target_words = st.slider(
        "Hedef Uzunluk (yaklaşık kelime)",
        min_value=200,
        max_value=1200,
        value=500,
        step=50,
    )

with st.expander("Rapor Özelleştirme Seçenekleri (Opsiyonel)", expanded=False):
    focus_note = st.text_input(
        "Özel Odak / Yönlendirme",
        placeholder="Örn: Özellikle maliyet, riskler ve yeni mezun fırsatlarına odaklan",
    )
    c_opt1, c_opt2 = st.columns(2)
    with c_opt1:
        include_takeaways = st.checkbox(
            'En başa "Öne Çıkan 3 Bulgu" ekle',
            value=False,
        )
    with c_opt2:
        include_open_questions = st.checkbox(
            'Sonuna "Açık Kalan Sorular" ekle',
            value=False,
        )

if "research_result" not in st.session_state and not start_clicked:
    st.markdown('<div class="section-label">Örnek Konular</div>', unsafe_allow_html=True)
    chip_cols = st.columns(len(SUGGESTIONS))
    for col, sample in zip(chip_cols, SUGGESTIONS):
        with col:
            st.button(
                sample,
                key=f"chip_{sample[:16]}",
                use_container_width=True,
                on_click=_set_topic,
                args=(sample,),
            )

if start_clicked and topic.strip():
    clean_topic = topic.strip()
    st.session_state.pop("saved_pdf_path", None)

    options = ReportOptions(
        target_words=target_words,
        tone=tone,
        focus_note=focus_note.strip(),
        include_takeaways=include_takeaways,
        include_open_questions=include_open_questions,
    )

    step_states = {
        "planner": "pending",
        "researcher": "pending",
        "analyst": "pending",
        "writer": "pending",
        **({"critic": "pending"} if use_critic else {}),
    }
    stepper_slot = st.empty()
    stepper_slot.markdown(render_pipeline_stepper(step_states), unsafe_allow_html=True)
    status_box = st.status("Ajan ekibi başlatılıyor...", expanded=True)

    def _on_step(stage: str, state: str, note: str) -> None:
        step_states[stage] = state
        stepper_slot.markdown(
            render_pipeline_stepper(step_states), unsafe_allow_html=True
        )
        if note:
            prefix = {"running": "Başladı", "done": "Tamamlandı", "error": "Hata"}.get(
                state, state
            )
            status_box.write(f"**{stage.capitalize()}** ({prefix}): {note}")

    try:
        output = run_research(
            clean_topic,
            mode="pixel",
            language=lang_choice,
            use_subqueries=use_subqueries,
            max_results=max_sources,
            report_options=options,
            on_warning=st.warning,
            on_step=_on_step,
            use_critic=use_critic,
        )
        stepper_slot.markdown(
            render_pipeline_stepper(step_states, output.step_timings),
            unsafe_allow_html=True,
        )
        status_box.update(label="Araştırma tamamlandı.", state="complete", expanded=False)
        st.session_state["research_result"] = output
        save_history(
            {
                "topic": output.topic,
                "language": output.language,
                "body": output.body,
                "sources": output.sources,
                "full_markdown": output.full_markdown,
                "duration_seconds": output.duration_seconds,
                "agent_traces": output.agent_traces,
                "step_timings": output.step_timings,
                "tone": output.tone,
                "target_words": output.target_words,
                "focus_note": output.focus_note,
                "review": output.review,
                "pages_read": output.pages_read,
            }
        )
    except Exception as exc:
        status_box.update(label="Araştırma durduruldu.", state="error", expanded=True)
        st.error(f"Araştırma tamamlanamadı: {exc}")

result = st.session_state.get("research_result")
if result is not None:
    st.divider()
    render_metadata_bar(
        topic=result.topic,
        language=result.language,
        word_count=len(result.body.split()),
        source_count=len(result.sources),
        duration_seconds=result.duration_seconds,
        tone=result.tone,
        target_words=result.target_words,
        focus_note=result.focus_note,
    )

    st.caption(
        f"{len(result.sources)} kaynağın {result.pages_read} tanesinin tam metni okundu; "
        "diğerleri yalnızca arama özetiyle kullanıldı."
    )

    tab_report, tab_sources, tab_viz, tab_traces, tab_raw = st.tabs(
        ["Rapor", "Kaynaklar", "Görsel Analiz", "Ajan Günlüğü", "Ham Markdown"]
    )

    with tab_report:
        render_review_panel(result.review)
        with st.container(border=True):
            st.markdown(result.body)

    with tab_sources:
        render_sources(result.sources)

    with tab_viz:
        render_visual_analytics(
            body=result.body,
            sources=result.sources,
            traces=result.agent_traces,
            timings=result.step_timings,
        )

    with tab_traces:
        render_agent_traces(result.agent_traces)

    with tab_raw:
        st.code(result.full_markdown, language="markdown")

    st.write("")
    a1, a2, a3, a4 = st.columns([1.1, 1.2, 1.4, 0.9])
    with a1:
        st.download_button(
            "PDF İndir",
            data=_pdf_bytes(result.topic, result.full_markdown, result.language),
            file_name="research_report.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
    with a2:
        st.download_button(
            "Markdown İndir",
            data=result.full_markdown.encode("utf-8"),
            file_name="research_report.md",
            mime="text/markdown",
            use_container_width=True,
        )
    with a3:
        if st.button("outputs/ Klasörüne Kaydet", use_container_width=True):
            saved_path = save_pdf(result.topic, result.full_markdown, language=result.language)
            st.session_state["saved_pdf_path"] = str(saved_path)
    with a4:
        st.button("Temizle", use_container_width=True, on_click=_clear_report)

    if "saved_pdf_path" in st.session_state:
        st.success(f"Kaydedildi: {st.session_state['saved_pdf_path']}")