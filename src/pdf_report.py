"""PDF report generation: Markdown rendering, Unicode (Turkish) fonts, clickable links."""

import logging
import re
from datetime import datetime
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.config import OUTPUTS_DIR

LOG = logging.getLogger(__name__)

INK = colors.HexColor("#0E1A2B")
MUTED = colors.HexColor("#566273")
ACCENT = colors.HexColor("#0F766E")
RULE = colors.HexColor("#DDE2E8")
SOFT_BG = colors.HexColor("#EAEEF2")

# ---------------------------------------------------------------- fonts
_TR_FALLBACK = str.maketrans("ğĞşŞıİ", "gGsSiI")  # Helvetica'da olmayan harfler
_TR_SLUG = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
_TURKISH_CHARS = set("çğıöşüÇĞİÖŞÜ")


def _fam(directory: Path, regular: str, bold: str, italic: str, bold_italic: str):
    return tuple(directory / n for n in (regular, bold, italic, bold_italic))


_DEJAVU = ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans-Oblique.ttf", "DejaVuSans-BoldOblique.ttf")
_ARIAL_MAC = ("Arial.ttf", "Arial Bold.ttf", "Arial Italic.ttf", "Arial Bold Italic.ttf")

# Sırayla denenir. Projeye `assets/fonts/` altına DejaVuSans*.ttf koyarsan her makinede aynı görünür.
_FONT_FAMILIES = [
    _fam(Path(__file__).resolve().parent.parent / "assets" / "fonts", *_DEJAVU),
    _fam(Path("C:/Windows/Fonts"), "arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"),
    _fam(Path("C:/Windows/Fonts"), "segoeui.ttf", "segoeuib.ttf", "segoeuii.ttf", "segoeuiz.ttf"),
    _fam(Path("/System/Library/Fonts/Supplemental"), *_ARIAL_MAC),
    _fam(Path("/Library/Fonts"), *_ARIAL_MAC),
    _fam(Path("/usr/share/fonts/truetype/dejavu"), *_DEJAVU),
    _fam(Path("/usr/share/fonts/TTF"), *_DEJAVU),
    _fam(
        Path("/usr/share/fonts/truetype/liberation"),
        "LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf",
        "LiberationSans-Italic.ttf", "LiberationSans-BoldItalic.ttf",
    ),
]


@lru_cache(maxsize=1)
def _register_fonts() -> tuple[str, str, bool]:
    """Register the first available Unicode TTF family. Returns (regular, bold, unicode_ok)."""
    families = list(_FONT_FAMILIES)
    try:  # matplotlib kuruluysa DejaVu'yu içinde taşır
        import matplotlib

        families.append(_fam(Path(matplotlib.get_data_path()) / "fonts" / "ttf", *_DEJAVU))
    except Exception:
        pass

    for regular, bold, italic, bold_italic in families:
        if not regular.is_file():
            continue
        try:
            pdfmetrics.registerFont(TTFont("App", str(regular)))
            for name, path in (("App-Bold", bold), ("App-Italic", italic), ("App-BoldItalic", bold_italic)):
                pdfmetrics.registerFont(TTFont(name, str(path if path.is_file() else regular)))
            pdfmetrics.registerFontFamily(
                "App", normal="App", bold="App-Bold", italic="App-Italic", boldItalic="App-BoldItalic"
            )
            return "App", "App-Bold", True
        except Exception as exc:
            LOG.warning("Font yüklenemedi (%s): %s", regular, exc)

    LOG.warning(
        "Unicode TTF font bulunamadı; Türkçe karakterler (ğ, ş, ı) ASCII'ye çevrilecek. "
        "Çözüm: assets/fonts/ klasörüne DejaVuSans.ttf (+ -Bold, -Oblique, -BoldOblique) koy."
    )
    return "Helvetica", "Helvetica-Bold", False


def pdf_font_ok() -> bool:
    """True if a Unicode font is available (UI can warn when False)."""
    return _register_fonts()[2]


def _ascii_safe(text: str) -> str:
    """Make text printable with Helvetica (WinAnsi) when no TTF font exists."""
    return text.translate(_TR_FALLBACK).encode("cp1252", "replace").decode("cp1252")


# ---------------------------------------------------------------- inline markdown
def _link(url: str, label: str) -> str:
    shown = label if len(label) <= 70 else label[:67] + "…"
    href = escape(url, {'"': "&quot;"})
    return f'<a href="{href}" color="#0F766E">{escape(shown)}</a>'


def _inline(text: str) -> str:
    """Convert inline Markdown (**bold**, *italic*, `code`, links, bare URLs) to ReportLab markup."""
    text = text.replace("\x00", "")
    stash: list[str] = []

    def keep(markup: str) -> str:
        stash.append(markup)
        return f"\x00{len(stash) - 1}\x00"

    text = re.sub(r"`([^`]+)`", lambda m: keep(f"<i>{escape(m.group(1))}</i>"), text)
    text = re.sub(
        r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
        lambda m: keep(_link(m.group(2), m.group(1))),
        text,
    )

    def bare(m: re.Match) -> str:
        url = m.group(0)
        stripped = url.rstrip(".,;:!?")
        return keep(_link(stripped, stripped)) + url[len(stripped):]

    text = re.sub(r"https?://[^\s<>)\]]+", bare, text)

    text = escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])", r"<i>\1</i>", text)
    text = re.sub(r"(?<![\w])_(?!\s)(.+?)(?<!\s)_(?![\w])", r"<i>\1</i>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: stash[int(m.group(1))], text)


def _para(raw: str, style: ParagraphStyle, **kwargs) -> Paragraph:
    """Paragraph from Markdown text; falls back to plain text if the markup is malformed."""
    try:
        return Paragraph(_inline(raw), style, **kwargs)
    except Exception:
        return Paragraph(escape(raw), style, **kwargs)


# ---------------------------------------------------------------- block markdown
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_RULE_LINE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
_BULLET = re.compile(r"^(\s*)[-*•+]\s+(.*)$")
_NUMBERED = re.compile(r"^(\s*)(\d+)[.)]\s+(.*)$")
_TABLE_ROW = re.compile(r"^\s*\|.*\|\s*$")


def _styles(font: str, bold: str) -> dict[str, ParagraphStyle]:
    body = ParagraphStyle("body", fontName=font, fontSize=10, leading=15, textColor=INK, spaceAfter=6)
    return {
        "title": ParagraphStyle("title", fontName=bold, fontSize=20, leading=25, textColor=ACCENT, spaceAfter=4),
        "meta": ParagraphStyle("meta", fontName=font, fontSize=9, leading=12, textColor=MUTED, spaceAfter=6),
        "h1": ParagraphStyle("h1", fontName=bold, fontSize=16, leading=20, textColor=INK, spaceBefore=14, spaceAfter=6, keepWithNext=1),
        "h2": ParagraphStyle("h2", fontName=bold, fontSize=13.5, leading=18, textColor=INK, spaceBefore=12, spaceAfter=4, keepWithNext=1),
        "h3": ParagraphStyle("h3", fontName=bold, fontSize=11.5, leading=15, textColor=INK, spaceBefore=8, spaceAfter=3, keepWithNext=1),
        "body": body,
        "bullet": ParagraphStyle("bullet", parent=body, spaceAfter=3, bulletFontName=font, bulletFontSize=10),
        "cell": ParagraphStyle("cell", fontName=font, fontSize=9, leading=12, textColor=INK),
        "cell_head": ParagraphStyle("cell_head", fontName=bold, fontSize=9, leading=12, textColor=INK),
        "code": ParagraphStyle("code", parent=body, fontSize=9, leading=12, backColor=SOFT_BG, borderPadding=4, leftIndent=6, spaceAfter=8),
    }


def _table(rows: list[list[str]], st: dict[str, ParagraphStyle], width: float) -> Table:
    ncols = max(len(r) for r in rows)
    rows = [r + [""] * (ncols - len(r)) for r in rows]
    data = [
        [_para(cell, st["cell_head"] if i == 0 else st["cell"]) for cell in row]
        for i, row in enumerate(rows)
    ]
    table = Table(data, colWidths=[width / ncols] * ncols, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, RULE),
                ("BACKGROUND", (0, 0), (-1, 0), SOFT_BG),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_separator(cells: list[str]) -> bool:
    return all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c) and any(cells)


def _markdown_to_story(text: str, st: dict[str, ParagraphStyle], width: float) -> list:
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    story: list = []
    paragraph: list[str] = []
    table_rows: list[list[str]] = []
    in_code = False

    def flush_paragraph() -> None:
        if paragraph:
            story.append(_para(" ".join(paragraph), st["body"]))
            paragraph.clear()

    def flush_table() -> None:
        if table_rows:
            story.append(_table(table_rows, st, width))
            story.append(Spacer(1, 8))
            table_rows.clear()

    for raw in text.splitlines():
        line = raw.rstrip()

        if line.strip().startswith("```"):
            flush_paragraph()
            in_code = not in_code
            continue
        if in_code:
            story.append(Paragraph(escape(line) or " ", st["code"]))
            continue

        if _TABLE_ROW.match(line):
            flush_paragraph()
            cells = _split_row(line)
            if not _is_separator(cells):
                table_rows.append(cells)
            continue
        flush_table()

        if not line.strip():
            flush_paragraph()
            continue

        if _RULE_LINE.match(line):
            flush_paragraph()
            story.append(HRFlowable(width="100%", thickness=0.6, color=RULE, spaceBefore=4, spaceAfter=8))
            continue

        heading = _HEADING.match(line)
        if heading:
            flush_paragraph()
            level = min(len(heading.group(1)), 3)
            story.append(_para(heading.group(2), st[f"h{level}"]))
            continue

        bullet = _BULLET.match(line)
        numbered = _NUMBERED.match(line)
        if bullet or numbered:
            flush_paragraph()
            m = bullet or numbered
            level = len(m.group(1).replace("\t", "    ")) // 2
            marker, content = ("•", bullet.group(2)) if bullet else (f"{numbered.group(2)}.", numbered.group(3))
            indent = 18 if bullet else 22
            style = ParagraphStyle(
                f"li{level}{'b' if bullet else 'n'}",
                parent=st["bullet"],
                leftIndent=indent + level * 14,
                bulletIndent=4 + level * 14,
            )
            story.append(_para(content, style, bulletText=marker))
            continue

        paragraph.append(line.strip())

    flush_paragraph()
    flush_table()
    return story


# ---------------------------------------------------------------- public API
def make_pdf(topic: str, text: str, language: str | None = None) -> bytes:
    """Render a Markdown research report into PDF bytes.

    `language` is "Turkish" / "English" (used for title and footer labels);
    when omitted it is guessed from the topic.
    """
    font, bold, unicode_ok = _register_fonts()
    turkish = language == "Turkish" or (language is None and any(c in _TURKISH_CHARS for c in topic))
    title = f"{'Araştırma Raporu' if turkish else 'Research Report'}: {topic}"
    meta = f"{'Oluşturulma tarihi' if turkish else 'Generated'}: {datetime.now():%d.%m.%Y}"
    page_label = "Sayfa" if turkish else "Page"

    if not unicode_ok:
        title, meta, text, page_label = (_ascii_safe(x) for x in (title, meta, text, page_label))

    margin = 2 * cm
    width = A4[0] - 2 * margin - 12  # Frame'in iç boşluğu kadar pay bırak (tablo taşmasın)
    st = _styles(font, bold)

    def footer(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont(font, 8)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(A4[0] - margin, 1.1 * cm, f"{page_label} {doc.page}")
        canvas.restoreState()

    story = [
        _para(title, st["title"]),
        Paragraph(escape(meta), st["meta"]),
        HRFlowable(width="100%", thickness=1.2, color=ACCENT, spaceBefore=2, spaceAfter=10),
        *_markdown_to_story(text, st, width),
    ]

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin,
        title=title,
        author="Multi-Agent Research Assistant",
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


def save_pdf(
    topic: str,
    text: str,
    output_dir: Path = OUTPUTS_DIR,
    language: str | None = None,
) -> Path:
    """Save the generated PDF report inside the outputs directory."""
    output_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", topic.translate(_TR_SLUG).strip()).strip("_").lower() or "report"
    out_path = output_dir / f"{slug[:60]}.pdf"
    out_path.write_bytes(make_pdf(topic, text, language))
    return out_path