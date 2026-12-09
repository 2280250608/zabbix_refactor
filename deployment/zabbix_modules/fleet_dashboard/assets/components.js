(() => {
function normalizeDateDigits(value) {
  return String(value || "")
    .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
    .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)))
    .trim();
}

function dateDiv(a, b) {
  return Math.floor(a / b);
}

function dateMod(a, b) {
  return a - Math.floor(a / b) * b;
}

function jalaliCalendar(jy) {
  const breaks = [-61, 9, 38, 199, 426, 686, 756, 818, 1111,
    1181, 1210, 1635, 2060, 2097, 2192, 2262, 2324, 2394,
    2456, 3178];

  const gy = jy + 621;
  let leapJ = -14;
  let jp = breaks[0];
  let jump = 0;

  for (let i = 1; i < breaks.length; i++) {
    const jm = breaks[i];
    jump = jm - jp;
    if (jy < jm) break;
    leapJ += dateDiv(jump, 33) * 8 + dateDiv(dateMod(jump, 33), 4);
    jp = jm;
  }

  let n = jy - jp;
  leapJ += dateDiv(n, 33) * 8 + dateDiv(dateMod(n, 33) + 3, 4);

  if (dateMod(jump, 33) === 4 && jump - n === 4) leapJ += 1;

  const leapG = dateDiv(gy, 4) -
    dateDiv((dateDiv(gy, 100) + 1) * 3, 4) - 150;
  const march = 20 + leapJ - leapG;

  if (jump - n < 6) {
    n = n - jump + dateDiv(jump + 4, 33) * 33;
  }

  let leap = dateMod(dateMod(n + 1, 33) - 1, 4);
  if (leap === -1) leap = 4;

  return { gy, march, leap };
}

function jalaliToJdn(jy, jm, jd) {
  const cal = jalaliCalendar(jy);
  return gregorianToJdn(cal.gy, 3, cal.march) +
    (jm - 1) * 31 - dateDiv(jm, 7) * (jm - 7) + jd - 1;
}

function gregorianToJdn(gy, gm, gd) {
  const a = dateDiv(14 - gm, 12);
  const y = gy + 4800 - a;
  const m = gm + 12 * a - 3;
  return gd + dateDiv(153 * m + 2, 5) + 365 * y +
    dateDiv(y, 4) - dateDiv(y, 100) + dateDiv(y, 400) - 32045;
}

function jdnToGregorian(jdn) {
  const a = jdn + 32044;
  const b = Math.floor((4 * a + 3) / 146097);
  const c = a - Math.floor(146097 * b / 4);
  const d = Math.floor((4 * c + 3) / 1461);
  const e = c - Math.floor(1461 * d / 4);
  const m = Math.floor((5 * e + 2) / 153);

  const gy = 100 * b + d - 4800 + Math.floor(m / 10);
  const gm = m + 3 - 12 * Math.floor(m / 10);
  const gd = e - Math.floor((153 * m + 2) / 5) + 1;

  return { gy, gm, gd };
}

function jalaliToGregorianInput(value) {
  const normalized = normalizeDateDigits(value).trim();
  if (!normalized) return "";

  const match = normalized.match(
    /^(\d{4})[\/-](\d{1,2})[\/-](\d{1,2})\s+(\d{1,2}):(\d{2})$/
  );

  if (!match) {
    throw new Error("تاریخ را به شکل سال/ماه/روز ساعت:دقیقه وارد کن.");
  }

  const jy = Number(match[1]);
  const jm = Number(match[2]);
  const jd = Number(match[3]);
  const hour = Number(match[4]);
  const minute = Number(match[5]);

  if (jy < 1200 || jy > 1600 || jm < 1 || jm > 12 ||
      jd < 1 || jd > 31 || hour < 0 || hour > 23 ||
      minute < 0 || minute > 59) {
    throw new Error("مقدار تاریخ یا ساعت معتبر نیست.");
  }

  const leap = jalaliCalendar(jy).leap === 0;
  const maxDay = jm <= 6 ? 31 : jm <= 11 ? 30 : (leap ? 30 : 29);

  if (jd > maxDay) {
    throw new Error("روز واردشده در این ماه شمسی معتبر نیست.");
  }

  const g = jdnToGregorian(jalaliToJdn(jy, jm, jd));
  const pad = n => String(n).padStart(2, "0");

  return `${g.gy}-${pad(g.gm)}-${pad(g.gd)}T${pad(hour)}:${pad(minute)}`;
}

function formatReportDate(value) {
  if (!value) return "-";

  const normalized = normalizeDateDigits(value);
  const match = normalized.match(
    /^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?$/
  );

  if (!match) return value;

  const [, y, m, d, h, min, sec] = match;
  const date = new Date(
    Number(y), Number(m) - 1, Number(d),
    Number(h || 0), Number(min || 0), Number(sec || 0)
  );

  if (Number.isNaN(date.getTime())) return value;

  const options = {
    calendar: "persian",
    numberingSystem: "arab",
    year: "numeric",
    month: "2-digit",
    day: "2-digit"
  };

  if (h !== undefined) {
    options.hour = "2-digit";
    options.minute = "2-digit";
    if (sec !== undefined) options.second = "2-digit";
    options.hourCycle = "h23";
  }

  try {
    return new Intl.DateTimeFormat("fa-IR-u-ca-persian", options).format(date);
  } catch (_) {
    return value;
  }
}

function localDateTimeInput(date) {
  const pad = value => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function gregorianInputToJalali(value) {
  if (!value) return "";
  return formatReportDate(value.replace("T", " "));
}




// تقویم شمسی گزارش؛ بدون وابستگی خارجی
const reportJalaliMonthNames = [
  "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
  "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"
];

const reportJalaliWeekDays = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه",
                              "چهارشنبه", "پنجشنبه", "جمعه"];

function reportFaDigits(value) {
  return String(value).replace(/\d/g, digit => "۰۱۲۳۴۵۶۷۸۹"[Number(digit)]);
}

function reportJalaliPartsFromDate(date) {
  const parts = new Intl.DateTimeFormat(
    "en-u-ca-persian-nu-latn",
    { year: "numeric", month: "numeric", day: "numeric" }
  ).formatToParts(date);

  const result = {};
  parts.forEach(part => {
    if (part.type === "year" || part.type === "month" || part.type === "day") {
      result[part.type] = Number(part.value);
    }
  });
  return { year: result.year, month: result.month, day: result.day };
}

function reportParseJalaliInput(value) {
  const normalized = normalizeDateDigits(value).trim();
  const match = normalized.match(
    /^(\d{4})[\/-](\d{1,2})[\/-](\d{1,2})\s+(\d{1,2}):(\d{2})$/
  );

  if (!match) return null;

  return {
    year: Number(match[1]),
    month: Number(match[2]),
    day: Number(match[3]),
    hour: Number(match[4]),
    minute: Number(match[5])
  };
}

function reportFormatJalaliInput(parts) {
  const pad = value => String(value).padStart(2, "0");
  return reportFaDigits(
    `${parts.year}/${pad(parts.month)}/${pad(parts.day)} ` +
    `${pad(parts.hour)}:${pad(parts.minute)}`
  );
}

function reportRenderCalendar(root, state) {
  const firstJdn = jalaliToJdn(state.year, state.month, 1);
  const nextMonth = state.month === 12
    ? { year: state.year + 1, month: 1 }
    : { year: state.year, month: state.month + 1 };

  const daysInMonth =
    jalaliToJdn(nextMonth.year, nextMonth.month, 1) - firstJdn;
  const offset = (firstJdn % 7 + 2) % 7;
  const cells = [];

  for (let i = 0; i < offset; i++) {
    cells.push('<span class="report-calendar-empty"></span>');
  }

  for (let day = 1; day <= daysInMonth; day++) {
    const selected = day === state.day ? " is-selected" : "";
    cells.push(
      `<button type="button" class="report-calendar-day${selected}" ` +
      `data-calendar-day="${day}">${reportFaDigits(day)}</button>`
    );
  }

  const mode = state.clockMode || "hour";
  const value = mode === "hour" ? state.hour : state.minute;
  const labels = mode === "hour"
    ? Array.from({length: 24}, (_, i) => i)
    : Array.from({length: 12}, (_, i) => i * 5);

  const clockLabels = labels.map((number, index) => {
    const angle = (mode === "hour" ? index % 12 * 30 : index * 30) - 90;
    const radius = mode === "hour" && number >= 12 ? 29 : 41;
    const x = 50 + Math.cos(angle * Math.PI / 180) * radius;
    const y = 50 + Math.sin(angle * Math.PI / 180) * radius;
    const selected = number === value ? " is-selected" : "";
    return `<button type="button" class="report-clock-number${selected}"
      style="left:${x}%;top:${y}%"
      data-clock-value="${number}">${reportFaDigits(String(number).padStart(2, "0"))}</button>`;
  }).join("");

  const handAngle = mode === "hour"
    ? 180 + (state.hour % 12) * 30
    : 180 + state.minute * 6;

  root.innerHTML = `
    <div class="report-calendar-heading">
      <button type="button" data-calendar-action="prev" aria-label="ماه قبل">‹</button>
      <span class="report-calendar-month">${reportJalaliMonthNames[state.month - 1]}</span>
      <input type="number" class="report-calendar-year"
             min="1200" max="1600" step="1"
             data-calendar-year value="${state.year}" aria-label="سال شمسی">
      <button type="button" data-calendar-action="next" aria-label="ماه بعد">›</button>
    </div>

    <div class="report-calendar-body">
      <div class="report-clock-panel">
      <div class="report-clock-readout">
        <button type="button" data-clock-mode="hour"
          class="${mode === "hour" ? "is-active" : ""}">
          ${reportFaDigits(String(state.hour).padStart(2, "0"))}
        </button>
        <span>:</span>
        <button type="button" data-clock-mode="minute"
          class="${mode === "minute" ? "is-active" : ""}">
          ${reportFaDigits(String(state.minute).padStart(2, "0"))}
        </button>
      </div>
      <div class="report-clock-hint">${mode === "hour" ? "انتخاب ساعت" : "انتخاب دقیقه"}</div>
      <div class="report-clock-face" data-clock-face>
        <div class="report-clock-hand" style="transform:rotate(${handAngle}deg)"></div>
        <span class="report-clock-center"></span>
        ${clockLabels}
      </div>
      </div>

      <div class="report-calendar-date-panel">
        <div class="report-calendar-weekdays">
          ${reportJalaliWeekDays.map(day => `<span>${day}</span>`).join("")}
        </div>
        <div class="report-calendar-days">${cells.join("")}</div>
      </div>
    </div>

    <div class="report-calendar-footer">
      <button type="button" class="clear-filters" data-calendar-action="today">امروز</button>
      <div class="report-calendar-footer-actions">
        <button type="button" class="clear-filters" data-calendar-action="cancel">لغو</button>
        <button type="button" class="primary-button" data-calendar-action="apply">تأیید</button>
      </div>
    </div>
  `;
}

function initializeDateTimePickers(definitions) {
  if (!Array.isArray(definitions)) {
    throw new Error("DateTimePicker definitions must be an array.");
  }

  const now = new Date();
  const today = reportJalaliPartsFromDate(now);

  definitions.forEach((definition) => {
    const input = document.getElementById(definition.inputId);
    const root = document.getElementById(definition.calendarId);
    if (!input || !root) return;

    const state = {
      year: today.year,
      month: today.month,
      day: today.day,
      hour: definition.defaultTime === "start" ? 0 : now.getHours(),
      minute: definition.defaultTime === "start" ? 0 : now.getMinutes()
    };

    input.value = reportFormatJalaliInput(state);

    function syncStateFromInput() {
      const parsed = reportParseJalaliInput(input.value);
      if (!parsed) return false;

      try {
        // اعتبارسنجی کامل روز ماه و ساعت
        jalaliToGregorianInput(input.value);
        Object.assign(state, parsed);
        return true;
      } catch (_) {
        return false;
      }
    }

    let originalState = {...state};

    function openCalendar() {
      syncStateFromInput();
      originalState = {...state};
      state.clockMode = "hour";
      reportRenderCalendar(root, state);
      root.hidden = false;
      root.classList.add("is-open");
    }

    function closeCalendar() {
      root.hidden = true;
      root.classList.remove("is-open");
    }

    function cancelCalendar() {
      Object.assign(state, originalState);
      closeCalendar();
    }


    root.addEventListener("click", event => {
      const actionButton = event.target.closest("[data-calendar-action]");
      const dayButton = event.target.closest("[data-calendar-day]");
      const clockModeButton = event.target.closest("[data-clock-mode]");
      const clockValueButton = event.target.closest("[data-clock-value]");
      const clockFace = event.target.closest("[data-clock-face]");

      if (dayButton) {
        state.day = Number(dayButton.dataset.calendarDay);
        reportRenderCalendar(root, state);
        return;
      }

      if (clockModeButton) {
        state.clockMode = clockModeButton.dataset.clockMode;
        reportRenderCalendar(root, state);
        return;
      }

      if (clockValueButton) {
        const selected = Number(clockValueButton.dataset.clockValue);
        if (state.clockMode === "hour") state.hour = selected;
        else state.minute = selected;
        state.clockMode = state.clockMode === "hour" ? "minute" : "hour";
        reportRenderCalendar(root, state);
        return;
      }

      if (clockFace && event.target === clockFace) {
        const rect = clockFace.getBoundingClientRect();
        const dx = event.clientX - (rect.left + rect.width / 2);
        const dy = event.clientY - (rect.top + rect.height / 2);
        let angle = Math.atan2(dy, dx) * 180 / Math.PI + 90;
        if (angle < 0) angle += 360;

        if (state.clockMode === "hour") {
          const slot = Math.round(angle / 30) % 12;
          const radius = Math.hypot(dx, dy);
          const innerRing = radius < rect.width * 0.185;
          state.hour = slot + (innerRing ? 12 : 0);
          state.clockMode = "minute";
        } else {
          const slot = Math.round(angle / 30) % 12;
          state.minute = slot * 5;
          state.clockMode = "hour";
        }
        reportRenderCalendar(root, state);
        return;
      }

      if (!actionButton) return;

      const action = actionButton.dataset.calendarAction;

      if (action === "prev" || action === "next") {
        state.month += action === "next" ? 1 : -1;
        if (state.month > 12) {
          state.month = 1;
          state.year++;
        } else if (state.month < 1) {
          state.month = 12;
          state.year--;
        }

        const maxDay = state.month <= 6 ? 31 :
          state.month <= 11 ? 30 :
          (jalaliCalendar(state.year).leap === 0 ? 30 : 29);

        state.day = Math.min(state.day, maxDay);
        reportRenderCalendar(root, state);
        return;
      }

      if (action === "today") {
        const now = new Date();
        Object.assign(state, today, {
          hour: now.getHours(),
          minute: now.getMinutes()
        });
        reportRenderCalendar(root, state);
        return;
      }

      if (action === "cancel") {
        cancelCalendar();
        return;
      }

      if (action === "apply") {
        const maxDay = state.month <= 6 ? 31 :
          state.month <= 11 ? 30 :
          (jalaliCalendar(state.year).leap === 0 ? 30 : 29);

        state.day = Math.min(Math.max(1, state.day), maxDay);
        input.value = reportFormatJalaliInput(state);
        closeCalendar();
        input.dispatchEvent(new Event("change", { bubbles: true }));
      }
    });

    root.addEventListener("change", event => {
      if (event.target.hasAttribute("data-calendar-year")) {
        const year = Number(event.target.value);

        if (!Number.isInteger(year) || year < 1200 || year > 1600) {
          event.target.value = state.year;
          return;
        }

        state.year = year;

        const maxDay = state.month <= 6 ? 31 :
          state.month <= 11 ? 30 :
          (jalaliCalendar(state.year).leap === 0 ? 30 : 29);

        state.day = Math.min(state.day, maxDay);
        reportRenderCalendar(root, state);
        return;
      }

      const field = event.target.dataset.calendarTime;
      if (field !== "hour" && field !== "minute") return;

      const value = Number(event.target.value);
      const max = field === "hour" ? 23 : 59;
      state[field] = Math.min(
        max,
        Math.max(0, Number.isFinite(value) ? value : 0)
      );
    });

    const toggle = document.querySelector(
      `[data-calendar-target="${definition.calendarId}"]`
    );

    function handleCalendarOpen(event) {
      event.preventDefault();
      if (root.hidden) openCalendar();
    }

    input.addEventListener("click", handleCalendarOpen);

    if (toggle) {
      toggle.addEventListener("click", handleCalendarOpen);
    }

    document.addEventListener("click", event => {
      if (root.hidden) return;

      // مسیر رویداد حتی پس از بازسازی محتوای تقویم حفظ می‌شود.
      const path = event.composedPath();
      const clickedInsideCalendar = path.includes(root);
      const clickedInput = path.includes(input);
      const clickedToggle = toggle && path.includes(toggle);

      if (!clickedInsideCalendar && !clickedInput && !clickedToggle) {
        cancelCalendar();
      }
    });

  });
}



window.FleetComponents = {
  initializeDateTimePickers,
  toGregorian: jalaliToGregorianInput,
  formatDate: formatReportDate
};

})();
