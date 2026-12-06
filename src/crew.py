"""Crew orchestration for standard and Pixel Office research modes."""

from dataclasses import dataclass, field, replace
import re
import time
from collections.abc import Callable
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
from src.search import enrich_with_page_text, format_references, format_sources, search_web
from src.tasks import (
    ReportOptions,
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
    step_timings: dict[str, float] = field(default_factory=dict)
    tone: str = "academic"
    target_words: int = 500
    focus_note: str = ""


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
    report_options: ReportOptions | None = None,
    on_warning: Callable[[str], None] | None = None,
    on_step: Callable[[str, str, str], None] | None = None,
) -> ResearchOutput:
    """Run either the 4-agent Pixel Office pipeline or 3-agent standard pipeline."""
    started = time.perf_counter()
    lang = detect_language(topic) if language == "auto" else language
    opts = (
        replace(report_options, language=lang)
        if report_options is not None
        else ReportOptions(language=lang)
    )
    llm = get_llm()
    traces: dict[str, str] = {}
    timings: dict[str, float] = {}

    def notify(stage: str, state: str, note: str = "") -> None:
        if on_step is not None:
            on_step(stage, state, note)

    if mode == "standard":
        t0 = time.perf_counter()
        notify("researcher", "running", "Web kaynakları taranıyor...")
        results = enrich_with_page_text(search_web(topic, max_results=max_results))
        sources = format_sources(results)
        timings["search"] = round(time.perf_counter() - t0, 2)

        t1_start = time.perf_counter()
        researcher = create_researcher_agent(llm)
        analyst = create_analyst_agent(llm)
        writer = create_writer_agent(llm)

        t1 = create_research_task(
            researcher, topic=topic, sources=sources, language=lang, options=opts
        )
        t2 = create_analysis_task(analyst, context=[t1], language=lang, options=opts)
        t3 = create_write_task(writer, context=[t1, t2], language=lang, options=opts)

        crew = Crew(agents=[researcher, analyst, writer], tasks=[t1, t2, t3], verbose=False)
        body = str(crew.kickoff().raw)
        timings["crew"] = round(time.perf_counter() - t1_start, 2)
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
            step_timings=timings,
            tone=opts.tone,
            target_words=opts.target_words,
            focus_note=opts.focus_note,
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
        t_p = time.perf_counter()
        planner = create_planner_agent(llm)
        plan = _run_pixel_phase(
            bridge,
            name="Planner",
            from_name=None,
            label="Plan the research",
            agent=planner,
            task=create_plan_task(planner, topic, language=lang, options=opts),
        )
        timings["planner"] = round(time.perf_counter() - t_p, 2)
        traces["planner"] = plan
        notify("planner", "done", f"Alt sorular oluşturuldu ({timings['planner']:.1f} sn).")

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

        notify("researcher", "running", f"{len(queries)} sorgu ile web taranıyor, sayfalar okunuyor...")
        t_r = time.perf_counter()
        bridge.begin("Researcher", "Search sources and extract findings", "Planner")
        try:
            t_s = time.perf_counter()
            results = _collect_sources(queries, max_results=max_results)
            if results:
                results = enrich_with_page_text(results)
            timings["search"] = round(time.perf_counter() - t_s, 2)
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
                    options=opts,
                ),
            )
        except Exception as exc:
            bridge.fail("Researcher", exc)
            notify("researcher", "error", str(exc))
            raise
        timings["researcher"] = round(time.perf_counter() - t_r - timings["search"], 2)
        bridge.finish("Researcher", facts)
        traces["researcher"] = facts
        notify(
            "researcher",
            "done",
            f"{len(results)} kaynaktan bulgular çıkarıldı ({timings['researcher']:.1f} sn).",
        )

        notify("analyst", "running", "Bulgular ve çelişkiler analiz ediliyor...")
        t_a = time.perf_counter()
        analyst = create_analyst_agent(llm)
        analysis = _run_pixel_phase(
            bridge,
            name="Analyst",
            from_name="Researcher",
            label="Evaluate research findings",
            agent=analyst,
            task=create_analysis_task(
                analyst,
                topic=topic,
                facts=facts,
                sources=sources,
                language=lang,
                options=opts,
            ),
        )
        timings["analyst"] = round(time.perf_counter() - t_a, 2)
        traces["analyst"] = analysis
        notify("analyst", "done", f"Eleştirel analiz tamamlandı ({timings['analyst']:.1f} sn).")

        notify("writer", "running", "Nihai rapor yazılıyor...")
        t_w = time.perf_counter()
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
                options=opts,
            ),
        )
        timings["writer"] = round(time.perf_counter() - t_w, 2)
        traces["writer"] = body
        notify("writer", "done", f"Rapor hazır ({timings['writer']:.1f} sn).")

        reference_list = format_references(results, numbered=True)
        heading = (
            "Kaynaklar"
            if lang == "Turkish"
            else "Sources"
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
            step_timings=timings,
            tone=opts.tone,
            target_words=opts.target_words,
            focus_note=opts.focus_note,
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