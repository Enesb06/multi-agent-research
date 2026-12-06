"""Streamlit UI for the standard Multi-Agent Research Assistant."""

import streamlit as st

from src.config import OLLAMA_MODEL
from src.crew import run_research
from src.pdf_report import make_pdf, save_pdf
from src.ui import (
    apply_editorial_theme,
    render_header,
    render_metadata_bar,
    render_sources,
)

st.set_page_config(page_title="Multi-Agent Research Assistant", layout="centered")
apply_editorial_theme()


@st.cache_data(show_spinner=False, max_entries=16)
def _pdf_bytes(topic: str, markdown: str, language: str) -> bytes:
    """PDF yalnızca içerik değişince yeniden üretilir (Streamlit her etkileşimde scripti baştan çalıştırır)."""
    return make_pdf(topic, markdown, language)


render_header(
    kicker="Multi-Agent Research Assistant",
    title="Çok Ajanlı Araştırma Asistanı",
    subtitle="Researcher, Analyst ve Writer ajanlarıyla yerel web araştırması.",
    model_name=OLLAMA_MODEL,
)

col_input, col_btn = st.columns([4.2, 1], vertical_alignment="bottom")
with col_input:
    topic = st.text_input("Araştırma konusu", placeholder="Konuyu yazın...")
with col_btn:
    start_clicked = st.button(
        "Araştır",
        type="primary",
        use_container_width=True,
        disabled=not bool(topic.strip()),
    )

if start_clicked and topic.strip():
    with st.spinner("Ajanlar çalışıyor (1-3 dk)..."):
        st.session_state["std_result"] = run_research(topic.strip(), mode="standard")

result = st.session_state.get("std_result")
if result is not None:
    st.divider()
    render_metadata_bar(
        topic=result.topic,
        language=result.language,
        word_count=len(result.body.split()),
        source_count=len(result.sources),
        duration_seconds=result.duration_seconds,
    )

    tab_report, tab_sources = st.tabs(["Rapor", "Kaynaklar"])
    with tab_report:
        with st.container(border=True):
            st.markdown(result.body)
    with tab_sources:
        render_sources(result.sources)

    st.write("")
    c1, c2 = st.columns(2)
    with c1:
        st.download_button(
            "PDF İndir",
            data=_pdf_bytes(result.topic, result.full_markdown, result.language),
            file_name="report.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
    with c2:
        if st.button("outputs/ Klasörüne Kaydet", use_container_width=True):
            path = save_pdf(result.topic, result.full_markdown, language=result.language)
            st.success(f"Kaydedildi: {path}")