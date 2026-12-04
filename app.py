import streamlit as st
from io import BytesIO
from xml.sax.saxutils import escape
from crewai import Agent, Task, Crew, LLM
from ddgs import DDGS
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

llm = LLM(model="ollama/qwen2.5:3b",
          base_url="http://localhost:11434",
          temperature=0.3)


def search(topic):
    try:
        return DDGS().text(topic, max_results=4)
    except Exception:
        return []


def run_crew(topic):
    results = search(topic)
    sources = "\n".join(
        f"[{i+1}] {r['title']}: {r['body']} ({r['href']})"
        for i, r in enumerate(results)
    ) or "No sources found."

    researcher = Agent(
        role="Researcher",
        goal="Extract key facts from the given sources",
        backstory="A careful researcher who only uses the provided sources.",
        llm=llm, verbose=False)
    analyst = Agent(
        role="Analyst",
        goal="Analyze findings, spot patterns and contradictions",
        backstory="A critical analyst who avoids speculation.",
        llm=llm, verbose=False)
    writer = Agent(
        role="Writer",
        goal="Write a clear, structured research report",
        backstory="A technical writer who never invents facts.",
        llm=llm, verbose=False)

    t1 = Task(
        description=f"Topic: {topic}\n\nSources:\n{sources}\n\n"
                    "List the key findings as bullet points. "
                    "Use ONLY the sources above. Do not invent anything.",
        expected_output="Bullet list of findings",
        agent=researcher)
    t2 = Task(
        description="Analyze the findings: main themes, agreements, "
                    "contradictions, limitations.",
        expected_output="Short analysis",
        agent=analyst, context=[t1])
    t3 = Task(
        description="Write a report in English with exactly these sections: "
                    "Summary, Findings, Conclusion. Use only the given "
                    "findings and analysis. Do not write a Sources section.",
        expected_output="Report with Summary, Findings, Conclusion",
        agent=writer, context=[t1, t2])

    crew = Crew(agents=[researcher, analyst, writer],
                tasks=[t1, t2, t3])
    body = crew.kickoff().raw

    src_text = "\n".join(f"- {r['title']} ({r['href']})" for r in results)
    return f"{body}\n\n## Sources\n{src_text}"


def make_pdf(topic, text):
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    story = [Paragraph(escape(f"Research Report: {topic}"), styles["Title"]),
             Spacer(1, 12)]
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            story.append(Spacer(1, 6))
        elif line.startswith("#"):
            story.append(Paragraph(escape(line.lstrip("# ")), styles["Heading2"]))
        else:
            story.append(Paragraph(escape(line), styles["BodyText"]))
    doc.build(story)
    return buf.getvalue()


st.title("Multi-Agent Research Assistant")
topic = st.text_input("Research topic")

if st.button("Research") and topic:
    with st.spinner("Agents are working (1-3 min)..."):
        st.session_state["report"] = run_crew(topic)
        st.session_state["topic"] = topic

if "report" in st.session_state:
    st.markdown(st.session_state["report"])
    st.download_button("Download PDF",
                       make_pdf(st.session_state["topic"],
                                st.session_state["report"]),
                       file_name="report.pdf",
                       mime="application/pdf")