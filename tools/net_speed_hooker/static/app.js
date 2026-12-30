const STATE = {
  page: "monitor",
  subview: "graph",
  paused: false,
  windowSec: 300,
  startPct: 0.0,
  endPct: 1.0,
  scope: "all",
  minBytes: 0,
  yScaleMax: 0,
  filterApp: "",
  filterHost: "",
  filterProto: "",
  filterCountry: "",
  expand: { apps: false, hosts: false, protos: false, countries: false },
  settings: { theme: "dark", unit: "MB/s", geo_enabled: true, dns_enabled: true, alert_new_app: true, alert_spike_mbs: 25 },
  lastData: null,
  hoverIdx: -1,
  calYear: new Date().getFullYear(),
  calMonth: new Date().getMonth(),
  calDate: new Date().toISOString().slice(0, 10),
  calDatesMap: {},
};

const THEMES = ["dark", "light", "cyber"];

function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}

function fmtBytes(b, isSpeed = false, unitOverride = null) {
  const unit = unitOverride || STATE.settings.unit || "MB/s";
  const isBits = isSpeed && unit.toLowerCase().includes("bps");
  const suffix = isSpeed && !isBits ? "/s" : "";
  if (!b || b <= 0) return `0 ${isBits ? "bps" : "B"}${suffix}`;
  const base = isBits ? 1000 : 1024;
  const val = isBits ? b * 8 : b;
  const names = isBits ? ["bps", "Kbps", "Mbps", "Gbps", "Tbps"] : ["B", "KB", "MB", "GB", "TB"];
  const i = Math.min(Math.floor(Math.log(val) / Math.log(base)), names.length - 1);
  const num = val / Math.pow(base, Math.max(0, i));
  return `${num >= 100 ? num.toFixed(0) : num >= 10 ? num.toFixed(1) : num.toFixed(2)} ${names[Math.max(0, i)]}${suffix}`;
}

function fmtClock(ts) {
  return new Date(ts * 1000).toLocaleTimeString([], {
    hour12: false, hour: "2-digit", minute: "2-digit", second: "2-digit"
  });
}

function countryFlag(code) {
  if (!code || code === "LAN") return "🏠";
  if (code === "UNK" || code.length !== 2) return "🌐";
  const base = 0x1F1E6;
  return String.fromCodePoint(base + code.charCodeAt(0) - 65, base + code.charCodeAt(1) - 65);
}

function avatarColor(str) {
  let h = 0;
  for (let i = 0; i < str.length; i++) h = (h * 31 + str.charCodeAt(i)) >>> 0;
  const palette = ["#4f8cff", "#e056fd", "#20bf6b", "#fa8231", "#eb3b5a", "#0fb9b1", "#8854d0", "#3867d6", "#f7b731"];
  return palette[h % palette.length];
}

function appGlyph(name) {
  const n = name.toLowerCase();
  if (n.includes("chrome")) return "C";
  if (n.includes("firefox")) return "F";
  if (n.includes("edge")) return "E";
  if (n.includes("spotify")) return "♪";
  if (n.includes("telegram")) return "✈";
  if (n.includes("discord")) return "D";
  if (n.includes("system")) return "S";
  if (n.includes("python")) return "Py";
  return (name[0] || "?").toUpperCase();
}

// ── Monotone Cubic Spline (smooth GlassWire curves, zero overshoot) ──────────
function buildMonotonePath(ctx, pts, baselineY) {
  const n = pts.length;
  if (n === 0) return;
  if (n === 1) {
    ctx.beginPath();
    ctx.moveTo(pts[0].x, baselineY);
    ctx.lineTo(pts[0].x, pts[0].y);
    ctx.lineTo(pts[0].x, baselineY);
    ctx.closePath();
    return;
  }
  const dx = [], dy = [], m = [], t = new Array(n).fill(0);
  for (let i = 0; i < n - 1; i++) {
    const d = pts[i + 1].x - pts[i].x || 1e-6;
    dx.push(d);
    dy.push(pts[i + 1].y - pts[i].y);
    m.push(dy[i] / d);
  }
  t[0] = m[0];
  t[n - 1] = m[n - 2];
  for (let i = 1; i < n - 1; i++) {
    t[i] = m[i - 1] * m[i] <= 0 ? 0 : (m[i - 1] + m[i]) * 0.5;
  }
  for (let i = 0; i < n - 1; i++) {
    if (Math.abs(m[i]) < 1e-9) { t[i] = 0; t[i + 1] = 0; continue; }
    const a = t[i] / m[i], b = t[i + 1] / m[i];
    const s = a * a + b * b;
    if (s > 9) {
      const k = 3 / Math.sqrt(s);
      t[i] = k * a * m[i];
      t[i + 1] = k * b * m[i];
    }
  }
  ctx.beginPath();
  ctx.moveTo(pts[0].x, baselineY);
  ctx.lineTo(pts[0].x, pts[0].y);
  for (let i = 0; i < n - 1; i++) {
    const d = dx[i];
    ctx.bezierCurveTo(
      pts[i].x + d / 3, pts[i].y + t[i] * d / 3,
      pts[i + 1].x - d / 3, pts[i + 1].y - t[i + 1] * d / 3,
      pts[i + 1].x, pts[i + 1].y
    );
  }
  ctx.lineTo(pts[n - 1].x, baselineY);
  ctx.closePath();
}

function drawSplineChart(canvas, timeline, opts = {}) {
  const rect = canvas.getBoundingClientRect();
  if (rect.width < 10 || rect.height < 10) return null;
  const dpr = window.devicePixelRatio || 1;
  const w = Math.round(rect.width), h = Math.round(rect.height);
  if (canvas.width !== w * dpr || canvas.height !== h * dpr) {
    canvas.width = w * dpr;
    canvas.height = h * dpr;
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  if (!timeline || timeline.length < 2) return null;

  let maxVal = opts.fixedMax || 0;
  if (!maxVal) {
    for (const p of timeline) maxVal = Math.max(maxVal, p.dl, p.ul);
    maxVal = Math.max(maxVal * 1.18, 10240);
  }

  const topPad = opts.mini ? 4 : 28;
  const plotH = h - topPad;

  if (!opts.mini) {
    ctx.strokeStyle = cssVar("--border");
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, topPad);
    ctx.lineTo(w, topPad);
    ctx.stroke();
  }

  const dlPts = timeline.map((p, i) => ({
    x: (i / (timeline.length - 1)) * w,
    y: h - Math.min(1, p.dl / maxVal) * plotH,
  }));
  const ulPts = timeline.map((p, i) => ({
    x: (i / (timeline.length - 1)) * w,
    y: h - Math.min(1, p.ul / maxVal) * plotH,
  }));

  const gDl = ctx.createLinearGradient(0, topPad, 0, h);
  gDl.addColorStop(0, cssVar("--dl-fill-top"));
  gDl.addColorStop(1, cssVar("--dl-fill-bot"));
  buildMonotonePath(ctx, dlPts, h);
  ctx.fillStyle = gDl;
  ctx.fill();

  const gUl = ctx.createLinearGradient(0, topPad, 0, h);
  gUl.addColorStop(0, cssVar("--ul-fill-top"));
  gUl.addColorStop(1, cssVar("--ul-fill-bot"));
  buildMonotonePath(ctx, ulPts, h);
  ctx.fillStyle = gUl;
  ctx.fill();

  if (!opts.mini) {
    ctx.lineWidth = 1.6;
    ctx.strokeStyle = cssVar("--dl");
    ctx.beginPath();
    dlPts.forEach((p, i) => (i === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)));
    ctx.stroke();

    ctx.strokeStyle = cssVar("--ul");
    ctx.beginPath();
    ulPts.forEach((p, i) => (i === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)));
    ctx.stroke();
  }

  if (!opts.mini && opts.hoverIdx >= 0 && opts.hoverIdx < timeline.length) {
    const dp = dlPts[opts.hoverIdx];
    const up = ulPts[opts.hoverIdx];
    ctx.strokeStyle = "rgba(255,255,255,0.4)";
    ctx.setLineDash([4, 4]);
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(dp.x, topPad);
    ctx.lineTo(dp.x, h);
    ctx.stroke();
    ctx.setLineDash([]);
    [[dp, cssVar("--dl")], [up, cssVar("--ul")]].forEach(([pt, col]) => {
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 4.5, 0, Math.PI * 2);
      ctx.fillStyle = col;
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = "#fff";
      ctx.stroke();
    });
  }

  return { maxVal, dlPts, ulPts };
}

function renderGraphs() {
  const data = STATE.lastData;
  if (!data) return;
  const tl = data.timeline || [];
  const i0 = Math.floor(STATE.startPct * Math.max(0, tl.length - 1));
  const i1 = Math.max(i0 + 2, Math.ceil(STATE.endPct * tl.length));
  const sliced = tl.slice(i0, i1);

  if (STATE.page === "monitor" && STATE.subview === "graph") {
    const meta = drawSplineChart(document.getElementById("mainGraph"), sliced, {
      fixedMax: STATE.yScaleMax || 0,
      hoverIdx: STATE.hoverIdx,
    });
    if (meta && STATE.yScaleMax === 0) {
      document.getElementById("yScaleSelect").options[0].textContent = `Auto (${fmtBytes(meta.maxVal, true)})`;
    }
    const axis = document.getElementById("graphAxis");
    if (sliced.length >= 2) {
      const ticks = 6;
      const html = [];
      for (let i = 0; i < ticks; i++) {
        const idx = Math.round((i / (ticks - 1)) * (sliced.length - 1));
        html.push(`<span>${fmtClock(sliced[idx].ts)}</span>`);
      }
      axis.innerHTML = html.join("");
    }
  }

  drawSplineChart(document.getElementById("miniGraph"), tl, { mini: true });
  const st = document.getElementById("scrubTimes");
  if (tl.length >= 2) {
    const marks = [0, 0.33, 0.66, 1].map(f => fmtClock(tl[Math.round(f * (tl.length - 1))].ts));
    st.innerHTML = marks.map(m => `<span>${m}</span>`).join("");
  }
}

function renderSummary(s) {
  document.getElementById("sumDlTotal").textContent = fmtBytes(s.dl_total, false);
  document.getElementById("sumDlSpeed").textContent = fmtBytes(s.dl_speed, true);
  document.getElementById("sumUlTotal").textContent = fmtBytes(s.ul_total, false);
  document.getElementById("sumUlSpeed").textContent = fmtBytes(s.ul_speed, true);
  document.getElementById("sumGrandTotal").textContent = fmtBytes(s.total, false);

  const arcLen = 163.36;
  const tot = s.total || 0;
  const dlFrac = tot > 0 ? s.dl_total / tot : 0;
  const ulFrac = tot > 0 ? s.ul_total / tot : 0;
  document.getElementById("arcDl").setAttribute("stroke-dasharray", `${(dlFrac * arcLen).toFixed(2)} ${arcLen}`);
  document.getElementById("arcDl").setAttribute("stroke-dashoffset", "0");
  document.getElementById("arcUl").setAttribute("stroke-dasharray", `${(ulFrac * arcLen).toFixed(2)} ${arcLen}`);
  document.getElementById("arcUl").setAttribute("stroke-dashoffset", `${(-(dlFrac * arcLen)).toFixed(2)}`);

  document.getElementById("wanTotal").textContent = fmtBytes(s.wan_total, false);
  document.getElementById("lanTotal").textContent = fmtBytes(s.lan_total, false);
  const maxWL = Math.max(s.wan_total, s.lan_total, 1);
  document.getElementById("wanBarDl").style.width = `${(s.wan_dl / maxWL) * 100}%`;
  document.getElementById("wanBarUl").style.width = `${(s.wan_ul / maxWL) * 100}%`;
  document.getElementById("lanBarDl").style.width = `${(s.lan_dl / maxWL) * 100}%`;
  document.getElementById("lanBarUl").style.width = `${(s.lan_ul / maxWL) * 100}%`;
}

function renderColumn(elId, countId, items, kind, blockedMap) {
  const el = document.getElementById(elId);
  document.getElementById(countId).textContent = items.length;
  if (!items.length) {
    el.innerHTML = `<div class="empty-state">No traffic in range</div>`;
    return;
  }
  const maxT = Math.max(...items.map(x => x.total), 1);
  const limit = STATE.expand[kind] ? 60 : 8;
  const shown = items.slice(0, limit);
  const rows = shown.map(it => {
    const dlW = (it.dl / maxT) * 100;
    const ulW = (it.ul / maxT) * 100;
    let lead = "", label = "", sub = "", isSel = false, clickAttr = "";
    if (kind === "apps") {
      isSel = STATE.filterApp === it.name;
      const isBlocked = it.name in blockedMap;
      lead = `<span class="app-avatar" style="background:${avatarColor(it.name)}">${esc(appGlyph(it.name))}</span>`;
      label = it.name;
      const liveSpd = (it.dl_speed + it.ul_speed) > 0 ? `${fmtBytes(it.dl_speed + it.ul_speed, true)}` : "idle";
      const blkBtn = it.name === "[SYSTEM/OTHER/VPN]" ? "" :
        `<button class="mini-block-btn ${isBlocked ? "blocked" : ""}" onclick="event.stopPropagation();toggleBlock(${esc(JSON.stringify(it.name))}, ${!isBlocked})">${isBlocked ? "BLOCKED" : "Block"}</button>`;
      sub = `<span>${liveSpd}</span>${blkBtn}`;
      clickAttr = `onclick="toggleFilter('filterApp', ${esc(JSON.stringify(it.name))})"`;
    } else if (kind === "hosts") {
      isSel = STATE.filterHost === it.host || STATE.filterHost === it.ip;
      lead = `<span class="flag-badge">${countryFlag(it.code)}</span>`;
      label = it.host || it.ip;
      sub = `<span>${esc(it.app || "")}</span><span>${esc(it.ip)}</span>`;
      clickAttr = `onclick="toggleFilter('filterHost', ${esc(JSON.stringify(it.ip))})"`;
    } else if (kind === "protos") {
      isSel = STATE.filterProto === it.name;
      label = it.name;
      sub = `<span>↓ ${fmtBytes(it.dl)}</span><span>↑ ${fmtBytes(it.ul)}</span>`;
      clickAttr = `onclick="toggleFilter('filterProto', ${esc(JSON.stringify(it.name))})"`;
    } else {
      isSel = STATE.filterCountry === it.name;
      lead = `<span class="flag-badge">${countryFlag(it.code)}</span>`;
      label = it.name;
      sub = `<span>↓ ${fmtBytes(it.dl)}</span><span>↑ ${fmtBytes(it.ul)}</span>`;
      clickAttr = `onclick="toggleFilter('filterCountry', ${esc(JSON.stringify(it.name))})"`;
    }
    return `
      <div class="col-item ${isSel ? "selected" : ""}" ${clickAttr}>
        <div class="col-item-top">
          ${lead}
          <span class="item-name" title="${esc(label)}">${esc(label)}</span>
          <span class="item-val">${fmtBytes(it.total)}</span>
        </div>
        <div class="item-bars"><div class="bar-dl" style="width:${dlW.toFixed(1)}%"></div><div class="bar-ul" style="width:${ulW.toFixed(1)}%"></div></div>
        <div class="item-sub">${sub}</div>
      </div>`;
  });
  if (items.length > 8) {
    rows.push(`<button class="more-link" onclick="STATE.expand.${kind}=!STATE.expand.${kind};renderUsage();">${STATE.expand[kind] ? "Show less" : `+${items.length - 8} more`}</button>`);
  }
  el.innerHTML = rows.join("");
}

function renderUsage() {
  const d = STATE.lastData;
  if (!d) return;
  const blk = d.blocked || {};
  renderColumn("listApps", "cntApps", d.apps || [], "apps", blk);
  renderColumn("listHosts", "cntHosts", d.hosts || [], "hosts", blk);
  renderColumn("listProtos", "cntProtos", d.protos || [], "protos", blk);
  renderColumn("listCountries", "cntCountries", d.countries || [], "countries", blk);
}

function renderFilterChips() {
  const chips = [];
  if (STATE.scope !== "all") chips.push(["scope", `Scope: ${STATE.scope.toUpperCase()}`]);
  if (STATE.filterApp) chips.push(["filterApp", `App: ${STATE.filterApp}`]);
  if (STATE.filterHost) chips.push(["filterHost", `Host: ${STATE.filterHost}`]);
  if (STATE.filterProto) chips.push(["filterProto", `Type: ${STATE.filterProto}`]);
  if (STATE.filterCountry) chips.push(["filterCountry", `Country: ${STATE.filterCountry}`]);
  document.getElementById("activeFilters").innerHTML = chips.map(([k, label]) =>
    `<span class="filter-chip" onclick="clearOneFilter('${k}')">${esc(label)} ✕</span>`
  ).join("");
}

function clearOneFilter(k) {
  if (k === "scope") {
    STATE.scope = "all";
    document.getElementById("scopeSelect").value = "all";
  } else {
    STATE[k] = "";
    if (k === "filterHost") document.getElementById("hostFilterInput").value = "";
  }
  renderFilterChips();
  pollState();
}

function toggleFilter(key, val) {
  STATE[key] = STATE[key] === val ? "" : val;
  renderFilterChips();
  pollState();
}

function updateStatus(st, unread) {
  const dot = document.getElementById("statusDot");
  const txt = document.getElementById("statusText");
  if (st.error) {
    dot.className = "brand-dot err";
    txt.textContent = "RUN AS ADMINISTRATOR";
  } else if (st.flow_active) {
    dot.className = "brand-dot";
    txt.textContent = "IPv4+IPv6 • FLOW+CONN";
  } else {
    dot.className = "brand-dot warn";
    txt.textContent = "IPv4+IPv6 • CONN MODE";
  }
  const badge = document.getElementById("alertBadge");
  if (unread > 0) {
    badge.textContent = unread > 99 ? "99+" : unread;
    badge.classList.remove("hidden");
  } else {
    badge.classList.add("hidden");
  }
}

function applyTheme(theme) {
  STATE.settings.theme = theme;
  document.documentElement.setAttribute("data-theme", theme);
  renderGraphs();
}

async function pollState() {
  if (STATE.paused && STATE.lastData) return;
  const qs = new URLSearchParams({
    window: STATE.windowSec,
    start_pct: STATE.startPct.toFixed(4),
    end_pct: STATE.endPct.toFixed(4),
    scope: STATE.scope,
    filter_app: STATE.filterApp,
    filter_host: STATE.filterHost,
    filter_proto: STATE.filterProto,
    filter_country: STATE.filterCountry,
    min_bytes: STATE.minBytes,
  });
  try {
    const res = await fetch(`/api/state?${qs}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    STATE.lastData = data;
    if (data.settings && data.settings.theme !== STATE.settings.theme) {
      STATE.settings = data.settings;
      applyTheme(data.settings.theme);
    } else if (data.settings) {
      STATE.settings = data.settings;
    }
    updateStatus(data.status, data.unread_alerts);
    if (STATE.page === "monitor") {
      renderSummary(data.summary);
      renderGraphs();
      if (STATE.subview === "usage") renderUsage();
    } else if (STATE.page === "protect") {
      renderFirewallTable();
    }
  } catch (err) {
    document.getElementById("statusDot").className = "brand-dot err";
    document.getElementById("statusText").textContent = "DISCONNECTED";
  }
}

// ── Firewall & Protect ───────────────────────────────────────────────────────
async function toggleBlock(name, block) {
  await fetch("/api/block", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, block }),
  });
  await pollState();
  if (STATE.page === "protect") loadEvents();
}

function renderFirewallTable() {
  const d = STATE.lastData;
  if (!d) return;
  const q = (document.getElementById("fwSearch").value || "").toLowerCase();
  const blk = d.blocked || {};
  const map = {};
  (d.all_time_apps || []).forEach(a => { if (a.name !== "[SYSTEM/OTHER/VPN]") map[a.name] = a.total; });
  Object.keys(blk).forEach(n => { if (!(n in map)) map[n] = 0; });
  const list = Object.entries(map)
    .filter(([n]) => !q || n.toLowerCase().includes(q))
    .sort((a, b) => (b[0] in blk) - (a[0] in blk) || b[1] - a[1]);
  document.getElementById("fwTableBody").innerHTML = list.length ? list.map(([name, tot]) => {
    const isB = name in blk;
    return `<tr>
      <td><div style="display:flex;align-items:center;gap:8px;"><span class="app-avatar" style="background:${avatarColor(name)}">${esc(appGlyph(name))}</span><b>${esc(name)}</b></div></td>
      <td>${fmtBytes(tot)}</td>
      <td>${isB ? `<span class="tag blocked">Blocked</span>` : `<span class="tag lan">Allowed</span>`}</td>
      <td style="text-align:right;"><button class="btn ${isB ? "" : "danger"}" onclick="toggleBlock(${esc(JSON.stringify(name))}, ${!isB})">${isB ? "Unblock" : "Block"}</button></td>
    </tr>`;
  }).join("") : `<tr><td colspan="4" class="empty-state">No apps found</td></tr>`;
}

async function loadEvents() {
  const res = await fetch("/api/events");
  const data = await res.json();
  document.getElementById("alertsTableBody").innerHTML = data.items.length ? data.items.map(e => `
    <tr style="${e.is_read ? "" : "font-weight:700;"}">
      <td style="white-space:nowrap;color:var(--text-muted);">${new Date(e.ts * 1000).toLocaleString()}</td>
      <td><span class="tag ${esc(e.severity)}">${esc(e.type)}</span></td>
      <td>${esc(e.app)}</td>
      <td>${esc(e.detail)}</td>
    </tr>`).join("") : `<tr><td colspan="4" class="empty-state">No alerts logged yet</td></tr>`;
  updateStatus(STATE.lastData ? STATE.lastData.status : {}, data.unread);
}

// ── Connections Scanner ──────────────────────────────────────────────────────
async function loadConnections() {
  const res = await fetch("/api/connections");
  const data = await res.json();
  const q = (document.getElementById("connSearch").value || "").toLowerCase();
  const items = (data.items || []).filter(c =>
    !q || `${c.app} ${c.host} ${c.remote} ${c.service} ${c.country}`.toLowerCase().includes(q)
  );
  document.getElementById("connCount").textContent = `(${items.length} shown / ${data.total || 0} total)`;
  document.getElementById("connTableBody").innerHTML = items.length ? items.map(c => `
    <tr>
      <td><b>${esc(c.app)}</b></td>
      <td>${c.pid || "-"}</td>
      <td>${esc(c.proto)}</td>
      <td>${esc(c.service)}</td>
      <td style="color:var(--text-muted);">${esc(c.local)}</td>
      <td title="${esc(c.remote)}">${esc(c.host)}</td>
      <td>${countryFlag(c.code)} ${esc(c.country)}</td>
      <td>${esc(c.state)}</td>
      <td><span class="tag ${c.scope.toLowerCase()}">${c.scope}</span></td>
    </tr>`).join("") : `<tr><td colspan="9" class="empty-state">No matching connections</td></tr>`;
}

// ── Resources Tab ────────────────────────────────────────────────────────────
async function loadResources() {
  const res = await fetch("/api/resources");
  const d = await res.json();
  document.getElementById("resCpu").textContent = `${d.cpu_percent.toFixed(1)}%`;
  document.getElementById("resCpuBar").style.width = `${d.cpu_percent}%`;
  document.getElementById("resCpuSub").textContent = `${d.cpu_cores} logical cores`;
  document.getElementById("resRam").textContent = `${d.ram_percent.toFixed(1)}%`;
  document.getElementById("resRamBar").style.width = `${d.ram_percent}%`;
  document.getElementById("resRamSub").textContent = `${fmtBytes(d.ram_used)} / ${fmtBytes(d.ram_total)}`;
  document.getElementById("resDiskR").textContent = fmtBytes(d.disk_read_speed, true);
  document.getElementById("resDiskW").textContent = fmtBytes(d.disk_write_speed, true);
  document.getElementById("nicTableBody").innerHTML = (d.nics || []).map(n => `
    <tr>
      <td><b>${esc(n.name)}</b></td>
      <td><span class="tag ${n.is_up ? "lan" : "blocked"}">${n.is_up ? "UP" : "DOWN"}</span></td>
      <td style="color:var(--text-muted);font-size:11px;">${esc((n.ips || []).join(", ") || "-")}</td>
      <td>${n.speed_mbps ? `${n.speed_mbps} Mbps` : "-"}</td>
      <td style="color:var(--dl);font-weight:700;">${fmtBytes(n.dl_speed, true)}</td>
      <td style="color:var(--ul);font-weight:700;">${fmtBytes(n.ul_speed, true)}</td>
      <td>${fmtBytes(n.bytes_recv)}</td>
      <td>${fmtBytes(n.bytes_sent)}</td>
    </tr>`).join("");
}

// ── Calendar History ─────────────────────────────────────────────────────────
async function loadCalendar() {
  const res = await fetch(`/api/calendar?date=${STATE.calDate}`);
  const d = await res.json();
  STATE.calDatesMap = {};
  (d.dates || []).forEach(x => (STATE.calDatesMap[x.date] = x));
  renderCalendarGrid();
  const rows = d.usage || [];
  let tDl = 0, tUl = 0;
  rows.forEach(r => { tDl += r.dl; tUl += r.ul; });
  document.getElementById("calDayTitle").textContent = `Usage on ${STATE.calDate}`;
  document.getElementById("calDayTotals").textContent = `↓ ${fmtBytes(tDl)}  •  ↑ ${fmtBytes(tUl)}  •  Total ${fmtBytes(tDl + tUl)}`;
  document.getElementById("calTableBody").innerHTML = rows.length ? rows.map(r => `
    <tr>
      <td><b>${esc(r.name)}</b></td>
      <td style="color:var(--dl);">${fmtBytes(r.dl)}</td>
      <td style="color:var(--ul);">${fmtBytes(r.ul)}</td>
      <td><b>${fmtBytes(r.dl + r.ul)}</b></td>
    </tr>`).join("") : `<tr><td colspan="4" class="empty-state">No data recorded on ${STATE.calDate}</td></tr>`;
}

function renderCalendarGrid() {
  const y = STATE.calYear, m = STATE.calMonth;
  document.getElementById("calMonthLabel").textContent = new Date(y, m, 1).toLocaleDateString([], { month: "long", year: "numeric" });
  const firstDow = new Date(y, m, 1).getDay();
  const days = new Date(y, m + 1, 0).getDate();
  const cells = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map(d => `<div class="cal-dow">${d}</div>`);
  for (let i = 0; i < firstDow; i++) cells.push(`<div class="cal-day empty"></div>`);
  for (let day = 1; day <= days; day++) {
    const ds = `${y}-${String(m + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
    const has = ds in STATE.calDatesMap;
    const sel = ds === STATE.calDate;
    cells.push(`<button class="cal-day ${has ? "has-data" : ""} ${sel ? "selected" : ""}" onclick="STATE.calDate='${ds}';loadCalendar();">${day}${has ? `<span class="cal-dot"></span>` : ""}</button>`);
  }
  document.getElementById("calGrid").innerHTML = cells.join("");
}

// ── Settings Sync ────────────────────────────────────────────────────────────
async function loadSettingsUI() {
  const res = await fetch("/api/settings");
  const s = await res.json();
  STATE.settings = s;
  document.getElementById("setTheme").value = s.theme;
  document.getElementById("setUnit").value = s.unit;
  document.getElementById("setGeo").checked = !!s.geo_enabled;
  document.getElementById("setDns").checked = !!s.dns_enabled;
  document.getElementById("setNewApp").checked = !!s.alert_new_app;
  document.getElementById("setSpike").value = s.alert_spike_mbs ?? 25;
}

// ── Timeline Scrubber ────────────────────────────────────────────────────────
function updateScrubberUI() {
  document.getElementById("handleLeft").style.left = `${STATE.startPct * 100}%`;
  document.getElementById("handleRight").style.left = `${STATE.endPct * 100}%`;
  document.getElementById("maskLeft").style.width = `${STATE.startPct * 100}%`;
  document.getElementById("maskRight").style.width = `${(1 - STATE.endPct) * 100}%`;
  const win = document.getElementById("scrubWindow");
  win.style.left = `${STATE.startPct * 100}%`;
  win.style.width = `${(STATE.endPct - STATE.startPct) * 100}%`;
}

function initScrubber() {
  const wrap = document.getElementById("scrubberWrap");
  let mode = null, startX = 0, initStart = 0, initEnd = 1;
  const startDrag = (m, e) => { mode = m; startX = e.clientX; initStart = STATE.startPct; initEnd = STATE.endPct; e.preventDefault(); };
  document.getElementById("handleLeft").addEventListener("mousedown", e => startDrag("left", e));
  document.getElementById("handleRight").addEventListener("mousedown", e => startDrag("right", e));
  document.getElementById("scrubWindow").addEventListener("mousedown", e => startDrag("pan", e));
  window.addEventListener("mousemove", e => {
    if (!mode) return;
    const dx = (e.clientX - startX) / (wrap.getBoundingClientRect().width || 1);
    if (mode === "left") STATE.startPct = Math.max(0, Math.min(initEnd - 0.04, initStart + dx));
    else if (mode === "right") STATE.endPct = Math.min(1, Math.max(initStart + 0.04, initEnd + dx));
    else {
      const span = initEnd - initStart;
      const ns = Math.max(0, Math.min(1 - span, initStart + dx));
      STATE.startPct = ns;
      STATE.endPct = ns + span;
    }
    updateScrubberUI();
    renderGraphs();
  });
  window.addEventListener("mouseup", () => { if (mode) { mode = null; pollState(); } });
}

// ── Graph Hover Tooltip ──────────────────────────────────────────────────────
function initGraphHover() {
  const canvas = document.getElementById("mainGraph");
  const tt = document.getElementById("graphTooltip");
  canvas.addEventListener("mousemove", e => {
    const tl = STATE.lastData?.timeline || [];
    if (tl.length < 2) return;
    const i0 = Math.floor(STATE.startPct * (tl.length - 1));
    const i1 = Math.max(i0 + 2, Math.ceil(STATE.endPct * tl.length));
    const sliced = tl.slice(i0, i1);
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const idx = Math.max(0, Math.min(sliced.length - 1, Math.round((x / rect.width) * (sliced.length - 1))));
    STATE.hoverIdx = idx;
    const p = sliced[idx];
    tt.style.display = "block";
    tt.innerHTML = `
      <div style="font-weight:700;margin-bottom:4px;">${fmtClock(p.ts)}</div>
      <div class="tt-row"><span><span class="tt-dot" style="background:var(--dl)"></span>Download</span><b>${fmtBytes(p.dl, true)}</b></div>
      <div class="tt-row"><span><span class="tt-dot" style="background:var(--ul)"></span>Upload</span><b>${fmtBytes(p.ul, true)}</b></div>
      ${p.top_app ? `<div style="margin-top:4px;font-size:10.5px;opacity:0.78;">Top: ${esc(p.top_app)}</div>` : ""}`;
    tt.style.left = `${Math.min(rect.width - 175, Math.max(10, x + 14))}px`;
    tt.style.top = "36px";
    renderGraphs();
  });
  canvas.addEventListener("mouseleave", () => {
    STATE.hoverIdx = -1;
    tt.style.display = "none";
    renderGraphs();
  });
}

// ── Navigation & Events ──────────────────────────────────────────────────────
document.querySelectorAll(".nav-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    STATE.page = btn.dataset.page;
    document.querySelectorAll(".app-shell > .view-panel").forEach(p => p.classList.remove("active"));
    document.getElementById(`page-${STATE.page}`).classList.add("active");
    if (STATE.page === "monitor") pollState();
    if (STATE.page === "protect") { renderFirewallTable(); loadEvents(); }
    if (STATE.page === "connections") loadConnections();
    if (STATE.page === "resources") loadResources();
    if (STATE.page === "settings") loadSettingsUI();
  });
});

document.querySelectorAll(".seg-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".seg-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    STATE.subview = btn.dataset.subview;
    document.querySelectorAll("#page-monitor .view-panel").forEach(v => v.classList.remove("active"));
    document.getElementById(`subview-${STATE.subview}`).classList.add("active");
    document.getElementById("bottomDock").style.display = STATE.subview === "calendar" ? "none" : "block";
    if (STATE.subview === "calendar") loadCalendar();
    else { renderGraphs(); if (STATE.subview === "usage") renderUsage(); }
  });
});

document.getElementById("filterToggleBtn").addEventListener("click", () => {
  document.getElementById("filterDrawer").classList.toggle("open");
});
document.getElementById("scopeSelect").addEventListener("change", e => {
  STATE.scope = e.target.value; renderFilterChips(); pollState();
});
document.getElementById("minBytesSelect").addEventListener("change", e => {
  STATE.minBytes = Number(e.target.value) || 0; pollState();
});
document.getElementById("hostFilterInput").addEventListener("input", e => {
  STATE.filterHost = e.target.value.trim(); renderFilterChips();
});
document.getElementById("clearFiltersBtn").addEventListener("click", () => {
  STATE.scope = "all"; STATE.minBytes = 0; STATE.filterApp = ""; STATE.filterHost = ""; STATE.filterProto = ""; STATE.filterCountry = "";
  document.getElementById("scopeSelect").value = "all";
  document.getElementById("minBytesSelect").value = "0";
  document.getElementById("hostFilterInput").value = "";
  renderFilterChips();
  pollState();
});
document.getElementById("windowSelect").addEventListener("change", e => {
  STATE.windowSec = Number(e.target.value) || 300;
  STATE.startPct = 0; STATE.endPct = 1; updateScrubberUI(); pollState();
});
document.getElementById("yScaleSelect").addEventListener("change", e => {
  STATE.yScaleMax = Number(e.target.value) || 0; renderGraphs();
});
document.getElementById("pauseBtn").addEventListener("click", () => {
  STATE.paused = !STATE.paused;
  document.getElementById("pauseIcon").innerHTML = STATE.paused
    ? `<polygon points="7,5 19,12 7,19"/>`
    : `<rect x="6" y="5" width="4" height="14"/><rect x="14" y="5" width="4" height="14"/>`;
});
document.getElementById("themeBtn").addEventListener("click", async () => {
  const next = THEMES[(THEMES.indexOf(STATE.settings.theme) + 1) % THEMES.length];
  applyTheme(next);
  await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ theme: next }) });
});
document.getElementById("fwSearch").addEventListener("input", renderFirewallTable);
document.getElementById("markReadBtn").addEventListener("click", async () => {
  await fetch("/api/events/read", { method: "POST" }); loadEvents();
});
document.getElementById("clearAlertsBtn").addEventListener("click", async () => {
  await fetch("/api/events/clear", { method: "POST" }); loadEvents();
});
document.getElementById("connSearch").addEventListener("input", loadConnections);
document.getElementById("refreshConnBtn").addEventListener("click", loadConnections);
document.getElementById("calPrev").addEventListener("click", () => {
  STATE.calMonth--; if (STATE.calMonth < 0) { STATE.calMonth = 11; STATE.calYear--; } renderCalendarGrid();
});
document.getElementById("calNext").addEventListener("click", () => {
  STATE.calMonth++; if (STATE.calMonth > 11) { STATE.calMonth = 0; STATE.calYear++; } renderCalendarGrid();
});
document.getElementById("saveSettingsBtn").addEventListener("click", async () => {
  const payload = {
    theme: document.getElementById("setTheme").value,
    unit: document.getElementById("setUnit").value,
    geo_enabled: document.getElementById("setGeo").checked,
    dns_enabled: document.getElementById("setDns").checked,
    alert_new_app: document.getElementById("setNewApp").checked,
    alert_spike_mbs: Number(document.getElementById("setSpike").value) || 0,
  };
  await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  applyTheme(payload.theme);
  pollState();
});
document.getElementById("clearCacheBtn").addEventListener("click", async () => {
  await fetch("/api/cache/clear", { method: "POST" });
  alert("DNS & GeoIP caches cleared.");
});
document.getElementById("resetDbBtn").addEventListener("click", async () => {
  if (!confirm("Reset all traffic totals, timeline history, and firewall blocks?")) return;
  await fetch("/api/reset", { method: "POST" });
  pollState();
});
document.getElementById("restartBtn").addEventListener("click", async () => {
  await fetch("/api/restart", { method: "POST" });
  setTimeout(() => location.reload(), 1800);
});
document.getElementById("shutdownBtn").addEventListener("click", async () => {
  if (!confirm("Stop monitoring and exit NetGuard?")) return;
  await fetch("/api/shutdown", { method: "POST" });
  document.body.innerHTML = `<div style="display:flex;height:100vh;align-items:center;justify-content:center;font-family:sans-serif;color:#ccc;background:#111;">NetGuard stopped. You can close this window.</div>`;
});

window.addEventListener("resize", () => renderGraphs());

initScrubber();
initGraphHover();
loadSettingsUI().then(() => applyTheme(STATE.settings.theme));
pollState();
setInterval(() => {
  if (STATE.page === "monitor" || STATE.page === "protect") pollState();
  else if (STATE.page === "connections") loadConnections();
  else if (STATE.page === "resources") loadResources();
}, 1000);