"""Runs the target project's tests inside Docker, at the exact base commit.

Used by the setup check (baseline) and by the factory to measure what a patch does,
before anything is handed to Harbor.

EVERY project runs in Docker by default, also a project that is only a folder on this computer (`local_path`, no
online address): its one-commit git snapshot (source.git_snapshot) goes into the image as a git bundle
(Dockerfile.local.tmpl), so the image, the packed task and the judges' rebuild all hold exactly that commit.

LOCAL MODE (opt-in, EVOBENCH_SANDBOX=local; for a Windows computer without Docker): for a target with `local_path`,
build_image() builds nothing and returns "local:<name>", and run_script() runs the same bash lines in Git Bash: /app
is a fresh copy of the local git snapshot (source.git_snapshot), found through PYTHONPATH (no install, so runs are
parallel-safe), with the private venv .cache/venv-coverage (pytest pinned as in the task image); /work is the given
folder. Same scripts, same outputs.
Differences from Docker: Windows instead of Linux (some tests skip), and no network block.
The final Harbor check (nop 0.0 / oracle 1.0) still needs Linux + Docker once.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from evobench.shared.target import Target
from evobench.shared.textio import read_text, write_text

TEMPLATES = Path(__file__).resolve().parent.parent / "m6_package_and_judge" / "templates"


class SandboxError(RuntimeError):
    pass


_SECRET = re.compile(r"KEY|TOKEN|SECRET|PASSW|CREDENTIAL|ENDPOINT", re.IGNORECASE)


def clean_env() -> dict[str, str]:
    """The environment without keys and passwords, for running code that an AI wrote."""
    return {k: v for k, v in os.environ.items() if not _SECRET.search(k)}


def run_python(target: Target, args: str, files: dict[str, str], *, setup: tuple[str, ...] = (), timeout: int = 20,
               ) -> subprocess.CompletedProcess:
    """Runs `python <args>` in an offline container holding the unchanged project (/app). files: name -> text, put in
    /work; setup: shell lines before it. Exit code 124 = it did not finish in time."""
    image = build_image(target)
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        for name, text in files.items():
            write_text(work / name, text)
        run_script(image, work, ["cd /app", *setup, "export PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8",
                                 f"timeout {timeout} python {args} > /work/out.txt 2> /work/err.txt < /dev/null",
                                 "echo $? > /work/code.txt"], timeout=timeout + 120)
        out, err = (read_text(work / n, lenient=True) for n in ("out.txt", "err.txt"))
        return subprocess.CompletedProcess(args, int(read_text(work / "code.txt").strip()), out, err)


def _run(cmd: list[str], timeout: int = 1800, **kw) -> subprocess.CompletedProcess:
    # UTF-8 with replacement: Docker prints characters the Windows default (cp1252) cannot decode.
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, **kw)


# Some machines (for example a company network or our cloud sandbox) reach the internet
# only through a proxy with its own certificate. Set EVOBENCH_BUILD_CA to that certificate
# file and the image is built through the proxy. The shipped task Dockerfile never changes.
_PROXY_SHIM = """
COPY build-ca.crt /tmp/build-ca.crt
ARG http_proxy
ARG https_proxy
ARG no_proxy
ARG SSL_CERT_FILE=/tmp/build-ca.crt
ARG GIT_SSL_CAINFO=/tmp/build-ca.crt
ARG PIP_CERT=/tmp/build-ca.crt
ARG REQUESTS_CA_BUNDLE=/tmp/build-ca.crt
"""


def _proxy_settings() -> tuple[Path | None, list[str]]:
    ca = os.environ.get("EVOBENCH_BUILD_CA")
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if not (ca and proxy and Path(ca).exists()):
        return None, []
    args = ["--network", "host"]
    for name in ("http_proxy", "https_proxy"):
        args += ["--build-arg", f"{name}={proxy}"]
    args += ["--build-arg", "no_proxy=" + os.environ.get("NO_PROXY", os.environ.get("no_proxy", ""))]
    return Path(ca), args


def dockerfile_text(target: Target) -> str:
    """The Dockerfile of the project. A local folder has no online address: its snapshot comes in as a git bundle,
    and the file names the snapshot's commit, so a changed folder gives a new image."""
    if target.local_path:
        return read_text(TEMPLATES / "Dockerfile.local.tmpl").format(
            **(target.model_dump() | {"base_commit": snapshot_ref(target), "bundle": BUNDLE}))
    return read_text(TEMPLATES / "Dockerfile.tmpl").format(**target.model_dump())


def env_id(target: Target) -> str:
    """Names one test environment: the commit plus a fingerprint of the Dockerfile.

    Any change to the Dockerfile (for example adding a system package) gives a new id, so a new
    image is built and saved results (baseline, coverage) are measured again instead of reused.
    """
    fingerprint = hashlib.sha256(dockerfile_text(target).encode("utf-8")).hexdigest()[:8]
    return f"{target.base_commit[:12]}-{fingerprint}"


def image_tag(target: Target) -> str:
    return f"evobench/{target.name}:{env_id(target)}"


LOCAL_PREFIX = "local:"
_LOCAL_TARGETS: dict[str, Target] = {}


def is_local(target: Target) -> bool:
    """The no-Docker Windows mode: only when asked for (EVOBENCH_SANDBOX=local) and only for a local folder."""
    return bool(target.local_path) and os.environ.get("EVOBENCH_SANDBOX", "docker").strip().lower() == "local"


BUNDLE = "project.bundle"            # a local project inside the image / the packed task (git bundle, one commit)
_DOCKER_LOCAL: dict[str, tuple[str, str]] = {}   # image tag -> (base_commit in the settings, snapshot commit)


def snapshot_ref(target: Target) -> str:
    """The commit the image's /app holds: the pinned commit, or for a local folder the commit of its snapshot."""
    if not target.local_path:
        return target.base_commit
    from evobench.m1_reverse_engineering.source import git_snapshot

    return git_snapshot(target)[1]


def write_bundle(target: Target, folder: Path) -> Path:
    """Writes the local project's snapshot as ONE file (a git bundle holding exactly one commit) into `folder`."""
    from evobench.m1_reverse_engineering.source import git_snapshot

    snapshot, _ = git_snapshot(target)
    dest = (Path(folder) / BUNDLE).resolve()
    res = _run(["git", "bundle", "create", str(dest), "--all"], cwd=str(snapshot), timeout=600)
    if res.returncode != 0 or not dest.exists():
        raise SandboxError(f"git bundle failed:\n{res.stderr[-2000:]}")
    return dest


_docker_checked: list[bool] = []


def docker_ready() -> None:
    """Stops with a clear message when Docker is not installed or not running (checked once per program)."""
    if _docker_checked:
        return
    try:
        res = _run(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=60)
    except (OSError, subprocess.SubprocessError) as err:
        raise SandboxError(f"Docker is not installed or cannot be started ({err}). Install Docker (Docker Desktop on "
                           "Windows and Mac), start it, and run the same command again.") from err
    if res.returncode != 0:
        raise SandboxError("Docker is not running. Start Docker (Docker Desktop on Windows and Mac), wait until it "
                           "says the engine is running, and run the same command again.\n" + res.stderr[-500:])
    _docker_checked.append(True)


def build_image(target: Target, *, force: bool = False) -> str:
    """Builds (once) the Docker image holding the project at the base commit (local mode: builds nothing)."""
    if is_local(target):
        tag = LOCAL_PREFIX + target.name
        _LOCAL_TARGETS[tag] = target
        return tag
    tag = image_tag(target)
    if not target.local_path:
        return build_from_text(tag, dockerfile_text(target), force=force)
    _DOCKER_LOCAL[tag] = (target.base_commit, snapshot_ref(target))
    with tempfile.TemporaryDirectory() as d:
        return build_from_text(tag, dockerfile_text(target), force=force, files=(write_bundle(target, Path(d)),))


def build_from_text(tag: str, text: str, *, force: bool = False, files: tuple[Path, ...] = ()) -> str:
    """Builds (once) an image with this tag from Dockerfile text (through the proxy, if one is set). files: extra files
    the Dockerfile copies in (they go next to it)."""
    docker_ready()
    if not force and _run(["docker", "image", "inspect", tag]).returncode == 0:
        return tag
    with tempfile.TemporaryDirectory() as d:
        for f in files:
            shutil.copy(f, Path(d) / Path(f).name)
        ca, extra = _proxy_settings()
        if ca:
            shutil.copy(ca, Path(d) / "build-ca.crt")
            lines = text.splitlines(keepends=True)
            at = next(i for i, ln in enumerate(lines) if ln.startswith("FROM ")) + 1
            text = "".join(lines[:at]) + _PROXY_SHIM + "".join(lines[at:])
        write_text(Path(d) / "Dockerfile", text)
        res = _run(["docker", "build", *extra, "-t", tag, d], timeout=1800)
        if res.returncode != 0:
            raise SandboxError(f"docker build failed:\n{res.stderr[-3000:]}")
    return tag


def run_script(image: str, work: Path, script: list[str], *, timeout: int = 1800) -> None:
    """Runs bash lines in a fresh, offline container of `image`, with `work` mounted at /work."""
    if image.startswith(LOCAL_PREFIX):
        _run_local_script(_LOCAL_TARGETS[image], work, script, timeout=timeout)
        return
    text = "\n".join(script)
    if image in _DOCKER_LOCAL:                    # a local project: its image holds the snapshot commit
        base, ref = _DOCKER_LOCAL[image]
        text = text.replace(base, ref)
    write_text(work / "run.sh", text + "\n")
    res = _run(["docker", "run", "--rm", "--network", "none", "-v", f"{work}:/work", image,
                "bash", "/work/run.sh"], timeout=timeout)
    if res.returncode != 0:
        raise SandboxError(f"container failed:\n{res.stderr[-3000:]}")


@dataclass
class TestRun:
    outcomes: dict[str, str]      # test id -> passed / failed / skipped
    patch_applied: bool
    log: str
    reasons: dict[str, str] = field(default_factory=dict)  # failed test -> pytest's full failure text

    def passed(self) -> set[str]:
        return {t for t, o in self.outcomes.items() if o == "passed"}


def run_tests(target: Target, *, patch: str | None = None, feature_test: str | None = None,
              restore_tests: bool = True, select: str | None = None, timeout: int = 1800) -> TestRun:
    """Applies `patch` (optional), adds `feature_test` (optional), runs pytest, returns outcomes.

    select: pytest path inside the repo to run (default: the whole test folder).
    """
    image = build_image(target)
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        shutil.copy(TEMPLATES / "outcomes_plugin.py", work / "outcomes_plugin.py")
        script = ["set -u", "cd /app", "APPLIED=1"]
        if patch:
            write_text(work / "change.patch", patch if patch.endswith("\n") else patch + "\n")
            script.append("git apply --whitespace=nowarn /work/change.patch > /work/apply.log 2>&1 || APPLIED=0")
        if restore_tests:
            script += [f"git checkout --quiet {target.base_commit} -- {target.test_pathspec}",
                       f"git clean -fdq -- {target.test_pathspec}"]
        if feature_test is not None:
            write_text(work / target.feature_test_file, feature_test)
            script.append(f"cp /work/{target.feature_test_file} {target.feature_path}")
        script += [
            "echo $APPLIED > /work/applied",
            # COLUMNS: pytest cuts its "FAILED ... - reason" lines to the screen width (80 without a screen).
            "COLUMNS=400 EVOBENCH_OUTCOMES=/work/outcomes.json EVOBENCH_REASONS=/work/reasons.json "
            "PYTHONPATH=/work PYTHONDONTWRITEBYTECODE=1 "
            f"python -m pytest -q -p no:cacheprovider -p outcomes_plugin {select or target.test_dir} "
            "> /work/pytest.log 2>&1 || true",
        ]
        run_script(image, work, script, timeout=timeout)
        outcomes_file = work / "outcomes.json"
        outcomes = json.loads(read_text(outcomes_file)) if outcomes_file.exists() else {}
        applied = read_text(work / "applied").strip() == "1"
        log = read_text(work / "pytest.log", lenient=True)[-20000:] if (work / "pytest.log").exists() else ""
        if (work / "apply.log").exists() and not applied:
            log = read_text(work / "apply.log", lenient=True) + "\n" + log
        reasons_file = work / "reasons.json"
        reasons = json.loads(read_text(reasons_file, lenient=True)) if reasons_file.exists() else {}
        return TestRun(outcomes, applied, log, reasons)


# ---------------------------------------------------------------- local mode (no Docker)

def _git_bash() -> str:
    """Git for Windows' bash (not C:/Windows/System32/bash.exe, which is WSL)."""
    if os.name != "nt":
        return shutil.which("bash") or "bash"
    homes: list[Path] = []
    git = shutil.which("git")
    if git:                                   # git.exe sits in cmd\, bin\ or mingw64\bin\ of the Git folder
        homes += list(Path(git).resolve().parents)[:4]
    for var in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if os.environ.get(var):
            homes += [Path(os.environ[var]) / "Git", Path(os.environ[var]) / "Programs" / "Git"]
    for home in homes:
        for cand in (home / "bin" / "bash.exe", home / "usr" / "bin" / "bash.exe"):
            if cand.is_file():
                return str(cand)
    raise SandboxError("local mode (EVOBENCH_SANDBOX=local) needs Git for Windows (its bash.exe), and it was not "
                       "found. Install Git for Windows, or leave EVOBENCH_SANDBOX unset to use Docker.")


def _rmtree(path: Path) -> None:
    def _writable(func, p, *_):
        Path(p).chmod(0o700)
        func(p)

    shutil.rmtree(path, onexc=_writable)


# "/app" or "/work" as a path of its own (not inside another path such as C:/x/app).
_MOUNT = re.compile(r"(?<![\w.~-])/(app|work)(?=[/\s\"';)]|$)")


def _run_local_script(target: Target, work: Path, script: list[str], *, timeout: int) -> None:
    from evobench.m1_reverse_engineering.coverage_map import _local_python
    from evobench.m1_reverse_engineering.source import git_snapshot
    from evobench.shared.config import CACHE_DIR

    snapshot, ref = git_snapshot(target)
    py = _local_python(Path(CACHE_DIR), target)
    root = Path(tempfile.mkdtemp(prefix="evb-"))   # in the user's temp folder: a path without spaces
    try:
        app = root / "app"
        shutil.copytree(snapshot, app, symlinks=True)
        # PARALLEL-SAFE: no `pip install` into the shared venv. Python finds this run's own copy through
        # PYTHONPATH (it comes before site-packages), so several runs can work at the same time.
        src = (app / "src").as_posix() if (app / "src").is_dir() else app.as_posix()
        mounts = {"app": app.as_posix(), "work": Path(work).as_posix()}
        text = "\n".join(script).replace(target.base_commit, ref)
        text = _MOUNT.sub(lambda m: mounts[m.group(1)], text)
        # A script line that sets its own PYTHONPATH keeps it and gets the project copy added (Windows: ";").
        text = re.sub(r"PYTHONPATH=(\S+)", lambda m: f'PYTHONPATH="{m.group(1)}{os.pathsep}{src}"', text)
        write_text(work / "run.sh", text + "\n")
        env = {**clean_env(), "PATH": str(py.parent) + os.pathsep + os.environ.get("PATH", ""),
               "VIRTUAL_ENV": str(py.parent.parent), "PYTHONIOENCODING": "utf-8", "PYTHONPATH": src}
        env.pop("PYTHONHOME", None)
        res = _run([_git_bash(), (Path(work) / "run.sh").as_posix()], timeout=timeout, cwd=str(work), env=env,
                   stdin=subprocess.DEVNULL)
        if res.returncode != 0:
            raise SandboxError(f"local run failed:\n{res.stderr[-3000:]}")
    finally:
        _rmtree(root)
