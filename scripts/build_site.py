# ruff: noqa: E501  (a few long CSS and JavaScript lines inside the page template, on purpose)
"""Builds docs/: the live page as a static site for GitHub Pages (no server needed).

    python scripts/build_site.py [runs/<go-run>/story.jsonl]

docs/index.html opens on a short scorecard (every number computed here from evidence/ and tasks/, none typed by hand)
with a button that replays a real run of the factory in the 3D page; the 13 tasks, their proof sheets and files sit
beside it. Everything the page normally asks the local server (scripts/live.py) for is written to docs/data/ once, and
a small switch in index.html reads those files instead. Paths of the computer that built it are removed.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import live  # noqa: E402
from evobench.shared import plain  # noqa: E402

OUT = ROOT / "docs"
STORY_ID = "runs/replay/story.jsonl"
REPO = "https://github.com/dineshkannan2311/Lunaryth_EvoBench/blob/HEAD/"
_PRIVATE = [re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\"'\s]+", re.I), re.compile(r"/c/Users/[^/\"'\s]+", re.I)]


def scrub(text: str) -> str:
    root = str(ROOT)
    for form in {root, root.replace("\\", "/"), root.replace("\\", "\\\\")}:
        text = text.replace(form, "<project>")
    for rx in _PRIVATE:
        text = rx.sub("<home>", text)
    return text


def write(rel: str, data) -> None:
    path = OUT / "data" / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(scrub(json.dumps(data, ensure_ascii=False)), encoding="utf-8")


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def frac(s: str | None) -> tuple[int, int]:
    m = re.match(r"(\d+)/(\d+)", s or "")
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def scorecard(tasks: list[dict]) -> str:
    """The first screen: a few facts and one row per task, all computed from evidence/ and tasks/."""
    harbor = {t["task"]: t for t in (_json(ROOT / "evidence/harbor/results.json") or {}).get("tasks", [])}
    ok = sum(1 for t in tasks if (harbor.get(t["name"], {}).get("nop") or {}).get("reward") == 0.0
             and (harbor.get(t["name"], {}).get("oracle") or {}).get("reward") == 1.0)
    caught = planted = cheats = cheats_all = agree = compared = 0
    solved: dict[str, list[int]] = {}
    rows = []
    for t in tasks:
        work = ROOT / "evidence/work" / t["name"]
        m = _json(work / "mutation.json") or {}
        a, b = frac(m.get("requirement_mutants_killed"))
        c, d = frac(m.get("cheats_failed"))
        caught, planted, cheats, cheats_all = caught + a, planted + b, cheats + c, cheats_all + d
        ev = _json(work / "evaluation.json") or {}
        agree, compared = agree + (ev.get("probes_agree") or 0), compared + (ev.get("probes_compared") or 0)
        fair = _json(ROOT / "evidence/fairness" / t["name"] / "report.json") or {}
        for s in fair.get("students", []):
            solved.setdefault(s["model"], [0, 0])
            solved[s["model"]][0] += s.get("reward") == 1.0
            solved[s["model"]][1] += 1
        meta = tomllib.loads((ROOT / "tasks" / t["name"] / "task.toml").read_text(encoding="utf-8"))["metadata"]
        rows.append(f"<tr><td>{html.escape(t['title'])}</td><td>{html.escape(t['kind'])}</td>"
                    f"<td class='d {meta['difficulty']}'>{meta['difficulty']}</td><td>{a}/{b}</td>"
                    f"<td>{html.escape(fair.get('solve_rate', '-'))}</td></tr>")
    levels = {k: sum(1 for t in tasks if t["difficulty"] == k) for k in ("easy", "medium", "hard")}
    near = [float(x) for x in re.findall(r"^\| [\w-]+ \| [\w-]+ \| ([\d.]+) \|",
                                         (ROOT / "evidence/README.md").read_text(encoding="utf-8"), re.M)]
    who = " · ".join(f"{m.replace('claude-', 'Claude ').replace('-5-5', ' 5.5').title().replace('Claude', 'Claude')}"
                     f" {s}/{n}" for m, (s, n) in solved.items())
    facts = [
        (f"{ok} / {len(tasks)}", "tasks score 0.0 untouched and 1.0 with their answer (Harbor 0.25.0)"),
        (f"{caught} / {planted}", "planted mistakes caught by the tests"),
        (f"{cheats} / {cheats_all}", "cheating attempts that fail"),
        (f"{agree} / {compared}", "inputs where two answers written blind agree"),
        (f"{levels['easy']} · {levels['medium']} · {levels['hard']}", "easy · medium · hard, measured from each task"),
        (f"{max(near):.2f}" if near else "-", "closest pair of tasks by meaning (0 = unrelated, 1 = same); none near"),
    ]
    cards = "".join(f"<div class='f'><b>{v}</b><span>{html.escape(k)}</span></div>" for v, k in facts)
    return f"""
<div id="score"><div class="sc">
  <div class="sh"><div><h1>EvoBench</h1><p>A factory that turns a real project into validated coding tasks.
  {len(tasks)} tasks for pallets/click 8.5.1.</p></div>
  <button class="btn go" id="watch">&#9654; Watch the factory build a task</button></div>
  <div class="facts">{cards}</div>
  <table><tr><th>Task</th><th>Kind</th><th>Difficulty</th><th>Mistakes caught</th><th>Solved by strong models</th></tr>
  {''.join(rows)}</table>
  <p class="foot">Strong models solving from the text alone: {html.escape(who)}. Every number above is computed from
  the repository's evidence files. <a href="{REPO}evidence/README.md">Proof for every task</a> ·
  <a href="{REPO}TECHNICAL.md">How it works</a> · the replay is a real run of 6 Dec 2026, played faster.</p>
</div></div>"""


STYLE = """<style>
#score{position:fixed;inset:0;z-index:60;background:rgba(5,8,22,.94);overflow:auto;display:flex;justify-content:center}
#score .sc{max-width:1060px;width:100%;padding:34px 28px 40px}
#score .sh{display:flex;justify-content:space-between;align-items:flex-end;gap:20px;margin-bottom:22px}
#score h1{margin:0;font-size:30px;letter-spacing:.3px}#score .sh p{margin:6px 0 0;color:var(--dim)}
#score .facts{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:22px}
#score .f{background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
#score .f b{display:block;font-size:24px;margin-bottom:4px}#score .f span{color:var(--dim);font-size:12.5px}
#score table{width:100%;border-collapse:collapse;font-size:13px}
#score th,#score td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line)}#score th{color:var(--dim);font-weight:600}
#score td.d.easy{color:#8fd19e}#score td.d.medium{color:#ffd27a}#score td.d.hard{color:#ff8fa3}
#score .foot{color:var(--dim);font-size:12.5px;margin-top:16px}#score a{color:var(--cyan)}
#score .btn.go{padding:11px 20px;font-size:15px}
#newrun,#pick{display:none!important}
</style>"""

SHIM = """<script>
// Static copy for GitHub Pages: the page reads exported files instead of asking a local server.
window.EVB_STATIC = true;
(function () {
  const real = window.fetch.bind(window);
  const json = (o) => Promise.resolve(new Response(JSON.stringify(o), { headers: { "Content-Type": "application/json" } }));
  window.fetch = function (u, o) {
    const url = new URL(typeof u === "string" ? u : u.url, location.href), i = url.pathname.indexOf("/api/");
    if (i < 0) return real(u, o);
    const api = url.pathname.slice(i + 5), q = url.searchParams;
    if (api === "events") return +q.get("from") > 0 ? json({ events: [], next: +q.get("from") }) : real("data/events.json");
    if (api === "task") return real("data/task/" + q.get("name") + "/" + q.get("part") + ".json");
    if (["names", "stories", "info", "tasks", "choices"].includes(api)) return real("data/" + api + ".json");
    return json({});
  };
  const params = new URLSearchParams(location.search);
  window.addEventListener("DOMContentLoaded", () => {
    const score = document.getElementById("score");
    if (params.get("run")) score.remove();
    else document.getElementById("watch").onclick = () => { location.search = "?run=__STORY__"; };
  });
})();
</script>"""


def main() -> int:
    story = sys.argv[1] if len(sys.argv) > 1 else "runs/go-20261206-165149/story.jsonl"
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "static").mkdir(parents=True)
    shutil.copytree(ROOT / "scripts/static/three", OUT / "static/three")
    app = (ROOT / "scripts/static/app.js").read_text(encoding="utf-8").replace('"/static/scene.js"', '"./scene.js"')
    scene = (ROOT / "scripts/static/scene.js").read_text(encoding="utf-8").replace(
        '"/static/three/three.module.min.js"', '"./three/three.module.min.js"')
    (OUT / "static/app.js").write_text(app, encoding="utf-8")
    (OUT / "static/scene.js").write_text(scene, encoding="utf-8")

    # the run: every event, as the live server would give it
    events, start = [], 0
    while True:
        got = live.events(story, start)
        events += got["events"]
        if got["next"] == start:
            break
        start = got["next"]
    write("events.json", {"events": events, "next": start, "size": start, "now": 0})
    write("stories.json", [{"id": STORY_ID, "size": start, "mtime": 0, "when": "6 Dec 2026, real run (replay)"}])
    write("info.json", {**live.info(story), "alive": False})
    write("names.json", {"who": plain.WHO, "stage": plain.STAGE})
    write("choices.json", {"models": [], "projects": [], "busy": "this is a replay", "claude_code": False})
    tasks = live.tasks()
    write("tasks.json", tasks)
    for t in tasks:
        for part in live.PARTS:
            write(f"task/{t['name']}/{part}.json", {"text": live.task_part(t["name"], part)})

    page = (ROOT / "scripts/static/arena.html").read_text(encoding="utf-8")
    page = page.replace('src="/static/app.js"', 'src="static/app.js"').replace("__TOKEN__", "static")
    page = page.replace("</head>", STYLE + SHIM.replace("__STORY__", STORY_ID) + "</head>", 1)
    page = page.replace("<body>", "<body>" + scorecard(tasks), 1) if "<body>" in page else re.sub(
        r"(<body[^>]*>)", lambda m: m.group(1) + scorecard(tasks), page, count=1)
    (OUT / "index.html").write_text(scrub(page), encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"docs/ written: {len(events)} events of {story}, {len(tasks)} tasks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
