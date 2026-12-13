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

      const menuHeight = Math.min(menuRef.current?.offsetHeight || 310, 310);
      const spaceBelow = window.innerHeight - rect.bottom;
      const placeAbove = spaceBelow < menuHeight + 7 && rect.top > spaceBelow;

      const top = placeAbove
        ? Math.max(8, rect.top - menuHeight - 7)
        : Math.min(rect.bottom + 7, window.innerHeight - menuHeight - 8);

      const left = Math.max(8, Math.min(rect.right - 220, window.innerWidth - 228));
      setPosition({ top, left });
    };

    updatePosition();
    window.addEventListener('resize', updatePosition);
    window.addEventListener('scroll', updatePosition, true);

    return () => {
      window.removeEventListener('resize', updatePosition);
      window.removeEventListener('scroll', updatePosition, true);
    };
  }, [open, options.length]);

  useEffect(() => {
    if (!open) return;

    const handleOutsideClick = (event: PointerEvent) => {
      const target = event.target as Node;
      if (
        !wrapperRef.current?.contains(target) &&
        !menuRef.current?.contains(target)
      ) {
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

  return (
    <span ref={wrapperRef} className="excel-filter">
      <button
        ref={triggerRef}
        type="button"
        className={`excel-filter__trigger ${isFiltered ? 'is-filtered' : ''}`}
        aria-label={ariaLabel || `Filter ${label}`}
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        <span aria-hidden="true">▼</span>
        {isFiltered && <small>{mode === 'date-range' ? '1' : selected.length}</small>}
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
            <span className="excel-filter__date-fields">
              <label>{fromDateLabel}
                <input
                  type="date"
                  value={dateRange.from}
                  max={dateRange.to || undefined}
                  onChange={(event) => onDateRangeChange?.({ ...dateRange, from: event.target.value })}
                />
              </label>
              <label>{toDateLabel}
                <input
                  type="date"
                  value={dateRange.to}
                  min={dateRange.from || undefined}
                  onChange={(event) => onDateRangeChange?.({ ...dateRange, to: event.target.value })}
                />
              </label>
              <button type="button" onClick={() => onDateRangeChange?.({ from: '', to: '' })}>
                {clearFilterLabel}
              </button>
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
