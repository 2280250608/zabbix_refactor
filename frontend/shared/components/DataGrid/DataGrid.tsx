import './DataGrid.css';
import { Children, cloneElement, isValidElement, useEffect, useId, useRef, useState } from 'react';
import type { FormEvent, ReactElement, ReactNode } from 'react';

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
  goToPageLabel?: string;
  pageLabel?: string;
  ofLabel?: string;
  showingLabel?: string;
}


function getVisiblePages(
  currentPage: number,
  totalPages: number
): Array<number | 'ellipsis'> {
  if (totalPages <= 7) {
    return Array.from({ length: totalPages }, (_, index) => index + 1);
  }

  const pages: Array<number | 'ellipsis'> = [1];
  const start = Math.max(2, currentPage - 2);
  const end = Math.min(totalPages - 1, currentPage + 2);

  if (start > 2) pages.push('ellipsis');

  for (let page = start; page <= end; page += 1) {
    pages.push(page);
  }

  if (end < totalPages - 1) pages.push('ellipsis');

  pages.push(totalPages);
  return pages;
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


function withRowNumbers(children: ReactNode, startIndex: number): ReactNode {
  let rowIndex = startIndex;

  return Children.map(children, (child) => {
    if (!isValidElement(child) || child.type !== 'table') return child;

    const table = child as ReactElement<{ children?: ReactNode }>;
    const sections = Children.map(table.props.children, (section) => {
      if (!isValidElement(section)) return section;

      const sectionElement = section as ReactElement<{ children?: ReactNode }>;

      if (sectionElement.type === 'thead') {
        let headerAdded = false;
        const rows = Children.map(sectionElement.props.children, (row) => {
          if (!isValidElement(row) || row.type !== 'tr' || headerAdded) return row;
          headerAdded = true;
          const rowElement = row as ReactElement<{ children?: ReactNode }>;
          return cloneElement(rowElement, {
            children: [
              <th key="data-grid-row-number" className="data-grid__row-number" scope="col">ردیف</th>,
              ...Children.toArray(rowElement.props.children),
            ],
          });
        });
        return cloneElement(sectionElement, { children: rows });
      }

      if (sectionElement.type === 'tbody') {
        const rows = Children.map(sectionElement.props.children, (row) => {
          if (!isValidElement(row) || row.type !== 'tr') return row;
          const rowElement = row as ReactElement<{ children?: ReactNode }>;
          rowIndex += 1;
          return cloneElement(rowElement, {
            children: [
              <td key="data-grid-row-number" className="data-grid__row-number" dir="ltr">{rowIndex.toLocaleString('fa-IR')}</td>,
              ...Children.toArray(rowElement.props.children),
            ],
          });
        });
        return cloneElement(sectionElement, { children: rows });
      }

      return section;
    });

    return cloneElement(table, { children: sections });
  });
}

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
  const [pageInput, setPageInput] = useState('1');
  const pageInputId = useId();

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
  const visiblePages = getVisiblePages(safePage, totalPages);

  useEffect(() => {
    setPageInput(String(safePage));
  }, [safePage]);

  const handlePageInputSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const requestedPage = Number(pageInput);
    if (!Number.isFinite(requestedPage)) return;

    pagination?.onPageChange(
      Math.min(totalPages, Math.max(1, Math.trunc(requestedPage)))
    );
  };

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
        {withRowNumbers(
          children,
          mode === 'pagination' ? (safePage - 1) * safePageSize : 0
        )}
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
              disabled={safePage <= 1 || totalItems === 0}
              onClick={() => pagination.onPageChange(safePage - 1)}
            >
              {pagination.previousLabel ?? 'قبلی'}
            </button>

            <nav className="data-grid__page-list" aria-label="صفحه‌بندی">
              {visiblePages.map((item, index) =>
                item === 'ellipsis' ? (
                  <span
                    key={`ellipsis-${index}`}
                    className="data-grid__page-ellipsis"
                    aria-hidden="true"
                  >
                    …
                  </span>
                ) : (
                  <button
                    key={item}
                    type="button"
                    className={`data-grid__page-button data-grid__page-number${item === safePage ? ' is-active' : ''}`}
                    aria-label={`${pagination.pageLabel ?? 'صفحه'} ${item.toLocaleString('fa-IR')}`}
                    aria-current={item === safePage ? 'page' : undefined}
                    disabled={item === safePage}
                    onClick={() => pagination.onPageChange(item)}
                  >
                    {item.toLocaleString('fa-IR')}
                  </button>
                )
              )}
            </nav>

            <button
              type="button"
              className="data-grid__page-button"
              disabled={safePage >= totalPages || totalItems === 0}
              onClick={() => pagination.onPageChange(safePage + 1)}
            >
              {pagination.nextLabel ?? 'بعدی'}
            </button>


            <form
              className="data-grid__jump-form"
              onSubmit={handlePageInputSubmit}
            >
              <label htmlFor={pageInputId}>
                {pagination.goToPageLabel ?? 'رفتن به صفحه'}
              </label>
              <input
                id={pageInputId}
                type="number"
                min={1}
                max={totalPages}
                step={1}
                inputMode="numeric"
                dir="ltr"
                value={pageInput}
                onChange={(event) => setPageInput(event.target.value)}
                aria-label={pagination.goToPageLabel ?? 'شماره صفحه'}
              />
              <button
                type="submit"
                className="data-grid__page-button"
                disabled={totalItems === 0 || !pageInput.trim()}
              >
                برو
              </button>
            </form>
          </div>
        </footer>
      )}
    </section>
  );
}
