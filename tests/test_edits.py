"""Edits find their place: exact, loose, by symbol name; a miss shows the nearest real lines (3 Dec audit)."""

from evobench.m3_forward_engineering import edits as ed
from evobench.m3_forward_engineering import station

SRC = '''class Option:
    def __init__(self, name):
        self.name = name

    @property
    def human(self):
        return self.name.upper()


def helper(x):
    return x + 1
'''


def _repo(tmp_path, text=SRC):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "m.py").write_text(text, encoding="utf-8")
    return tmp_path


def _apply(tmp_path, *edits):
    problems = station.apply_edits(tmp_path, station.EditsAnswer(approach="a", edits=list(edits)))
    return problems, (tmp_path / "src" / "m.py").read_text(encoding="utf-8")


def test_loose_match_ignores_line_end_spaces_and_a_shifted_block(tmp_path):
    _repo(tmp_path)
    problems, text = _apply(tmp_path, station.Edit(path="src/m.py", search="def __init__(self, name):   \n"
                                                   "    self.name = name", replace="def __init__(self, name):\n"
                                                   "    self.name = name.strip()"))
    assert problems == []
    assert "        self.name = name.strip()" in text      # re-indented to the class body


def test_symbol_edit_replaces_the_whole_definition_with_decorators(tmp_path):
    _repo(tmp_path)
    new = "@property\ndef human(self):\n    return self.name.title()\n"
    problems, text = _apply(tmp_path, station.Edit(path="src/m.py", symbol="Option.human", replace=new))
    assert problems == []
    assert "    @property\n    def human(self):\n        return self.name.title()" in text
    assert text.count("@property") == 1 and "def helper(x):" in text
    assert "is defined 0 times" in ed.replace_symbol(SRC, "Option.nope", "x")[1]


def test_a_miss_shows_the_nearest_lines_not_the_whole_file(tmp_path):
    _repo(tmp_path)
    problems, _ = _apply(tmp_path, station.Edit(path="src/m.py", search="def helper(x):\n    return x + 2",
                                                replace="y"))
    assert len(problems) == 1 and "appears 0 times" in problems[0]
    assert "   10| def helper(x):" in problems[0] and "class Option" not in problems[0]


def test_an_edit_on_lines_an_earlier_edit_changed_is_named_an_overlap(tmp_path):
    _repo(tmp_path)
    problems, _ = _apply(tmp_path,
                         station.Edit(path="src/m.py", search="def helper(x):", replace="def helper(x, y=0):"),
                         station.Edit(path="src/m.py", search="def helper(x):\n    return x + 1", replace="z"))
    assert len(problems) == 1 and "earlier edit already changed these lines" in problems[0]


def test_symbol_edit_adds_a_new_method_to_an_existing_class(tmp_path):
    _repo(tmp_path)
    new = "def check(self):\n    return bool(self.name)\n"
    problems, text = _apply(tmp_path, station.Edit(path="src/m.py", symbol="Option.check", replace=new))
    assert problems == []
    assert "        return self.name.upper()\n\n    def check(self):\n        return bool(self.name)" in text
    assert text.index("def check") < text.index("def helper")
    # a name that the new code does not define is still refused
    assert ed.replace_symbol(SRC, "Option.other", new)[1]
