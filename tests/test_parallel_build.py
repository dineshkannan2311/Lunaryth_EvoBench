"""M3 builders work at the same time; results, failures and their order stay as before."""

import threading
import time
from types import SimpleNamespace

from evobench.m3_forward_engineering import station, workspace
from evobench.shared.agent_runner import AgentRecord, AgentRejectedError, Attempt


def _fake_station(monkeypatch, tmp_path, reject=()):
    busy, most, lock = [0], [0], threading.Lock()

    def work(role):
        with lock:
            busy[0] += 1
            most[0] = max(most[0], busy[0])
        time.sleep(0.3)
        with lock:
            busy[0] -= 1
        if role in reject:
            raise AgentRejectedError(AgentRecord(agent=role, provider="f", model="m", accepted=False,
                                                 attempts=[Attempt(number=1, problems=[f"{role} bad"])]))
        return SimpleNamespace(role=role)

    folder = lambda t, slug, role, cache_dir=None: tmp_path / slug / role  # noqa: E731
    monkeypatch.setattr(workspace, "role_dir", folder)
    monkeypatch.setattr(workspace, "prepare", lambda t, slug, role, *a, **k: folder(t, slug, role))
    monkeypatch.setattr(workspace, "load_info", lambda f: SimpleNamespace(round=1))
    monkeypatch.setattr(workspace, "save_result", lambda f, r: None)
    monkeypatch.setattr(station, "instruction_for", lambda *a, **k: "task")
    monkeypatch.setattr(station, "_low_diversity", lambda *a: False)
    monkeypatch.setattr(station, "prepare_shared", lambda *a: None)
    monkeypatch.setattr(station, "_graph_plan", lambda *a: (None, None))
    monkeypatch.setattr(station, "_how_api", lambda *a: "")
    monkeypatch.setattr(station.roles, "brief", lambda *a, **k: "brief")
    monkeypatch.setattr(station, "_tell_result", lambda *a: None)
    monkeypatch.setattr(station, "_api_developer", lambda role, *a, **k: work(role))
    monkeypatch.setattr(station, "_api_tester", lambda *a: work("tester"))
    monkeypatch.setattr(station, "_escalate", lambda role, folder, t, s, b, err: (_ for _ in ()).throw(err))
    return most


def test_the_three_builders_work_at_the_same_time(monkeypatch, tmp_path):
    most = _fake_station(monkeypatch, tmp_path, reject=("alt_developer",))
    settings = SimpleNamespace(for_agent=lambda role: SimpleNamespace(provider="fake"))
    start = time.monotonic()
    out = station.run(SimpleNamespace(), settings, "modulo")
    assert time.monotonic() - start < 0.8 and most[0] == 3            # one after another would take 0.9 s
    assert out.done == ["developer", "tester"] and out.failed == {"alt_developer": ["alt_developer bad"]}


def test_one_after_another_when_parallel_is_off(monkeypatch, tmp_path):
    most = _fake_station(monkeypatch, tmp_path)
    monkeypatch.setattr(station, "together", lambda jobs: jobs)       # what EVOBENCH_PARALLEL=1 does
    settings = SimpleNamespace(for_agent=lambda role: SimpleNamespace(provider="fake"))
    out = station.run(SimpleNamespace(), settings, "modulo")
    assert most[0] == 1 and out.done == ["developer", "alt_developer", "tester"]


def test_the_plan_is_saved_even_before_the_task_folder_exists(tmp_path, monkeypatch):
    from evobench.m1_reverse_engineering import code_graph as cg

    plan = SimpleNamespace(model_dump_json=lambda indent=1: "{}")
    monkeypatch.setattr(cg, "load_or_build", lambda target: SimpleNamespace(package="calc"))
    monkeypatch.setattr(cg, "seeds_from_text", lambda graph, text: [])
    monkeypatch.setattr(cg, "context_plan", lambda *a: plan)
    monkeypatch.setattr(cg, "mermaid_focus", lambda graph, p: "graph TD")
    new_task = tmp_path / "brand-new-task" / "developer"           # nothing of it exists yet (bug of 3 Dec)
    assert station._graph_plan(SimpleNamespace(), "task", [], new_task)[1] is plan
    assert (tmp_path / "brand-new-task" / "context-plan.json").exists()
