const DEFAULT_FONTS = {
  body: { family: "", size: 13 },
  headings: { family: "", size: 14 },
  numbers: { family: "", size: 14 },
  tables: { family: "", size: 12 },
  nav: { family: "", size: 12.5 },
  graph: { family: "", size: 11 },
};

const FONT_TARGETS = [
  { key: "body", label: "Body & UI Text", desc: "General descriptions, settings & buttons", sample: "NetGuard network monitor interface" },
  { key: "headings", label: "Headings & Titles", desc: "Brand name, card titles & column headers", sample: "Firewall Control • Traffic Monitor" },
  { key: "numbers", label: "Numbers & Speeds", desc: "Speeds, totals, gauge & KPI values", sample: "42.3 MB  ↓ 8.64 MB/s  ↑ 218 KB/s" },
  { key: "tables", label: "Tables & Lists", desc: "Apps, hosts, connections & alerts rows", sample: "chrome.exe  HTTPS / TLS  192.168.1.1" },
  { key: "nav", label: "Navigation & Toolbar", desc: "Top tabs, Filter pill & timeframe menu", sample: "Traffic Monitor  Protect  Connections" },
  { key: "graph", label: "Graph & Tooltip", desc: "Axis timestamps, scale label & hover card", sample: "19:08:38 • Auto (2.95 MB/s)" },
];

const STATE = {
  page: "monitor",
  subview: "graph",
  paused: false,
  windowSec: 300,
  customStartDate: "",
  customEndDate: "",
  startPct: 0.0,
  endPct: 1.0,
  scope: "all",
  minBytes: 0,
  yScaleMax: 0,
  smoothMode: localStorage.getItem("ng_smooth") || "smooth",
  filterApp: "",
  filterHost: "",
  filterProto: "",
  filterCountry: "",
  expand: { apps: false, hosts: false, protos: false, countries: false },
  settings: {
    theme: "dark",
    unit: "MB/s",
    geo_enabled: true,
    dns_enabled: true,
    alert_new_app: true,
    alert_spike_mbs: 25,
    time_format: "24h",
    fonts: structuredClone(DEFAULT_FONTS),
  },
  systemFonts: [],
  lastData: null,
  hoverIdx: -1,
  // Graph drag-selection state
  selDragging: false,
  selStartPctLocal: -1,
  selEndPctLocal: -1,
  selStartTs: 0,
  selEndTs: 0,
  selSort: "total", // "total" | "dl" | "ul"
  selData: null,
  sidebarKind: "apps", // "apps" | "hosts" | "protos" | "countries"
  sidebarSort: "total",
  sidebarSearch: "",
  calYear: new Date().getFullYear(),
  calMonth: new Date().getMonth(),
  calDate: new Date().toISOString().slice(0, 10),
  calDatesMap: {},
  calBarHitboxes: [],
  resHist: { cpu: [], ram: [], diskR: [], diskW: [] },
};

const THEMES = ["dark", "light", "cyber"];
const SHARE_COLORS = ["#5aa8ff", "#d45cb0", "#34e29a", "#ffd166", "#ff7a59", "#9b87f5"];

function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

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

function is12Hour() {
  return STATE.settings?.time_format === "12h";
}

function fmtShortTime(ts) {
  return new Date(ts * 1000).toLocaleTimeString([], {
    hour12: is12Hour(), hour: "2-digit", minute: "2-digit", second: "2-digit"
  });
}

function fmtClock(ts) {
  const d = new Date(ts * 1000);
  const isLong = !!(STATE.customStartDate && STATE.customEndDate) || STATE.windowSec > 86400;
  if (isLong) {
    return d.toLocaleDateString([], { month: "short", day: "numeric" });
  }
  return d.toLocaleTimeString([], {
    hour12: is12Hour(), hour: "2-digit", minute: "2-digit", second: "2-digit"
  });
}

function fmtTooltipTime(ts) {
  const d = new Date(ts * 1000);
  const isLong = !!(STATE.customStartDate && STATE.customEndDate) || STATE.windowSec > 86400;
  if (isLong) {
    return d.toLocaleString([], {
      month: "short", day: "numeric", year: "numeric",
      hour12: is12Hour(), hour: "2-digit", minute: "2-digit"
    });
  }
  return d.toLocaleTimeString([], {
    hour12: is12Hour(), hour: "2-digit", minute: "2-digit", second: "2-digit"
  });
}

function isoDate(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

// ── Custom Frosted Glass Dropdown Component ──────────────────────────────────
const _customSelects = new Map();
let _openMenuEl = null;
let _openWrapper = null;

function closeOpenSelectMenu() {
  if (_openMenuEl) {
    _openMenuEl.remove();
    _openMenuEl = null;
  }
  if (_openWrapper) {
    _openWrapper.classList.remove("open");
    _openWrapper = null;
  }
}

document.addEventListener("mousedown", e => {
  if (!_openMenuEl) return;
  if (_openMenuEl.contains(e.target)) return;
  if (_openWrapper && _openWrapper.contains(e.target)) return;
  closeOpenSelectMenu();
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && _openMenuEl) closeOpenSelectMenu();
});
window.addEventListener("resize", closeOpenSelectMenu);

function syncCustomSelect(sel) {
  const entry = _customSelects.get(sel);
  if (!entry) return;
  const opt = sel.options[sel.selectedIndex];
  entry.labelEl.textContent = opt ? opt.textContent : "";
  if (entry.customLabel) entry.labelEl.textContent = entry.customLabel;
}

function upgradeSelect(sel, opts = {}) {
  if (!sel) return;
  if (_customSelects.has(sel)) {
    syncCustomSelect(sel);
    return;
  }

  let variant = opts.variant || "field";
  if (!opts.variant) {
    if (sel.classList.contains("pill-select")) variant = "pill";
    else if (sel.classList.contains("ghost-select")) variant = "ghost";
  }

  const wrap = document.createElement("div");
  wrap.className = `cselect ${variant}${opts.block ? " block" : ""}`;
  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.className = "cselect-trigger";
  if (sel.title) trigger.title = sel.title;
  const labelEl = document.createElement("span");
  labelEl.className = "cselect-label";
  const chev = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  chev.setAttribute("viewBox", "0 0 24 24");
  chev.classList.add("cselect-chev");
  chev.innerHTML = `<path d="M6 9l6 6 6-6"/>`;
  trigger.appendChild(labelEl);
  trigger.appendChild(chev);
  wrap.appendChild(trigger);

  sel.classList.add("cselect-native");
  sel.parentNode.insertBefore(wrap, sel.nextSibling);

  const entry = { wrap, trigger, labelEl, opts, customLabel: "" };
  _customSelects.set(sel, entry);
  syncCustomSelect(sel);

  trigger.addEventListener("click", e => {
    e.stopPropagation();
    if (_openWrapper === wrap) {
      closeOpenSelectMenu();
      return;
    }
    closeOpenSelectMenu();

    const menu = document.createElement("div");
    menu.className = "cselect-menu";

    const allOpts = [...sel.options];
    let searchEl = null;
    if (allOpts.length > 10 || opts.searchable) {
      searchEl = document.createElement("input");
      searchEl.type = "text";
      searchEl.className = "cselect-search";
      searchEl.placeholder = "Search...";
      menu.appendChild(searchEl);
    }

    const listEl = document.createElement("div");
    listEl.className = "cselect-options";
    menu.appendChild(listEl);

    const renderOpts = (query = "") => {
      const q = query.trim().toLowerCase();
      const filtered = allOpts.filter(o => !q || o.textContent.toLowerCase().includes(q));
      if (!filtered.length) {
        listEl.innerHTML = `<div class="cselect-empty">No matches</div>`;
        return;
      }
      listEl.innerHTML = "";
      filtered.forEach(o => {
        const btn = document.createElement("button");
        btn.type = "button";
        const isActive = sel.value === o.value;
        btn.className = `cselect-opt${isActive ? " active" : ""}`;
        if (opts.fontPreview && o.value) {
          btn.style.fontFamily = `"${o.value}", "Segoe UI", sans-serif`;
        }
        const txt = document.createElement("span");
        txt.textContent = o.textContent;
        btn.appendChild(txt);
        if (isActive) {
          const chk = document.createElement("span");
          chk.className = "cselect-check";
          chk.textContent = "✓";
          btn.appendChild(chk);
        }
        btn.addEventListener("click", ev => {
          ev.stopPropagation();
          entry.customLabel = "";
          const changed = sel.value !== o.value;
          sel.value = o.value;
          syncCustomSelect(sel);
          closeOpenSelectMenu();
          if (changed || opts.fireOnSame) {
            sel.dispatchEvent(new Event("change", { bubbles: true }));
          }
        });
        listEl.appendChild(btn);
      });
    };

    renderOpts("");
    if (searchEl) {
      searchEl.addEventListener("input", () => renderOpts(searchEl.value));
    }

    document.body.appendChild(menu);
    const rect = trigger.getBoundingClientRect();
    const minW = Math.max(rect.width, opts.minWidth || 168);
    menu.style.minWidth = `${minW}px`;

    const menuRect = menu.getBoundingClientRect();
    let left = rect.left;
    if (left + menuRect.width > window.innerWidth - 10) {
      left = Math.max(10, window.innerWidth - menuRect.width - 10);
    }
    const spaceBelow = window.innerHeight - rect.bottom - 12;
    let top = rect.bottom + 6;
    if (spaceBelow < Math.min(240, menuRect.height) && rect.top > spaceBelow) {
      menu.classList.add("up");
      top = Math.max(10, rect.top - menuRect.height - 6);
    }
    menu.style.left = `${left}px`;
    menu.style.top = `${top}px`;

    _openMenuEl = menu;
    _openWrapper = wrap;
    wrap.classList.add("open");
    requestAnimationFrame(() => {
      menu.classList.add("show");
      const activeBtn = listEl.querySelector(".cselect-opt.active");
      if (activeBtn) activeBtn.scrollIntoView({ block: "nearest" });
      if (searchEl) searchEl.focus();
    });
  });
}

function upgradeAllSelects() {
  upgradeSelect(document.getElementById("windowSelect"), { variant: "pill", minWidth: 185, fireOnSame: true });
  upgradeSelect(document.getElementById("yScaleSelect"), { variant: "ghost", minWidth: 140 });
  upgradeSelect(document.getElementById("smoothSelect"), { variant: "ghost", minWidth: 120 });
  upgradeSelect(document.getElementById("gsKindSelect"), { variant: "field", minWidth: 125 });
  upgradeSelect(document.getElementById("scopeSelect"), { variant: "field", minWidth: 96 });
  upgradeSelect(document.getElementById("gsSortSelect"), { variant: "field", minWidth: 96 });
  upgradeSelect(document.getElementById("minBytesSelect"), { variant: "field", minWidth: 105 });
  upgradeSelect(document.getElementById("setTheme"), { variant: "field", minWidth: 215 });
  upgradeSelect(document.getElementById("setUnit"), { variant: "field", minWidth: 165 });
  upgradeSelect(document.getElementById("setTimeFormat"), { variant: "field", minWidth: 180 });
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
  if (n.includes("qbittorrent")) return "qB";
  return (name[0] || "?").toUpperCase();
}

const _iconMissSet = new Set();

function renderAppIcon(name, sm = false) {
  const cls = sm ? "app-icon-wrap sm" : "app-icon-wrap";
  const fb = `<span class="app-avatar-fb">${esc(appGlyph(name))}</span>`;
  if (!name || name === "[SYSTEM/OTHER/VPN]" || _iconMissSet.has(name)) {
    return `<span class="${cls}" style="--av:${avatarColor(name || "?")}">${fb}</span>`;
  }
  const src = `/api/icon?name=${encodeURIComponent(name)}`;
  return `<span class="${cls}" style="--av:${avatarColor(name)}">${fb}<img class="app-real-icon" src="${src}" alt="" loading="lazy" onload="this.parentElement.classList.add('has-img')" onerror="_iconMissSet.add(${esc(JSON.stringify(name))});this.remove();" /></span>`;
}

// ── System Font Application & Picker UI ──────────────────────────────────────
function applyFonts(fontsObj) {
  const f = fontsObj || STATE.settings.fonts || DEFAULT_FONTS;
  const root = document.documentElement.style;
  for (const t of FONT_TARGETS) {
    const cfg = f[t.key] || DEFAULT_FONTS[t.key];
    if (cfg.family) {
      root.setProperty(`--font-${t.key}`, `"${cfg.family}", "Segoe UI", system-ui, sans-serif`);
    } else {
      root.setProperty(`--font-${t.key}`, `var(--font-default)`);
    }
    const sz = clamp(Number(cfg.size) || DEFAULT_FONTS[t.key].size, 9, 28);
    root.setProperty(`--size-${t.key}`, `${sz}px`);
  }
}

function renderFontControls() {
  const grid = document.getElementById("fontControlsGrid");
  const cur = STATE.settings.fonts || DEFAULT_FONTS;
  const optionsHtml = [`<option value="">System Default (Segoe UI)</option>`]
    .concat(STATE.systemFonts.map(fn => `<option value="${esc(fn)}">${esc(fn)}</option>`))
    .join("");

  grid.innerHTML = FONT_TARGETS.map(t => {
    const cfg = cur[t.key] || DEFAULT_FONTS[t.key];
    return `
      <div class="font-item">
        <div class="font-item-head">
          <div>
            <div class="font-item-title">${esc(t.label)}</div>
            <div class="font-item-desc">${esc(t.desc)}</div>
          </div>
        </div>
        <div class="font-item-controls">
          <select class="filter-input" data-font-key="${t.key}">${optionsHtml}</select>
          <input type="number" class="filter-input font-size-input" data-font-size="${t.key}" min="9" max="28" step="0.5" value="${cfg.size ?? DEFAULT_FONTS[t.key].size}" title="Font size (px)" />
        </div>
        <div class="font-preview" data-font-preview="${t.key}">${esc(t.sample)}</div>
      </div>`;
  }).join("");

  FONT_TARGETS.forEach(t => {
    const cfg = cur[t.key] || DEFAULT_FONTS[t.key];
    const sel = grid.querySelector(`select[data-font-key="${t.key}"]`);
    const inp = grid.querySelector(`input[data-font-size="${t.key}"]`);
    const prev = grid.querySelector(`[data-font-preview="${t.key}"]`);
    if (cfg.family && ![...sel.options].some(o => o.value === cfg.family)) {
      sel.insertAdjacentHTML("beforeend", `<option value="${esc(cfg.family)}">${esc(cfg.family)}</option>`);
    }
    sel.value = cfg.family || "";
    upgradeSelect(sel, { variant: "field", block: true, searchable: true, fontPreview: true, minWidth: 230 });
    const updatePreview = () => {
      const fam = sel.value;
      const sz = clamp(Number(inp.value) || DEFAULT_FONTS[t.key].size, 9, 28);
      if (!STATE.settings.fonts) STATE.settings.fonts = structuredClone(DEFAULT_FONTS);
      STATE.settings.fonts[t.key] = { family: fam, size: sz };
      prev.style.fontFamily = fam ? `"${fam}", "Segoe UI", sans-serif` : "var(--font-default)";
      prev.style.fontSize = `${sz}px`;
      applyFonts(STATE.settings.fonts);
      syncCustomSelect(sel);
      renderGraphs();
      if (STATE.lastData && STATE.subview === "usage") renderUsageCharts(STATE.lastData);
      scheduleAutoSaveSettings();
    };
    sel.addEventListener("change", updatePreview);
    inp.addEventListener("input", updatePreview);
    prev.style.fontFamily = cfg.family ? `"${cfg.family}", "Segoe UI", sans-serif` : "var(--font-default)";
    prev.style.fontSize = `${cfg.size ?? DEFAULT_FONTS[t.key].size}px`;
  });
}

async function loadSystemFonts() {
  if (STATE.systemFonts.length > 0) {
    renderFontControls();
    return;
  }
  try {
    const res = await fetch("/api/fonts");
    const data = await res.json();
    STATE.systemFonts = data.fonts || [];
    document.getElementById("fontCountHint").textContent = `${STATE.systemFonts.length} system fonts detected • Live preview enabled`;
  } catch {
    document.getElementById("fontCountHint").textContent = "Could not enumerate system fonts";
  }
  renderFontControls();
}

// ── Gaussian Smoothing for Velvety GlassWire Hills ───────────────────────────
function smoothSeries(vals, mode) {
  if (mode === "raw" || vals.length < 3) return vals.slice();
  const radius = mode === "smooth" ? 3 : 1;
  const sigma = mode === "smooth" ? 1.85 : 0.9;
  const kernel = [];
  for (let k = -radius; k <= radius; k++) {
    kernel.push(Math.exp(-(k * k) / (2 * sigma * sigma)));
  }
  const out = new Array(vals.length);
  for (let i = 0; i < vals.length; i++) {
    let acc = 0, wAcc = 0;
    for (let k = -radius; k <= radius; k++) {
      const idx = i + k;
      if (idx >= 0 && idx < vals.length) {
        const w = kernel[k + radius];
        acc += vals[idx] * w;
        wAcc += w;
      }
    }
    out[i] = wAcc > 0 ? acc / wAcc : vals[i];
  }
  return out;
}

// ── Monotone Cubic Spline (shared, strictly clamped inside plot) ─────────────
function computeTangents(pts) {
  const n = pts.length;
  const dx = [], m = [], t = new Array(n).fill(0);
  for (let i = 0; i < n - 1; i++) {
    const d = pts[i + 1].x - pts[i].x || 1e-6;
    dx.push(d);
    m.push((pts[i + 1].y - pts[i].y) / d);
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
  return { dx, t };
}

function traceSmoothCurve(ctx, pts, closeToY = null, minY = 0, maxY = Infinity) {
  const n = pts.length;
  if (n === 0) return;
  ctx.beginPath();
  if (n === 1) {
    if (closeToY !== null) {
      ctx.moveTo(pts[0].x, closeToY);
      ctx.lineTo(pts[0].x, pts[0].y);
      ctx.lineTo(pts[0].x, closeToY);
      ctx.closePath();
    } else {
      ctx.moveTo(pts[0].x, pts[0].y);
    }
    return;
  }
  const { dx, t } = computeTangents(pts);
  if (closeToY !== null) {
    ctx.moveTo(pts[0].x, closeToY);
    ctx.lineTo(pts[0].x, clamp(pts[0].y, minY, maxY));
  } else {
    ctx.moveTo(pts[0].x, clamp(pts[0].y, minY, maxY));
  }
  for (let i = 0; i < n - 1; i++) {
    const d = dx[i];
    ctx.bezierCurveTo(
      pts[i].x + d / 3, clamp(pts[i].y + (t[i] * d) / 3, minY, maxY),
      pts[i + 1].x - d / 3, clamp(pts[i + 1].y - (t[i + 1] * d) / 3, minY, maxY),
      pts[i + 1].x, clamp(pts[i + 1].y, minY, maxY)
    );
  }
  if (closeToY !== null) {
    ctx.lineTo(pts[n - 1].x, closeToY);
    ctx.closePath();
  }
}

// ── Offscreen Wave Cache & requestAnimationFrame Render Batcher ──────────────
const _waveCaches = new WeakMap();
let _rafPending = false;
let _rafWaveDirty = false;
let _waveEpoch = 0;
let _lastAxisSig = "";
let _lastScrubSig = "";

function makeOffscreen(bw, bh) {
  if (typeof OffscreenCanvas !== "undefined") {
    return new OffscreenCanvas(bw, bh);
  }
  const c = document.createElement("canvas");
  c.width = bw;
  c.height = bh;
  return c;
}

function setupHiDPI(canvas) {
  const host = canvas.parentElement || canvas;
  const rect = host.getBoundingClientRect();
  if (rect.width < 8 || rect.height < 8) return null;
  const dpr = window.devicePixelRatio || 1;
  const w = Math.floor(rect.width), h = Math.floor(rect.height);
  const bw = Math.round(w * dpr), bh = Math.round(h * dpr);
  if (canvas.width !== bw || canvas.height !== bh) {
    canvas.width = bw;
    canvas.height = bh;
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  return { ctx, w, h, dpr, bw, bh };
}

function computeWaveKey(timeline, w, h, dpr, smoothMode, fixedMax, mini) {
  const n = timeline.length;
  const p0 = timeline[0];
  const p1 = timeline[n - 1];
  const pm = timeline[n >> 1];
  const theme = document.documentElement.getAttribute("data-theme") || "dark";
  return `${_waveEpoch}|${theme}|${mini ? 1 : 0}|${smoothMode}|${fixedMax}|${w}x${h}@${dpr}|${n}|${p0.ts}:${p0.dl}:${p0.ul}|${pm.ts}:${pm.dl}:${pm.ul}|${p1.ts}:${p1.dl}:${p1.ul}`;
}

// ── Velvety Borderless GlassWire Waves (Offscreen Cached) ────────────────────
function drawSplineChart(canvas, timeline, opts = {}) {
  const surface = setupHiDPI(canvas);
  if (!surface || !timeline || timeline.length < 2) return null;
  const { ctx, w, h, dpr, bw, bh } = surface;

  const smoothMode = opts.mini ? "smooth" : (STATE.smoothMode || "smooth");
  const fixedMax = opts.fixedMax || 0;
  const topPad = opts.mini ? 4 : 36;
  const plotH = Math.max(10, h - topPad);

  const key = computeWaveKey(timeline, w, h, dpr, smoothMode, fixedMax, opts.mini);
  let cache = _waveCaches.get(canvas);

  if (!cache || cache.key !== key || opts.forceRebuild) {
    const dlVals = smoothSeries(timeline.map(p => p.dl), smoothMode);
    const ulVals = smoothSeries(timeline.map(p => p.ul), smoothMode);

    let maxVal = fixedMax;
    if (!maxVal) {
      for (let i = 0; i < timeline.length; i++) {
        maxVal = Math.max(maxVal, dlVals[i], ulVals[i]);
      }
      maxVal = Math.max(maxVal * 1.24, 10240);
    }

    const dlPts = dlVals.map((v, i) => ({
      x: (i / (timeline.length - 1)) * w,
      y: h - clamp(v / maxVal, 0, 1) * plotH,
    }));
    const ulPts = ulVals.map((v, i) => ({
      x: (i / (timeline.length - 1)) * w,
      y: h - clamp(v / maxVal, 0, 1) * plotH,
    }));

    const off = cache && cache.off.width === bw && cache.off.height === bh
      ? cache.off
      : makeOffscreen(bw, bh);
    const octx = off.getContext("2d");
    octx.setTransform(dpr, 0, 0, dpr, 0, 0);
    octx.clearRect(0, 0, w, h);

    octx.save();
    octx.beginPath();
    octx.rect(0, topPad - 2, w, h - topPad + 2);
    octx.clip();

    const gDl = octx.createLinearGradient(0, topPad, 0, h);
    gDl.addColorStop(0, cssVar("--dl-fill-top"));
    gDl.addColorStop(1, cssVar("--dl-fill-bot"));
    traceSmoothCurve(octx, dlPts, h, topPad, h);
    octx.fillStyle = gDl;
    octx.fill();

    const gUl = octx.createLinearGradient(0, topPad, 0, h);
    gUl.addColorStop(0, cssVar("--ul-fill-top"));
    gUl.addColorStop(1, cssVar("--ul-fill-bot"));
    traceSmoothCurve(octx, ulPts, h, topPad, h);
    octx.fillStyle = gUl;
    octx.fill();

    if (!opts.mini) {
      octx.lineJoin = "round";
      octx.lineCap = "round";
      octx.globalAlpha = 0.28;
      octx.lineWidth = 1;
      octx.strokeStyle = cssVar("--dl");
      traceSmoothCurve(octx, dlPts, null, topPad, h);
      octx.stroke();

      octx.strokeStyle = cssVar("--ul");
      traceSmoothCurve(octx, ulPts, null, topPad, h);
      octx.stroke();
      octx.globalAlpha = 1;
    }
    octx.restore();

    cache = { key, off, maxVal, dlPts, ulPts };
    _waveCaches.set(canvas, cache);
  }

  // Blit cached wave layer in a single GPU-accelerated composite pass
  ctx.drawImage(cache.off, 0, 0, w, h);

  // Drag-selection spotlight region (overlay pass only — no spline recompute)
  if (!opts.mini && STATE.selStartPctLocal >= 0 && STATE.selEndPctLocal >= 0) {
    const p0 = clamp(Math.min(STATE.selStartPctLocal, STATE.selEndPctLocal), 0, 1);
    const p1 = clamp(Math.max(STATE.selStartPctLocal, STATE.selEndPctLocal), 0, 1);
    const sx0 = p0 * w;
    const sx1 = p1 * w;
    if (sx1 - sx0 >= 4) {
      ctx.fillStyle = "rgba(8, 6, 26, 0.36)";
      ctx.fillRect(0, topPad, sx0, plotH);
      ctx.fillRect(sx1, topPad, w - sx1, plotH);

      ctx.fillStyle = "rgba(124, 182, 255, 0.11)";
      ctx.fillRect(sx0, topPad, sx1 - sx0, plotH);

      ctx.strokeStyle = cssVar("--accent");
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(sx0, topPad); ctx.lineTo(sx0, h);
      ctx.moveTo(sx1, topPad); ctx.lineTo(sx1, h);
      ctx.stroke();
    }
  }

  // Soft hover spotlight band + dual-ring active dots (overlay pass only)
  if (!opts.mini && !STATE.selDragging && opts.hoverIdx >= 0 && opts.hoverIdx < cache.dlPts.length) {
    const dp = cache.dlPts[opts.hoverIdx];
    const up = cache.ulPts[opts.hoverIdx];
    const hx = dp.x;

    const bandW = Math.max(20, Math.min(38, (w / timeline.length) * 1.8));
    const bandGrad = ctx.createLinearGradient(hx - bandW / 2, 0, hx + bandW / 2, 0);
    bandGrad.addColorStop(0, "rgba(255,255,255,0)");
    bandGrad.addColorStop(0.5, cssVar("--hover-band"));
    bandGrad.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = bandGrad;
    ctx.fillRect(hx - bandW / 2, topPad, bandW, plotH);

    const lineGrad = ctx.createLinearGradient(0, topPad, 0, h);
    lineGrad.addColorStop(0, "rgba(255,255,255,0)");
    lineGrad.addColorStop(0.35, cssVar("--hover-line"));
    lineGrad.addColorStop(1, cssVar("--hover-line"));
    ctx.strokeStyle = lineGrad;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(hx, topPad);
    ctx.lineTo(hx, h);
    ctx.stroke();

    [[dp, cssVar("--dl")], [up, cssVar("--ul")]].forEach(([pt, col]) => {
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 9, 0, Math.PI * 2);
      ctx.fillStyle = col;
      ctx.globalAlpha = 0.24;
      ctx.fill();
      ctx.globalAlpha = 1;

      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 4.2, 0, Math.PI * 2);
      ctx.fillStyle = col;
      ctx.fill();
      ctx.lineWidth = 1.8;
      ctx.strokeStyle = "#fff";
      ctx.stroke();
    });
  }

  return { maxVal: cache.maxVal, dlPts: cache.dlPts, ulPts: cache.ulPts };
}

function flushRenderGraphs() {
  const rebuildWave = _rafWaveDirty;
  _rafPending = false;
  _rafWaveDirty = false;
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
      forceRebuild: rebuildWave,
    });
    if (rebuildWave) {
      if (meta && STATE.yScaleMax === 0) {
        const ySel = document.getElementById("yScaleSelect");
        const nextLbl = `${fmtBytes(meta.maxVal, true)}`;
        if (ySel.options[0].textContent !== nextLbl) {
          ySel.options[0].textContent = nextLbl;
          syncCustomSelect(ySel);
        }
      }
      if (sliced.length >= 2) {
        const ticks = window.innerWidth < 560 ? 4 : 6;
        const axisSig = `${ticks}|${sliced[0].ts}|${sliced[sliced.length - 1].ts}|${is12Hour()}|${STATE.windowSec}`;
        if (axisSig !== _lastAxisSig) {
          _lastAxisSig = axisSig;
          const html = [];
          for (let i = 0; i < ticks; i++) {
            const idx = Math.round((i / (ticks - 1)) * (sliced.length - 1));
            html.push(`<span>${fmtClock(sliced[idx].ts)}</span>`);
          }
          document.getElementById("graphAxis").innerHTML = html.join("");
        }
      }
    }
  }

  if (rebuildWave) {
    drawSplineChart(document.getElementById("miniGraph"), tl, { mini: true, forceRebuild: false });
    if (tl.length >= 2) {
      const scrubSig = `${tl[0].ts}|${tl[tl.length - 1].ts}|${is12Hour()}|${STATE.windowSec}`;
      if (scrubSig !== _lastScrubSig) {
        _lastScrubSig = scrubSig;
        const marks = [0, 0.33, 0.66, 1].map(f => fmtClock(tl[Math.round(f * (tl.length - 1))].ts));
        document.getElementById("scrubTimes").innerHTML = marks.map(m => `<span>${m}</span>`).join("");
      }
    }
  }
}

function renderGraphs(waveDirty = true) {
  if (waveDirty) {
    _rafWaveDirty = true;
    _waveEpoch++;
  }
  if (_rafPending) return;
  _rafPending = true;
  requestAnimationFrame(flushRenderGraphs);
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

// ── Usage Charts ─────────────────────────────────────────────────────────────
function renderUsageCharts(d) {
  const s = d.summary;
  const tot = s.total || 0;
  const circ = 2 * Math.PI * 58;
  const dlFrac = tot > 0 ? s.dl_total / tot : 0;
  const ulFrac = tot > 0 ? s.ul_total / tot : 0;

  document.getElementById("usageDonutDl").setAttribute("stroke-dasharray", `${(dlFrac * circ).toFixed(2)} ${circ.toFixed(2)}`);
  document.getElementById("usageDonutDl").setAttribute("stroke-dashoffset", "0");
  document.getElementById("usageDonutUl").setAttribute("stroke-dasharray", `${(ulFrac * circ).toFixed(2)} ${circ.toFixed(2)}`);
  document.getElementById("usageDonutUl").setAttribute("stroke-dashoffset", `${(-(dlFrac * circ)).toFixed(2)}`);
  document.getElementById("usageDonutTotal").textContent = fmtBytes(tot);
  document.getElementById("usageInVal").textContent = fmtBytes(s.dl_total);
  document.getElementById("usageOutVal").textContent = fmtBytes(s.ul_total);
  document.getElementById("usageInPct").textContent = `${Math.round(dlFrac * 100)}%`;
  document.getElementById("usageOutPct").textContent = `${Math.round(ulFrac * 100)}%`;

  const canvas = document.getElementById("usageBarChart");
  const surface = setupHiDPI(canvas);
  if (surface) {
    const { ctx, w, h } = surface;
    const maxV = Math.max(s.wan_dl, s.wan_ul, s.lan_dl, s.lan_ul, 1);
    const botPad = 20, topPad = 12;
    const plotH = Math.max(10, h - botPad - topPad);
    const barW = Math.min(24, w * 0.14);
    const groups = [
      { label: "WAN", dl: s.wan_dl, ul: s.wan_ul, cx: w * 0.28 },
      { label: "LAN", dl: s.lan_dl, ul: s.lan_ul, cx: w * 0.72 },
    ];
    ctx.strokeStyle = cssVar("--border");
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(8, h - botPad + 0.5);
    ctx.lineTo(w - 8, h - botPad + 0.5);
    ctx.stroke();

    const lblFont = cssVar("--font-graph") || "Segoe UI, sans-serif";
    groups.forEach(g => {
      [[g.dl, cssVar("--dl"), g.cx - barW - 3], [g.ul, cssVar("--ul"), g.cx + 3]].forEach(([val, col, x]) => {
        const bh = Math.max(val > 0 ? 3 : 0, (val / maxV) * plotH);
        const y = h - botPad - bh;
        ctx.fillStyle = col;
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(x, y, barW, bh, [4, 4, 0, 0]);
        else ctx.rect(x, y, barW, bh);
        ctx.fill();
      });
      ctx.fillStyle = cssVar("--text-muted");
      ctx.font = `600 11px ${lblFont}`;
      ctx.textAlign = "center";
      ctx.fillText(g.label, g.cx, h - 5);
    });
  }

  const apps = (d.apps || []).slice(0, 5);
  const appSum = apps.reduce((a, b) => a + b.total, 0) || 1;
  document.getElementById("usageTopShare").innerHTML = apps.length
    ? apps.map((a, i) => `<div style="width:${((a.total / appSum) * 100).toFixed(1)}%;background:${SHARE_COLORS[i % SHARE_COLORS.length]};"></div>`).join("")
    : "";
  document.getElementById("usageShareLegend").innerHTML = apps.length
    ? apps.map((a, i) => `
      <div class="share-legend-row">
        <span class="share-legend-name"><i class="share-dot" style="background:${SHARE_COLORS[i % SHARE_COLORS.length]}"></i>${esc(a.name)}</span>
        <b>${Math.round((a.total / appSum) * 100)}%</b>
      </div>`).join("")
    : `<span style="color:var(--text-dim);">No active apps</span>`;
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
      lead = renderAppIcon(it.name);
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
  renderUsageCharts(d);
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
    syncCustomSelect(document.getElementById("scopeSelect"));
  } else {
    STATE[k] = "";
  }
  renderFilterChips();
  renderGraphSidebar();
  pollState();
}

function toggleFilter(key, val) {
  STATE[key] = STATE[key] === val ? "" : val;
  renderFilterChips();
  renderGraphSidebar();
  pollState();
}

function updateStatus(st, unread) {
  const dot = document.getElementById("statusDot");
  const txt = document.getElementById("statusText");
  const eng = st.capture_engine === "rust_windivert"
    ? "RUST RING"
    : (st.capture_engine === "rust_parser" ? "RUST PARSE" : "IPv4+IPv6");
  if (st.error) {
    dot.className = "brand-dot err";
    txt.textContent = "RUN AS ADMINISTRATOR";
  } else if (st.flow_active) {
    dot.className = "brand-dot";
    txt.textContent = `${eng} • FLOW+CONN`;
  } else {
    dot.className = "brand-dot warn";
    txt.textContent = `${eng} • CONN MODE`;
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
  if (STATE.page === "monitor" && STATE.subview === "usage" && STATE.lastData) renderUsageCharts(STATE.lastData);
  if (STATE.page === "monitor" && STATE.subview === "calendar") renderCalBarChart();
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
  if (STATE.customStartDate && STATE.customEndDate) {
    qs.set("start_date", STATE.customStartDate);
    qs.set("end_date", STATE.customEndDate);
  }
  try {
    const res = await fetch(`/api/state?${qs}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    STATE.lastData = data;
    if (data.settings) {
      STATE.settings = data.settings;
      if (data.settings.theme !== document.documentElement.getAttribute("data-theme")) {
        applyTheme(data.settings.theme);
      }
      if (data.settings.fonts) applyFonts(data.settings.fonts);
    }
    updateStatus(data.status, data.unread_alerts);
    if (STATE.page === "monitor") {
      renderSummary(data.summary);
      renderGraphs();
      if (STATE.subview === "graph") renderGraphSidebar();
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
      <td><div class="fw-app-cell">${renderAppIcon(name)}<b class="fw-app-name" title="${esc(name)}">${esc(name)}</b></div></td>
      <td class="nowrap">${fmtBytes(tot)}</td>
      <td class="nowrap">${isB ? `<span class="tag blocked">Blocked</span>` : `<span class="tag lan">Allowed</span>`}</td>
      <td class="nowrap" style="text-align:right;"><button class="btn ${isB ? "" : "danger"}" onclick="toggleBlock(${esc(JSON.stringify(name))}, ${!isB})">${isB ? "Unblock" : "Block"}</button></td>
    </tr>`;
  }).join("") : `<tr><td colspan="4" class="empty-state">No apps found</td></tr>`;
}

async function loadEvents() {
  const res = await fetch("/api/events");
  const data = await res.json();
  document.getElementById("alertsTableBody").innerHTML = data.items.length ? data.items.map(e => `
    <tr style="${e.is_read ? "" : "font-weight:700;"}">
      <td class="nowrap" style="color:var(--text-muted);">${new Date(e.ts * 1000).toLocaleString([], { hour12: is12Hour() })}</td>
      <td class="nowrap"><span class="tag ${esc(e.severity)}">${esc(e.type)}</span></td>
      <td class="nowrap">${esc(e.app)}</td>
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
      <td class="nowrap"><div class="fw-app-cell">${renderAppIcon(c.app, true)}<b>${esc(c.app)}</b></div></td>
      <td class="nowrap">${c.pid || "-"}</td>
      <td class="nowrap">${esc(c.proto)}</td>
      <td class="nowrap">${esc(c.service)}</td>
      <td class="nowrap" style="color:var(--text-muted);">${esc(c.local)}</td>
      <td title="${esc(c.remote)}">${esc(c.host)}</td>
      <td class="nowrap">${countryFlag(c.code)} ${esc(c.country)}</td>
      <td class="nowrap">${esc(c.state)}</td>
      <td class="nowrap"><span class="tag ${c.scope.toLowerCase()}">${c.scope}</span></td>
    </tr>`).join("") : `<tr><td colspan="9" class="empty-state">No matching connections</td></tr>`;
}

// ── Resources Tab + Mini Live Sparklines ─────────────────────────────────────
function drawSparkline(canvasId, values, colorVar, fixedMax = null) {
  const canvas = document.getElementById(canvasId);
  const surface = setupHiDPI(canvas);
  if (!surface || values.length < 2) return;
  const { ctx, w, h } = surface;
  const maxV = fixedMax || Math.max(...values, 1024);
  const pts = values.map((v, i) => ({
    x: (i / (values.length - 1)) * w,
    y: h - clamp(v / maxV, 0, 1) * (h - 4) - 2,
  }));
  const col = cssVar(colorVar);
  const grad = ctx.createLinearGradient(0, 0, 0, h);
  grad.addColorStop(0, col);
  grad.addColorStop(1, "rgba(0,0,0,0)");
  ctx.globalAlpha = 0.25;
  traceSmoothCurve(ctx, pts, h, 0, h);
  ctx.fillStyle = grad;
  ctx.fill();
  ctx.globalAlpha = 1;
  ctx.strokeStyle = col;
  ctx.lineWidth = 1.6;
  traceSmoothCurve(ctx, pts, null, 0, h);
  ctx.stroke();
}

async function loadResources() {
  const res = await fetch("/api/resources");
  const d = await res.json();
  const push = (arr, v) => { arr.push(v); if (arr.length > 40) arr.shift(); };
  push(STATE.resHist.cpu, d.cpu_percent);
  push(STATE.resHist.ram, d.ram_percent);
  push(STATE.resHist.diskR, d.disk_read_speed);
  push(STATE.resHist.diskW, d.disk_write_speed);

  document.getElementById("resCpu").textContent = `${d.cpu_percent.toFixed(1)}%`;
  document.getElementById("resCpuBar").style.width = `${d.cpu_percent}%`;
  document.getElementById("resCpuSub").textContent = `${d.cpu_cores} logical cores`;
  document.getElementById("resRam").textContent = `${d.ram_percent.toFixed(1)}%`;
  document.getElementById("resRamBar").style.width = `${d.ram_percent}%`;
  document.getElementById("resRamSub").textContent = `${fmtBytes(d.ram_used)} / ${fmtBytes(d.ram_total)}`;
  document.getElementById("resDiskR").textContent = fmtBytes(d.disk_read_speed, true);
  document.getElementById("resDiskW").textContent = fmtBytes(d.disk_write_speed, true);

  drawSparkline("cpuSpark", STATE.resHist.cpu, "--dl", 100);
  drawSparkline("ramSpark", STATE.resHist.ram, "--ul", 100);
  drawSparkline("diskRSpark", STATE.resHist.diskR, "--good");
  drawSparkline("diskWSpark", STATE.resHist.diskW, "--warn");

  document.getElementById("nicTableBody").innerHTML = (d.nics || []).map(n => `
    <tr>
      <td class="nowrap"><b>${esc(n.name)}</b></td>
      <td class="nowrap"><span class="tag ${n.is_up ? "lan" : "blocked"}">${n.is_up ? "UP" : "DOWN"}</span></td>
      <td style="color:var(--text-muted);font-size:11px;">${esc((n.ips || []).join(", ") || "-")}</td>
      <td class="nowrap">${n.speed_mbps ? `${n.speed_mbps} Mbps` : "-"}</td>
      <td class="nowrap" style="color:var(--dl);font-weight:700;">${fmtBytes(n.dl_speed, true)}</td>
      <td class="nowrap" style="color:var(--ul);font-weight:700;">${fmtBytes(n.ul_speed, true)}</td>
      <td class="nowrap">${fmtBytes(n.bytes_recv)}</td>
      <td class="nowrap">${fmtBytes(n.bytes_sent)}</td>
    </tr>`).join("");
}

// ── Calendar History ─────────────────────────────────────────────────────────
function renderCalBarChart() {
  const canvas = document.getElementById("calBarChart");
  const surface = setupHiDPI(canvas);
  if (!surface) return;
  const { ctx, w, h } = surface;
  const y = STATE.calYear, m = STATE.calMonth;
  const days = new Date(y, m + 1, 0).getDate();
  const botPad = 18, topPad = 10;
  const plotH = Math.max(10, h - botPad - topPad);
  const slotW = w / days;
  const barW = Math.max(3, slotW * 0.62);

  let maxTot = 1;
  for (let d = 1; d <= days; d++) {
    const ds = `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
    const info = STATE.calDatesMap[ds];
    if (info) maxTot = Math.max(maxTot, (info.dl || 0) + (info.ul || 0));
  }

  STATE.calBarHitboxes = [];
  ctx.strokeStyle = cssVar("--border");
  ctx.beginPath();
  ctx.moveTo(0, h - botPad + 0.5);
  ctx.lineTo(w, h - botPad + 0.5);
  ctx.stroke();

  for (let d = 1; d <= days; d++) {
    const ds = `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
    const info = STATE.calDatesMap[ds] || { dl: 0, ul: 0 };
    const x = (d - 1) * slotW + (slotW - barW) / 2;
    const dlH = (info.dl / maxTot) * plotH;
    const ulH = (info.ul / maxTot) * plotH;
    if (ds === STATE.calDate) {
      ctx.fillStyle = cssVar("--hover-band");
      ctx.fillRect((d - 1) * slotW, 0, slotW, h - botPad);
    }
    if (dlH > 0) { ctx.fillStyle = cssVar("--dl"); ctx.fillRect(x, h - botPad - dlH, barW, dlH); }
    if (ulH > 0) { ctx.fillStyle = cssVar("--ul"); ctx.fillRect(x, h - botPad - dlH - ulH, barW, ulH); }
    if (d === 1 || d % 5 === 0 || d === days) {
      ctx.fillStyle = cssVar("--text-dim");
      ctx.font = "600 9.5px Segoe UI, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(String(d), (d - 0.5) * slotW, h - 4);
    }
    STATE.calBarHitboxes.push({ x0: (d - 1) * slotW, x1: d * slotW, date: ds });
  }
}

async function loadCalendar() {
  const res = await fetch(`/api/calendar?date=${STATE.calDate}`);
  const d = await res.json();
  STATE.calDatesMap = {};
  (d.dates || []).forEach(x => (STATE.calDatesMap[x.date] = x));
  renderCalendarGrid();
  renderCalBarChart();
  const rows = d.usage || [];
  let tDl = 0, tUl = 0;
  rows.forEach(r => { tDl += r.dl; tUl += r.ul; });
  document.getElementById("calDayTitle").textContent = `Usage on ${STATE.calDate}`;
  document.getElementById("calDayTotals").textContent = `↓ ${fmtBytes(tDl)}  •  ↑ ${fmtBytes(tUl)}  •  Total ${fmtBytes(tDl + tUl)}`;
  document.getElementById("calTableBody").innerHTML = rows.length ? rows.map(r => `
    <tr>
      <td><div class="fw-app-cell">${renderAppIcon(r.name, true)}<b>${esc(r.name)}</b></div></td>
      <td class="nowrap" style="color:var(--dl);">${fmtBytes(r.dl)}</td>
      <td class="nowrap" style="color:var(--ul);">${fmtBytes(r.ul)}</td>
      <td class="nowrap"><b>${fmtBytes(r.dl + r.ul)}</b></td>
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
  if (!STATE.settings.fonts) STATE.settings.fonts = structuredClone(DEFAULT_FONTS);
  document.getElementById("setTheme").value = s.theme;
  document.getElementById("setUnit").value = s.unit;
  document.getElementById("setTimeFormat").value = s.time_format || "24h";
  syncCustomSelect(document.getElementById("setTheme"));
  syncCustomSelect(document.getElementById("setUnit"));
  syncCustomSelect(document.getElementById("setTimeFormat"));
  document.getElementById("setGeo").checked = !!s.geo_enabled;
  document.getElementById("setDns").checked = !!s.dns_enabled;
  document.getElementById("setNewApp").checked = !!s.alert_new_app;
  document.getElementById("setSpike").value = s.alert_spike_mbs ?? 25;
  applyFonts(STATE.settings.fonts);
  if (STATE.page === "settings") loadSystemFonts();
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
    if (mode === "left") STATE.startPct = clamp(initStart + dx, 0, initEnd - 0.04);
    else if (mode === "right") STATE.endPct = clamp(initEnd + dx, initStart + 0.04, 1);
    else {
      const span = initEnd - initStart;
      const ns = clamp(initStart + dx, 0, 1 - span);
      STATE.startPct = ns;
      STATE.endPct = ns + span;
    }
    updateScrubberUI();
    renderGraphs();
  });
  window.addEventListener("mouseup", () => { if (mode) { mode = null; pollState(); } });
}

function fmtDuration(sec) {
  if (sec < 60) return `${sec}s`;
  if (sec < 3600) {
    const m = Math.floor(sec / 60), s = sec % 60;
    return s ? `${m}m ${s}s` : `${m}m`;
  }
  if (sec < 86400) {
    const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60);
    return m ? `${h}h ${m}m` : `${h}h`;
  }
  const d = Math.round(sec / 86400);
  return `${d}d`;
}

function clearGraphSelection() {
  STATE.selDragging = false;
  STATE.selStartPctLocal = -1;
  STATE.selEndPctLocal = -1;
  STATE.selStartTs = 0;
  STATE.selEndTs = 0;
  STATE.selData = null;
  document.getElementById("gsSliceBar")?.classList.remove("active");
  renderGraphSidebar();
  renderGraphs();
}

function openGraphSidebar() {
  const sb = document.getElementById("graphSidebar");
  if (!sb) return;
  if (!sb.classList.contains("open")) {
    sb.classList.add("open");
    requestAnimationFrame(renderGraphs);
  }
  renderGraphSidebar();
}

function renderGraphSidebar() {
  const sb = document.getElementById("graphSidebar");
  if (!sb || !sb.classList.contains("open")) return;

  const kind = STATE.sidebarKind || "apps";
  const sortKey = STATE.sidebarSort || "total";
  const q = (STATE.sidebarSearch || "").trim().toLowerCase();
  const isSlice = Boolean(STATE.selData);
  const src = isSlice ? STATE.selData : STATE.lastData;
  if (!src) return;

  const sliceBar = document.getElementById("gsSliceBar");
  if (isSlice) {
    const d = STATE.selData;
    document.getElementById("gsSliceText").textContent = `${fmtShortTime(d.start_ts)} → ${fmtShortTime(d.end_ts)} (${fmtDuration(d.duration_sec)})`;
    sliceBar.classList.add("active");
  } else {
    sliceBar.classList.remove("active");
  }

  const colNames = { apps: "App", hosts: "Host", protos: "Type", countries: "Country" };
  document.getElementById("gsColName").textContent = colNames[kind] || "App";

  const rawItems = src[kind] || [];
  const filtered = rawItems
    .filter(it => {
      if ((it.total || 0) < (STATE.minBytes || 0)) return false;
      if (!q) return true;
      const label = (it.host || it.name || it.ip || "").toLowerCase();
      return label.includes(q) || (it.ip && it.ip.toLowerCase().includes(q));
    })
    .sort((a, b) => (b[sortKey] || 0) - (a[sortKey] || 0));

  const totDl = isSlice ? src.dl_total : (src.summary?.dl_total || 0);
  const totUl = isSlice ? src.ul_total : (src.summary?.ul_total || 0);
  const filterKeyMap = { apps: "filterApp", hosts: "filterHost", protos: "filterProto", countries: "filterCountry" };
  const activeVal = STATE[filterKeyMap[kind]] || "";

  const allLabel = `All ${kind === "protos" ? "traffic" : kind}`;
  const allRow = `
    <div class="gs-row all-row${activeVal ? "" : " selected"}" id="gsAllRow">
      <div class="gs-app"><span class="gs-all-ico">⊞</span><span class="gs-name">${allLabel}</span></div>
      <span class="gs-dl">${fmtBytes(totDl)}</span>
      <span class="gs-ul">${fmtBytes(totUl)}</span>
    </div>`;

  const rowsHtml = filtered.length
    ? filtered.slice(0, 80).map(it => {
        const keyVal = kind === "hosts" ? it.ip : it.name;
        const label = kind === "hosts" ? (it.host || it.ip) : it.name;
        const isSel = activeVal === keyVal;
        let iconHtml = "";
        if (kind === "apps") iconHtml = renderAppIcon(it.name, true);
        else if (kind === "hosts" || kind === "countries") iconHtml = `<span class="flag-badge">${countryFlag(it.code)}</span>`;
        else iconHtml = `<span class="gs-all-ico" style="background:var(--dl-soft);color:var(--dl);">⇄</span>`;
        return `
          <div class="gs-row${isSel ? " selected" : ""}" onclick="toggleFilter('${filterKeyMap[kind]}', ${esc(JSON.stringify(keyVal))})">
            <div class="gs-app">${iconHtml}<span class="gs-name" title="${esc(label)}">${esc(label)}</span></div>
            <span class="gs-dl">${fmtBytes(it.dl)}</span>
            <span class="gs-ul">${fmtBytes(it.ul)}</span>
          </div>`;
      }).join("")
    : `<div class="empty-state" style="padding:16px;">No ${kind} in this range</div>`;

  const listEl = document.getElementById("gsList");
  listEl.innerHTML = allRow + rowsHtml;
  document.getElementById("gsAllRow").addEventListener("click", () => {
    STATE[filterKeyMap[kind]] = "";
    renderFilterChips();
    renderGraphSidebar();
    pollState();
  });
}

async function fetchSelectionBreakdown() {
  const qs = new URLSearchParams({
    start_ts: STATE.selStartTs,
    end_ts: STATE.selEndTs,
    scope: STATE.scope,
  });
  try {
    const res = await fetch(`/api/selection?${qs}`);
    STATE.selData = await res.json();
    openGraphSidebar();
  } catch (err) {
    console.error("selection fetch error:", err);
  }
}

document.addEventListener("keydown", e => {
  if (e.key === "Escape" && (STATE.selData || STATE.selStartPctLocal >= 0)) {
    clearGraphSelection();
  }
});

// ── Floating Hover Tooltip + Click-and-Drag Range Selection ─────────────────
function initGraphHover() {
  const canvas = document.getElementById("mainGraph");
  const tt = document.getElementById("graphTooltip");
  let dragStartPx = 0;

  const getSliced = () => {
    const tl = STATE.lastData?.timeline || [];
    if (tl.length < 2) return [];
    const i0 = Math.floor(STATE.startPct * (tl.length - 1));
    const i1 = Math.max(i0 + 2, Math.ceil(STATE.endPct * tl.length));
    return tl.slice(i0, i1);
  };

  canvas.addEventListener("mousedown", e => {
    if (e.button !== 0) return;
    const sliced = getSliced();
    if (sliced.length < 2) return;
    const rect = canvas.getBoundingClientRect();
    const frac = clamp((e.clientX - rect.left) / rect.width, 0, 1);
    dragStartPx = e.clientX;
    STATE.selDragging = true;
    STATE.selStartPctLocal = frac;
    STATE.selEndPctLocal = frac;
    tt.style.display = "none";
    e.preventDefault();
  });

  window.addEventListener("mousemove", e => {
    if (!STATE.selDragging) return;
    const rect = canvas.getBoundingClientRect();
    STATE.selEndPctLocal = clamp((e.clientX - rect.left) / rect.width, 0, 1);
    renderGraphs(false);
  });

  window.addEventListener("mouseup", e => {
    if (!STATE.selDragging) return;
    STATE.selDragging = false;
    const moved = Math.abs(e.clientX - dragStartPx);
    if (moved < 6) {
      clearGraphSelection();
      return;
    }
    const sliced = getSliced();
    if (sliced.length < 2) {
      clearGraphSelection();
      return;
    }
    const p0 = clamp(Math.min(STATE.selStartPctLocal, STATE.selEndPctLocal), 0, 1);
    const p1 = clamp(Math.max(STATE.selStartPctLocal, STATE.selEndPctLocal), 0, 1);
    const i0 = clamp(Math.floor(p0 * (sliced.length - 1)), 0, sliced.length - 1);
    const i1 = clamp(Math.ceil(p1 * (sliced.length - 1)), i0, sliced.length - 1);
    STATE.selStartTs = sliced[i0].ts;
    STATE.selEndTs = Math.max(sliced[i0].ts + 1, sliced[i1].ts);
    renderGraphs(false);
    fetchSelectionBreakdown();
  });

  canvas.addEventListener("mousemove", e => {
    if (STATE.selDragging) return;
    const sliced = getSliced();
    if (sliced.length < 2) return;
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    const idx = clamp(Math.round((x / rect.width) * (sliced.length - 1)), 0, sliced.length - 1);
    STATE.hoverIdx = idx;
    const p = sliced[idx];
    const sum = (p.dl || 0) + (p.ul || 0);
    const dlPct = sum > 0 ? (p.dl / sum) * 100 : 50;
    const ulPct = sum > 0 ? (p.ul / sum) * 100 : 50;

    tt.style.display = "block";
    tt.innerHTML = `
      <div class="tt-time">${fmtTooltipTime(p.ts)}</div>
      <div class="tt-row"><span><i class="lg-dot dl"></i>Download</span><b>${fmtBytes(p.dl, true)}</b></div>
      <div class="tt-row"><span><i class="lg-dot ul"></i>Upload</span><b>${fmtBytes(p.ul, true)}</b></div>
      <div class="tt-split-bar"><div class="bar-dl" style="width:${dlPct.toFixed(1)}%"></div><div class="bar-ul" style="width:${ulPct.toFixed(1)}%"></div></div>
      ${p.top_app ? `<div class="tt-app">Top app: <b>${esc(p.top_app)}</b></div>` : `<div class="tt-app">Idle</div>`}
      <div class="tt-app" style="opacity:0.65;margin-top:2px;">Drag to inspect range</div>`;

    const ttW = tt.offsetWidth || 180;
    const ttH = tt.offsetHeight || 115;
    const left = x + 18 + ttW > rect.width ? Math.max(8, x - ttW - 18) : x + 18;
    const top = clamp(y - ttH / 2, 10, Math.max(10, rect.height - ttH - 10));
    tt.style.left = `${left}px`;
    tt.style.top = `${top}px`;
    renderGraphs(false);
  });

  canvas.addEventListener("mouseleave", () => {
    STATE.hoverIdx = -1;
    tt.style.display = "none";
    renderGraphs(false);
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
    if (STATE.page === "monitor") { pollState(); requestAnimationFrame(renderGraphs); }
    if (STATE.page === "protect") { renderFirewallTable(); loadEvents(); }
    if (STATE.page === "connections") loadConnections();
    if (STATE.page === "resources") loadResources();
    if (STATE.page === "settings") { loadSettingsUI(); loadSystemFonts(); }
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
    else {
      requestAnimationFrame(() => {
        renderGraphs();
        if (STATE.subview === "usage") renderUsage();
      });
    }
  });
});

document.getElementById("calBarChart").addEventListener("click", e => {
  const rect = e.target.getBoundingClientRect();
  const x = e.clientX - rect.left;
  const hit = STATE.calBarHitboxes.find(h => x >= h.x0 && x <= h.x1);
  if (hit) { STATE.calDate = hit.date; loadCalendar(); }
});

document.getElementById("filterToggleBtn").addEventListener("click", () => {
  const sb = document.getElementById("graphSidebar");
  sb.classList.toggle("open");
  requestAnimationFrame(renderGraphs);
  if (sb.classList.contains("open")) renderGraphSidebar();
});
document.getElementById("gsCloseBtn").addEventListener("click", () => {
  document.getElementById("graphSidebar").classList.remove("open");
  requestAnimationFrame(renderGraphs);
});
document.getElementById("gsKindSelect").addEventListener("change", e => {
  STATE.sidebarKind = e.target.value;
  renderGraphSidebar();
});
document.getElementById("gsSortSelect").addEventListener("change", e => {
  STATE.sidebarSort = e.target.value;
  renderGraphSidebar();
});
document.getElementById("gsSearchInput").addEventListener("input", e => {
  STATE.sidebarSearch = e.target.value;
  renderGraphSidebar();
});
document.getElementById("gsClearSliceBtn").addEventListener("click", clearGraphSelection);
document.getElementById("gsZoomBtn").addEventListener("click", () => {
  if (STATE.selStartPctLocal < 0 || STATE.selEndPctLocal < 0) return;
  const p0 = Math.min(STATE.selStartPctLocal, STATE.selEndPctLocal);
  const p1 = Math.max(STATE.selStartPctLocal, STATE.selEndPctLocal);
  const span = STATE.endPct - STATE.startPct;
  STATE.startPct = clamp(STATE.startPct + p0 * span, 0, 0.96);
  STATE.endPct = clamp(STATE.startPct + (p1 - p0) * span, STATE.startPct + 0.04, 1);
  clearGraphSelection();
  updateScrubberUI();
  pollState();
});
document.getElementById("scopeSelect").addEventListener("change", e => {
  STATE.scope = e.target.value;
  renderFilterChips();
  if (STATE.selStartTs && STATE.selEndTs) fetchSelectionBreakdown();
  pollState();
});
document.getElementById("minBytesSelect").addEventListener("change", e => {
  STATE.minBytes = Number(e.target.value) || 0;
  renderGraphSidebar();
  pollState();
});

function openCustomRangeDrawer() {
  const drawer = document.getElementById("rangeDrawer");
  const startInp = document.getElementById("rangeStart");
  const endInp = document.getElementById("rangeEnd");
  if (!startInp.value || !endInp.value) {
    const today = new Date();
    const weekAgo = new Date(today);
    weekAgo.setDate(today.getDate() - 6);
    startInp.value = STATE.customStartDate || isoDate(weekAgo);
    endInp.value = STATE.customEndDate || isoDate(today);
  }
  drawer.classList.add("open");
}

document.getElementById("windowSelect").addEventListener("change", e => {
  const val = e.target.value;
  const winEntry = _customSelects.get(e.target);
  if (val === "custom") {
    openCustomRangeDrawer();
    return;
  }
  document.getElementById("rangeDrawer").classList.remove("open");
  STATE.customStartDate = "";
  STATE.customEndDate = "";
  STATE.windowSec = Number(val) || 300;
  if (winEntry) winEntry.customLabel = "";
  syncCustomSelect(e.target);
  STATE.startPct = 0;
  STATE.endPct = 1;
  updateScrubberUI();
  pollState();
});

document.querySelectorAll(".range-quick").forEach(btn => {
  btn.addEventListener("click", () => {
    const today = new Date();
    let start = new Date(today);
    const p = btn.dataset.preset;
    if (p === "7d") start.setDate(today.getDate() - 6);
    else if (p === "30d") start.setDate(today.getDate() - 29);
    else if (p === "month") start = new Date(today.getFullYear(), today.getMonth(), 1);
    else if (p === "year") start = new Date(today.getFullYear(), 0, 1);
    document.getElementById("rangeStart").value = isoDate(start);
    document.getElementById("rangeEnd").value = isoDate(today);
  });
});

document.getElementById("applyRangeBtn").addEventListener("click", () => {
  const s = document.getElementById("rangeStart").value;
  const e = document.getElementById("rangeEnd").value;
  if (!s || !e) return;
  STATE.customStartDate = s <= e ? s : e;
  STATE.customEndDate = s <= e ? e : s;
  const winSel = document.getElementById("windowSelect");
  const entry = _customSelects.get(winSel);
  if (entry) {
    entry.customLabel = `${STATE.customStartDate.slice(5)} → ${STATE.customEndDate.slice(5)}`;
    syncCustomSelect(winSel);
  }
  document.getElementById("rangeDrawer").classList.remove("open");
  STATE.startPct = 0;
  STATE.endPct = 1;
  updateScrubberUI();
  pollState();
});

document.getElementById("cancelRangeBtn").addEventListener("click", () => {
  document.getElementById("rangeDrawer").classList.remove("open");
  if (!STATE.customStartDate) {
    const winSel = document.getElementById("windowSelect");
    winSel.value = String(STATE.windowSec || 300);
    syncCustomSelect(winSel);
  }
});
document.getElementById("yScaleSelect").addEventListener("change", e => {
  STATE.yScaleMax = Number(e.target.value) || 0; renderGraphs();
});
const smoothSel = document.getElementById("smoothSelect");
smoothSel.value = STATE.smoothMode;
smoothSel.addEventListener("change", e => {
  STATE.smoothMode = e.target.value;
  localStorage.setItem("ng_smooth", STATE.smoothMode);
  renderGraphs();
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
  STATE.calMonth--; if (STATE.calMonth < 0) { STATE.calMonth = 11; STATE.calYear--; } renderCalendarGrid(); renderCalBarChart();
});
document.getElementById("calNext").addEventListener("click", () => {
  STATE.calMonth++; if (STATE.calMonth > 11) { STATE.calMonth = 0; STATE.calYear++; } renderCalendarGrid(); renderCalBarChart();
});
document.getElementById("resetFontsBtn").addEventListener("click", async () => {
  STATE.settings.fonts = structuredClone(DEFAULT_FONTS);
  applyFonts(STATE.settings.fonts);
  renderFontControls();
  await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ fonts: STATE.settings.fonts }) });
});
let _autoSaveTimer = null;
let _saveToastTimer = null;

function showSaveStatus(text = "Saved ✓") {
  const el = document.getElementById("settingsSaveStatus");
  if (!el) return;
  el.textContent = text;
  el.classList.add("show");
  clearTimeout(_saveToastTimer);
  _saveToastTimer = setTimeout(() => el.classList.remove("show"), 1800);
}

async function persistSettings(fromButton = null) {
  const payload = {
    theme: document.getElementById("setTheme").value,
    unit: document.getElementById("setUnit").value,
    time_format: document.getElementById("setTimeFormat").value,
    geo_enabled: document.getElementById("setGeo").checked,
    dns_enabled: document.getElementById("setDns").checked,
    alert_new_app: document.getElementById("setNewApp").checked,
    alert_spike_mbs: Number(document.getElementById("setSpike").value) || 0,
    fonts: STATE.settings.fonts || DEFAULT_FONTS,
  };
  await fetch("/api/settings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  STATE.settings = { ...STATE.settings, ...payload };
  applyTheme(payload.theme);
  applyFonts(payload.fonts);
  showSaveStatus("Saved ✓");
  if (fromButton) {
    const old = fromButton.textContent;
    fromButton.textContent = "Saved ✓";
    setTimeout(() => (fromButton.textContent = old), 1400);
  }
  pollState();
}

function scheduleAutoSaveSettings() {
  clearTimeout(_autoSaveTimer);
  _autoSaveTimer = setTimeout(() => persistSettings(), 220);
}

["setTheme", "setUnit", "setTimeFormat", "setGeo", "setDns", "setNewApp"].forEach(id => {
  document.getElementById(id).addEventListener("change", () => persistSettings());
});
document.getElementById("setSpike").addEventListener("input", scheduleAutoSaveSettings);
document.getElementById("saveSettingsBtn").addEventListener("click", function () { persistSettings(this); });
document.getElementById("saveSettingsTopBtn").addEventListener("click", function () { persistSettings(this); });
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

window.addEventListener("resize", () => {
  renderGraphs();
  if (STATE.page === "monitor" && STATE.subview === "usage" && STATE.lastData) renderUsageCharts(STATE.lastData);
  if (STATE.page === "monitor" && STATE.subview === "calendar") renderCalBarChart();
});

upgradeAllSelects();
initScrubber();
initGraphHover();
loadSettingsUI().then(() => { applyTheme(STATE.settings.theme); applyFonts(STATE.settings.fonts); });
pollState();
setInterval(() => {
  if (STATE.page === "monitor" || STATE.page === "protect") pollState();
  else if (STATE.page === "connections") loadConnections();
  else if (STATE.page === "resources") loadResources();
}, 1000);