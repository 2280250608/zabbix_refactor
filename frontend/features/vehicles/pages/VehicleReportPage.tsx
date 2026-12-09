import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ApiClient } from '../../../shared/types/api-client';
import { PageHeader } from '../../../shared/components/PageHeader';
import { ColumnFilter, DataGrid } from '../../../shared/components/DataGrid';
import { useVehicleDetails } from '../../fleet/components/VehicleDetails';
import type { Status } from '../../../shared/types/fleet';

interface VehicleReportRow {
  vehicle_id: string;
  host_id: string;
  name: string;
  enabled: boolean;
  status: Status;
  problems_count: number;
  unknowns_count: number;
  disconnected_count: number;
}

interface VehicleReportResponse {
  rows: VehicleReportRow[];
  count: number;
}

const STATUS_LABELS: Record<Status, string> = {
  healthy: 'سالم',
  problem: 'دارای مشکل',
  unknown: 'بدون داده',
  disconnected: 'قطع ارتباط',
  unstable: 'پینگ ناپایدار',
};

type FilterKey =
  | 'vehicle_id'
  | 'name'
  | 'status'
  | 'problems_count'
  | 'unknowns_count'
  | 'disconnected_count';

const EMPTY_FILTERS: Record<FilterKey, string[]> = {
  vehicle_id: [],
  name: [],
  status: [],
  problems_count: [],
  unknowns_count: [],
  disconnected_count: [],
};

const FILTER_LABELS: Record<FilterKey, string> = {
  vehicle_id: 'شناسه خودرو',
  name: 'نام خودرو',
  status: 'وضعیت سلامت',
  problems_count: 'موارد مشکل',
  unknowns_count: 'بدون داده',
  disconnected_count: 'قطع ارتباط',
};

export function VehicleReportPage({ client, onMenuClick }: { client: ApiClient; onMenuClick: () => void }) {
  const [rows, setRows] = useState<VehicleReportRow[]>([]);
  const [columnFilters, setColumnFilters] = useState<Record<FilterKey, string[]>>({ ...EMPTY_FILTERS });
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [lastUpdated, setLastUpdated] = useState<number | undefined>();
  const [error, setError] = useState('');
  const { openVehicleDetails } = useVehicleDetails();

  const loadReport = useCallback(async (initial = false) => {
    if (initial) setLoading(true);
    else setRefreshing(true);
    setError('');

    try {
      const result = await client.get('/api/vehicles/report') as VehicleReportResponse;
      if (!result || !Array.isArray(result.rows)) {
        throw new Error('ساختار پاسخ گزارش خودروها معتبر نیست.');
      }

      setRows(result.rows.filter((row) => row.enabled === true));
      setLastUpdated(Math.floor(Date.now() / 1000));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'دریافت گزارش خودروها ناموفق بود.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [client]);

  useEffect(() => {
    void loadReport(true);
  }, [loadReport]);

  const filterOptions = useMemo(() => {
    const uniqueSorted = (values: string[]) =>
      [...new Set(values)].sort((a, b) => a.localeCompare(b, 'fa', { numeric: true }));

    return {
      vehicle_id: uniqueSorted(rows.map((row) => row.vehicle_id)),
      name: uniqueSorted(rows.map((row) => row.name || `خودرو ${row.vehicle_id}`)),
      status: uniqueSorted(rows.map((row) => STATUS_LABELS[row.status] || STATUS_LABELS.unknown)),
      problems_count: uniqueSorted(rows.map((row) => row.problems_count.toLocaleString('fa-IR'))),
      unknowns_count: uniqueSorted(rows.map((row) => row.unknowns_count.toLocaleString('fa-IR'))),
      disconnected_count: uniqueSorted(rows.map((row) => row.disconnected_count.toLocaleString('fa-IR'))),
    };
  }, [rows]);

  const filteredRows = useMemo(() => {
    return rows.filter((row) => {
      const values: Record<FilterKey, string> = {
        vehicle_id: row.vehicle_id,
        name: row.name || `خودرو ${row.vehicle_id}`,
        status: STATUS_LABELS[row.status] || STATUS_LABELS.unknown,
        problems_count: row.problems_count.toLocaleString('fa-IR'),
        unknowns_count: row.unknowns_count.toLocaleString('fa-IR'),
        disconnected_count: row.disconnected_count.toLocaleString('fa-IR'),
      };

      const matchesColumns = (Object.keys(columnFilters) as FilterKey[]).every((key) =>
        columnFilters[key].length === 0 || columnFilters[key].includes(values[key])
      );

      return matchesColumns;
    });
  }, [rows, columnFilters]);

  const hasActiveFilters = Object.values(columnFilters).some((values) => values.length > 0);

  const updateFilter = (key: FilterKey, values: string[]) => {
    setColumnFilters((current) => ({ ...current, [key]: values }));
  };

  const renderFilter = (key: FilterKey) => (
    <ColumnFilter
      label={FILTER_LABELS[key]}
      ariaLabel={`فیلتر ${FILTER_LABELS[key]}`}
      selectAllLabel="انتخاب همه"
      clearFilterLabel="پاک کردن فیلتر"
      emptyLabel="مقداری وجود ندارد"
      closeLabel="بستن"
      direction="rtl"
      options={filterOptions[key]}
      selected={columnFilters[key]}
      onChange={(values) => updateFilter(key, values)}
    />
  );

  return (
    <>
      <PageHeader
        title="گزارش خودروها"
        subtitle="گزارش سلامت خودروهای فعال عضو گروه ناوگان"
        showRefresh
        timestamp={lastUpdated}
        refreshing={refreshing}
        onRefresh={() => void loadReport(false)}
        buttonLabel="بروزرسانی گزارش"
        onMenuClick={onMenuClick}
      />

      <section className="content-panel">
        {error && (
          <div className="state-panel state-panel--error" role="alert">
            <strong>دریافت گزارش ناموفق بود</strong>
            <p>{error}</p>
            <button className="button button--secondary" onClick={() => void loadReport(false)}>
              تلاش مجدد
            </button>
          </div>
        )}

        {loading ? (
          <div className="state-panel">
            <span className="loading-spinner" />
            <strong>در حال تهیه گزارش خودروها</strong>
          </div>
        ) : filteredRows.length ? (
          <DataGrid
            direction="rtl"
            clearFiltersLabel="پاک کردن همه فیلترها"
            hasActiveFilters={hasActiveFilters}
            onClearFilters={() => setColumnFilters({ ...EMPTY_FILTERS })}
          >
            <div className="vehicle-table-wrap">
              <table className="vehicle-table vehicle-report-table">
                <thead>
                  <tr>
                    <th>
                      <span className="vehicle-table__filter-heading">
                        شناسه خودرو
                        {renderFilter('vehicle_id')}
                      </span>
                    </th>
                    <th>
                      <span className="vehicle-table__filter-heading">
                        نام خودرو
                        {renderFilter('name')}
                      </span>
                    </th>
                    <th>
                      <span className="vehicle-table__filter-heading">
                        وضعیت سلامت
                        {renderFilter('status')}
                      </span>
                    </th>
                    <th>
                      <span className="vehicle-table__filter-heading">
                        موارد مشکل
                        {renderFilter('problems_count')}
                      </span>
                    </th>
                    <th>
                      <span className="vehicle-table__filter-heading">
                        بدون داده
                        {renderFilter('unknowns_count')}
                      </span>
                    </th>
                    <th>
                      <span className="vehicle-table__filter-heading">
                        قطع ارتباط
                        {renderFilter('disconnected_count')}
                      </span>
                    </th>
                    <th>جزئیات</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredRows.map((row) => (
                    <tr key={row.vehicle_id}>
                      <td className="vehicle-table__id" dir="ltr">{row.vehicle_id}</td>
                      <td>{row.name || `خودرو ${row.vehicle_id}`}</td>
                      <td>
                        <span className={`status-pill ${row.status}`}>
                          <span className="status-dot" />
                          {STATUS_LABELS[row.status] || STATUS_LABELS.unknown}
                        </span>
                      </td>
                      <td>{row.problems_count.toLocaleString('fa-IR')}</td>
                      <td>{row.unknowns_count.toLocaleString('fa-IR')}</td>
                      <td>{row.disconnected_count.toLocaleString('fa-IR')}</td>
                      <td>
                        <button
                          type="button"
                          className="vehicle-table__details"
                          onClick={() => openVehicleDetails({
                            vehicle_id: row.vehicle_id,
                            name: row.name,
                            health: { status: row.status },
                          })}
                        >
                          مشاهده تجهیزات
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </DataGrid>
        ) : (
          <div className="state-panel">
            <span className="state-panel__symbol">⌕</span>
            <strong>
              {rows.length ? 'خودرویی با فیلترهای فعلی پیدا نشد' : 'خودروی فعالی برای گزارش وجود ندارد'}
            </strong>
            <p>
              {rows.length
                ? 'فیلترهای ستونی یا عبارت جست‌وجو را تغییر دهید.'
                : 'فقط Hostهای فعال گروه ناوگان در این گزارش نمایش داده می‌شوند.'}
            </p>
          </div>
        )}

        <div className="list-footer">
          نمایش {filteredRows.length.toLocaleString('fa-IR')} از {rows.length.toLocaleString('fa-IR')} خودرو
        </div>
      </section>
    </>
  );
}
