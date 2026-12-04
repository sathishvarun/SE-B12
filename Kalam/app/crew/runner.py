"""Runs a crew in the background and streams what happens into the database.

The live agent floor reads those events. Runs are queued so only a few crews
work at once (admin setting), and each can be stopped mid-way."""
from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from typing import Any

from ..config import config as _cfg
from ..db import Run, db_session, get_setting, utcnow
from ..services.events import add_event
from .builder import AGENT_ORDER, MANAGER, build_crew
from .schemas import KalamReport

SAMPLE_PATH = Path(__file__).parent / "sample_report.json"
_slots_lock = threading.Lock()
_active: set[str] = set()


class RunCancelled(Exception):
    pass


def load_sample() -> dict[str, Any]:
    return json.loads(SAMPLE_PATH.read_text())


def estimate_cost(tokens_in: int, tokens_out: int) -> float:
    with db_session() as db:
        pin = float(get_setting(db, "price_in_per_m") or 3.0)
        pout = float(get_setting(db, "price_out_per_m") or 15.0)
    return round(tokens_in / 1e6 * pin + tokens_out / 1e6 * pout, 4)


def _is_cancelled(run_id: str) -> bool:
    with db_session() as db:
        run = db.get(Run, run_id)
        return bool(run and run.cancel_requested)


def _short(text: Any, n: int = 280) -> str:
    s = " ".join(str(text or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


# Which agent object belongs to which research run (CrewAI events are global).
_AGENT_RUNS: dict[int, str] = {}
_bus_ready = False


def register_agents(run_id: str, agents: list[Any]) -> None:
    for a in agents:
        _AGENT_RUNS[id(a)] = run_id


def _listen_to_crewai() -> None:
    """Every time the Manager hands a task to an agent, CrewAI starts that agent: that's a
    handover. When the agent finishes, it reports back to the Manager. Works for both
    tool-calling styles, so the live page always shows who is working."""
    global _bus_ready
    if _bus_ready:
        return
    from crewai.events.event_bus import crewai_event_bus
    from crewai.events.types.agent_events import AgentExecutionCompletedEvent, AgentExecutionStartedEvent

    @crewai_event_bus.on(AgentExecutionStartedEvent)
    def _started(source, event):  # noqa: ANN001
        agent = event.agent
        run_id = _AGENT_RUNS.get(id(agent))
        if run_id and agent.role != MANAGER:
            task = getattr(event.task, "description", "") or event.task_prompt
            add_event(run_id, "handover", f"Assigns {agent.role}: {_short(task, 200)}", agent=MANAGER,
                      target=agent.role)

    @crewai_event_bus.on(AgentExecutionCompletedEvent)
    def _completed(source, event):  # noqa: ANN001
        agent = event.agent
        run_id = _AGENT_RUNS.get(id(agent))
        if run_id and agent.role != MANAGER:
            add_event(run_id, "report_back", _short(event.output, 300), agent=agent.role, target=MANAGER)

    _bus_ready = True


def make_step_callback(run_id: str):
    """One callback per agent. Its job is to stop the crew when the user presses Stop."""
    def for_agent(label: str):
        def cb(step: Any) -> None:
            if _is_cancelled(run_id):
                raise RunCancelled("Stopped")
        return cb
    return for_agent


def make_task_callback(run_id: str):
    def cb(output: Any) -> None:
        name = getattr(output, "name", None) or getattr(output, "description", "")[:40]
        add_event(run_id, "task", f"Manager approved: {name}", agent=MANAGER)
    return cb


# ---------------------------------------------------------------- queue

def submit(run_id: str) -> None:
    threading.Thread(target=_worker, args=(run_id,), daemon=True, name=f"run-{run_id}").start()


def _worker(run_id: str) -> None:
    add_event(run_id, "info", "Brief received. Waiting for a free research slot.", agent=MANAGER)
    while True:
        with db_session() as db:
            limit = int(get_setting(db, "max_concurrent_runs") or 2)
            run = db.get(Run, run_id)
            if run is None or run.cancel_requested:
                if run is not None:
                    run.status, run.finished_at = "cancelled", utcnow()
                return
        with _slots_lock:
            if len(_active) < limit:
                _active.add(run_id)
                break
        time.sleep(2)
    try:
        execute(run_id)
    finally:
        with _slots_lock:
            _active.discard(run_id)
        for k in [k for k, v in _AGENT_RUNS.items() if v == run_id]:
            _AGENT_RUNS.pop(k, None)


def active_runs() -> list[str]:
    with _slots_lock:
        return list(_active)


def execute(run_id: str, crew_factory=None) -> None:
    with db_session() as db:
        run = db.get(Run, run_id)
        run.status, run.started_at = "running", utcnow()
        model = run.model or get_setting(db, "model")
        worker_model = get_setting(db, "worker_model") or model
        run.model = model
        inputs = {
            "idea": run.idea, "customer": run.customer or "not specified",
            "city": run.market_a, "known": run.known_competitors or "none given",
        }
        simulated, user_id = run.simulated, run.user_id
    add_event(run_id, "info", f"Brief received: {inputs['idea']} in {inputs['city']}.", agent=MANAGER)
    try:
        if simulated:
            report = simulate(run_id, inputs)
            tokens_in = tokens_out = 0
        else:
            factory = crew_factory or build_crew
            _listen_to_crewai()
            crew = (factory(run_id, model, make_step_callback(run_id), make_task_callback(run_id),
                            worker_model=worker_model) if crew_factory is None
                    else factory(run_id, model, make_step_callback(run_id), make_task_callback(run_id)))
            register_agents(run_id, list(crew.agents) + ([crew.manager_agent] if crew.manager_agent else []))
            result = crew.kickoff(inputs=inputs)
            if _is_cancelled(run_id):
                raise RunCancelled("Stopped")
            report = collect_report(crew, result)
            usage = getattr(result, "token_usage", None)
            tokens_in = int(getattr(usage, "prompt_tokens", 0) or 0)
            tokens_out = int(getattr(usage, "completion_tokens", 0) or 0)
        finish_success(run_id, user_id, report, tokens_in, tokens_out)
    except RunCancelled:
        with db_session() as db:
            run = db.get(Run, run_id)
            run.status, run.finished_at = "cancelled", utcnow()
        add_event(run_id, "error", "Run stopped. No further searches or AI calls will be made.", agent=MANAGER)
    except Exception as exc:  # noqa: BLE001 - any failure must be recorded, not crash the thread
        msg = friendly_error(exc)
        with db_session() as db:
            run = db.get(Run, run_id)
            run.status, run.finished_at, run.error = "failed", utcnow(), msg
        add_event(run_id, "error", msg, agent=MANAGER)


def friendly_error(exc: Exception) -> str:
    logging.getLogger("kalam").error("Research run failed", exc_info=exc)
    text = str(exc)
    low = text.lower()
    if "authentication" in low or "api key" in low or "401" in low:
        return "The Claude API key was rejected. The admin needs to check it."
    if "credit" in low or "billing" in low:
        return "The Claude account is out of credit. The admin needs to top it up."
    if "rate" in low and "limit" in low:
        return "The AI service is busy right now. Please try again in a few minutes."
    if "guardrail" in low or "validation" in low:
        return "The agents couldn't find enough sourced competitors for this idea and city. Try a broader idea or a bigger city."
    return f"Something went wrong while researching ({type(exc).__name__}). Please try again."


def collect_report(crew: Any, result: Any) -> dict[str, Any]:
    report_task = next(t for t in crew.tasks if t.name == "Final report")
    rep = getattr(report_task.output, "pydantic", None)
    if rep is None:
        from .guardrails import extract_json
        rep = KalamReport.model_validate(extract_json(report_task.output.raw))
    return rep.model_dump()


def finish_success(run_id: str, user_id: int, report: dict[str, Any], tokens_in: int, tokens_out: int) -> None:
    KalamReport.model_validate(report)  # last safety check before saving
    cost = estimate_cost(tokens_in, tokens_out)
    with db_session() as db:
        run = db.get(Run, run_id)
        run.report_json = json.dumps(report)
        run.tokens_in, run.tokens_out, run.cost_usd = tokens_in, tokens_out, cost
        run.status, run.finished_at = "done", utcnow()
        saved = save_report_file(run, report)
    add_event(run_id, "done", f"Report ready with all 6 sections. Saved as {saved}.", agent="Report Writer",
              target=MANAGER)


def save_report_file(run: Run, report: dict[str, Any]) -> str:
    """The brief asks for the report to be saved to a file: data/reports/<id>.md"""
    from ..services.report_view import to_markdown
    folder = _cfg.DATA_DIR / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"report-{run.id}.md"
    path.write_text(to_markdown(report, run), encoding="utf-8")
    return f"report-{run.id}.md"


# ---------------------------------------------------------------- simulation

def simulate(run_id: str, inputs: dict[str, Any], delay: float | None = None) -> dict[str, Any]:
    """Plays a realistic run without calling any API. Only used when KALAM_SIMULATE=true,
    so the screens can be shown before keys are added. Clearly labelled."""
    delay = 0.8 if delay is None else delay
    city = inputs["city"]
    script = [
        ("handover", MANAGER, "Market Researcher", f"Assigns Market Researcher: find 3 to 5 competitors in {city} with prices and links."),
        ("tool", "Market Researcher", "", f"Searching the web: {inputs['idea']} {city} price"),
        ("tool", "Market Researcher", "", "Reading page: competitor menu and prices"),
        ("report_back", "Market Researcher", MANAGER, "Found 3 competitors, Rs 150 to Rs 240 a meal, each with a source link."),
        ("task", MANAGER, "", "Manager approved: Competitor research"),
        ("handover", MANAGER, "Review Analyst", "Assigns Review Analyst: read Google reviews for each competitor."),
        ("tool", "Review Analyst", "", "Reading Google Maps reviews: GreenBowl Kitchen"),
        ("report_back", "Review Analyst", MANAGER, "Top complaint, 27 reviews: same menu every day."),
        ("task", MANAGER, "", "Manager approved: Customer reviews"),
        ("handover", MANAGER, "Strategy Analyst", "Assigns Strategy Analyst: find the gap and suggest a price."),
        ("report_back", "Strategy Analyst", MANAGER, "Gap: rotating menu on a monthly office plan under Rs 200 a meal."),
        ("task", MANAGER, "", "Manager approved: Strategy"),
        ("handover", MANAGER, "Report Writer", "Assigns Report Writer: write the 6-section report with sources."),
        ("report_back", "Report Writer", MANAGER, "Report written with all 6 sections."),
        ("task", MANAGER, "", "Manager approved: Final report"),
    ]
    for kind, agent, target, text in script:
        if _is_cancelled(run_id):
            raise RunCancelled("Stopped")
        add_event(run_id, kind, text, agent=agent, target=target)
        time.sleep(delay)
    report = load_sample()
    report["title"] = f"[Simulation] Competitor Report: {inputs['idea']}, {city}"[:200]
    report["idea"], report["city"] = inputs["idea"], city
    return report


__all__ = ["submit", "execute", "simulate", "load_sample", "AGENT_ORDER", "RunCancelled", "active_runs"]
