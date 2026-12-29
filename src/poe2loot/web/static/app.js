const TIER_KEYS = ["junk", "medium", "high", "unknown", "pending"];
const $ = (id) => document.getElementById(id);
const THEMES = ["scorpion", "ember", "ivory", "obsidian"];
const SOUND_KINDS = ["ns_veryvaluable", "ns_maybevaluable", "ns_uniques", "ns_currency", "ns_highmaps", "ns_maps", "ns_chancing", "ns_leveling", "ns_placeholder", "sparkle", "medium", "tritone", "bell", "podium", "champion"];
const SOUND_SELECT_IDS = ["setSoundHighKind", "setSoundMidKind", "setSoundCompleteKind", "setSoundAlertKind", "setSoundRankKind", "setSoundChampionKind"];
let state = null;
let settingsDirty = false;
let appliedLang = "";
let appliedTheme = "";
let leagueOptionsSig = "";
let welcomeInit = false;
let whatsNewInit = false;
let updateActionError = "";
let lastUpdateStatus = "";
let tabsSig = "";
let mapTipId = null;
let mapTipX = 0;
let mapTipY = 0;
let lastNoticeId = null;
let toastTimer = 0;
let supportSig = "";
const supportCopyTimers = {};

function normalizeTheme(value) {
  if (value === "twitch") value = "scorpion";
  return THEMES.includes(value) ? value : "scorpion";
}
function applyTheme(value) {
  const theme = normalizeTheme(value);
  if (document.documentElement.dataset.theme !== theme) document.documentElement.dataset.theme = theme;
  appliedTheme = theme;
}

function fmt(n, d = 2) { return (n === null || n === undefined) ? "-" : Number(n).toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }); }
function esc(s) { return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
function itemArt(i) { return i.icon_src || i.icon_url || i.image_b64; }
function artFallback(i, src) { return (i.image_b64 && src !== i.image_b64) ? ` onerror="this.onerror=null;this.src='${esc(i.image_b64)}'"` : ""; }
function tierLabel(cls) { return t(`tier_${TIER_KEYS.includes(cls) ? cls : "unknown"}`); }

const TIER_ICON_SVG = {
  junk: '<path d="M9 3h6l.9 2H20v2H4V5h4.1L9 3Z"/><path d="M6.2 9h11.6l-.9 10.2A2 2 0 0 1 14.9 21H9.1a2 2 0 0 1-2-1.8L6.2 9Zm3.3 3v6.5h1.7V12H9.5Zm4.1 0v6.5h1.7V12h-1.7Z"/>',
  medium: '<circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="12" cy="12" r="6.1" fill="none" stroke="currentColor" stroke-width="1.1" opacity=".6"/><path d="M12 7.7 14.2 12 12 16.3 9.8 12 12 7.7Z"/>',
  high: '<path d="M9.2 2.8h5.6l-1.1 2.7c2.3 1.4 5.6 4.4 5.6 9 0 4.4-3.3 6.8-7.3 6.8s-7.3-2.4-7.3-6.8c0-4.6 3.3-7.6 5.6-9L9.2 2.8Z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M9.5 5.6h5M10.6 5.6v1.5M13.4 5.6v1.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/><path d="M12.1 10.2c-1.6-.8-3 .2-3 1.4 0 1.9 3.8 1.2 3.8 3.2 0 1.2-1.5 2-3 1.3M12 9.2v7.6" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
  unknown: '<circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="1.8" stroke-dasharray="2.6 2.2"/><path d="M9.7 9.4a2.4 2.4 0 1 1 3.6 2c-.8.5-1.3 1-1.3 2" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/><circle cx="12" cy="16.8" r="1.2"/>',
  pending: '<path d="M6.5 3.5h11M6.5 20.5h11M8 3.5v4.2c0 1.6 4 3.2 4 4.3 0 1.1-4 2.7-4 4.3v4.2M16 3.5v4.2c0 1.6-4 3.2-4 4.3 0 1.1 4 2.7 4 4.3v4.2" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
};
function tierIcon(tier) {
  const key = Object.prototype.hasOwnProperty.call(TIER_ICON_SVG, tier) ? tier : "unknown";
  return `<svg class="tier-ico tier-ico-${key}" viewBox="0 0 24 24" aria-hidden="true">${TIER_ICON_SVG[key]}</svg>`;
}
function initTierIcons() {
  document.querySelectorAll("[data-tier-icon]").forEach((el) => { el.innerHTML = tierIcon(el.dataset.tierIcon); });
}

function confidenceRadar(level) {
  if (!["high", "medium", "low"].includes(level)) return `<span class="conf-empty">—</span>`;
  const dots = level === "high" ? "🟢🟢🟢" : level === "medium" ? "🟡🟡⚪" : "🔴⚪⚪";
  return `<span class="conf conf-${level}" title="${esc(t(`confHint_${level}`))}"><span class="conf-dots" aria-hidden="true">${dots}</span><span class="conf-label">${esc(t(`conf_${level}`))}</span></span>`;
}

function stashLabel(page) { return t("stashLabel", { n: page }); }

function scrollActiveStashIntoView() {
  const wrap = $("stashTabsWrap");
  const activeBtn = document.querySelector("#tabs .tab.active");
  if (!wrap || !activeBtn) return;
  const wrapRect = wrap.getBoundingClientRect();
  const btnRect = activeBtn.getBoundingClientRect();
  const target = wrap.scrollLeft + (btnRect.left - wrapRect.left) - (wrap.clientWidth - btnRect.width) / 2;
  wrap.scrollLeft = Math.max(0, target);
}

function renderTabs() {
  const el = $("tabs");
  const pages = (state.stashes || []).map(Number);
  const active = Number(state.active_stash || pages[0] || 1);
  $("mapTitle").textContent = stashLabel(active);
  const sig = `${LANG}|${pages.join(",")}|${active}`;
  if (sig === tabsSig) return;
  tabsSig = sig;
  el.innerHTML = pages.map((page) =>
    `<button class="tab ${page === active ? "active" : ""}" data-page="${page}" title="${esc(stashLabel(page))}">${esc(stashLabel(page))}</button>`
  ).join("");
  el.querySelectorAll(".tab").forEach((btn) => btn.addEventListener("click", () => setStash(Number(btn.dataset.page))));
  // mantem a stash ativa visivel na faixa com rolagem horizontal (sem mover a barra de acoes)
  scrollActiveStashIntoView();
}

function renderFooter() {
  const el = $("footerText");
  if (!el) return;
  const version = (state && state.version) ? String(state.version) : "";
  el.textContent = t("footerText", { version: version || "-" });
}

function formatUpdateChecked(iso) {
  if (!iso) return t("updateCheckedNever");
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  const locale = LANG === "en" ? "en-US" : LANG === "es" ? "es-ES" : "pt-BR";
  return d.toLocaleString(locale, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}

function renderUpdate() {
  const u = (state && state.update) || {};
  const status = u.status || "idle";
  if (status !== lastUpdateStatus) {
    lastUpdateStatus = status;
    if (["checking", "downloading", "verifying", "installing", "available", "up_to_date"].includes(status)) updateActionError = "";
  }
  const busy = ["checking", "downloading", "verifying", "installing"].includes(status);
  const available = !!u.available;
  const current = String(u.current || state.version || "?");
  const latest = u.latest ? String(u.latest) : "";
  const btn = $("btnUpdate");
  if (btn) btn.classList.toggle("has-update", available);
  const banner = $("updateBanner");
  const bannerVisible = available && !u.dismissed;
  if (banner) {
    banner.hidden = !bannerVisible;
    if (bannerVisible) {
      const bannerText = $("updateBannerText");
      bannerText.textContent = t("updateBannerText", { version: latest || "?", current });
      bannerText.title = t("updateAvailable", { version: latest || "?", current });
    }
  }
  const updateNow = $("btnUpdateNow");
  if (updateNow) {
    updateNow.hidden = !bannerVisible;
    updateNow.disabled = busy || !u.install_supported;
  }
  if (!$("updateModal")) return;
  $("updateCurrent").textContent = `v${current}`;
  $("updateLatest").textContent = latest ? `v${latest}` : "—";
  $("updateChecked").textContent = formatUpdateChecked(u.checked_at);
  let statusText = "";
  let statusErr = false;
  if (updateActionError) { statusText = updateActionError; statusErr = true; }
  else if (status === "checking") statusText = t("updateChecking");
  else if (status === "downloading") statusText = t("updateDownloading", { pct: Math.round(Number(u.progress || 0)) });
  else if (status === "verifying") statusText = t("updateVerifying");
  else if (status === "installing") statusText = t("updateInstalling");
  else if (status === "error") { statusText = t("updateError", { error: u.error || "?" }); statusErr = true; }
  else if (available) statusText = t("updateAvailable", { version: latest, current });
  else if (status === "up_to_date") statusText = t("updateUpToDate", { version: current });
  else statusText = t("updateStatusIdle");
  const st = $("updateStatus");
  st.textContent = statusText;
  st.className = "update-status" + (statusErr ? " err" : "");
  const progWrap = $("updateProgressWrap");
  const showProgress = !updateActionError && ["downloading", "verifying", "installing"].includes(status);
  progWrap.hidden = !showProgress;
  if (showProgress) {
    const pct = status === "downloading" ? Math.max(0, Math.min(100, Number(u.progress || 0))) : 100;
    $("updateProgressBar").style.width = `${pct}%`;
  }
  const note = $("updateNote");
  if (available && u.install_supported) note.textContent = t("updateAutoNote");
  else if (available && !u.install_supported) note.textContent = t("updateInstallUnsupported");
  else note.textContent = "";
  const link = $("linkUpdateRelease");
  const repo = u.repo || "thiagohille/poe2-scorpion-price-filter-loot";
  link.href = u.url || `https://github.com/${repo}/releases`;
  link.hidden = false;
  const check = $("btnUpdateCheck");
  check.disabled = busy;
  check.textContent = t("updateCheckBtn");
  const install = $("btnUpdateInstall");
  install.hidden = !(available && u.install_supported);
  install.disabled = busy;
  install.textContent = t("updateInstallBtn");
}

async function checkForUpdate() {
  updateActionError = "";
  openModal("updateModal");
  renderUpdate();
  try {
    const r = await fetch("/api/update/check", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    const data = await r.json();
    if (!r.ok) {
      updateActionError = t("updateError", { error: data.error || `HTTP ${r.status}` });
      try { const s = await fetch("/api/state", { cache: "no-store" }); state = await s.json(); } catch (e) { /* ignora */ }
    } else {
      state = data;
    }
    render();
  } catch (e) {
    updateActionError = t("updateError", { error: String((e && e.message) || e) });
    renderUpdate();
  }
}

async function installUpdate() {
  if (!state || !state.update) return;
  openModal("updateModal");
  updateActionError = "";
  if (!state.update.available || !state.update.install_supported) { renderUpdate(); return; }
  renderUpdate();
  try {
    const r = await fetch("/api/update/install", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    const data = await r.json();
    if (!r.ok) {
      updateActionError = t("updateError", { error: data.error || `HTTP ${r.status}` });
      try { const s = await fetch("/api/state", { cache: "no-store" }); state = await s.json(); } catch (e) { /* ignora */ }
    } else {
      state = data;
    }
    render();
  } catch (e) {
    updateActionError = t("updateError", { error: String((e && e.message) || e) });
    renderUpdate();
  }
}

async function dismissUpdate() {
  try {
    const r = await fetch("/api/update/dismiss", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    state = await r.json();
    render();
  } catch (e) { /* silencioso */ }
}

function maybeShowWelcome() {
  if (!state || welcomeInit) return;
  if (!$("whatsNewModal").hidden) return;
  welcomeInit = true;
  const hidden = !!(state.settings && state.settings.welcome_hidden);
  $("welcomeDontShow").checked = hidden;
  if (!hidden) $("welcomeModal").hidden = false;
}

function renderWhatsNew() {
  if (!state || whatsNewInit) return;
  const wn = state.whats_new;
  if (wn && Array.isArray(wn.highlights) && wn.highlights.length) {
    whatsNewInit = true;
    $("whatsNewTitle").textContent = t("whatsNewTitle", { version: wn.version || state.version || "" });
    $("whatsNewIntro").textContent = t("whatsNewIntro");
    $("whatsNewList").innerHTML = wn.highlights.map((item) => `<li>${esc(item)}</li>`).join("");
    const link = $("whatsNewLink");
    if (wn.url) { link.href = wn.url; link.hidden = false; } else { link.hidden = true; }
    $("btnWhatsNewOk").textContent = t("whatsNewOk");
    $("whatsNewModal").hidden = false;
    return;
  }
  whatsNewInit = true;
  maybeShowWelcome();
}

async function closeWhatsNewAndAck() {
  closeModal("whatsNewModal");
  try {
    const r = await fetch("/api/whats-new/ack", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    state = await r.json();
    render();
  } catch (e) { /* silencioso */ }
  maybeShowWelcome();
}

function renderCards() {
  renderFooter();
  const totals = state.totals, c = state.counts;
  $("totalEx").textContent = `${fmt(totals.exalted)} Ex`;
  $("totalEq").textContent = `≈ ${fmt(totals.chaos)} Chaos · ≈ ${fmt(totals.divine)} Divine`;
  $("cJunk").textContent = c.junk; $("cMid").textContent = c.medium; $("cHigh").textContent = c.high;
  $("cUnknown").textContent = c.unknown;
  const pn = $("pendingNote");
  if (c.pending + c.error === 0) { pn.textContent = t("allAnalyzed"); pn.className = "sub2 ok-note"; }
  else {
    const wait = Math.round(state.rate_limit_wait || 0);
    const mmss = `${String(Math.floor(wait / 60)).padStart(2, "0")}:${String(wait % 60).padStart(2, "0")}`;
    const parts = [c.pending ? t("pendingCount", { n: c.pending }) : "", c.error ? t("errorCount", { n: c.error }) : ""];
    if (wait > 2) parts.push(t("waitingTrade", { time: mmss }));
    pn.textContent = parts.filter(Boolean).join(" · ");
    pn.className = "sub2 pending-note";
  }
  $("thJunk").textContent = state.thresholds.junk_below_exalted;
  $("thHigh").textContent = state.thresholds.high_from_divine;
  const started = state.session_started_at ? new Date(state.session_started_at) : null;
  let when = "—";
  if (started && !Number.isNaN(started.getTime())) {
    const locale = LANG === "en" ? "en-US" : LANG === "es" ? "es-ES" : "pt-BR";
    when = started.toLocaleString(locale, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  }
  $("sessionLabel").textContent = t("sessionLabel", { time: when, league: state.league });
  const r = state.rates;
  $("ratesLeague").innerHTML = `<span>${esc(t("ratesTitle"))}</span> <small>${esc(t("ratesSource", { league: state.league }))}</small>`;
  if (r.chaos && r.divine) {
    const chips = [
      { icon: "divine", alt: "Divine Orb", main: `1 Divine ≈ <b>${fmt(r.divine)}</b> Ex`, sub: `≈ ${fmt(r.divine / r.chaos, 1)} Chaos` },
      { icon: "chaos", alt: "Chaos Orb", main: `1 Chaos ≈ <b>${fmt(r.chaos)}</b> Ex`, sub: `≈ ${fmt(r.chaos / r.divine, 3)} Divine` },
      { icon: "exalted", alt: "Exalted Orb", main: `1 Exalted = <b>1</b> Ex`, sub: t("ratesBase") },
    ];
    $("rates").innerHTML = chips.map((c) => `<div class="rate-chip" title="${esc(c.alt)}">
        <img class="rate-icon" src="/assets/currency/${c.icon}.png" alt="${esc(c.alt)}">
        <div class="rate-info"><div class="rate-value">${c.main}</div><div class="rate-sub">${esc(c.sub)}</div></div>
      </div>`).join("");
  } else {
    $("rates").innerHTML = `<span class="rates-waiting">${esc(t("ratesWaitingShort"))}</span>`;
  }
  const auto = state.rates_auto;
  if (auto && auto.minutes) {
    const sec = Math.max(0, Number(auto.next_in) || 0);
    const mmss = `${String(Math.floor(sec / 60)).padStart(2, "0")}:${String(sec % 60).padStart(2, "0")}`;
    $("ratesAuto").textContent = sec > 0
      ? t("ratesAutoCountdown", { min: auto.minutes, time: mmss })
      : t("ratesAuto", { min: auto.minutes });
  }
}

function renderMap() {
  const map = $("stashMap"), overlay = $("stashOverlay");
  const byCell = {};
  const visible = state.items.filter((i) => String(i.tab) === String(state.active_stash) && i.col !== null && i.row !== null);
  const cellCounts = {};
  visible.slice().reverse().forEach((i) => {
    const w = Math.max(1, i.width || 1), h = Math.max(1, i.height || 1);
    for (let dr = 0; dr < h; dr++) for (let dc = 0; dc < w; dc++) {
      const key = `${i.row + dr},${i.col + dc}`;
      byCell[key] = i;
      cellCounts[key] = (cellCounts[key] || 0) + 1;
    }
  });
  let html = "";
  for (let row = 0; row < 12; row++) for (let col = 0; col < 12; col++) {
    const it = byCell[`${row},${col}`];
    const cls = it ? (it.status !== "done" ? "pending" : (it.tier || "unknown")) : "";
    html += `<div class="cell ${it && !itemArt(it) ? cls : ""}"></div>`;
  }
  map.innerHTML = html;
  const emoji = { junk: "🔴", medium: "🟡", high: "🟢", unknown: "⚪", pending: "⏳" };
  // Desenha TODOS os itens (mais antigo → mais recente; o mais recente fica por cima).
  const drawList = visible.slice().sort((a, b) => (a.id || 0) - (b.id || 0));
  overlay.innerHTML = drawList.map((i) => {
    const cls = i.status !== "done" ? "pending" : (i.tier || "unknown");
    const left = (i.col / 12 * 100), top = (i.row / 12 * 100), w = ((i.width || 1) / 12 * 100), h = ((i.height || 1) / 12 * 100);
    const cells = [];
    for (let dr = 0; dr < Math.max(1, i.height || 1); dr++) for (let dc = 0; dc < Math.max(1, i.width || 1); dc++) cells.push(`${i.row + dr},${i.col + dc}`);
    const overlap = cells.some((c) => (cellCounts[c] || 0) > 1);
    const bg = overlap ? `<div class="map-item-bg" style="left:${left}%;top:${top}%;width:${w}%;height:${h}%"></div>` : "";
    const src = itemArt(i);
    if (src) return bg + `<img class="map-item ${cls}" data-item-id="${esc(i.id)}" src="${esc(src)}" alt=""${artFallback(i, src)} style="left:${left}%;top:${top}%;width:${w}%;height:${h}%">`;
    return bg + `<div class="map-item ${cls}" data-item-id="${esc(i.id)}" style="left:${left}%;top:${top}%;width:${w}%;height:${h}%;display:flex;align-items:center;justify-content:center;font-size:20px">${emoji[cls] || "?"}</div>`;
  }).join("");
  if (mapTipId) {
    const tip = $("mapTooltip");
    const cur = state.items.find((i) => String(i.id) === mapTipId);
    if (cur && tip && !tip.hidden) {
      const html = mapTooltipHtml(cur);
      if (tip.dataset.html !== html) {
        tip.innerHTML = html;
        tip.dataset.html = html;
        tip.className = `map-tooltip tier-${cur.status !== "done" ? "pending" : (cur.tier || "unknown")}`;
      }
      placeMapTooltip();
    } else {
      hideMapTooltip();
    }
  }
}

function mapTooltipHtml(i) {
  const tierCls = i.status !== "done" ? "pending" : (i.tier || "unknown");
  const tierTxt = i.status !== "done" ? (i.status === "error" ? t("tier_error") : t("tier_pending")) : tierLabel(i.tier);
  const art = itemArt(i);
  const thumb = art
    ? `<img class="map-tip-thumb" src="${esc(art)}" alt=""${artFallback(i, art)}>`
    : `<div class="map-tip-thumb map-tip-thumb-empty">?</div>`;
  const sub = [i.base_type || "", i.rarity || "", i.ilvl ? `ilvl ${i.ilvl}` : ""].filter(Boolean).map(esc).join(" · ");
  const cell = (i.col !== null && i.col !== undefined && i.row !== null && i.row !== undefined)
    ? t("cellLabel", { tab: i.tab, col: i.col, row: i.row })
    : t("tabOnly", { tab: i.tab });
  let priceHtml = "";
  if (i.status === "done") {
    if (i.tier === "unknown" || !i.suggested_text) {
      priceHtml = `<div class="map-tip-price"><span class="val map-tip-muted">${esc(t("noPriceLower"))}</span></div>`;
    } else {
      const detail = t("priceDetail", { ex: fmt(i.estimated_ex), chaos: fmt(i.estimated_chaos), div: fmt(i.estimated_div) });
      priceHtml = `<div class="map-tip-price"><div><span class="val">${esc(i.suggested_text)}</span><small>${esc(detail)}</small></div></div>`;
    }
  } else if (i.status === "error") {
    priceHtml = `<div class="map-tip-price"><div><span class="val map-tip-muted">${esc(t("errorBadge"))}</span><small>${esc(i.error || "")}</small></div></div>`;
  } else {
    priceHtml = `<div class="map-tip-price"><span class="val map-tip-muted">${esc(t("analyzingLower"))}</span></div>`;
  }
  const hasRange = i.status === "done" && i.tier !== "unknown" && i.low_ex !== null && i.low_ex !== undefined && i.high_ex !== null && i.high_ex !== undefined;
  const rows = [
    `<div class="map-tip-row"><span class="map-tip-label">${esc(t("tipSize"))}</span><span class="map-tip-val">${esc(i.width || 1)}×${esc(i.height || 1)}</span></div>`,
    `<div class="map-tip-row"><span class="map-tip-label">${esc(t("colTabCell"))}</span><span class="map-tip-val">${esc(cell)}</span></div>`,
    hasRange ? `<div class="map-tip-row"><span class="map-tip-label">${esc(t("colSpread"))}</span><span class="map-tip-val">${esc(fmt(i.low_ex))}–${esc(fmt(i.high_ex))} Ex</span></div>` : "",
    `<div class="map-tip-row"><span class="map-tip-label">${esc(t("colConfidence"))}</span><span class="map-tip-val">${confidenceRadar(i.confidence)}</span></div>`,
  ].join("");
  return `<div class="map-tip-head">${thumb}<div class="map-tip-titles"><div class="map-tip-name">${esc(i.name || t("analyzingLower"))}</div><div class="map-tip-base">${sub}</div></div><span class="badge map-tip-badge ${tierCls}">${tierIcon(tierCls)}<span>${tierTxt}</span></span></div>${priceHtml}<div class="map-tip-grid">${rows}</div>`;
}

function placeMapTooltip() {
  const tip = $("mapTooltip");
  if (!tip || tip.hidden) return;
  const pad = 12, gap = 16;
  const r = tip.getBoundingClientRect();
  let x = mapTipX + gap, y = mapTipY + gap;
  if (x + r.width > window.innerWidth - pad) x = mapTipX - gap - r.width;
  if (y + r.height > window.innerHeight - pad) y = mapTipY - gap - r.height;
  tip.style.left = `${Math.round(Math.max(pad, x))}px`;
  tip.style.top = `${Math.round(Math.max(pad, y))}px`;
}

function hideMapTooltip() {
  const tip = $("mapTooltip");
  if (tip) { tip.hidden = true; delete tip.dataset.html; }
  mapTipId = null;
}

function podiumHtml(ranked, emptyText) {
  const order = [1, 0, 2];  // 2º, 1º (centro), 3º
  const medals = ["🥇 Top 1", "🥈 Top 2", "🥉 Top 3"];
  return order.map((idx) => {
    const it = ranked[idx];
    if (!it) return `<div class="podium-slot empty rank-${idx + 1}"><div class="podium-rank">${medals[idx]}</div><div class="podium-ph">—</div><div class="podium-name">${esc(t("emptySlot"))}</div><div class="podium-base">${esc(emptyText)}</div></div>`;
    const cls = idx === 0 ? "rank-1" : `rank-${idx + 1}`;
    const tier = it.tier || "unknown";
    const src = itemArt(it);
    const art = src ? `<img class="podium-art" src="${esc(src)}" alt=""${artFallback(it, src)}>` : `<div class="podium-ph">${tier === "high" ? "🟢" : "🟡"}</div>`;
    const price = it.suggested_text || `${fmt(it.estimated_ex)} Ex`;
    return `<div class="podium-slot ${cls} ${tier}" title="${esc(it.name || "")}${it.base_type ? " — " + esc(it.base_type) : ""}">
      <div class="podium-rank">${medals[idx]}</div>
      ${art}
      <div class="podium-name">${esc(it.name || "?")}</div>
      <div class="podium-base">${esc(it.base_type || "")}</div>
      <div class="podium-price">${esc(price)}</div>
    </div>`;
  }).join("");
}

let podiumKey = "__unset__";
function renderPodium() {
  const el = $("podium");
  if (!el) return;
  const ranked = state.items
    .filter((i) => i.status === "done" && i.estimated_ex !== null && i.estimated_ex !== undefined && i.tier !== "unknown")
    .slice()
    .sort((a, b) => (b.estimated_ex || 0) - (a.estimated_ex || 0) || (b.id || 0) - (a.id || 0))
    .slice(0, 3);
  const key = LANG + "|" + ranked.map((i) => `${i.id}:${i.estimated_ex}:${i.suggested_text || ""}:${i.tier || ""}:${i.name || ""}`).join("|");
  if (key === podiumKey) return;  // evita reiniciar as animações a cada refresh
  podiumKey = key;
  el.innerHTML = podiumHtml(ranked, t("podiumEmptySession"));
}

let historyPodiumKey = "__unset__";
function renderHistoryPodium() {
  const el = $("podiumHistory");
  if (!el) return;
  const ranked = (state.history || []).slice(0, 3);
  const key = LANG + "|" + (state.league || "") + "|" + ranked.map((i) => `${i.id}:${i.estimated_ex}:${i.suggested_text || ""}:${i.tier || ""}:${i.name || ""}`).join("|");
  if (key === historyPodiumKey) return;
  historyPodiumKey = key;
  el.innerHTML = podiumHtml(ranked, t("podiumEmptyHistory"));
  $("historyLeague").textContent = state.league || "—";
}

function renderItems() {
  const body = $("itemsBody");
  if (!state.items.length) { body.innerHTML = `<tr><td colspan="5" class="empty">${esc(t("emptyItems"))}</td></tr>`; return; }
  body.innerHTML = state.items.map((i) => {
    const tierCls = i.status !== "done" ? "pending" : (i.tier || "unknown");
    const tierTxt = i.status !== "done" ? (i.status === "error" ? t("tier_error") : t("tier_pending")) : tierLabel(i.tier);
    const cell = (i.col !== null && i.row !== null) ? t("cellLabel", { tab: i.tab, col: i.col, row: i.row }) : t("tabOnly", { tab: i.tab });
    const confCell = confidenceRadar(i.confidence);
    const spread = (i.low_ex !== null && i.high_ex !== null) ? `${fmt(i.low_ex)}-${fmt(i.high_ex)} Ex` : "-";
    let price = `<span class="price">-</span>`;
    if (i.status === "done") {
      if (i.tier === "unknown") price = `<span class="price" title="${esc(i.reason || "")}">${esc(t("noPriceLower"))}</span>`;
      else if (i.suggested_text) {
        const detail = t("priceDetail", { ex: fmt(i.estimated_ex), chaos: fmt(i.estimated_chaos), div: fmt(i.estimated_div) });
        const meta = t("rangeShort", { range: spread });
        price = `<span class="price">${esc(i.suggested_text)}<small>${esc(detail)}</small><small class="price-meta">${esc(meta)}</small></span>`;
      }
    } else if (i.error) price = `<span class="price" title="${esc(i.error)}">-</span>`;
    const link = i.trade_url ? `<a href="${esc(i.trade_url)}" target="_blank" rel="noopener">${esc(t("openTrade"))}</a>` : "";
    const art = itemArt(i);
    const thumb = art
      ? `<img class="thumb" src="${esc(art)}" alt=""${artFallback(i, art)}>`
      : `<div class="thumb thumb-empty">?</div>`;
    const sub = [i.base_type || "", i.rarity || "", i.ilvl ? `ilvl ${i.ilvl}` : "", cell, `${i.width}×${i.height}`].filter(Boolean).map(esc).join(" · ");
    return `<tr>
      <td><span class="badge ${tierCls}" title="${esc(i.error || i.reason || "")}">${tierIcon(tierCls)}<span>${tierTxt}</span></span></td>
      <td><div class="item-cell">${thumb}<div class="item-text"><div class="item-name">${esc(i.name || t("analyzingLower"))}</div><div class="item-base">${sub}</div></div></div></td>
      <td>${price}</td>
      <td class="conf-cell">${confCell}</td>
      <td>${link}</td>
    </tr>`;
  }).join("");
}

function updateStatusPill() {
  const pill = $("statusPill");
  if (!pill) return;
  const offline = pill.dataset.offline === "1";
  const dotStyle = offline ? ' style="background:#e2574c;box-shadow:0 0 10px #e2574c"' : "";
  pill.innerHTML = `<span class="dot"${dotStyle}></span> ${esc(offline ? t("reconnecting") : t("listening"))}`;
}

function syncLeagueOptions(current) {
  const sel = $("setLeague");
  if (!sel) return;
  const leagues = (state.leagues && state.leagues.length) ? state.leagues : [{ id: current, text: current }];
  const sig = leagues.map((l) => `${l.id}:${l.text}`).join("|");
  if (sig !== leagueOptionsSig) {
    leagueOptionsSig = sig;
    sel.innerHTML = leagues.map((l) => `<option value="${esc(l.id)}">${esc(l.text)}</option>`).join("");
  }
  if (current && !Array.from(sel.options).some((o) => o.value === current)) {
    sel.insertAdjacentHTML("afterbegin", `<option value="${esc(current)}">${esc(current)}</option>`);
  }
  sel.value = current;
}

function fillSoundSelects() {
  SOUND_SELECT_IDS.forEach((id) => {
    const sel = $(id);
    if (!sel) return;
    const current = sel.value;
    sel.innerHTML = SOUND_KINDS.map((k) => `<option value="${k}">${esc(t("sound_" + k))}</option>`).join("");
    if (current && SOUND_KINDS.includes(current)) sel.value = current;
  });
}

function renderSettingsMeta() {
  const s = state.settings || { language: "pt-BR", theme: "scorpion", league: state.league || "", sound_medium: true, sound_high: true, sound_volume: 0.8, sound_medium_kind: "ns_currency", sound_high_kind: "ns_maybevaluable", sound_rank: true, sound_rank_kind: "ns_uniques", sound_champion: true, sound_champion_kind: "ns_veryvaluable", sound_complete: true, sound_complete_kind: "ns_leveling", sound_alert: true, sound_alert_kind: "ns_highmaps", welcome_hidden: false };
  const lang = normalizeLang(s.language || "pt-BR");
  if (!settingsDirty) applyTheme(s.theme);
  if (!settingsDirty) {
    const langSel = $("setLang"), themeSel = $("setTheme"), sel = $("setLeague"), vol = $("setVolume");
    if (document.activeElement !== langSel) langSel.value = lang;
    if (document.activeElement !== themeSel) themeSel.value = normalizeTheme(s.theme);
    if (document.activeElement !== sel) syncLeagueOptions(s.league || state.league || "");
    if (document.activeElement !== vol) vol.value = String(Math.round((s.sound_volume ?? 0.8) * 100));
    $("setSoundHigh").checked = !!s.sound_high;
    $("setSoundMid").checked = !!s.sound_medium;
    $("setSoundRank").checked = !!s.sound_rank;
    $("setSoundChampion").checked = !!s.sound_champion;
    $("setSoundComplete").checked = s.sound_complete !== false;
    $("setSoundAlert").checked = s.sound_alert !== false;
    fillSoundSelects();
    $("setSoundHighKind").value = SOUND_KINDS.includes(s.sound_high_kind) ? s.sound_high_kind : "ns_maybevaluable";
    $("setSoundMidKind").value = SOUND_KINDS.includes(s.sound_medium_kind) ? s.sound_medium_kind : "ns_currency";
    $("setSoundRankKind").value = SOUND_KINDS.includes(s.sound_rank_kind) ? s.sound_rank_kind : "ns_uniques";
    $("setSoundChampionKind").value = SOUND_KINDS.includes(s.sound_champion_kind) ? s.sound_champion_kind : "ns_veryvaluable";
    $("setSoundCompleteKind").value = SOUND_KINDS.includes(s.sound_complete_kind) ? s.sound_complete_kind : "ns_leveling";
    $("setSoundAlertKind").value = SOUND_KINDS.includes(s.sound_alert_kind) ? s.sound_alert_kind : "ns_highmaps";
    $("volLabel").textContent = `${Math.round((s.sound_volume ?? 0.8) * 100)}%`;
  }
}

function renderCalibration() {
  const el = $("calibNote");
  const cal = state.calibration || {};
  if (!cal.detected || !["scaled", "missing"].includes(cal.status)) {
    el.hidden = true; el.textContent = ""; el.className = "calib-note";
    return;
  }
  el.hidden = false;
  el.className = "calib-note " + (cal.status === "missing" ? "warn" : "info");
  el.textContent = cal.status === "missing"
    ? t("calibMissing", { res: cal.detected, ref: cal.reference || "2560x1440" })
    : t("calibScaled", { res: cal.detected, ref: cal.reference || "2560x1440" });
}

function renderNotice() {
  const n = state.notice;
  if (!n) return;
  if (String(n.id) === String(lastNoticeId)) return;
  lastNoticeId = n.id;
  $("noticeTitle").textContent = t("noticeTitle");
  $("noticeText").textContent = t(n.key, n.params || {});
  openModal("noticeModal");
}

function renderSupport() {
  const links = Array.isArray(state.support) ? state.support : [];
  const btc = String(state.support_bitcoin || "");
  const pix = String(state.support_pix || "");
  const hasAny = links.length > 0 || !!btc || !!pix;
  $("btnSupport").hidden = !hasAny;
  $("footerSupportWrap").hidden = !hasAny;
  const sig = LANG + "|" + JSON.stringify(links) + "|" + btc + "|" + pix;
  if (sig === supportSig) return;
  supportSig = sig;
  $("supportLinks").innerHTML = links.map((link) => {
    const meta = link.id === "coffee"
      ? { cls: "coffee", label: t("supportCoffee") }
      : link.id === "paypal"
        ? { cls: "paypal", label: t("supportPaypal") }
        : { cls: "patreon", label: t("supportPatreon") };
    return `<a class="btn support-link ${meta.cls}" href="${esc(link.url)}" target="_blank" rel="noopener noreferrer">${esc(meta.label)}</a>`;
  }).join("");
  $("supportBtc").hidden = !btc;
  $("supportBtcAddress").textContent = btc;
  $("supportBtcLabel").textContent = /^(lnurl1|[^@\s]+@[^@\s]+\.[^@\s]+$)/i.test(btc) ? t("supportLightningLabel") : t("supportBitcoinLabel");
  $("supportPix").hidden = !pix;
  $("supportPixKey").textContent = pix;
}

async function copySupportValue(value, btn) {
  if (!value) return;
  let ok = false;
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(value);
      ok = true;
    }
  } catch (e) { ok = false; }
  if (!ok) {
    try {
      const ta = document.createElement("textarea");
      ta.value = value;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      ok = document.execCommand("copy");
      ta.remove();
    } catch (e2) { ok = false; }
  }
  btn.textContent = ok ? t("supportCopied") : t("supportCopyFailed");
  clearTimeout(supportCopyTimers[btn.id]);
  supportCopyTimers[btn.id] = setTimeout(() => { btn.textContent = t("supportCopy"); }, 2200);
}

function render() {
  if (!state) return;
  const lang = normalizeLang((state.settings && state.settings.language) || "pt-BR");
  if (lang !== LANG || appliedLang !== LANG) {
    setLang(lang);
    applyStaticI18n();
    appliedLang = LANG;
    updateStatusPill();
  }
  if (!settingsDirty) applyTheme(state.settings && state.settings.theme);
  renderTabs(); renderCards(); renderMap(); renderPodium(); renderHistoryPodium(); renderItems(); renderSettingsMeta(); renderCalibration(); renderNotice(); renderSupport(); renderUpdate(); renderWhatsNew(); fitMap();
}

function fitMap() {
  const panel = document.querySelector(".map-panel");
  const side = document.querySelector(".side-col");
  const wrap = document.querySelector(".map-wrap");
  if (!panel || !side || !wrap) return;
  const ps = getComputedStyle(panel);
  const padX = parseFloat(ps.paddingLeft) + parseFloat(ps.paddingRight);
  const padY = parseFloat(ps.paddingTop) + parseFloat(ps.paddingBottom);
  const innerW = panel.clientWidth - padX;
  const title = panel.querySelector(".panel-title");
  const legend = panel.querySelector(".legend");
  const calib = $("calibNote");
  const ts = title ? getComputedStyle(title) : null;
  const ls = legend ? getComputedStyle(legend) : null;
  const calibH = calib && !calib.hidden ? calib.offsetHeight + 8 : 0;
  const fixedH = (title ? title.offsetHeight + parseFloat(ts.marginBottom) : 0) + (legend ? legend.offsetHeight + parseFloat(ls.marginTop) : 0) + calibH;
  const children = Array.from(side.children);
  const gap = parseFloat(getComputedStyle(side).rowGap) || 0;
  const sideH = children.reduce((sum, el) => sum + el.offsetHeight, 0) + gap * Math.max(0, children.length - 1);
  const targetH = sideH - padY - fixedH;
  if (!Number.isFinite(innerW) || !Number.isFinite(targetH) || innerW <= 0 || targetH <= 0) return;
  const size = Math.max(240, Math.floor(Math.min(innerW, targetH)));
  wrap.style.width = size + "px";
  wrap.style.height = size + "px";
  if (title) title.style.maxWidth = size + "px";
  if (legend) legend.style.maxWidth = size + "px";
}

let mapFitRaf = 0;
function scheduleFitMap() {
  if (mapFitRaf) return;
  mapFitRaf = requestAnimationFrame(() => { mapFitRaf = 0; fitMap(); });
}
window.addEventListener("resize", () => { scheduleFitMap(); scrollActiveStashIntoView(); });

async function refresh() {
  try {
    const r = await fetch("/api/state", { cache: "no-store" }); state = await r.json(); render();
    const pill = $("statusPill");
    if (pill.dataset.offline === "1") { delete pill.dataset.offline; updateStatusPill(); }
  } catch (e) {
    const pill = $("statusPill"); pill.dataset.offline = "1"; updateStatusPill();
  }
}

async function setStash(page) {
  await fetch("/api/stash/select", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ page }) });
  hideMapTooltip();
  refresh();
}

async function addStash() {
  await fetch("/api/stash/add", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
  hideMapTooltip();
  refresh();
}

async function clearStash() {
  await fetch("/api/stash/clear", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
  hideMapTooltip();
  refresh();
}

function flashNote(text, ok = true) {
  const note = $("settingsNote");
  note.textContent = text;
  note.className = "save-note " + (ok ? "ok" : "err");
  if (ok) setTimeout(() => { if (note.textContent === text) { note.textContent = ""; note.className = "save-note"; } }, 2500);
}

function openModal(id) { const el = $(id); if (el) el.hidden = false; }
function closeModal(id) { const el = $(id); if (el) el.hidden = true; }

function openWelcome() {
  $("welcomeDontShow").checked = !!(state.settings && state.settings.welcome_hidden);
  openModal("welcomeModal");
}

async function closeWelcomeAndSave() {
  closeModal("welcomeModal");
  const wantHidden = $("welcomeDontShow").checked;
  const current = !!(state.settings && state.settings.welcome_hidden);
  if (wantHidden === current) return;
  try {
    const r = await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ welcome_hidden: wantHidden }) });
    state = await r.json(); render();
  } catch (e) { /* silencioso */ }
}

["setLang", "setLeague"].forEach((id) => $(id).addEventListener("change", () => { settingsDirty = true; }));
$("setTheme").addEventListener("change", () => { settingsDirty = true; applyTheme($("setTheme").value); });
$("setSoundHigh").addEventListener("change", () => { settingsDirty = true; });
$("setSoundMid").addEventListener("change", () => { settingsDirty = true; });
$("setSoundRank").addEventListener("change", () => { settingsDirty = true; });
$("setSoundChampion").addEventListener("change", () => { settingsDirty = true; });
$("setSoundComplete").addEventListener("change", () => { settingsDirty = true; });
$("setSoundAlert").addEventListener("change", () => { settingsDirty = true; });
SOUND_SELECT_IDS.forEach((id) => $(id).addEventListener("change", () => { settingsDirty = true; }));
$("setVolume").addEventListener("input", () => {
  settingsDirty = true;
  $("volLabel").textContent = `${$("setVolume").value}%`;
});

$("btnSettings").addEventListener("click", () => {
  settingsDirty = false;
  renderSettingsMeta();
  openModal("settingsModal");
});
$("btnCloseSettings").addEventListener("click", () => { settingsDirty = false; closeModal("settingsModal"); renderSettingsMeta(); });
$("btnCloseConfirm").addEventListener("click", () => closeModal("confirmModal"));
$("btnCancelNew").addEventListener("click", () => closeModal("confirmModal"));
$("btnCloseClear").addEventListener("click", () => closeModal("clearModal"));
$("btnCancelClear").addEventListener("click", () => closeModal("clearModal"));
$("btnConfirmClear").addEventListener("click", async () => {
  closeModal("clearModal");
  await clearStash();
});
$("btnClearStash").addEventListener("click", () => openModal("clearModal"));
$("btnAddStash").addEventListener("click", () => addStash());
$("btnConfirmNew").addEventListener("click", async () => {
  closeModal("confirmModal");
  await fetch("/api/session/new", { method: "POST" });
  hideMapTooltip();
  refresh();
});
$("btnHelp").addEventListener("click", openWelcome);
$("btnHelpFromSettings").addEventListener("click", openWelcome);
$("btnCloseWelcome").addEventListener("click", closeWelcomeAndSave);
$("btnWelcomeStart").addEventListener("click", closeWelcomeAndSave);
$("btnUpdate").addEventListener("click", () => {
  openModal("updateModal");
  const st = state && state.update && state.update.status;
  if (["checking", "downloading", "verifying", "installing"].includes(st)) { renderUpdate(); return; }
  checkForUpdate();
});
$("btnUpdateCheck").addEventListener("click", () => checkForUpdate());
$("btnUpdateInstall").addEventListener("click", () => installUpdate());
$("btnUpdateNow").addEventListener("click", () => installUpdate());
$("btnUpdateDetails").addEventListener("click", () => { openModal("updateModal"); renderUpdate(); });
$("btnUpdateDismiss").addEventListener("click", () => dismissUpdate());
$("btnCloseUpdate").addEventListener("click", () => closeModal("updateModal"));
$("btnCloseWhatsNew").addEventListener("click", () => closeWhatsNewAndAck());
$("btnWhatsNewOk").addEventListener("click", () => closeWhatsNewAndAck());
$("btnSupport").addEventListener("click", () => openModal("supportModal"));
$("footerSupport").addEventListener("click", (e) => { e.preventDefault(); openModal("supportModal"); });
$("btnCloseSupport").addEventListener("click", () => closeModal("supportModal"));
$("btnSupportClose").addEventListener("click", () => closeModal("supportModal"));
$("btnNoticeOk").addEventListener("click", () => closeModal("noticeModal"));
$("btnCopyBtc").addEventListener("click", () => copySupportValue(String((state && state.support_bitcoin) || ""), $("btnCopyBtc")));
$("btnCopyPix").addEventListener("click", () => copySupportValue(String((state && state.support_pix) || ""), $("btnCopyPix")));
document.querySelectorAll(".modal-overlay").forEach((overlay) => {
  overlay.addEventListener("click", (e) => {
    if (e.target !== overlay) return;
    if (overlay.id === "welcomeModal") closeWelcomeAndSave();
    else if (overlay.id === "confirmModal") closeModal("confirmModal");
    else if (overlay.id === "clearModal") closeModal("clearModal");
    else if (overlay.id === "supportModal") closeModal("supportModal");
    else if (overlay.id === "updateModal") closeModal("updateModal");
    else if (overlay.id === "whatsNewModal") closeWhatsNewAndAck();
    else if (overlay.id === "noticeModal") return;
    else { settingsDirty = false; closeModal(overlay.id); renderSettingsMeta(); }
  });
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  if (!$("noticeModal").hidden) return;
  if (!$("supportModal").hidden) closeModal("supportModal");
  else if (!$("clearModal").hidden) closeModal("clearModal");
  else if (!$("confirmModal").hidden) closeModal("confirmModal");
  else if (!$("updateModal").hidden) closeModal("updateModal");
  else if (!$("whatsNewModal").hidden) closeWhatsNewAndAck();
  else if (!$("welcomeModal").hidden) closeWelcomeAndSave();
  else if (!$("settingsModal").hidden) { settingsDirty = false; closeModal("settingsModal"); renderSettingsMeta(); }
});

$("btnSaveSettings").addEventListener("click", async () => {
  const body = {
    language: $("setLang").value,
    theme: $("setTheme").value,
    league: $("setLeague").value,
    sound_high: $("setSoundHigh").checked,
    sound_medium: $("setSoundMid").checked,
    sound_volume: Number($("setVolume").value) / 100,
    sound_high_kind: $("setSoundHighKind").value,
    sound_medium_kind: $("setSoundMidKind").value,
    sound_rank: $("setSoundRank").checked,
    sound_rank_kind: $("setSoundRankKind").value,
    sound_champion: $("setSoundChampion").checked,
    sound_champion_kind: $("setSoundChampionKind").value,
    sound_complete: $("setSoundComplete").checked,
    sound_complete_kind: $("setSoundCompleteKind").value,
    sound_alert: $("setSoundAlert").checked,
    sound_alert_kind: $("setSoundAlertKind").value,
  };
  try {
    const r = await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    state = await r.json();
    settingsDirty = false;
    render();
    flashNote(t("saveDone"));
  } catch (e) { flashNote(t("saveFailed"), false); }
});

async function testSound(kind) {
  try {
    const r = await fetch("/api/sound/test", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kind, volume: Number($("setVolume").value) / 100 }) });
    const data = await r.json();
    if (!data.ok) flashNote(t("soundUnavailable"), false);
  } catch (e) { flashNote(t("soundTestFailed"), false); }
}
$("btnTestHigh").addEventListener("click", () => testSound($("setSoundHighKind").value));
$("btnTestMid").addEventListener("click", () => testSound($("setSoundMidKind").value));
$("btnTestRank").addEventListener("click", () => testSound($("setSoundRankKind").value));
$("btnTestChampion").addEventListener("click", () => testSound($("setSoundChampionKind").value));
$("btnTestComplete").addEventListener("click", () => testSound($("setSoundCompleteKind").value));
$("btnTestAlert").addEventListener("click", () => testSound($("setSoundAlertKind").value));

// tooltip do mapa (tema do app)
const stashOverlayEl = $("stashOverlay");
stashOverlayEl.addEventListener("mousemove", (ev) => {
  mapTipX = ev.clientX;
  mapTipY = ev.clientY;
  const el = ev.target && ev.target.closest ? ev.target.closest("[data-item-id]") : null;
  if (!el || !state) { hideMapTooltip(); return; }
  const it = state.items.find((x) => String(x.id) === String(el.dataset.itemId));
  if (!it) { hideMapTooltip(); return; }
  const tip = $("mapTooltip");
  const id = String(it.id);
  if (mapTipId !== id) {
    mapTipId = id;
    const html = mapTooltipHtml(it);
    tip.innerHTML = html;
    tip.dataset.html = html;
    tip.className = `map-tooltip tier-${it.status !== "done" ? "pending" : (it.tier || "unknown")}`;
    tip.hidden = false;
  }
  placeMapTooltip();
});
stashOverlayEl.addEventListener("mouseleave", hideMapTooltip);
window.addEventListener("scroll", hideMapTooltip, true);
window.addEventListener("blur", hideMapTooltip);

$("btnNew").addEventListener("click", () => openModal("confirmModal"));
$("btnNewStash").addEventListener("click", () => openModal("confirmModal"));
$("btnReport").addEventListener("click", () => { window.location = "/api/report.md"; });
$("btnRates").addEventListener("click", async () => {
  const btn = $("btnRates"), note = $("ratesNote");
  btn.disabled = true; btn.textContent = t("refreshLoading");
  try {
    const r = await fetch("/api/rates/refresh", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    state = await r.json(); render();
    const ok = !!state.rates_refreshed;
    const msg = ok ? t("ratesUpdated") : t("ratesFailed");
    note.textContent = msg;
    note.className = "save-note " + (ok ? "ok" : "err");
    setTimeout(() => { if (note.textContent === msg) { note.textContent = ""; note.className = "save-note"; } }, 3000);
  } catch (e) {
    note.textContent = t("ratesFailed"); note.className = "save-note err";
  } finally { btn.disabled = false; btn.textContent = t("refreshRates"); }
});
initTierIcons();
refresh(); setInterval(refresh, 1500);
