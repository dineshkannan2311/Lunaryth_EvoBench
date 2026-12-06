"""Start from first or go on, the AI choice, the thinking time, and the live page's start button."""

import json
import sqlite3
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from evobench import go
from evobench.shared.config import load_settings
from evobench.shared.llm.cache import CachedClient
from test_go import _Fake, _steps

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import live  # noqa: E402


def test_fresh_moves_old_results_to_a_backup_and_ignores_old_answers(tmp_path, monkeypatch):
    old = tmp_path / ".cache" / "build" / "calc-abc" / "task1"
    old.mkdir(parents=True)
    (old / "result.json").write_text("{}", encoding="utf-8")
    (tmp_path / "tasks-calc").mkdir()
    (tmp_path / ".cache" / "build" / "other-abc").mkdir()       # another project: stays where it is
    seen, main = _steps(monkeypatch, tmp_path, [0, 0, 0, 0], [0.0])
    assert go.go("calc", page=False, run_id="go-f", cli_main=main, fresh=True, effort="high") == 0
    assert not (tmp_path / ".cache" / "build" / "calc-abc").exists()
    assert not (tmp_path / "tasks-calc").exists()
    assert (tmp_path / ".cache" / "build" / "other-abc").exists()
    backup = next((tmp_path / ".cache" / "backup").glob("calc-*"))
    assert (backup / "build" / "calc-abc" / "task1" / "result.json").exists()   # moved, not deleted
    assert (backup / "tasks-calc").exists()
    assert go.os.environ["EVOBENCH_REUSE_SINCE"] and go.os.environ["EVOBENCH_EFFORT"] == "high"
    info = json.loads((tmp_path / "runs" / "go-f" / "go.json").read_text(encoding="utf-8"))
    assert info["fresh"] is True and info["effort"] == "high" and info["reuse_since"]


def test_go_on_moves_nothing_and_reuses(tmp_path, monkeypatch):
    (tmp_path / "tasks-calc").mkdir()
    seen, main = _steps(monkeypatch, tmp_path, [0, 0, 0, 0], [0.0])
    monkeypatch.setenv("EVOBENCH_REUSE_SINCE", "9999-01-01 00:00:00")    # left over from an earlier fresh run
    assert go.go("calc", page=False, run_id="go-r", cli_main=main) == 0
    assert (tmp_path / "tasks-calc").exists()
    assert "EVOBENCH_REUSE_SINCE" not in go.os.environ and "EVOBENCH_EFFORT" not in go.os.environ


def test_reuse_since_asks_the_ai_again_and_keeps_the_older_answer(tmp_path, monkeypatch):
    monkeypatch.delenv("EVOBENCH_REUSE_SINCE", raising=False)
    fake = _Fake()
    db = tmp_path / "llm.sqlite"
    client = CachedClient(fake, "fake", "gpt-5", 0.2, db_path=db, mode="live")
    client.complete("a")
    client.complete("a")
    assert fake.calls == 1                       # saved answer used
    monkeypatch.setenv("EVOBENCH_REUSE_SINCE", "9999-01-01 00:00:00")
    client.complete("a")
    assert fake.calls == 2                       # older than "start from first": asked again
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT COUNT(*) FROM calls_older").fetchone()[0] == 1


def test_effort_setting_changes_only_thinking_models(tmp_path, monkeypatch):
    f = tmp_path / "models.yaml"
    f.write_text("default: {provider: deepseek, model: gpt-5, effort: low}\n"
                 "agents:\n  reader: {provider: deepseek, model: DeepSeek-V4-Pro}\n"
                 "  repair: {provider: deepseek, model: gpt-6.2-sol}\n", encoding="utf-8")
    monkeypatch.setenv("EVOBENCH_EFFORT", "high")
    s = load_settings(f, require_keys=False)
    assert s.for_agent("developer").effort == "high"
    assert s.for_agent("repair").effort == "high"
    assert s.agents["reader"].effort is None     # not a thinking model: nothing to change
    monkeypatch.setenv("EVOBENCH_EFFORT", "huge")
    with pytest.raises(ValueError):
        load_settings(f, require_keys=False)


def test_start_checks_every_value_before_it_starts_anything(tmp_path, monkeypatch):
    monkeypatch.setattr(live, "busy", lambda: "")
    monkeypatch.setattr(live.subprocess, "Popen", lambda *a, **k: pytest.fail("must not start"))
    good = {"folder": str(tmp_path), "models": "config/models.gpt5.yaml", "effort": "low", "tasks": 3, "limit": 5}
    assert "does not exist" in live.start({**good, "folder": str(tmp_path / "nope")})["error"]
    assert "unknown AI" in live.start({**good, "models": "config/models.manual.yaml"})["error"]
    assert "effort" in live.start({**good, "effort": "rm -rf"})["error"]
    assert "tasks" in live.start({**good, "tasks": 99})["error"]
    monkeypatch.setattr(live, "busy", lambda: "a run is still writing its story (go-x)")
    assert "not started" in live.start(good)["error"]


def test_start_builds_the_go_command(tmp_path, monkeypatch):
    got = {}

    class P:
        def __init__(self, cmd, **kw):
            got["cmd"] = cmd

        def poll(self):
            return None
    monkeypatch.setattr(live, "busy", lambda: "")
    monkeypatch.setattr(live.subprocess, "Popen", P)
    monkeypatch.setattr(live, "_started", {})
    r = live.start({"folder": str(tmp_path), "models": "config/models.gpt-6.2-sol.yaml", "effort": "medium",
                    "tasks": 4, "limit": 10, "fresh": True})
    assert r["ok"]
    assert got["cmd"][2:] == ["evobench.cli", "--models", "config/models.gpt-6.2-sol.yaml", "go", str(tmp_path),
                              "--tasks", "4", "--limit", "10", "--no-page", "--pause", "--fresh", "--effort",
                              "medium"]


def test_page_server_refuses_a_start_without_its_token(monkeypatch):
    server = ThreadingHTTPServer(("127.0.0.1", 0), live.Handler)
    monkeypatch.setattr(live, "PORT", server.server_address[1])
    monkeypatch.setattr(live, "start", lambda ask: {"ok": True})
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{live.PORT}"
    try:
        page = urllib.request.urlopen(url + "/").read().decode("utf-8")      # one page: it views and starts runs
        assert live.TOKEN in page and "__TOKEN__" not in page and 'id="newrun"' in page
        assert urllib.request.urlopen(url + "/classic").geturl().endswith("/")   # the old address forwards

        def post(token):
            req = urllib.request.Request(url + "/api/start", data=b"{}", method="POST",
                                         headers={"X-EvoBench-Token": token, "Content-Type": "application/json"})
            return json.loads(urllib.request.urlopen(req).read())
        with pytest.raises(urllib.error.HTTPError) as err:
            post("wrong")
        assert err.value.code == 403
        assert post(live.TOKEN) == {"ok": True}
        assert json.loads(urllib.request.urlopen(url + "/api/version").read())["version"] == go.PAGE_VERSION
    finally:
        server.shutdown()


def test_old_results_move_even_when_a_folder_is_open_or_very_deep(tmp_path, monkeypatch):
    """3 Dec: an editor had the folder open, Windows refused the rename, and a copy broke on paths over 260 letters."""
    monkeypatch.setattr(go, "PROJECT_ROOT", tmp_path)
    deep = tmp_path / ".cache" / "build" / "calc-abc" / ("a" * 60) / ("b" * 60) / ("c" * 60)
    go.os.makedirs(go._long(deep))
    with open(go._long(deep / "x.txt"), "w", encoding="utf-8") as fh:
        fh.write("kept")
    real = go.os.rename

    def refused(src, dest):
        if go.os.path.isdir(src):
            raise PermissionError(5, "Access is denied")
        real(src, dest)
    monkeypatch.setattr(go.os, "rename", refused)
    assert len(go.move_old_results("calc")) == 1
    assert not (tmp_path / ".cache" / "build" / "calc-abc").exists()
    backup = next((tmp_path / ".cache" / "backup").glob("calc-*"))
    there = backup / "build" / "calc-abc" / ("a" * 60) / ("b" * 60) / ("c" * 60) / "x.txt"
    with open(go._long(there), encoding="utf-8") as fh:
        assert fh.read() == "kept"


def test_a_crash_is_told_in_the_story_and_a_dead_run_is_seen(tmp_path, monkeypatch):
    seen, main = _steps(monkeypatch, tmp_path, [], [0.0])
    monkeypatch.setattr(go, "move_old_results", lambda name: 1 / 0)
    assert go.go("calc", page=False, run_id="go-c", cli_main=main, fresh=True) == 1
    run = tmp_path / "runs" / "go-c"
    assert "the run stopped because of an error" in (run / "story.jsonl").read_text(encoding="utf-8")
    assert live.alive(run) is True and live.ended(run)        # this test process lives; the run told its end
    (run / "pid").write_text("999999", encoding="utf-8")
    assert live.alive(run) is False
    assert live.alive(tmp_path) is None                       # an older run without a process number


def test_page_files_carry_a_version_so_no_browser_runs_an_old_copy(monkeypatch):
    """5 Dec: every script link carries a fingerprint of the page files, so a browser never runs an old copy."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), live.Handler)
    url = f"http://127.0.0.1:{server.server_address[1]}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        page = urllib.request.urlopen(url + "/").read().decode("utf-8")
        assert f'src="/static/app.js?v={live.stamp()}"' in page and "__evoReady" in page    # start-up check included
        reply = urllib.request.urlopen(url + "/static/app.js")
        assert f'"/static/scene.js?v={live.stamp()}"' in reply.read().decode("utf-8")
        assert reply.headers["Cache-Control"] == "no-store"
        assert int(reply.headers["Content-Length"]) > 0
        three = urllib.request.urlopen(url + "/static/three/three.module.min.js").read(4000)
        assert b"?v=" not in three                                       # the copied library is served as it is
    finally:
        server.shutdown()


def test_every_script_block_on_the_page_is_closed():
    """5 Dec: half-removed test lines left open <script> blocks; the page then never started."""
    page = (live.STATIC / "arena.html").read_text(encoding="utf-8")
    assert page.count("<script") == page.count("</script>")
    assert page.rstrip().endswith("</html>") and page.count("<script") <= 3
