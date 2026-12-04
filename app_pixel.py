"""Research Team with Streamlit, CrewAI, Qwen/Ollama and Pixel Office events.

Original app.py is NOT modified. Run: streamlit run app_pixel.py
"""
from io import BytesIO
from xml.sax.saxutils import escape

import streamlit as st
from crewai import Agent, Crew, LLM, Task
from ddgs import DDGS
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from pixel_bridge import PixelBridge

llm = LLM(model="ollama/qwen2.5:3b", base_url="http://localhost:11434", temperature=0.3)


def search(topic):
    # Note: DDGS returns snippets. This is NOT full-page retrieval or citation verification.
    return DDGS().text(topic, max_results=4)


def one_agent(role, goal, backstory, description, expected):
    agent = Agent(role=role, goal=goal, backstory=backstory, llm=llm,
                  verbose=False, allow_delegation=False)
    task = Task(description=description, expected_output=expected, agent=agent)
    return str(Crew(agents=[agent], tasks=[task], verbose=False).kickoff().raw)


def run_phase(bridge, name, from_name, label, goal, backstory, description, expected):
    bridge.begin(name, label, from_name)
    try:
        result = one_agent(name, goal, backstory, description, expected)
    except Exception as exc:
        bridge.fail(name, exc)
        raise
    bridge.finish(name, result)
    return result


def run_crew(topic):
    bridge = PixelBridge()
    if not bridge.emit("run_start", text=topic[:2000], target=None):
        st.warning("Pixel Office not connected: check the four agent names, patched backend and port 8787. Research will still run.")
    try:
        plan = run_phase(
            bridge, "Planner", None, "Plan the research", "Split topic into research questions",
            "A research team coordinator. Be concise and practical.",
            f"Topic: {topic}\nList 3 concise research questions in English. No factual claims or citations.",
            "Three research questions"
        )
        bridge.emit("route", leadId=bridge.id("Planner"),
                    note="Researcher → Analyst → Writer",
                    assignments=[
                        {"agentId": bridge.id(name), "task": task}
                        for name, task in (
                            ("Researcher", "Find evidence"),
                            ("Analyst", "Compare evidence"),
                            ("Writer", "Write report"),
                        )
                    ])
        bridge.begin("Researcher", "Search sources and extract findings", "Planner")
        try:
            results = search(topic)
            if not results:
                raise RuntimeError("No web search results. Research stopped to avoid inventing sources.")
            sources = "\n".join(
                f"[{i+1}] {r.get('title','Untitled')}: {r.get('body','')[:1500]} "
                f"({r.get('href','')})"
                for i, r in enumerate(results)
            )
            facts = one_agent(
                "Researcher", "Extract evidence from supplied web snippets",
                "A careful researcher: never invent sources or facts.",
                f"Topic: {topic}\nResearch questions:\n{plan}\nWeb search snippets:\n{sources}\n"
                "Extract supported findings in English, each citing [1], [2], etc. "
                "If unsupported, state insufficient evidence.",
                "Bulleted findings with [number] citations"
            )
        except Exception as exc:
            bridge.fail("Researcher", exc)
            raise
        bridge.finish("Researcher", facts)

        analysis = run_phase(
            bridge, "Analyst", "Researcher", "Evaluate research findings",
            "Compare and question evidence", "A skeptical, critical research analyst.",
            f"Topic: {topic}\nFindings:\n{facts}\nSources:\n{sources}\n"
            "Identify themes, agreements, limitations and potential contradictions. "
            "Do not introduce unsupported new claims. Answer in English.",
            "Short evidence-based analysis"
        )
        body = run_phase(
            bridge, "Writer", "Analyst", "Write research report",
            "Produce concise evidence-based reports", "A clear writer who does not fabricate citations.",
            f"Topic: {topic}\nFindings:\n{facts}\nAnalysis:\n{analysis}\n"
            "Write in English with Summary, Findings, Analysis and Conclusion headings. "
            "Cite the numbered supplied sources in the body, without inventing references. "
            "Do not add a Sources section; it will be appended exactly from the web results.",
            "Research report with four headings"
        )
        reference_list = "\n".join(
            f"- [{i+1}] {r.get('title','Untitled')} ({r.get('href','')})"
            for i, r in enumerate(results)
        )
        return f"{body}\n\n## Sources (search-result snippets)\n{reference_list}"
    finally:
        bridge.emit("run_done")


def make_pdf(topic, text):
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    story = [Paragraph(escape(f"Research Report: {topic}"), styles["Title"]), Spacer(1, 12)]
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


st.title("Multi-Agent Research Assistant + Pixel Office")
st.caption("Watch the agents live at http://localhost:5173 (Oficina).")
topic = st.text_input("Research topic", placeholder="Impact of AI on education")

if st.button("Research", disabled=not bool(topic.strip())):
    with st.spinner("Researcher, Analyst and Writer are working ..."):
        try:
            st.session_state["report"] = run_crew(topic.strip())
            st.session_state["topic"] = topic.strip()
        except Exception as exc:
            st.error(f"Research failed: {exc}")

if "report" in st.session_state:
    st.markdown(st.session_state["report"])
    st.download_button("Download PDF", make_pdf(st.session_state["topic"], st.session_state["report"]),
                       file_name="report.pdf", mime="application/pdf")
