import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ApiClient } from '../../../shared/types/api-client';
import { Icon } from '../../../shared/components/Icon';
import { LastUpdated } from '../../../shared/components/LastUpdated';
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
};

export function VehicleReportPage({ client }: { client: ApiClient }) {
  const [rows, setRows] = useState<VehicleReportRow[]>([]);
  const [search, setSearch] = useState('');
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
      // فیلتر دفاعی سمت رابط؛ منبع اصلی فیلتر نیز سرویس backend است.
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

  const filteredRows = useMemo(() => {
    const query = search.trim().toLocaleLowerCase();
    if (!query) return rows;
    return rows.filter((row) =>
      row.vehicle_id.toLocaleLowerCase().includes(query) ||
      row.name.toLocaleLowerCase().includes(query)
    );
  }, [rows, search]);

  return (
    <section className="content-panel">
      <div className="section-heading">
        <div>
          <span className="section-kicker">VEHICLE STATUS REPORT</span>
          <h2>گزارش خودروها</h2>
          <p>گزارش سلامت خودروهای فعال عضو گروه ناوگان</p>
        </div>
        <div className="refresh-actions">
          <LastUpdated timestamp={lastUpdated} />
          <button
            type="button"
            className="button button--secondary"
            onClick={() => void loadReport(false)}
            disabled={refreshing}
          >
            <Icon name="refresh" />
            {refreshing ? 'در حال دریافت' : 'بروزرسانی گزارش'}
          </button>
        </div>
      </div>

      <div className="toolbar">
        <div className="search-box">
          <Icon name="search" />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="جست‌وجوی نام یا شناسه خودرو..."
            aria-label="جست‌وجوی گزارش خودرو"
          />
        </div>
      </div>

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
        <div className="vehicle-table-wrap">
          <table className="vehicle-table vehicle-report-table">
            <thead>
              <tr>
                <th>شناسه خودرو</th>
                <th>نام خودرو</th>
                <th>وضعیت سلامت</th>
                <th>موارد مشکل</th>
                <th>بدون داده</th>
                <th>قطع ارتباط</th>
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
      ) : (
        <div className="state-panel">
          <span className="state-panel__symbol">⌕</span>
          <strong>{rows.length ? 'خودرویی پیدا نشد' : 'خودروی فعالی برای گزارش وجود ندارد'}</strong>
          <p>{rows.length ? 'عبارت جست‌وجو را تغییر دهید.' : 'فقط Hostهای فعال گروه ناوگان در این گزارش نمایش داده می‌شوند.'}</p>
        </div>
      )}

      <div className="list-footer">
        تعداد خودروهای فعال در گزارش: {filteredRows.length.toLocaleString('fa-IR')}
      </div>
    </section>
  );
}
