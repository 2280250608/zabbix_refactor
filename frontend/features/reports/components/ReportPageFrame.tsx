import type { ReactNode } from 'react';
import { PageHeader } from '../../../shared/components/PageHeader';

interface Props {
  title: string;
  subtitle: string;
  onMenuClick: () => void;
  onRefresh: () => void;
  lastUpdated?: number;
  refreshing: boolean;
  loading: boolean;
  error: string;
  filters?: ReactNode;
  children: ReactNode;
  emptyMessage: string;
}

export function ReportPageFrame({
  title,
  subtitle,
  onMenuClick,
  onRefresh,
  lastUpdated,
  refreshing,
  loading,
  error,
  filters,
  children,
  emptyMessage,
}: Props) {
  return (
    <>
      <PageHeader
        title={title}
        subtitle={subtitle}
        showRefresh
        timestamp={lastUpdated}
        refreshing={refreshing}
        onRefresh={onRefresh}
        buttonLabel="بروزرسانی گزارش"
        onMenuClick={onMenuClick}
      />

      <section className="content-panel">
        {filters && <div className="report-filters">{filters}</div>}

        {error ? (
          <div className="state-panel state-panel--error" role="alert">
            <strong>دریافت گزارش ناموفق بود</strong>
            <p>{error}</p>
            <button className="button button--secondary" onClick={onRefresh}>
              تلاش مجدد
            </button>
          </div>
        ) : loading ? (
          <div className="state-panel">
            <span className="loading-spinner" />
            <strong>در حال تهیه گزارش</strong>
          </div>
        ) : children ? (
          children
        ) : (
          <div className="state-panel">
            <strong>{emptyMessage}</strong>
          </div>
        )}
      </section>
    </>
  );
}
