"""The Kalam crew: a Manager agent plus the four agents from the brief.

Market Researcher -> Review Analyst -> Strategy Analyst -> Report Writer.

Process.hierarchical means the Manager receives each task, hands it to the
right agent, checks the result and passes it on to the next one. Agents never
talk to each other directly: every handover goes through the Manager."""
from typing import Any, Callable

from crewai import LLM, Agent, Crew, Process, Task

from ..config import config
from .guardrails import report_guardrail, scan_guardrail
from .schemas import CompetitorScan, KalamReport
from .tools import tools_for

MANAGER = "Manager"

AGENT_SPECS: dict[str, dict[str, Any]] = {
    "Market Researcher": dict(
        goal="Find 3 to 5 real competitors in the city, with their current prices, offers and sales channels, "
             "and a source link for every price.",
        backstory=("You spent eight years as a field researcher for retail and food brands across Tamil Nadu. "
                   "You never guess a price: if you can't find the page that shows it, you say so."),
        tools=["search", "read"],
        does="Finds competitors, prices and where they sell",
    ),
    "Review Analyst": dict(
        goal="Find what customers like and complain about for each competitor, from Google Maps reviews and listings.",
        backstory=("You read thousands of customer reviews a week. You spot the complaints that repeat, count "
                   "them and only report what you can link to."),
        tools=["maps", "search"],
        does="Reads Google reviews: likes and complaints",
    ),
    "Strategy Analyst": dict(
        goal="Compare the competitors, find the market gap, and suggest a price and positioning for the founder.",
        backstory=("A strategist who has helped dozens of Tamil Nadu founders launch. You build only on the "
                   "evidence the team found and say clearly where the opportunity is."),
        tools=[],
        does="Finds the market gap, price and positioning",
    ),
    "Report Writer": dict(
        goal="Write a clean, founder-friendly report with all six sections and every source.",
        backstory=("An editor who writes for busy founders: short sentences, real numbers, every number cited. "
                   "You never invent facts the team didn't find."),
        tools=[],
        does="Writes the final 6-section report",
    ),
}

AGENT_ORDER = [MANAGER] + list(AGENT_SPECS.keys())


def make_llm(model: str, max_tokens: int = 8000) -> LLM:
    # No temperature: current Claude models and the Anthropic SDK don't accept it.
    return LLM(model=model, provider="anthropic", api_key=config.ANTHROPIC_API_KEY, max_tokens=max_tokens)


def logged(guardrail, run_id: str, task_name: str, owner: str):
    """Records each rejected answer, so the live page shows the Manager sending work back."""
    def check(output: Any):
        ok, result = guardrail(output)
        if not ok and run_id:
            from ..services.events import add_event
            add_event(run_id, "guardrail", f"Sent back to {owner}: {str(result)[:500]}", agent=MANAGER, target=owner)
        return ok, result
    return check


def build_tasks(run_id: str = "") -> list[Task]:
    research = Task(
        name="Competitor research",
        description=(
            "Business idea: {idea}. City: {city}. Target customer: {customer}. "
            "Known competitors to include if they are real: {known}.\n"
            "Find 3 to 5 real, currently operating competitors in {city}. For each give: name, price as shown "
            "with its unit (in rupees), price_value as a plain number, sales channel, one strength, one weakness, "
            "Google rating if seen, and source_ids pointing at the pages that show the price. List every page you "
            "used in sources with id, title and full url. Never invent a price or a link."
        ),
        expected_output=("JSON only, matching CompetitorScan: 'competitors' (3 to 5 items) and 'sources' "
                         "(id, title, url). Every competitor cites at least one source id."),
        output_pydantic=CompetitorScan,
        guardrail=logged(scan_guardrail, run_id, "Competitor research", "Market Researcher"),
        guardrail_max_retries=3,
    )
    reviews = Task(
        name="Customer reviews",
        description=("For each competitor found, read their Google Maps reviews. List the complaints that repeat "
                     "(which competitors, roughly how many reviews) and what customers like, with source links."),
        expected_output="A list of complaints and likes, each with the competitors it applies to, a rough count and links.",
        context=[research],
    )
    strategy = Task(
        name="Strategy",
        description=("Using the competitors and reviews, build a comparison of price, channel, strength and "
                     "weakness. Find the one clearest market gap in {city} for {idea}, and recommend positioning "
                     "as a one-line offer with a price in rupees for {customer}."),
        expected_output="A short comparison, the market gap in two sentences, and a one-line positioning with a price.",
        context=[research, reviews],
    )
    report = Task(
        name="Final report",
        description=(
            "Write the final report for the founder. Use only facts the team found. Fill every field of the "
            "KalamReport schema: title, idea, city, target_customer, competitors (with price, channel, strength, "
            "weakness, rating, source_ids), complaints (text, competitors, mentions, source_ids), praises, "
            "market_gap, positioning, launch_plan (weeks 1 to 4, each with a focus and actions) and sources "
            "(id, title, url). Keep source ids consistent."
        ),
        expected_output="JSON only, matching the KalamReport schema exactly, with all six sections filled.",
        context=[research, reviews, strategy],
        output_pydantic=KalamReport,
        guardrail=logged(report_guardrail, run_id, "Final report", "Report Writer"),
        guardrail_max_retries=3,
    )
    return [research, reviews, strategy, report]


def build_crew(run_id: str, model: str, step_cb_for: Callable[[str], Callable[[Any], None]],
               task_cb: Callable[[Any], None], llm: Any = None, manager_llm: Any = None,
               worker_model: str | None = None) -> Crew:
    llm = llm or make_llm(worker_model or model, max_tokens=6000)
    manager_llm = manager_llm or make_llm(model)
    agents = [
        Agent(role=name, goal=spec["goal"], backstory=spec["backstory"],
              tools=tools_for(run_id, name, spec["tools"]), llm=llm, allow_delegation=False,
              verbose=False, max_iter=8, step_callback=step_cb_for(name))
        for name, spec in AGENT_SPECS.items()
    ]
    manager = Agent(
        role=MANAGER,
        goal=("Deliver a trustworthy competitor report by giving each task to the right agent once, checking their "
              "work and sending it back only if something required is missing."),
        backstory=("You run Kalam's research team. You never do the research yourself: you brief each agent "
                   "clearly in one message with all the context it needs, and hand its result to the next agent. "
                   "You don't ask agents to re-verify work that already has sources; you keep the team fast."),
        llm=manager_llm, allow_delegation=True, verbose=False, max_iter=15,
        step_callback=step_cb_for(MANAGER),
    )
    return Crew(name="Kalam competitor research crew", agents=agents, tasks=build_tasks(run_id),
                process=Process.hierarchical, manager_agent=manager, task_callback=task_cb,
                verbose=False, max_rpm=40)
