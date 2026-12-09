import './DataGrid.css';
import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';

interface DataGridBaseProps {
  children: ReactNode;
  hasActiveFilters: boolean;
  onClearFilters: () => void;
  clearFiltersLabel?: string;
  direction?: 'ltr' | 'rtl';
}

export interface DataGridPaginationProps {
  /** شماره صفحه، از 1 شروع می‌شود. */
  page: number;
  /** تعداد ردیف‌های قابل دریافت از Backend در هر صفحه. */
  pageSize: number;
  /** تعداد کل نتایج پس از اعمال فیلترها در Backend. */
  totalItems: number;
  /** درخواست تغییر صفحه؛ مصرف‌کننده باید داده را از Backend دریافت کند. */
  onPageChange: (page: number) => void;
  /** تعداد ردیف محاسبه‌شده از ارتفاع واقعی فضای جدول. */
  onPageSizeChange: (pageSize: number) => void;
  /** حداقل ارتفاع ردیف برای زمانی که هنوز ردیفی در جدول وجود ندارد. */
  minRowHeight?: number;
  previousLabel?: string;
  nextLabel?: string;
  pageLabel?: string;
  ofLabel?: string;
  showingLabel?: string;
}

export type DataGridProps = DataGridBaseProps & (
  | {
      mode?: 'scroll';
      pagination?: never;
    }
  | {
      mode: 'pagination';
      pagination: DataGridPaginationProps;
    }
);

export function DataGrid(props: DataGridProps) {
  const {
    children,
    hasActiveFilters,
    onClearFilters,
    clearFiltersLabel = 'Clear all filters',
    direction = 'ltr',
  } = props;

  const mode = props.mode ?? 'scroll';
  const pagination = mode === 'pagination' ? props.pagination : undefined;

  const contentRef = useRef<HTMLDivElement>(null);
  const onPageSizeChangeRef = useRef<
    DataGridPaginationProps['onPageSizeChange'] | undefined
  >(pagination?.onPageSizeChange);

  const [measuredPageSize, setMeasuredPageSize] = useState(0);

  onPageSizeChangeRef.current = pagination?.onPageSizeChange;

  useEffect(() => {
    if (mode !== 'pagination') {
      setMeasuredPageSize(0);
      return;
    }

    const content = contentRef.current;
    if (!content) return;

    const minRowHeight = Math.max(1, pagination?.minRowHeight ?? 44);
    let lastReportedPageSize = 0;

    const measure = () => {
      const table = content.querySelector('table');
      const tableHead = table?.tHead;
      const firstRow = table?.tBodies?.[0]?.rows?.[0];

      const headerHeight = tableHead
        ? tableHead.getBoundingClientRect().height
        : 0;

      const actualRowHeight = firstRow
        ? firstRow.getBoundingClientRect().height
        : 0;

      const rowHeight = actualRowHeight > 0
        ? actualRowHeight
        : minRowHeight;

      const availableHeight = Math.max(
        0,
        content.clientHeight - headerHeight - 2
      );

      const nextPageSize = Math.max(
        1,
        Math.floor(availableHeight / rowHeight)
      );

      setMeasuredPageSize((current) =>
        current === nextPageSize ? current : nextPageSize
      );

      if (nextPageSize !== lastReportedPageSize) {
        lastReportedPageSize = nextPageSize;
        onPageSizeChangeRef.current?.(nextPageSize);
      }
    };

    const resizeObserver = typeof ResizeObserver !== 'undefined'
      ? new ResizeObserver(measure)
      : null;

    const observeTable = () => {
      const table = content.querySelector('table');
      if (table) resizeObserver?.observe(table);
    };

    resizeObserver?.observe(content);
    observeTable();

    const mutationObserver = typeof MutationObserver !== 'undefined'
      ? new MutationObserver(() => {
          observeTable();
          measure();
        })
      : null;

    mutationObserver?.observe(content, {
      childList: true,
      subtree: true,
    });

    window.addEventListener('resize', measure);
    measure();

    return () => {
      resizeObserver?.disconnect();
      mutationObserver?.disconnect();
      window.removeEventListener('resize', measure);
    };
  }, [mode, pagination?.minRowHeight]);

  const page = pagination?.page ?? 1;
  const pageSize = pagination?.pageSize ?? measuredPageSize;
  const totalItems = Math.max(0, pagination?.totalItems ?? 0);

  const safePageSize = Math.max(1, pageSize || 1);
  const totalPages = Math.max(1, Math.ceil(totalItems / safePageSize));
  const safePage = Math.min(Math.max(1, page), totalPages);

  const firstItem = totalItems === 0
    ? 0
    : (safePage - 1) * safePageSize + 1;

  const lastItem = Math.min(safePage * safePageSize, totalItems);

  return (
    <section
      className={`data-grid${mode === 'pagination' ? ' data-grid--pagination' : ''}`}
      dir={direction}
      data-measured-page-size={measuredPageSize || undefined}
    >
      <div className="data-grid__header">
        <button
          type="button"
          className="data-grid__clear-filters"
          onClick={onClearFilters}
          disabled={!hasActiveFilters}
        >
          {clearFiltersLabel}
        </button>
      </div>

      <div
        ref={contentRef}
        className="data-grid__content"
      >
        {children}
      </div>

      {mode === 'pagination' && pagination && (
        <footer className="data-grid__footer">
          <div className="data-grid__range" aria-live="polite">
            {pagination.showingLabel ?? 'Showing'}{' '}
            <strong>{firstItem.toLocaleString()}</strong>
            {'–'}
            <strong>{lastItem.toLocaleString()}</strong>
            {' / '}
            <strong>{totalItems.toLocaleString()}</strong>
          </div>

          <div className="data-grid__navigation">
            <button
              type="button"
              className="data-grid__page-button"
              disabled={safePage <= 1}
              onClick={() => pagination.onPageChange(safePage - 1)}
            >
              {pagination.previousLabel ?? 'Previous'}
            </button>

            <span className="data-grid__page-indicator">
              {pagination.pageLabel ?? 'Page'}{' '}
              <strong>{safePage.toLocaleString()}</strong>
              {' '}
              {pagination.ofLabel ?? 'of'}
              {' '}
              <strong>{totalPages.toLocaleString()}</strong>
            </span>

            <button
              type="button"
              className="data-grid__page-button"
              disabled={safePage >= totalPages || totalItems === 0}
              onClick={() => pagination.onPageChange(safePage + 1)}
            >
              {pagination.nextLabel ?? 'Next'}
            </button>
          </div>
        </footer>
      )}
    </section>
  );
}
