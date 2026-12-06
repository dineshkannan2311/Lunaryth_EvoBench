// The three-part page: a summary of the run and the tasks (left), the factory at work in Claude Code style (middle),
// and the arena (right). Everything shown comes from the factory's story file (runs/<id>/story.jsonl), the finished
// tasks (tasks/) and their proof (evidence/). The guided tour is the one exception, and it says so on screen.
import { Arena, ZONES, CAST, FLOW, castFor } from "/static/scene.js";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const NAMES = await fetch("/api/names").then((r) => r.json()).catch(() => ({ who: {}, stage: {} }));
const who = (a) => NAMES.who[String(a || "").split(":")[0]] || String(a || "").replace(/_/g, " ");
const taskName = (t) => { const s = String(t).replace(/-/g, " "); return s[0]?.toUpperCase() + s.slice(1); };
const hex = (n) => "#" + n.toString(16).padStart(6, "0");
const STAGE_ZONE = { map: 0, M1: 0, M2: 1, M3: 2, M4: 3, M5: 4, M6: 5 };
const STEPS = [["M3", "Write"], ["M4", "Check"], ["M5", "Fix"], ["M6", "Save"]];
const castColor = (agent, stage) => { const id = castFor(agent, stage); return id ? hex(CAST[id].cap) : "#9fb3ff"; };

// ---------------------------------------------------------------- the arena
// If the browser cannot start 3D (WebGL off, blocked by a privacy shield, or too many 3D tabs open), the rest of the
// page still works and the right side says why, instead of the whole page stopping.
let arena;
try { arena = new Arena($("arena"), { onZone: showZone }); }
catch (err) {
  console.error("3D view could not start:", err);
  $("arena").insertAdjacentHTML("beforeend", `<div class="nogl"><b>The 3D view could not start in this browser.</b>
    <span>${esc(err?.message || err)}</span><span>Try: close other tabs of this page, turn on hardware acceleration,
    or (in Brave) lower Shields for 127.0.0.1. The left and middle parts work without it.</span></div>`);
  arena = new Proxy({}, { get: (o, k) => (k === "auto" ? false : () => {}) });   // a stand-in that does nothing
}
arena.onAuto = (on) => $("auto").classList.toggle("on", on);
$("auto").onclick = () => { const on = !arena.auto; arena.setAuto(on); $("auto").classList.toggle("on", on); };
$("over").onclick = () => { arena.overview(); $("zinfo").classList.add("hide"); };
$("legend").innerHTML = Object.entries(CAST).map(([id, c]) => `<span class="lg" id="lg-${id}"><i style="background:${hex(c.cap)}"></i>${esc(c.name)}</span>`).join("") +
  `<span class="lg-break"></span>` + [[FLOW.send, "work sent by the orchestrator"], [FLOW.back, "result back to it"], [FLOW.redo, "sent back to fix"]]
    .map(([c, t]) => `<span class="lg comet"><i style="background:${hex(c)};box-shadow:0 0 6px ${hex(c)}"></i>${t}</span>`).join("");

let legendPick = "";
document.querySelectorAll("#legend .lg").forEach((b, k) => {
  const id = b.id ? b.id.replace(/^lg-/, "") : ["send", "back", "redo"][k - Object.keys(CAST).length];
  b.dataset.pick = id; b.title = b.id ? "Click: show this helper (click again: all)" : "Click: show only these messages (click again: all)";
  b.onclick = () => {
    legendPick = legendPick === id ? "" : id;
    document.querySelectorAll("#legend .lg").forEach((x) => { x.classList.toggle("sel", x.dataset.pick === legendPick); x.classList.toggle("dim", !!legendPick && x.dataset.pick !== legendPick); });
    if (!legendPick) { arena.spotlight?.(null); arena.onlyComets?.(null); arena.overview(); $("zinfo").classList.add("hide"); return; }
    if (CAST[legendPick]) { arena.onlyComets?.(null); arena.spotlight?.(legendPick); arena.setAuto(false); arena.focus(CAST[legendPick].zone, true); showZone(CAST[legendPick].zone); }
    else { arena.spotlight?.(null); arena.onlyComets?.(FLOW[legendPick]); }
  };
});

const recent = {};             // zone -> last few lines told there
function showZone(i) {
  const box = $("zinfo");
  if (i < 0) return box.classList.add("hide");
  const z = ZONES[i], rec = (recent[i] || []).slice(-3).reverse();
  box.innerHTML = `<span class="x" id="zx">✕</span><h4 style="color:${hex(z.color)}">${esc(z.name)}</h4><p>${esc(z.tells)}</p>` +
    `<div class="rec"><b>Just now here:</b><br>${rec.length ? rec.map((r) => "· " + esc(r)).join("<br>") : "nothing yet in this run"}</div>`;
  box.classList.remove("hide"); $("zx").onclick = () => { box.classList.add("hide"); arena.overview(); };
}

// ---------------------------------------------------------------- state of the shown run
let E = [], calls = {}, cost = 0, nCalls = 0, T = {}, filterTask = "", stats = {}, beats = [];
const retries = new Map();   // agent|task -> the one folded line of a refused-then-retried answer
let roundFrom = 0;          // index in E where the current round starts (Claude Code mode: one go run per round)
function resetRun() {
  E = []; calls = {}; cost = 0; nCalls = 0; T = {}; beats = []; roundFrom = 0; retries.clear();
  $("caption").innerHTML = "<small>EvoBench</small>Waiting for the first step …"; $("caption").style.opacity = 1;
  stats = { tests: 0, tryouts: 0, caught: 0, planted: 0, problems: 0, ideas: 0, dropped: 0, lookups: 0, refused: 0, planned: 0 };
  $("feed").innerHTML = ""; arena.reset(); thinkers.clear();
  for (const k in recent) delete recent[k]; renderLeft(); renderStatus();
}
const easy = () => $("easy").checked;
// file names mean nothing to most viewers: "src/click/types.py:880-960" is shown as "the types code"
const plainFiles = (s) => String(s ?? "").replace(/(?:[\w.-]+\/)*([\w.-]+)\.(?:py|ts|tsx|js|cpp|h|hpp|cc)(?::\d+(?:-\d+)?)?/g, (all, base) => {
  if (base === "test_task_feature") return "the secret tests";
  if (base === "__init__") return "the list of public names";
  const words = base.replace(/^_+|_+$/g, "").replace(/[_.-]+/g, " ");
  return /^test /.test(words) ? `the ${words.slice(5)} tests` : `the ${words} code`;
});
const said = (e) => plainFiles((easy() ? e.say || e.text : e.text) || "");

function add(e, { quiet = false } = {}) {
  E.push(e); beats.push(e.ts || 0);
  if (e.kind === "ai") {
    const id = e.ref || e.text;
    if (/^AI call started/.test(e.text)) calls[id] = { e, at: performance.now() };
    if (/^AI call (done|failed)/.test(e.text)) { delete calls[id]; nCalls++; const m = /about \$([\d.]+)/.exec(e.text); if (m) cost += +m[1]; }
  }
  // numbers for the summary, read from the story's own sentences
  let m;
  if ((m = /(\d+) hidden tests?,? (?:\d+ probe inputs|;|$)/.exec(e.text)) && e.kind === "found" && /tester/.test(e.agent || e.text)) stats.tests += +m[1];
  if ((m = /(\d+) probe inputs/.exec(e.text))) stats.tryouts += +m[1];
  if ((m = /mistakes caught (\d+)\/(\d+)/.exec(e.text))) { stats.caught += +m[1]; stats.planted += +m[2]; }
  if (/plain code refused answer \d+ of/.test(e.text)) stats.refused++;
  if ((m = /^tasks in this run: (\d+)/.exec(e.text)) || (m = /^run \S+: (\d+) task\(s\)/.exec(e.text))) stats.planned = +m[1];
  if ((m = /(\d+) ideas; (\d+) repeat/.exec(e.text))) { stats.ideas += +m[1]; stats.dropped += +m[2]; }
  if (e.kind === "problem") stats.problems++;
  if (e.kind === "tool") stats.lookups++;
  // the tasks of this run
  if (e.task) {
    const t = (T[e.task] ||= { s: {}, last: null, end: "", agent: "", stage: "" }), st = e.stage || "";
    if (STAGE_ZONE[st] >= 2) {
      for (const [k] of STEPS) if (k < st) t.s[k] = "done";
      if (t.s[st] !== "bad") t.s[st] = e.kind === "problem" ? "bad" : "now";
      for (const [k] of STEPS) if (k > st && t.s[k] === "now") t.s[k] = "";
      t.stage = st;
    }
    if (e.agent) t.agent = e.agent;
    if (e.kind !== "ai") t.last = e;
    if (/task finished: packed|written and sealed/.test(e.text)) { t.end = "packed"; for (const [k] of STEPS) t.s[k] = "done"; }
    if (/already packed in an earlier run/.test(e.text)) t.reused = true;      // finished before this run
    if (/task finished: discarded|verdict: rejected/.test(e.text)) t.end = "discarded";
  }
  const zi = STAGE_ZONE[e.stage];
  if (zi !== undefined && e.kind !== "ai") (recent[zi] ||= []).push((e.agent ? who(e.agent) + ": " : "") + said(e).slice(0, 140));
  if (!quiet) arena.handle(e);
  if (!quiet && ["step", "decide", "found", "done", "problem"].includes(e.kind)) caption(e);
  feedLine(e, quiet);
}

// ---------------------------------------------------------------- middle: the factory at work, Claude Code style
const VERBS = ["Thinking", "Reading", "Churning", "Weighing", "Sketching", "Untangling", "Checking", "Composing", "Pondering", "Testing"];
const SPIN = "·✢✳✶✻✽✻✶✳✢";
const thinkers = new Map();      // AI call ref -> its live "thinking" block in the feed
const TOOLS = { show: "Read", find: "Search", outline: "Outline", who_uses: "Graph", run_code: "Run", run_test: "Test" };
let typing = null;

function el(html, cls = "") { const d = document.createElement("div"); d.className = cls; d.innerHTML = html; return d; }
function place(d, e) {
  d.dataset.task = e.task || ""; if (filterTask && e.task !== filterTask) d.classList.add("hide");
  const wrap = $("feedwrap"), stick = wrap.scrollTop + wrap.clientHeight > wrap.scrollHeight - 80;
  $("feed").appendChild(d); if (stick) wrap.scrollTop = wrap.scrollHeight;
}
function typeIn(span, text, quiet) {
  if (typing) { typing.span.textContent = typing.text; cancelAnimationFrame(typing.raf); typing = null; }
  if (quiet || text.length < 4) { span.textContent = text; return; }
  const start = performance.now(), ms = Math.min(900, 18 * text.length);
  const step = () => { const k = Math.min(1, (performance.now() - start) / ms); span.textContent = text.slice(0, Math.ceil(text.length * k)) + (k < 1 ? "▋" : "");
    if (k < 1) typing.raf = requestAnimationFrame(step); else typing = null; };
  typing = { span, text, raf: requestAnimationFrame(step) };
}
function subLines(text, cls = "") {
  const lines = String(text).split("\n"), short = lines.slice(0, 4).join("\n"), rest = lines.length - 4;
  const s = el(`<span class="el">⎿</span><span class="sb ${cls}">${esc(short)}${rest > 0 ? `\n<span class="el">… +${rest} lines (click to open)</span>` : ""}</span>`, "sub" + (rest > 0 ? " more" : ""));
  if (rest > 0) s.onclick = () => { s.innerHTML = `<span class="el">⎿</span><span class="sb ${cls}">${esc(text)}</span>`; s.classList.remove("more"); s.onclick = null; };
  return s;
}

function retryLine(e, tag) {
  // The plain-code checker refuses an AI answer that breaks a rule and asks again with the problems listed. That is
  // the checker doing its job, not an error: the refusals and the final result are shown as ONE line.
  const text = e.text || "", key = (a) => `${a}|${e.task || ""}`;
  let m = /^(.+?): plain code refused answer (\d+) of (\d+)/.exec(text);
  if (m) {
    let r = retries.get(key(m[1]));
    if (!r) {
      const d = el(`<span class="b">⟳</span><span class="tx">${tag} <span class="rs"></span><div class="why"></div></span>`, "ln retry");
      d.querySelector(".tx").onclick = () => d.classList.toggle("open");
      r = { d, n: 0 }; retries.set(key(m[1]), r); place(d, e);
    }
    r.n = +m[2];
    r.d.querySelector(".rs").textContent = `the checker sent answer ${m[2]} back (${m[3]} tries at most) · asking again with the problems listed · click for details`;
    r.d.querySelector(".why").textContent += `Answer ${m[2]} refused:\n${plainFiles(e.more || "").trim()}\n`;
    return true;
  }
  if ((m = /^(.+?): asking again, with these problems listed/.exec(text)) && retries.has(key(m[1]))) return true;
  if ((m = /^(.+?): answer (\d+) passes every check, accepted/.exec(text)) && retries.has(key(m[1]))) {
    const r = retries.get(key(m[1])); retries.delete(key(m[1]));
    r.d.classList.add("ok"); r.d.querySelector(".b").textContent = "✔";
    r.d.querySelector(".rs").textContent = `accepted on try ${m[2]} · the checker sent back ${r.n} answer${r.n > 1 ? "s" : ""} first · click for details`;
    return true;
  }
  if ((m = /^(.+?): no answer passed in (\d+) tries/.exec(text)) && retries.has(key(m[1]))) {
    const r = retries.get(key(m[1])); retries.delete(key(m[1]));
    r.d.classList.add("bad"); r.d.querySelector(".b").textContent = "✗";
    r.d.querySelector(".rs").textContent = `no answer passed the checker in ${m[2]} tries; this step stops here · click for details`;
    return true;
  }
  return false;
}

function feedLine(e, quiet) {
  const color = castColor(e.agent, e.stage), name = e.agent ? who(e.agent) : "";
  const tag = name ? `<span class="who" style="color:${color}">${esc(name)}</span>` : "";
  const text = said(e);
  // an AI call: a live "thinking" block that turns into "Thought for 8s" when the answer arrives
  if (e.kind === "ai") {
    const id = e.ref || e.text, aname = name || who((/(?:started|done|failed):\s+(\w+)/.exec(e.text) || [])[1]);
    if (/^AI call started/.test(e.text)) {
      const d = el(`<span class="spin">✻</span><span class="shimmer">${esc(aname)} · <span class="verb">Thinking</span>…</span><span class="n secs"></span>`, "think-live");
      d.style.setProperty("--c", castColor(e.agent || (/started:\s+(\w+)/.exec(e.text) || [])[1], e.stage));
      thinkers.set(id, { d, at: performance.now(), verb: (Math.random() * VERBS.length) | 0 }); place(d, e); return;
    }
    const th = thinkers.get(id); thinkers.delete(id);
    const secs = (/in (\d+) s/.exec(e.text) || [])[1], usd = (/about \$([\d.]+)/.exec(e.text) || [])[1];
    const done = `<span class="b ai">✻</span><span class="tx dim">${esc(aname)} thought for ${secs ?? "?"}s${usd ? ` · about $${usd}` : ""}${/failed/.test(e.text) ? " · no answer" : ""}</span>`;
    if (th) { th.d.className = "ln ai"; th.d.innerHTML = done; } else if (!quiet) place(el(done, "ln ai"), e);
    return;
  }
  if (e.kind === "step") {
    const z = ZONES[STAGE_ZONE[e.stage]];
    const d = el(`<div class="rule"><span class="pill" style="--c:${z ? hex(z.color) : "#8da0d8"}">${esc(z ? z.name.replace(/^\d · /, "") : "Run")}</span>${e.task ? `<span class="tk">${esc(taskName(e.task))}</span>` : ""}</div><div class="ln step"><span class="b step">⏺</span><span class="tx"><span class="tt"></span></span></div>`);
    place(d, e); typeIn(d.querySelector(".tt"), text, quiet); return;
  }
  if (e.kind === "tool") {        // a look-up into the real project, shown like a coding agent's tool call
    const [verb, ...rest] = e.text.split(" "), full = plainFiles(rest.join(" ").replace(/\s+/g, " ")), arg = full.slice(0, 70);
    const d = el(`<span class="b tool">⏺</span><span class="tx">${tag} <span class="tool-name">${esc(TOOLS[verb] || verb)}</span>(<span class="arg">${esc(arg)}${full.length > 70 ? "…" : ""}</span>)</span>`, "ln tool");
    place(d, e); if (e.more) d.after(subLines(e.more, "code")); return;
  }
  if (/answer ready, changes (.+?);/.test(e.text) || /^\w+: answer ready/.test(e.text)) {   // a builder finished its code
    const files = plainFiles((/changes (.+?);/.exec(e.text) || [])[1] || "the code");
    const d = el(`<span class="b found">⏺</span><span class="tx">${tag} <span class="tool-name">Update</span>(<span class="arg">${esc(files)}</span>)</span>`, "ln edit");
    place(d, e); if (e.more) d.after(subLines(e.more.split("\n").map((l) => "+ " + l).join("\n"), "add")); return;
  }
  if (e.kind === "found" && /hidden tests/.test(e.text) && /tester/.test(e.agent || "")) {
    const d = el(`<span class="b found">⏺</span><span class="tx">${tag} <span class="tool-name">Write</span>(<span class="arg">the secret tests</span>)</span>`, "ln edit");
    place(d, e); d.after(subLines(text, "add")); return;
  }
  if (retryLine(e, tag)) return;
  const bullet = { doing: "⏺", found: "⏺", decide: "→", problem: "✗", think: "∴", done: "✔", skip: "·" }[e.kind] || "⏺";
  const d = el(`<span class="b ${e.kind}">${bullet}</span><span class="tx">${tag}${tag ? " " : ""}<span class="tt"></span></span>`, `ln ${e.kind}`);
  place(d, e); typeIn(d.querySelector(".tt"), text, quiet);
  const more = plainFiles((easy() && e.say_more) || e.more || "");
  if (more && e.kind !== "think") d.after(subLines(more));
  else if (more) d.after(subLines(more, "thought"));
}

function renderStatus() {
  const now = performance.now(), open = Object.values(calls);
  for (const [, th] of thinkers) {                    // the live thinking blocks tick and change their verb
    const secs = ((now - th.at) / 1000) * speedNow(), sp = SPIN[Math.floor(now / 110) % SPIN.length];
    th.d.querySelector(".spin").textContent = sp; th.d.querySelector(".secs").textContent = ` (${Math.round(secs)}s)`;
    th.d.querySelector(".verb").textContent = VERBS[(th.verb + Math.floor(secs / 4)) % VERBS.length];
  }
  for (const id of Object.keys(CAST)) $("lg-" + id)?.classList.toggle("busy", open.some((c) => castFor(c.e.agent, c.e.stage) === id));
  $("cost").textContent = nCalls ? `${nCalls} AI calls` : "";
  const el2 = $("status");
  if (!open.length) { el2.innerHTML = E.length ? `<span class="n">${src?.kind === "live" ? "waiting for the next step …" : ""}</span>` : ""; return; }
  const sp = SPIN[Math.floor(now / 110) % SPIN.length];
  el2.innerHTML = `<span class="spin">${sp}</span> <span class="shimmer">${open.length} AI helper${open.length > 1 ? "s" : ""} thinking at the same time</span> <span class="n">· ${[...new Set(open.map((c) => who(c.e.agent || (/started:\s+(\w+)/.exec(c.e.text) || [])[1])))].join(", ")}</span>`;
}
setInterval(renderStatus, 110);

let capTimer = 0;
function caption(e) {
  const c = $("caption"), id = castFor(e.agent, e.stage), z = ZONES[STAGE_ZONE[e.stage]];
  c.innerHTML = `<small>${z ? esc(z.name) : "EvoBench"}${id ? " · " + esc(CAST[id].name) : ""}${e.task ? " · " + esc(taskName(e.task)) : ""}</small>${esc(said(e).slice(0, 180))}`;
  c.style.opacity = 1; clearTimeout(capTimer); capTimer = setTimeout(() => (c.style.opacity = 0.55), 6000);
}

// ---------------------------------------------------------------- left: the run at a glance, its tasks, the finished packages
function renderLeft() {
  const names = Object.keys(T).sort(), packed = names.filter((n) => T[n].end === "packed").length;
  const total = Math.max(stats.planned || 0, names.length);      // the run's own plan, known from its start
  $("runname").textContent = src?.kind === "tour" ? "Guided tour (example)" : src?.story ? src.story.replace(/^runs\//, "").replace("/story.jsonl", "") : "–";
  const st = $("runstate"); st.textContent = src?.kind === "live" ? "Live" : src?.kind === "tour" ? "Example" : src ? "Replay" : "–"; st.classList.toggle("live", src?.kind === "live");
  $("k-packed").textContent = packed; $("k-packed-of").textContent = total ? `of ${total}` : "";
  $("k-caught").textContent = stats.planted ? stats.caught : "–";     // nothing planted in this run: no number
  $("k-caught-of").textContent = stats.planted ? `of ${stats.planted}` : "";
  $("k-calls").textContent = nCalls;
  $("k-first").textContent = nCalls ? `${Math.max(0, Math.round(100 * (nCalls - stats.refused) / nCalls))}%` : "–";
  // the pipeline: which parts have run, which one works now, how many tasks are in each
  const seen = new Set(), lastZone = (() => { for (let k = E.length - 1; k >= 0; k--) if (E[k].kind !== "ai" && STAGE_ZONE[E[k].stage] !== undefined) return STAGE_ZONE[E[k].stage]; return -1; })();
  for (const e of E) if (STAGE_ZONE[e.stage] !== undefined) seen.add(STAGE_ZONE[e.stage]);
  const busyZones = new Set(Object.values(calls).map((c) => STAGE_ZONE[c.e.stage]));
  const ended = E.slice(roundFrom).some((e) => e.kind === "done" && !e.task) && !awaited().length;
  const at = {}; for (const n of names) if (!T[n].end && T[n].stage) at[STAGE_ZONE[T[n].stage]] = (at[STAGE_ZONE[T[n].stage]] || 0) + 1;
  const maxSeen = Math.max(-1, ...seen);
  const reused = names.filter((n) => T[n].reused).length;     // tasks finished in an earlier run, re-packed now
  $("pipe").innerHTML = ZONES.map((z, i) => {
    const now = !ended && (i === lastZone || busyZones.has(i));
    const reusedHere = !now && !seen.has(i) && i >= 2 && reused > 0;     // these tasks passed this stage in an earlier run
    const done = !now && ((seen.has(i) && (i < maxSeen || ended)) || reusedHere);
    const meta = i >= 2 && at[i] ? `${at[i]} task${at[i] > 1 ? "s" : ""}` : now ? "working" : reusedHere ? `reused (${reused})` : done ? "done" : "";
    return `<div class="ps ${now ? "now" : done ? "done" : ""}" style="--c:${hex(z.color)}"><span class="mk"></span><span class="pn">${esc(z.name.replace(/^\d · /, ""))}</span><span class="pm">${meta}</span></div>`;
  }).join("");
  // who works now
  const open = Object.values(calls);
  $("crew").innerHTML = open.length ? open.slice(0, 6).map((c) => {
    const a = c.e.agent || (/started:\s+(\w+)/.exec(c.e.text) || [])[1];
    return `<div class="cw" style="--c:${castColor(a, c.e.stage)}"><i></i><b>${esc(who(a))}</b>${c.e.task ? `<em class="quiet">${esc(taskName(c.e.task).slice(0, 22))}</em>` : ""}<span>${Math.round((performance.now() - c.at) / 1000 * speedNow())}s</span></div>`;
  }).join("") + (open.length > 6 ? `<div class="quiet">and ${open.length - 6} more</div>` : "") : awaited().length ? awaited().slice(0, 6).map((w) =>
    `<div class="cw" style="--c:#d97757"><i></i><b>Claude Code · ${esc(w.who)}</b>${w.task ? `<em class="quiet">${esc(taskName(w.task).slice(0, 22))}</em>` : ""}<span>waiting</span></div>`).join("")
    + (awaited().length > 6 ? `<div class="quiet">and ${awaited().length - 6} more</div>` : "") : `<div class="quiet">No AI is working right now.</div>`;
  // the tasks
  $("nrun").textContent = total || "";
  $("runtasks").innerHTML = total ? names.map((n) => {
    const t = T[n], cur = STEPS.find(([k]) => t.s[k] === "now");
    const status = t.end === "packed" ? ["Packed", "ok"] : t.end === "discarded" ? ["Thrown away", "bad"] : cur ? [cur[1] + (t.agent ? " · " + who(t.agent) : ""), "on"] : ["Waiting", ""];
    return `<div class="tr ${filterTask === n ? "sel" : ""}" data-t="${esc(n)}"><div class="th"><span class="tn">${esc(taskName(n))}</span><span class="ts ${status[1]}">${esc(status[0])}</span></div>
      <div class="seg">${STEPS.map(([k]) => `<i class="${t.s[k] || ""}" title="${k}"></i>`).join("")}</div>
      ${t.end ? "" : `<div class="tw">${esc(t.last ? said(t.last) : "")}</div>`}</div>`;
  }).join("") : `<div class="quiet">No task has started in this run yet.</div>`;
  document.querySelectorAll("#runtasks .tr").forEach((c) => (c.onclick = () => setFilter(filterTask === c.dataset.t ? "" : c.dataset.t)));
}
setInterval(renderLeft, 600);
function awaited() {            // Claude Code mode: the jobs this round handed to Claude Code helpers (cleared by the next round)
  const seen = new Map();
  for (const e of E.slice(roundFrom)) {
    const m = e.kind === "skip" && /^waiting for Claude Code:\s*(.+)$/.exec(e.text || "");
    if (!m || /left work for separate/.test(m[1])) continue;
    const who = m[1].replace(/ for [\w-]+$/, "").replace(/^a question$/, "answering a question").replace(/_/g, " ");
    seen.set(m[1], { who, task: e.task || "" });
  }
  return [...seen.values()];
}
function setFilter(t) {
  filterTask = t; arena.highlight(t);
  $("filter").classList.toggle("hide", !t); $("ftask").textContent = t ? taskName(t) : "";
  document.querySelectorAll("#feed > div").forEach((d) => d.classList.toggle("hide", !!t && d.dataset.task !== t));
  renderLeft();
}
$("fclear").onclick = (ev) => { ev.preventDefault(); setFilter(""); };

function frac(s) { const m = /(\d+)\/(\d+)/.exec(s || ""); return m ? +m[1] / Math.max(1, +m[2]) : null; }
async function loadPackages() {
  const list = await fetch("/api/tasks").then((r) => r.json()).catch(() => []);
  $("npk").textContent = list.length || "";
  const ok = list.filter((t) => t.nop === 0 && t.oracle === 1).length, all = list.filter((t) => frac(t.mistakes) === 1).length;
  $("pksum").textContent = list.length ? `${ok} of ${list.length} pass Harbor (0.0 without our answer, 1.0 with it). ${all} of ${list.length} catch every planted mistake.` : "";
  $("packages").innerHTML = list.length ? list.map((t) => {
    const h = t.nop === 0 && t.oracle === 1, diff = t.difficulty && t.difficulty !== "not measured" ? t.difficulty : "not measured";
    return `<div class="pr" data-n="${esc(t.name)}"><div class="pt">${esc(t.title)}</div>
      <div class="pmeta"><span class="${h ? "ok" : ""}">Harbor ${h ? "0 → 1" : "–"}</span><span class="${frac(t.mistakes) === 1 ? "ok" : ""}">Mistakes ${esc(t.mistakes || "–")}</span><span>Solved ${esc(t.students || "–")}</span></div>
      <div class="pmeta"><span>${esc(t.kind)}</span><span>${esc(diff)}</span></div></div>`;
  }).join("") : `<div class="quiet">No finished task in tasks/ yet.</div>`;
  document.querySelectorAll("#packages .pr").forEach((c) => (c.onclick = () => openTask(list.find((t) => t.name === c.dataset.n))));
}

let runPkKey = "";
async function loadRunPackages() {
  // The packages the shown run made itself (its output folder tasks-<project>/), apart from the 11 submitted tasks.
  const names = Object.keys(T).filter((n) => T[n].end === "packed"), folder = src?.project ? `tasks-${src.project}` : "";
  const key = folder + "|" + names.join(",");
  if (key === runPkKey) return; runPkKey = key;
  $("runpksec").classList.toggle("hide", !src || src.kind === "tour");
  $("nrunpk").textContent = names.length || "";
  if (!folder || !names.length) { $("runpkhint").textContent = src && src.kind !== "tour" ? "None yet in this run." : ""; $("runpk").innerHTML = ""; return; }
  const list = (await fetch(`/api/tasks?folder=${encodeURIComponent(folder)}`).then((r) => r.json()).catch(() => [])).filter((x) => names.includes(x.name));
  $("runpkhint").textContent = `In ${folder}/. Sealed by this run; Harbor not run on them yet (python scripts/harbor_all.py).`;
  $("runpk").innerHTML = list.map((x) => `<div class="pr" data-n="${esc(x.name)}"><div class="pt">${esc(x.title)}</div><div class="pmeta"><span>${esc(x.kind)}</span><span>made in this run</span></div></div>`).join("");
  document.querySelectorAll("#runpk .pr").forEach((c) => (c.onclick = () => openTask(list.find((x) => x.name === c.dataset.n), folder)));
}
setInterval(loadRunPackages, 2500);

// the inspector: proof sheet and every file of a finished task
const PARTS = [["proof", "Proof sheet"], ["instruction", "Task text"], ["tests", "Secret tests"], ["patch", "Our answer"], ["toml", "task.toml"]];
async function openTask(t, folder = "tasks") {
  $("drawer").classList.remove("hide"); $("dtitle").textContent = t.title;
  $("dtabs").innerHTML = PARTS.map(([p, l]) => `<button class="btn" data-p="${p}">${l}</button>`).join("");
  const show = async (p) => {
    document.querySelectorAll("#dtabs .btn").forEach((b) => b.classList.toggle("on", b.dataset.p === p));
    const { text } = await fetch(`/api/task?name=${encodeURIComponent(t.name)}&part=${p}&folder=${encodeURIComponent(folder)}`).then((r) => r.json());
    $("ddoc").innerHTML = !text ? `<div class="empty">Not available.</div>` : p === "proof" || p === "instruction" ? md(text)
      : p === "patch" ? `<pre>${text.split("\n").map((l) => `<span class="${l.startsWith("+") ? "add" : l.startsWith("-") ? "del" : l.startsWith("@@") ? "hunk" : ""}">${esc(l)}</span>`).join("\n")}</pre>`
      : `<pre>${esc(text)}</pre>`;
    $("ddoc").parentElement.scrollTop = 0;
  };
  document.querySelectorAll("#dtabs .btn").forEach((b) => (b.onclick = () => show(b.dataset.p)));
  show("proof");
}
$("dclose").onclick = () => $("drawer").classList.add("hide");
function md(src) {           // just enough Markdown for the proof sheets and task texts
  const out = [], lines = src.split("\n"); let i = 0;
  const inline = (s) => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>").replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
  while (i < lines.length) {
    const l = lines[i];
    if (l.startsWith("```")) { const buf = []; i++; while (i < lines.length && !lines[i].startsWith("```")) buf.push(lines[i++]); i++; out.push(`<pre>${esc(buf.join("\n"))}</pre>`); continue; }
    if (/^\|/.test(l)) { const rows = []; while (i < lines.length && /^\|/.test(lines[i])) rows.push(lines[i++]);
      out.push("<table>" + rows.filter((r) => !/^\|[\s|:-]+\|$/.test(r)).map((r, k) => "<tr>" + r.slice(1, -1).split("|").map((c) => (k ? "<td>" : "<th>") + inline(c.trim())).join("") + "</tr>").join("") + "</table>"); continue; }
    const h = /^(#{1,3}) (.*)/.exec(l); if (h) { out.push(`<h${h[1].length}>${inline(h[2])}</h${h[1].length}>`); i++; continue; }
    if (/^\s*([-*]|\d+\.) /.test(l)) { out.push(`<div style="margin:3px 0 3px 14px">${inline(l.trim())}</div>`); i++; continue; }
    out.push(l.trim() ? `<p>${inline(l)}</p>` : ""); i++;
  }
  return out.join("");
}

// ---------------------------------------------------------------- playing a run: live, replay or the guided tour
let src = null, queue = [], playing = true, timer = 0;
const speedNow = () => (src?.kind === "live" ? 1 : +$("speed").value);
function setMode(text, live) { $("mode").textContent = text; $("dot").classList.toggle("live", !!live); $("play").classList.toggle("hide", !!live); }

async function fetchAll(story, from = 0) {
  const got = []; let next = from, size = Infinity;
  while (next < size) {
    const r = await fetch(`/api/events?story=${encodeURIComponent(story)}&from=${next}`).then((x) => x.json());
    got.push(...(r.events || [])); if (r.next === next) break; next = r.next; size = r.size;
  }
  return { events: got, next };
}
async function openStory(story) {
  clearTimeout(timer); resetRun(); $("banner").classList.add("hide");
  const info = await fetch("/api/info?story=" + encodeURIComponent(story)).then((r) => r.json()).catch(() => ({}));
  const { events, next } = await fetchAll(story);
  $("feedtitle").textContent = info.project ? `Run on ${info.project}` : "What the factory is doing";
  if (info.alive) {                                  // a run that is going now: show it as it grows
    src = { kind: "live", story, next, project: info.project || "", checked: 0 }; runPkKey = "";
    events.forEach((e) => add(e, { quiet: true })); events.slice(-30).forEach((e) => arena.handle(e));
    setMode("LIVE", true); pollLive();
  } else {                                           // a finished run: replay it, faster than it happened
    src = { kind: "replay", story, project: info.project || "" }; runPkKey = ""; setMode(`replay · ${events.length} steps`, false);
    queue = events.slice(); playing = true; $("pp").textContent = "⏸"; pump();
  }
}
async function pollLive() {
  if (src?.kind !== "live") return;
  try {
    const r = await fetch(`/api/events?story=${encodeURIComponent(src.story)}&from=${src.next}`).then((x) => x.json());
    (r.events || []).forEach((e) => add(e)); src.next = r.next ?? src.next;
    if (++src.checked % 4 === 0) await nextRound();
  } catch {}
  timer = setTimeout(pollLive, 1000);
}
async function nextRound() {
  // Claude Code mode runs the factory once per round: each round is a new run of the same project. When this
  // round has stopped, the page carries on with the next one in the same view (the page used to stay on round 1).
  const me = await fetch("/api/info?story=" + encodeURIComponent(src.story)).then((x) => x.json()).catch(() => ({}));
  if (me.alive !== false) return;
  const all = await fetch("/api/stories").then((x) => x.json()).catch(() => []);
  const mine = all.find((s) => s.id === src.story), later = all.filter((s) => /^runs\/go-/.test(s.id) && mine && s.id > src.story).reverse();
  for (const s of later) {
    const i = await fetch("/api/info?story=" + encodeURIComponent(s.id)).then((x) => x.json()).catch(() => ({}));
    if (src.project && i.project !== src.project) continue;
    calls = {}; roundFrom = E.length; src.story = s.id; src.next = 0;   // a stopped round has no running AI calls
    add({ ts: Date.now() / 1000, stage: "", kind: "step", text: `next round: ${s.id.replace(/^runs\//, "").replace("/story.jsonl", "")}`,
          say: "Claude Code has done its part: the factory carries on (next round)" });
    knownRuns.add(s.id); listRuns().then(() => ($("pick").value = s.id)).catch(() => {});
    setMode("LIVE", true); return;
  }
  setMode(awaited().length ? "LIVE · waiting for Claude Code" : "run finished", !!awaited().length);
}
function pump() {
  if (!playing || !queue.length) { if (!queue.length && src?.kind !== "live") setMode(src?.kind === "tour" ? "guided tour · finished" : "replay · finished", false); return; }
  const e = queue.shift(); add(e);
  const gap = queue.length ? Math.max(0, (queue[0].ts - e.ts) * 1000) : 0;
  const wait = Math.min(gap / speedNow(), src?.kind === "tour" ? 4000 : 2500);
  timer = setTimeout(pump, Math.max(wait, e.kind === "step" ? 900 : 90));
}
$("pp").onclick = () => { playing = !playing; $("pp").textContent = playing ? "⏸" : "▶"; if (playing) pump(); else clearTimeout(timer); };
$("restart").onclick = () => { if (src?.kind === "tour") return startTour(); if (src) openStory(src.story); };
$("toend").onclick = () => { clearTimeout(timer); queue.forEach((e) => add(e, { quiet: true })); queue = []; pump(); };
$("easy").onchange = () => { const all = E; resetRun(); all.forEach((e) => add(e, { quiet: true })); };

async function listRuns() {
  const runs = await fetch("/api/stories").then((r) => r.json()).catch(() => []);
  $("pick").innerHTML = `<option value="tour">Guided tour (example, not a real run)</option>` +
    runs.map((s) => `<option value="${esc(s.id)}">${esc(s.id.replace("/story.jsonl", "").replace(/^runs\//, ""))} · ${esc(s.when)}</option>`).join("");
  return runs;
}
$("pick").onchange = (e) => (e.target.value === "tour" ? startTour() : openStory(e.target.value));

// ---------------------------------------------------------------- the guided tour: example events, clearly marked
function startTour() {
  clearTimeout(timer); resetRun(); src = { kind: "tour" }; $("pick").value = "tour";
  $("banner").textContent = "Guided tour: example steps that show how a run flows. Not a real run; pick a run at the top to see real ones.";
  $("banner").classList.remove("hide"); $("feedtitle").textContent = "Guided tour";
  const ev = [], tasks = ["path-within-base-folder", "option-requires-another", "echo-table-output"];
  let ts = 1000, n = 0;
  const say = (stage, kind, text, extra = {}) => ev.push({ ts: (ts += extra.dt ?? 1.2), stage, kind, text, say: extra.say || text, ...extra });
  const ai = (stage, agent, secs, task = "") => { const ref = "r" + n++; say(stage, "ai", `AI call started: ${agent} (claude-opus-5-5) ...`, { agent, ref, task, dt: 0.3, say: `${who(agent)} asks the AI ...` });
    return () => say(stage, "ai", `AI call done:    ${agent} (claude-opus-5-5) in ${secs} s, about $0.0${secs}`, { agent, ref, task, dt: secs / 4, say: `${who(agent)} got its answer after ${secs} s` }); };
  say("map", "step", "Read the project: every file, function and test (plain code, no AI)");
  say("map", "found", "read src/click/core.py: 3,262 lines, 98 functions, 9 classes", { more: "Context, Command, Group, Parameter, Option, Argument ..." });
  say("map", "found", "read src/click/types.py: 1,180 lines, 61 functions, 21 classes");
  say("map", "found", "ran click's own tests: 2,434 passed, 0 failed; together they run 87% of the code");
  say("map", "found", "the map is built: 613 pieces of code, 2,009 links between them", { say: "The map is built: 613 pieces of code and 2,009 links between them." });
  say("M1", "step", "Understand: what does click do today?");
  let d = ai("M1", "reader", 9); const d2 = ai("M1", "analyst", 7); d2(); d();
  say("M1", "found", "742 things click does today, each with its proof line in the code", { agent: "reader" });
  say("M2", "step", "Invent: 4 idea makers propose new features, each on its own");
  d = ai("M2", "stakeholder", 10); d();
  say("M2", "found", "16 ideas; 9 repeat an earlier idea, so 7 different ones are left", { say: "16 ideas. 9 are copies and bounce off the gate. 7 are left." });
  say("M2", "decide", "checked against the newest click on GitHub: nothing already exists upstream");
  for (const t of tasks) say("M2", "decide", `task text written: ${taskName(t)}`, { task: t, dt: 0.8 });
  say("", "step", "For every task: build blind, check, repair, pack. 3 tasks at the same time.");
  for (const t of tasks) {
    say("M3", "step", "next step: build. Each helper works blind: none sees the others' work", { task: t, dt: 0.5 });
    const a = ai("M3", "developer", 14, t), b = ai("M3", "alt_developer", 12, t), c = ai("M3", "tester", 16, t);
    say("M3", "think", "I want to see how click checks a path today before I change it.", { agent: "alt_developer", task: t });
    say("M3", "tool", "show src/click/types.py:880-960", { agent: "developer", task: t, more: "class Path(ParamType):\n    envvar_list_splitter = os.path.pathsep\n    def __init__(self, exists=False, file_okay=True, ...)" });
    say("M3", "tool", "run_code import click; print(click.Path().convert('a/../b', None, None))", { agent: "tester", task: t, more: "a/../b" });
    b(); a();
    say("M3", "found", "developer: answer ready, changes src/click/types.py; its own explanation:", { agent: "developer", task: t, more: "add the `within` parameter to Path\nresolve the real path and compare whole folder names" });
    c();
    say("M3", "found", "tester: 46 hidden tests, 38 probe inputs, 2 point(s) the task text leaves open", { agent: "tester", task: t, say: "The secret tests are ready: 46 tests and 38 try-outs." });
  }
  for (const [k, t] of tasks.entries()) {
    say("M4", "step", "Check: do the answers pass the secret tests, and do the old tests still pass?", { task: t });
    say("M4", "found", "developer: 46/46 hidden tests pass; 2434 old tests kept, 0 broken", { task: t });
    say("M4", "found", "alt_developer: 46/46 hidden tests pass; 2434 old tests kept, 0 broken", { task: t });
    say("M4", "found", "probes: 38 of 38 inputs give the same result with both answers", { task: t, say: "Both answers met the same 38 try-outs and agreed every time." });
    if (k === 1) {
      say("M4", "decide", "verdict: evolve; the task text is unclear at 2 points", { task: t, say: "Not good yet: the text is unclear at 2 points. Next: fix only that part." });
      say("M5", "step", "Repair: fix the part at fault, never the answer code", { task: t });
      const f = ai("M5", "repair", 8, t); f();
      say("M5", "decide", "task text updated (2 changes); next: check again", { task: t, agent: "repair" });
      say("M4", "step", "Check again", { task: t });
      say("M4", "decide", "verdict: strong", { task: t, say: "This task is good now." });
    } else say("M4", "decide", "verdict: strong", { task: t, say: "This task is good." });
    say("M4", "doing", "plant one mistake per requirement and two cheats: the secret tests must catch them all", { task: t, agent: "mutator" });
    const m = ai("M4", "mutator", 9, t); m();
    say("M4", "found", "planted mistakes caught 12/12, cheats that fail 2/2", { task: t, say: "Every planted mistake was caught (12 of 12). Both cheats failed." });
    say("M6", "step", "Pack: Harbor folder, sealed", { task: t });
    say("M6", "found", "harbor nop 0.0  oracle 1.0  PASSED", { task: t, say: "Harbor: no answer 0.0, our answer 1.0." });
    say("M6", "done", "task finished: packed", { task: t, say: "This task is finished and saved." });
  }
  say("", "done", "finished: every task is packed", { say: "Done: 3 tasks packed, each with its proof." });
  queue = ev; playing = true; $("pp").textContent = "⏸"; setMode("guided tour", false); pump();
}

// ---------------------------------------------------------------- start a run (one page: start it here, then watch it here)
const TOKEN = document.querySelector('meta[name="evobench-token"]')?.content || "";
const EFF = ["", "minimal", "low", "medium", "high"];
const EFFNOTE = { minimal: "fastest and cheapest; it got a trap question wrong in our test", low: "fast; right in our test (recommended)",
  medium: "slower and dearer; gpt-5's own default thinking time", high: "slowest and dearest" };
let CH = null, model = "", startedAt = 0, knownRuns = new Set();
const thinks = (m) => /^(gpt-5|gpt-6|o1|o3|o4)/i.test(m.model) || m.key === "mixed";
const curModel = () => CH?.models.find((m) => m.file === model) || null;
const CC = "claude-code";   // Claude Code mode: no API key; one fresh Claude Code helper per role (.claude/skills/evobench)
const CCNOTE = "Claude Code does the AI work: one fresh helper per role, so the roles stay blind. No API key and no money limit: it uses your Claude Code usage. A Claude Code window opens; approve what it asks there.";
function startMsg(text, kind = "") { const m = $("startmsg"); m.className = kind ? kind : "note"; m.textContent = text; }
function showEffort() {
  $("limit").disabled = model === CC;
  if (model === CC) { $("effort").disabled = true; $("effortnote").textContent = "Not used: Claude Code decides how long it thinks."; return; }
  const m = curModel(), i = +$("effort").value; if (!m) return;
  $("effort").disabled = !thinks(m);
  $("effortnote").textContent = !thinks(m) ? "This AI does not think first, so this setting is not used."
    : i === 0 ? `As the settings file says: ${m.effort || "the model's own default"}.` : `${EFF[i]}: ${EFFNOTE[EFF[i]]}`;
}
function showModels() {
  $("models").innerHTML = CH.models.length ? CH.models.map((m) => `<button class="sg ${m.file === model ? "on" : ""}" data-f="${esc(m.file)}"><b>${esc(m.model)}</b><small>${esc(m.key)}${m.effort ? " · thinks " + esc(m.effort) : ""}</small></button>`).join("")
    : `<span class="note">No AI settings files found in config/.</span>`;
  if (CH.claude_code) $("models").innerHTML += `<button class="sg ${model === CC ? "on" : ""}" data-f="${CC}"><b>Claude Code</b><small>no API keys · one helper per role</small></button>`;
  $("models").querySelectorAll(".sg").forEach((b) => (b.onclick = () => { model = b.dataset.f; showModels(); }));
  const m = curModel(); $("modelnote").textContent = model === CC ? CCNOTE : m ? `${m.file}${m.note ? " · " + m.note : ""}` : ""; showEffort();
  showRoles();
}
let rolesFor = "";
async function showRoles() {          // which model each role uses in the chosen settings file (read-only)
  if (!model || model === rolesFor) return; rolesFor = model;
  const r = await fetch("/api/roles?file=" + encodeURIComponent(model)).then((x) => x.json()).catch(() => ({ roles: [] }));
  $("roles").innerHTML = r.roles?.length ? `<div class="rh">Model for each role</div>` + r.roles.map((x) => `<b>${esc(x.role)}</b><span>${esc(x.model)}</span>`).join("")
    + `<b>Search by meaning</b><span>${esc(r.search || "word search")}</span>`
    + (r.students ? `<b>Students (separate step, after the run)</b><span>${esc(r.students)}</span>` : "")
    : (r.error ? `<span>${esc(r.error)}</span>` : "");
}
async function loadChoices() {
  try { CH = await fetch("/api/choices").then((r) => r.json()); } catch { startMsg("The page server did not answer. Is it still running?", "err"); return; }
  if (!model && CH.models.length) model = CH.models[0].file;
  showModels();
  const gh = CH.projects.filter((p) => p.source === "github"), local = CH.projects.filter((p) => p.source !== "github");
  const keep = $("ghpick").value;
  $("ghpick").innerHTML = gh.length ? gh.map((p) => `<option value="${esc(p.folder)}">${esc(p.name)}</option>`).join("") : `<option value="">No release settings found in config/</option>`;
  if (keep && gh.some((p) => p.folder === keep)) $("ghpick").value = keep;
  $("projects").innerHTML = local.map((p) => `<option value="${esc(p.folder)}">${esc(p.name)}</option>`).join("");
  $("startbtn").disabled = !!CH.busy;
  if (CH.busy) startMsg("Wait: " + CH.busy + ".");
  else if (!/^(Started|Not started)/.test($("startmsg").textContent)) startMsg("");
}
function openStart(open) {
  $("start").classList.toggle("hide", !open); $("shade").classList.toggle("hide", !open);
  if (open) loadChoices().then(showEarlier);
}
let srcKind = "github";
async function showEarlier() {         // how many tasks earlier runs made for the chosen project
  const folder = (srcKind === "github" ? $("ghpick").value : $("folder").value).trim();
  const n = folder ? (await fetch("/api/earlier?folder=" + encodeURIComponent(folder)).then((r) => r.json()).catch(() => ({}))).count || 0 : 0;
  $("earliern").textContent = n ? `found: ${n}` : "none found yet";
}
$("ghpick").onchange = showEarlier; $("folder").onchange = showEarlier;
document.querySelectorAll(".srcpick .seg").forEach((b) => (b.onclick = () => {
  srcKind = b.dataset.src;
  document.querySelectorAll(".srcpick .seg").forEach((x) => x.classList.toggle("on", x === b));
  $("src-github").classList.toggle("hide", srcKind !== "github"); $("src-local").classList.toggle("hide", srcKind !== "local");
  if (srcKind === "local") setTimeout(() => $("folder").focus(), 30);
  showEarlier();
}));
$("newrun").onclick = () => openStart(true);
$("closestart").onclick = () => openStart(false);
$("shade").onclick = () => openStart(false);
addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("start").classList.contains("hide")) openStart(false); });
$("effort").oninput = showEffort;
setInterval(() => { if (!$("start").classList.contains("hide")) loadChoices(); }, 4000);
$("startbtn").onclick = async () => {
  const fresh = document.querySelector("input[name=runmode]:checked")?.value === "fresh", m = curModel();
  const body = { folder: (srcKind === "github" ? $("ghpick").value : $("folder").value).trim(), models: model, effort: m && thinks(m) ? EFF[+$("effort").value] : "",
    tasks: +$("ntasks").value, limit: +$("limit").value, fresh, earlier: $("earlier").checked };
  if (!body.folder) return startMsg(srcKind === "github" ? "Pick a release first." : "Give the project folder first.", "err");
  if (!model) return startMsg("Pick an AI first.", "err");
  if (!(body.tasks >= 0 && body.tasks <= 12)) return startMsg("New tasks: 0 to 12.", "err");
  if (body.tasks === 0 && !body.earlier) return startMsg("Ask for at least 1 new task, or tick 'Also include the tasks of earlier runs'.", "err");
  if (!(body.limit >= 1 && body.limit <= 200)) return startMsg("Money limit: $1 to $200.", "err");
  if (fresh && !confirm("Start from first?\n\nEarlier results of this project move to .cache/backup (nothing is deleted).\n"
    + (model === CC ? "Claude Code does all the AI work again." : `The AI is asked again, so this run costs money (limit $${body.limit}).`))) return;
  startMsg("Starting …"); $("startbtn").disabled = true;
  try {
    const r = await fetch("/api/start", { method: "POST", headers: { "Content-Type": "application/json", "X-EvoBench-Token": TOKEN }, body: JSON.stringify(body) })
      .then((x) => (x.ok ? x.json() : { error: x.status === 403 ? "this page is out of date; reload it (Ctrl+F5)" : `the page server said ${x.status}` }));
    if (r.ok) {
      startMsg(model === CC ? "Started. A Claude Code window opened: approve what it asks there. This page switches to the run as soon as the factory starts."
        : "Started. A new window opened: answer the money question there. This page switches to the run as soon as it begins.", "ok");
      startedAt = Date.now(); watchForNewRun(); setTimeout(() => openStart(false), 5000);
    } else { startMsg("Not started: " + (r.error || "unknown problem"), "err"); $("startbtn").disabled = false; }
  } catch { startMsg("Not started: the page server did not answer.", "err"); $("startbtn").disabled = false; }
};
async function watchForNewRun() {           // after a start: the new run's story appears within seconds; open it live
  for (let k = 0; k < 90; k++) {
    await new Promise((ok) => setTimeout(ok, 2000));
    const runs = await listRuns().catch(() => []);
    const fresh = runs.find((r) => !knownRuns.has(r.id));
    if (fresh) { runs.forEach((r) => knownRuns.add(r.id)); return openWhenLive(fresh.id); }
  }
}
async function openWhenLive(id) {            // a new run writes its story a moment before it reports itself as running
  for (let k = 0; k < 10; k++) {
    const i = await fetch("/api/info?story=" + encodeURIComponent(id)).then((r) => r.json()).catch(() => ({}));
    if (i.alive) break;
    await new Promise((ok) => setTimeout(ok, 1000));
  }
  $("pick").value = id; openStory(id);
}

// ---------------------------------------------------------------- start
resetRun(); loadPackages();
const runs = await listRuns();
runs.forEach((r) => knownRuns.add(r.id));
const live = [];
for (const r of runs.slice(0, 4)) { const i = await fetch("/api/info?story=" + encodeURIComponent(r.id)).then((x) => x.json()).catch(() => ({})); if (i.alive) live.push(r.id); }
const asked = new URLSearchParams(location.search).get("run");      // ?run=runs/<id>/story.jsonl opens that run
if (asked && runs.some((r) => r.id === asked)) { $("pick").value = asked; openStory(asked); }
else if (live.length) { $("pick").value = live[0]; openStory(live[0]); } else startTour();
window.__evoReady = true;        // the start-up check in arena.html stays quiet
setInterval(async () => {                 // a run started elsewhere (for example `evobench go` in a terminal) is opened live
  const keep = $("pick").value, now = await listRuns().catch(() => []);
  const fresh = now.find((r) => !knownRuns.has(r.id)); now.forEach((r) => knownRuns.add(r.id));
  $("pick").value = keep;
  if (fresh && src?.kind !== "live") openWhenLive(fresh.id);
}, 10000);
if (!runs.length) openStart(true);         // nothing to show yet: offer to start the first run

// ---------------------------------------------------------------- resizable panes: drag the lines between them
(function panes() {
  const grid = document.querySelector(".grid"), left = document.querySelector(".col.left"), mid = document.querySelector(".col.mid");
  const MIN = { left: 220, mid: 320, right: 360 };
  const apply = (l, m) => { grid.style.gridTemplateColumns = `${l}px 6px ${m}px 6px 1fr`; };
  try { const s = JSON.parse(localStorage.getItem("evb-panes") || "null"); if (s && s.l && s.m) apply(s.l, s.m); } catch {}
  for (const [id, which] of [["g1", "left"], ["g2", "mid"]]) {
    const g = $(id); if (!g) continue;
    g.onpointerdown = (ev) => {
      ev.preventDefault(); g.setPointerCapture(ev.pointerId); g.classList.add("drag"); document.body.classList.add("resizing");
      const x0 = ev.clientX, l0 = left.getBoundingClientRect().width, m0 = mid.getBoundingClientRect().width, total = grid.getBoundingClientRect().width - 12;
      g.onpointermove = (mv) => {
        const dx = mv.clientX - x0;
        let l = l0, m = m0;
        if (which === "left") { l = Math.min(Math.max(MIN.left, l0 + dx), total - MIN.mid - MIN.right); m = Math.max(MIN.mid, m0 - (l - l0)); }
        else m = Math.min(Math.max(MIN.mid, m0 + dx), total - l - MIN.right);
        if (l + m > total - MIN.right) m = total - MIN.right - l;
        apply(Math.round(l), Math.round(m));
      };
      g.onpointerup = () => {
        g.onpointermove = null; g.classList.remove("drag"); document.body.classList.remove("resizing");
        localStorage.setItem("evb-panes", JSON.stringify({ l: Math.round(left.getBoundingClientRect().width), m: Math.round(mid.getBoundingClientRect().width) }));
      };
    };
    g.ondblclick = () => { grid.style.gridTemplateColumns = ""; localStorage.removeItem("evb-panes"); };   // back to the default layout
  }
})();
