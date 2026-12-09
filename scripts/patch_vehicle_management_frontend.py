from pathlib import Path
from datetime import datetime
import shutil

ROOT = Path("/opt/zabbix-monitoring-2")
STAMP = datetime.now().strftime("%Y%m%d-%H%M%S")

def backup(path):
    target = path.with_name(path.name + ".bak-vehicle-ui-" + STAMP)
    shutil.copy2(path, target)
    print("BACKUP:", target)

def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup(path)
    path.write_text(content, encoding="utf-8")
    print("UPDATED:", path)

# ---------------------------------------------------------------------
# Vehicle management list
# ---------------------------------------------------------------------
vehicles_page = r'''import { useCallback, useEffect, useMemo, useState } from 'react';
import { apiClient } from '../../../app/runtime-adapter';
import { Icon } from '../../../shared/components/Icon';

interface ManagedVehicle {
  vehicle_id: string;
  host_id: string;
  name: string;
  enabled: boolean;
}

interface VehicleListResponse {
  vehicles: ManagedVehicle[];
  count: number;
  can_manage?: boolean;
}

function readError(error: unknown): string {
  return error instanceof Error ? error.message : 'عملیات ناموفق بود.';
}

export function VehiclesPage() {
  const [vehicles, setVehicles] = useState<ManagedVehicle[]>([]);
  const [canManage, setCanManage] = useState(false);
  const [search, setSearch] = useState('');
  const [vehicleId, setVehicleId] = useState('');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadVehicles = useCallback(async (initial = false) => {
    if (initial) setLoading(true);
    else setRefreshing(true);
    setError('');

    try {
      const result = await apiClient.get('/api/vehicles') as VehicleListResponse;
      if (!result || !Array.isArray(result.vehicles)) {
        throw new Error('ساختار پاسخ فهرست خودروها معتبر نیست.');
      }
      setVehicles(result.vehicles);
      setCanManage(result.can_manage === true);
    } catch (err) {
      setError(readError(err));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadVehicles(true);
  }, [loadVehicles]);

  const filteredVehicles = useMemo(() => {
    const query = search.trim().toLocaleLowerCase();
    if (!query) return vehicles;
    return vehicles.filter((vehicle) =>
      vehicle.vehicle_id.toLocaleLowerCase().includes(query) ||
      vehicle.name.toLocaleLowerCase().includes(query)
    );
  }, [vehicles, search]);

  const addVehicle = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const id = vehicleId.trim();

    if (!/^\d{3,4}$/.test(id)) {
      setError('شناسه خودرو باید یک عدد سه یا چهار رقمی باشد.');
      return;
    }

    setSaving(true);
    setError('');
    setNotice('');

    try {
      const result = await apiClient.post('/api/vehicles', { vehicle_id: id }) as {
        success?: boolean;
        mode?: string;
        error?: string;
        failed_stage?: string;
      };

      if (!result?.success) {
        throw new Error(result?.error || 'افزودن خودرو انجام نشد.');
      }

      setVehicleId('');
      setNotice(
        result.mode === 'existing_host'
          ? `خودرو ${id} به گروه ناوگان اضافه شد.`
          : `فرایند ایجاد و افزودن خودرو ${id} با موفقیت انجام شد.`
      );
      await loadVehicles(false);
    } catch (err) {
      setError(readError(err));
    } finally {
      setSaving(false);
    }
  };

  const removeVehicle = async (vehicle: ManagedVehicle) => {
    const confirmed = window.confirm(
      `عضویت خودرو ${vehicle.vehicle_id} از ناوگان حذف شود؟\nخودرو و تاریخچه آن در Zabbix حذف نخواهند شد.`
    );
    if (!confirmed) return;

    setSaving(true);
    setError('');
    setNotice('');

    try {
      await apiClient.delete(`/api/vehicles/${vehicle.vehicle_id}`);
      setNotice(`عضویت خودرو ${vehicle.vehicle_id} از ناوگان حذف شد.`);
      await loadVehicles(false);
    } catch (err) {
      setError(readError(err));
    } finally {
      setSaving(false);
    }
  };

  const activeCount = vehicles.filter((vehicle) => vehicle.enabled).length;
  const disabledCount = vehicles.length - activeCount;

  return (
    <section className="content-panel">
      <div className="section-heading">
        <div>
          <span className="section-kicker">VEHICLE MANAGEMENT</span>
          <h2>فهرست خودروها</h2>
          <p>اعضای واقعی گروه ناوگان در Zabbix؛ شامل خودروهای فعال و غیرفعال</p>
        </div>
        <button
          type="button"
          className="button button--secondary"
          onClick={() => void loadVehicles(false)}
          disabled={refreshing || saving}
        >
          <Icon name="refresh" />
          {refreshing ? 'در حال دریافت' : 'بروزرسانی'}
        </button>
      </div>

      <div className="vehicle-management-summary">
        <div><span>کل اعضا</span><strong>{vehicles.length.toLocaleString('fa-IR')}</strong></div>
        <div><span>فعال</span><strong>{activeCount.toLocaleString('fa-IR')}</strong></div>
        <div><span>غیرفعال</span><strong>{disabledCount.toLocaleString('fa-IR')}</strong></div>
      </div>

      {canManage ? (
        <form className="vehicle-management-add" onSubmit={addVehicle}>
          <div className="vehicle-management-add__field">
            <label htmlFor="new-vehicle-id">شناسه خودرو</label>
            <input
              id="new-vehicle-id"
              value={vehicleId}
              onChange={(event) => setVehicleId(event.target.value.replace(/\D/g, '').slice(0, 4))}
              inputMode="numeric"
              placeholder="مثلاً 1050"
              maxLength={4}
              disabled={saving}
            />
          </div>
          <button className="button button--primary" type="submit" disabled={saving || !vehicleId.trim()}>
            <Icon name="plus" />
            {saving ? 'در حال انجام...' : 'افزودن خودرو'}
          </button>
          <span className="vehicle-management-add__hint">
            Host موجود فقط به گروه ناوگان اضافه می‌شود؛ Host جدید پس از بررسی تنظیمات ایجاد خواهد شد.
          </span>
        </form>
      ) : (
        <div className="vehicle-management-readonly">
          دسترسی مدیریت برای نقش فعلی فعال نیست. فهرست به‌صورت فقط‌خواندنی نمایش داده می‌شود.
        </div>
      )}

      <div className="toolbar">
        <div className="search-box">
          <Icon name="search" />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="جست‌وجوی نام یا شناسه خودرو..."
            aria-label="جست‌وجوی خودرو"
          />
        </div>
      </div>

      {notice && <div className="vehicle-management-notice" role="status">{notice}</div>}
      {error && (
        <div className="state-panel state-panel--error" role="alert">
          <strong>عملیات ناموفق بود</strong>
          <p>{error}</p>
          <button className="button button--secondary" onClick={() => void loadVehicles(false)}>
            تلاش مجدد
          </button>
        </div>
      )}

      {loading ? (
        <div className="state-panel">
          <span className="loading-spinner" />
          <strong>در حال دریافت فهرست خودروها</strong>
        </div>
      ) : filteredVehicles.length ? (
        <div className="vehicle-table-wrap">
          <table className="vehicle-table">
            <thead>
              <tr>
                <th>شناسه</th>
                <th>نام Host در Zabbix</th>
                <th>شناسه Host</th>
                <th>وضعیت</th>
                {canManage && <th>عملیات</th>}
              </tr>
            </thead>
            <tbody>
              {filteredVehicles.map((vehicle) => (
                <tr key={vehicle.vehicle_id}>
                  <td className="vehicle-table__id" dir="ltr">{vehicle.vehicle_id}</td>
                  <td>{vehicle.name || `خودرو ${vehicle.vehicle_id}`}</td>
                  <td dir="ltr">{vehicle.host_id}</td>
                  <td>
                    <span className={`vehicle-enabled-badge ${vehicle.enabled ? 'is-enabled' : 'is-disabled'}`}>
                      <span />
                      {vehicle.enabled ? 'فعال' : 'غیرفعال'}
                    </span>
                  </td>
                  {canManage && (
                    <td>
                      <button
                        type="button"
                        className="vehicle-table__remove"
                        onClick={() => void removeVehicle(vehicle)}
                        disabled={saving}
                        aria-label={`حذف عضویت خودرو ${vehicle.vehicle_id}`}
                      >
                        حذف از ناوگان
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="state-panel">
          <span className="state-panel__symbol">⌕</span>
          <strong>{vehicles.length ? 'خودرویی پیدا نشد' : 'هنوز خودرویی در گروه ناوگان نیست'}</strong>
          <p>{vehicles.length ? 'عبارت جست‌وجو را تغییر دهید.' : 'فهرست از اعضای گروه vehicles در Zabbix خوانده می‌شود.'}</p>
        </div>
      )}

      <div className="list-footer">
        نمایش {filteredVehicles.length.toLocaleString('fa-IR')} از {vehicles.length.toLocaleString('fa-IR')} خودرو
      </div>
    </section>
  );
}
'''

write(ROOT / "frontend/features/vehicles/pages/VehiclesPage.tsx", vehicles_page)

# ---------------------------------------------------------------------
# Active vehicle report grid
# ---------------------------------------------------------------------
report_page = r'''import { useCallback, useEffect, useMemo, useState } from 'react';
import { apiClient } from '../../../app/runtime-adapter';
import { Icon } from '../../../shared/components/Icon';
import { useVehicleDetails } from '../../../shared/components/VehicleDetails';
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

export function VehicleReportPage() {
  const [rows, setRows] = useState<VehicleReportRow[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const { openVehicleDetails } = useVehicleDetails();

  const loadReport = useCallback(async (initial = false) => {
    if (initial) setLoading(true);
    else setRefreshing(true);
    setError('');

    try {
      const result = await apiClient.get('/api/vehicles/report') as VehicleReportResponse;
      if (!result || !Array.isArray(result.rows)) {
        throw new Error('ساختار پاسخ گزارش خودروها معتبر نیست.');
      }
      // فیلتر دفاعی سمت رابط؛ منبع اصلی فیلتر نیز سرویس backend است.
      setRows(result.rows.filter((row) => row.enabled === true));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'دریافت گزارش خودروها ناموفق بود.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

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
'''

write(ROOT / "frontend/features/vehicles/pages/VehicleReportPage.tsx", report_page)

# ---------------------------------------------------------------------
# App navigation and page routing
# ---------------------------------------------------------------------
app_path = ROOT / "frontend/app/App.tsx"
app = app_path.read_text(encoding="utf-8")

app = app.replace(
    'import { VehiclesPage } from \'../features/vehicles/pages/VehiclesPage\';',
    'import { VehiclesPage } from \'../features/vehicles/pages/VehiclesPage\';\nimport { VehicleReportPage } from \'../features/vehicles/pages/VehicleReportPage\';'
)

app = app.replace(
    'type PageId = "dashboard" | "vehicles" | "alerts" | "equipment-history" | "startup";',
    'type PageId = "dashboard" | "vehicles" | "vehicle-report" | "alerts" | "equipment-history" | "startup";'
)

app = app.replace(
    "{ id: 'vehicles', title: 'فهرست خودروها', subtitle: 'مشاهده و بررسی وضعیت خودروهای ثبت‌شده' },",
    "{ id: 'vehicles', title: 'فهرست خودروها', subtitle: 'مدیریت عضویت خودروها در گروه ناوگان Zabbix' },\n  { id: 'vehicle-report', title: 'گزارش خودروها', subtitle: 'گزارش سلامت خودروهای فعال ناوگان' },"
)

old_nav = '''          <button
            className={`nav-link ${page === 'vehicles' ? 'nav-link--active' : ''}`}
            onClick={() => navigate('vehicles')}
          >
            <Icon name="vehicles" /><span>فهرست خودروها</span>
          </button>

          <div className="nav-section-label">گزارش‌ها</div>'''

new_nav = '''          <button
            className={`nav-link ${page === 'vehicles' ? 'nav-link--active' : ''}`}
            onClick={() => navigate('vehicles')}
          >
            <Icon name="vehicles" /><span>فهرست خودروها</span>
          </button>
          <button
            className={`nav-link ${page === 'vehicle-report' ? 'nav-link--active' : ''}`}
            onClick={() => navigate('vehicle-report')}
          >
            <Icon name="history" /><span>گزارش خودروها</span>
          </button>

          <div className="nav-section-label">گزارش‌ها</div>'''

if old_nav not in app:
    raise SystemExit("ERROR: vehicle navigation anchor not found")
app = app.replace(old_nav, new_nav)

old_refresh = '''            <button
              className="button button--primary"
              onClick={() => void loadFleet(false)}
              disabled={refreshing}
            >
              <Icon name="refresh" />
              بروزرسانی
            </button>'''

new_refresh = '''            {page === 'dashboard' && (
              <button
                className="button button--primary"
                onClick={() => void loadFleet(false)}
                disabled={refreshing}
              >
                <Icon name="refresh" />
                بروزرسانی
              </button>
            )}'''

if old_refresh not in app:
    raise SystemExit("ERROR: topbar refresh anchor not found")
app = app.replace(old_refresh, new_refresh)

old_content = '''          ) : page === 'vehicles' ? (
            <VehiclesPage
              fleet={fleet}
              loading={loading}
              error={error}
              onRefresh={() => void loadFleet(false)}
              refreshing={refreshing}
            />
          ) : (
            <ComingSoonPage page={page} />
          )}'''

new_content = '''          ) : page === 'vehicles' ? (
            <VehiclesPage />
          ) : page === 'vehicle-report' ? (
            <VehicleReportPage />
          ) : (
            <ComingSoonPage page={page} />
          )}'''

if old_content not in app:
    raise SystemExit("ERROR: page rendering anchor not found")
app = app.replace(old_content, new_content)

backup(app_path)
app_path.write_text(app, encoding="utf-8")
print("UPDATED:", app_path)

# ---------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------
css_path = ROOT / "frontend/app/fleet.css"
css = css_path.read_text(encoding="utf-8")

css_marker = "/* Vehicle management and report grids */"
if css_marker not in css:
    backup(css_path)
    css += r'''

/* Vehicle management and report grids */
.vehicle-management-summary {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin: 4px 0 16px;
}

.vehicle-management-summary > div {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 13px 15px;
  border: 1px solid var(--border-soft);
  border-radius: 10px;
  background: rgba(15, 29, 47, .72);
}

.vehicle-management-summary span {
  color: var(--muted);
  font-size: 11px;
}

.vehicle-management-summary strong {
  color: var(--text);
  font-size: 19px;
  font-variant-numeric: tabular-nums;
}

.vehicle-management-add {
  display: flex;
  align-items: end;
  flex-wrap: wrap;
  gap: 10px;
  margin: 0 0 15px;
  padding: 14px;
  border: 1px solid var(--border-soft);
  border-radius: 11px;
  background: rgba(9, 17, 29, .45);
}

.vehicle-management-add__field {
  display: grid;
  gap: 6px;
  min-width: 150px;
}

.vehicle-management-add__field label {
  color: #a9bad0;
  font-size: 10px;
}

.vehicle-management-add__field input {
  width: 170px;
  min-height: 40px;
  padding: 0 11px;
  border: 1px solid #293e58;
  border-radius: 9px;
  outline: 0;
  background: #101d2f;
  color: var(--text);
  font-size: 12px;
}

.vehicle-management-add__field input:focus {
  border-color: #3989d5;
}

.vehicle-management-add__hint {
  flex: 1 1 100%;
  color: #8195ad;
  font-size: 10px;
  line-height: 1.8;
}

.vehicle-management-readonly {
  margin-bottom: 15px;
  padding: 12px 14px;
  border: 1px solid var(--border-soft);
  border-radius: 9px;
  background: rgba(15, 29, 47, .6);
  color: #a9bad0;
  font-size: 11px;
}

.vehicle-management-notice {
  margin: 0 0 12px;
  padding: 11px 13px;
  border: 1px solid rgba(41, 197, 138, .24);
  border-radius: 9px;
  background: rgba(41, 197, 138, .07);
  color: #83d9b7;
  font-size: 11px;
}

.vehicle-table-wrap {
  width: 100%;
  overflow-x: auto;
  border: 1px solid var(--border-soft);
  border-radius: 11px;
}

.vehicle-table {
  width: 100%;
  min-width: 620px;
  border-collapse: collapse;
  text-align: right;
}

.vehicle-report-table {
  min-width: 850px;
}

.vehicle-table th {
  padding: 13px 14px;
  border-bottom: 1px solid var(--border);
  background: rgba(17, 31, 49, .96);
  color: #a9bad0;
  font-size: 10px;
  font-weight: 600;
  white-space: nowrap;
}

.vehicle-table td {
  padding: 13px 14px;
  border-bottom: 1px solid rgba(43, 62, 86, .55);
  color: #d3deeb;
  font-size: 11px;
  white-space: nowrap;
}

.vehicle-table tbody tr:last-child td {
  border-bottom: 0;
}

.vehicle-table tbody tr:hover {
  background: rgba(55, 91, 130, .12);
}

.vehicle-table__id {
  color: #8fc4f5 !important;
  font-variant-numeric: tabular-nums;
  font-weight: 700;
}

.vehicle-enabled-badge {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 9px;
  border: 1px solid transparent;
  border-radius: 20px;
  font-size: 10px;
}

.vehicle-enabled-badge > span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

.vehicle-enabled-badge.is-enabled {
  border-color: rgba(41, 197, 138, .2);
  background: rgba(41, 197, 138, .08);
  color: #71d5ad;
}

.vehicle-enabled-badge.is-disabled {
  border-color: rgba(234, 183, 91, .22);
  background: rgba(234, 183, 91, .08);
  color: #eab75b;
}

.vehicle-table__remove,
.vehicle-table__details {
  min-height: 30px;
  padding: 5px 10px;
  border: 1px solid var(--border);
  border-radius: 7px;
  background: rgba(18, 33, 52, .8);
  color: #a9c8e8;
  font-size: 10px;
}

.vehicle-table__remove {
  border-color: rgba(240, 107, 118, .24);
  color: #ef9299;
}

.vehicle-table__remove:hover:not(:disabled) {
  background: rgba(240, 107, 118, .1);
}

.vehicle-table__details:hover {
  border-color: #3989d5;
  color: #d7eaff;
}

.vehicle-table button:disabled {
  cursor: wait;
  opacity: .5;
}

@media (max-width: 700px) {
  .vehicle-management-summary {
    gap: 7px;
  }

  .vehicle-management-summary > div {
    align-items: flex-start;
    flex-direction: column;
    padding: 10px;
  }

  .vehicle-management-summary strong {
    font-size: 16px;
  }

  .vehicle-management-add__field,
  .vehicle-management-add__field input {
    width: 100%;
  }

  .vehicle-management-add > .button {
    width: 100%;
  }
}
'''
    css_path.write_text(css, encoding="utf-8")
    print("UPDATED:", css_path)
else:
    print("SKIP: management CSS already present")

print("PASS: Vehicle management frontend patch applied.")
