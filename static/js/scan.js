import { postScan, postVerdict, ApiError } from "./api.js";
import { t } from "./i18n.js";

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");

const niceSign = (s) => s.replaceAll("_", " ");

function statusClass(status) {
  return `tag tag-${status}`;
}

function bboxClass(signs) {
  if (
    signs.includes("twisted_neck") ||
    signs.includes("swollen_face") ||
    signs.includes("discolored_comb_or_wattle")
  ) {
    return "bbox bbox-urgent";
  }
  return "bbox bbox-review";
}

export function initScan() {
  const cageInput = document.getElementById("cage");
  const outEl = document.getElementById("out");
  const photoInputs = document.querySelectorAll('input[type="file"]');
  const zoomOverlay = document.getElementById("zoom-overlay");

  // Remember last cage
  const lastCage = localStorage.getItem("last_cage");
  if (lastCage && cageInput) cageInput.value = lastCage;

  // Zoom close
  if (zoomOverlay) {
    zoomOverlay.addEventListener("click", () => zoomOverlay.classList.remove("open"));
  }

  // Called from HTML onchange="window._analyseFile(this)"
  window._analyseFile = async function (input) {
    const file = input.files[0];
    if (!file) return;
    input.value = "";

    const cage = cageInput?.value?.trim() ?? "";
    if (cage) localStorage.setItem("last_cage", cage);

    const localUrl = URL.createObjectURL(file);
    photoInputs.forEach((i) => (i.disabled = true));

    outEl.innerHTML = `
      <div class="card loading-card">
        <div class="photo-wrap"><img src="${localUrl}" alt="Your photo"></div>
        <div class="spinner"></div>
        <p>${esc(t("checking"))}</p>
      </div>`;

    const form = new FormData();
    form.append("photo", file);
    form.append("cage", cage);

    try {
      const data = await postScan(form);
      renderResult(data, localUrl);
    } catch (err) {
      renderError(err, file, outEl, localUrl);
    } finally {
      photoInputs.forEach((i) => (i.disabled = false));
    }
  };

  function renderResult(data, localUrl) {
    const boxes = data.flagged_birds
      .map((b, i) => {
        const [y0, x0, y1, x1] = b.box_2d;
        const cls = bboxClass(b.signs);
        return `
          <div class="${cls}"
               style="top:${y0 / 10}%;left:${x0 / 10}%;height:${(y1 - y0) / 10}%;width:${(x1 - x0) / 10}%"
               onclick="document.getElementById('zoom-overlay').classList.add('open');
                        document.getElementById('zoom-img').src=this.closest('.photo-wrap').querySelector('img').src">
            <span class="bbox-label">${i + 1}</span>
          </div>`;
      })
      .join("");

    const birdDetails = data.flagged_birds
      .map(
        (b, i) => `
        <p>
          <b>${esc(t("flaggedBird", i))}:</b>
          ${esc(b.signs.map(niceSign).join(", "))}.
          ${esc(b.note)}
          <span class="text-grey">(${esc(b.confidence)} confidence)</span>
        </p>`
      )
      .join("");

    outEl.innerHTML = `
      <div class="card" id="result-card" data-id="${data.id}">
        <span class="${statusClass(data.status)}">${esc(t(data.status))}</span>
        <p class="mt-8">${esc(data.summary)}</p>
        <div class="photo-wrap">
          <img src="${localUrl}" alt="Checked photo">
          ${boxes}
        </div>
        ${birdDetails}
        <p>${esc(t("birdsVisible", data.birds_visible))}</p>
        ${data.retake_tip ? `<p class="text-grey">${esc(data.retake_tip)}</p>` : ""}
        <p><b>${esc(t("wasThisRight"))}</b></p>
        <div style="display:flex;gap:8px">
          <button class="btn btn-alt btn-sm" onclick="submitVerdict(${data.id},'correct',this)">${esc(t("correct"))}</button>
          <button class="btn btn-alt btn-sm" onclick="submitVerdict(${data.id},'wrong',this)">${esc(t("wrong"))}</button>
        </div>
      </div>`;
  }

  window.submitVerdict = async function (id, value, btn) {
    try {
      await postVerdict(id, value);
      btn.closest("div").querySelectorAll("button").forEach((b) => (b.disabled = true));
      btn.textContent = t("saved");
    } catch {
      // silent — not critical
    }
  };
}

function renderError(err, file, outEl, localUrl) {
  const isNetwork = err instanceof ApiError && err.status === 0;
  const msg = isNetwork ? t("networkError") : err.message || t("serverError");

  outEl.innerHTML = `
    <div class="card error-card">
      <div class="photo-wrap"><img src="${localUrl}" alt="Your photo"></div>
      <span class="error-icon">⚠️</span>
      <p class="error-msg">${esc(msg)}</p>
      <button class="btn btn-alt" id="retry-btn">${esc(t("retry"))}</button>
    </div>`;

  document.getElementById("retry-btn").addEventListener("click", () => {
    const dt = new DataTransfer();
    dt.items.add(file);
    window._analyseFile({ files: dt.files, value: "" });
  });
}
