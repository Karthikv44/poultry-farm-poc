import { fetchDashboard, fetchScans, thumbUrl, csvUrl, ApiError } from "./api.js";
import { t } from "./i18n.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");

const SIGN_NICE = {
  drooping_wing: "Drooping wing",
  hunched_posture: "Hunched posture",
  closed_or_swollen_eye: "Closed / swollen eye",
  swollen_face: "Swollen face",
  discolored_comb_or_wattle: "Discolored comb / wattle",
  twisted_neck: "Twisted neck",
  ruffled_feathers: "Ruffled feathers",
};

export async function renderDashboard(dateFrom, dateTo) {
  const el = document.getElementById("dash-content");
  if (!el) {
    console.error("renderDashboard: #dash-content not found");
    return;
  }
  el.innerHTML = `<div class="card loading-card"><div class="spinner"></div></div>`;

  try {
    const [dash, scans] = await Promise.all([
      fetchDashboard({ dateFrom, dateTo }),
      fetchScans({ pageSize: 30, dateFrom, dateTo }),
    ]);
    el.innerHTML = buildDash(dash, scans, dateFrom, dateTo);
    const exportBtn = document.getElementById("export-csv-btn");
    if (exportBtn) {
      exportBtn.addEventListener("click", () => {
        const a = document.createElement("a");
        a.href = csvUrl({ dateFrom, dateTo });
        a.download = "flock-report.csv";
        a.click();
      });
    }
  } catch (err) {
    console.error("renderDashboard error:", err);
    el.innerHTML = `<div class="card error-card"><p class="error-msg">${esc(err.message || "Failed to load dashboard")}</p></div>`;
  }
}

function buildDash(dash, scans, dateFrom, dateTo) {
  const { totals, sign_trends, cages_attention } = dash;

  const accuracy =
    totals.correct + totals.wrong > 0
      ? Math.round((100 * totals.correct) / (totals.correct + totals.wrong)) + "%"
      : "–";

  // Stats grid
  const statsHtml = `
    <div class="stats-grid">
      ${stat(totals.total, t("totalScans"))}
      ${stat(totals.urgent, t("urgentLabel"), "var(--red)")}
      ${stat(totals.review, t("reviewLabel"), "var(--amber)")}
      ${stat(accuracy, t("accuracy"))}
    </div>`;

  // Sign trends bar chart
  const signEntries = Object.entries(sign_trends).sort((a, b) => b[1] - a[1]);
  const maxSign = Math.max(1, ...signEntries.map((e) => e[1]));
  const signsHtml = signEntries.length
    ? signEntries
      .map(
        ([sign, count]) => `
          <div class="sign-bar">
            <div class="sign-bar-label"><span>${esc(SIGN_NICE[sign] ?? sign)}</span><span>${count}</span></div>
            <div class="sign-bar-track"><div class="sign-bar-fill" style="width:${(100 * count) / maxSign}%"></div></div>
          </div>`
      )
      .join("")
    : `<p class="text-grey">${esc(t("noSigns"))}</p>`;

  // Cages needing attention
  const cagesHtml = cages_attention.length
    ? cages_attention
      .map(
        (c) => `
          <div class="cage-row">
            <span>${esc(c.cage || t("noCageNumber"))}</span>
            <span class="text-grey">${esc(c.count)} scans · ${new Date(c.last_at).toLocaleDateString()}</span>
          </div>`
      )
      .join("")
    : `<p class="text-grey">${esc(t("noCages"))}</p>`;

  // Recent scans
  const recentHtml = scans.length
    ? scans
      .map(
        (r) => `
          <div class="scan-row">
            <img class="scan-thumb" src="${thumbUrl(r.id)}" alt="" loading="lazy">
            <div class="scan-info">
              <div class="scan-cage">${esc(r.cage || t("noCageNumber"))}</div>
              <span class="tag tag-${r.status}" style="font-size:.78rem;padding:3px 10px">${esc(t(r.status))}</span>
              <div class="scan-time">${new Date(r.at).toLocaleString()}</div>
            </div>
          </div>`
      )
      .join("")
    : `<p class="text-grey">${esc(t("noRecent"))}</p>`;

  return `
    ${statsHtml}
    <div class="card">
      <h2>${esc(t("signsTitle"))}</h2>
      ${signsHtml}
    </div>
    <div class="card">
      <h2>${esc(t("cagesTitle"))}</h2>
      ${cagesHtml}
    </div>
    <div class="card">
      <h2>${esc(t("recentTitle"))}</h2>
      ${recentHtml}
      <button class="btn btn-alt mt-8" id="export-csv-btn">${esc(t("exportCsv"))}</button>
    </div>`;
}

function stat(value, label, color) {
  const style = color ? `color:${color}` : "";
  return `
    <div class="stat-card">
      <div class="numeral" style="${style}">${esc(value)}</div>
      <div class="stat-label">${esc(label)}</div>
    </div>`;
}
