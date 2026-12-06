"""Task definitions and customizable report options for the research crew."""

from dataclasses import dataclass, replace
import re
from crewai import Agent, Task

_TURKISH_CHARS = set("çğıöşüÇĞİÖŞÜ")
_TURKISH_HINTS = {
    "turkiye", "türkiye", "nasil", "nasıl", "nedir", "neler", "neden",
    "hangi", "hakkinda", "hakkında", "icin", "için", "uzerine", "üzerine",
    "etkisi", "imkanlari", "imkanları", "egitim", "eğitim", "yapay", "zeka",
    "ogrenci", "öğrenci", "yazilim", "yazılım", "muhendislik", "mühendislik",
    "yilinda", "yılında", "ve", "ile",
}

_TONE_INSTRUCTIONS = {
    "academic": (
        "Use a formal, objective, academic tone suitable for a university "
        "research report or scholarly paper."
    ),
    "clear": (
        "Use a clear, accessible, educational tone that is easy for any "
        "reader to understand."
    ),
    "technical": (
        "Use a concise, analytical, technical tone emphasizing mechanisms, "
        "concrete evidence, and trade-offs."
    ),
}


@dataclass(frozen=True)
class ReportOptions:
    language: str = "English"
    target_words: int = 500
    tone: str = "academic"  # "academic" | "clear" | "technical"
    focus_note: str = ""
    include_takeaways: bool = False
    include_open_questions: bool = False


def detect_language(topic: str) -> str:
    """Detect whether the topic is Turkish or English."""
    if any(ch in _TURKISH_CHARS for ch in topic):
        return "Turkish"
    words = {w.casefold() for w in re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ]+", topic)}
    if words & _TURKISH_HINTS:
        return "Turkish"
    return "English"


def _resolve_options(
    language: str, options: ReportOptions | None
) -> ReportOptions:
    if options is None:
        return ReportOptions(language=language)
    if options.language != language:
        return replace(options, language=language)
    return options


def _lang_rule(language: str) -> str:
    if language == "Turkish":
        return "Write the ENTIRE response strictly in Turkish. Do NOT answer in English."
    return "Write the ENTIRE response strictly in English."


def _focus_clause(options: ReportOptions) -> str:
    note = options.focus_note.strip()[:300]
    if not note:
        return ""
    return f"Special user focus/angle (prioritize this): {note}\n"


def create_plan_task(
    agent: Agent,
    topic: str,
    language: str = "English",
    options: ReportOptions | None = None,
) -> Task:
    opts = _resolve_options(language, options)
    return Task(
        description=(
            f"Topic: {topic}\n"
            f"{_focus_clause(opts)}"
            f"List 3 concise, searchable research questions (one per line, numbered 1-3). "
            f"{_lang_rule(opts.language)} No factual claims or citations."
        ),
        expected_output=f"Three concise research questions in {opts.language}",
        agent=agent,
    )


def create_research_task(
    agent: Agent,
    topic: str,
    sources: str,
    plan: str | None = None,
    require_citations: bool = False,
    language: str = "English",
    options: ReportOptions | None = None,
) -> Task:
    opts = _resolve_options(language, options)
    focus = _focus_clause(opts)
    detail_hint = (
        "Keep extracted notes brief."
        if opts.target_words <= 350
        else "Extract thorough, specific details and data points when available."
    )

    if plan and require_citations:
        insufficient = (
            "yetersiz kanıt" if opts.language == "Turkish" else "insufficient evidence"
        )
        description = (
            f"Topic: {topic}\n"
            f"{focus}"
            f"Research questions:\n{plan}\n"
            f"Web sources (page excerpts or search snippets):\n{sources}\n"
            f"Extract supported findings, each citing [1], [2], etc. {detail_hint} "
            f"If unsupported, state '{insufficient}'. {_lang_rule(opts.language)}"
        )
        expected = f"Bulleted findings in {opts.language} with [number] citations"
    else:
        description = (
            f"Topic: {topic}\n{focus}\nSources:\n{sources}\n\n"
            "List the key findings as bullet points. "
            f"Use ONLY the sources above. Do not invent anything. {detail_hint} "
            f"{_lang_rule(opts.language)}"
        )
        expected = f"Bullet list of findings in {opts.language}"

    return Task(
        description=description,
        expected_output=expected,
        agent=agent,
    )


def create_analysis_task(
    agent: Agent,
    topic: str | None = None,
    facts: str | None = None,
    sources: str | None = None,
    context: list[Task] | None = None,
    language: str = "English",
    options: ReportOptions | None = None,
) -> Task:
    opts = _resolve_options(language, options)
    focus = _focus_clause(opts)

    if context is not None:
        description = (
            f"{focus}"
            "Analyze the findings: main themes, agreements, "
            f"contradictions, limitations. {_lang_rule(opts.language)}"
        )
        expected = f"Short analysis in {opts.language}"
    else:
        description = (
            f"Topic: {topic}\n{focus}Findings:\n{facts}\nSources:\n{sources}\n"
            "Identify themes, agreements, limitations and potential contradictions. "
            f"Do not introduce unsupported new claims. {_lang_rule(opts.language)}"
        )
        expected = f"Short evidence-based analysis in {opts.language}"

    return Task(
        description=description,
        expected_output=expected,
        agent=agent,
        context=context,
    )


def create_write_task(
    agent: Agent,
    topic: str | None = None,
    facts: str | None = None,
    analysis: str | None = None,
    context: list[Task] | None = None,
    include_analysis_heading: bool = False,
    language: str = "English",
    options: ReportOptions | None = None,
) -> Task:
    opts = _resolve_options(language, options)

    sections: list[str] = []
    extra_rules: list[str] = []

    if opts.language == "Turkish":
        if opts.include_takeaways:
            sections.append("Öne Çıkan 3 Bulgu")
            extra_rules.append(
                "Start with 'Öne Çıkan 3 Bulgu' containing exactly 3 crisp bullet points."
            )
        sections.extend(
            ["Özet", "Bulgular", "Analiz", "Sonuç"]
            if include_analysis_heading
            else ["Özet", "Bulgular", "Sonuç"]
        )
        if opts.include_open_questions:
            sections.append("Açık Kalan Sorular")
            extra_rules.append(
                "End with 'Açık Kalan Sorular' listing 2-3 unanswered gaps or future research directions."
            )
    else:
        if opts.include_takeaways:
            sections.append("Key Takeaways")
            extra_rules.append(
                "Start with 'Key Takeaways' containing exactly 3 crisp bullet points."
            )
        sections.extend(
            ["Summary", "Findings", "Analysis", "Conclusion"]
            if include_analysis_heading
            else ["Summary", "Findings", "Conclusion"]
        )
        if opts.include_open_questions:
            sections.append("Open Questions")
            extra_rules.append(
                "End with 'Open Questions' listing 2-3 unanswered gaps or future research directions."
            )

    headings_str = ", ".join(sections)
    tone_rule = _TONE_INSTRUCTIONS.get(opts.tone, _TONE_INSTRUCTIONS["academic"])
    length_rule = (
        f"Target length: approximately {opts.target_words} words in total "
        f"(stay reasonably close to ~{opts.target_words} words)."
    )
    extras = " ".join(extra_rules)
    focus = _focus_clause(opts)

    if not include_analysis_heading and context is not None:
        description = (
            f"{focus}"
            f"Write a report with these exact sections in order: {headings_str}. "
            f"{tone_rule} {length_rule} {extras} "
            "Use only the given findings and analysis. "
            f"Do not write a Sources section. {_lang_rule(opts.language)}"
        )
    else:
        description = (
            f"Topic: {topic}\n{focus}Findings:\n{facts}\nAnalysis:\n{analysis}\n"
            f"Write a structured report with these exact headings in order: {headings_str}. "
            f"{tone_rule} {length_rule} {extras} "
            "Cite the numbered supplied sources in the body, without inventing references. "
            "Do not add a Sources/Kaynaklar section; it will be appended automatically. "
            f"{_lang_rule(opts.language)}"
        )

    return Task(
        description=description,
        expected_output=f"Research report in {opts.language} (~{opts.target_words} words)",
        agent=agent,
        context=context,
    )