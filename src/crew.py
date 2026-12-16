"""Crew orchestration for standard and Pixel Office research modes."""

from dataclasses import dataclass, field, replace
import re
import time
from collections.abc import Callable
from typing import Any

from crewai import Agent, Crew, Task

from src.agents import (
    create_analyst_agent,
    create_critic_agent,
    create_planner_agent,
    create_researcher_agent,
    create_writer_agent,
)
from src.config import (
    CRITIC_MODEL,
    CRITIC_SOURCE_CHARS,
    FOLLOWUP_QUERIES,
    FOLLOWUP_RESULTS,
    MAX_SEARCH_RESULTS,
    OLLAMA_MODEL,
    WRITER_MODEL,
    get_llm,
)
from src.pixel_bridge import PixelBridge
from src.search import (
    count_fetched,
    enrich_with_page_text,
    format_references,
    format_sources,
    search_web,
    source_text,
)
from src.review import (
    invalid_citations,
    issue_query,
    issue_sentence,
    polish_report,
    parse_issues,
    remove_sentences,
    strip_invalid_citations,
    triage_issues,
    unresolved_issues,
    unsupported_numbers,
    validate_revision,
)
from src.tasks import (
    ReportOptions,
    create_analysis_task,
    create_critic_task,
    create_followup_research_task,
    create_plan_task,
    create_research_task,
    create_revise_task,
    create_shorten_task,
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
    # Critic aşamasının özeti: {"enabled", "issues", "issue_list", "revised", "draft", ...}
    review: dict[str, Any] = field(default_factory=dict)
    # Tam sayfa metni okunabilen kaynak sayısı (geri kalanı yalnızca arama özeti)
    pages_read: int = 0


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


def _title_key(title: str) -> str:
    """Normalised title for duplicate detection ('(PDF) X - ResearchGate' == 'X - arXiv')."""
    title = re.sub(r"^\s*\((?:pdf|html)\)\s*", "", title, flags=re.IGNORECASE)
    title = re.split(r"\s+[-|–—]\s+", title)[0]  # site adını at
    key = re.sub(r"\W+", "", title.casefold())
    return key[:60] if len(key) >= 20 else ""  # kısa/genel başlıklarla eşleştirme yapma


def _collect_sources(queries: list[str], max_results: int) -> list[dict[str, Any]]:
    """Search every query and merge results round-robin, deduplicated by URL.

    Round-robin matters: taking all results of the first query first would fill the
    quota before the Planner's sub-questions were ever used.
    """
    per_query = max(2, min(max_results, 4))
    batches = [search_web(q, max_results=per_query) for q in queries]

    merged: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    for rank in range(max((len(b) for b in batches), default=0)):
        for batch in batches:
            if rank >= len(batch):
                continue
            item = batch[rank]
            href = (item.get("href") or "").strip()
            title_key = _title_key(item.get("title") or "")
            if (href and href in seen_urls) or (title_key and title_key in seen_titles):
                continue  # aynı makalenin arXiv abs/html veya ResearchGate kopyası
            if href:
                seen_urls.add(href)
            if title_key:
                seen_titles.add(title_key)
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


def _fit_length(
    bridge: PixelBridge,
    llm: Any,
    topic: str,
    body: str,
    lang: str,
    opts: ReportOptions,
    notify: Callable[[str, str, str], None],
    timings: dict[str, float],
    target: int | None = None,
    n_sources: int = 0,
    reference: str | None = None,
) -> str:
    """If the draft is far over the word target, ask the Writer to condense it once.

    Small local models often ignore length targets, so this is checked in code.
    The condensed version is used only if it is valid and closer to the target.
    `target` defaults to the user's word target; the revision step passes the
    draft's own length instead, plus the draft as `reference`: the condensed
    revision is then validated against the draft, not against the bloated text.
    """
    target = target or opts.target_words
    words = len(body.split())
    if words <= target * 1.3:
        return body

    notify("writer", "running", f"Rapor {words} kelime; ~{target} kelimeye kısaltılıyor...")
    t0 = time.perf_counter()
    try:
        writer = create_writer_agent(llm)
        shorter = _run_pixel_phase(
            bridge,
            name="Writer",
            from_name=None,
            label="Condense the report to target length",
            agent=writer,
            task=create_shorten_task(writer, topic, body, target, language=lang, options=opts),
        )
        timings["shorten"] = round(time.perf_counter() - t0, 2)
        shorter = polish_report(shorter, lang, n_sources)
        if reference is None:
            ok, _ = validate_revision(body, shorter, min_ratio=0.3, max_ratio=0.95)
        else:
            ok, _ = validate_revision(reference, shorter)
        if ok and abs(len(shorter.split()) - target) < abs(words - target):
            return shorter.strip()
    except Exception:  # kısaltma opsiyoneldir; ilk taslak korunur
        pass
    return body


def _followup_search(
    bridge: PixelBridge,
    llm: Any,
    topic: str,
    issues: list[str],
    results: list[dict[str, Any]],
    lang: str,
    opts: ReportOptions,
    notify: Callable[[str, str, str], None],
    timings: dict[str, float],
    traces: dict[str, str],
) -> tuple[list[dict[str, Any]], str, list[str]]:
    """Critic -> Researcher feedback loop (one round).

    The Critic suggests a search query for each claim it could not verify. The
    Researcher searches those queries, reads the new sources and reports whether they
    support the claims. New sources are numbered after the existing ones.
    Returns (new sources, Researcher notes, queries used).
    """
    queries = list(dict.fromkeys(q for q in (issue_query(i) for i in issues) if q))[:FOLLOWUP_QUERIES]
    if not queries:
        return [], "", []

    notify("critic", "running", f"Researcher {len(queries)} ek sorguyla kanıt arıyor...")
    t0 = time.perf_counter()
    seen = {(r.get("href") or "").strip() for r in results}
    found = _collect_sources(queries, max_results=len(queries) * FOLLOWUP_RESULTS)
    new = [r for r in found if (r.get("href") or "").strip() not in seen]
    if not new:
        timings["followup"] = round(time.perf_counter() - t0, 2)
        return [], "", queries
    new = enrich_with_page_text(new, top_n=min(2, len(new)))

    new_sources = format_sources(new, max_body_chars=CRITIC_SOURCE_CHARS, start=len(results) + 1)
    researcher = create_researcher_agent(llm)
    notes = _run_pixel_phase(
        bridge,
        name="Researcher",
        from_name="Critic",
        label="Verify flagged claims with new sources",
        agent=researcher,
        task=create_followup_research_task(
            researcher, topic, issues, new_sources, language=lang, options=opts
        ),
    )
    timings["followup"] = round(time.perf_counter() - t0, 2)
    traces["followup"] = "Sorgular:\n" + "\n".join(f"- {q}" for q in queries) + "\n\n" + notes
    return new, notes, queries


def _critique_and_revise(
    bridge: PixelBridge,
    llm: Any,
    critic_llm: Any,
    writer_llm: Any,
    topic: str,
    body: str,
    results: list[dict[str, Any]],
    lang: str,
    opts: ReportOptions,
    notify: Callable[[str, str, str], None],
    timings: dict[str, float],
    traces: dict[str, str],
    use_followup: bool = True,
) -> tuple[str, dict[str, Any], list[dict[str, Any]]]:
    """Critic fact-checks the draft; Writer revises once if problems are found.

    Steps (only the Critic, follow-up Researcher and Writer calls use the LLM):
      1. Code checks: citations to non-existent sources, numbers not in the cited source.
      2. Critic reviews the report; its issues are triaged by code (quotes that are
         not in the report and near-verbatim source matches are dismissed).
      3. Optional feedback loop: Researcher searches the Critic's suggested queries.
      4. Writer revises; the revision is validated (structure + were the flagged
         sentences really changed?). Number problems the Writer left are removed by code.

    The draft is never lost: if the Critic fails or the revision looks broken,
    the original report is kept. Returns (report, review summary, sources incl. new ones).
    """
    results = list(results)
    turkish = lang == "Turkish"
    texts = [source_text(r) for r in results]
    review: dict[str, Any] = {
        "enabled": True,
        "issues": 0,
        "issue_list": [],
        "dismissed": [],
        "unresolved": [],
        "auto_removed": [],
        "followup_queries": [],
        "followup_sources": 0,
        "revised": False,
        "draft": "",
        "removed_citations": [],
        "note": "",
        "error": "",
    }
    citation_issues = [
        (f"Atıf [{n}] geçersiz: yalnızca {len(results)} kaynak var" if turkish
         else f"Citation [{n}] is invalid: only {len(results)} sources exist")
        for n in invalid_citations(body, len(results))
    ]
    number_issues = unsupported_numbers(body, texts, topic=topic, language=lang)
    auto_issues = citation_issues + number_issues
    issues: list[str] = list(auto_issues)
    review["issue_list"], review["issues"] = issues, len(issues)

    try:
        notify("critic", "running", "Rapor kaynaklarla karşılaştırılıyor...")
        t_c = time.perf_counter()
        critic = create_critic_agent(critic_llm)
        critique = _run_pixel_phase(
            bridge,
            name="Critic",
            from_name="Writer",
            label="Fact-check the report",
            agent=critic,
            task=create_critic_task(
                critic, topic, body,
                format_sources(results, max_body_chars=CRITIC_SOURCE_CHARS),
                known_issues=auto_issues, language=lang, options=opts,
            ),
        )
        timings["critic"] = round(time.perf_counter() - t_c, 2)
        traces["critic"] = critique

        raw = [i for i in parse_issues(critique) if i not in auto_issues]
        found, dismissed = triage_issues(raw, body, texts, language=lang)
        review["dismissed"] = dismissed
        issues = auto_issues + found
        review["issue_list"], review["issues"] = issues, len(issues)

        if not found and not number_issues:
            pass  # sadece geçersiz atıf varsa kod siler (aşağıda); LLM revizyonuna gerek yok
        else:
            extra_notes = ""
            if use_followup and FOLLOWUP_QUERIES > 0:
                new, notes, queries = _followup_search(
                    bridge, llm, topic, found, results, lang, opts, notify, timings, traces
                )
                review["followup_queries"], review["followup_sources"] = queries, len(new)
                if new:
                    results.extend(new)
                    texts.extend(source_text(r) for r in new)
                    extra_notes = notes

            notify("critic", "running", f"{len(issues)} sorun bulundu; Writer raporu düzeltiyor...")
            t_v = time.perf_counter()
            writer = create_writer_agent(writer_llm)
            revised = _run_pixel_phase(
                bridge,
                name="Writer",
                from_name="Critic",
                label="Revise the report",
                agent=writer,
                task=create_revise_task(
                    writer, topic, body, issues,
                    format_sources(results, max_body_chars=CRITIC_SOURCE_CHARS),
                    language=lang, options=opts, extra_evidence=extra_notes,
                ),
            )
            timings["revision"] = round(time.perf_counter() - t_v, 2)
            revised = polish_report(revised, lang, len(results))
            ok, reason = validate_revision(body, revised)
            if not ok and len(revised.split()) > len(body.split()) * 1.5:
                # 09.12 22:18: ek kanıtı gören Writer raporu 287 -> 904 kelimeye şişirdi ve
                # revizyon reddedildi. Reddetmeden önce bir kez taslak uzunluğuna kısaltılır.
                shorter = _fit_length(
                    bridge, writer_llm, topic, revised, lang, opts, notify, timings,
                    target=len(body.split()), n_sources=len(results), reference=body,
                )
                if shorter is not revised:
                    revised = shorter
                    ok, reason = validate_revision(body, revised)
            if ok:
                review["draft"], body, review["revised"] = body, revised.strip(), True
            else:
                review["note"] = f"Revizyon reddedildi, ilk taslak korundu: {reason}"
    except Exception as exc:  # Critic opsiyoneldir; rapor yine teslim edilir
        review["error"] = str(exc)
        notify("critic", "error", f"Critic çalıştırılamadı, ilk taslak korundu: {exc}")

    # Revizyon işaretlenen cümleleri gerçekten değiştirdi mi? (kod kontrolü)
    left = unresolved_issues([i for i in issues if i not in citation_issues], body)
    code_left = [i for i in left if i in number_issues]
    if code_left:  # kaynakta olmayan sayı hâlâ duruyorsa cümle kodla silinir
        body, removed = remove_sentences(body, [issue_sentence(i) for i in code_left])
        review["auto_removed"] = removed
    # Yeni metinde kalan sayı sorunları (ör. Writer yeni bir sayı uydurduysa)
    for issue in unsupported_numbers(body, texts, topic=topic, language=lang):
        body, removed = remove_sentences(body, [issue_sentence(issue)])
        review["auto_removed"].extend(removed)
    review["unresolved"] = [i for i in left if i not in code_left]

    if not review["error"]:
        fixed = len(issues) - len(review["unresolved"])
        if review["note"]:
            msg = review["note"]
        elif issues:
            msg = f"{len(issues)} sorundan {fixed} tanesi düzeltildi"
            if review["unresolved"]:
                msg += f", {len(review['unresolved'])} tanesi düzeltilemedi"
        else:
            msg = "Desteksiz iddia bulunmadı"
        if review["dismissed"]:
            msg += f"; Critic'in {len(review['dismissed'])} bulgusu yanlış alarm olarak elendi"
        notify("critic", "done", msg + ".")

    body, removed_cites = strip_invalid_citations(body, len(results))
    review["removed_citations"] = removed_cites
    return body, review, results


def run_research(
    topic: str,
    mode: str = "pixel",
    language: str = "auto",
    use_subqueries: bool = True,
    max_results: int = MAX_SEARCH_RESULTS,
    report_options: ReportOptions | None = None,
    on_warning: Callable[[str], None] | None = None,
    on_step: Callable[[str, str, str], None] | None = None,
    use_critic: bool = True,
    use_followup: bool = True,
) -> ResearchOutput:
    """Run the Pixel Office pipeline (4 agents + optional Critic) or the 3-agent standard pipeline."""
    started = time.perf_counter()
    lang = detect_language(topic) if language == "auto" else language
    opts = (
        replace(report_options, language=lang)
        if report_options is not None
        else ReportOptions(language=lang)
    )
    llm = get_llm()
    writer_llm = llm if WRITER_MODEL == OLLAMA_MODEL else get_llm(model=WRITER_MODEL)
    critic_llm = llm if CRITIC_MODEL == OLLAMA_MODEL else get_llm(model=CRITIC_MODEL)
    traces: dict[str, str] = {}
    timings: dict[str, float] = {}

    def notify(stage: str, state: str, note: str = "") -> None:
        if on_step is not None:
            on_step(stage, state, note)

    if mode == "standard":
        t0 = time.perf_counter()
        notify("researcher", "running", "Web kaynakları taranıyor...")
        results = search_web(topic, max_results=max_results)
        if not results:
            notify("researcher", "error", "Web aramasından sonuç alınamadı.")
            raise RuntimeError(
                "Web aramasından sonuç alınamadı. Uydurma kaynak üretmemek için işlem durduruldu."
            )
        results = enrich_with_page_text(results)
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
        body = polish_report(str(crew.kickoff().raw), lang, len(results))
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
            pages_read=count_fetched(results),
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

        route_steps = [
            ("Researcher", "Find evidence"),
            ("Analyst", "Compare evidence"),
            ("Writer", "Write report"),
        ]
        if use_critic and bridge.has("Critic"):  # Pixel Office'te Critic tanımlı değilse atlanır
            route_steps.append(("Critic", "Fact-check and request fixes"))
        bridge.emit(
            "route",
            leadId=bridge.id("Planner"),
            note=" → ".join(name for name, _ in route_steps),
            assignments=[
                {"agentId": bridge.id(name), "task": task_desc} for name, task_desc in route_steps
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
        pages_read = count_fetched(results)
        notify(
            "researcher",
            "done",
            f"{len(results)} kaynaktan bulgular çıkarıldı; {pages_read} kaynağın tam metni okundu "
            f"({timings['researcher']:.1f} sn).",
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
        writer = create_writer_agent(writer_llm)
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
        body = polish_report(body, lang, len(results))
        timings["writer"] = round(time.perf_counter() - t_w, 2)
        traces["writer"] = body
        body = _fit_length(
            bridge, writer_llm, topic, body, lang, opts, notify, timings, n_sources=len(results)
        )
        notify(
            "writer",
            "done",
            f"{'İlk taslak' if use_critic else 'Rapor'} hazır, {len(body.split())} kelime "
            f"({timings['writer']:.1f} sn).",
        )

        review: dict[str, Any] = {}
        if use_critic:
            body, review, results = _critique_and_revise(
                bridge, llm, critic_llm, writer_llm, topic, body, results,
                lang, opts, notify, timings, traces, use_followup=use_followup,
            )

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
            review=review,
            pages_read=count_fetched(results),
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