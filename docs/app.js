// NQ Bias website: reads data/today.json, data/history.json and data/events.json.
// All event times are stored in New York time and shown in your computer's local time.

const $ = (id) => document.getElementById(id);
let EVENTS = null;
let CAL = [];
let CAL_RANGE = "week";
const KIND_LABEL = { data: "Data", fed: "Fed", bonds: "Bonds", earnings: "Earnings", flows: "Flows", market: "Market", global: "Global" };

function renderCalendar() {
  const now = Date.now();
  const rows = CAL_RANGE === "week" ? CAL.filter((e) => e.at.getTime() < now + 7 * 86400000) : CAL;
  let lastDay = "";
  $("calendar").innerHTML = rows.length
    ? rows.map((e) => {
        const day = fmtDay(e.at);
        const head = day !== lastDay ? `<tr class="day"><th colspan="3">${day}</th></tr>` : "";
        lastDay = day;
        return head + `<tr class="imp-${esc(e.impact || "low")}">
          <td class="t">${fmtTime(e.at)}<span class="sub">${esc(e.time_et)} NY</span></td>
          <td>${esc(e.name)}${e.impact === "high" ? ' <span class="tag neg">High</span>' : ""}${e.why ? `<span class="sub">${esc(e.why)}</span>` : ""}</td>
          <td class="k">${esc(KIND_LABEL[e.kind] || "")}</td></tr>`;
      }).join("")
    : `<tr><td class="dim">Nothing in the next 7 days.</td></tr>`;
  const und = (EVENTS && EVENTS.undated) || [];
  $("calendar-undated").innerHTML = und.length
    ? `<h4>Also watch, no fixed date yet</h4><ul>${und.map((u) =>
        `<li><strong>${esc(u.name)}</strong><span class="sub">${esc(u.when)}${u.why ? `. ${esc(u.why)}` : ""}</span></li>`).join("")}</ul>`
    : "";
}

document.addEventListener("click", (ev) => {
  const btn = ev.target.closest(".seg button");
  if (!btn) return;
  CAL_RANGE = btn.dataset.range;
  document.querySelectorAll(".seg button").forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
  renderCalendar();
});

async function loadJSON(path) {
  const res = await fetch(`${path}?t=${Date.now()}`); // ?t= stops the browser using an old copy
  if (!res.ok) throw new Error(`${path}: ${res.status}`);
  return res.json();
}

// ---------- time helpers ----------
function tzOffsetMinutes(date, timeZone) {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", second: "2-digit",
  }).formatToParts(date);
  const p = Object.fromEntries(parts.map((x) => [x.type, x.value]));
  const asUTC = Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute, +p.second);
  return (asUTC - date.getTime()) / 60000;
}

// "2026-12-09" + "14:00" (New York time) -> a real Date
function etToDate(dateStr, timeStr) {
  const [y, mo, d] = dateStr.split("-").map(Number);
  const [h, mi] = timeStr.split(":").map(Number);
  const guess = new Date(Date.UTC(y, mo - 1, d, h, mi));
  return new Date(guess.getTime() - tzOffsetMinutes(guess, "America/New_York") * 60000);
}

const fmtTime = (date, timeZone) =>
  date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...(timeZone ? { timeZone } : {}) });
const fmtDay = (date) => date.toLocaleDateString([], { weekday: "short", month: "short", day: "numeric" });

function fmtDuration(ms) {
  const m = Math.round(ms / 60000);
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h}h ${m % 60}m`;
  return `${Math.floor(h / 24)}d ${h % 24}h`;
}

// ---------- number helpers ----------
const tiny = (x, d) => Math.abs(x) < 0.5 * 10 ** -d;
const sign = (x, d = 2) => {
  if (x === null || x === undefined) return "—";
  if (tiny(x, d)) return (0).toFixed(d);
  return `${x > 0 ? "+" : ""}${Number(x).toFixed(d)}`.replace("-", "\u2212");
};
const cls = (x, d = 2) => (x === null || x === undefined || tiny(x, d) ? "" : x > 0 ? "pos" : "neg");
const ratio = (x) => (x === null || x === undefined || x <= 0 ? "—" : x);
const fmtNum = (x, d = 2) =>
  x === null || x === undefined ? "—" : Number(x).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// ---------- clocks and event banner (refresh every 30 seconds) ----------
function tick() {
  const now = new Date();
  $("clock-local").textContent = fmtTime(now);
  $("clock-et").textContent = fmtTime(now, "America/New_York");
  if (!EVENTS) return;

  const before = (EVENTS.stand_aside_minutes?.before ?? 5) * 60000;
  const after = (EVENTS.stand_aside_minutes?.after ?? 15) * 60000;
  const list = (EVENTS.events || [])
    .filter((e) => e.date && e.time_et)
    .map((e) => ({ ...e, at: etToDate(e.date, e.time_et) }))
    .sort((a, b) => a.at - b.at);

  const STAND_KINDS = ["data", "fed", "bonds", undefined];
  const active = list.find((e) => (e.impact === "high" || e.impact === "medium") && STAND_KINDS.includes(e.kind) && now >= e.at - before && now <= e.at.getTime() + after);
  const banner = $("event-banner");
  if (active) {
    banner.hidden = false;
    banner.textContent = `Stand aside: ${active.name} at ${fmtTime(active.at)} (${active.time_et} New York)`;
  } else {
    banner.hidden = true;
  }

  const next = list.find((e) => e.at > now && (e.impact === "high" || e.impact === "medium"));
  $("next-event").textContent = next
    ? `Next event: ${next.name}, ${fmtDay(next.at)} at ${fmtTime(next.at)} your time (in ${fmtDuration(next.at - now)})`
    : "No upcoming events in events.json. Add this week's releases on Sunday.";
}

// ---------- render ----------
function renderToday(t) {
  $("demo-banner").hidden = !t.demo;
  const gen = new Date(t.generated_at_utc);
  const forDay = new Date(`${t.for_date}T12:00:00`);
  $("updated").textContent = `Bias for ${fmtDay(forDay)}, updated ${fmtDay(gen)} at ${fmtTime(gen)} your time`;

  const label = $("label");
  const kind = t.label === "Long bias" ? "long" : t.label === "Short bias" ? "short" : "neutral";
  label.innerHTML = kind === "neutral" ? esc(t.label) : `${kind === "long" ? "Long" : "Short"}<small>bias</small>`;
  label.className = "verdict-word " + kind;
  $("score").textContent = sign(t.score);
  $("score").className = "score-num " + (cls(t.score) === "neg" ? "neg" : cls(t.score) === "pos" ? "" : "zero");
  const pos = Math.max(-3, Math.min(3, t.score ?? 0));
  const pct = ((pos + 3) / 6) * 100;
  requestAnimationFrame(() => {
    $("fill").style.left = `${Math.min(50, pct)}%`;
    $("fill").style.width = `${Math.abs(pct - 50)}%`;
    $("fill").className = "ruler-fill " + (pos < 0 ? "neg" : "");
    $("marker").style.left = `${pct}%`;
  });
  $("agree").textContent = `${t.agree} of ${t.layers_scored} layers agree`;
  $("summary").textContent = t.summary;
  $("divergence").hidden = !t.divergence;
  $("divergence").textContent = t.divergence || "";

  // layer columns
  $("layers").innerHTML = t.layers.map((l) => {
    const s = l.score;
    const tone = s === null ? "" : s > 0.3 ? "tone-pos" : s < -0.3 ? "tone-neg" : "";
    const rows = l.inputs.map((i) => `
      <tr>
        <td>${esc(i.name)}<span class="sub">Good when ${esc(i.good)}</span></td>
        <td class="num">${i.change === null ? "—" : sign(i.change) + (i.unit === "%" ? "%" : " pts")}</td>
        <td class="num ${cls(i.z, 1)}">${i.z === null ? "—" : sign(i.z, 1) + "σ"}</td>
      </tr>`).join("");
    return `
      <article class="layer ${tone}${l.key === "semis" ? " wide" : ""}">
        <div class="layer-head">
          <h3>${esc(l.name)}${l.weight > 1 ? `<span class="weight">counts ×${l.weight}</span>` : ""}</h3>
          <span class="layer-score">${sign(s)}</span>
        </div>
        <p class="layer-q">${esc(l.question)}</p>
        <table>
          <thead><tr><th>Input</th><th class="num">Move</th><th class="num">For NQ</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </article>`;
  }).join("");

  // NQ levels
  const nq = t.nq;
  const lastAt = nq && nq.last_time ? new Date(nq.last_time) : null;
  const priorDay = nq && nq.prior_rth_date ? fmtDay(new Date(`${nq.prior_rth_date}T12:00:00`)) : "";
  const hasOvernight = nq && nq.overnight_high !== undefined;
  $("nq-table").innerHTML = nq ? [
    [`Last${lastAt ? `<span class="sub">${fmtDay(lastAt)} ${fmtTime(lastAt)} your time</span>` : ""}`, fmtNum(nq.last)],
    ...(hasOvernight
      ? [["Overnight high", fmtNum(nq.overnight_high)], ["Overnight low", fmtNum(nq.overnight_low)]]
      : [["Overnight range<span class=\"sub\">Starts when Globex reopens at 6 PM New York</span>", "—"]]),
    [`Prior session high${priorDay ? `<span class="sub">${priorDay} cash session</span>` : ""}`, fmtNum(nq.prior_rth_high)],
    ["Prior session low", fmtNum(nq.prior_rth_low)],
    ["Prior session close", fmtNum(nq.prior_rth_close)],
  ].map(([k, v]) => `<tr><td>${k}</td><td class="num">${v}</td></tr>`).join("")
    : `<tr><td class="dim">No NQ intraday data this run.</td></tr>`;

  // FRED
  $("rates-table").innerHTML = t.rates && t.rates.length
    ? t.rates.map((x) => x.stale
        ? `<tr class="stale"><td>${esc(x.name)}<span class="sub">Stale: FRED's last value is from ${x.as_of}</span></td>
           <td class="num">${fmtNum(x.value)}%</td><td class="num">—</td></tr>`
        : `<tr><td>${esc(x.name)}<span class="sub">${x.as_of}</span></td>
        <td class="num">${fmtNum(x.value)}%</td>
        <td class="num ${cls(-(x.change_bp ?? 0), 0)}">${sign(x.change_bp, 0)} bp</td></tr>`).join("")
    : `<tr><td class="dim">Add your FRED API key to see yields.</td></tr>`;

  // semis
  const b = t.breadth || {};
  $("breadth").textContent = b.up !== undefined
    ? `Nasdaq-100 breadth ${b.date}: ${b.up} up, ${b.down} down${b.source === "fallback" ? " (partial list)" : ""}`
    : "";
  $("semis").innerHTML = (t.semis || []).map((s) =>
    `<div class="tick"><b>${esc(s.symbol)}</b><span class="${cls(s.change)}">${sign(s.change)}%</span></div>`).join("");

  // warnings
  const w = t.warnings || [];
  $("warnings-card").hidden = w.length === 0;
  $("warnings").innerHTML = w.map((x) => `<li>${esc(x)}</li>`).join("");
}

function relTable(rows) {
  if (!rows || !rows.length) return `<tr><td class="dim">No data yet.</td></tr>`;
  const wins = ["1D", "1W", "1M", "3M", "1Y"];
  const sorted = rows.slice().sort((a, b) => (b["1M"] ?? -1e9) - (a["1M"] ?? -1e9));
  return `<thead><tr><th>vs SPY</th>${wins.map((w) => `<th class="num">${w}</th>`).join("")}</tr></thead>` +
    sorted.map((x) => `<tr><td>${esc(x.name)} <span class="dim small">${esc(x.symbol)}</span></td>${
      wins.map((w) => `<td class="num ${cls(x[w], 1)}">${x[w] === null || x[w] === undefined ? "—" : sign(x[w], 1)}</td>`).join("")}</tr>`).join("");
}

function curveSVG(points) {
  if (!points || points.length < 2) return `<p class="dim">Add your FRED key to see the curve.</p>`;
  const W = 520, H = 200, L = 40, R = 12, T = 14, B = 30;
  const vals = points.flatMap((p) => [p.value, p.month_ago]).filter((v) => v !== null && v !== undefined);
  const lo = Math.floor((Math.min(...vals) - 0.1) * 4) / 4, hi = Math.ceil((Math.max(...vals) + 0.1) * 4) / 4;
  const x = (i) => L + (i / (points.length - 1)) * (W - L - R);
  const y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
  const line = (key) => points.map((p, i) => (p[key] === null || p[key] === undefined ? null : `${x(i)},${y(p[key])}`)).filter(Boolean).join(" ");
  const ticks = [];
  for (let v = lo; v <= hi + 1e-9; v += 0.25) ticks.push(v);
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Treasury yield curve today vs one month ago">
    ${ticks.map((v) => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--rule)"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end" font-size="11" fill="var(--dim)">${v.toFixed(2)}</text>`).join("")}
    ${points.map((p, i) => `<text x="${x(i)}" y="${H - 10}" text-anchor="middle" font-size="11" fill="var(--dim)">${p.tenor}</text>`).join("")}
    <polyline points="${line("month_ago")}" fill="none" stroke="var(--dim)" stroke-width="1.25" stroke-dasharray="3 4"/>
    <polyline points="${line("value")}" fill="none" stroke="var(--white)" stroke-width="2"/>
    ${points.map((p, i) => `<circle cx="${x(i)}" cy="${y(p.value)}" r="3" fill="var(--black)" stroke="var(--white)" stroke-width="1.5"><title>${p.tenor}: ${p.value}%</title></circle>`).join("")}
  </svg>
  <p class="dim small">Solid line: today (${esc(points[0].as_of)}). Dashed line: one month ago.</p>`;
}

function renderContext(t) {
  $("curve").innerHTML = curveSVG(t.yield_curve);
  $("factors").innerHTML = relTable(t.factors);
  $("sectors").innerHTML = relTable(t.sectors);
  const v = t.volume;
  if (v) {
    $("volume-read").textContent = v.read;
    $("volume-counts").textContent = `Nasdaq-100 stocks on heavy volume (over ${v.threshold}x normal): ${v.ndx_heavy_down} down, ${v.ndx_heavy_up} up`;
    $("volume-semis").innerHTML = (v.semis || []).map((s) =>
      `<div class="tick"><b>${esc(s.symbol)}</b><em>${s.rvol.toFixed(1)}x</em><span class="${cls(s.change)}">${sign(s.change)}%</span></div>`).join("");
    $("ndx-volume").innerHTML = `<thead><tr><th>Stock</th><th class="num">Rel. volume</th><th class="num">Move</th></tr></thead>` +
      (v.ndx_top || []).map((m) => `<tr><td>${esc(m.symbol)}</td><td class="num">${m.rvol.toFixed(1)}x</td><td class="num ${cls(m.change)}">${sign(m.change)}%</td></tr>`).join("");
  }
  const val = t.valuations || [];
  $("valuations").innerHTML = val.length
    ? `<thead><tr><th>Stock</th><th class="num">Trailing P/E</th><th class="num">Forward P/E</th><th class="num">PEG</th></tr></thead>` +
      val.map((x) => `<tr><td>${esc(x.symbol)}</td><td class="num">${ratio(x.trailing_pe)}</td><td class="num">${ratio(x.forward_pe)}</td><td class="num">${ratio(x.peg)}</td></tr>`).join("")
    : `<tr><td class="dim">No valuation data this run.</td></tr>`;
}

function renderEvents(ev) {
  const fed = ev.fed;
  $("fed").innerHTML = fed
    ? `<p class="lead">Next FOMC ${fmtDay(new Date(`${fed.next_meeting}T12:00:00`))}. Market expects a <strong>${esc(fed.expectation)}</strong>${fed.odds_pct !== undefined ? ` (${fed.odds_pct}%)` : ""}.</p>
       <p class="dim small">Odds from ${esc(fed.source || "the events file")}${fed.as_of ? `, as of ${esc(fed.as_of)}` : ""}.</p>`
    : "";
  const now = new Date();
  const all = (ev.events || [])
    .filter((e) => e.date && e.time_et)
    .map((e) => ({ ...e, at: etToDate(e.date, e.time_et) }))
    .filter((e) => e.at.getTime() > now.getTime() - 6 * 3600000)
    .sort((a, b) => a.at - b.at);
  const key = all.filter((e) => e.impact === "high" || e.impact === "medium").slice(0, 4);
  $("events-table").innerHTML = key.length
    ? key.map((e) => `<tr><td>${fmtDay(e.at)}<span class="sub">${fmtTime(e.at)}</span></td>
         <td>${esc(e.name)}${e.impact === "high" ? ' <span class="tag neg">High</span>' : ""}</td></tr>`).join("")
    : `<tr><td class="dim">No upcoming events. Fill in data/events.json.</td></tr>`;
  CAL = all;
  renderCalendar();
}

function renderHistory(rows) {
  const recent = rows.slice().reverse().slice(0, 30);
  document.querySelector("#history tbody").innerHTML = recent.map((h) => `
    <tr>
      <td>${h.date}</td>
      <td class="num ${cls(h.score)}">${sign(h.score)}</td>
      <td>${esc(h.label)}</td>
      <td class="num ${cls(h.outcome)}">${h.outcome === undefined || h.outcome === null ? "pending" : sign(h.outcome) + "%"}</td>
      <td>${h.hit === true ? '<span class="pos">right</span>' : h.hit === false ? '<span class="neg">wrong</span>' : "—"}</td>
    </tr>`).join("");
  const calls = rows.filter((h) => h.hit === true || h.hit === false);
  const right = calls.filter((h) => h.hit).length;
  const demo = rows.some((h) => h.demo) ? " (demo rows with random numbers, replaced on your first real run)" : "";
  $("hit-rate").textContent = (calls.length
    ? `Directional calls: ${right} of ${calls.length} right (${Math.round((right / calls.length) * 100)}%)`
    : "No finished directional calls yet.") + demo;
}

async function main() {
  try {
    const t = await loadJSON("data/today.json");
    renderToday(t);
    renderContext(t);
  } catch (e) {
    $("updated").textContent = "Could not load data/today.json. Run the engine, then refresh.";
    console.error(e);
  }
  try { renderHistory(await loadJSON("data/history.json")); } catch (e) { console.warn(e); }
  try { EVENTS = await loadJSON("data/events.json"); renderEvents(EVENTS); } catch (e) { console.warn(e); }
  tick();
  setInterval(tick, 30000);
}

main();
