"use strict";

const API = {
  fleet: "/api/fleet",
  vehicle: "/api/vehicle"
};

const state = {
  vehicles: [],
  selectedId: null,
  loading: false,
  attentionPage: 0
};

const ATTENTION_PAGE_SIZE = 7;

const $ = (id) => document.getElementById(id);

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[char]);
}

function statusLabel(status) {
  return ({
    healthy: "سالم",
    problem: "دارای مشکل",
    unknown: "بدون داده",
    disconnected: "قطع ارتباط",
    unstable: "ناپایدار"
  })[status] || "بدون داده";
}

function statusClass(status) {
  return ["healthy", "problem", "unknown", "disconnected", "unstable"].includes(status) ? status : "unknown";
}

function formatAge(seconds) {
  if (seconds === null || seconds === undefined || !Number.isFinite(Number(seconds))) return "ثبت نشده";
  const age = Math.max(0, Number(seconds));
  if (age < 60) return `${Math.floor(age)} ثانیه قبل`;
  if (age < 3600) return `${Math.floor(age / 60)} دقیقه قبل`;
  if (age < 86400) return `${Math.floor(age / 3600)} ساعت قبل`;
  return `${Math.floor(age / 86400)} روز قبل`;
}

function formatDuration(seconds) {
  if (seconds === null || seconds === undefined || !Number.isFinite(Number(seconds))) {
    return "داده در دسترس نیست";
  }

  let remaining = Math.max(0, Math.floor(Number(seconds)));
  const days = Math.floor(remaining / 86400);
  remaining %= 86400;
  const hours = Math.floor(remaining / 3600);
  remaining %= 3600;
  const minutes = Math.floor(remaining / 60);
  const secs = remaining % 60;

  return [
    days ? `${days} روز` : "",
    hours ? `${hours} ساعت` : "",
    minutes ? `${minutes} دقیقه` : "",
    `${secs} ثانیه`
  ].filter(Boolean).join(" و ");
}

function formatClock(timestamp) {
  if (!timestamp) return "ثبت نشده";
  return new Date(Number(timestamp) * 1000).toLocaleTimeString("fa-IR", {
    hour: "2-digit", minute: "2-digit", second: "2-digit"
  });
}

let toastTimer = null;

function showToast(message) {
  const toast = $("toast");
  toast.textContent = message;
  toast.classList.add("show");

  if (toastTimer) window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => {
    toast.classList.remove("show");
  }, 4000);
}

const baleMessageTimers = new Map();

function showBaleMessage(vehicleId, message, isError = false) {
  const id = String(vehicleId);
  const element = [...document.querySelectorAll("[data-bale-message-for]")]
    .find(item => item.dataset.baleMessageFor === id);

  if (!element) return;

  const previousTimer = baleMessageTimers.get(id);
  if (previousTimer) window.clearTimeout(previousTimer);

  element.textContent = message;
  element.classList.toggle("error", isError);
  element.hidden = false;

  const timer = window.setTimeout(() => {
    const current = [...document.querySelectorAll("[data-bale-message-for]")]
      .find(item => item.dataset.baleMessageFor === id);

    if (current) {
      current.hidden = true;
      current.textContent = "";
      current.classList.remove("error");
    }

    baleMessageTimers.delete(id);
  }, 5 * 60 * 1000);

  baleMessageTimers.set(id, timer);
}

function fleetApiUrl(url) {
  const parsed = new URL(url, window.location.href);
  return `zabbix.php?action=fleet.api&path=${encodeURIComponent(parsed.pathname)}&query=${encodeURIComponent(parsed.search)}`;
}

async function fetchJson(url) {
  const response = await fetch(fleetApiUrl(url), { cache: "no-store", credentials: "same-origin" });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

function setConnection(online, message) {
  const dot = document.querySelector(".pulse-dot");
  dot.className = `pulse-dot ${online ? "online" : "offline"}`;
  $("connectionText").textContent = message;
}

function renderKpis(counts = {}) {
  const total = Number(counts.total || 0);
  const healthy = Number(counts.healthy || 0);
  const problem = Number(counts.problem || 0);
  const unknown = Number(counts.unknown || 0);
  const disconnected = Number(counts.disconnected || 0);
  const unstable = Number(counts.unstable || 0);

  // وضعیت‌های دارای داده در رینگ داخلی؛ بدون داده در رینگ خارجی.
  const chartHealthy = healthy;
  const chartProblem = problem;
  const chartUnknown = unknown;
  const chartDisconnected = disconnected;
  const chartUnstable = unstable;

  $("totalCount").textContent = total.toLocaleString("fa-IR");
  $("healthyCount").textContent = healthy.toLocaleString("fa-IR");
  $("problemCount").textContent = problem.toLocaleString("fa-IR");
  $("healthyWithData").textContent =
    Number(counts.healthy_with_data || 0).toLocaleString("fa-IR");
  $("healthyWithoutData").textContent =
    Number(counts.healthy_without_data || 0).toLocaleString("fa-IR");
  $("problemWithData").textContent =
    Number(counts.problem_with_data || 0).toLocaleString("fa-IR");
  $("problemWithoutData").textContent =
    Number(counts.problem_without_data || 0).toLocaleString("fa-IR");
  $("unknownCount").textContent = unknown.toLocaleString("fa-IR");
  $("disconnectedCount").textContent = disconnected.toLocaleString("fa-IR");
  $("unstableCount").textContent = unstable.toLocaleString("fa-IR");

  $("donutTotal").textContent = total.toLocaleString("fa-IR");
  $("legendHealthy").textContent = chartHealthy.toLocaleString("fa-IR");
  $("legendProblem").textContent = chartProblem.toLocaleString("fa-IR");
  $("legendUnknown").textContent = chartUnknown.toLocaleString("fa-IR");
  $("legendDisconnected").textContent = chartDisconnected.toLocaleString("fa-IR");
  $("legendUnstable").textContent = chartUnstable.toLocaleString("fa-IR");

  const safeTotal = total || 1;
  const healthyEnd = chartHealthy / safeTotal * 360;
  const problemEnd = healthyEnd + chartProblem / safeTotal * 360;
  const disconnectedEnd = problemEnd + chartDisconnected / safeTotal * 360;
  const unstableEnd = disconnectedEnd + chartUnstable / safeTotal * 360;
  const unknownEnd = chartUnknown / safeTotal * 360;

  $("donutInnerRing").style.background =
    `conic-gradient(var(--green) 0deg ${healthyEnd}deg, var(--red) ${healthyEnd}deg ${problemEnd}deg, #60a5fa ${problemEnd}deg ${disconnectedEnd}deg, #a78bfa ${disconnectedEnd}deg ${unstableEnd}deg, #26364b ${unstableEnd}deg 360deg)`;

  $("donutOuterRing").style.background =
    `conic-gradient(#eab75b 0deg ${unknownEnd}deg, #26364b ${unknownEnd}deg 360deg)`;
}

function renderAttention(vehicles) {
  const priority = { problem: 0, disconnected: 1, unstable: 2, unknown: 3 };

  const list = vehicles
    .filter(v => statusClass(v.health?.status) !== "healthy")
    .slice()
    .sort((a, b) => {
      const statusA = statusClass(a.health?.status);
      const statusB = statusClass(b.health?.status);
      const priorityDiff = (priority[statusA] ?? 3) - (priority[statusB] ?? 3);
      if (priorityDiff !== 0) return priorityDiff;

      const timeA = Number(a.attention_since) || Number.MAX_SAFE_INTEGER;
      const timeB = Number(b.attention_since) || Number.MAX_SAFE_INTEGER;
      if (timeA !== timeB) return timeA - timeB;

      return String(a.vehicle_id).localeCompare(
        String(b.vehicle_id), undefined, { numeric: true }
      );
    });

  $("attentionCount").textContent = list.length.toLocaleString("fa-IR");

  const totalPages = Math.max(1, Math.ceil(list.length / ATTENTION_PAGE_SIZE));
  state.attentionPage = Math.min(
    Math.max(0, state.attentionPage), totalPages - 1
  );

  const offset = state.attentionPage * ATTENTION_PAGE_SIZE;
  const pageItems = list.slice(offset, offset + ATTENTION_PAGE_SIZE);

  if (!list.length) {
    $("attentionList").innerHTML =
      '<div class="empty-state">موردی برای بررسی وجود ندارد</div>';
    $("attentionPagination").innerHTML = "";
    return;
  }

  const rows = pageItems.map(v => {
    const status = statusClass(v.health?.status);
    const reason = status === "unknown"
      ? `داده سلامت: ${formatAge(v.health?.age_seconds)}`
      : status === "disconnected"
        ? "ارتباط روتر قطع است"
        : status === "unstable"
          ? "ارتباط روتر ناپایدار است؛ افت بسته بیش از ۲٪ است"
          : `${Number(v.problems_count || 0).toLocaleString("fa-IR")} مشکل ثبت‌شده`;

    return `
      <div class="attention-item" data-select="${escapeHtml(v.vehicle_id)}">
        <div>
          <div class="attention-vehicle-heading">
            <strong>خودرو ${escapeHtml(v.vehicle_id)}</strong>
            <span class="bale-inline-message"
              data-bale-message-for="${escapeHtml(v.vehicle_id)}" hidden></span>
          </div>
          <small>${reason}</small>
        </div>
        <div class="attention-actions">
          <span class="status-pill ${status}">${statusLabel(status)}</span>
          <button type="button" class="bale-send-button"
            data-send-bale="${escapeHtml(v.vehicle_id)}"
            title="ارسال مشکلات فعال به گروه بله">ارسال به بله</button>
        </div>
      </div>`;
  });

  while (rows.length < ATTENTION_PAGE_SIZE) {
    rows.push('<div class="attention-item attention-placeholder" aria-hidden="true"></div>');
  }

  $("attentionList").innerHTML = rows.join("");

  $("attentionPagination").innerHTML = `
    <button type="button" data-attention-page="prev"
      ${state.attentionPage === 0 ? "disabled" : ""}>قبلی</button>
    <span>صفحه ${(state.attentionPage + 1).toLocaleString("fa-IR")}
      از ${totalPages.toLocaleString("fa-IR")}</span>
    <button type="button" data-attention-page="next"
      ${state.attentionPage >= totalPages - 1 ? "disabled" : ""}>بعدی</button>`;
}

let vehicleFilterIds = [];
let vehicleFilterActiveIndex = -1;
let vehicleFilterSelectedId = "";

function syncVehicleFilterOptions() {
  vehicleFilterIds = [...new Set(
    state.vehicles.map(v => String(v.vehicle_id || "")).filter(Boolean)
  )].sort((a, b) => a.localeCompare(b, "en", { numeric: true }));

  if (vehicleFilterSelectedId && !vehicleFilterIds.includes(vehicleFilterSelectedId)) {
    vehicleFilterSelectedId = "";
    $("filterVehicleId").value = "";
  }

  renderVehicleFilterOptions(!$("vehicleIdOptions").hidden);
}

function closeVehicleFilterOptions() {
  $("vehicleIdOptions").hidden = true;
  $("filterVehicleId").setAttribute("aria-expanded", "false");
  vehicleFilterActiveIndex = -1;
}

function renderVehicleFilterOptions(open = true) {
  const input = $("filterVehicleId");
  const options = $("vehicleIdOptions");
  const query = input.value.trim();

  const matches = vehicleFilterIds.filter(id => id.startsWith(query));

  options.innerHTML = matches.length
    ? matches.map((id, index) => `
        <button type="button"
          class="vehicle-combobox-option${index === vehicleFilterActiveIndex ? " active" : ""}"
          role="option"
          aria-selected="${index === vehicleFilterActiveIndex}"
          data-vehicle-id="${escapeHtml(id)}">
          <span>خودرو ${escapeHtml(id)}</span>
          <small>${escapeHtml(id)}</small>
        </button>
      `).join("")
    : '<div class="vehicle-combobox-empty">خودرویی با این پیشوند پیدا نشد</div>';

  options.hidden = !open;
  input.setAttribute("aria-expanded", String(open));
}

function renderVehicleTable() {
  const vehicleId = $("filterVehicleId").value;
  const healthFilter = $("filterHealth").value;
  const routerFilter = $("filterRouter").value;
  const wifiFilter = $("filterWifi").value;
  const nvrFilter = $("filterNvr").value;
  const cameraFilter = $("filterCamera").value;
  const cameraStatusFilter = $("filterCameraStatus").value;

  const filtered = state.vehicles.filter(v => {
    const cameras = Array.isArray(v.equipment?.cameras) ? v.equipment.cameras : [];
    const selectedCameras = cameraFilter
      ? cameras.filter(camera => String(camera.number) === cameraFilter)
      : cameras;

    const cameraMatches = (
      (!cameraFilter && !cameraStatusFilter) ||
      (
        selectedCameras.length > 0 &&
        (
          !cameraStatusFilter ||
          selectedCameras.some(camera => statusClass(camera.status) === cameraStatusFilter)
        )
      )
    );

    return (
      (!vehicleId || (
        vehicleFilterSelectedId
          ? String(v.vehicle_id) === vehicleFilterSelectedId
          : String(v.vehicle_id || "").startsWith(vehicleId)
      )) &&
      (!healthFilter || statusClass(v.health?.status) === healthFilter) &&
      (!routerFilter || statusClass(v.equipment?.router?.status) === routerFilter) &&
      (!wifiFilter || statusClass(v.equipment?.wifi?.status) === wifiFilter) &&
      (!nvrFilter || statusClass(v.equipment?.nvr?.status) === nvrFilter) &&
      cameraMatches
    );
  });

  $("vehicleFilterCount").textContent =
    `${filtered.length.toLocaleString("fa-IR")} از ${state.vehicles.length.toLocaleString("fa-IR")} خودرو`;

  if (!filtered.length) {
    $("vehicleTable").innerHTML = '<tr><td colspan="6" class="empty-state">خودرویی با فیلترهای انتخاب‌شده پیدا نشد</td></tr>';
    return;
  }

  $("vehicleTable").innerHTML = filtered.map(v => {
    const status = statusClass(v.health?.status);
    const fresh = v.health?.fresh === true;
    const ageClass = fresh ? "" : "stale";
    const rebootAlert = v.reboot_alert?.active === true;
    const overnightAlert = v.overnight_alert?.active === true;
    const rowClasses = [
      String(v.vehicle_id) === String(state.selectedId) ? "selected" : "",
      rebootAlert ? "reboot-alert" : "",
      overnightAlert ? "overnight-alert" : ""
    ].filter(Boolean).join(" ");
    return `
      <tr data-select="${escapeHtml(v.vehicle_id)}" class="${rowClasses}">
        <td class="vehicle-id">
          خودرو ${escapeHtml(v.vehicle_id)}
          ${rebootAlert ? `<button type="button" class="reboot-ack-button" data-ack-alert="reboot" data-vehicle-id="${escapeHtml(v.vehicle_id)}">تأیید ON/OFF</button>` : ""}
          ${overnightAlert ? `<button type="button" class="overnight-ack-button" data-ack-alert="overnight" data-vehicle-id="${escapeHtml(v.vehicle_id)}">تأیید روشن‌ماندن</button>` : ""}
        </td>
        <td class="startup-time">
          ${v.router_startup_today
            ? formatStartupClock(v.router_startup_today)
            : "—"}
        </td>
        <td><span class="status-pill ${status}">${statusLabel(status)}</span></td>
        <td>${Number(v.problems_count || 0).toLocaleString("fa-IR")}</td>
        <td class="freshness ${ageClass}">${formatAge(v.health?.age_seconds)}</td>
        <td>${fresh ? '<span class="healthy-label">داده تازه</span>' : '<span class="unknown-label">گزارش به‌روز نیست</span>'}</td>
      </tr>`;
  }).join("");
}


function itemStatus(item) {
  return statusClass(item?.status);
}

const failureHistoryRegistry = new Map();
let failureHistorySequence = 0;

function failureHistoryEntryHtml(episode) {
  const start = episode.start
    ? new Date(episode.start * 1000).toLocaleString("fa-IR")
    : "نامشخص";

  const end = episode.end
    ? new Date(episode.end * 1000).toLocaleString("fa-IR")
    : "هنوز برطرف نشده";

  const duration = formatAge(episode.duration_seconds || 0);

  return `
    <div class="failure-history-entry">
      <div>شروع: ${escapeHtml(start)}</div>
      ${episode.start_estimated
        ? '<div class="failure-history-note">شروع دقیق‌تر از قدیمی‌ترین داده موجود قابل تشخیص نیست</div>'
        : ""}
      <div>رفع خرابی: ${escapeHtml(end)}</div>
      <div>مدت اختلال: ${escapeHtml(duration)}</div>
    </div>`;
}

function failureHistoryHtml(item, label) {
  if (!item || item.status !== "problem") return "";

  const episodes = Array.isArray(item.failure_history)
    ? item.failure_history
    : [];

  if (!episodes.length) {
    return `
      <div class="failure-history unavailable">
        تاریخچه خرابی در داده‌های Zabbix موجود نیست
      </div>`;
  }

  const latest = episodes[episodes.length - 1];
  const key = `failure-${++failureHistorySequence}`;

  failureHistoryRegistry.set(key, {
    label: label || "تجهیز",
    episodes: episodes
  });

  return `
    <div class="failure-history">
      <div class="failure-history-title">آخرین سابقه خرابی</div>
      ${failureHistoryEntryHtml(latest)}
      ${episodes.length > 1 ? `
        <button type="button"
                class="failure-history-more"
                data-failure-history="${key}">
          مشاهده بیشتر (${episodes.length - 1} سابقه قبلی)
        </button>` : ""}
    </div>`;
}

function checkRow(label, item) {
  const status = itemStatus(item);
  return `
    <div class="check-row">
      <span>${escapeHtml(FleetComponents.formatDate(label))}</span>
      <span class="${status}-label">${statusLabel(status)}${item?.age_seconds != null ? ` · ${formatAge(item.age_seconds)}` : ""}</span>
    </div>
    ${failureHistoryHtml(item, label)}`;
}

function equipmentCard(title, icon, status, rows) {
  return `
    <article class="equipment-card">
      <div class="equipment-head">
        <div class="equipment-title"><span class="equipment-icon">${icon}</span>${escapeHtml(title)}</div>
        <span class="status-pill ${statusClass(status)}">${statusLabel(status)}</span>
      </div>
      <div class="check-list">${rows}</div>
    </article>`;
}

function renderEquipment(vehicle) {
  failureHistoryRegistry.clear();
  failureHistorySequence = 0;

  const eq = vehicle.equipment || {};
  const router = eq.router || {};
  const wifi = eq.wifi || {};
  const nvr = eq.nvr || {};
  const cameras = Array.isArray(eq.cameras) ? eq.cameras : [];

  let html = "";
  const snmpTime = router.last_successful_snmp
    ? new Date(router.last_successful_snmp * 1000).toLocaleString("fa-IR")
    : "سابقه موفق در دسترس نیست";

  const responseText = router.response_time_ms != null
    ? `${Number(router.response_time_ms).toLocaleString("fa-IR")} میلی‌ثانیه`
    : "داده در دسترس نیست";

  const uptimeInfo = router.uptime || {};
  const staleUptime = uptimeInfo.age_seconds != null && !uptimeInfo.fresh;
  const uptimeText = uptimeInfo.fresh
    ? formatDuration(uptimeInfo.uptime_seconds)
    : (staleUptime ? "داده قدیمی" : "داده در دسترس نیست");

  const bootTimeText = !uptimeInfo.fresh
    ? (staleUptime ? "داده قدیمی" : "داده در دسترس نیست")
    : (uptimeInfo.last_boot_timestamp != null
        ? `${new Date(uptimeInfo.last_boot_timestamp * 1000).toLocaleString("fa-IR")} (تخمینی)`
        : "داده در دسترس نیست");

  const routerRows = [
    checkRow("دسترسی SNMP", router),
    checkRow("Ping روتر", router.ping),
    `<div class="check-row"><span>مدت روشن‌بودن</span><span>${escapeHtml(uptimeText)}</span></div>`,
    `<div class="check-row"><span>آخرین زمان روشن‌شدن</span><span>${escapeHtml(bootTimeText)}</span></div>`,
    `<div class="check-row"><span>آخرین دسترسی موفق SNMP</span><span>${escapeHtml(snmpTime)}</span></div>`,
    `<div class="check-row"><span>زمان پاسخ Ping</span><span>${escapeHtml(responseText)}</span></div>`,
    `<div class="check-row"><span>وضعیت اینترنت</span><span class="unknown-label">مانیتور نمی‌شود</span></div>`
  ].join("");

  html += equipmentCard("روتر MikroTik", "⌁", router.status, routerRows);
  html += equipmentCard("شبکه Wi-Fi", "◉", wifi.status, checkRow("وضعیت رابط بی‌سیم", wifi));

  const nvrChecks = nvr.checks || {};
  html += equipmentCard("دستگاه NVR", "▤", nvr.status, [
    checkRow("Ping", nvrChecks.ping),
    checkRow("سرویس HTTP", nvrChecks.http),
    checkRow("سرویس RTSP", nvrChecks.rtsp)
  ].join(""));

  cameras.forEach(camera => {
    const rows = [
      checkRow("Ping", camera.ping),
      checkRow("دریافت تصویر (Snapshot)", camera.snapshot)
    ].join("");
    html += equipmentCard(`دوربین ${camera.number}`, "◉", camera.status, rows);
  });

  $("equipmentGrid").innerHTML = html || '<div class="empty-state equipment-empty">اطلاعات تجهیزات در دسترس نیست</div>';
}

function renderSelectedVehicle(vehicle) {
  if (!vehicle) {
    $("selectedVehicleLabel").textContent = "خودرویی انتخاب نشده";
    $("selectedVehicleSubtitle").textContent = "برای مشاهده وضعیت تجهیزات، خودرو را انتخاب کن";
    $("healthNotice").className = "health-notice hidden";
    $("equipmentGrid").innerHTML = '<div class="empty-state equipment-empty">ابتدا یک خودرو را از فهرست انتخاب کن</div>';
    return;
  }

  state.selectedId = String(vehicle.vehicle_id);
  const health = vehicle.health || {};
  const status = statusClass(health.status);

  $("selectedVehicleLabel").textContent = `خودرو ${vehicle.vehicle_id}`;
  $("selectedVehicleSubtitle").textContent = `آخرین ارزیابی سلامت: ${formatClock(health.last_update)}`;

  const notice = $("healthNotice");
  notice.className = `health-notice ${
    status === "problem" ? "danger"
      : status === "unstable" ? "unstable"
      : status === "unknown" || status === "disconnected" ? "warning"
      : "success"
  }`;

  if (status === "problem") {
    notice.textContent = "حداقل یک تجهیز این خودرو دارای اختلال است. تجهیزات دارای مشکل را در کارت‌های زیر بررسی کن.";
  } else if (status === "unstable") {
    notice.textContent = "ارتباط روتر ناپایدار است؛ میزان افت بسته بیش از ۲٪ و حداکثر ۹۸٪ است. تا زمان رفع ناپایداری، وضعیت سایر تجهیزات در نتیجه کلی سلامت اثر ندارد.";
  } else if (status === "disconnected") {
    notice.textContent = "ارتباط روتر قطع است؛ امکان ارزیابی وضعیت تجهیزات وابسته وجود ندارد.";
  } else if (!health.fresh || status === "unknown") {
    notice.textContent = `گزارش سلامت به‌روز برای این خودرو در دسترس نیست. زمان سپری‌شده از آخرین گزارش: ${formatAge(health.age_seconds)}. وضعیت تجهیزات زیر جداگانه و بر اساس آخرین داده دریافتی نمایش داده می‌شود.`;
  } else {
    notice.textContent = "وضعیت کلی سلامت خودرو سالم است و داده سلامت در بازه مجاز دریافت شده است.";
  }

  renderEquipment(vehicle);
  renderVehicleTable();
}

function openVehicleDetailsModal() {
  const modal = $("vehicleDetailsModal");
  if (!modal) return;

  modal.classList.remove("hidden");
  document.body.classList.add("modal-open");
  $("closeVehicleDetails")?.focus();
}

function closeVehicleDetailsModal() {
  const modal = $("vehicleDetailsModal");
  if (!modal) return;

  modal.classList.add("hidden");

  if ($("failureHistoryModal")?.classList.contains("hidden")) {
    document.body.classList.remove("modal-open");
  }
}

function openFailureHistoryModal(key) {
  const data = failureHistoryRegistry.get(key);
  if (!data) return;

  $("failureHistoryTitle").textContent = `سوابق خرابی: ${data.label}`;

  $("failureHistoryList").innerHTML = [...data.episodes]
    .reverse()
    .map(failureHistoryEntryHtml)
    .join("");

  $("failureHistoryModal").classList.remove("hidden");
  document.body.classList.add("modal-open");
  $("closeFailureHistory").focus();
}

function closeFailureHistoryModal() {
  const modal = $("failureHistoryModal");
  if (!modal) return;

  modal.classList.add("hidden");

  if ($("vehicleDetailsModal")?.classList.contains("hidden")) {
    document.body.classList.remove("modal-open");
  }
}

async function selectVehicle(vehicleId) {
  const vehicle = state.vehicles.find(
    v => String(v.vehicle_id) === String(vehicleId)
  );
  if (!vehicle) return;

  state.selectedId = String(vehicleId);
  openVehicleDetailsModal();
  renderSelectedVehicle(vehicle);

  document.querySelectorAll("[data-select]").forEach(el => {
    el.classList.toggle(
      "selected",
      String(el.dataset.select) === state.selectedId
    );
  });

  try {
    const detail = await fetchJson(
      `${API.vehicle}?id=${encodeURIComponent(vehicleId)}`
    );

    if (state.selectedId === String(vehicleId)) {
      renderSelectedVehicle(detail);
    }
  } catch (error) {
    console.error("Vehicle detail request failed:", error);
    showToast("دریافت جزئیات خودرو ناموفق بود");
  }
}


let failureTrendData = null;

function drawFailureTrend(data) {
  const canvas = $("failureTrendChart");
  if (!canvas || !data || !Array.isArray(data.days)) return;

  const rect = canvas.getBoundingClientRect();
  const width = Math.max(280, Math.floor(rect.width));
  const height = Math.max(180, Math.floor(rect.height));
  const ratio = Math.max(1, window.devicePixelRatio || 1);

  canvas.width = Math.floor(width * ratio);
  canvas.height = Math.floor(height * ratio);

  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.clearRect(0, 0, width, height);

  const isSmall = width < 400;
  const margin = { top: 23, right: 10, bottom: 39, left: 31 };
  const plotWidth = width - margin.left - margin.right;
  const plotHeight = height - margin.top - margin.bottom;

  const longFailures = Number(data.long_failures || 0);
  const longRecoveries = Number(data.long_recoveries || 0);

  const values = data.days.flatMap(day => [
    Number(day.carried_failures || 0) + Number(day.failures || 0),
    Number(day.recoveries || 0),
    Number(day.confirmed_failures || 0),
    Number(day.confirmed_recoveries || 0)
  ]);
  values.push(longFailures, longRecoveries);

  const maxValue = Math.max(1, ...values);
  const step = Math.max(1, Math.ceil(maxValue / 4));
  const axisMax = step * 4;

  ctx.font = "10px sans-serif";
  ctx.textAlign = "right";
  ctx.textBaseline = "middle";

  for (let i = 0; i <= 4; i++) {
    const value = axisMax - i * step;
    const y = margin.top + (plotHeight * i / 4);

    ctx.beginPath();
    ctx.strokeStyle = "rgba(148, 163, 184, 0.15)";
    ctx.lineWidth = 1;
    ctx.moveTo(margin.left, y);
    ctx.lineTo(width - margin.right, y);
    ctx.stroke();

    ctx.fillStyle = "#8495aa";
    ctx.fillText(value.toLocaleString("fa-IR"), margin.left - 7, y);
  }

  // یک گروه اضافه برای آمار تجمیعی خرابی‌های حداقل یک‌ساعته
  const groupCount = data.days.length + 1;
  const groupWidth = plotWidth / Math.max(1, groupCount);
  const barWidth = Math.max(
    3, Math.min(isSmall ? 7 : 12, groupWidth * 0.16)
  );
  const barGap = isSmall ? 1.5 : 3;

  data.days.forEach((day, index) => {
    const centerX = margin.left + groupWidth * (index + 0.5);
    const bottomY = margin.top + plotHeight;

    const carried = Number(day.carried_failures || 0);
    const created = Number(day.failures || 0);
    const totalFailures = carried + created;

    const series = [
      { value: totalFailures, color: "#ef5350" },
      { value: Number(day.recoveries || 0), color: "#22c58b" },
      { value: Number(day.confirmed_failures || 0), color: "#8b5cf6" },
      { value: Number(day.confirmed_recoveries || 0), color: "#38bdf8" }
    ];

    const totalBarsWidth = (barWidth * 4) + (barGap * 3);
    const firstX = centerX - totalBarsWidth / 2;

    series.forEach((item, seriesIndex) => {
      if (item.value <= 0) return;

      const x = firstX + seriesIndex * (barWidth + barGap);
      const barHeight = Math.max(
        2, (item.value / axisMax) * plotHeight
      );
      const y = bottomY - barHeight;

      ctx.fillStyle = item.color;
      ctx.beginPath();
      ctx.roundRect(x, y, barWidth, barHeight, [3, 3, 0, 0]);
      ctx.fill();

      // در نمایشگر کوچک، برای جلوگیری از روی‌هم‌افتادن اعداد،
      // فقط خود میله‌ها نمایش داده می‌شوند.
      if (!isSmall) {
        ctx.fillStyle = "#d7e0ec";
        ctx.font = "9px sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "bottom";
        ctx.fillText(
          item.value.toLocaleString("fa-IR"),
          x + barWidth / 2,
          Math.max(10, y - 3)
        );
      }
    });

    ctx.fillStyle = "#a8b7c9";
    ctx.font = isSmall ? "9px sans-serif" : "10px sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ctx.fillText(day.label || "", centerX, height - margin.bottom + 8);

    ctx.fillStyle = "#71849e";
    ctx.font = "8px sans-serif";
    ctx.fillText(day.date_label || "", centerX, height - margin.bottom + 22);
  });

  // گروه آخر: جمع کل خرابی‌ها و بازیابی‌های تأییدشده در کل دوره
  const summaryCenterX = margin.left + groupWidth * (data.days.length + 0.5);
  const summaryFailureX = summaryCenterX - barWidth - barGap / 2;
  const summaryRecoveryX = summaryCenterX + barGap / 2;
  const bottomY = margin.top + plotHeight;

  const summaryBars = [
    {
      value: longFailures,
      x: summaryFailureX,
      color: "#8b5cf6"
    },
    {
      value: longRecoveries,
      x: summaryRecoveryX,
      color: "#38bdf8"
    }
  ];

  summaryBars.forEach(bar => {
    if (bar.value <= 0) return;

    const barHeight = Math.max(2, (bar.value / axisMax) * plotHeight);
    const y = bottomY - barHeight;

    ctx.fillStyle = bar.color;
    ctx.beginPath();
    ctx.roundRect(bar.x, y, barWidth, barHeight, [3, 3, 0, 0]);
    ctx.fill();

    ctx.fillStyle = "#ffffff";
    ctx.font = isSmall ? "9px sans-serif" : "10px sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "bottom";
    ctx.fillText(
      bar.value.toLocaleString("fa-IR"),
      bar.x + barWidth / 2,
      Math.max(10, y - 3)
    );
  });

  ctx.fillStyle = "#a8b7c9";
  ctx.font = isSmall ? "9px sans-serif" : "10px sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "top";
  ctx.fillText("۱ ساعت+", summaryCenterX, height - margin.bottom + 8);

  ctx.fillStyle = "#71849e";
  ctx.font = "8px sans-serif";
  ctx.fillText("کل دوره", summaryCenterX, height - margin.bottom + 22);
}

async function loadFailureTrend() {
  const message = $("failureTrendMessage");
  if (!message) return;

  try {
    const data = await fetchJson("/api/failure-trend");
    failureTrendData = data;

    drawFailureTrend(data);

    const totalFailures = data.days.reduce(
      (sum, day) => sum + Number(day.failures || 0), 0
    );
    const totalRecoveries = data.days.reduce(
      (sum, day) => sum + Number(day.recoveries || 0), 0
    );

    message.textContent =
      `مجموع: ${totalFailures.toLocaleString("fa-IR")} شروع خرابی` +
      ` و ${totalRecoveries.toLocaleString("fa-IR")} رفع خرابی` +
      (data.truncated ? " — احتمال محدودشدن تاریخچه" : "");

  } catch (error) {
    console.error("Failure trend request failed:", error);
    message.textContent = "دریافت روند خرابی از زبیکس ناموفق بود";
  }
}

window.addEventListener("resize", () => {
  if (failureTrendData) drawFailureTrend(failureTrendData);
});

async function refreshDashboard(showMessage = false) {
  if (state.loading) return;
  state.loading = true;
  $("refreshButton").disabled = true;
  $("refreshButton").innerHTML = "<span>↻</span> در حال دریافت";

  try {
    const data = await fetchJson(API.fleet);
    state.vehicles = Array.isArray(data.vehicles) ? data.vehicles : [];
    syncVehicleFilterOptions();

    renderKpis(data.counts || {});
    renderAttention(state.vehicles);
    renderVehicleTable();

    $("lastUpdated").textContent = formatClock(data.generated_at);
    setConnection(true, "متصل به API");

    let selected = state.vehicles.find(v => String(v.vehicle_id) === state.selectedId);
    if (!selected && state.vehicles.length) selected = state.vehicles[0];

    if (selected) {
      renderSelectedVehicle(selected);
      try {
        const detail = await fetchJson(
          `${API.vehicle}?id=${encodeURIComponent(selected.vehicle_id)}`
        );

        if (state.selectedId === String(selected.vehicle_id)) {
          renderSelectedVehicle(detail);
        }
      } catch (detailError) {
        console.error("Selected vehicle detail refresh failed:", detailError);
      }
    } else {
      renderSelectedVehicle(null);
    }

    if (showMessage) showToast("اطلاعات با موفقیت بروزرسانی شد");
  } catch (error) {
    console.error("Dashboard refresh failed:", error);
    setConnection(false, "عدم دسترسی به API");
    showToast("دریافت اطلاعات ناموفق بود؛ اتصال Backend را بررسی کن");
  } finally {
    state.loading = false;
    $("refreshButton").disabled = false;
    $("refreshButton").innerHTML = "<span>↻</span> بروزرسانی";
  }
}

document.addEventListener("click", async event => {
  const button = event.target.closest("[data-send-bale]");
  if (!button) return;

  event.preventDefault();
  event.stopImmediatePropagation();
  if (button.disabled) return;

  const vehicleId = button.dataset.sendBale;
  button.disabled = true;
  button.textContent = "در حال ارسال...";

  try {
    const response = await fetch(
      fleetApiUrl("/api/notifications/send-vehicle-problems"),
      {
        method: "POST",
        credentials: "same-origin",
        cache: "no-store",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ vehicle_id: vehicleId })
      }
    );

    const result = await response.json();

    if (!response.ok || !result.success) {
      throw new Error(result.error || "Bale notification failed");
    }

    if (result.sent) {
      showBaleMessage(
        vehicleId,
        `گزارش ${Number(result.problem_count).toLocaleString("fa-IR")} مشکل به بله ارسال شد`
      );
    } else {
      showBaleMessage(vehicleId, "مشکل فعالی برای ارسال وجود ندارد");
    }
  } catch (error) {
    console.error("Bale notification failed:", error);
    showBaleMessage(vehicleId, "ارسال گزارش به بله ناموفق بود", true);
  } finally {
    button.disabled = false;
    button.textContent = "ارسال به بله";
  }
});

document.addEventListener("click", async event => {
  const button = event.target.closest("[data-ack-alert]");
  if (!button) return;

  event.preventDefault();
  event.stopImmediatePropagation();
  if (button.disabled) return;

  const vehicleId = button.dataset.vehicleId;
  const alertType = button.dataset.ackAlert;
  button.disabled = true;

  try {
    const response = await fetch(fleetApiUrl("/api/reboot-alert/ack"), {
      method: "POST",
      credentials: "same-origin",
      cache: "no-store",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        vehicle_id: vehicleId,
        alert_type: alertType
      })
    });

    const result = await response.json();
    if (!response.ok || !result.success) {
      throw new Error(result.error || "Acknowledgement failed");
    }

    const alertLabel = alertType === "overnight"
      ? "روشن‌ماندن"
      : "ON/OFF";

    if (result.acknowledged) {
      const row = button.closest("tr");
      if (row) {
        row.classList.remove(
          alertType === "overnight" ? "overnight-alert" : "reboot-alert"
        );
      }
      button.remove();
      showToast(`✓ هشدار ${alertLabel} خودرو ${vehicleId} تأیید شد`);
      refreshDashboard();
    } else {
      showToast(`این هشدار برای خودرو ${vehicleId} فعال نیست`);
      button.disabled = false;
    }
  } catch (error) {
    console.error("Reboot alert acknowledgement failed:", error);
    button.disabled = false;
    showToast("تأیید هشدار ناموفق بود");
  }
});

document.addEventListener("click", event => {
  const target = event.target.closest("[data-select]");
  if (target) selectVehicle(target.dataset.select);
});

$("attentionPagination").addEventListener("click", event => {
  const button = event.target.closest("[data-attention-page]");
  if (!button || button.disabled) return;

  state.attentionPage +=
    button.dataset.attentionPage === "next" ? 1 : -1;

  renderAttention(state.vehicles);
});


$("closeVehicleDetails").addEventListener("click", closeVehicleDetailsModal);

document.addEventListener("click", event => {
  const button = event.target.closest("[data-failure-history]");
  if (button) {
    openFailureHistoryModal(button.dataset.failureHistory);
  }
});

$("closeFailureHistory").addEventListener("click", closeFailureHistoryModal);

$("failureHistoryModal").addEventListener("click", event => {
  if (event.target.id === "failureHistoryModal") {
    closeFailureHistoryModal();
  }
});

$("vehicleDetailsModal").addEventListener("click", event => {
  if (event.target.id === "vehicleDetailsModal") {
    closeVehicleDetailsModal();
  }
});

document.addEventListener("keydown", event => {
  if (event.key === "Escape") {
    if (!$("failureHistoryModal").classList.contains("hidden")) {
      closeFailureHistoryModal();
    } else {
      closeVehicleDetailsModal();
    }
  }
});

$("refreshButton").addEventListener("click", () => refreshDashboard(true));
window.addEventListener("resize", () => {

});
const vehicleIdInput = $("filterVehicleId");
const vehicleIdOptions = $("vehicleIdOptions");

vehicleIdInput.addEventListener("focus", () => {
  vehicleFilterActiveIndex = -1;
  renderVehicleFilterOptions();
});

vehicleIdInput.addEventListener("input", () => {
  vehicleFilterSelectedId = "";
  vehicleFilterActiveIndex = -1;
  renderVehicleFilterOptions();
  renderVehicleTable();
});

vehicleIdInput.addEventListener("keydown", event => {
  const buttons = [...vehicleIdOptions.querySelectorAll("[data-vehicle-id]")];

  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();

    if (vehicleIdOptions.hidden) {
      renderVehicleFilterOptions();
    }

    const direction = event.key === "ArrowDown" ? 1 : -1;
    if (buttons.length) {
      vehicleFilterActiveIndex = Math.max(
        0,
        Math.min(buttons.length - 1, vehicleFilterActiveIndex + direction)
      );
    }

    renderVehicleFilterOptions();
    const active = vehicleIdOptions.querySelector(".active");
    if (active) active.scrollIntoView({ block: "nearest" });

  } else if (event.key === "Enter") {
    if (vehicleFilterActiveIndex >= 0 && buttons[vehicleFilterActiveIndex]) {
      event.preventDefault();
      const id = buttons[vehicleFilterActiveIndex].dataset.vehicleId;
      vehicleIdInput.value = id;
      vehicleFilterSelectedId = id;
      closeVehicleFilterOptions();
      renderVehicleTable();
    }

  } else if (event.key === "Escape") {
    closeVehicleFilterOptions();
  }
});

vehicleIdOptions.addEventListener("click", event => {
  const option = event.target.closest("[data-vehicle-id]");
  if (!option) return;

  const id = option.dataset.vehicleId;
  vehicleIdInput.value = id;
  vehicleFilterSelectedId = id;
  closeVehicleFilterOptions();
  renderVehicleTable();
});

document.addEventListener("click", event => {
  if (!event.target.closest("#vehicleCombobox")) {
    closeVehicleFilterOptions();
  }
});

[
  "filterHealth", "filterRouter", "filterWifi",
  "filterNvr", "filterCamera", "filterCameraStatus"
].forEach(id => {
  $(id).addEventListener("change", renderVehicleTable);
});

$("clearVehicleFilters").addEventListener("click", () => {
  [
    "filterVehicleId", "filterHealth", "filterRouter", "filterWifi",
    "filterNvr", "filterCamera", "filterCameraStatus"
  ].forEach(id => { $(id).value = ""; });

  vehicleFilterSelectedId = "";
  closeVehicleFilterOptions();
  renderVehicleTable();
});


// ===== گزارش تاریخی ناوگان =====
let lastReportData = null;

// تبدیل تاریخ شمسی و میلادی؛ بدون وابستگی به کتابخانه خارجی
function renderReportRows(rows) {
  const body = $("reportTable");

  if (!Array.isArray(rows) || !rows.length) {
    body.innerHTML =
      '<tr><td colspan="7" class="empty-state">در این بازه رکورد جدیدی در زبیکس ثبت نشده است</td></tr>';
    return;
  }

  body.innerHTML = rows.map(row => `
    <tr>
      <td>${escapeHtml(row.vehicle_name || `خودرو ${row.vehicle_id || ""}`)}</td>
      <td>${escapeHtml(row.start_text ? FleetComponents.formatDate(row.start_text.split(" ")[0]) : "-")}</td>
      <td>${escapeHtml(row.start_text && row.start_text.includes(" ") ? row.start_text.split(" ")[1] : "-")}</td>
      <td>${escapeHtml(row.equipment || "-")}</td>
      <td><span class="status-pill ${statusClass(row.status)}">${escapeHtml(row.status_label || "-")}</span></td>
      <td>${escapeHtml(row.description || "-")}</td>
      <td>${escapeHtml(row.last_data_text ? `${FleetComponents.formatDate(row.last_data_text.split(" ")[0])} ${row.last_data_text.split(" ")[1] || ""}` : "-")}</td>
    </tr>
  `).join("");
}

async function runHistoricalReport() {
  const button = $("runReportButton");
  button.disabled = true;

  try {
    const query = new URLSearchParams();

    // ورودی‌ها شمسی هستند؛ API همچنان تاریخ میلادی محلی دریافت می‌کند.
    const fromJalali = $("reportFromFilter").value.trim();
    const toJalali = $("reportToFilter").value.trim();

    const fromGregorian = FleetComponents.toGregorian(fromJalali);
    const toGregorian = FleetComponents.toGregorian(toJalali);

    if (fromGregorian && toGregorian && fromGregorian > toGregorian) {
      throw new Error("تاریخ شروع بازه نباید بعد از تاریخ پایان باشد.");
    }

    const filters = {
      vehicle_id: $("reportVehicleFilter").value,
      from: fromGregorian,
      to: toGregorian,
      equipment: $("reportEquipmentFilter").value,
      status: $("reportStatusFilter").value
    };

    Object.entries(filters).forEach(([key, value]) => {
      if (value) query.set(key, value);
    });

    const response = await fetch(
      fleetApiUrl(`/api/report${query.toString() ? `?${query.toString()}` : ""}`),
      { cache: "no-store", credentials: "same-origin" }
    );

    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || `HTTP ${response.status}`);
    }

    const vehicleSelect = $("reportVehicleFilter");
    const selectedVehicle = vehicleSelect.value;
    const vehicleOptions = Array.isArray(data.vehicle_options)
      ? data.vehicle_options : [];

    vehicleSelect.innerHTML =
      '<option value="">همه خودروها</option>' +
      vehicleOptions.map(vehicle =>
        `<option value="${escapeHtml(vehicle.id)}">${escapeHtml(vehicle.name)}</option>`
      ).join("");

    if ([...vehicleSelect.options].some(option => option.value === selectedVehicle)) {
      vehicleSelect.value = selectedVehicle;
    }

    const rows = Array.isArray(data.rows) ? data.rows : [];
    renderReportRows(rows);

    $("reportRowsCount").textContent =
      `${rows.length.toLocaleString("fa-IR")} رکورد`;
    $("reportServerTime").textContent =
      `آخرین دریافت از زبیکس: ${data.generated_at || "-"}`;

  } catch (error) {
    console.error("Zabbix history report failed:", error);
    $("reportTable").innerHTML =
      '<tr><td colspan="6" class="empty-state">دریافت تاریخچه از زبیکس ناموفق بود</td></tr>';
    $("reportServerTime").textContent = `خطا: ${error.message}`;
    $("reportRowsCount").textContent = "۰ رکورد";
  } finally {
    button.disabled = false;
  }
}


function formatAlertReportTimestamp(timestamp) {
  if (!timestamp) return "-";

  const date = new Date(Number(timestamp) * 1000);
  if (Number.isNaN(date.getTime())) return "-";

  return date.toLocaleString("fa-IR", {
    timeZone: "Asia/Tehran",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false
  });
}

function renderAlertHistoryRows(rows) {
  const body = $("alertReportTable");

  if (!Array.isArray(rows) || rows.length === 0) {
    body.innerHTML =
      '<tr><td colspan="6" class="empty-state">در این بازه هشداری ثبت نشده است</td></tr>';
    return;
  }

  body.innerHTML = rows.map(row => {
    const typeClass = row.alert_type === "overnight"
      ? "alert-report-overnight"
      : "alert-report-reboot";

    const statusText = row.acknowledged
      ? "تأیید شده"
      : "در انتظار تأیید";

    const statusClassName = row.acknowledged
      ? "alert-report-acknowledged"
      : "alert-report-unacknowledged";

    return `
      <tr>
        <td>${escapeHtml(row.vehicle_name || `خودرو ${row.vehicle_id || ""}`)}</td>
        <td><span class="${typeClass}">${escapeHtml(row.alert_label || "-")}</span></td>
        <td>${escapeHtml(formatAlertReportTimestamp(row.occurrence_time))}</td>
        <td><span class="${statusClassName}">${statusText}</span></td>
        <td>${escapeHtml(formatAlertReportTimestamp(row.acknowledgement_time))}</td>
        <td>${escapeHtml(row.acknowledged_by_name || "—")}</td>
      </tr>
    `;
  }).join("");
}

async function runAlertHistoryReport() {
  const button = $("runAlertHistoryReport");
  button.disabled = true;

  try {
    const query = new URLSearchParams();

    const filters = {
      vehicle_id: $("alertReportVehicle").value,
      alert_type: $("alertReportType").value,
      from: FleetComponents.toGregorian($("alertReportFrom").value.trim()),
      to: FleetComponents.toGregorian($("alertReportTo").value.trim())
    };

    if (filters.from && filters.to && filters.from > filters.to) {
      throw new Error("زمان شروع نباید بعد از زمان پایان باشد.");
    }

    Object.entries(filters).forEach(([key, value]) => {
      if (value) query.set(key, value);
    });

    const suffix = query.toString();
    const url = `/api/alerts/history${suffix ? "?" + suffix : ""}`;

    const response = await fetch(fleetApiUrl(url), {
      cache: "no-store",
      credentials: "same-origin"
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || `HTTP ${response.status}`);
    }

    const vehicleSelect = $("alertReportVehicle");
    const selectedVehicle = vehicleSelect.value;
    const options = Array.isArray(data.vehicle_options)
      ? data.vehicle_options : [];

    vehicleSelect.innerHTML =
      '<option value="">همه خودروها</option>' +
      options.map(vehicle =>
        `<option value="${escapeHtml(vehicle.value)}">${escapeHtml(vehicle.label)}</option>`
      ).join("");

    if ([...vehicleSelect.options].some(
      option => option.value === selectedVehicle
    )) {
      vehicleSelect.value = selectedVehicle;
    }

    const rows = Array.isArray(data.rows) ? data.rows : [];
    renderAlertHistoryRows(rows);

    $("alertReportRowsCount").textContent =
      `${rows.length.toLocaleString("fa-IR")} رکورد`;

    $("alertReportServerTime").textContent =
      `آخرین دریافت از زبیکس: ${formatAlertReportTimestamp(data.generated_at)}`;

  } catch (error) {
    console.error("Alert history report failed:", error);

    $("alertReportTable").innerHTML =
      '<tr><td colspan="5" class="empty-state">دریافت گزارش هشدارها ناموفق بود</td></tr>';

    $("alertReportServerTime").textContent = `خطا: ${error.message}`;
    $("alertReportRowsCount").textContent = "۰ رکورد";
  } finally {
    button.disabled = false;
  }
}



function formatStartupClock(timestamp) {

  if (!timestamp) return "—";

  try {
    return new Intl.DateTimeFormat("fa-IR", {
      timeZone: "Asia/Tehran",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23"
    }).format(new Date(Number(timestamp) * 1000));

  } catch (_) {
    return "—";
  }
}


function formatStartupDate(timestamp) {

  if (!timestamp) return "—";

  try {
    return new Intl.DateTimeFormat("fa-IR-u-ca-persian", {
      timeZone: "Asia/Tehran",
      year: "numeric",
      month: "2-digit",
      day: "2-digit"
    }).format(new Date(Number(timestamp) * 1000));

  } catch (_) {
    return "—";
  }
}


function renderStartupReportRows(rows) {

  const table = $("startupReportTable");

  if (!rows.length) {
    table.innerHTML =
      '<tr><td colspan="3" class="empty-state">در این بازه راه‌اندازی ثبت‌شده‌ای پیدا نشد</td></tr>';
    return;
  }

  table.innerHTML = rows.map(row => `
    <tr>
      <td class="vehicle-id">
        خودرو ${escapeHtml(row.vehicle_id)}
      </td>

      <td>
        ${escapeHtml(formatStartupDate(row.startup_timestamp))}
      </td>

      <td class="startup-time">
        ${escapeHtml(formatStartupClock(row.startup_timestamp))}
      </td>
    </tr>
  `).join("");
}


async function runStartupReport() {

  const button = $("runStartupReport");

  if (button.disabled) return;

  button.disabled = true;

  try {

    const query = new URLSearchParams();

    const filters = {
      vehicle_id: $("startupReportVehicle").value,

      from: FleetComponents.toGregorian(
        $("startupReportFrom").value.trim()
      ),

      to: FleetComponents.toGregorian(
        $("startupReportTo").value.trim()
      )
    };

    if (
      filters.from &&
      filters.to &&
      filters.from > filters.to
    ) {
      throw new Error(
        "زمان شروع نباید بعد از زمان پایان باشد."
      );
    }

    Object.entries(filters).forEach(([key, value]) => {
      if (value) query.set(key, value);
    });

    const suffix = query.toString();

    const url = `/api/startup-report${suffix ? "?" + suffix : ""}`;

    const response = await fetch(fleetApiUrl(url), {
      cache: "no-store",
      credentials: "same-origin"
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || `HTTP ${response.status}`);
    }

    const vehicleSelect = $("startupReportVehicle");
    const selectedVehicle = vehicleSelect.value;

    const options = Array.isArray(data.vehicle_options)
      ? data.vehicle_options
      : [];

    vehicleSelect.innerHTML =
      '<option value="">همه خودروها</option>' +
      options.map(vehicle =>
        `<option value="${escapeHtml(vehicle.value)}">${escapeHtml(vehicle.label)}</option>`
      ).join("");

    if (
      [...vehicleSelect.options].some(
        option => option.value === selectedVehicle
      )
    ) {
      vehicleSelect.value = selectedVehicle;
    }

    const rows = Array.isArray(data.rows)
      ? data.rows
      : [];

    renderStartupReportRows(rows);

    $("startupReportRowsCount").textContent =
      `${rows.length.toLocaleString("fa-IR")} رکورد`;

    $("startupReportServerTime").textContent =
      `آخرین دریافت از زبیکس: ${formatAlertReportTimestamp(data.generated_at)}`;

  } catch (error) {

    console.error("Startup report failed:", error);

    $("startupReportTable").innerHTML =
      `<tr><td colspan="3" class="empty-state">${escapeHtml(error.message)}</td></tr>`;

    $("startupReportServerTime").textContent =
      `خطا: ${error.message}`;

    $("startupReportRowsCount").textContent = "۰ رکورد";

  } finally {

    button.disabled = false;
  }
}

function reportDuration(seconds) {
  const value = Math.max(0, Number(seconds || 0));
  const days = Math.floor(value / 86400);
  const hours = Math.floor((value % 86400) / 3600);
  const minutes = Math.floor((value % 3600) / 60);
  const parts = [];
  if (days) parts.push(`${days} روز`);
  if (hours) parts.push(`${hours} ساعت`);
  if (minutes || !parts.length) parts.push(`${minutes} دقیقه`);
  return parts.join(" و ");
}

FleetComponents.initializeDateTimePickers([
  {
    inputId: "reportFromFilter",
    calendarId: "reportFromCalendar",
    defaultTime: "start"
  },
  {
    inputId: "reportToFilter",
    calendarId: "reportToCalendar",
    defaultTime: "now"
  },
  {
    inputId: "alertReportFrom",
    calendarId: "alertReportFromCalendar",
    defaultTime: "start"
  },
  {
    inputId: "alertReportTo",
    calendarId: "alertReportToCalendar",
    defaultTime: "now"
  },
  {
    inputId: "startupReportFrom",
    calendarId: "startupReportFromCalendar",
    defaultTime: "start"
  },
  {
    inputId: "startupReportTo",
    calendarId: "startupReportToCalendar",
    defaultTime: "now"
  }
]);

$("runAlertHistoryReport").addEventListener("click", runAlertHistoryReport);
$("applyAlertReportFilters").addEventListener("click", runAlertHistoryReport);

$("clearAlertReportFilters").addEventListener("click", () => {
  $("alertReportVehicle").value = "";
  $("alertReportType").value = "";
  $("alertReportFrom").value = "";
  $("alertReportTo").value = "";
  runAlertHistoryReport();
});



$("runStartupReport").addEventListener("click", runStartupReport);
$("applyStartupReportFilters").addEventListener("click", runStartupReport);

$("clearStartupReportFilters").addEventListener("click", () => {
  $("startupReportVehicle").value = "";
  $("startupReportFrom").value = "";
  $("startupReportTo").value = "";
  runStartupReport();
});

$("runReportButton").addEventListener("click", runHistoricalReport);
$("applyReportFilters").addEventListener("click", runHistoricalReport);

$("clearReportFilters").addEventListener("click", () => {
  $("reportVehicleFilter").value = "";
  $("reportFromFilter").value = "";
  $("reportToFilter").value = "";
  $("reportEquipmentFilter").value = "";
  $("reportStatusFilter").value = "";
  runHistoricalReport();
});

refreshDashboard();
loadFailureTrend();

window.setInterval(() => refreshDashboard(false), 30000);
window.setInterval(() => runHistoricalReport(), 60000);
window.setInterval(() => runAlertHistoryReport(), 60000);
window.setInterval(() => runStartupReport(), 60000);
window.setInterval(() => loadFailureTrend(), 300000);

runHistoricalReport();
runAlertHistoryReport();
runStartupReport();
