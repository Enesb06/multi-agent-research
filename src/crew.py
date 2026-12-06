"""Crew orchestration for standard and Pixel Office research modes."""

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from crewai import Agent, Crew, Task

from src.agents import (
    create_analyst_agent,
    create_planner_agent,
    create_researcher_agent,
    create_writer_agent,
)
from src.config import MAX_SEARCH_RESULTS, get_llm
from src.pixel_bridge import PixelBridge
from src.search import format_references, format_sources, search_web
from src.tasks import (
    create_analysis_task,
    create_plan_task,
    create_research_task,
    create_write_task,
    detect_language,
)


@dataclass
class ResearchOutput:
    topic: str
    language: str
    body: str
    sources: list[dict[str, Any]]
    full_markdown: str
    duration_seconds: float
    agent_traces: dict[str, str] = field(default_factory=dict)


def _extract_subqueries(topic: str, plan_text: str, max_subqueries: int = 2) -> list[str]:
    """Build search queries from the main topic plus Planner's generated questions."""
    queries = [topic]
    seen = {topic.casefold()}

    for raw_line in plan_text.splitlines():
        cleaned = re.sub(r"^[\d\.\)\-\*\s]+", "", raw_line).strip().rstrip("?")
        if 10 <= len(cleaned) <= 130 and cleaned.casefold() not in seen:
            queries.append(cleaned)
            seen.add(cleaned.casefold())
        if len(queries) >= 1 + max_subqueries:
            break
    return queries


def _collect_sources(queries: list[str], max_results: int) -> list[dict[str, Any]]:
    """Run web search across queries and deduplicate results by URL."""
    merged: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    per_query = max(2, min(max_results, 4))

    for q in queries:
        for item in search_web(q, max_results=per_query):
            href = (item.get("href") or "").strip()
            if href and href in seen_urls:
                continue
            if href:
                seen_urls.add(href)
            merged.append(item)
            if len(merged) >= max_results:
                return merged
    return merged


def _run_single_agent(agent: Agent, task: Task) -> str:
    crew = Crew(agents=[agent], tasks=[task], verbose=False)
    return str(crew.kickoff().raw)


def _run_pixel_phase(
    bridge: PixelBridge,
    name: str,
    from_name: str | None,
    label: str,
    agent: Agent,
    task: Task,
) -> str:
    bridge.begin(name, label, from_name)
    try:
        result = _run_single_agent(agent, task)
    except Exception as exc:
        bridge.fail(name, exc)
        raise
    bridge.finish(name, result)
    return result


def run_research(
    topic: str,
    mode: str = "pixel",
    language: str = "auto",
    use_subqueries: bool = True,
    max_results: int = MAX_SEARCH_RESULTS,
    on_warning: Callable[[str], None] | None = None,
    on_step: Callable[[str, str, str], None] | None = None,
) -> ResearchOutput:
    """Run either the 4-agent Pixel Office pipeline or 3-agent standard pipeline."""
    started = time.perf_counter()
    lang = detect_language(topic) if language == "auto" else language
    llm = get_llm()
    traces: dict[str, str] = {}

    def notify(stage: str, state: str, note: str = "") -> None:
        if on_step is not None:
            on_step(stage, state, note)

    if mode == "standard":
        notify("researcher", "running", "Web kaynakları taranıyor...")
        results = search_web(topic, max_results=max_results)
        sources = format_sources(results)

        researcher = create_researcher_agent(llm)
        analyst = create_analyst_agent(llm)
        writer = create_writer_agent(llm)

        t1 = create_research_task(researcher, topic=topic, sources=sources, language=lang)
        t2 = create_analysis_task(analyst, context=[t1], language=lang)
        t3 = create_write_task(writer, context=[t1, t2], language=lang)

        crew = Crew(agents=[researcher, analyst, writer], tasks=[t1, t2, t3], verbose=False)
        body = str(crew.kickoff().raw)
        notify("writer", "done", "Rapor hazır.")

        src_text = format_references(results, numbered=False)
        heading = "Kaynaklar" if lang == "Turkish" else "Sources"
        full_md = f"{body}\n\n## {heading}\n{src_text}"
        traces["search_queries"] = topic
        return ResearchOutput(
            topic=topic,
            language=lang,
            body=body,
            sources=results,
            full_markdown=full_md,
            duration_seconds=time.perf_counter() - started,
            agent_traces=traces,
        )

    bridge = PixelBridge()
    if not bridge.emit("run_start", text=topic[:2000], target=None):
        if on_warning is not None:
            on_warning(
                "Pixel Office bağlantısı kurulamadı (port 8787 veya 4 ajan adı eksik). "
                "Araştırma arka planda devam edecek."
            )

    try:
        notify("planner", "running", "Araştırma soruları planlanıyor...")
        planner = create_planner_agent(llm)
        plan = _run_pixel_phase(
            bridge,
            name="Planner",
            from_name=None,
            label="Plan the research",
            agent=planner,
            task=create_plan_task(planner, topic, language=lang),
        )
        traces["planner"] = plan
        notify("planner", "done", "Alt sorular oluşturuldu.")

        bridge.emit(
            "route",
            leadId=bridge.id("Planner"),
            note="Researcher → Analyst → Writer",
            assignments=[
                {"agentId": bridge.id(name), "task": task_desc}
                for name, task_desc in (
                    ("Researcher", "Find evidence"),
                    ("Analyst", "Compare evidence"),
                    ("Writer", "Write report"),
                )
            ],
        )

        queries = _extract_subqueries(topic, plan) if use_subqueries else [topic]
        traces["search_queries"] = "\n".join(f"- {q}" for q in queries)

        notify("researcher", "running", f"{len(queries)} sorgu ile web kaynakları taranıyor...")
        bridge.begin("Researcher", "Search sources and extract findings", "Planner")
        try:
            results = _collect_sources(queries, max_results=max_results)
            if not results:
                raise RuntimeError(
                    "Web aramasından sonuç alınamadı. Uydurma kaynak üretmemek için işlem durduruldu."
                )
            sources = format_sources(results)
            researcher = create_researcher_agent(llm)
            facts = _run_single_agent(
                researcher,
                create_research_task(
                    researcher,
                    topic=topic,
                    sources=sources,
                    plan=plan,
                    require_citations=True,
                    language=lang,
                ),
            )
        except Exception as exc:
            bridge.fail("Researcher", exc)
            notify("researcher", "error", str(exc))
            raise
        bridge.finish("Researcher", facts)
        traces["researcher"] = facts
        notify("researcher", "done", f"{len(results)} kaynaktan bulgular çıkarıldı.")

        notify("analyst", "running", "Bulgular ve çelişkiler analiz ediliyor...")
        analyst = create_analyst_agent(llm)
        analysis = _run_pixel_phase(
            bridge,
            name="Analyst",
            from_name="Researcher",
            label="Evaluate research findings",
            agent=analyst,
            task=create_analysis_task(
                analyst, topic=topic, facts=facts, sources=sources, language=lang
            ),
        )
        traces["analyst"] = analysis
        notify("analyst", "done", "Eleştirel analiz tamamlandı.")

        notify("writer", "running", "Nihai rapor yazılıyor...")
        writer = create_writer_agent(llm)
        body = _run_pixel_phase(
            bridge,
            name="Writer",
            from_name="Analyst",
            label="Write research report",
            agent=writer,
            task=create_write_task(
                writer,
                topic=topic,
                facts=facts,
                analysis=analysis,
                include_analysis_heading=True,
                language=lang,
            ),
        )
        traces["writer"] = body
        notify("writer", "done", "Rapor hazır.")

        reference_list = format_references(results, numbered=True)
        heading = (
            "Kaynaklar (arama sonucu özetleri)"
            if lang == "Turkish"
            else "Sources (search-result snippets)"
        )
        full_md = f"{body}\n\n## {heading}\n{reference_list}"
        return ResearchOutput(
            topic=topic,
            language=lang,
            body=body,
            sources=results,
            full_markdown=full_md,
            duration_seconds=time.perf_counter() - started,
            agent_traces=traces,
        )
    finally:
        bridge.emit("run_done")


def run_standard_research(topic: str, language: str = "auto") -> str:
    return run_research(topic, mode="standard", language=language).full_markdown


def run_pixel_research(
    topic: str,
    on_warning: Callable[[str], None] | None = None,
    language: str = "auto",
) -> str:
    return run_research(
        topic, mode="pixel", language=language, on_warning=on_warning
    ).full_markdown