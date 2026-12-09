export function Pagination({ page, totalPages, onPageChange }: {
  page: number;
  totalPages: number;
  onPageChange: (page: number) => void;
}) {

  const start = Math.max(1, Math.min(page - 2, totalPages - 4));
  const pages = Array.from({ length: Math.min(5, totalPages) }, (_, i) => start + i);

  return (
    <nav className="attention-pagination" aria-label="صفحه‌بندی خودروهای نیازمند بررسی" dir="rtl">
      <button type="button" onClick={() => onPageChange(page - 1)} disabled={page === 1}>قبلی</button>
      {pages.map(number => (
        <button
          type="button"
          key={number}
          className={number === page ? 'is-active' : ''}
          aria-current={number === page ? 'page' : undefined}
          onClick={() => onPageChange(number)}
        >
          {number.toLocaleString('fa-IR')}
        </button>
      ))}
      <button type="button" onClick={() => onPageChange(page + 1)} disabled={page === totalPages}>بعدی</button>
      <span>صفحه {page.toLocaleString('fa-IR')} از {totalPages.toLocaleString('fa-IR')}</span>
    </nav>
  );
}