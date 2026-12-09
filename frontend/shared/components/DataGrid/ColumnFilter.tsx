import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import './ColumnFilter.css';

export interface ColumnFilterProps {
  label: string;
  options: string[];
  selected: string[];
  onChange: (values: string[]) => void;
  ariaLabel?: string;
  selectAllLabel?: string;
  clearFilterLabel?: string;
  emptyLabel?: string;
  closeLabel?: string;
  direction?: 'ltr' | 'rtl';
}

export function ColumnFilter({
  label,
  options,
  selected,
  onChange,
  ariaLabel,
  selectAllLabel = 'Select all',
  clearFilterLabel = 'Clear filter',
  emptyLabel = 'No options available',
  closeLabel = 'Close',
  direction = 'ltr',
}: ColumnFilterProps) {
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState({ top: 0, left: 0 });
  const wrapperRef = useRef<HTMLSpanElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLSpanElement>(null);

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
        className={`excel-filter__trigger ${selected.length ? 'is-filtered' : ''}`}
        aria-label={ariaLabel || `Filter ${label}`}
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        <span aria-hidden="true">▼</span>
        {selected.length > 0 && <small>{selected.length}</small>}
      </button>

      {open && createPortal(
        <span
          ref={menuRef}
          dir={direction}
          className="excel-filter__menu"
          style={{ top: position.top, left: position.left }}
          onClick={(event) => event.stopPropagation()}
        >
          <span className="excel-filter__actions">
            <button type="button" onClick={() => onChange([...options])}>
              {selectAllLabel}
            </button>
            <button type="button" onClick={() => onChange([])}>
              {clearFilterLabel}
            </button>
          </span>

          <span className="excel-filter__options">
            {options.map((option) => (
              <label key={option}>
                <input
                  type="checkbox"
                  checked={selected.includes(option)}
                  onChange={(event) => {
                    onChange(
                      event.target.checked
                        ? [...selected, option]
                        : selected.filter((item) => item !== option)
                    );
                  }}
                />
                <span dir="auto">{option}</span>
              </label>
            ))}
            {!options.length && <small>{emptyLabel}</small>}
          </span>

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
