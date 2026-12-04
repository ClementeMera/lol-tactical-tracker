(() => {
  "use strict";

  const DEFAULT_RIOT_ID = "EKKO ARCANE MVP#0000";
  const DEFAULT_REGION = "LAS";
  const RECENT_STORAGE_KEY = "lol_tactical_recent_profiles_v2";
  const SESSION_API_KEY_STORAGE = "lol_tactical_session_riot_key";
  const MAX_RECENT_PROFILES = 5;

  const dom = {
    form: document.getElementById("search-form"),
    input: document.getElementById("riot-id-input"),
    regionSelect: document.getElementById("region-select"),
    count: document.getElementById("match-count"),
    analyzeBtn: document.getElementById("analyze-btn"),
    quickDemoBtn: document.getElementById("quick-demo-btn"),

    toggleApiKeyBtn: document.getElementById("toggle-apikey-btn"),
    apiKeyStatusDot: document.getElementById("apikey-status-dot"),
    apiKeyDrawer: document.getElementById("apikey-drawer"),
    sessionApiKeyInput: document.getElementById("session-apikey-input"),
    saveApiKeyBtn: document.getElementById("save-apikey-btn"),
    clearApiKeyBtn: document.getElementById("clear-apikey-btn"),

    recentBar: document.getElementById("recent-searches-bar"),
    recentChips: document.getElementById("recent-chips"),
    banner: document.getElementById("feedback-banner"),

    playerHeader: document.getElementById("player-header"),
    playerIconImg: document.getElementById("player-icon-img"),
    playerIconFallback: document.getElementById("player-icon-fallback"),
    playerLevelBadge: document.getElementById("player-level-badge"),
    playerRiotId: document.getElementById("player-riot-id"),
    playerRegionPill: document.getElementById("player-region-pill"),
    patchPill: document.getElementById("patch-pill"),
    sourcePill: document.getElementById("source-pill"),
    sourceNotice: document.getElementById("source-notice"),
    streakBadge: document.getElementById("streak-badge"),
    sampleSummary: document.getElementById("sample-summary"),

    kpiSection: document.getElementById("kpi-section"),
    kpiWinrate: document.getElementById("kpi-winrate"),
    kpiRecord: document.getElementById("kpi-record"),
    kpiKda: document.getElementById("kpi-kda"),
    kpiKdaSplit: document.getElementById("kpi-kda-split"),
    kpiKp: document.getElementById("kpi-kp"),
    kpiCs: document.getElementById("kpi-cs"),
    kpiDpm: document.getElementById("kpi-dpm"),
    kpiVspm: document.getElementById("kpi-vspm"),
    kpiGpm: document.getElementById("kpi-gpm"),
    kpiConsistency: document.getElementById("kpi-consistency"),
    kpiConsistencyRating: document.getElementById("kpi-consistency-rating"),
    kpiConsistencyStd: document.getElementById("kpi-consistency-std"),
    consistencyFill: document.getElementById("consistency-fill"),

    chartsSection: document.getElementById("charts-section"),
    coachingSection: document.getElementById("coaching-section"),
    primaryRolePill: document.getElementById("primary-role-pill"),
    globalPlanGrid: document.getElementById("global-plan-grid"),
    resourcesGrid: document.getElementById("resources-grid"),

    breakdownSection: document.getElementById("breakdown-section"),
    rolesList: document.getElementById("roles-list"),
    championsTbody: document.getElementById("champions-tbody"),

    historySection: document.getElementById("history-section"),
    matchesTbody: document.getElementById("matches-tbody"),
    filterBtns: Array.from(document.querySelectorAll(".filter-btn")),
  };

  let evolutionChart = null;
  let championChart = null;
  let currentMatches = [];
  let currentFilter = "all";
  let expandedMatchIds = new Set();

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function parseRiotId(rawValue) {
    const trimmed = rawValue.trim();
    const hashIndex = trimmed.lastIndexOf("#");
    if (hashIndex <= 0 || hashIndex === trimmed.length - 1) {
      return null;
    }
    const gameName = trimmed.slice(0, hashIndex).trim();
    const tagLine = trimmed.slice(hashIndex + 1).trim();
    if (!gameName || !tagLine) {
      return null;
    }
    return { gameName, tagLine };
  }

  /* --- Session API Key Management --- */
  function getSessionApiKey() {
    try {
      return (sessionStorage.getItem(SESSION_API_KEY_STORAGE) || "").trim();
    } catch {
      return "";
    }
  }

  function setSessionApiKey(key) {
    const clean = (key || "").trim();
    try {
      if (clean) {
        sessionStorage.setItem(SESSION_API_KEY_STORAGE, clean);
      } else {
        sessionStorage.removeItem(SESSION_API_KEY_STORAGE);
      }
    } catch {
      // Ignorar si sessionStorage no está disponible
    }
    syncApiKeyIndicator();
  }

  function syncApiKeyIndicator() {
    const active = Boolean(getSessionApiKey());
    dom.apiKeyStatusDot.classList.toggle("active", active);
    dom.sessionApiKeyInput.value = getSessionApiKey();
  }

  function setApiKeyDrawerOpen(open) {
    dom.apiKeyDrawer.classList.toggle("hidden", !open);
    dom.toggleApiKeyBtn.setAttribute("aria-expanded", String(open));
    if (open) {
      dom.sessionApiKeyInput.focus();
    }
  }

  /* --- Recent Searches (localStorage) --- */
  function loadRecentProfiles() {
    try {
      const raw = localStorage.getItem(RECENT_STORAGE_KEY);
      const parsed = JSON.parse(raw || "[]");
      return Array.isArray(parsed) ? parsed.slice(0, MAX_RECENT_PROFILES) : [];
    } catch {
      return [];
    }
  }

  function saveRecentProfile(riotId, region) {
    const cleanRegion = (region || DEFAULT_REGION).toUpperCase();
    const list = loadRecentProfiles().filter(
      (item) =>
        !(
          item.riotId.toLowerCase() === riotId.toLowerCase() &&
          item.region.toUpperCase() === cleanRegion
        )
    );
    list.unshift({ riotId, region: cleanRegion });
    const trimmed = list.slice(0, MAX_RECENT_PROFILES);
    try {
      localStorage.setItem(RECENT_STORAGE_KEY, JSON.stringify(trimmed));
    } catch {
      // Ignorar errores de cuota
    }
    renderRecentChips();
  }

  function removeRecentProfile(riotId, region) {
    const filtered = loadRecentProfiles().filter(
      (item) =>
        !(
          item.riotId.toLowerCase() === riotId.toLowerCase() &&
          item.region.toUpperCase() === region.toUpperCase()
        )
    );
    try {
      localStorage.setItem(RECENT_STORAGE_KEY, JSON.stringify(filtered));
    } catch {
      // Ignorar
    }
    renderRecentChips();
  }

  function renderRecentChips() {
    const items = loadRecentProfiles();
    if (!items.length) {
      dom.recentBar.classList.add("hidden");
      dom.recentChips.innerHTML = "";
      return;
    }

    dom.recentBar.classList.remove("hidden");
    dom.recentChips.innerHTML = items
      .map(
        (item, idx) => `
        <div class="recent-chip" data-recent-idx="${idx}" role="button" tabindex="0">
          <span>${escapeHtml(item.riotId)}</span>
          <span class="recent-chip-region">${escapeHtml(item.region)}</span>
          <button
            type="button"
            class="recent-chip-remove"
            data-remove-idx="${idx}"
            aria-label="Quitar ${escapeHtml(item.riotId)}"
            title="Quitar de recientes"
          >&times;</button>
        </div>
      `
      )
      .join("");
  }

  /* --- Banners & Loading --- */
  function showBannerHtml(html, type) {
    dom.banner.innerHTML = html;
    dom.banner.className = `banner banner-${type}`;
  }

  function showBanner(message, type) {
    showBannerHtml(`<div class="banner-content"><span>${escapeHtml(message)}</span></div>`, type);
  }

  function hideBanner() {
    dom.banner.className = "banner hidden";
    dom.banner.innerHTML = "";
  }

  function setLoading(isLoading) {
    dom.analyzeBtn.disabled = isLoading;
    dom.quickDemoBtn.disabled = isLoading;
    dom.analyzeBtn.textContent = isLoading ? "Analizando..." : "Buscar mi perfil";
  }

  function setSectionsVisible(visible) {
    const sections = [
      dom.playerHeader,
      dom.kpiSection,
      dom.chartsSection,
      dom.coachingSection,
      dom.breakdownSection,
      dom.historySection,
    ];
    sections.forEach((sec) => {
      sec.classList.toggle("hidden", !visible);
      if (visible) {
        sec.classList.remove("fade-in");
        void sec.offsetWidth;
        sec.classList.add("fade-in");
      }
    });
  }

  function tagVariantClass(tag) {
    const normalized = tag.toLowerCase();
    if (normalized.includes("visión")) return "vision";
    if (normalized.includes("temprano") || normalized.includes("objetivo")) return "early";
    if (normalized.includes("daño")) return "damage";
    if (normalized.includes("participación") || normalized.includes("inmortal")) return "kp";
    return "";
  }

  /* --- Renderers --- */
  function renderPlayerHeader(data) {
    const { player, source, notice, summary, coaching } = data;
    const initials = player.game_name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0].toUpperCase())
      .join("");

    dom.playerIconFallback.textContent = initials || "LP";
    if (player.profile_icon_url) {
      dom.playerIconImg.src = player.profile_icon_url;
      dom.playerIconImg.alt = `Icono de ${player.riot_id}`;
      dom.playerIconImg.classList.remove("hidden");
      dom.playerIconFallback.classList.add("hidden");
    } else {
      dom.playerIconImg.classList.add("hidden");
      dom.playerIconFallback.classList.remove("hidden");
    }

    dom.playerLevelBadge.textContent = `Nv. ${player.summoner_level || 1}`;
    dom.playerRiotId.textContent = player.riot_id;
    dom.playerRegionPill.textContent = player.region || DEFAULT_REGION;
    dom.patchPill.textContent = `Parche ${player.ddragon_version || "Live"}`;
    dom.sourceNotice.textContent = notice || "";
    dom.sampleSummary.textContent = `${summary.total_matches} partidas (${summary.wins}V - ${summary.losses}D)`;

    if (source === "riot_api") {
      dom.sourcePill.textContent = "Riot API en vivo";
      dom.sourcePill.className = "pill pill-source live";
    } else if (source === "demo_cache") {
      dom.sourcePill.textContent = "Modo Demo (Caché SQLite)";
      dom.sourcePill.className = "pill pill-source demo";
    } else {
      dom.sourcePill.textContent = "Caché SQLite (Fallback)";
      dom.sourcePill.className = "pill pill-source demo";
    }

    const streak = coaching?.streak || { type: "none", label: "Sin racha" };
    dom.streakBadge.textContent =
      streak.type === "win"
        ? `▲ ${streak.label}`
        : streak.type === "loss"
        ? `▼ ${streak.label}`
        : streak.label;
    dom.streakBadge.className = `streak-pill ${
      streak.type === "win"
        ? "streak-win"
        : streak.type === "loss"
        ? "streak-loss"
        : "streak-neutral"
    }`;
  }

  function renderKpis(summary, consistency) {
    dom.kpiWinrate.textContent = `${summary.winrate.toFixed(1)}%`;
    dom.kpiWinrate.className = `kpi-value ${summary.winrate >= 50 ? "text-win" : "text-loss"}`;
    dom.kpiRecord.textContent = `${summary.wins} Victorias · ${summary.losses} Derrotas`;

    dom.kpiKda.textContent = `${summary.avg_kda.toFixed(2)}:1`;
    dom.kpiKdaSplit.textContent = `${summary.avg_kills} / ${summary.avg_deaths} / ${summary.avg_assists}`;

    dom.kpiKp.textContent = `${summary.avg_kp.toFixed(1)}%`;
    dom.kpiCs.textContent = summary.avg_cs_per_min.toFixed(2);
    dom.kpiDpm.textContent = Math.round(summary.avg_dpm).toLocaleString("es-CL");
    dom.kpiVspm.textContent = summary.avg_vspm.toFixed(2);
    dom.kpiGpm.textContent = Math.round(summary.avg_gpm).toLocaleString("es-CL");

    dom.kpiConsistency.textContent = `${consistency.index.toFixed(1)} / 100`;
    dom.kpiConsistencyRating.textContent = consistency.rating;
    dom.consistencyFill.style.width = `${Math.max(0, Math.min(100, consistency.index))}%`;
    dom.kpiConsistencyStd.textContent = `Desv. estándar: ${consistency.std_dev.toFixed(2)} · Puntaje medio: ${consistency.avg_performance_score}`;
  }

  function renderEvolutionChart(evolution) {
    const ctx = document.getElementById("evolution-chart");
    if (!ctx || typeof Chart === "undefined") return;

    if (evolutionChart) {
      evolutionChart.destroy();
    }

    const labels = evolution.map((item) => item.short_label);
    const kdaValues = evolution.map((item) => item.kda);
    const csValues = evolution.map((item) => item.cs_per_min);
    const pointColors = evolution.map((item) => (item.win ? "#34d399" : "#fb7185"));

    evolutionChart = new Chart(ctx, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "KDA",
            data: kdaValues,
            yAxisID: "yKda",
            borderColor: "#38bdf8",
            backgroundColor: "rgba(56, 189, 248, 0.13)",
            borderWidth: 2.5,
            tension: 0.34,
            fill: true,
            pointRadius: 4.5,
            pointHoverRadius: 6.5,
            pointBackgroundColor: pointColors,
            pointBorderColor: "#070b13",
            pointBorderWidth: 1.5,
          },
          {
            label: "CS/min",
            data: csValues,
            yAxisID: "yCs",
            borderColor: "#dfb860",
            backgroundColor: "rgba(223, 184, 96, 0.08)",
            borderWidth: 2,
            borderDash: [5, 4],
            tension: 0.34,
            fill: false,
            pointRadius: 3.5,
            pointHoverRadius: 5.5,
            pointBackgroundColor: "#dfb860",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            labels: { color: "#cbd5e1", boxWidth: 12, usePointStyle: true },
          },
          tooltip: {
            backgroundColor: "rgba(9, 15, 29, 0.96)",
            borderColor: "rgba(148, 163, 184, 0.25)",
            borderWidth: 1,
            titleColor: "#f8fafc",
            bodyColor: "#cbd5e1",
            padding: 11,
            callbacks: {
              title: (items) => {
                const entry = evolution[items[0].dataIndex];
                const outcome = entry.win ? "Victoria" : "Derrota";
                return `${entry.short_label} · ${entry.champion} (${entry.role}) — ${outcome}`;
              },
              afterBody: (items) => {
                const entry = evolution[items[0].dataIndex];
                return `DPM: ${Math.round(entry.dpm)} | KP: ${entry.kp}% | Puntaje: ${entry.performance_score}`;
              },
            },
          },
        },
        scales: {
          x: {
            ticks: { color: "#94a3b8" },
            grid: { color: "rgba(148, 163, 184, 0.07)" },
          },
          yKda: {
            type: "linear",
            position: "left",
            beginAtZero: true,
            title: { display: true, text: "KDA", color: "#38bdf8" },
            ticks: { color: "#94a3b8" },
            grid: { color: "rgba(148, 163, 184, 0.07)" },
          },
          yCs: {
            type: "linear",
            position: "right",
            beginAtZero: true,
            title: { display: true, text: "CS/min", color: "#dfb860" },
            ticks: { color: "#94a3b8" },
            grid: { drawOnChartArea: false },
          },
        },
      },
    });
  }

  function renderChampionChart(byChampion) {
    const ctx = document.getElementById("champion-chart");
    if (!ctx || typeof Chart === "undefined") return;

    if (championChart) {
      championChart.destroy();
    }

    const topChamps = byChampion.slice(0, 7);
    const labels = topChamps.map((c) => `${c.champion} (${c.games})`);
    const winrates = topChamps.map((c) => c.winrate);
    const kdas = topChamps.map((c) => c.avg_kda);

    championChart = new Chart(ctx, {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "Winrate (%)",
            data: winrates,
            yAxisID: "yWr",
            backgroundColor: winrates.map((wr) =>
              wr >= 50 ? "rgba(52, 211, 153, 0.7)" : "rgba(251, 113, 133, 0.7)"
            ),
            borderColor: winrates.map((wr) => (wr >= 50 ? "#34d399" : "#fb7185")),
            borderWidth: 1,
            borderRadius: 7,
          },
          {
            label: "KDA promedio",
            data: kdas,
            yAxisID: "yKda",
            type: "line",
            borderColor: "#dfb860",
            backgroundColor: "#dfb860",
            borderWidth: 2.2,
            pointRadius: 4.5,
            tension: 0.25,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            labels: { color: "#cbd5e1", boxWidth: 12, usePointStyle: true },
          },
          tooltip: {
            backgroundColor: "rgba(9, 15, 29, 0.96)",
            borderColor: "rgba(148, 163, 184, 0.25)",
            borderWidth: 1,
            titleColor: "#f8fafc",
            bodyColor: "#cbd5e1",
            padding: 11,
            callbacks: {
              afterBody: (items) => {
                const champ = topChamps[items[0].dataIndex];
                return `CS/min: ${champ.avg_cs_per_min} | DPM: ${Math.round(champ.avg_dpm)} | KP: ${champ.avg_kp}%`;
              },
            },
          },
        },
        scales: {
          x: {
            ticks: { color: "#94a3b8" },
            grid: { display: false },
          },
          yWr: {
            type: "linear",
            position: "left",
            beginAtZero: true,
            max: 100,
            title: { display: true, text: "Winrate %", color: "#94a3b8" },
            ticks: { color: "#94a3b8", callback: (v) => `${v}%` },
            grid: { color: "rgba(148, 163, 184, 0.07)" },
          },
          yKda: {
            type: "linear",
            position: "right",
            beginAtZero: true,
            title: { display: true, text: "KDA", color: "#dfb860" },
            ticks: { color: "#94a3b8" },
            grid: { drawOnChartArea: false },
          },
        },
      },
    });
  }

  function renderGlobalCoaching(coaching) {
    const plan = coaching?.global_plan || [];
    const resources = coaching?.resources || [];
    const primaryRole = coaching?.primary_role || "FLEX";

    dom.primaryRolePill.textContent = `Rol principal: ${primaryRole}`;

    if (!plan.length) {
      dom.globalPlanGrid.innerHTML = `<p class="panel-subtitle">Juega más partidas para generar tu plan de mejora personalizado.</p>`;
    } else {
      dom.globalPlanGrid.innerHTML = plan
        .map((item, idx) => {
          const priorityClass = idx === 0 ? "high" : idx === 1 ? "medium" : "reinforce";
          return `
            <article class="habit-card">
              <div class="habit-top">
                <span class="habit-priority ${priorityClass}">${escapeHtml(item.priority)}</span>
                <span class="habit-category">${escapeHtml(item.category)}</span>
              </div>
              <h4>${escapeHtml(item.title)}</h4>
              <div class="habit-metrics">
                <span class="habit-metric-pill">${escapeHtml(item.metric_current)}</span>
                <span class="habit-metric-pill target">${escapeHtml(item.metric_target)}</span>
              </div>
              <p class="habit-action">${escapeHtml(item.action_plan)}</p>
            </article>
          `;
        })
        .join("");
    }

    dom.resourcesGrid.innerHTML = resources
      .map(
        (res) => `
          <a class="resource-card" href="${escapeHtml(res.url)}" target="_blank" rel="noopener noreferrer">
            <div>
              <div class="resource-head">
                <span class="resource-platform">${escapeHtml(res.platform)}</span>
                <span class="resource-focus">${escapeHtml(res.focus_tag)}</span>
              </div>
              <h4 style="margin-top: 0.55rem;">${escapeHtml(res.title)}</h4>
              <p class="resource-why" style="margin-top: 0.4rem;">${escapeHtml(res.why_recommended)}</p>
            </div>
            <span class="resource-link-cta">Abrir recurso gratuito ↗</span>
          </a>
        `
      )
      .join("");
  }

  function renderRoles(byRole) {
    if (!byRole.length) {
      dom.rolesList.innerHTML = `<p class="panel-subtitle">Sin datos de roles disponibles.</p>`;
      return;
    }

    dom.rolesList.innerHTML = byRole
      .map((role) => {
        const wrClass = role.winrate >= 50 ? "text-win" : "text-loss";
        return `
          <div class="role-item">
            <span class="role-name">${escapeHtml(role.role)}</span>
            <div class="role-metrics">
              <div><strong>${role.games}</strong> partidas · KDA <strong>${role.avg_kda.toFixed(2)}</strong></div>
              <div class="cell-sub">CS/m ${role.avg_cs_per_min.toFixed(2)} · DPM ${Math.round(role.avg_dpm)} · KP ${role.avg_kp.toFixed(1)}%</div>
            </div>
            <div class="role-wr ${wrClass}">
              ${role.winrate.toFixed(1)}%
              <span class="cell-sub">${role.wins}V-${role.losses}D</span>
            </div>
          </div>
        `;
      })
      .join("");
  }

  function renderChampionsTable(byChampion) {
    dom.championsTbody.innerHTML = byChampion
      .map((c) => {
        const wrClass = c.winrate >= 50 ? "text-win" : "text-loss";
        return `
          <tr>
            <td>
              <div class="champ-cell">
                <img
                  class="champ-icon champ-icon-sm"
                  src="${escapeHtml(c.champion_icon_url || "")}"
                  alt="${escapeHtml(c.champion)}"
                  loading="lazy"
                />
                <span class="cell-main">${escapeHtml(c.champion)}</span>
              </div>
            </td>
            <td class="mono">${c.games} <span class="cell-sub" style="display:inline">(${c.wins}V-${c.losses}D)</span></td>
            <td class="mono ${wrClass}">${c.winrate.toFixed(1)}%</td>
            <td class="mono">${c.avg_kda.toFixed(2)}</td>
            <td class="mono">${c.avg_cs_per_min.toFixed(2)}</td>
            <td class="mono">${Math.round(c.avg_dpm)}</td>
          </tr>
        `;
      })
      .join("");
  }

  function renderMatchCoachingHtml(match) {
    const tips = match.coaching_tips || [];
    const tipsHtml = tips
      .map((tip) => {
        const isStrength = tip.type === "strength";
        const cardClass = isStrength ? "tip-strength" : "tip-improve";
        const badgeClass = isStrength ? "strength" : "improve";
        const badgeText = isStrength ? "✓ Lo que hiciste bien" : "▲ Qué mejorar";
        return `
          <div class="tip-card ${cardClass}">
            <div class="tip-head">
              <span class="tip-badge ${badgeClass}">${badgeText}</span>
              <span class="tip-category">${escapeHtml(tip.category)}</span>
            </div>
            <div class="tip-title">${escapeHtml(tip.title)}</div>
            <p class="tip-detail">${escapeHtml(tip.detail)}</p>
          </div>
        `;
      })
      .join("");

    return `
      <div class="match-coaching-panel">
        <div class="match-mini-stats">
          <span class="mini-stat-chip">KP: <strong>${match.kp.toFixed(1)}%</strong></span>
          <span class="mini-stat-chip">DPM: <strong>${Math.round(match.dpm)}</strong> (${match.team_damage_share.toFixed(1)}% equipo)</span>
          <span class="mini-stat-chip">Oro/min: <strong>${Math.round(match.gpm)}</strong></span>
          <span class="mini-stat-chip">Daño a objetivos: <strong>${Number(match.objective_damage || 0).toLocaleString("es-CL")}</strong></span>
          <span class="mini-stat-chip">Torres: <strong>${match.turret_takedowns ?? 0}</strong></span>
          <span class="mini-stat-chip">Control Wards: <strong>${match.control_wards ?? 0}</strong></span>
          <span class="mini-stat-chip">Puntaje táctico: <strong>${match.performance_score}/100</strong></span>
        </div>
        <div class="match-tips-grid">${tipsHtml}</div>
      </div>
    `;
  }

  function renderMatchesTable() {
    const filtered = currentMatches.filter((m) => {
      if (currentFilter === "win") return m.win;
      if (currentFilter === "loss") return !m.win;
      return true;
    });

    if (!filtered.length) {
      dom.matchesTbody.innerHTML = `
        <tr>
          <td colspan="8" style="text-align:center; color: var(--text-muted); padding: 1.75rem;">
            No hay partidas que coincidan con el filtro seleccionado.
          </td>
        </tr>
      `;
      return;
    }

    dom.matchesTbody.innerHTML = filtered
      .map((m, idx) => {
        const matchKey = m.match_id || `match-${idx}`;
        const isExpanded = expandedMatchIds.has(matchKey);
        const resultClass = m.win ? "result-win" : "result-loss";
        const rowAccentClass = m.win ? "row-win" : "row-loss";
        const resultLabel = m.win ? "Victoria" : "Derrota";
        const tagsHtml = (m.tactical_tags || [])
          .map(
            (tag) =>
              `<span class="tactical-tag ${tagVariantClass(tag)}">${escapeHtml(tag)}</span>`
          )
          .join("");

        return `
          <tr class="match-row ${rowAccentClass}">
            <td>
              <span class="result-badge ${resultClass}">${resultLabel}</span>
              <span class="cell-sub">${escapeHtml(m.date_label)}</span>
            </td>
            <td>
              <div class="champ-cell">
                <img
                  class="champ-icon"
                  src="${escapeHtml(m.champion_icon_url || "")}"
                  alt="${escapeHtml(m.champion)}"
                  loading="lazy"
                />
                <div>
                  <span class="cell-main">${escapeHtml(m.champion)}</span>
                  <span class="cell-sub">${escapeHtml(m.role)}</span>
                </div>
              </div>
            </td>
            <td>
              <span class="cell-main">${escapeHtml(m.queue_name)}</span>
              <span class="cell-sub mono">${escapeHtml(m.duration_formatted)}</span>
            </td>
            <td class="mono">
              <span class="cell-main">${m.kills} / ${m.deaths} / ${m.assists}</span>
              <span class="cell-sub">${m.kda.toFixed(2)} KDA</span>
            </td>
            <td class="mono">
              <span class="cell-main">${m.cs_per_min.toFixed(2)}/m</span>
              <span class="cell-sub">${m.cs} CS</span>
            </td>
            <td class="mono">
              <span class="cell-main">${m.vspm.toFixed(2)} VSPM</span>
              <span class="cell-sub">${m.vision_score} pts · ${m.control_wards ?? 0} CW</span>
            </td>
            <td><div class="tags-wrap">${tagsHtml}</div></td>
            <td class="col-action">
              <button
                type="button"
                class="coach-toggle-btn"
                data-toggle-match="${escapeHtml(matchKey)}"
                aria-expanded="${isExpanded}"
              >
                <span>${isExpanded ? "Ocultar consejos" : "Ver análisis y consejos"}</span>
                <span class="chevron" aria-hidden="true">▼</span>
              </button>
            </td>
          </tr>
          <tr class="coaching-detail-row ${isExpanded ? "" : "hidden"}" data-detail-match="${escapeHtml(matchKey)}">
            <td colspan="8">${renderMatchCoachingHtml(m)}</td>
          </tr>
        `;
      })
      .join("");
  }

  /* --- Data Fetching --- */
  async function analyzePlayer(riotIdText, regionOverride = null, options = {}) {
    const parsed = parseRiotId(riotIdText);
    if (!parsed) {
      showBanner(
        "Formato inválido. Ingresa tu Riot ID como Nombre#TAG (ejemplo: TuNombre#LAS o EKKO ARCANE MVP#0000).",
        "error"
      );
      return;
    }

    const region = (regionOverride || dom.regionSelect.value || DEFAULT_REGION).toUpperCase();
    dom.regionSelect.value = region;
    dom.input.value = `${parsed.gameName}#${parsed.tagLine}`;

    const count = Number(dom.count.value) || 15;
    const sessionKey = getSessionApiKey();
    const headers = {};
    if (sessionKey) {
      headers["X-Riot-Api-Key"] = sessionKey;
    }

    setLoading(true);
    showBanner(
      `Consultando rendimiento táctico y coaching de ${parsed.gameName}#${parsed.tagLine} (${region})...`,
      "loading"
    );

    try {
      const encodedName = encodeURIComponent(parsed.gameName);
      const encodedTag = encodeURIComponent(parsed.tagLine);
      const url = `/api/player/${encodedName}/${encodedTag}?count=${count}&region=${encodeURIComponent(region)}`;
      const response = await fetch(url, { headers });
      const payload = await response.json().catch(() => ({}));

      if (!response.ok) {
        if (response.status === 403 && payload.detail && typeof payload.detail === "object") {
          const msg = payload.detail.message || "RIOT_API_KEY ausente o expirada (HTTP 403).";
          const hint = payload.detail.hint || "";
          showBannerHtml(
            `
              <div class="banner-content">
                <strong>Se necesita una Riot API Key activa para buscar perfiles nuevos</strong>
                <span>${escapeHtml(msg)}</span>
                <span>${escapeHtml(hint)}</span>
              </div>
              <div class="banner-actions">
                <button type="button" class="btn btn-primary btn-sm" id="banner-open-key-btn">
                  Pegar API Key temporal
                </button>
                <a class="btn btn-secondary btn-sm" href="https://developer.riotgames.com/" target="_blank" rel="noopener noreferrer">
                  Ir a Riot Developer Portal ↗
                </a>
              </div>
            `,
            "warning"
          );
          const openBtn = document.getElementById("banner-open-key-btn");
          if (openBtn) {
            openBtn.addEventListener("click", () => setApiKeyDrawerOpen(true));
          }
          return;
        }
        const message =
          typeof payload.detail === "string"
            ? payload.detail
            : `Error HTTP ${response.status} al consultar el servidor.`;
        throw new Error(message);
      }

      hideBanner();
      currentMatches = payload.matches || [];
      currentFilter = "all";
      expandedMatchIds = new Set();
      // Abrir por defecto el coaching de la partida más reciente para destacar la función
      if (currentMatches.length > 0) {
        expandedMatchIds.add(currentMatches[0].match_id || "match-0");
      }

      dom.filterBtns.forEach((btn) =>
        btn.classList.toggle("active", btn.dataset.filter === "all")
      );

      renderPlayerHeader(payload);
      renderKpis(payload.summary, payload.consistency);
      renderEvolutionChart(payload.evolution || []);
      renderChampionChart(payload.by_champion || []);
      renderGlobalCoaching(payload.coaching || {});
      renderRoles(payload.by_role || []);
      renderChampionsTable(payload.by_champion || []);
      renderMatchesTable();
      setSectionsVisible(true);

      if (!options.skipSaveRecent) {
        saveRecentProfile(payload.player.riot_id, payload.player.region || region);
      }
    } catch (error) {
      showBanner(error.message || "No se pudo completar el análisis.", "error");
    } finally {
      setLoading(false);
    }
  }

  /* --- Events --- */
  dom.playerIconImg.addEventListener("error", () => {
    dom.playerIconImg.classList.add("hidden");
    dom.playerIconFallback.classList.remove("hidden");
  });

  dom.form.addEventListener("submit", (event) => {
    event.preventDefault();
    analyzePlayer(dom.input.value, dom.regionSelect.value);
  });

  dom.quickDemoBtn.addEventListener("click", () => {
    analyzePlayer(DEFAULT_RIOT_ID, DEFAULT_REGION);
  });

  dom.toggleApiKeyBtn.addEventListener("click", () => {
    const isHidden = dom.apiKeyDrawer.classList.contains("hidden");
    setApiKeyDrawerOpen(isHidden);
  });

  dom.saveApiKeyBtn.addEventListener("click", () => {
    setSessionApiKey(dom.sessionApiKeyInput.value);
    setApiKeyDrawerOpen(false);
    if (getSessionApiKey()) {
      showBanner(
        "API Key temporal aplicada para esta sesión. Ahora puedes buscar cualquier perfil.",
        "loading"
      );
      setTimeout(() => {
        if (dom.banner.classList.contains("banner-loading")) hideBanner();
      }, 3000);
    }
  });

  dom.clearApiKeyBtn.addEventListener("click", () => {
    setSessionApiKey("");
    setApiKeyDrawerOpen(false);
  });

  dom.recentChips.addEventListener("click", (event) => {
    const removeBtn = event.target.closest("[data-remove-idx]");
    if (removeBtn) {
      event.stopPropagation();
      const idx = Number(removeBtn.dataset.removeIdx);
      const list = loadRecentProfiles();
      if (list[idx]) {
        removeRecentProfile(list[idx].riotId, list[idx].region);
      }
      return;
    }

    const chip = event.target.closest("[data-recent-idx]");
    if (chip) {
      const idx = Number(chip.dataset.recentIdx);
      const list = loadRecentProfiles();
      if (list[idx]) {
        analyzePlayer(list[idx].riotId, list[idx].region);
      }
    }
  });

  dom.filterBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      currentFilter = btn.dataset.filter || "all";
      dom.filterBtns.forEach((b) => b.classList.toggle("active", b === btn));
      renderMatchesTable();
    });
  });

  dom.matchesTbody.addEventListener("click", (event) => {
    const toggleBtn = event.target.closest("[data-toggle-match]");
    if (!toggleBtn) return;
    const matchKey = toggleBtn.dataset.toggleMatch;
    if (!matchKey) return;

    if (expandedMatchIds.has(matchKey)) {
      expandedMatchIds.delete(matchKey);
    } else {
      expandedMatchIds.add(matchKey);
    }
    renderMatchesTable();
  });

  window.addEventListener("DOMContentLoaded", () => {
    syncApiKeyIndicator();
    renderRecentChips();
    analyzePlayer(DEFAULT_RIOT_ID, DEFAULT_REGION);
  });
})();
