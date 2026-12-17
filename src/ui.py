"""Editorial UI theme, micro-animations, and data visualizations."""

from html import escape
import re
from urllib.parse import urlparse

import streamlit as st

from src.atmosphere import AGENT_CHIPS_HTML, atmosphere_style
from src.review import parse_issues

_EDITORIAL_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700&family=IBM+Plex+Sans:wght@400;500;600&family=JetBrains+Mono:wght@400;500&family=Source+Serif+4:opsz,wght@8..60,500;8..60,600&display=swap');

:root {
  --bg: #F3F5F7;
  --surface: #FFFFFF;
  --surface-muted: #EAEEF2;
  --border: #DDE2E8;
  --border-strong: #C5CCD6;
  --ink: #0E1A2B;
  --ink-muted: #566273;
  --accent: #0F766E;
  --accent-hover: #0B5E58;
}

@keyframes fadeSlideUp {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

@keyframes pulseRing {
  0% { box-shadow: 0 0 0 0 rgba(15, 118, 110, 0.35); }
  70% { box-shadow: 0 0 0 6px rgba(15, 118, 110, 0); }
  100% { box-shadow: 0 0 0 0 rgba(15, 118, 110, 0); }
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
  background-color: #EAEEF2;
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
  box-shadow: 0 0 0 2px rgba(15, 118, 110, 0.12);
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
  background-color: #D5DAE0;
  border-color: #D5DAE0;
  color: #7B8794;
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
  background: #E6F4F2;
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

/* ===================== v2 katmanı: koyu hero + canlı ajan ağı ===================== */
:root {
  --bg: #F3F5F7;
  --surface-muted: #EAEEF2;
  --border: #DDE2E8;
  --border-strong: #C5CCD6;
  --ink: #0E1A2B;
  --ink-muted: #566273;
  --accent: #0F766E;
  --accent-hover: #0B5E58;
  --signal: #F5B93A;
  --mint: #2DD4BF;
}

@keyframes drift {
  0%, 100% { background-position: 0% 0%, 100% 100%, 50% 50%; }
  50% { background-position: 35% 25%, 65% 75%, 50% 50%; }
}
@keyframes orbit { to { transform: rotate(360deg); } }
@keyframes breathe {
  0%, 100% { box-shadow: 0 0 0 0 rgba(245,185,58,.45), 0 0 22px rgba(245,185,58,.22); }
  50% { box-shadow: 0 0 0 10px rgba(245,185,58,0), 0 0 34px rgba(245,185,58,.38); }
}
@keyframes travel {
  0% { left: -6px; opacity: 0; }
  15%, 85% { opacity: 1; }
  100% { left: calc(100% - 2px); opacity: 0; }
}
@keyframes travelV {
  0% { top: -6px; opacity: 0; }
  15%, 85% { opacity: 1; }
  100% { top: calc(100% - 2px); opacity: 0; }
}
@keyframes pop { 0% { transform: scale(0); } 70% { transform: scale(1.25); } 100% { transform: scale(1); } }
@keyframes blink { 0%, 80%, 100% { opacity: .25; } 40% { opacity: 1; } }

html, body, [class*="css"] { font-family: 'IBM Plex Sans', -apple-system, BlinkMacSystemFont, sans-serif; }
.editorial-title, .viz-title { font-family: 'Bricolage Grotesque', 'IBM Plex Sans', sans-serif; }

/* Hero */
.hero {
  position: relative;
  overflow: hidden;
  border-radius: 16px;
  padding: 1.9rem 2rem 1.6rem;
  margin-bottom: 1.4rem;
  color: #E8EEF6;
  background:
    radial-gradient(60% 90% at 10% 0%, rgba(45,212,191,.24), transparent 60%),
    radial-gradient(50% 80% at 95% 100%, rgba(245,185,58,.16), transparent 60%),
    linear-gradient(135deg, #0E1A2B, #14273F);
  background-size: 150% 150%, 150% 150%, 100% 100%;
  animation: drift 22s ease-in-out infinite;
}
.hero .editorial-kicker {
  color: #8FB3D9;
  text-transform: none;
  letter-spacing: .02em;
}
.hero .editorial-title {
  color: #FFFFFF;
  font-weight: 700;
  font-size: 2.45rem;
  letter-spacing: -.028em;
  line-height: 1.1;
}
.hero .editorial-subtitle { color: #B7C5D8; max-width: 62ch; margin-bottom: 1.1rem; }
.hero .status-row { margin-bottom: 0; }
.hero .status-pill {
  background: rgba(255,255,255,.08);
  border-color: rgba(255,255,255,.18);
  color: #E8EEF6;
}
.hero .status-pill:hover { border-color: rgba(255,255,255,.4); }
.hero .status-dot.online { background-color: var(--mint); }

/* Canlı ajan ağı (stepper) */
.net {
  background: linear-gradient(160deg, #0E1A2B, #122238);
  border-radius: 14px;
  padding: 1.1rem 1.25rem 1.3rem;
  margin: .9rem 0 .8rem;
  color: #E8EEF6;
}
.net-bar {
  height: 3px;
  background: rgba(255,255,255,.1);
  border-radius: 99px;
  overflow: hidden;
  margin-bottom: .95rem;
}
.net-bar > span {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, var(--mint), var(--signal));
  border-radius: 99px;
  transition: width .8s cubic-bezier(.22, 1, .36, 1);
}
.net-headline {
  font-family: 'Bricolage Grotesque', 'IBM Plex Sans', sans-serif;
  font-size: 1.05rem;
  font-weight: 600;
  color: #FFFFFF;
  margin-bottom: 1rem;
}
.net-headline small {
  display: block;
  font-family: 'IBM Plex Sans', sans-serif;
  font-weight: 400;
  font-size: .8rem;
  color: #9FB2C9;
  margin-top: .15rem;
}
.net-track {
  display: grid;
  grid-template-columns: 1fr 44px 1fr 44px 1fr 44px 1fr;
  align-items: start;
}
.net-node { text-align: center; min-width: 0; }
.net-orb {
  position: relative;
  width: 54px; height: 54px;
  margin: 0 auto .55rem;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: #16263B;
  border: 1px solid rgba(255,255,255,.14);
  color: #7C90A8;
  transition: background .4s ease, color .4s ease, border-color .4s ease;
}
.net-orb svg {
  width: 24px; height: 24px;
  stroke: currentColor; fill: none;
  stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round;
}
.net-node.running .net-orb {
  color: var(--signal);
  border-color: var(--signal);
  animation: breathe 2s ease-in-out infinite;
}
.net-node.running .net-orb::before {
  content: "";
  position: absolute; inset: -6px;
  border-radius: 50%;
  border: 2px solid transparent;
  border-top-color: var(--signal);
  border-right-color: rgba(245,185,58,.35);
  animation: orbit 1.3s linear infinite;
}
.net-node.done .net-orb { color: #0E1A2B; background: var(--mint); border-color: var(--mint); }
.net-node.done .net-orb::after,
.net-node.error .net-orb::after {
  position: absolute; right: -4px; bottom: -4px;
  width: 18px; height: 18px;
  border-radius: 50%;
  background: #FFFFFF;
  font-size: 11px; font-weight: 700;
  display: grid; place-items: center;
  animation: pop .35s ease-out;
}
.net-node.done .net-orb::after { content: "✓"; color: var(--accent); }
.net-node.error .net-orb { color: #FFFFFF; background: #DC2626; border-color: #DC2626; }
.net-node.error .net-orb::after { content: "!"; color: #DC2626; }
.net-name { font-weight: 600; font-size: .9rem; color: #FFFFFF; }
.net-role { font-size: .75rem; color: #8FA3BA; margin-top: .1rem; }
.net-state {
  font-family: 'JetBrains Mono', monospace;
  font-size: .72rem;
  margin-top: .4rem;
  color: #8FA3BA;
}
.net-node.running .net-state { color: var(--signal); }
.net-node.done .net-state { color: var(--mint); }
.net-node.error .net-state { color: #FCA5A5; }
.dots i {
  display: inline-block;
  width: 3px; height: 3px;
  border-radius: 50%;
  background: currentColor;
  margin-left: 3px;
  animation: blink 1.2s infinite;
}
.dots i:nth-child(2) { animation-delay: .2s; }
.dots i:nth-child(3) { animation-delay: .4s; }

.net-track.n5 { grid-template-columns: 1fr 44px 1fr 44px 1fr 44px 1fr 44px 1fr; }
.net-link {
  position: relative;
  height: 2px;
  margin-top: 26px;
  background: repeating-linear-gradient(90deg, rgba(255,255,255,.2) 0 4px, transparent 4px 8px);
}
.net-link.done { background: var(--mint); }
.net-link.active { background: rgba(245,185,58,.35); }
.net-link.active::after {
  content: "";
  position: absolute; top: -3px;
  width: 8px; height: 8px;
  border-radius: 50%;
  background: var(--signal);
  box-shadow: 0 0 10px var(--signal);
  animation: travel 1.1s ease-in-out infinite;
}

@media (max-width: 640px) {
  .hero { padding: 1.4rem 1.2rem; }
  .hero .editorial-title { font-size: 1.8rem; }
  .net-track, .net-track.n5 { grid-template-columns: 1fr; }
  .net-link {
    width: 2px; height: 26px;
    margin: .3rem auto;
    background: repeating-linear-gradient(180deg, rgba(255,255,255,.2) 0 4px, transparent 4px 8px);
  }
  .net-link.done { background: var(--mint); }
  .net-link.active { background: rgba(245,185,58,.35); }
  .net-link.active::after { top: 0; left: -3px; animation: travelV 1.1s ease-in-out infinite; }
}

/* Critic denetim kartı */
.review-card {
  background: #FFFFFF;
  border: 1px solid var(--border);
  border-left: 4px solid var(--accent);
  border-radius: 10px;
  padding: .8rem 1rem;
  margin-bottom: .8rem;
  font-size: .92rem;
  line-height: 1.5;
}
.review-card.warn { border-left-color: var(--signal); }
.review-card.bad { border-left-color: #DC2626; }
.review-card b { font-family: 'Bricolage Grotesque', 'IBM Plex Sans', sans-serif; }
.review-card small { display: block; color: var(--ink-muted); margin-top: .2rem; }

/* Sakinleştirme: her karta animasyon/hover-zıplama yok; hareket sadece anlam taşıyan yerde */
.source-card, .viz-card { animation: none; }
.source-card:hover { transform: none; border-color: var(--accent); }
.meta-strip { border-left: 3px solid var(--accent); }
[data-baseweb="tab-highlight"] { background-color: var(--accent) !important; }

@media (prefers-reduced-motion: reduce) {
  .hero, .net-orb, .net-orb::before, .net-orb::after, .net-link::after,
  .dots i, .bar-fill, .flow-svg-line { animation: none !important; }
  .net-bar > span { transition: none; }
}
</style>
"""

_STEP_META = (
    ("planner", "1. Planner", "Soruları planlar"),
    ("researcher", "2. Researcher", "Web kanıtı toplar"),
    ("analyst", "3. Analyst", "Bulguları kıyaslar"),
    ("writer", "4. Writer", "Raporu yazar"),
)
_CRITIC_META = ("critic", "5. Critic", "Kaynaklarla denetler")


def apply_editorial_theme() -> None:
    st.markdown(_EDITORIAL_CSS + atmosphere_style(), unsafe_allow_html=True)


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
        f'<div class="hero">'
        f'<div class="editorial-kicker">{escape(kicker)}</div>'
        f'<h1 class="editorial-title">{escape(title)}</h1>'
        f'<p class="editorial-subtitle">{escape(subtitle)}</p>'
        f'{AGENT_CHIPS_HTML}'
        f'{pills_html}'
        f'</div>',
        unsafe_allow_html=True,
    )


_NODE_ICONS = {
    "planner": '<path d="M4 6h10M4 12h16M4 18h8"/><circle cx="19" cy="6" r="1.3"/>',
    "researcher": '<circle cx="11" cy="11" r="6"/><path d="M16 16l5 5"/>',
    "analyst": '<path d="M5 20V10M12 20V4M19 20v-7"/>',
    "writer": '<path d="M4 20l1-4L16 5l3 3L8 19l-4 1z"/><path d="M14 7l3 3"/>',
    "critic": '<path d="M12 3l7 3v5c0 5-3.5 8-7 10-3.5-2-7-5-7-10V6l7-3z"/><path d="M9 12l2 2 4-4"/>',
}


def render_pipeline_stepper(
    statuses: dict[str, str],
    timings: dict[str, float] | None = None,
) -> str:
    """Return animated HTML for the live agent network (4 agents, 5 with Critic)."""
    meta = _STEP_META + ((_CRITIC_META,) if "critic" in statuses else ())
    state_labels = {"pending": "Bekliyor", "running": "Çalışıyor", "done": "Tamam", "error": "Hata"}
    keys = [k for k, _, _ in meta]
    states = [statuses.get(k, "pending") for k in keys]
    done_n = states.count("done")
    running_n = states.count("running")
    progress = (done_n + 0.5 * running_n) / len(keys) * 100

    if "error" in states:
        headline, sub = "Bir aşamada hata oluştu", "Ayrıntı için durum kutusuna bak."
    elif done_n == len(keys):
        total = sum((timings or {}).values())
        headline = "Rapor hazır"
        sub = f"{len(keys)} ajan görevini tamamladı" + (f" · toplam {total:.1f} sn" if total else "")
    elif running_n:
        idx = states.index("running")
        headline = f"{meta[idx][1].split('. ', 1)[-1]} çalışıyor"
        sub = meta[idx][2]
    else:
        headline, sub = "Ekip hazırlanıyor", "Ajanlar sırayla çalışacak."

    parts = []
    for i, (key, title, role) in enumerate(meta):
        state = states[i]
        label = escape(state_labels.get(state, state))
        if state == "done" and timings and key in timings:
            label = f"{timings[key]:.1f} sn"
        dots = '<span class="dots"><i></i><i></i><i></i></span>' if state == "running" else ""
        parts.append(
            f'<div class="net-node {escape(state)}">'
            f'<div class="net-orb"><svg viewBox="0 0 24 24" aria-hidden="true">{_NODE_ICONS[key]}</svg></div>'
            f'<div class="net-name">{escape(title.split(". ", 1)[-1])}</div>'
            f'<div class="net-role">{escape(role)}</div>'
            f'<div class="net-state">{label}{dots}</div>'
            f'</div>'
        )
        if i < len(keys) - 1:
            if states[i] == "done" and states[i + 1] == "done":
                link = "done"
            elif states[i] == "done" and states[i + 1] == "running":
                link = "active"
            else:
                link = ""
            parts.append(f'<div class="net-link {link}"></div>')

    return (
        '<div class="net">'
        f'<div class="net-bar"><span style="width:{progress:.0f}%"></span></div>'
        f'<div class="net-headline">{escape(headline)}<small>{escape(sub)}</small></div>'
        f'<div class="net-track{" n5" if len(keys) == 5 else ""}">{"".join(parts)}</div>'
        '</div>'
    )


def render_metadata_bar(
    topic: str,
    language: str,
    word_count: int,
    source_count: int,
    duration_seconds: float,
    tone: str = "academic",
    target_words: int | None = None,
    focus_note: str = "",
    pages_read: int | None = None,
    agent_count: int | None = None,
) -> None:
    """Sonuç başlığı: konu + dört bilgi kartı (kelime, kaynak, süre, dil·ton)."""
    lang_label = "Türkçe" if language == "Turkish" else "English"
    tone_labels = {"academic": "Akademik", "clear": "Sade", "technical": "Teknik"}

    if pages_read is None or not source_count:
        source_sub = ""
    elif pages_read >= source_count:
        source_sub = "tümü tam metin"
    else:
        source_sub = f"{pages_read} tam metin, {source_count - pages_read} özet"
    secs = int(round(duration_seconds))
    duration = f"{secs // 60} dk {secs % 60} sn" if secs >= 60 else f"{secs} sn"

    def card(label: str, value: str, sub: str = "", small: bool = False) -> str:
        value_cls = "result-card-value small" if small else "result-card-value"
        return (
            f'<div class="result-card"><div class="result-card-label">{escape(label)}</div>'
            f'<div class="{value_cls}">{escape(value)}</div>'
            + (f'<div class="result-card-sub">{escape(sub)}</div>' if sub else "")
            + "</div>"
        )

    cards = "".join(
        [
            card("Kelime", str(word_count), f"hedef ~{target_words}" if target_words else ""),
            card("Kaynak", str(source_count), source_sub),
            card("Süre", duration, f"{agent_count} ajan" if agent_count else ""),
            card("Dil · Ton", lang_label, tone_labels.get(tone, tone), small=True),
        ]
    )
    focus_html = (
        f'<div class="result-focus">Odak: {escape(focus_note)}</div>' if focus_note.strip() else ""
    )
    st.markdown(
        f'<div class="result-head"><div class="result-kicker">Araştırma sonucu</div>'
        f'<div class="result-title">{escape(topic)}</div>{focus_html}'
        f'<div class="result-cards">{cards}</div></div>',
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
        read_label = "tam metin okundu" if item.get("page_fetched") else "yalnızca arama özeti"
        if item.get("engine") == "tavily":
            read_label += " · Tavily"
        st.markdown(
            f'<div class="source-card">'
            f'<div class="source-top">'
            f'<span class="source-index">[{idx}]</span>'
            f'<span class="source-domain">{escape(domain)} · {read_label}</span>'
            f'</div>'
            f'<a class="source-title" href="{escape(href)}" target="_blank">{escape(title)}</a>'
            f'<p class="source-snippet">{escape(body)}</p>'
            f'</div>',
            unsafe_allow_html=True,
        )


def render_review_panel(review: dict) -> None:
    """Show what the Critic found and what the Writer changed (no-op if Critic was off)."""
    if not review or not review.get("enabled"):
        return

    issues = int(review.get("issues", 0))
    removed = review.get("removed_citations") or []
    note = review.get("note", "")

    if review.get("error"):
        tone, head = "bad", "Critic çalıştırılamadı"
        detail = "Rapor ilk taslak olarak korundu."
    elif issues == 0:
        tone, head = "", "Critic ajanı raporu kaynaklarla karşılaştırdı: sorun bulunmadı"
        detail = ""
    elif review.get("revised"):
        tone, head = "", "Critic ajanı sorunları buldu ve Writer raporu yeniden revize etti"
        detail = "Aşağıdaki rapor revize edilmiş sürümdür."
    elif removed and not note:
        tone, head = "", "Critic desteksiz iddia bulmadı"
        detail = ""
    else:
        tone, head = "", "Critic ajanı sorunları buldu"
        detail = note or "Rapor ilk taslak olarak korundu."

    if removed:
        nums = ", ".join(f"[{n}]" for n in removed)
        extra = f"Var olmayan kaynak atıfları otomatik silindi: {nums}"
        detail = f"{detail} {extra}".strip()
    auto_removed = review.get("auto_removed") or []
    if auto_removed:
        detail = f"{detail} Kaynakta geçmeyen sayı içeren cümleler kodla silindi.".strip()
    if review.get("followup_sources"):
        detail = (
            f"{detail} Researcher, Critic'in önerdiği sorgularla "
            "ek kaynak aradı."
        ).strip()

    unresolved = review.get("unresolved") or []
    if unresolved:
        tone = "warn"
        detail = f"{detail} {len(unresolved)} sorun revizyonda düzeltilemedi; ayrıntılar aşağıda.".strip()
    st.markdown(
        f'<div class="review-card {tone}"><b>{escape(head)}</b>'
        + (f"<small>{escape(detail)}</small>" if detail else "")
        + "</div>",
        unsafe_allow_html=True,
    )

    issue_list = review.get("issue_list") or []
    dismissed = review.get("dismissed") or []
    parts: list[tuple[str, str, object]] = []
    if unresolved:
        parts.append(("Düzeltilemeyen", f"{len(unresolved)} düzeltilemeyen sorun", unresolved))
    if issue_list:
        parts.append(("Critic'in bulguları", f"{len(issue_list)} bulgu", issue_list))
    if auto_removed:
        parts.append(("Kodla silinen cümleler", f"{len(auto_removed)} silinen cümle", auto_removed))
    if dismissed:
        parts.append(("Elenen bulgular", f"{len(dismissed)} elenen bulgu", dismissed))
    if review.get("draft"):
        parts.append(("İlk taslak", "ilk taslak", review["draft"]))
    if not parts:
        return

    # Ayrıntılar tek kutuda: rapor yukarıda kalır, her bölüm kendi sekmesinde açılır.
    summary = " · ".join(p[1] for p in parts)
    with st.expander(f"Denetim ayrıntıları · {summary}", expanded=False):
        for tab, (name, _, content) in zip(st.tabs([p[0] for p in parts]), parts):
            with tab:
                if name == "İlk taslak":
                    st.markdown(content)
                elif name == "Elenen bulgular":
                    for item in content:
                        st.markdown(f"- *{item.get('reason', '')}*: {item.get('issue', '')}")
                else:
                    for item in content:
                        st.markdown(f"- {item}")
    return


def render_agent_traces(traces: dict[str, str]) -> None:
    if not traces:
        st.info("Bu kayıt için ajan ara çıktısı bulunmuyor.")
        return

    sections = (
        ("planner", "1. Planner — Oluşturulan Araştırma Soruları", True),
        ("search_queries", "Web'de Aranan Sorgular", True),
        ("researcher", "2. Researcher — Çıkarılan Kanıtlar", False),
        ("analyst", "3. Analyst — Eleştirel Analiz", False),
        ("critic", "5. Critic — Ham Denetim Çıktısı", False),
        ("followup", "Critic → Researcher — Ek Kanıt Araması", False),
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

    critic_txt = (
        f"{len(parse_issues(traces['critic']))} bulgu" if traces.get("critic") else "çalışmadı"
    )

    def _time_txt(key: str) -> str:
        return f"{timings[key]:.1f} sn" if key in timings else "—"

    svg_html = (
        '<div class="viz-card">'
        '<div class="viz-title">Çok Ajanlı Veri Akışı</div>'
        '<p class="viz-sub">Ajanlar arasındaki görev aktarımı ve üretilen çıktı yoğunluğu</p>'
        '<svg viewBox="0 0 1030 118" width="100%" xmlns="http://www.w3.org/2000/svg">'
        '<line x1="170" y1="54" x2="215" y2="54" stroke="#0F766E" stroke-width="2" class="flow-svg-line"/>'
        '<line x1="375" y1="54" x2="420" y2="54" stroke="#0F766E" stroke-width="2" class="flow-svg-line"/>'
        '<line x1="580" y1="54" x2="625" y2="54" stroke="#0F766E" stroke-width="2" class="flow-svg-line"/>'
        '<rect x="10" y="16" width="160" height="76" rx="10" fill="#F3F5F7" stroke="#C5CCD6" stroke-width="1.2"/>'
        '<text x="24" y="40" font-size="13" font-weight="600" fill="#0E1A2B" font-family="IBM Plex Sans, sans-serif">1. Planner</text>'
        f'<text x="24" y="60" font-size="11" fill="#566273" font-family="JetBrains Mono, monospace">{plan_lines or 3} alt soru</text>'
        f'<text x="24" y="78" font-size="11" fill="#0F766E" font-family="JetBrains Mono, monospace">{escape(_time_txt("planner"))}</text>'
        '<rect x="215" y="16" width="160" height="76" rx="10" fill="#F3F5F7" stroke="#C5CCD6" stroke-width="1.2"/>'
        '<text x="229" y="40" font-size="13" font-weight="600" fill="#0E1A2B" font-family="IBM Plex Sans, sans-serif">2. Researcher</text>'
        f'<text x="229" y="60" font-size="11" fill="#566273" font-family="JetBrains Mono, monospace">{len(sources)} kaynak · {facts_words} kel.</text>'
        f'<text x="229" y="78" font-size="11" fill="#0F766E" font-family="JetBrains Mono, monospace">{escape(_time_txt("researcher"))}</text>'
        '<rect x="420" y="16" width="160" height="76" rx="10" fill="#F3F5F7" stroke="#C5CCD6" stroke-width="1.2"/>'
        '<text x="434" y="40" font-size="13" font-weight="600" fill="#0E1A2B" font-family="IBM Plex Sans, sans-serif">3. Analyst</text>'
        f'<text x="434" y="60" font-size="11" fill="#566273" font-family="JetBrains Mono, monospace">{analysis_words} kelime analiz</text>'
        f'<text x="434" y="78" font-size="11" fill="#0F766E" font-family="JetBrains Mono, monospace">{escape(_time_txt("analyst"))}</text>'
        '<rect x="625" y="16" width="180" height="76" rx="10" fill="#E6F4F2" stroke="#0F766E" stroke-width="1.4"/>'
        '<text x="639" y="40" font-size="13" font-weight="600" fill="#0E1A2B" font-family="IBM Plex Sans, sans-serif">4. Writer</text>'
        f'<text x="639" y="60" font-size="11" fill="#566273" font-family="JetBrains Mono, monospace">{report_words} kelime rapor</text>'
        f'<text x="639" y="78" font-size="11" fill="#0F766E" font-family="JetBrains Mono, monospace">{escape(_time_txt("writer"))}</text>'
        '<line x1="805" y1="54" x2="850" y2="54" stroke="#0F766E" stroke-width="2" class="flow-svg-line"/>'
        '<rect x="850" y="16" width="170" height="76" rx="10" fill="#F3F5F7" stroke="#C5CCD6" stroke-width="1.2"/>'
        '<text x="864" y="40" font-size="13" font-weight="600" fill="#0E1A2B" font-family="IBM Plex Sans, sans-serif">5. Critic</text>'
        f'<text x="864" y="60" font-size="11" fill="#566273" font-family="JetBrains Mono, monospace">{escape(critic_txt)}</text>'
        f'<text x="864" y="78" font-size="11" fill="#0F766E" font-family="JetBrains Mono, monospace">{escape(_time_txt("critic"))}</text>'
        '</svg>'
        '</div>'
    )
    st.markdown(svg_html, unsafe_allow_html=True)

    col_left, col_right = st.columns(2)

    with col_left:
        stage_defs = (
            ("planner", "Planner", "#0F766E"),
            ("search", "Web Arama", "#335C81"),
            ("researcher", "Researcher", "#2B6CB0"),
            ("analyst", "Analyst", "#4A5568"),
            ("writer", "Writer", "#15803D"),
            ("critic", "Critic", "#B45309"),
            ("revision", "Revizyon", "#0B5E58"),
        )
        present = [(lbl, timings[k], clr) for k, lbl, clr in stage_defs if k in timings]
        if not present and timings:
            present = [(k.capitalize(), v, "#0F766E") for k, v in timings.items()]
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
            color = "#0F766E" if cnt > 0 else "#CBD5E1"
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