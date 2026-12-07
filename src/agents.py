"""Agent definitions for the multi-agent research crew."""

from crewai import Agent, LLM
from src.config import get_llm


def create_planner_agent(llm: LLM | None = None) -> Agent:
    return Agent(
        role="Planner",
        goal="Split topic into research questions",
        backstory="A research team coordinator. Be concise and practical.",
        llm=llm or get_llm(),
        verbose=False,
        allow_delegation=False,
    )


def create_researcher_agent(llm: LLM | None = None) -> Agent:
    return Agent(
        role="Researcher",
        goal="Extract evidence from supplied web snippets",
        backstory="A careful researcher who only uses the provided sources and never invents facts.",
        llm=llm or get_llm(),
        verbose=False,
        allow_delegation=False,
    )


def create_analyst_agent(llm: LLM | None = None) -> Agent:
    return Agent(
        role="Analyst",
        goal="Analyze findings, spot patterns, agreements, and contradictions",
        backstory="A skeptical, critical research analyst who avoids speculation.",
        llm=llm or get_llm(),
        verbose=False,
        allow_delegation=False,
    )


def create_writer_agent(llm: LLM | None = None) -> Agent:
    return Agent(
        role="Writer",
        goal="Write a clear, structured, evidence-based research report",
        backstory="A technical writer who never invents facts or fabricates citations.",
        llm=llm or get_llm(),
        verbose=False,
        allow_delegation=False,
    )

def create_critic_agent(llm: LLM | None = None) -> Agent:
    return Agent(
        role="Critic",
        goal="Fact-check a report against the supplied sources and flag every unsupported claim",
        backstory=(
            "A strict, skeptical fact-checker. Verifies each claim, number, name and "
            "citation against the sources, never adds new facts, never praises."
        ),
        llm=llm or get_llm(),
        verbose=False,
        allow_delegation=False,
    )