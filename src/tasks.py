"""Task definitions for both standard and Pixel Office research workflows."""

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


def detect_language(topic: str) -> str:
    """Detect whether the topic is Turkish or English."""
    if any(ch in _TURKISH_CHARS for ch in topic):
        return "Turkish"
    words = {w.casefold() for w in re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ]+", topic)}
    if words & _TURKISH_HINTS:
        return "Turkish"
    return "English"


def _lang_rule(language: str) -> str:
    if language == "Turkish":
        return "Write the ENTIRE response strictly in Turkish. Do NOT answer in English."
    return "Write the ENTIRE response strictly in English."


def create_plan_task(agent: Agent, topic: str, language: str = "English") -> Task:
    return Task(
        description=(
            f"Topic: {topic}\n"
            f"List 3 concise, searchable research questions (one per line, numbered 1-3). "
            f"{_lang_rule(language)} No factual claims or citations."
        ),
        expected_output=f"Three concise research questions in {language}",
        agent=agent,
    )


def create_research_task(
    agent: Agent,
    topic: str,
    sources: str,
    plan: str | None = None,
    require_citations: bool = False,
    language: str = "English",
) -> Task:
    if plan and require_citations:
        insufficient = (
            "yetersiz kanıt" if language == "Turkish" else "insufficient evidence"
        )
        description = (
            f"Topic: {topic}\n"
            f"Research questions:\n{plan}\n"
            f"Web search snippets:\n{sources}\n"
            f"Extract supported findings, each citing [1], [2], etc. "
            f"If unsupported, state '{insufficient}'. {_lang_rule(language)}"
        )
        expected = f"Bulleted findings in {language} with [number] citations"
    else:
        description = (
            f"Topic: {topic}\n\nSources:\n{sources}\n\n"
            "List the key findings as bullet points. "
            f"Use ONLY the sources above. Do not invent anything. {_lang_rule(language)}"
        )
        expected = f"Bullet list of findings in {language}"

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
) -> Task:
    if context is not None:
        description = (
            "Analyze the findings: main themes, agreements, "
            f"contradictions, limitations. {_lang_rule(language)}"
        )
        expected = f"Short analysis in {language}"
    else:
        description = (
            f"Topic: {topic}\nFindings:\n{facts}\nSources:\n{sources}\n"
            "Identify themes, agreements, limitations and potential contradictions. "
            f"Do not introduce unsupported new claims. {_lang_rule(language)}"
        )
        expected = f"Short evidence-based analysis in {language}"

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
) -> Task:
    if language == "Turkish":
        headings = (
            "Özet, Bulgular, Analiz ve Sonuç"
            if include_analysis_heading
            else "Özet, Bulgular ve Sonuç"
        )
    else:
        headings = (
            "Summary, Findings, Analysis and Conclusion"
            if include_analysis_heading
            else "Summary, Findings, Conclusion"
        )

    if not include_analysis_heading and context is not None:
        description = (
            f"Write a report with exactly these sections: {headings}. "
            "Use only the given findings and analysis. "
            f"Do not write a Sources section. {_lang_rule(language)}"
        )
    else:
        description = (
            f"Topic: {topic}\nFindings:\n{facts}\nAnalysis:\n{analysis}\n"
            f"Write a structured report with these exact headings: {headings}. "
            "Cite the numbered supplied sources in the body, without inventing references. "
            "Do not add a Sources/Kaynaklar section; it will be appended automatically. "
            f"{_lang_rule(language)}"
        )

    return Task(
        description=description,
        expected_output=f"Research report in {language} with headings: {headings}",
        agent=agent,
        context=context,
    )