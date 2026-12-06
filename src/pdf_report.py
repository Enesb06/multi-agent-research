"""PDF report generation utilities with Unicode (Turkish) font support."""

import re
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from src.config import OUTPUTS_DIR

_FONT_CANDIDATES = (
    (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
    (Path("C:/Windows/Fonts/segoeui.ttf"), Path("C:/Windows/Fonts/segoeuib.ttf")),
    (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ),
)


def _configure_unicode_fonts(styles) -> None:
    for regular_path, bold_path in _FONT_CANDIDATES:
        if regular_path.is_file():
            pdfmetrics.registerFont(TTFont("AppRegular", str(regular_path)))
            bold_name = "AppRegular"
            if bold_path.is_file():
                pdfmetrics.registerFont(TTFont("AppBold", str(bold_path)))
                bold_name = "AppBold"
            styles["Title"].fontName = bold_name
            styles["Heading2"].fontName = bold_name
            styles["BodyText"].fontName = "AppRegular"
            return


def make_pdf(topic: str, text: str) -> bytes:
    """Render a Markdown-like research report into PDF bytes."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    _configure_unicode_fonts(styles)

    story = [
        Paragraph(escape(f"Research Report: {topic}"), styles["Title"]),
        Spacer(1, 12),
    ]

    for line in text.splitlines():
        line = line.strip()
        if not line:
            story.append(Spacer(1, 6))
        elif line.startswith("#"):
            story.append(Paragraph(escape(line.lstrip("# ")), styles["Heading2"]))
        else:
            story.append(Paragraph(escape(line), styles["BodyText"]))

    doc.build(story)
    return buf.getvalue()


def save_pdf(topic: str, text: str, output_dir: Path = OUTPUTS_DIR) -> Path:
    """Save the generated PDF report inside the outputs directory."""
    output_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", topic.strip()).strip("_").lower() or "report"
    out_path = output_dir / f"{slug[:60]}.pdf"
    out_path.write_bytes(make_pdf(topic, text))
    return out_path