"""Editorial UI theme, micro-animations, and data visualizations."""

from html import escape
import re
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

@keyframes fadeSlideUp {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

@keyframes pulseRing {
  0% { box-shadow: 0 0 0 0 rgba(30, 58, 95, 0.35); }
  70% { box-shadow: 0 0 0 6px rgba(30, 58, 95, 0); }
  100% { box-shadow: 0 0 0 0 rgba(30, 58, 95, 0); }
}

@keyframes shimmerFlow {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}

@keyframes growBar {
  from { transform: scaleX(0); }
  to { transform: scaleX(1); }
}

@keyframes flowDash {
  to { stroke-dashoffset: -24; }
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
  transition: border-color 0.2s ease, transform 0.15s ease;
}
.status-pill:hover { border-color: var(--border-strong); transform: translateY(-1px); }

.status-dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
.status-dot.online { background-color: #15803D; animation: pulseRing 2.4s infinite; }
.status-dot.offline { background-color: #9CA3AF; }

/* Animated 4-step pipeline */
.pipeline-wrap {
  margin: 0.75rem 0 0.65rem 0;
  animation: fadeSlideUp 0.28s ease-out;
}
.pipeline-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.6rem;
}
.pipe-step {
  position: relative;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 0.7rem 0.75rem;
  overflow: hidden;
  transition: border-color 0.25s ease, background-color 0.25s ease, transform 0.2s ease;
}
.pipe-step.running {
  border-color: var(--accent);
  background: #F4F7FA;
  transform: translateY(-2px);
}
.pipe-step.running::after {
  content: "";
  position: absolute;
  left: 0; right: 0; top: 0;
  height: 2.5px;
  background: linear-gradient(90deg, transparent, var(--accent), transparent);
  background-size: 200% 100%;
  animation: shimmerFlow 1.4s linear infinite;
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
.pipe-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.67rem;
  text-transform: uppercase;
  color: var(--ink-muted);
}
.pipe-dot {
  width: 6px; height: 6px; border-radius: 50%; background: #CBD5E1;
}
.pipe-step.running .pipe-badge { color: var(--accent); }
.pipe-step.running .pipe-dot { background: var(--accent); animation: pulseRing 1.4s infinite; }
.pipe-step.done .pipe-badge { color: #15803D; }
.pipe-step.done .pipe-dot { background: #15803D; }
.pipe-step.error .pipe-badge { color: #B91C1C; }
.pipe-step.error .pipe-dot { background: #B91C1C; }
.pipe-role {
  font-size: 0.74rem;
  color: var(--ink-muted);
  margin-top: 0.22rem;
}

/* Inputs & buttons */
[data-testid="stTextInput"] input {
  background-color: var(--surface);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  padding: 0.65rem 0.85rem;
  font-size: 0.95rem;
  color: var(--ink);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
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
  transition: background-color 0.18s ease, transform 0.12s ease;
}
.stButton > button[kind="primary"]:hover {
  background-color: var(--accent-hover);
  border-color: var(--accent-hover);
  transform: translateY(-1px);
}
.stButton > button[kind="primary"]:disabled {
  background-color: #D7D4CC;
  border-color: #D7D4CC;
  color: #7D7A72;
  transform: none;
}

.stButton > button[kind="secondary"],
[data-testid="stDownloadButton"] > button {
  background-color: var(--surface);
  border: 1px solid var(--border-strong);
  color: var(--ink);
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.86rem;
  transition: border-color 0.18s ease, color 0.18s ease, transform 0.12s ease;
}
.stButton > button[kind="secondary"]:hover,
[data-testid="stDownloadButton"] > button:hover {
  border-color: var(--accent);
  color: var(--accent);
  background-color: var(--surface);
  transform: translateY(-1px);
}

[data-testid="stExpander"] {
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
}

/* Report paper surface */
[data-testid="stVerticalBlockBorderWrapper"] {
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 1.5rem 1.75rem;
  animation: fadeSlideUp 0.35s ease-out;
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
  animation: fadeSlideUp 0.25s ease-out;
}

.source-card {
  padding: 0.9rem 1rem;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  margin-bottom: 0.65rem;
  animation: fadeSlideUp 0.3s ease-out;
  transition: border-color 0.2s ease, transform 0.15s ease;
}
.source-card:hover { border-color: var(--border-strong); transform: translateY(-1px); }
.source-top { display: flex; align-items: center; gap: 0.55rem; margin-bottom: 0.3rem; }
.source-index {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.74rem;
  font-weight: 500;
  color: var(--accent);
  background: #EDF2F7;
  padding: 0.12rem 0.45rem;
  border-radius: 4px;
}
.source-domain { font-family: 'JetBrains Mono', monospace; font-size: 0.74rem; color: var(--ink-muted); }
.source-title {
  font-weight: 600;
  font-size: 0.95rem;
  color: var(--ink);
  text-decoration: none;
  display: block;
  margin-bottom: 0.25rem;
}
.source-title:hover { color: var(--accent); text-decoration: underline; }
.source-snippet { font-size: 0.86rem; line-height: 1.5; color: var(--ink-muted); margin: 0; }

/* Visual analytics panels */
.viz-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 1.15rem 1.25rem;
  margin-bottom: 1rem;
  animation: fadeSlideUp 0.35s ease-out;
}
.viz-title {
  font-family: 'Source Serif 4', Georgia, serif;
  font-size: 1.08rem;
  font-weight: 600;
  color: var(--ink);
  margin: 0 0 0.2rem 0;
}
.viz-sub {
  font-size: 0.82rem;
  color: var(--ink-muted);
  margin: 0 0 0.9rem 0;
}
.bar-row {
  margin-bottom: 0.7rem;
}
.bar-meta {
  display: flex;
  justify-content: space-between;
  font-size: 0.82rem;
  margin-bottom: 0.28rem;
}
.bar-label { font-weight: 500; color: var(--ink); }
.bar-val { font-family: 'JetBrains Mono', monospace; font-size: 0.76rem; color: var(--ink-muted); }
.bar-track {
  width: 100%;
  height: 8px;
  background: var(--surface-muted);
  border-radius: 999px;
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  border-radius: 999px;
  transform-origin: left;
  animation: growBar 0.75s cubic-bezier(0.22, 1, 0.36, 1) forwards;
}
.flow-svg-line {
  stroke-dasharray: 6 6;
  animation: flowDash 1.1s linear infinite;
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
        f'<div class="editorial-kicker">{escape(kicker)}</div>'
        f'<h1 class="editorial-title">{escape(title)}</h1>'
        f'<p class="editorial-subtitle">{escape(subtitle)}</p>'
        f'{pills_html}',
        unsafe_allow_html=True,
    )


def render_pipeline_stepper(
    statuses: dict[str, str],
    timings: dict[str, float] | None = None,
) -> str:
    """Return animated HTML for the 4-stage live agent stepper."""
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
        if state == "done" and timings and key in timings:
            label = f"{timings[key]:.1f} sn"
        cards.append(
            f'<div class="pipe-step {escape(state)}">'
            f'<div class="pipe-head"><span>{escape(title)}</span>'
            f'<span class="pipe-badge"><span class="pipe-dot"></span>{escape(label)}</span></div>'
            f'<div class="pipe-role">{escape(role)}</div>'
            f'</div>'
        )
    return f'<div class="pipeline-wrap"><div class="pipeline-grid">{"".join(cards)}</div></div>'


def render_metadata_bar(
    topic: str,
    language: str,
    word_count: int,
    source_count: int,
    duration_seconds: float,
    tone: str = "academic",
    target_words: int | None = None,
    focus_note: str = "",
) -> None:
    lang_label = "Türkçe" if language == "Turkish" else "English"
    tone_labels = {
        "academic": "Akademik",
        "clear": "Sade",
        "technical": "Teknik",
    }
    words_label = (
        f"{word_count} (hedef ~{target_words})" if target_words else str(word_count)
    )
    focus_html = f"<span>Odak: {escape(focus_note)}</span>" if focus_note.strip() else ""
    st.markdown(
        f'<div class="meta-strip">'
        f'<span>Konu: {escape(topic)}</span>'
        f'<span>Dil: {escape(lang_label)}</span>'
        f'<span>Ton: {escape(tone_labels.get(tone, tone))}</span>'
        f'<span>Kelime: {escape(words_label)}</span>'
        f'<span>Kaynak: {source_count}</span>'
        f'<span>Süre: {duration_seconds:.1f} sn</span>'
        f'{focus_html}'
        f'</div>',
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
            f'<div class="source-card">'
            f'<div class="source-top">'
            f'<span class="source-index">[{idx}]</span>'
            f'<span class="source-domain">{escape(domain)}</span>'
            f'</div>'
            f'<a class="source-title" href="{escape(href)}" target="_blank">{escape(title)}</a>'
            f'<p class="source-snippet">{escape(body)}</p>'
            f'</div>',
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


def render_visual_analytics(
    body: str,
    sources: list[dict],
    traces: dict[str, str],
    timings: dict[str, float],
) -> None:
    """Render an animated SVG multi-agent workflow and timing/citation charts."""
    plan_lines = len([ln for ln in traces.get("planner", "").splitlines() if ln.strip()])
    facts_words = len(traces.get("researcher", "").split())
    analysis_words = len(traces.get("analyst", "").split())
    report_words = len(body.split())

    def _time_txt(key: str) -> str:
        return f"{timings[key]:.1f} sn" if key in timings else "—"

    svg_html = (
        '<div class="viz-card">'
        '<div class="viz-title">Çok Ajanlı Veri Akışı</div>'
        '<p class="viz-sub">Ajanlar arasındaki görev aktarımı ve üretilen çıktı yoğunluğu</p>'
        '<svg viewBox="0 0 820 118" width="100%" xmlns="http://www.w3.org/2000/svg">'
        '<line x1="170" y1="54" x2="215" y2="54" stroke="#1E3A5F" stroke-width="2" class="flow-svg-line"/>'
        '<line x1="375" y1="54" x2="420" y2="54" stroke="#1E3A5F" stroke-width="2" class="flow-svg-line"/>'
        '<line x1="580" y1="54" x2="625" y2="54" stroke="#1E3A5F" stroke-width="2" class="flow-svg-line"/>'
        '<rect x="10" y="16" width="160" height="76" rx="10" fill="#F8F7F4" stroke="#CFCAC0" stroke-width="1.2"/>'
        '<text x="24" y="40" font-size="13" font-weight="600" fill="#18181B" font-family="Inter, sans-serif">1. Planner</text>'
        f'<text x="24" y="60" font-size="11" fill="#5C5A54" font-family="JetBrains Mono, monospace">{plan_lines or 3} alt soru</text>'
        f'<text x="24" y="78" font-size="11" fill="#1E3A5F" font-family="JetBrains Mono, monospace">{escape(_time_txt("planner"))}</text>'
        '<rect x="215" y="16" width="160" height="76" rx="10" fill="#F8F7F4" stroke="#CFCAC0" stroke-width="1.2"/>'
        '<text x="229" y="40" font-size="13" font-weight="600" fill="#18181B" font-family="Inter, sans-serif">2. Researcher</text>'
        f'<text x="229" y="60" font-size="11" fill="#5C5A54" font-family="JetBrains Mono, monospace">{len(sources)} kaynak · {facts_words} kel.</text>'
        f'<text x="229" y="78" font-size="11" fill="#1E3A5F" font-family="JetBrains Mono, monospace">{escape(_time_txt("researcher"))}</text>'
        '<rect x="420" y="16" width="160" height="76" rx="10" fill="#F8F7F4" stroke="#CFCAC0" stroke-width="1.2"/>'
        '<text x="434" y="40" font-size="13" font-weight="600" fill="#18181B" font-family="Inter, sans-serif">3. Analyst</text>'
        f'<text x="434" y="60" font-size="11" fill="#5C5A54" font-family="JetBrains Mono, monospace">{analysis_words} kelime analiz</text>'
        f'<text x="434" y="78" font-size="11" fill="#1E3A5F" font-family="JetBrains Mono, monospace">{escape(_time_txt("analyst"))}</text>'
        '<rect x="625" y="16" width="180" height="76" rx="10" fill="#EDF2F7" stroke="#1E3A5F" stroke-width="1.4"/>'
        '<text x="639" y="40" font-size="13" font-weight="600" fill="#18181B" font-family="Inter, sans-serif">4. Writer</text>'
        f'<text x="639" y="60" font-size="11" fill="#5C5A54" font-family="JetBrains Mono, monospace">{report_words} kelime rapor</text>'
        f'<text x="639" y="78" font-size="11" fill="#1E3A5F" font-family="JetBrains Mono, monospace">{escape(_time_txt("writer"))}</text>'
        '</svg>'
        '</div>'
    )
    st.markdown(svg_html, unsafe_allow_html=True)

    col_left, col_right = st.columns(2)

    with col_left:
        stage_defs = (
            ("planner", "Planner", "#1E3A5F"),
            ("search", "Web Arama", "#335C81"),
            ("researcher", "Researcher", "#2B6CB0"),
            ("analyst", "Analyst", "#4A5568"),
            ("writer", "Writer", "#15803D"),
        )
        present = [(lbl, timings[k], clr) for k, lbl, clr in stage_defs if k in timings]
        if not present and timings:
            present = [(k.capitalize(), v, "#1E3A5F") for k, v in timings.items()]
        total_t = sum(v for _, v, _ in present) or 1.0

        bars_html = []
        for lbl, sec, clr in present:
            pct = max(4.0, (sec / total_t) * 100.0)
            bars_html.append(
                f'<div class="bar-row">'
                f'<div class="bar-meta"><span class="bar-label">{escape(lbl)}</span>'
                f'<span class="bar-val">{sec:.1f} sn ({(sec / total_t) * 100:.0f}%)</span></div>'
                f'<div class="bar-track"><div class="bar-fill" style="width:{pct:.1f}%;background:{clr};"></div></div>'
                f'</div>'
            )
        inner = (
            "".join(bars_html)
            if bars_html
            else '<p class="viz-sub">Bu kayıt için adım süresi verisi bulunmuyor.</p>'
        )
        st.markdown(
            '<div class="viz-card">'
            '<div class="viz-title">Ajan Süre Dağılımı</div>'
            '<p class="viz-sub">Her aşamanın toplam çalışma süresindeki payı</p>'
            f'{inner}</div>',
            unsafe_allow_html=True,
        )

    with col_right:
        cited_nums = [int(m) for m in re.findall(r"\[(\d+)\]", body)]
        counts = [cited_nums.count(i) for i in range(1, len(sources) + 1)]
        max_c = max(counts) if counts and max(counts) > 0 else 1

        cite_rows = []
        for idx, item in enumerate(sources, start=1):
            cnt = counts[idx - 1]
            domain = urlparse(item.get("href") or "").netloc.removeprefix("www.") or "web"
            pct = (cnt / max_c) * 100.0 if cnt > 0 else 0.0
            color = "#1E3A5F" if cnt > 0 else "#CBD5E1"
            cite_rows.append(
                f'<div class="bar-row">'
                f'<div class="bar-meta"><span class="bar-label">[{idx}] {escape(domain)}</span>'
                f'<span class="bar-val">{cnt} atıf</span></div>'
                f'<div class="bar-track"><div class="bar-fill" style="width:{pct:.1f}%;background:{color};"></div></div>'
                f'</div>'
            )
        cite_inner = (
            "".join(cite_rows)
            if cite_rows
            else '<p class="viz-sub">Kaynak listesi bulunmuyor.</p>'
        )
        st.markdown(
            '<div class="viz-card">'
            '<div class="viz-title">Kaynak Atıf Yoğunluğu</div>'
            '<p class="viz-sub">Nihai raporda her kaynağa yapılan [n] atıf sayısı</p>'
            f'{cite_inner}</div>',
            unsafe_allow_html=True,
        )