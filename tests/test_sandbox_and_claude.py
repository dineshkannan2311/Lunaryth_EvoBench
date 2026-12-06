"""Docker is the default for every project (local folders too); the no-Docker mode is opt-in; Claude refusals use the
server-side fallback and the model that really answered is reported. No Docker, no AI, no network."""

import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from evobench.shared import sandbox
from evobench.shared.llm import claude
from evobench.shared.target import Target


def _target(**kw) -> Target:
    return Target(**{"name": "calc", "repository": "local/calc", "repository_url": "", "base_tag": "1",
                     "base_commit": "a" * 40, "license": "x", "language": "python", "python_image": "python:3.12",
                     "test_dir": ".", "feature_test_file": "test_task_feature.py", "install": "pip install -e /app",
                     "local_path": "C:/calc", **kw})


def test_docker_is_the_default_and_local_mode_is_opt_in(monkeypatch):
    monkeypatch.delenv("EVOBENCH_SANDBOX", raising=False)
    assert not sandbox.is_local(_target())                          # a local folder also runs in Docker
    monkeypatch.setenv("EVOBENCH_SANDBOX", "local")
    assert sandbox.is_local(_target())
    assert not sandbox.is_local(_target(local_path=""))              # an online project always uses Docker


def test_a_local_folder_goes_into_docker_as_a_bundle_of_its_snapshot(monkeypatch):
    monkeypatch.setattr(sandbox, "snapshot_ref", lambda t: "b" * 40)
    text = sandbox.dockerfile_text(_target())
    assert "COPY project.bundle /tmp/project.bundle" in text
    assert f'test "$(git -C /app rev-parse HEAD)" = "{"b" * 40}"' in text       # exactly the snapshot commit
    assert "remote add origin" not in text and "{" not in text.replace("${", "")
    online = sandbox.dockerfile_text(_target(local_path="", repository_url="https://github.com/x/y"))
    assert "fetch -q --depth 1 origin" in online and "bundle" not in online


def test_scripts_for_a_local_project_in_docker_use_the_snapshot_commit(monkeypatch, tmp_path):
    seen = {}

    def fake_run(cmd, timeout=1800, **kw):
        seen["script"] = (tmp_path / "run.sh").read_text(encoding="utf-8")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(sandbox, "_run", fake_run)
    monkeypatch.setitem(sandbox._DOCKER_LOCAL, "evobench/calc:x", ("a" * 40, "b" * 40))
    sandbox.run_script("evobench/calc:x", tmp_path, [f"git checkout --quiet {'a' * 40} -- ."])
    assert seen["script"] == f"git checkout --quiet {'b' * 40} -- .\n"


def test_docker_not_running_gives_a_clear_message(monkeypatch):
    monkeypatch.setattr(sandbox, "_docker_checked", [])
    monkeypatch.setattr(sandbox, "_run", lambda cmd, timeout=1800, **kw:
                        subprocess.CompletedProcess(cmd, 1, "", "cannot connect to the Docker daemon"))
    with pytest.raises(sandbox.SandboxError, match="Docker is not running"):
        sandbox.docker_ready()


@pytest.mark.skipif(sys.platform != "win32", reason="Git Bash exists only on Windows")
@pytest.mark.parametrize("git_dir", ["cmd", "bin", "mingw64/bin"])
def test_git_bash_is_found_wherever_git_sits(monkeypatch, tmp_path, git_dir):
    home = tmp_path / "Git"
    (home / Path(git_dir)).mkdir(parents=True)
    (home / Path(git_dir) / "git.exe").write_text("")
    (home / "bin").mkdir(exist_ok=True)
    (home / "bin" / "bash.exe").write_text("")
    monkeypatch.setattr(sandbox.os, "name", "nt")
    monkeypatch.setattr(sandbox.shutil, "which", lambda name: str(home / Path(git_dir) / "git.exe"))
    for var in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LOCALAPPDATA"):
        monkeypatch.delenv(var, raising=False)
    assert sandbox._git_bash() == str(home / "bin" / "bash.exe")


class _FakeAnthropic:
    def __init__(self, response):
        self.calls = []
        record = self.calls

        class _Api:
            def create(self, **kw):
                record.append(kw)
                return response

        self.messages = _Api()
        self.beta = SimpleNamespace(messages=_Api())


def _response(stop="end_turn", model="claude-sonnet-5-5", category=None):
    return SimpleNamespace(stop_reason=stop, model=model, content=[SimpleNamespace(type="text", text="hi")],
                           usage=SimpleNamespace(input_tokens=10, output_tokens=5),
                           stop_details=SimpleNamespace(category=category) if category else None)


def _client(model, response):
    c = claude.ClaudeClient.__new__(claude.ClaudeClient)
    c.model, c.temperature, c._client = model, 0.2, _FakeAnthropic(response)
    return c


def test_claude_asks_with_the_server_side_fallback_and_reports_who_answered():
    c = _client("claude-sonnet-5-5", _response(model="claude-sonnet-5"))
    result = c.complete("q")
    sent = c._client.calls[0]
    assert sent["fallbacks"] == "default" and sent["betas"] == [claude.FALLBACK_BETA]
    assert result.model == "claude-sonnet-5" and result.text == "hi"     # the fallback model is declared


def test_claude_models_without_fallback_are_asked_plainly():
    c = _client("claude-haiku-4-5", _response(model="claude-haiku-4-5"))
    c.complete("q")
    assert "fallbacks" not in c._client.calls[0]


def test_a_refusal_names_the_filter_category():
    c = _client("claude-sonnet-5-5", _response(stop="refusal", category="cyber"))
    with pytest.raises(claude.ClaudeDeclinedError, match="category: cyber"):
        c.complete("q")


def test_only_a_packaged_project_is_pip_installed(tmp_path):
    from evobench.m1_reverse_engineering import detect

    (tmp_path / "wish.py").write_text("def wish(n):\n    return 'hi ' + n\n", encoding="utf-8")
    (tmp_path / "test_wish.py").write_text("from wish import wish\n\ndef test_it():\n    assert wish('a')\n",
                                           encoding="utf-8")
    assert "-e /app" not in detect.detect(tmp_path).install             # a folder of scripts: used where it is
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "wish"\nversion = "1"\n', encoding="utf-8")
    assert "-e /app" in detect.detect(tmp_path).install                 # a packaged project: installed


def test_a_half_written_task_folder_is_not_counted_as_packed(tmp_path):
    from evobench import orchestrator

    packed = tmp_path / "tasks-x" / "t1"
    (packed / "environment").mkdir(parents=True)          # packing stopped midway: no seal yet
    assert orchestrator.next_step(tmp_path / "build" / "t1", packed) != "packed"
    (packed / "MANIFEST.sha256").write_text("x", encoding="utf-8")
    assert orchestrator.next_step(tmp_path / "build" / "t1", packed) == "packed"


def test_the_bundle_is_written_to_a_relative_folder_too(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("evobench.m1_reverse_engineering.source.git_snapshot", lambda t: (tmp_path, "b" * 40))

    def fake_run(cmd, timeout=1800, **kw):
        seen["dest"] = cmd[3]
        Path(cmd[3]).write_text("bundle", encoding="utf-8")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(sandbox, "_run", fake_run)
    (tmp_path / "out").mkdir()
    sandbox.write_bundle(_target(), Path("out"))
    assert Path(seen["dest"]).is_absolute()
