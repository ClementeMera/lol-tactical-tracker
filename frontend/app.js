(() => {
  "use strict";

  const DEFAULT_RIOT_ID = "EKKO ARCANE MVP#0000";

  const dom = {
    form: document.getElementById("search-form"),
    input: document.getElementById("riot-id-input"),
    count: document.getElementById("match-count"),
    analyzeBtn: document.getElementById("analyze-btn"),
    quickDemoBtn: document.getElementById("quick-demo-btn"),
    banner: document.getElementById("feedback-banner"),

    playerHeader: document.getElementById("player-header"),
    playerAvatar: document.getElementById("player-avatar"),
    playerRiotId: document.getElementById("player-riot-id"),
    sourcePill: document.getElementById("source-pill"),
    sourceNotice: document.getElementById("source-notice"),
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
    breakdownSection: document.getElementById("breakdown-section"),
    historySection: document.getElementById("history-section"),

    rolesList: document.getElementById("roles-list"),
    championsTbody: document.getElementById("champions-tbody"),
    matchesTbody: document.getElementById("matches-tbody"),
    filterBtns: Array.from(document.querySelectorAll(".filter-btn")),
  };

  let evolutionChart = null;
  let championChart = null;
  let currentMatches = [];
  let currentFilter = "all";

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

  function showBanner(message, type) {
    dom.banner.textContent = message;
    dom.banner.className = `banner banner-${type}`;
  }

  function hideBanner() {
    dom.banner.className = "banner hidden";
    dom.banner.textContent = "";
  }

  function setLoading(isLoading) {
    dom.analyzeBtn.disabled = isLoading;
    dom.quickDemoBtn.disabled = isLoading;
    dom.analyzeBtn.textContent = isLoading ? "Analizando..." : "Analizar";
  }

  function setSectionsVisible(visible) {
    const method = visible ? "remove" : "add";
    dom.playerHeader.classList[method]("hidden");
    dom.kpiSection.classList[method]("hidden");
    dom.chartsSection.classList[method]("hidden");
    dom.breakdownSection.classList[method]("hidden");
    dom.historySection.classList[method]("hidden");
  }

  function tagVariantClass(tag) {
    const normalized = tag.toLowerCase();
    if (normalized.includes("visión")) return "vision";
    if (normalized.includes("temprano") || normalized.includes("objetivo")) return "early";
    if (normalized.includes("daño")) return "damage";
    if (normalized.includes("participación") || normalized.includes("inmortal")) return "kp";
    return "";
  }

  function renderPlayerHeader(data) {
    const { player, source, notice, summary } = data;
    const initials = player.game_name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0].toUpperCase())
      .join("");

    dom.playerAvatar.textContent = initials || "LP";
    dom.playerRiotId.textContent = player.riot_id;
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
    const pointColors = evolution.map((item) => (item.win ? "#34d399" : "#f87171"));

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
            backgroundColor: "rgba(56, 189, 248, 0.14)",
            borderWidth: 2.5,
            tension: 0.32,
            fill: true,
            pointRadius: 4.5,
            pointHoverRadius: 6.5,
            pointBackgroundColor: pointColors,
            pointBorderColor: "#090d14",
            pointBorderWidth: 1.5,
          },
          {
            label: "CS/min",
            data: csValues,
            yAxisID: "yCs",
            borderColor: "#e5be5c",
            backgroundColor: "rgba(229, 190, 92, 0.08)",
            borderWidth: 2,
            borderDash: [5, 4],
            tension: 0.32,
            fill: false,
            pointRadius: 3.5,
            pointHoverRadius: 5.5,
            pointBackgroundColor: "#e5be5c",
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
            backgroundColor: "#0f172a",
            borderColor: "#293954",
            borderWidth: 1,
            titleColor: "#f8fafc",
            bodyColor: "#cbd5e1",
            padding: 10,
            callbacks: {
              title: (items) => {
                const idx = items[0].dataIndex;
                const entry = evolution[idx];
                const outcome = entry.win ? "Victoria" : "Derrota";
                return `${entry.short_label} · ${entry.champion} (${entry.role}) — ${outcome}`;
              },
              afterBody: (items) => {
                const idx = items[0].dataIndex;
                const entry = evolution[idx];
                return `DPM: ${Math.round(entry.dpm)} | KP: ${entry.kp}%`;
              },
            },
          },
        },
        scales: {
          x: {
            ticks: { color: "#94a3b8" },
            grid: { color: "rgba(148, 163, 184, 0.08)" },
          },
          yKda: {
            type: "linear",
            position: "left",
            beginAtZero: true,
            title: { display: true, text: "KDA", color: "#38bdf8" },
            ticks: { color: "#94a3b8" },
            grid: { color: "rgba(148, 163, 184, 0.08)" },
          },
          yCs: {
            type: "linear",
            position: "right",
            beginAtZero: true,
            title: { display: true, text: "CS/min", color: "#e5be5c" },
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
              wr >= 50 ? "rgba(52, 211, 153, 0.72)" : "rgba(248, 113, 113, 0.72)"
            ),
            borderColor: winrates.map((wr) => (wr >= 50 ? "#34d399" : "#f87171")),
            borderWidth: 1,
            borderRadius: 6,
          },
          {
            label: "KDA promedio",
            data: kdas,
            yAxisID: "yKda",
            type: "line",
            borderColor: "#e5be5c",
            backgroundColor: "#e5be5c",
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
            backgroundColor: "#0f172a",
            borderColor: "#293954",
            borderWidth: 1,
            titleColor: "#f8fafc",
            bodyColor: "#cbd5e1",
            padding: 10,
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
            ticks: {
              color: "#94a3b8",
              callback: (v) => `${v}%`,
            },
            grid: { color: "rgba(148, 163, 184, 0.08)" },
          },
          yKda: {
            type: "linear",
            position: "right",
            beginAtZero: true,
            title: { display: true, text: "KDA", color: "#e5be5c" },
            ticks: { color: "#94a3b8" },
            grid: { drawOnChartArea: false },
          },
        },
      },
    });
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
            <td class="cell-main">${escapeHtml(c.champion)}</td>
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

  function renderMatchesTable() {
    const filtered = currentMatches.filter((m) => {
      if (currentFilter === "win") return m.win;
      if (currentFilter === "loss") return !m.win;
      return true;
    });

    if (!filtered.length) {
      dom.matchesTbody.innerHTML = `
        <tr>
          <td colspan="10" style="text-align:center; color: var(--text-muted); padding: 1.5rem;">
            No hay partidas que coincidan con el filtro seleccionado.
          </td>
        </tr>
      `;
      return;
    }

    dom.matchesTbody.innerHTML = filtered
      .map((m) => {
        const resultClass = m.win ? "result-win" : "result-loss";
        const resultLabel = m.win ? "Victoria" : "Derrota";
        const tagsHtml = m.tactical_tags
          .map(
            (tag) =>
              `<span class="tactical-tag ${tagVariantClass(tag)}">${escapeHtml(tag)}</span>`
          )
          .join("");

        return `
          <tr>
            <td>
              <span class="result-badge ${resultClass}">${resultLabel}</span>
              <span class="cell-sub">${escapeHtml(m.date_label)}</span>
            </td>
            <td>
              <span class="cell-main">${escapeHtml(m.champion)}</span>
              <span class="cell-sub">${escapeHtml(m.role)}</span>
            </td>
            <td>
              <span class="cell-main">${escapeHtml(m.queue_name)}</span>
              <span class="cell-sub mono">${escapeHtml(m.duration_formatted)}</span>
            </td>
            <td class="mono">
              <span class="cell-main">${m.kills} / ${m.deaths} / ${m.assists}</span>
              <span class="cell-sub">${m.kda.toFixed(2)} KDA</span>
            </td>
            <td class="mono">${m.kp.toFixed(1)}%</td>
            <td class="mono">
              <span class="cell-main">${m.cs}</span>
              <span class="cell-sub">${m.cs_per_min.toFixed(2)}/m</span>
            </td>
            <td class="mono">${Math.round(m.dpm)}</td>
            <td class="mono">${m.vspm.toFixed(2)}</td>
            <td class="mono">${Math.round(m.gpm)}</td>
            <td><div class="tags-wrap">${tagsHtml}</div></td>
          </tr>
        `;
      })
      .join("");
  }

  async function analyzePlayer(riotIdText) {
    const parsed = parseRiotId(riotIdText);
    if (!parsed) {
      showBanner(
        "Formato inválido. Ingresa el Riot ID como Nombre#TAG (ejemplo: EKKO ARCANE MVP#0000).",
        "error"
      );
      return;
    }

    const count = Number(dom.count.value) || 15;
    setLoading(true);
    showBanner(`Consultando y procesando rendimiento táctico de ${parsed.gameName}#${parsed.tagLine}...`, "loading");

    try {
      const encodedName = encodeURIComponent(parsed.gameName);
      const encodedTag = encodeURIComponent(parsed.tagLine);
      const response = await fetch(`/api/player/${encodedName}/${encodedTag}?count=${count}`);

      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        const message = payload.detail || `Error HTTP ${response.status} al consultar el servidor.`;
        throw new Error(message);
      }

      hideBanner();
      currentMatches = payload.matches || [];
      currentFilter = "all";
      dom.filterBtns.forEach((btn) =>
        btn.classList.toggle("active", btn.dataset.filter === "all")
      );

      renderPlayerHeader(payload);
      renderKpis(payload.summary, payload.consistency);
      renderEvolutionChart(payload.evolution || []);
      renderChampionChart(payload.by_champion || []);
      renderRoles(payload.by_role || []);
      renderChampionsTable(payload.by_champion || []);
      renderMatchesTable();
      setSectionsVisible(true);
    } catch (error) {
      setSectionsVisible(false);
      showBanner(error.message || "No se pudo completar el análisis.", "error");
    } finally {
      setLoading(false);
    }
  }

  dom.form.addEventListener("submit", (event) => {
    event.preventDefault();
    analyzePlayer(dom.input.value);
  });

  dom.quickDemoBtn.addEventListener("click", () => {
    dom.input.value = DEFAULT_RIOT_ID;
    analyzePlayer(DEFAULT_RIOT_ID);
  });

  dom.filterBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      currentFilter = btn.dataset.filter || "all";
      dom.filterBtns.forEach((b) => b.classList.toggle("active", b === btn));
      renderMatchesTable();
    });
  });

  // Carga inicial automática con el invocador destacado de LAS
  window.addEventListener("DOMContentLoaded", () => {
    analyzePlayer(DEFAULT_RIOT_ID);
  });
})();
