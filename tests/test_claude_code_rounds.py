"""Claude Code (workspace) mode fixes from the 5 Dec birthday run: helper commands, the copy check gate, re-tries."""
import sys
from pathlib import Path

import pytest

from evobench.m2_opportunity import opportunity
from evobench.m3_forward_engineering import station, workspace
from evobench.shared.llm.errors import HandoffPending
from evobench.shared.target import PROJECT_ROOT, load_target, target_file
from evobench.shared.textio import read_text, write_text


def test_helper_command_uses_the_running_python_and_full_script_path():
    cmd = station.script_cmd("check_build.py")
    assert str(Path(sys.executable)) in cmd
    assert str(PROJECT_ROOT / "scripts" / "check_build.py") in cmd
    assert ".venv\\Scripts" not in cmd or str(Path(sys.executable)).find(".venv") >= 0


def test_target_remembers_its_settings_file():
    path = PROJECT_ROOT / "config" / "target.yaml"
    t = load_target(path)
    assert target_file(t) == str(path.resolve())


def _role_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "role"
    (folder / "out").mkdir(parents=True)
    write_text(folder / "BRIEF.md", "# brief\n")
    info = workspace.RoleInfo(role="repair_tests", slug="t", project="p", base_commit="a" * 40,
                              inputs={"BRIEF.md": workspace.sha256("# brief\n")})
    write_text(folder / "role.json", info.model_dump_json())
    return folder


def test_refused_answer_goes_back_to_the_same_helper_twice_then_stops(tmp_path):
    folder = _role_folder(tmp_path)
    for n in (1, 2):
        write_text(folder / "out" / "changes.json", "{bad")
        assert workspace.send_back(folder, "changes.json", [f"problem {n}"])
        assert not (folder / "out" / "changes.json").exists()          # the job is open again
        assert (folder / "refused" / f"changes.json.try{n}").exists()  # the refused answer is kept
        assert f"problem {n}" in read_text(folder / "BRIEF.md")
        assert workspace.load_info(folder).inputs["BRIEF.md"] == workspace.sha256(read_text(folder / "BRIEF.md"))
    write_text(folder / "out" / "changes.json", "{bad")
    assert not workspace.send_back(folder, "changes.json", ["problem 3"])  # third answer: no more tries
    assert (folder / "out" / "changes.json").exists()


def test_copy_check_waiting_is_not_skipped(tmp_path, monkeypatch):
    from evobench.m2_opportunity import idea_verify

    def waiting(*a, **k):
        raise HandoffPending(tmp_path / "q.prompt.md")
    monkeypatch.setattr(idea_verify, "run", waiting)
    (tmp_path / "specs").mkdir()

    class Idea:
        title = "A brand new idea"

    class Scored:
        idea = Idea()
    with pytest.raises(HandoffPending):
        opportunity._drop_known(None, tmp_path, "", ["I1"], {"I1": Scored()}, None, None, None, lambda m: None)


def test_a_saved_settings_file_can_be_run_instead_of_a_folder():
    from evobench import go
    want = (PROJECT_ROOT / "config" / "target.click-8.5.1.yaml").resolve()
    assert go.settings_path("config/target.click-8.5.1.yaml") == want
    assert go.settings_path("sample-projects/birthday") is None      # a folder: found by plain code as before
    assert go.settings_path(".env") is None                           # only target settings files under config/


def test_page_lists_released_github_projects_once_per_commit():
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
    import live
    got = live.from_github()
    click = [x for x in got if x["name"].startswith("click ")]
    assert len(click) == 1 and "8.5.1" in click[0]["name"]           # 8.6.0.dev (unreleased) is not offered
