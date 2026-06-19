# Workaround for CrewAI bug #5886 — cache_breakpoint gets injected into
# messages for ALL providers, but only Anthropic's adapter knows how to
# strip it. Groq rejects it outright. This disables that injection.
import os
from pathlib import Path
from dotenv import load_dotenv
from services.tools import web_search
import threading
import queue
from crewai import Agent, Task, Crew, Process, LLM
import crewai.llms.cache as _crewai_cache
_crewai_cache.mark_cache_breakpoint = lambda msg: msg

# ... rest of your existing imports stay exactly the same

load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")

llm = LLM(
    model="groq/llama-3.1-8b-instant",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.3
)


def build_crew(company: str, focus: str = None):
    focus_line = f" with special focus on {focus}" if focus else ""

    researcher = Agent(
        role="Research Analyst",
        goal=f"Find accurate, current information about {company}{focus_line}",
        backstory=(
            "A meticulous research analyst who gathers factual, current information "
            "about companies and markets, always citing where information came from."
        ),
        tools=[web_search],
        llm=llm,
        verbose=True
    )

    analyst = Agent(
        role="Market Analyst",
        goal="Analyze research findings and identify strengths, weaknesses, opportunities, threats",
        backstory=(
            "A sharp market analyst who thinks critically and avoids generic statements — "
            "every point is backed by something specific from the research."
        ),
        llm=llm,
        verbose=True
    )

    writer = Agent(
        role="Senior Business Writer",
        goal="Produce a clear, well-structured competitive analysis report",
        backstory=(
            "A senior business writer who turns analyst notes into polished reports "
            "executives actually read. Concise, no fluff."
        ),
        llm=llm,
        verbose=True
    )

    research_task = Task(
        description=(
            f"Research {company}{focus_line}. Find what it does, main products, recent "
            f"news, and market position. Use the web search tool at least twice with "
            f"different queries."
        ),
        expected_output="Detailed research notes with key facts and sources.",
        agent=researcher
    )

    analysis_task = Task(
        description=(
            f"Using the research notes, analyze {company}'s strengths, weaknesses, "
            f"opportunities, and threats. Be specific — reference facts from the research."
        ),
        expected_output="A SWOT-style analysis with 2-3 points per category.",
        agent=analyst,
        # receives research_task's output automatically
        context=[research_task]
    )

    writing_task = Task(
        description=(
            f"Write a final competitive analysis report on {company} combining the "
            f"research notes and SWOT analysis into one polished document."
        ),
        expected_output=(
            "A structured report with sections: Overview, Key Findings, SWOT Analysis, "
            "Conclusion. Plain text, no JSON."
        ),
        agent=writer,
        context=[research_task, analysis_task]
    )

    crew = Crew(
        agents=[researcher, analyst, writer],
        tasks=[research_task, analysis_task, writing_task],
        process=Process.sequential,  # each task runs in order, feeding the next
        verbose=True
    )

    return crew, research_task, analysis_task, writing_task


def run_analysis(company: str, focus: str = None) -> dict:
    crew, research_task, analysis_task, writing_task = build_crew(
        company, focus)

    crew.kickoff(inputs={"company": company})

    return {
        "research_notes": research_task.output.raw,
        "analysis": analysis_task.output.raw,
        "final_report": writing_task.output.raw
    }


def run_analysis_streaming(company: str, focus: str = None):
    """
    Generator — yields progress events as each agent finishes its task.
    Runs crew.kickoff() in a background thread so the main thread can
    poll the event queue without blocking.
    """
    event_queue = queue.Queue()
    crew, research_task, analysis_task, writing_task = build_crew(
        company, focus)

    # Attach callbacks — CrewAI calls these automatically when a task completes
    research_task.callback = lambda output: (
        event_queue.put(
            {"event": "task_done", "agent": "Research Analyst", "preview": output.raw[:200]}),
        event_queue.put({"event": "agent_start", "agent": "Market Analyst"})
    )
    analysis_task.callback = lambda output: (
        event_queue.put(
            {"event": "task_done", "agent": "Market Analyst", "preview": output.raw[:200]}),
        event_queue.put(
            {"event": "agent_start", "agent": "Senior Business Writer"})
    )
    writing_task.callback = lambda output: (
        event_queue.put(
            {"event": "task_done", "agent": "Senior Business Writer", "preview": output.raw[:200]}),
    )

    result_holder = {}

    def worker():
        try:
            event_queue.put(
                {"event": "agent_start", "agent": "Research Analyst"})
            crew.kickoff(inputs={"company": company})
            result_holder["research_notes"] = research_task.output.raw
            result_holder["analysis"] = analysis_task.output.raw
            result_holder["final_report"] = writing_task.output.raw
        except Exception as e:
            event_queue.put({"event": "error", "message": str(e)})
        finally:
            event_queue.put({"event": "done"})

    thread = threading.Thread(target=worker)
    thread.start()

    while True:
        item = event_queue.get()
        yield item
        if item.get("event") in ("done", "error"):
            break

    thread.join()
    if "final_report" in result_holder:
        yield {"event": "result", **result_holder}
