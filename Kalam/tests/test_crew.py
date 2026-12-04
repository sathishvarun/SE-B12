"""The real CrewAI hierarchical crew, driven by a scripted stand-in model (no API calls).

Proves the Manager delegates every task to a sub-agent, each sub-agent reports back
through the Manager, guardrails accept the sourced output, and the report is saved."""
import json

from sqlalchemy import select

from crewai.llms.base_llm import BaseLLM

from app.crew import builder, runner
from app.db import Run, RunEvent, User, db_session

SAMPLE = runner.load_sample()
TASK_TO_AGENT = {"Competitor research": "Market Researcher", "Customer reviews": "Review Analyst",
                 "Strategy": "Strategy Analyst", "Final report": "Report Writer"}


def answer_for(task_name: str) -> str:
    if task_name == "Competitor research":
        return json.dumps({"competitors": SAMPLE["competitors"], "sources": SAMPLE["sources"]})
    if task_name == "Final report":
        return json.dumps(SAMPLE)
    return f"Findings for {task_name or 'the manager'}: done."


class ScriptedLLM(BaseLLM):
    delegated: dict = {}

    def call(self, messages, tools=None, callbacks=None, available_functions=None, from_task=None,
             from_agent=None, response_model=None, **kw):
        role = getattr(from_agent, "role", "")
        task = getattr(from_task, "name", "") or ""
        if role == "Manager":
            if self.delegated.get(task):
                return "Thought: The specialist delivered.\nFinal Answer: " + answer_for(task)
            self.delegated[task] = True
            return ("Thought: Assign this.\nAction: Delegate work to coworker\nAction Input: "
                    + json.dumps({"task": f"Please handle: {task}", "context": "Founder brief",
                                  "coworker": TASK_TO_AGENT.get(task, "Market Researcher")}))
        return "Thought: Done.\nFinal Answer: " + answer_for(task)

    def supports_function_calling(self):
        return False

    def supports_stop_words(self):
        return True

    def get_context_window_size(self):
        return 200000


def _new_run() -> str:
    with db_session() as db:
        u = User(email=f"crew{len(db.scalars(select(User)).all())}@example.com")
        db.add(u)
        db.flush()
        r = Run(user_id=u.id, idea="Millet lunch boxes", market_a="Coimbatore", customer="Office")
        db.add(r)
        db.flush()
        return r.id


def _factory(run_id, model, step_cb, task_cb):
    return builder.build_crew(run_id, model, step_cb, task_cb,
                              llm=ScriptedLLM(model="scripted"), manager_llm=ScriptedLLM(model="scripted-manager"))


def test_manager_delegates_every_task(app_started):
    rid = _new_run()
    runner.execute(rid, crew_factory=_factory)
    with db_session() as db:
        run = db.get(Run, rid)
        assert run.status == "done", run.error
        events = list(db.scalars(select(RunEvent).where(RunEvent.run_id == rid).order_by(RunEvent.id)))
    handovers = [e for e in events if e.kind == "handover"]
    assert [e.target for e in handovers] == list(TASK_TO_AGENT.values())
    assert all(e.agent == "Manager" for e in handovers)
    backs = [e for e in events if e.kind == "report_back"]
    assert all(e.target == "Manager" for e in backs) and len(backs) >= 4
    rep = json.loads(run.report_json)
    assert len(rep["competitors"]) == 3 and len(rep["launch_plan"]) == 4


def test_crew_structure():
    crew = _factory("x" * 16, "claude-sonnet-5-5", runner.make_step_callback("x"), lambda o: None)
    assert crew.process.value == "hierarchical"
    assert crew.manager_agent.role == "Manager" and crew.manager_agent.allow_delegation
    assert {a.role for a in crew.agents} == set(TASK_TO_AGENT.values())
    assert all(not a.allow_delegation for a in crew.agents)
    assert all(t.expected_output for t in crew.tasks) and len(crew.tasks) == 4


def test_stop_halts_the_crew(app_started):
    rid = _new_run()
    with db_session() as db:
        db.get(Run, rid).cancel_requested = True
    runner.execute(rid, crew_factory=_factory)
    with db_session() as db:
        assert db.get(Run, rid).status == "cancelled"


def test_rejections_show_on_the_live_page(app_started):
    rid = _new_run()
    check = builder.logged(lambda out: (False, "Fix these: GreenBowl has no working source link"), rid,
                           "Competitor research", "Market Researcher")
    assert check("anything")[0] is False
    with db_session() as db:
        ev = db.scalars(select(RunEvent).where(RunEvent.run_id == rid, RunEvent.kind == "guardrail")).first()
        assert ev and ev.target == "Market Researcher" and "no working source link" in ev.text
