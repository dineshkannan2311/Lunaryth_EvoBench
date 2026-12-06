# ruff: noqa: E501  (the embedded HTML/CSS/JS page has long lines on purpose)
"""EvoBench progress viewer: a small read-only web page on this computer only.

    python scripts/ui.py            then open http://127.0.0.1:8765

Shows, per project version (name-commit): which module has finished, every output file (click to read),
and the AI calls saved in the replay cache. It only READS files under .cache/, tasks/ and jobs/;
it never changes anything and never serves .env. Uses only the Python standard library.
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
READABLE = [CACHE / "understand", CACHE / "opportunity", CACHE / "build", ROOT / "tasks", ROOT / "jobs"]
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765

M1_FILES = ["project-map.json", "architecture.json", "reader-summary.json", "requirements.json"]


def _files(folder: Path, limit: int = 400) -> list[dict]:
    if not folder.exists():
        return []
    out = []
    for p in sorted(folder.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and ".git" not in p.parts:
            out.append({"path": p.relative_to(ROOT).as_posix(), "size": p.stat().st_size,
                        "mtime": time.strftime("%H:%M:%S", time.localtime(p.stat().st_mtime))})
            if len(out) >= limit:
                break
    return out


_proc_cache: dict = {"t": 0.0, "v": []}


def running_commands() -> list[str]:
    """evobench commands running right now (checked at most every 5 s)."""
    if time.time() - _proc_cache["t"] < 5:
        return _proc_cache["v"]
    found: list[str] = []
    try:
        if sys.platform == "win32":
            ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
                  "ForEach-Object { $_.CommandLine }")
            out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                                 timeout=10).stdout
        else:
            out = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True, timeout=10).stdout
        for line in out.splitlines():
            if "evobench" in line and "ui.py" not in line:
                words = line.split()
                cmds = [w for w in words if w in {"check", "scan", "understand", "upstream", "opportunity", "build",
                                                  "evaluate", "mutate", "repair", "judge", "pack-example"}]
                found.append(" ".join(cmds) or line[-80:])
    except Exception:  # the page still works without process info
        pass
    _proc_cache.update(t=time.time(), v=found)
    return found


def ai_calls() -> dict:
    db = CACHE / "llm.sqlite"
    if not db.exists():
        return {"count": 0, "rows": []}
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = []
    for provider, model, result, created in con.execute(
            "select provider, model, result, created_at from calls order by rowid"):
        try:
            r = json.loads(result)
        except ValueError:
            r = {}
        rows.append({"provider": provider, "model": model, "created": created,
                     "in": r.get("input_tokens", 0), "out": r.get("output_tokens", 0),
                     "chars": len(r.get("text", ""))})
    con.close()
    return {"count": len(rows), "in": sum(x["in"] for x in rows), "out": sum(x["out"] for x in rows),
            "rows": rows[-40:]}


def projects() -> list[str]:
    names = set()
    for sub in ("understand", "opportunity", "build"):
        d = CACHE / sub
        if d.exists():
            names |= {p.name for p in d.iterdir() if p.is_dir()}
    return sorted(names)


def status(project: str) -> dict:
    running = running_commands()
    und = CACHE / "understand" / project
    specs = CACHE / "opportunity" / project / "specs"
    build = CACHE / "build" / project
    slugs = sorted(p.name for p in build.iterdir() if p.is_dir()) if build.exists() else []
    spec_slugs = sorted(p.name for p in specs.iterdir() if (p / "instruction.md").exists()) if specs.exists() else []

    def state(done: bool, started: bool, cmd: str) -> str:
        if any(cmd in r for r in running):
            return "running"
        return "done" if done else ("partial" if started else "not started")

    have = [f for f in M1_FILES if (und / f).exists()]
    built = [s for s in slugs if (build / s / "tester").exists()]
    evaluated = [s for s in slugs if (build / s / "evaluation.json").exists()]
    mutated = [s for s in slugs if (build / s / "mutation.json").exists()]
    repaired = [s for s in slugs if (build / s / "repair-history.json").exists()]
    packed = sorted(p.name for p in (ROOT / "tasks").iterdir() if (p / "task.toml").exists()) \
        if (ROOT / "tasks").exists() else []
    modules = [
        {"id": "M1", "name": "Reverse Engineering", "folder": f".cache/understand/{project}",
         "state": state(len(have) == len(M1_FILES), bool(have), "understand"),
         "detail": f"{len(have)}/{len(M1_FILES)} key outputs: " + ", ".join(have)},
        {"id": "M2", "name": "Opportunity", "folder": f".cache/opportunity/{project}",
         "state": state(bool(spec_slugs), specs.parent.exists(), "opportunity"),
         "detail": f"{len(spec_slugs)} task questions written"},
        {"id": "M3", "name": "Forward Engineering", "folder": f".cache/build/{project}",
         "state": state(bool(built) and len(built) == len(spec_slugs), bool(built), "build"),
         "detail": f"{len(built)} tasks built"},
        {"id": "M4", "name": "Verification", "folder": f".cache/build/{project}",
         "state": state(bool(mutated) and len(mutated) == len(built), bool(evaluated), "mutate"),
         "detail": f"{len(evaluated)} evaluated, {len(mutated)} mutation-tested"},
        {"id": "M5", "name": "Self-healing", "folder": f".cache/build/{project}",
         "state": state(False, bool(repaired), "repair"), "detail": f"{len(repaired)} tasks repaired"},
        {"id": "M6", "name": "Package & Judge", "folder": "tasks",
         "state": state(bool(packed), bool(packed), "judge"),
         "detail": f"{len(packed)} task packages in tasks/ (all versions): " + ", ".join(packed)},
    ]
    return {"project": project, "running": running, "modules": modules, "ai": ai_calls()}


def safe_path(rel: str) -> Path | None:
    p = (ROOT / rel).resolve()
    if p.name.startswith(".env"):
        return None
    return p if any(p == r or r in p.parents for r in (x.resolve() for x in READABLE)) and p.is_file() else None


PAGE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>EvoBench progress</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#1d2330;--mute:#6b7280;--line:#e3e6eb;--ok:#1a7f4b;--run:#b26a00;--part:#2459c4}
@media (prefers-color-scheme:dark){:root{--bg:#14171c;--card:#1d2128;--ink:#e6e8eb;--mute:#9aa3ad;--line:#2d333c;--ok:#4cc38a;--run:#f0b34a;--part:#7aa7ff}}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,Segoe UI,sans-serif;background:var(--bg);color:var(--ink)}
header{display:flex;gap:16px;align-items:center;padding:12px 20px;border-bottom:1px solid var(--line);background:var(--card)}
h1{font-size:16px;margin:0}select{font:inherit;padding:4px 6px}.mute{color:var(--mute)}
main{display:grid;grid-template-columns:330px 1fr;gap:16px;padding:16px 20px;height:calc(100vh - 54px)}
.col{overflow:auto;min-height:0}.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px;margin-bottom:12px}
.mod{display:flex;justify-content:space-between;align-items:center;padding:8px;border-radius:6px;cursor:pointer}
.mod:hover,.mod.sel{background:var(--bg)}.chip{font-size:12px;padding:1px 8px;border-radius:10px;border:1px solid currentColor}
.done{color:var(--ok)}.running{color:var(--run)}.partial{color:var(--part)}.not{color:var(--mute)}
.files div{padding:3px 6px;cursor:pointer;border-radius:4px;display:flex;justify-content:space-between;gap:8px}
.files div:hover{background:var(--bg)}pre{white-space:pre-wrap;word-break:break-word;margin:0;font:12px/1.5 ui-monospace,Consolas,monospace}
table{border-collapse:collapse;width:100%;font-size:13px}td,th{border-bottom:1px solid var(--line);padding:4px 6px;text-align:left;vertical-align:top}
th{position:sticky;top:0;background:var(--card)}.num{font-variant-numeric:tabular-nums;text-align:right}
</style></head><body>
<header><h1>EvoBench progress</h1><label class="mute">Project version <select id="proj"></select></label>
<span id="run" class="mute"></span><span id="ai" class="mute" style="margin-left:auto"></span></header>
<main><div class="col"><div class="card" id="mods"></div><div class="card"><b>AI calls (last 40)</b><div id="calls"></div></div></div>
<div class="col"><div class="card"><b id="ftitle">Files</b><div class="files" id="files"></div></div>
<div class="card"><b id="vtitle">Click a file to read it</b><div id="view"></div></div></div></main>
<script>
let proj=null, sel="M1", lastFiles="";
const $=id=>document.getElementById(id), esc=s=>String(s).replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));
async function j(u){const r=await fetch(u);return r.json()}
async function projects(){const p=await j("/api/projects");$("proj").innerHTML=p.map(x=>`<option>${esc(x)}</option>`).join("");
  proj=p.includes(proj)?proj:p[p.length-1];$("proj").value=proj;}
$("proj").onchange=e=>{proj=e.target.value;lastFiles="";tick()};
async function tick(){ if(!proj){await projects(); if(!proj){$("mods").textContent="No outputs yet. Run an evobench command first.";return}}
  const s=await j("/api/status?project="+encodeURIComponent(proj));
  $("run").textContent=s.running.length?"Running now: "+s.running.join(", "):"Nothing running";
  $("ai").textContent=`AI calls: ${s.ai.count} · tokens in ${s.ai.in||0} · out ${s.ai.out||0}`;
  $("mods").innerHTML=s.modules.map(m=>`<div class="mod ${m.id==sel?"sel":""}" data-id="${m.id}"><div><b>${m.id}</b> ${m.name}<div class="mute" style="font-size:12px">${esc(m.detail)}</div></div><span class="chip ${m.state.split(" ")[0]}">${m.state}</span></div>`).join("");
  document.querySelectorAll(".mod").forEach(d=>d.onclick=()=>{sel=d.dataset.id;lastFiles="";tick()});
  $("calls").innerHTML="<table><tr><th>#</th><th>model</th><th>time</th><th class=num>out tokens</th></tr>"+
    s.ai.rows.map((r,i)=>`<tr><td>${s.ai.count-s.ai.rows.length+i+1}</td><td>${esc(r.model)}</td><td>${esc(r.created.slice(11))}</td><td class=num>${r.out}</td></tr>`).join("")+"</table>";
  const m=s.modules.find(x=>x.id==sel); $("ftitle").textContent=`Files of ${m.id} ${m.name} (${m.folder})`;
  const f=await j("/api/files?folder="+encodeURIComponent(m.folder)); const key=JSON.stringify(f);
  if(key!==lastFiles){lastFiles=key;$("files").innerHTML=f.length?f.map(x=>`<div data-p="${esc(x.path)}"><span>${esc(x.path.split("/").slice(-3).join("/"))}</span><span class=mute>${(x.size/1024).toFixed(1)} KB · ${x.mtime}</span></div>`).join(""):"<span class=mute>No files yet.</span>";
    document.querySelectorAll(".files div").forEach(d=>d.onclick=()=>show(d.dataset.p));}
}
function table(rows){const keys=[...new Set(rows.slice(0,50).flatMap(r=>Object.keys(r).filter(k=>typeof r[k]!=="object"||r[k]===null)))];
  return `<div class=mute>${rows.length} rows</div><table><tr>${keys.map(k=>`<th>${esc(k)}</th>`).join("")}</tr>`+
   rows.slice(0,2000).map(r=>"<tr>"+keys.map(k=>`<td>${esc(r[k]??"")}</td>`).join("")+"</tr>").join("")+"</table>";}
async function show(p){$("vtitle").textContent=p;const r=await fetch("/api/file?path="+encodeURIComponent(p));const t=await r.text();
  if(p.endsWith(".json")){try{const d=JSON.parse(t);let html="";
      for(const [k,v] of Object.entries(Array.isArray(d)?{rows:d}:d)){
        if(Array.isArray(v)&&v.length&&typeof v[0]==="object")html+=`<h4>${esc(k)}</h4>`+table(v);
        else if(typeof v!=="object"||v===null)html+=`<div><b>${esc(k)}:</b> ${esc(v)}</div>`;}
      $("view").innerHTML=html+`<details><summary>Raw JSON</summary><pre>${esc(JSON.stringify(d,null,1).slice(0,400000))}</pre></details>`;return}catch(e){}}
  $("view").innerHTML=`<pre>${esc(t.slice(0,400000))}</pre>`;}
tick();setInterval(tick,4000);
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data) -> None:
        self._send(200, json.dumps(data).encode(), "application/json")

    def do_GET(self) -> None:  # noqa: N802 (http.server naming)
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/":
            return self._send(200, PAGE.encode(), "text/html; charset=utf-8")
        if url.path == "/api/projects":
            return self._json(projects())
        if url.path == "/api/status":
            return self._json(status(q.get("project", "")))
        if url.path == "/api/files":
            folder = (ROOT / q.get("folder", "")).resolve()
            ok = any(folder == r.resolve() or r.resolve() in folder.parents for r in READABLE)
            return self._json(_files(folder) if ok else [])
        if url.path == "/api/file":
            p = safe_path(q.get("path", ""))
            if not p:
                return self._send(404, b"not allowed", "text/plain")
            return self._send(200, p.read_bytes(), "text/plain; charset=utf-8")
        self._send(404, b"not found", "text/plain")

    def log_message(self, *args) -> None:  # keep the terminal quiet
        pass


if __name__ == "__main__":
    print(f"EvoBench progress viewer: http://127.0.0.1:{PORT}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
