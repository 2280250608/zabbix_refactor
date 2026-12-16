import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import './ColumnFilter.css';

export interface ColumnFilterProps {
  label: string;
  options?: string[];
  selected?: string[];
  onChange?: (values: string[]) => void;
  mode?: 'options' | 'date-range';
  dateRange?: { from: string; to: string };
  onDateRangeChange?: (range: { from: string; to: string }) => void;
  ariaLabel?: string;
  selectAllLabel?: string;
  clearFilterLabel?: string;
  emptyLabel?: string;
  closeLabel?: string;
  fromDateLabel?: string;
  toDateLabel?: string;
  direction?: 'ltr' | 'rtl';
  singleSelect?: boolean;
}

const JALALI_MONTHS = [
  'فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور',
  'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند',
];
const WEEK_DAYS = ['ش', 'ی', 'د', 'س', 'چ', 'پ', 'ج'];
const BREAKS = [-61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210, 1635, 2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178];

const div = (a: number, b: number) => Math.trunc(a / b);
const mod = (a: number, b: number) => a - Math.floor(a / b) * b;

function jalaliCalendar(jy: number) {
  const gy = jy + 621;
  let leapJ = -14;
  let jp = BREAKS[0];
  let jump = 0;

  for (let i = 1; i < BREAKS.length; i += 1) {
    const jm = BREAKS[i];
    jump = jm - jp;
    if (jy < jm) break;
    leapJ += div(jump, 33) * 8 + div(mod(jump, 33), 4);
    jp = jm;
  }

  let n = jy - jp;
  leapJ += div(n, 33) * 8 + div(mod(n, 33) + 3, 4);
  if (mod(jump, 33) === 4 && jump - n === 4) leapJ += 1;

  const leapG = div(gy, 4) - div((div(gy, 100) + 1) * 3, 4) - 150;
  const march = 20 + leapJ - leapG;

  if (jump - n < 6) n = n - jump + div(jump + 4, 33) * 33;
  let leap = mod(mod(n + 1, 33) - 1, 4);
  if (leap === -1) leap = 4;

  return { leap, march };
}

function gregorianToDay(gy: number, gm: number, gd: number) {
  let d = div((gy + div(gm - 8, 6) + 100100) * 1461, 4)
    + div(153 * mod(gm + 9, 12) + 2, 5) + gd - 34840408;
  d -= div(div(gy + 100100 + div(gm - 8, 6), 100) * 3, 4) - 752;
  return d;
}

function dayToGregorian(jdn: number) {
  let j = 4 * jdn + 139361631;
  j += div(div(4 * jdn + 183187720, 146097) * 3, 4) * 4 - 3908;
  const i = div(mod(j, 1461), 4) * 5 + 308;
  const gd = div(mod(i, 153), 5) + 1;
  const gm = mod(div(i, 153), 12) + 1;
  const gy = div(j, 1461) - 100100 + div(8 - gm, 6);
  return { gy, gm, gd };
}

function toJalali(gy: number, gm: number, gd: number) {
  const jy = gy - 621;
  const r = jalaliCalendar(jy);
  const jdn = gregorianToDay(gy, gm, gd);
  const march = gregorianToDay(gy, 3, r.march);
  let k = jdn - march;

  if (k >= 0) {
    if (k <= 185) {
      return { jy, jm: 1 + div(k, 31), jd: mod(k, 31) + 1 };
    }
    k -= 186;
  } else {
    const previous = jalaliCalendar(jy - 1);
    const previousMarch = gregorianToDay(gy - 1, 3, previous.march);
    k = jdn - previousMarch;
    return { jy: jy - 1, jm: 7 + div(k - 186, 30), jd: mod(k - 186, 30) + 1 };
  }

  return { jy, jm: 7 + div(k, 30), jd: mod(k, 30) + 1 };
}

function toGregorian(jy: number, jm: number, jd: number) {
  const r = jalaliCalendar(jy);
  const gy = jy + 621;
  const marchDay = gregorianToDay(gy, 3, r.march);
  const offset = jm <= 6
    ? (jm - 1) * 31 + jd - 1
    : 186 + (jm - 7) * 30 + jd - 1;
  return dayToGregorian(marchDay + offset);
}

function jalaliMonthLength(jy: number, jm: number) {
  if (jm <= 6) return 31;
  if (jm <= 11) return 30;
  return jalaliCalendar(jy).leap === 0 ? 30 : 29;
}

function toIsoDate(gy: number, gm: number, gd: number) {
  return `${gy}-${String(gm).padStart(2, '0')}-${String(gd).padStart(2, '0')}`;
}

function isoToJalali(value: string) {
  if (!value) return null;
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return null;
  return toJalali(Number(match[1]), Number(match[2]), Number(match[3]));
}

function jalaliToday() {
  const now = new Date();
  return toJalali(now.getFullYear(), now.getMonth() + 1, now.getDate());
}

function faNumber(value: number | string) {
  return String(value).replace(/\d/g, (digit) => '۰۱۲۳۴۵۶۷۸۹'[Number(digit)]);
}

function jalaliDisplay(value: string) {
  const date = isoToJalali(value);
  return date ? `${faNumber(date.jy)}/${faNumber(String(date.jm).padStart(2, '0'))}/${faNumber(String(date.jd).padStart(2, '0'))}` : '';
}

type DateField = 'from' | 'to';

export function ColumnFilter({
  label,
  options = [],
  selected = [],
  onChange,
  mode = 'options',
  dateRange = { from: '', to: '' },
  onDateRangeChange,
  ariaLabel,
  selectAllLabel = 'Select all',
  clearFilterLabel = 'Clear filter',
  emptyLabel = 'No options available',
  closeLabel = 'Close',
  fromDateLabel = 'از تاریخ',
  toDateLabel = 'تا تاریخ',
  direction = 'ltr',
  singleSelect = false,
}: ColumnFilterProps) {
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState({ top: 0, left: 0 });
  const [activeDateField, setActiveDateField] = useState<DateField>('from');
  const [draftDateRange, setDraftDateRange] = useState(dateRange);
  const [viewMonth, setViewMonth] = useState(() => {
    const initial = jalaliToday();
    return { jy: initial.jy, jm: initial.jm };
  });

  const wrapperRef = useRef<HTMLSpanElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLSpanElement>(null);
  const isFiltered = mode === 'date-range'
    ? Boolean(dateRange.from || dateRange.to)
    : selected.length > 0;

  useLayoutEffect(() => {
    if (!open) return;

    const updatePosition = () => {
      const rect = triggerRef.current?.getBoundingClientRect();
      if (!rect) return;

      const width = mode === 'date-range' ? 310 : 220;
      const menuHeight = Math.min(menuRef.current?.offsetHeight || 390, window.innerHeight - 16);
      const spaceBelow = window.innerHeight - rect.bottom;
      const placeAbove = spaceBelow < menuHeight + 7 && rect.top > spaceBelow;
      const top = placeAbove
        ? Math.max(8, rect.top - menuHeight - 7)
        : Math.min(rect.bottom + 7, window.innerHeight - menuHeight - 8);
      const left = Math.max(8, Math.min(rect.right - width, window.innerWidth - width - 8));
      setPosition({ top, left });
    };

    updatePosition();
    window.addEventListener('resize', updatePosition);
    window.addEventListener('scroll', updatePosition, true);
    return () => {
      window.removeEventListener('resize', updatePosition);
      window.removeEventListener('scroll', updatePosition, true);
    };
  }, [open, options.length, mode, viewMonth]);

  useEffect(() => {
    if (!open) return;

    const handleOutsideClick = (event: PointerEvent) => {
      const target = event.target as Node;
      if (!wrapperRef.current?.contains(target) && !menuRef.current?.contains(target)) {
        setOpen(false);
      }
    };
    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false);
    };

    document.addEventListener('pointerdown', handleOutsideClick);
    document.addEventListener('keydown', handleEscape);
    return () => {
      document.removeEventListener('pointerdown', handleOutsideClick);
      document.removeEventListener('keydown', handleEscape);
    };
  }, [open]);

  useEffect(() => {
    setDraftDateRange(dateRange);
  }, [dateRange.from, dateRange.to]);

  const openDatePicker = (field: DateField) => {
    setActiveDateField(field);
    const selectedDate = isoToJalali(draftDateRange[field]) || jalaliToday();
    setViewMonth({ jy: selectedDate.jy, jm: selectedDate.jm });
    setOpen(true);
  };

  const changeMonth = (delta: number) => {
    setViewMonth((current) => {
      const index = current.jy * 12 + current.jm - 1 + delta;
      return { jy: div(index, 12), jm: mod(index, 12) + 1 };
    });
  };

  const selectDate = (day: number) => {
    const gregorian = toGregorian(viewMonth.jy, viewMonth.jm, day);
    const iso = toIsoDate(gregorian.gy, gregorian.gm, gregorian.gd);

    if (activeDateField === 'from') {
      setDraftDateRange((current) => ({
        from: iso,
        to: current.to && current.to < iso ? '' : current.to,
      }));
      setActiveDateField('to');
    } else {
      setDraftDateRange((current) => ({
        from: current.from && current.from > iso ? iso : current.from,
        to: iso,
      }));
    }
  };

  const firstDay = toGregorian(viewMonth.jy, viewMonth.jm, 1);
  const offset = (new Date(Date.UTC(firstDay.gy, firstDay.gm - 1, firstDay.gd)).getUTCDay() + 1) % 7;
  const daysInMonth = jalaliMonthLength(viewMonth.jy, viewMonth.jm);
  const calendarCells = Array.from({ length: 42 }, (_, index) => {
    const day = index - offset + 1;
    return day >= 1 && day <= daysInMonth ? day : null;
  });

  const selectedIso = draftDateRange[activeDateField];
  const minDate = activeDateField === 'to' ? draftDateRange.from : '';
  const maxDate = activeDateField === 'from' ? draftDateRange.to : '';

  return (
    <span ref={wrapperRef} className="excel-filter">
      <button
        ref={triggerRef}
        type="button"
        className={`excel-filter__trigger ${isFiltered ? 'is-filtered' : ''}`}
        aria-label={ariaLabel || `Filter ${label}`}
        aria-expanded={open}
        onClick={() => {
          if (open) setOpen(false);
          else if (mode === 'date-range') openDatePicker('from');
          else setOpen(true);
        }}
      >
        <span aria-hidden="true">▼</span>
        {isFiltered && <small>{mode === 'date-range' ? '۱' : selected.length}</small>}
      </button>

      {open && createPortal(
        <span
          ref={menuRef}
          dir={direction}
          className={`excel-filter__menu${mode === 'date-range' ? ' excel-filter__menu--date-range' : ''}`}
          style={{ top: position.top, left: position.left }}
          onClick={(event) => event.stopPropagation()}
        >
          {mode === 'date-range' ? (
            <span className="excel-filter__date-fields" dir="rtl">
              <span className="excel-filter__date-tabs">
                <button
                  type="button"
                  className={activeDateField === 'from' ? 'is-active' : ''}
                  onClick={() => openDatePicker('from')}
                >
                  {fromDateLabel}
                  <strong>{draftDateRange.from ? jalaliDisplay(draftDateRange.from) : 'انتخاب نشده'}</strong>
                </button>
                <button
                  type="button"
                  className={activeDateField === 'to' ? 'is-active' : ''}
                  onClick={() => openDatePicker('to')}
                >
                  {toDateLabel}
                  <strong>{draftDateRange.to ? jalaliDisplay(draftDateRange.to) : 'انتخاب نشده'}</strong>
                </button>
              </span>

              <span className="excel-filter__calendar">
                <span className="excel-filter__calendar-header">
                  <button type="button" aria-label="ماه قبل" onClick={() => changeMonth(-1)}>‹</button>
                  <select
                    aria-label="ماه"
                    value={viewMonth.jm}
                    onChange={(event) => setViewMonth((current) => ({ ...current, jm: Number(event.target.value) }))}
                  >
                    {JALALI_MONTHS.map((month, index) => (
                      <option key={month} value={index + 1}>{month}</option>
                    ))}
                  </select>
                  <select
                    aria-label="سال"
                    value={viewMonth.jy}
                    onChange={(event) => setViewMonth((current) => ({ ...current, jy: Number(event.target.value) }))}
                  >
                    {Array.from({ length: 31 }, (_, index) => viewMonth.jy - 15 + index).map((year) => (
                      <option key={year} value={year}>{faNumber(year)}</option>
                    ))}
                  </select>
                  <button type="button" aria-label="ماه بعد" onClick={() => changeMonth(1)}>›</button>
                </span>

                <span className="excel-filter__calendar-grid">
                  {WEEK_DAYS.map((day) => (
                    <strong key={day} className="excel-filter__weekday">{day}</strong>
                  ))}
                  {calendarCells.map((day, index) => {
                    if (!day) return <span key={`empty-${index}`} className="excel-filter__day-empty" />;
                    const gregorian = toGregorian(viewMonth.jy, viewMonth.jm, day);
                    const iso = toIsoDate(gregorian.gy, gregorian.gm, gregorian.gd);
                    const disabled = Boolean((minDate && iso < minDate) || (maxDate && iso > maxDate));
                    const isSelected = iso === selectedIso;
                    const today = jalaliToday();
                    const isToday =
                      viewMonth.jy === today.jy &&
                      viewMonth.jm === today.jm &&
                      day === today.jd;
                    return (
                      <button
                        key={iso}
                        type="button"
                        className={`excel-filter__day${isSelected ? ' is-selected' : ''}${isToday ? ' is-today' : ''}`}
                        disabled={disabled}
                        aria-pressed={isSelected}
                        onClick={() => selectDate(day)}
                      >
                        {faNumber(day)}
                      </button>
                    );
                  })}
                </span>
              </span>

              <span className="excel-filter__date-actions">
                <button
                  type="button"
                  className="excel-filter__clear-date"
                  onClick={() => setDraftDateRange({ from: '', to: '' })}
                >
                  {clearFilterLabel}
                </button>
                <button
                  type="button"
                  className="excel-filter__apply-date"
                  onClick={() => {
                    onDateRangeChange?.(draftDateRange);
                    setOpen(false);
                  }}
                >
                  اعمال فیلتر
                </button>
              </span>
            </span>
          ) : (
            <>
              <span className="excel-filter__actions">
                {!singleSelect && (
                  <button type="button" onClick={() => onChange?.([...options])}>
                    {selectAllLabel}
                  </button>
                )}
                <button type="button" onClick={() => onChange?.([])}>
                  {clearFilterLabel}
                </button>
              </span>
              <span className="excel-filter__options">
                {options.map((option) => (
                  <label key={option}>
                    <input
                      type={singleSelect ? 'radio' : 'checkbox'}
                      name={singleSelect ? `column-filter-${label}` : undefined}
                      checked={selected.includes(option)}
                      onChange={(event) => onChange?.(
                        singleSelect
                          ? (event.target.checked ? [option] : [])
                          : event.target.checked
                            ? [...selected, option]
                            : selected.filter((item) => item !== option)
                      )}
                    />
                    <span dir="auto">{option}</span>
                  </label>
                ))}
                {!options.length && <small>{emptyLabel}</small>}
              </span>
            </>
          )}

          <button
            type="button"
            className="excel-filter__close"
            onClick={() => setOpen(false)}
          >
            {closeLabel}
          </button>
        </span>,
        document.body
      )}
    </span>
  );
}
