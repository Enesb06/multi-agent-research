"""Editorial UI theme and presentation components for Streamlit."""

from html import escape
from urllib.parse import urlparse

import streamlit as st

_EDITORIAL_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&family=Source+Serif+4:opsz,wght@8..60,500;8..60,600&display=swap');

:root {
  --bg: #F8F7F4;
  --surface: #FFFFFF;
  --surface-muted: #F1EFE9;
  --border: #E5E2DA;
  --border-strong: #CFCAC0;
  --ink: #18181B;
  --ink-muted: #5C5A54;
  --accent: #1E3A5F;
  --accent-hover: #162C49;
}

html, body, [class*="css"] {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
  color: var(--ink);
}

.stApp { background-color: var(--bg); }
[data-testid="stHeader"] { background: transparent; }
#MainMenu, footer, .stDeployButton { visibility: hidden; display: none; }

.block-container {
  max-width: 900px;
  padding-top: 2.2rem;
  padding-bottom: 4.5rem;
}

[data-testid="stSidebar"] {
  background-color: #F2F0EA;
  border-right: 1px solid var(--border);
}

.editorial-kicker {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.72rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--ink-muted);
  margin-bottom: 0.35rem;
}

.editorial-title {
  font-family: 'Source Serif 4', Georgia, serif;
  font-size: 2.15rem;
  font-weight: 600;
  line-height: 1.18;
  letter-spacing: -0.02em;
  color: var(--ink);
  margin: 0 0 0.45rem 0;
}

.editorial-subtitle {
  font-size: 0.96rem;
  color: var(--ink-muted);
  line-height: 1.5;
  margin-bottom: 1.25rem;
}

.status-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.6rem;
  margin-bottom: 1.4rem;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.3rem 0.7rem;
  border-radius: 999px;
  background: var(--surface);
  border: 1px solid var(--border);
  font-size: 0.78rem;
  font-weight: 500;
  color: var(--ink);
  text-decoration: none;
}
.status-pill:hover { border-color: var(--border-strong); }

.status-dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
.status-dot.online { background-color: #15803D; }
.status-dot.offline { background-color: #9CA3AF; }

/* Live 4-step pipeline */
.pipeline-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.6rem;
  margin: 0.75rem 0 0.5rem 0;
}
.pipe-step {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 0.65rem 0.75rem;
}
.pipe-step.running {
  border-color: var(--accent);
  background: #F4F7FA;
}
.pipe-step.done {
  border-color: #BBF7D0;
  background: #F6FEF9;
}
.pipe-step.error {
  border-color: #FECACA;
  background: #FEF2F2;
}
.pipe-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--ink);
}
.pipe-state {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.68rem;
  text-transform: uppercase;
  color: var(--ink-muted);
}
.pipe-step.running .pipe-state { color: var(--accent); }
.pipe-step.done .pipe-state { color: #15803D; }
.pipe-step.error .pipe-state { color: #B91C1C; }
.pipe-role {
  font-size: 0.74rem;
  color: var(--ink-muted);
  margin-top: 0.2rem;
}

/* Inputs & buttons */
[data-testid="stTextInput"] input {
  background-color: var(--surface);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  padding: 0.65rem 0.85rem;
  font-size: 0.95rem;
  color: var(--ink);
}
[data-testid="stTextInput"] input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px rgba(30, 58, 95, 0.12);
}

.stButton > button[kind="primary"] {
  background-color: var(--accent);
  border: 1px solid var(--accent);
  color: #FFFFFF;
  border-radius: 8px;
  font-weight: 500;
  padding: 0.55rem 1.15rem;
}
.stButton > button[kind="primary"]:hover {
  background-color: var(--accent-hover);
  border-color: var(--accent-hover);
}
.stButton > button[kind="primary"]:disabled {
  background-color: #D7D4CC;
  border-color: #D7D4CC;
  color: #7D7A72;
}

.stButton > button[kind="secondary"],
[data-testid="stDownloadButton"] > button {
  background-color: var(--surface);
  border: 1px solid var(--border-strong);
  color: var(--ink);
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.86rem;
}
.stButton > button[kind="secondary"]:hover,
[data-testid="stDownloadButton"] > button:hover {
  border-color: var(--accent);
  color: var(--accent);
  background-color: var(--surface);
}

/* Report paper surface + crisp tables */
[data-testid="stVerticalBlockBorderWrapper"] {
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 1.5rem 1.75rem;
}

[data-testid="stVerticalBlockBorderWrapper"] h1,
[data-testid="stVerticalBlockBorderWrapper"] h2,
[data-testid="stVerticalBlockBorderWrapper"] h3 {
  font-family: 'Source Serif 4', Georgia, serif;
  color: var(--ink);
  letter-spacing: -0.015em;
}
[data-testid="stVerticalBlockBorderWrapper"] h2 {
  font-size: 1.32rem;
  margin-top: 1.4rem;
  padding-bottom: 0.35rem;
  border-bottom: 1px solid var(--border);
}
[data-testid="stVerticalBlockBorderWrapper"] p,
[data-testid="stVerticalBlockBorderWrapper"] li {
  font-size: 0.96rem;
  line-height: 1.7;
  color: #262629;
}
[data-testid="stVerticalBlockBorderWrapper"] table {
  width: 100%;
  border-collapse: collapse;
  margin: 1rem 0;
  font-size: 0.88rem;
}
[data-testid="stVerticalBlockBorderWrapper"] th,
[data-testid="stVerticalBlockBorderWrapper"] td {
  border: 1px solid var(--border);
  padding: 0.55rem 0.7rem;
  text-align: left;
}
[data-testid="stVerticalBlockBorderWrapper"] th {
  background-color: var(--surface-muted);
  font-weight: 600;
}

.meta-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1.25rem;
  padding: 0.65rem 0.9rem;
  background-color: var(--surface-muted);
  border: 1px solid var(--border);
  border-radius: 8px;
  margin-bottom: 1rem;
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.76rem;
  color: var(--ink-muted);
}

.source-card {
  padding: 0.9rem 1rem;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  margin-bottom: 0.65rem;
}
.source-top {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  margin-bottom: 0.3rem;
}
.source-index {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.74rem;
  font-weight: 500;
  color: var(--accent);
  background: #EDF2F7;
  padding: 0.12rem 0.45rem;
  border-radius: 4px;
}
.source-domain {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.74rem;
  color: var(--ink-muted);
}
.source-title {
  font-weight: 600;
  font-size: 0.95rem;
  color: var(--ink);
  text-decoration: none;
  display: block;
  margin-bottom: 0.25rem;
}
.source-title:hover { color: var(--accent); text-decoration: underline; }
.source-snippet {
  font-size: 0.86rem;
  line-height: 1.5;
  color: var(--ink-muted);
  margin: 0;
}

[data-baseweb="tab-list"] { gap: 1.25rem; border-bottom: 1px solid var(--border); }
[data-baseweb="tab"] {
  font-size: 0.9rem;
  font-weight: 500;
  color: var(--ink-muted);
  padding-left: 0;
  padding-right: 0;
}
[aria-selected="true"] { color: var(--accent) !important; }

.section-label {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
  margin: 1rem 0 0.5rem 0;
}
</style>
"""

_STEP_META = (
    ("planner", "1. Planner", "Soruları planlar"),
    ("researcher", "2. Researcher", "Web kanıtı toplar"),
    ("analyst", "3. Analyst", "Bulguları kıyaslar"),
    ("writer", "4. Writer", "Raporu yazar"),
)


def apply_editorial_theme() -> None:
    st.markdown(_EDITORIAL_CSS, unsafe_allow_html=True)


def render_header(
    kicker: str,
    title: str,
    subtitle: str,
    office_online: bool | None = None,
    office_web_url: str | None = None,
    model_name: str | None = None,
) -> None:
    pills = []
    if office_online is not None and office_web_url:
        dot_cls = "online" if office_online else "offline"
        label = "Pixel Office bağlı" if office_online else "Pixel Office çevrimdışı"
        pills.append(
            f'<a class="status-pill" href="{escape(office_web_url)}" target="_blank">'
            f'<span class="status-dot {dot_cls}"></span>{escape(label)} · Ofisi aç ↗</a>'
        )
    if model_name:
        short_model = model_name.removeprefix("ollama/")
        pills.append(f'<span class="status-pill">Model: {escape(short_model)}</span>')

    pills_html = f'<div class="status-row">{"".join(pills)}</div>' if pills else ""
    st.markdown(
        f"""
        <div class="editorial-kicker">{escape(kicker)}</div>
        <h1 class="editorial-title">{escape(title)}</h1>
        <p class="editorial-subtitle">{escape(subtitle)}</p>
        {pills_html}
        """,
        unsafe_allow_html=True,
    )


def render_pipeline_stepper(statuses: dict[str, str]) -> str:
    """Return HTML for the 4-stage live agent stepper."""
    state_labels = {
        "pending": "Bekliyor",
        "running": "Çalışıyor",
        "done": "Tamam",
        "error": "Hata",
    }
    cards = []
    for key, title, role in _STEP_META:
        state = statuses.get(key, "pending")
        label = state_labels.get(state, state)
        cards.append(
            f'<div class="pipe-step {escape(state)}">'
            f'  <div class="pipe-head"><span>{escape(title)}</span>'
            f'  <span class="pipe-state">{escape(label)}</span></div>'
            f'  <div class="pipe-role">{escape(role)}</div>'
            f'</div>'
        )
    return f'<div class="pipeline-grid">{"".join(cards)}</div>'


def render_metadata_bar(
    topic: str,
    language: str,
    word_count: int,
    source_count: int,
    duration_seconds: float,
) -> None:
    lang_label = "Türkçe" if language == "Turkish" else "English"
    st.markdown(
        f"""
        <div class="meta-strip">
          <span>Konu: {escape(topic)}</span>
          <span>Dil: {escape(lang_label)}</span>
          <span>Kelime: {word_count}</span>
          <span>Kaynak: {source_count}</span>
          <span>Süre: {duration_seconds:.1f} sn</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sources(sources: list[dict]) -> None:
    if not sources:
        st.info("Bu araştırma için listelenecek web kaynağı bulunamadı.")
        return

    for idx, item in enumerate(sources, start=1):
        title = item.get("title") or "Başlıksız Kaynak"
        href = item.get("href") or "#"
        body = (item.get("body") or "").strip()
        domain = urlparse(href).netloc.removeprefix("www.") or "web"
        st.markdown(
            f"""
            <div class="source-card">
              <div class="source-top">
                <span class="source-index">[{idx}]</span>
                <span class="source-domain">{escape(domain)}</span>
              </div>
              <a class="source-title" href="{escape(href)}" target="_blank">{escape(title)}</a>
              <p class="source-snippet">{escape(body)}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_agent_traces(traces: dict[str, str]) -> None:
    if not traces:
        st.info("Bu kayıt için ajan ara çıktısı bulunmuyor.")
        return

    sections = (
        ("planner", "1. Planner — Oluşturulan Araştırma Soruları", True),
        ("search_queries", "Web'de Aranan Sorgular", True),
        ("researcher", "2. Researcher — Çıkarılan Kanıtlar", False),
        ("analyst", "3. Analyst — Eleştirel Analiz", False),
    )
    for key, title, expanded in sections:
        content = traces.get(key)
        if content:
            with st.expander(title, expanded=expanded):
                st.markdown(content)