"""Gizemli koyu tema katmanı: hareketli ajan ağı arka planı.

JavaScript yok. Arka plan, `.stApp` üzerindeki iki pseudo-element ile çizilir:
  ::before -> yavaş akan aurora + soluk ızgara + vinyet (CSS)
  ::after  -> animasyonlu SVG (data-URI): ajan düğümleri, akan sinyaller,
              dönen "mühür" (5 ajanı temsil eden pentagram), süzülen glifler, toz.

Kullanım: ui.apply_editorial_theme() bu modülün `atmosphere_style()` çıktısını
mevcut CSS'in ARKASINA ekler, böylece eski sınıflar korunur, sadece görünüm değişir.
"""

from __future__ import annotations

import math
import random
from functools import lru_cache

MINT = "#2DD4BF"
AMBER = "#F5B93A"
VIOLET = "#8B7CF6"
STEEL = "#7FA6C9"

W, H = 1600, 900

# Gutter'larda süzülen "ajan" sözcükleri (monospace; SVG içinde web fontu yüklenmez)
_GLYPHS = [
    "planner()", "search → [1]", "∴", "◇", "trace.log", "0x7F3A", "kaynak?",
    "→ analyst", "evidence", "critic{}", "⌬", "δ", "query", "synthesize", "[3]", "∿",
]


def _r(v: float) -> str:
    """Boyutu küçük tutmak için sayıları yuvarla."""
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def _place(rng, n, x0, x1, y0, y1, dmin, avoid):
    pts: list[tuple[float, float]] = []
    tries = 0
    while len(pts) < n and tries < 4000:
        tries += 1
        p = (rng.uniform(x0, x1), rng.uniform(y0, y1))
        if any((p[0] - cx) ** 2 + (p[1] - cy) ** 2 < (rad + 14) ** 2 for cx, cy, rad in avoid):
            continue
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 >= dmin**2 for q in pts):
            pts.append(p)
    return pts


def _sigil(cx: float, cy: float, R: float, animated: bool, flip: int = 1) -> str:
    """Dönen mühür: halkalar + pentagram (5 ajan) + radar süpürmesi + göz."""

    def rot(dur: int, direction: int) -> str:
        if not animated:
            return ""
        a, b = (0, 360) if direction > 0 else (360, 0)
        return (
            f"<animateTransform attributeName='transform' type='rotate' "
            f"from='{a}' to='{b}' dur='{dur}s' repeatCount='indefinite'/>"
        )

    out = [f"<g transform='translate({_r(cx)},{_r(cy)})'>"]

    # dış noktalı halka + tik halkası
    out.append(
        f"<g><circle r='{_r(R)}' fill='none' stroke='{STEEL}' stroke-opacity='.30' "
        f"stroke-dasharray='2 9'/>{rot(140, flip)}</g>"
    )
    out.append(
        f"<g><circle r='{_r(R * .93)}' fill='none' stroke='{STEEL}' stroke-opacity='.20' "
        f"stroke-width='7' stroke-dasharray='1 11'/>{rot(220, -flip)}</g>"
    )
    # orta halka
    out.append(
        f"<g><circle r='{_r(R * .74)}' fill='none' stroke='{MINT}' stroke-opacity='.34' "
        f"stroke-dasharray='46 12 6 12'/>{rot(90, -flip)}</g>"
    )
    out.append(f"<circle r='{_r(R * .5)}' fill='none' stroke='{VIOLET}' stroke-opacity='.28'/>")

    # pentagram: Planner, Researcher, Analyst, Writer, Critic
    rp = R * .74
    pts = [
        (rp * math.cos(math.radians(-90 + 72 * i)), rp * math.sin(math.radians(-90 + 72 * i)))
        for i in range(5)
    ]
    star = " ".join(f"{_r(pts[(i * 2) % 5][0])},{_r(pts[(i * 2) % 5][1])}" for i in range(6))
    nodes = "".join(
        f"<circle cx='{_r(x)}' cy='{_r(y)}' r='4' fill='{AMBER}' fill-opacity='.9'/>"
        f"<circle cx='{_r(x)}' cy='{_r(y)}' r='9' fill='none' stroke='{AMBER}' stroke-opacity='.4'>"
        + (
            f"<animate attributeName='r' values='6;15;6' dur='{4 + i * .6:.1f}s' repeatCount='indefinite'/>"
            f"<animate attributeName='stroke-opacity' values='.55;0;.55' dur='{4 + i * .6:.1f}s' repeatCount='indefinite'/>"
            if animated
            else ""
        )
        + "</circle>"
        for i, (x, y) in enumerate(pts)
    )
    out.append(
        f"<g><polyline points='{star}' fill='none' stroke='{AMBER}' stroke-opacity='.34' stroke-width='1'/>"
        f"{nodes}{rot(180, flip)}</g>"
    )

    # radar süpürmesi
    if animated:
        wedges = []
        for k in range(7):
            a1 = math.radians(-k * 5)
            a0 = math.radians(-(k + 1) * 5)
            x0, y0 = R * .93 * math.cos(a0), R * .93 * math.sin(a0)
            x1, y1 = R * .93 * math.cos(a1), R * .93 * math.sin(a1)
            op = .16 * (1 - k / 7)
            wedges.append(
                f"<path d='M0,0 L{_r(x0)},{_r(y0)} A{_r(R * .93)},{_r(R * .93)} 0 0 1 {_r(x1)},{_r(y1)} Z' "
                f"fill='{MINT}' fill-opacity='{op:.3f}'/>"
            )
        out.append(
            f"<g>{''.join(wedges)}<line x1='0' y1='0' x2='{_r(R * .93)}' y2='0' stroke='{MINT}' "
            f"stroke-opacity='.5'/>{rot(11, 1)}</g>"
        )

    # merkezdeki "göz"
    pulse = (
        f"<animate attributeName='r' values='{_r(R * .07)};{_r(R * .12)};{_r(R * .07)}' dur='5s' repeatCount='indefinite'/>"
        if animated
        else ""
    )
    out.append(
        f"<circle r='{_r(R * .09)}' fill='none' stroke='{MINT}' stroke-opacity='.6'>{pulse}</circle>"
        f"<circle r='{_r(R * .028)}' fill='{AMBER}' fill-opacity='.9'/>"
    )
    out.append("</g>")
    return "".join(out)


def _cluster(rng, pts, animated: bool, drift_dur: int) -> str:
    """Bir düğüm kümesi: kenarlar, akan paketler, düğümler (tek grup olarak süzülür)."""
    # kenarlar: her düğüm en yakın 2 komşusuna bağlanır
    edges: set[tuple[int, int]] = set()
    for i, p in enumerate(pts):
        near = sorted(
            (j for j in range(len(pts)) if j != i),
            key=lambda j: (pts[j][0] - p[0]) ** 2 + (pts[j][1] - p[1]) ** 2,
        )[:2]
        for j in near:
            d = math.dist(p, pts[j])
            if d < 270:
                edges.add((min(i, j), max(i, j)))

    parts: list[str] = []
    if animated:
        dx, dy = rng.choice([(10, -12), (-12, 9), (9, 11)])
        parts.append(
            f"<g><animateTransform attributeName='transform' type='translate' "
            f"values='0 0;{dx} {dy};{-dx} {-dy // 2};0 0' dur='{drift_dur}s' repeatCount='indefinite'/>"
        )
    else:
        parts.append("<g>")

    for (a, b) in sorted(edges):
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dashed = rng.random() < .35 and animated
        if dashed:
            parts.append(
                f"<line x1='{_r(x1)}' y1='{_r(y1)}' x2='{_r(x2)}' y2='{_r(y2)}' stroke='{AMBER}' "
                f"stroke-opacity='.30' stroke-dasharray='3 7'>"
                f"<animate attributeName='stroke-dashoffset' from='0' to='-20' dur='2.2s' repeatCount='indefinite'/></line>"
            )
        else:
            parts.append(
                f"<line x1='{_r(x1)}' y1='{_r(y1)}' x2='{_r(x2)}' y2='{_r(y2)}' stroke='{MINT}' stroke-opacity='.2'/>"
            )
        if animated and rng.random() < .75:
            if rng.random() < .5:
                x1, y1, x2, y2 = x2, y2, x1, y1
            dur = rng.uniform(3.2, 7.5)
            begin = -rng.uniform(0, dur)
            parts.append(
                f"<circle r='2.4' fill='{AMBER}'>"
                f"<animateMotion path='M{_r(x1)},{_r(y1)} L{_r(x2)},{_r(y2)}' dur='{dur:.1f}s' begin='{begin:.1f}s' repeatCount='indefinite'/>"
                f"<animate attributeName='opacity' values='0;1;1;0' keyTimes='0;.15;.85;1' dur='{dur:.1f}s' begin='{begin:.1f}s' repeatCount='indefinite'/>"
                f"</circle>"
            )

    for i, (x, y) in enumerate(pts):
        is_agent = i % 4 == 0
        if is_agent:
            dur = rng.uniform(3, 5.5)
            pulse = (
                f"<animate attributeName='r' values='5;16;5' dur='{dur:.1f}s' begin='{-rng.uniform(0, dur):.1f}s' repeatCount='indefinite'/>"
                f"<animate attributeName='stroke-opacity' values='.6;0;.6' dur='{dur:.1f}s' begin='{-rng.uniform(0, dur):.1f}s' repeatCount='indefinite'/>"
                if animated
                else ""
            )
            parts.append(
                f"<circle cx='{_r(x)}' cy='{_r(y)}' r='5' fill='none' stroke='{AMBER}' stroke-opacity='.5'>{pulse}</circle>"
                f"<circle cx='{_r(x)}' cy='{_r(y)}' r='3.6' fill='{AMBER}' fill-opacity='.92'/>"
            )
        else:
            twinkle = (
                f"<animate attributeName='fill-opacity' values='.35;.95;.35' dur='{rng.uniform(2.5, 6):.1f}s' "
                f"begin='{-rng.uniform(0, 5):.1f}s' repeatCount='indefinite'/>"
                if animated
                else ""
            )
            parts.append(
                f"<circle cx='{_r(x)}' cy='{_r(y)}' r='2.5' fill='{MINT}' fill-opacity='.7'>{twinkle}</circle>"
            )
    parts.append("</g>")
    return "".join(parts)


@lru_cache(maxsize=2)
def _build_svg(animated: bool) -> str:
    rng = random.Random(11)

    right_sigil = (1395, 300, 175)
    left_sigil = (185, 720, 112)
    avoid = [right_sigil, left_sigil]

    left_pts = _place(rng, 13, 24, 350, 30, 870, 98, avoid)
    right_pts = _place(rng, 13, 1250, 1580, 30, 870, 98, avoid)

    out = [
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {W} {H}' preserveAspectRatio='xMidYMid slice'>"
    ]
    out.append(_cluster(rng, left_pts, animated, 29))
    out.append(_cluster(rng, right_pts, animated, 37))
    out.append(_sigil(*right_sigil, animated=animated, flip=1))
    out.append(_sigil(*left_sigil, animated=animated, flip=-1))

    # süzülen glifler (sadece gutter'larda)
    for i, text in enumerate(_GLYPHS):
        left = i % 2 == 0
        x = rng.uniform(40, 330) if left else rng.uniform(1270, 1560)
        y = rng.uniform(120, 820)
        size = rng.choice([12, 13, 15])
        if animated:
            dur = rng.uniform(20, 34)
            begin = -rng.uniform(0, dur)
            out.append(
                f"<text x='{_r(x)}' y='{_r(y)}' font-family='ui-monospace,Menlo,Consolas,monospace' "
                f"font-size='{size}' fill='{STEEL}' text-anchor='middle' opacity='0'>{text}"
                f"<animateTransform attributeName='transform' type='translate' values='0 40;0 -70' dur='{dur:.0f}s' begin='{begin:.0f}s' repeatCount='indefinite'/>"
                f"<animate attributeName='opacity' values='0;.4;.4;0' keyTimes='0;.2;.8;1' dur='{dur:.0f}s' begin='{begin:.0f}s' repeatCount='indefinite'/>"
                f"</text>"
            )
        else:
            out.append(
                f"<text x='{_r(x)}' y='{_r(y)}' font-family='ui-monospace,Menlo,Consolas,monospace' "
                f"font-size='{size}' fill='{STEEL}' text-anchor='middle' opacity='.22'>{text}</text>"
            )

    # yıldız tozu
    for _ in range(46):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        r = rng.choice([.7, .9, 1.2, 1.5])
        if animated:
            dur = rng.uniform(3, 9)
            out.append(
                f"<circle cx='{_r(x)}' cy='{_r(y)}' r='{r}' fill='#CFE3F7'>"
                f"<animate attributeName='opacity' values='.08;.7;.08' dur='{dur:.1f}s' begin='{-rng.uniform(0, dur):.1f}s' repeatCount='indefinite'/>"
                f"</circle>"
            )
        else:
            out.append(f"<circle cx='{_r(x)}' cy='{_r(y)}' r='{r}' fill='#CFE3F7' opacity='.3'/>")

    out.append("</svg>")
    return "".join(out)


def _data_uri(svg: str) -> str:
    """CSS url("...") içine güvenli yerleştir (yalnızca gerekli karakterler kodlanır)."""
    enc = (
        svg.replace("%", "%25")
        .replace("#", "%23")
        .replace("<", "%3C")
        .replace(">", "%3E")
        .replace('"', "'")
    )
    return f'url("data:image/svg+xml,{enc}")'


_CSS = """
<style>
/* ===================== v3 katmanı: gizemli koyu tema + hareketli ajan ağı ===================== */
:root {
  --bg: #060B16;
  --surface: rgba(14, 26, 43, .62);
  --surface-muted: rgba(255, 255, 255, .05);
  --border: rgba(143, 179, 217, .16);
  --border-strong: rgba(143, 179, 217, .30);
  --ink: #E8EEF6;
  --ink-muted: #93A6BE;
  --accent: #2DD4BF;
  --accent-hover: #5EEAD4;
}

@property --ang { syntax: '<angle>'; initial-value: 0deg; inherits: false; }

@keyframes auroraShift {
  0%   { background-position: 0% 0%, 100% 0%, 100% 100%, 0% 100%, 0 0, 0 0, 0 0; }
  50%  { background-position: 30% 20%, 70% 25%, 75% 70%, 25% 80%, 0 0, 0 0, 0 0; }
  100% { background-position: 10% 35%, 90% 10%, 60% 90%, 40% 60%, 0 0, 0 0, 0 0; }
}
@keyframes heroSpin { to { --ang: 360deg; } }
@keyframes ctaGlow {
  0%, 100% { box-shadow: 0 8px 24px -10px rgba(45,212,191,.55), 0 0 0 0 rgba(45,212,191,.35); }
  50%      { box-shadow: 0 8px 30px -8px rgba(45,212,191,.75), 0 0 0 7px rgba(45,212,191,0); }
}
@keyframes chipPulse {
  0%, 100% { opacity: .45; transform: scale(.85); }
  50%      { opacity: 1;   transform: scale(1.15); }
}
@keyframes caret { 0%, 49% { opacity: 1; } 50%, 100% { opacity: 0; } }

/* --- sahne --- */
html, body { background: #060B16; }
.stApp {
  background: #060B16 !important;
  isolation: isolate;
  color: var(--ink);
}
.stApp::before {
  content: "";
  position: fixed; inset: 0; z-index: 0; pointer-events: none;
  background:
    radial-gradient(42% 38% at 12% 18%, rgba(45,212,191,.17), transparent 70%),
    radial-gradient(38% 42% at 88% 12%, rgba(139,124,246,.16), transparent 70%),
    radial-gradient(45% 40% at 78% 92%, rgba(245,185,58,.10), transparent 70%),
    radial-gradient(40% 35% at 20% 88%, rgba(56,110,190,.15), transparent 70%),
    linear-gradient(rgba(143,179,217,.040) 1px, transparent 1px),
    linear-gradient(90deg, rgba(143,179,217,.040) 1px, transparent 1px),
    radial-gradient(120% 95% at 50% 42%, transparent 55%, rgba(2,5,12,.65) 100%);
  background-size: 150% 150%, 150% 150%, 150% 150%, 150% 150%, 56px 56px, 56px 56px, 100% 100%;
  background-repeat: no-repeat, no-repeat, no-repeat, no-repeat, repeat, repeat, no-repeat;
  animation: auroraShift 32s ease-in-out infinite alternate;
}
.stApp::after {
  content: "";
  position: fixed; inset: 0; z-index: 0; pointer-events: none;
  background: __BG_ANIMATED__ center / cover no-repeat;
  opacity: .95;
}
[data-testid="stAppViewContainer"] { position: relative; z-index: 1; background: transparent !important; }
[data-testid="stMain"], [data-testid="stMainBlockContainer"], .main { background: transparent !important; }
[data-testid="stHeader"] { background: transparent !important; }

@media (max-width: 900px) { .stApp::after { opacity: .5; } }
@media (prefers-reduced-motion: reduce) {
  .stApp::before { animation: none; }
  .stApp::after { background-image: __BG_STATIC__; }
}

/* --- metin: sıfır özgüllükle (eski sınıfları ezmesin) --- */
:where(.stApp) :where(p, li, label, h1, h2, h3, h4, span, td, th) { color: var(--ink); }
:where(.stApp) :where([data-testid="stCaptionContainer"], small) { color: var(--ink-muted); }
:where([data-testid="stMarkdownContainer"]) a { color: var(--accent); }

/* --- kenar çubuğu --- */
[data-testid="stSidebar"] {
  background: rgba(7, 13, 24, .60) !important;
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border-right: 1px solid var(--border);
}
[data-testid="stSidebar"] > div { background: transparent !important; }
[data-testid="stSidebar"] hr { border-color: var(--border); }
/* üstteki boşluğu daralt (kapatma düğmesi yine görünür) */
[data-testid="stSidebarHeader"] { height: 2.5rem; min-height: 0; padding-top: .5rem; padding-bottom: 0; }
[data-testid="stSidebarUserContent"] { padding-top: .25rem; }
[data-testid="stSidebarUserContent"] h3 { padding-top: 0; }
[data-testid="stSidebar"] hr { margin: 1rem 0 .5rem 0 !important; }
/* tarayıcının kendi ince çubuğu yerine aşağıdaki görünür çubuk kullanılsın */
[data-testid="stSidebarContent"], .stApp * { scrollbar-width: auto !important; scrollbar-color: auto !important; }
/* kaydırma çubukları macOS'ta da hep görünsün */
.stApp ::-webkit-scrollbar { width: 8px; height: 8px; }
.stApp ::-webkit-scrollbar-track { background: transparent; }
.stApp ::-webkit-scrollbar-thumb { background: rgba(127, 216, 204, .35); border-radius: 8px; }
.stApp ::-webkit-scrollbar-thumb:hover { background: rgba(127, 216, 204, .6); }
/* rapor kartı: ilk başlığın üstünde boşluk kalmasın */
.st-key-report_card [data-testid="stMarkdownContainer"] > :first-child,
.st-key-report_card h2:first-of-type { margin-top: 0 !important; padding-top: 0 !important; }
/* sonuç başlığı: konu + dört bilgi kartı; metin kutudan taşmaz, dar ekranda 2x2 olur */
.result-head { margin: 2.75rem 0 1.25rem 0; }
.result-kicker { font-family: 'JetBrains Mono', monospace; font-size: .72rem; letter-spacing: .1em; text-transform: uppercase; color: var(--accent); margin-bottom: .35rem; }
.result-title { font-size: 1.35rem; font-weight: 600; color: var(--ink); line-height: 1.3; overflow-wrap: anywhere; }
.result-focus { font-size: .85rem; color: var(--ink-muted); margin-top: .3rem; overflow-wrap: anywhere; }
.result-cards { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .75rem; margin-top: .9rem; }
.result-card { background: rgba(255,255,255,.04); border: 1px solid var(--border); border-radius: 12px; padding: .8rem 1rem; min-width: 0; }
.result-card-label { font-size: .78rem; color: var(--ink-muted); }
.result-card-value { font-size: 1.55rem; font-weight: 600; color: var(--accent); line-height: 1.25; margin-top: .15rem; overflow-wrap: anywhere; }
.result-card-value.small { font-size: 1.15rem; color: var(--ink); padding: .2rem 0 .1rem 0; }
.result-card-sub { font-size: .78rem; color: var(--ink-muted); margin-top: .15rem; overflow-wrap: anywhere; }
@media (max-width: 760px) { .result-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
/* Streamlit'in "Deploy" butonu */
[data-testid="stAppDeployButton"] { display: none !important; }

/* --- hero: cam yüzey + dönen ışık çizgisi + parlayan başlık --- */
.hero {
  background:
    radial-gradient(60% 90% at 8% 0%, rgba(45,212,191,.20), transparent 60%),
    radial-gradient(50% 80% at 100% 100%, rgba(245,185,58,.12), transparent 60%),
    radial-gradient(40% 70% at 70% 0%, rgba(139,124,246,.14), transparent 65%),
    linear-gradient(135deg, rgba(8,17,31,.80), rgba(14,28,50,.70));
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border: 1px solid rgba(143,179,217,.12);
  box-shadow: 0 28px 70px -30px rgba(0,0,0,.85), inset 0 1px 0 rgba(255,255,255,.05);
}
.hero::before {
  content: "";
  position: absolute; inset: 0;
  border-radius: 16px;
  padding: 1.2px;
  background: conic-gradient(from var(--ang), transparent 0 72%, rgba(45,212,191,.9) 86%, rgba(245,185,58,.9) 92%, transparent 100%);
  -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  -webkit-mask-composite: xor;
          mask: linear-gradient(#000 0 0) content-box exclude, linear-gradient(#000 0 0);
  animation: heroSpin 7s linear infinite;
  pointer-events: none;
}
.hero .editorial-kicker::after {
  content: "▍";
  margin-left: .25rem;
  color: var(--mint);
  animation: caret 1.1s steps(1) infinite;
}
.hero .editorial-title {
  background: linear-gradient(90deg, #FFFFFF 0%, #A7F0E6 30%, #F7DC9B 55%, #FFFFFF 80%);
  background-size: 220% 100%;
  -webkit-background-clip: text; background-clip: text;
  -webkit-text-fill-color: transparent; color: transparent;
  animation: shimmerFlow 9s linear infinite;
  filter: drop-shadow(0 0 22px rgba(45,212,191,.22));
}

/* ajan rozetleri */
.agent-chips { display: flex; flex-wrap: wrap; gap: .45rem; margin: 0 0 1rem; }
.agent-chip {
  display: inline-flex; align-items: center; gap: .45rem;
  padding: .26rem .65rem;
  border-radius: 999px;
  font-family: 'JetBrains Mono', monospace;
  font-size: .72rem; letter-spacing: .02em;
  color: #CFE0F3;
  background: rgba(255,255,255,.05);
  border: 1px solid rgba(143,179,217,.20);
}
.agent-chip i {
  width: 6px; height: 6px; border-radius: 50%;
  background: var(--mint);
  box-shadow: 0 0 8px var(--mint);
  animation: chipPulse 2.6s ease-in-out infinite;
}
.agent-chip:nth-child(2) i { animation-delay: .35s; }
.agent-chip:nth-child(3) i { animation-delay: .7s; background: var(--signal); box-shadow: 0 0 8px var(--signal); }
.agent-chip:nth-child(4) i { animation-delay: 1.05s; }
.agent-chip:nth-child(5) i { animation-delay: 1.4s; background: var(--signal); box-shadow: 0 0 8px var(--signal); }

/* canlı ağ paneli de cam olsun */
.net {
  background: linear-gradient(160deg, rgba(8,17,31,.82), rgba(16,32,56,.72));
  border: 1px solid rgba(143,179,217,.14);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  box-shadow: 0 24px 60px -30px rgba(0,0,0,.85);
}
.net-orb { background: rgba(20,38,62,.9); }

/* --- girdiler --- */
[data-testid="stTextInput"] input {
  background: rgba(255,255,255,.045);
  border: 1px solid var(--border-strong);
  color: var(--ink);
  backdrop-filter: blur(6px);
}
[data-testid="stTextInput"] input::placeholder { color: #6A7E99; }
[data-testid="stTextInput"] input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(45,212,191,.15), 0 0 26px rgba(45,212,191,.14);
}
[data-baseweb="select"] > div,
[data-baseweb="input"] { background-color: rgba(255,255,255,.045) !important; border-color: var(--border-strong) !important; }
[data-baseweb="select"] * { color: var(--ink) !important; }

/* --- butonlar --- */
.stButton > button[kind="primary"],
button[data-testid="stBaseButton-primary"] {
  background: linear-gradient(135deg, #2DD4BF, #14B8A6);
  border: 0;
  color: #04201C;
  font-weight: 600;
  animation: ctaGlow 3.4s ease-in-out infinite;
}
.stButton > button[kind="primary"] p,
button[data-testid="stBaseButton-primary"] p { color: #04201C; }
.stButton > button[kind="primary"]:hover,
button[data-testid="stBaseButton-primary"]:hover {
  background: linear-gradient(135deg, #5EEAD4, #2DD4BF);
  color: #04201C;
}
.stButton > button[kind="primary"]:disabled,
button[data-testid="stBaseButton-primary"]:disabled {
  background: rgba(255,255,255,.06);
  color: #5B6B80;
  animation: none; box-shadow: none;
}
.stButton > button[kind="primary"]:disabled p,
button[data-testid="stBaseButton-primary"]:disabled p { color: #5B6B80; }

.stButton > button[kind="secondary"],
button[data-testid="stBaseButton-secondary"],
[data-testid="stDownloadButton"] > button {
  background: rgba(255,255,255,.05);
  border: 1px solid var(--border-strong);
  color: var(--ink);
  backdrop-filter: blur(6px);
}
.stButton > button[kind="secondary"]:hover,
button[data-testid="stBaseButton-secondary"]:hover,
[data-testid="stDownloadButton"] > button:hover {
  background: rgba(45,212,191,.10);
  border-color: var(--accent);
  color: var(--accent);
}

/* --- yüzeyler (cam) --- */
[data-testid="stExpander"] {
  background: var(--surface);
  border: 1px solid var(--border);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}
/* rapor kartı: eski Streamlit'te stVerticalBlockBorderWrapper, yenisinde stLayoutWrapper > stVerticalBlock */
:is([data-testid="stVerticalBlockBorderWrapper"], [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"]) {
  background: linear-gradient(180deg, rgba(14,26,43,.78), rgba(9,17,31,.80));
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 1.5rem 1.75rem;
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  box-shadow: 0 28px 70px -36px rgba(0,0,0,.9);
}
:is([data-testid="stVerticalBlockBorderWrapper"], [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"]) :is(h1, h2, h3) {
  font-family: 'Source Serif 4', Georgia, serif;
  color: #FFFFFF;
  letter-spacing: -.015em;
}
:is([data-testid="stVerticalBlockBorderWrapper"], [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"]) h2 {
  font-size: 1.32rem;
  margin-top: 1.4rem;
  padding-bottom: .35rem;
  border-bottom: 1px solid var(--border);
}
:is([data-testid="stVerticalBlockBorderWrapper"], [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"]) :is(p, li) {
  font-size: .96rem; line-height: 1.7; color: #D3DEEC;
}
:is([data-testid="stVerticalBlockBorderWrapper"], [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"]) table {
  width: 100%; border-collapse: collapse; margin: 1rem 0; font-size: .88rem;
}
:is([data-testid="stVerticalBlockBorderWrapper"], [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"]) :is(th, td) {
  border: 1px solid var(--border); padding: .55rem .7rem; text-align: left;
}
:is([data-testid="stVerticalBlockBorderWrapper"], [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"]) th {
  background-color: rgba(255,255,255,.06); font-weight: 600;
}

.meta-strip { background: rgba(255,255,255,.04); border-color: var(--border); border-left: 3px solid var(--accent); color: var(--ink-muted); backdrop-filter: blur(6px); }
.source-card, .viz-card, .review-card {
  background: var(--surface);
  border-color: var(--border);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}
.review-card { color: var(--ink); }
.source-index { background: rgba(45,212,191,.14); color: var(--accent); }
.source-title { color: var(--ink); }
.source-snippet, .source-domain { color: var(--ink-muted); }
.bar-label { color: var(--ink); }
.bar-track { background: rgba(255,255,255,.07); }
.bar-fill { filter: brightness(1.6) saturate(1.15); }

/* görsel analiz SVG'si koyu zemine uyarlanır */
.viz-card svg rect[fill="#F3F5F7"] { fill: rgba(255,255,255,.05); stroke: rgba(143,179,217,.28); }
.viz-card svg rect[fill="#E6F4F2"] { fill: rgba(45,212,191,.12); stroke: #2DD4BF; }
.viz-card svg text[fill="#0E1A2B"] { fill: #FFFFFF; }
.viz-card svg text[fill="#566273"] { fill: #93A6BE; }
.viz-card svg text[fill="#0F766E"] { fill: #2DD4BF; }
.viz-card svg line { stroke: #2DD4BF; }

/* sekmeler, kod, uyarılar */
[data-baseweb="tab-list"] { border-bottom-color: var(--border); }
[data-baseweb="tab"] { color: var(--ink-muted); }
[aria-selected="true"] { color: var(--accent) !important; }
[data-baseweb="tab-highlight"] { background-color: var(--accent) !important; }
[data-testid="stCode"], [data-testid="stCode"] pre { background: rgba(3,8,17,.75) !important; }
[data-testid="stAlert"] { background: rgba(255,255,255,.05); border: 1px solid var(--border); }
[data-testid="stStatus"], [data-testid="stStatusWidget"] { background: var(--surface); border-color: var(--border); }
.section-label { color: var(--ink-muted); }

::selection { background: rgba(45,212,191,.35); color: #fff; }
</style>
"""


def atmosphere_style() -> str:
    """Eski temanın ARKASINA eklenecek <style> bloğu."""
    return (
        _CSS.replace("__BG_ANIMATED__", _data_uri(_build_svg(True)))
        .replace("__BG_STATIC__", _data_uri(_build_svg(False)))
    )


AGENT_CHIPS_HTML = (
    '<div class="agent-chips">'
    '<span class="agent-chip"><i></i>Planner</span>'
    '<span class="agent-chip"><i></i>Researcher</span>'
    '<span class="agent-chip"><i></i>Analyst</span>'
    '<span class="agent-chip"><i></i>Writer</span>'
    '<span class="agent-chip"><i></i>Critic</span>'
    "</div>"
)