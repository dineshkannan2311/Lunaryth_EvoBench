"""Human review of hidden tests the AI could not get right (like spec_review.py for task texts).

Used only after the automatic repair rounds are used up. Every change is listed in the tester's result.json
("review"), the AI version is kept (result.before-review.json), and the review is only saved when the plain-code
test rules (roles.check_tests) accept the new file. Then run `evobench evaluate <slug>`: the reviewed tests must
fail on the unchanged project and pass with BOTH independent answer keys.

Facts checked against click 8.6.0.dev source (3 Dec 2026):
- inside a command, click catches Abort, prints "Aborted!" and exits with code 1 (core.Command.main), so a
  CliRunner result has exit_code 1 and SystemExit, not Abort;
- CliRunner.invoke has no mix_stderr argument since click 8.2; result.stdout and result.stderr are always separate;
- CliRunner echoes the typed input of a visible prompt to stdout, so stdout is not empty even with err=True.

Usage: python scripts/test_review.py selection-menu-for-terminal
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evobench.m3_forward_engineering import roles, workspace  # noqa: E402
from evobench.m3_forward_engineering.station import instruction_for  # noqa: E402
from evobench.shared.target import load_target  # noqa: E402
from evobench.shared.textio import read_text, write_text  # noqa: E402

FIXES: dict[str, dict[str, tuple[str, str]]] = {
    "selection-menu-for-terminal": {
        "test_selection_ctrl_c_raises_abort": ('''def test_selection_ctrl_c_raises_abort():
    """R9: Input that ends after an invalid answer aborts the command like click.prompt does."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick')

    result = CliRunner().invoke(cli, input='x\\n')
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert 'Aborted!' in result.output
''', "expected the Abort exception itself; click turns Abort into 'Aborted!' + exit code 1 inside a command. "
     "Ctrl+C cannot be sent through CliRunner, so this checks end of input after an invalid answer"),
        "test_selection_eof_raises_abort": ('''def test_selection_eof_raises_abort():
    """R9: End of input aborts the command like click.prompt does."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick')

    result = CliRunner().invoke(cli, input='')
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert 'Aborted!' in result.output
''', "expected the Abort exception itself; click turns Abort into 'Aborted!' + exit code 1 inside a command"),
        "test_selection_err_default_false": ('''def test_selection_err_default_false():
    """R8: Without err=True the list, the prompt and the error lines go to stdout."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick')

    result = CliRunner().invoke(cli, input='x\\n1\\n')
    assert result.exit_code == 0
    assert '1. a\\n2. b\\n' in result.stdout
    assert 'Pick' in result.stdout
    assert 'Error: Please enter a number between 1 and 2.' in result.stdout
    assert result.stderr == ''
''', "used CliRunner.invoke(mix_stderr=False), which click removed in 8.2 (stdout/stderr are always separate)"),
        "test_selection_err_true_writes_to_stderr": ('''def test_selection_err_true_writes_to_stderr():
    """R8: With err=True, the list, the prompt and the error lines go to stderr."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick', err=True)

    result = CliRunner().invoke(cli, input='x\\n1\\n')
    assert result.exit_code == 0
    assert '1. a\\n2. b\\n' in result.stderr
    assert 'Pick' in result.stderr
    assert 'Error: Please enter a number between 1 and 2.' in result.stderr
    assert '1. a' not in result.stdout
    assert 'Error:' not in result.stdout
''', "used mix_stderr=False (removed in click 8.2) and required an empty stdout, but CliRunner echoes typed "
     "input to stdout; now checks only what R8 says goes to stderr"),
    },
}


def _replace(src: str, name: str, new: str) -> str:
    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            start, end = node.lineno - 1, node.end_lineno
            return "".join(lines[:start]) + new + "".join(lines[end:])
    raise KeyError(f"test {name} not found")


def main(slug: str) -> int:
    target = load_target(ROOT / "config" / "target.click-main.yaml")
    folder = workspace.role_dir(target, slug, "tester")
    res = roles.TesterResult.model_validate_json(read_text(folder / "result.json"))
    src = res.test_file
    for name, (code, _) in FIXES[slug].items():
        src = _replace(src, name, code)
    instruction = instruction_for(target, slug)
    n = len(roles.requirements_of(instruction))
    problems, coverage, tags = roles.check_tests(src, res.probes, res.ambiguities, n, target,
                                                 exempt=roles.unchanged_requirements(instruction))
    if problems:
        print("NOT saved, the test rules reject it:\n  " + "\n  ".join(problems))
        return 1
    backup = folder / "result.before-review.json"
    if not backup.exists():
        write_text(backup, read_text(folder / "result.json"))
    updated = res.model_copy(update={"test_file": src, "coverage": coverage, "probe_tags": tags})
    data = json.loads(updated.model_dump_json())
    data["review"] = [{"test": k, "why": why, "by": "human review (Claude Code), 3 Dec 2026"}
                      for k, (_, why) in FIXES[slug].items()]
    write_text(folder / "result.json", json.dumps(data, indent=1))
    print(f"saved: {len(FIXES[slug])} tests reviewed; AI version kept in {backup.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
