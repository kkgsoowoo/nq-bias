// NQ Bias website: reads data/today.json, data/history.json and data/events.json.
// All event times are stored in New York time and shown in your computer's local time.

const $ = (id) => document.getElementById(id);
let EVENTS = null;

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
const sign = (x, d = 2) => (x === null || x === undefined ? "—" : `${x > 0 ? "+" : ""}${Number(x).toFixed(d)}`);
const cls = (x) => (x === null || x === undefined ? "" : x > 0 ? "pos" : x < 0 ? "neg" : "");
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

  const active = list.find((e) => e.impact !== "low" && now >= e.at - before && now <= e.at.getTime() + after);
  const banner = $("event-banner");
  if (active) {
    banner.hidden = false;
    banner.textContent = `Stand aside: ${active.name} at ${fmtTime(active.at)} (${active.time_et} New York)`;
  } else {
    banner.hidden = true;
  }

  const next = list.find((e) => e.at > now);
  $("next-event").textContent = next
    ? `Next event: ${next.name}, ${fmtDay(next.at)} at ${fmtTime(next.at)} your time (in ${fmtDuration(next.at - now)})`
    : "No upcoming events in events.json. Add this week's releases on Sunday.";
}

// ---------- render ----------
function renderToday(t) {
  $("demo-banner").hidden = !t.demo;
  const gen = new Date(t.generated_at_utc);
  $("updated").textContent = `For ${t.for_date} · updated ${fmtDay(gen)} ${fmtTime(gen)} your time`;

  const label = $("label");
  label.textContent = t.label;
  label.className = "label " + (t.label === "Long bias" ? "long" : t.label === "Short bias" ? "short" : "");
  $("score").textContent = sign(t.score);
  $("score").className = "score " + cls(t.score);
  const pos = Math.max(-3, Math.min(3, t.score ?? 0));
  $("marker").style.left = `calc(${((pos + 3) / 6) * 100}% - 2px)`;
  $("agree").textContent = `${t.agree} of ${t.layers_scored} layers agree`;
  $("summary").textContent = t.summary;
  $("divergence").hidden = !t.divergence;
  $("divergence").textContent = t.divergence || "";

  // layer cards
  $("layers").innerHTML = t.layers.map((l) => {
    const s = l.score;
    const pill = s === null ? "flat" : s > 0.3 ? "pos" : s < -0.3 ? "neg" : "flat";
    const width = Math.min(Math.abs(s ?? 0), 3) / 3 * 50;
    const left = (s ?? 0) >= 0 ? 50 : 50 - width;
    const color = (s ?? 0) >= 0 ? "var(--green)" : "var(--red)";
    const rows = l.inputs.map((i) => `
      <tr>
        <td>${esc(i.name)}<div class="muted small">good for NQ: ${esc(i.good)}${i.as_of ? ` · ${i.as_of}` : ""}</div></td>
        <td class="num">${i.change === null ? "—" : sign(i.change) + (i.unit === "%" ? "%" : " pts")}</td>
        <td class="num ${cls(i.z)}">${i.z === null ? "—" : sign(i.z, 1) + "σ"}</td>
      </tr>`).join("");
    return `
      <div class="card">
        <div class="layer-head">
          <h3>${esc(l.name)}${l.weight > 1 ? ` <span class="muted small">×${l.weight}</span>` : ""}</h3>
          <span class="pill ${pill}">${sign(s)}</span>
        </div>
        <div class="muted small">${esc(l.question)}</div>
        <div class="bar"><div class="mid"></div><div class="fill" style="left:${left}%;width:${width}%;background:${color}"></div></div>
        <table>
          <thead><tr><th>Input</th><th class="num">Move</th><th class="num">For NQ</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>`;
  }).join("");

  // NQ levels
  const nq = t.nq;
  $("nq-table").innerHTML = nq ? [
    ["Last", fmtNum(nq.last)],
    ["Overnight high", fmtNum(nq.overnight_high)],
    ["Overnight low", fmtNum(nq.overnight_low)],
    [`Prior session high${nq.prior_rth_date ? ` (${nq.prior_rth_date})` : ""}`, fmtNum(nq.prior_rth_high)],
    ["Prior session low", fmtNum(nq.prior_rth_low)],
    ["Prior session close", fmtNum(nq.prior_rth_close)],
  ].map(([k, v]) => `<tr><td>${k}</td><td class="num">${v}</td></tr>`).join("")
    : `<tr><td class="muted">No NQ intraday data this run.</td></tr>`;

  // FRED
  $("rates-table").innerHTML = t.rates && t.rates.length
    ? t.rates.map((x) => `<tr><td>${esc(x.name)}<div class="muted small">${x.as_of}</div></td>
        <td class="num">${fmtNum(x.value)}%</td>
        <td class="num ${cls(-(x.change_bp ?? 0))}">${sign(x.change_bp, 0)} bp</td></tr>`).join("")
    : `<tr><td class="muted">Add your FRED API key to see yields.</td></tr>`;

  // semis
  const b = t.breadth || {};
  $("breadth").textContent = b.up !== undefined
    ? `Nasdaq-100 breadth ${b.date}: ${b.up} up, ${b.down} down${b.source === "fallback" ? " (partial list)" : ""}`
    : "";
  $("semis").innerHTML = (t.semis || []).map((s) =>
    `<span class="chip"><strong>${esc(s.symbol)}</strong><span class="${cls(s.change)}">${sign(s.change)}%</span></span>`).join("");

  // warnings
  const w = t.warnings || [];
  $("warnings-card").hidden = w.length === 0;
  $("warnings").innerHTML = w.map((x) => `<li>${esc(x)}</li>`).join("");
}

function renderEvents(ev) {
  const fed = ev.fed;
  $("fed").innerHTML = fed
    ? `<p>Next FOMC: <strong>${esc(fed.next_meeting)}</strong> · market expects <strong>${esc(fed.expectation)}</strong>
       ${fed.odds_pct !== undefined ? `(${fed.odds_pct}%)` : ""}
       <span class="muted small">${esc(fed.source || "")}${fed.as_of ? `, as of ${esc(fed.as_of)}` : ""}</span></p>`
    : "";
  const now = new Date();
  const upcoming = (ev.events || [])
    .map((e) => ({ ...e, at: etToDate(e.date, e.time_et) }))
    .filter((e) => e.at.getTime() > now.getTime() - 6 * 3600000)
    .sort((a, b) => a.at - b.at)
    .slice(0, 10);
  $("events-table").innerHTML = upcoming.length
    ? `<thead><tr><th>When (your time)</th><th>Event</th></tr></thead>` + upcoming.map((e) =>
        `<tr><td>${fmtDay(e.at)} ${fmtTime(e.at)}<div class="muted small">${e.time_et} New York</div></td>
         <td>${esc(e.name)}${e.impact === "high" ? ' <span class="neg small">high impact</span>' : ""}</td></tr>`).join("")
    : `<tr><td class="muted">No upcoming events. Fill in data/events.json.</td></tr>`;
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
    renderToday(await loadJSON("data/today.json"));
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
