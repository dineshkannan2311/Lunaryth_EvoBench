"""Give M1 a folder; it finds out the rest by itself (plain code, no AI, nothing is run or changed there).

  detect(folder) -> Target: import name, version, commit, tests folder, what the tests need, how to install it.
  save(target)   -> config/target.<name>.yaml, which every later command uses (--target).

Anything it cannot find is a DetectError that says in one sentence what is missing.
"""

from __future__ import annotations

import ast
import configparser
import hashlib
import os
import re
import tomllib
from collections import Counter
from pathlib import Path

import yaml

from evobench.shared.config import PROJECT_ROOT
from evobench.shared.target import Target
from evobench.shared.textio import long_path, read_text, write_text

PYTEST = "pytest==8.4.1"
SKIP = {".git", ".hg", ".venv", "venv", "env", "node_modules", "__pycache__", "build", "dist", ".tox", ".nox",
        ".cache", ".eggs", "site-packages", ".mypy_cache", ".pytest_cache", ".ruff_cache"}
NOT_CODE = {"tests", "test", "docs", "doc", "examples", "example", "benchmark", "benchmarks"}
BUILD_FILES = {"setup", "conftest", "noxfile", "fabfile", "versioneer"}
# Tools around the tests (order, speed, reports): the tests do not need them, and random order hides real results.
TEST_TOOLS = {"pytest", "pytest_cov", "coverage", "pytest_randomly", "pytest_random_order", "pytest_xdist",
              "pytest_sugar", "pytest_benchmark"}
TEST_GROUPS = ("test", "tests", "testing")


class DetectError(RuntimeError):
    pass


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "_", name.strip().lower())


def files(root: Path) -> list[Path]:
    out = []
    for folder, dirs, names in os.walk(root):      # skipped folders are never entered (they can be huge)
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.endswith(".egg-info")
                         and not (Path(folder) / d / "pyvenv.cfg").exists())
        out += [Path(folder) / n for n in sorted(names)]
    return sorted(out)


def _meta(root: Path) -> dict:
    """Name, version, license, urls and test needs, from whichever packaging file the project has."""
    out: dict = {"name": "", "version": "", "license": "", "urls": {}, "extras": {}, "groups": {}, "testpaths": [],
                 "commands": []}
    if (root / "pyproject.toml").exists():
        data = tomllib.loads(read_text(root / "pyproject.toml"))
        proj, poetry = data.get("project", {}), data.get("tool", {}).get("poetry", {})
        out["name"] = proj.get("name") or poetry.get("name") or ""
        out["version"] = proj.get("version") or poetry.get("version") or ""
        lic = proj.get("license") or poetry.get("license") or ""
        out["license"] = lic if isinstance(lic, str) else lic.get("text", "")
        out["urls"] = proj.get("urls") or {"repository": poetry.get("repository", "")}
        out["extras"] = proj.get("optional-dependencies", {})
        out["commands"] = [str(v) for v in (proj.get("scripts") or poetry.get("scripts") or {}).values()]
        out["groups"] = data.get("dependency-groups", {})
        paths = data.get("tool", {}).get("pytest", {}).get("ini_options", {}).get("testpaths", [])
        out["testpaths"] = paths.split() if isinstance(paths, str) else paths
    if (root / "setup.cfg").exists():
        cfg = configparser.ConfigParser(interpolation=None, strict=False)
        cfg.read_string(read_text(root / "setup.cfg"))
        out["name"] = out["name"] or cfg.get("metadata", "name", fallback="")
        out["version"] = out["version"] or cfg.get("metadata", "version", fallback="")
        out["testpaths"] = out["testpaths"] or cfg.get("tool:pytest", "testpaths", fallback="").split()
        if cfg.has_section("options.extras_require"):
            out["extras"] = out["extras"] or {k: v.split("\n") for k, v in cfg.items("options.extras_require")}
    for name in ("pytest.ini", "tox.ini"):
        if not out["testpaths"] and (root / name).exists():
            cfg = configparser.ConfigParser(interpolation=None, strict=False)
            cfg.read_string(read_text(root / name))
            out["testpaths"] = cfg.get("pytest", "testpaths", fallback="").split()
    if (root / "PKG-INFO").exists():          # a project downloaded from PyPI
        info = dict(re.findall(r"^(Name|Version|License-Expression|License): (.+)$",
                               read_text(root / "PKG-INFO", lenient=True), re.M))
        out["name"] = out["name"] or info.get("Name", "")
        out["version"] = info.get("Version", "") or out["version"]
        out["license"] = out["license"] or info.get("License-Expression") or info.get("License", "")
    return out


def code_files(root: Path, test_dir: str = "") -> list[tuple[str, Path]]:
    """(import name, file) of every Python file that is the project's own code: all packages and all scripts, without
    tests, docs, examples and build files. When nothing else is left (a folder of examples), everything counts."""
    def own(p: Path) -> bool:
        parts = p.relative_to(root).parts
        first = parts[1] if parts[0] == "src" and len(parts) > 1 else parts[0]
        return not (len(parts) > 1 and first.lower() in NOT_CODE or any(x in ("tests", "test") for x in parts[:-1])
                    or test_dir and p.is_relative_to(root / test_dir) or p.stem in BUILD_FILES
                    or p.stem.startswith("test_") or p.stem.endswith("_test"))

    test_dir = "" if test_dir == "." else test_dir
    every = [p for p in files(root) if p.suffix == ".py"]
    out: dict[str, Path] = {}
    for p in [p for p in every if own(p)] or every:
        top = p.parent
        while (top / "__init__.py").exists() and top != root:      # climb to the folder that holds the package
            top = top.parent
        if top == p.parent:                                        # a script: named from the main folder
            top = root / "src" if p.is_relative_to(root / "src") else root
        parts = list(p.relative_to(top).with_suffix("").parts)
        if parts[-1] == "__init__" and len(parts) > 1:
            parts.pop()
        name = ".".join(parts)
        if name in out:                                            # two packages with the same name: use the full path
            name = ".".join(p.relative_to(root).with_suffix("").parts)
        out[name] = p
    return sorted(out.items())


def packages(root: Path, test_dir: str = "") -> dict[str, int]:
    """First import names of the project's own code, with their number of lines."""
    found: Counter[str] = Counter()
    for name, path in code_files(root, test_dir):
        found[name.split(".")[0]] += len(read_text(path, lenient=True).splitlines())
    return dict(found)


def _choose(root: Path, found: dict[str, int], project: str, commands: list[str]) -> str:
    """The main package: named like the project, or started by its command, or (else) the biggest real package."""
    want = _norm(project)
    for name in found:
        if want and _norm(name) in (want, want.removeprefix("python_"), want.removeprefix("py"),
                                    want.removesuffix("_python")):
            return name
    for command in commands:                       # "taskfactory.cli:main" -> taskfactory
        if (top := command.split(":")[0].split(".")[0]) in found:
            return top
    real = [n for n in found if any((b / n / "__init__.py").exists() for b in (root, root / "src"))]
    return max(real or found, key=lambda n: (found[n], n))


def _tests(root: Path, package: str, testpaths: list[str]) -> str:
    inside = [f"{b}{package}/{t}" for b in ("", "src/") for t in ("tests", "test")]
    for cand in [*testpaths, "tests", "test", "testing", *inside]:
        cand = cand.strip("/").replace("\\", "/")
        if cand and cand != "." and (root / cand).is_dir() and any((root / cand).rglob("*test*.py")):
            return cand
    beside = [p for p in files(root) if p.suffix == ".py" and (p.stem.startswith("test_") or p.stem.endswith("_test"))]
    return "." if beside else ""          # "." = the tests sit next to the code


def _imports(paths: list[Path]) -> set[str]:
    out: set[str] = set()
    for p in paths:
        try:
            tree = ast.parse(read_text(p, lenient=True))
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                out |= {_norm(a.name.split(".")[0]) for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                out.add(_norm(n.module.split(".")[0]))
    return out


def _needs(root: Path, meta: dict, code: list[Path]) -> list[str]:
    """Packages the project's own tests need (pytest itself is pinned by us): everything in its "test" lists, plus what
    it declares anywhere else (extras, tox, requirements files) and its code or tests really import. A name the project
    never declares is never installed."""
    sure: list[str] = []
    declared: list[str] = [x for v in meta["extras"].values() for x in v]

    def group(name: str, out: list[str], depth: int = 0) -> None:
        for item in meta["groups"].get(name, []):
            if isinstance(item, str):
                out.append(item)
            elif depth < 5:
                group(item.get("include-group", ""), out, depth + 1)

    for name in TEST_GROUPS:
        sure += meta["extras"].get(name, [])
        group(name, sure)
    for name in meta["groups"]:
        group(name, declared)
    for path in [*root.glob("*requirements*.txt"), *root.glob("requirements/*.in"), *root.glob("requirements/*.txt")]:
        declared += read_text(path, lenient=True).splitlines()
    if (root / "tox.ini").exists():
        cfg = configparser.ConfigParser(interpolation=None, strict=False)
        cfg.read_string(read_text(root / "tox.ini"))
        declared += [re.sub(r"^[\w{},-]+:\s+", "", d.strip())
                     for sec in cfg.sections() for d in cfg.get(sec, "deps", fallback="").splitlines()]
    used = _imports(code)
    out: dict[str, str] = {}
    for line in [*sure, *declared]:
        line = re.split(r"\s+#|\s+--hash", line.strip())[0].strip().rstrip("\\").strip()
        name = re.match(r"[A-Za-z0-9][\w.-]*", line)
        if not name or "://" in line or "{" in line:
            continue
        key = _norm(name.group())
        if key in TEST_TOOLS or key in out:
            continue
        if line in sure or key in used or key.startswith("pytest_"):
            out[key] = line
    return list(out.values())


def _commit(root: Path, all_files: list[Path]) -> str:
    """The git commit, when the folder is a clean git checkout; otherwise a fingerprint of its files (40 characters
    too), so the same files always get the same id and changed files get a new one."""
    if (root / ".git").exists():
        from evobench.m1_reverse_engineering.source import SourceError, _git
        try:
            if not _git(["status", "--porcelain"], cwd=root):
                return _git(["rev-parse", "HEAD"], cwd=root)
        except (SourceError, OSError):
            pass
    h = hashlib.sha1()
    for p in all_files:
        h.update(p.relative_to(root).as_posix().encode() + b"\0" + hashlib.sha1(long_path(p).read_bytes()).digest())
    return h.hexdigest()


def detect(folder: str | Path, package: str | None = None) -> Target:
    root = Path(str(folder).strip().strip('"')).expanduser().resolve()
    if not root.is_dir():
        raise DetectError(f"this folder does not exist: {root}")
    all_files = files(root)
    if not any(p.suffix == ".py" for p in all_files):
        kinds = Counter(p.suffix for p in all_files if p.suffix).most_common(3)
        raise DetectError(f"no Python code in {root} (it has mostly: {', '.join(k for k, _ in kinds) or 'nothing'}). "
                          "M1 reads only Python projects for now.")
    try:
        meta = _meta(root)
    except (tomllib.TOMLDecodeError, configparser.Error) as err:
        raise DetectError(f"a settings file of the project is broken, please fix it first: {err}") from err
    found = packages(root)
    if package and package not in found:
        raise DetectError(f"no package '{package}' here; found: {', '.join(found)}")
    name = package or _choose(root, found, meta["name"] or root.name, meta["commands"])
    test_dir = _tests(root, name, meta["testpaths"])
    # A folder of scripts with no project settings: the project is the folder, not its biggest script.
    script = not any((b / name / "__init__.py").exists() for b in (root, root / "src"))
    folder_name = _norm(root.name) if re.fullmatch(r"[A-Za-z_][\w.-]*", root.name) else ""
    own = folder_name if script and not meta["name"] and not package and folder_name not in ("", name) else ""
    code = [p for _, p in code_files(root, test_dir)]
    code += [p for p in all_files if p.suffix == ".py" and test_dir and p.is_relative_to(root / test_dir)]
    needs = _needs(root, meta, code)
    url = next((u.rstrip("/").removesuffix(".git") for u in map(str, meta["urls"].values())
                if re.fullmatch(r"https?://(github|gitlab)\.com/[\w.-]+/[\w.-]+/?", u.removesuffix(".git"))), "")
    quoted = "".join(f" '{n}'" for n in needs)
    # Only a packaged project (pyproject.toml / setup.py / setup.cfg) can be pip-installed. A plain folder of scripts
    # is used where it is: pytest finds it from the test files' folder, so only what its tests need is installed.
    installable = any((root / f).is_file() for f in ("pyproject.toml", "setup.py", "setup.cfg"))
    install = f"pip install --no-cache-dir {PYTEST}" + (
        f" && pip install --no-cache-dir -e /app{quoted}" if installable
        else f" && pip install --no-cache-dir{quoted}" if needs else "")
    return Target(
        name=own or name, package=name if own else "", repository_url=url,
        repository="/".join(url.split("/")[-2:]) if url else f"local/{own or name}",
        base_tag=meta["version"] or "unknown", base_commit=_commit(root, all_files),
        license=meta["license"] or "see the project's LICENSE file", test_dir=test_dir,
        install=install,
        test_requires=needs, all_code=True, local_path=root.as_posix())


def save(target: Target, folder: Path = PROJECT_ROOT / "config") -> Path:
    root = Path(target.local_path or "")
    if target.local_path and root.is_relative_to(PROJECT_ROOT):      # works on any computer
        target = target.model_copy(update={"local_path": root.relative_to(PROJECT_ROOT).as_posix()})
    path = folder / f"target.{target.name}.yaml"
    if path.exists() and yaml.safe_load(read_text(path)).get("local_path") != target.local_path:
        path = folder / f"target.{target.name}-{target.base_commit[:6]}.yaml"      # another project with this name
    head = (f"# Found by `evobench scan <folder>`. Check it, then use it with:\n"
            f"#   evobench --target config/{path.name} <command>\n")
    write_text(path, head + yaml.safe_dump(target.model_dump(), sort_keys=False, allow_unicode=True))
    return path
