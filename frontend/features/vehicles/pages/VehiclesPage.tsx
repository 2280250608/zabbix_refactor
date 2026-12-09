import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ApiClient } from '../../../shared/types/api-client';
import { Icon } from '../../../shared/components/Icon';
import { PageHeader } from '../../../shared/components/PageHeader';
import { ConfirmDialog } from '../../../shared/components/ConfirmDialog';
import { ColumnFilter, DataGrid } from '../../../shared/components/DataGrid';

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


type FilterKey = 'vehicle_id' | 'name' | 'host_id' | 'enabled';


export function VehiclesPage({ client, onMenuClick }: { client: ApiClient; onMenuClick: () => void }) {
  const [vehicles, setVehicles] = useState<ManagedVehicle[]>([]);
  const [canManage, setCanManage] = useState(false);
  const [columnFilters, setColumnFilters] = useState<Record<FilterKey, string[]>>({
    vehicle_id: [],
    name: [],
    host_id: [],
    enabled: [],
  });

  const [vehicleId, setVehicleId] = useState('');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [lastUpdated, setLastUpdated] = useState<number | undefined>();
  const [saving, setSaving] = useState(false);
  const [vehicleToRemove, setVehicleToRemove] = useState<ManagedVehicle | null>(null);
  const [dialogAnchorPoint, setDialogAnchorPoint] = useState<{
    x: number;
    y: number;
  } | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadVehicles = useCallback(async (initial = false) => {
    if (initial) setLoading(true);
    else setRefreshing(true);
    setError('');

    try {
      const result = await client.get('/api/vehicles') as VehicleListResponse;
      if (!result || !Array.isArray(result.vehicles)) {
        throw new Error('ساختار پاسخ فهرست خودروها معتبر نیست.');
      }
      setVehicles(result.vehicles);
      setCanManage(result.can_manage === true);
      setLastUpdated(Math.floor(Date.now() / 1000));
    } catch (err) {
      setCanManage(false);
      setVehicleToRemove(null);
      setError(readError(err));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [client]);

  useEffect(() => {
    void loadVehicles(true);
  }, [loadVehicles]);

  const filterOptions = useMemo(() => ({
    vehicle_id: [...new Set(vehicles.map((v) => v.vehicle_id))].sort(),
    name: [...new Set(vehicles.map((v) => v.name || `خودرو ${v.vehicle_id}`))].sort((a, b) => a.localeCompare(b, 'fa')),
    host_id: [...new Set(vehicles.map((v) => v.host_id))].sort(),
    enabled: [...new Set(vehicles.map((v) => v.enabled ? 'فعال' : 'غیرفعال'))].sort(),
  }), [vehicles]);

  const filteredVehicles = useMemo(() => {
    return vehicles.filter((vehicle) => {
      const values = {
        vehicle_id: vehicle.vehicle_id,
        name: vehicle.name || `خودرو ${vehicle.vehicle_id}`,
        host_id: vehicle.host_id,
        enabled: vehicle.enabled ? 'فعال' : 'غیرفعال',
      };

      const matchesColumns = (Object.keys(columnFilters) as FilterKey[]).every((key) =>
        columnFilters[key].length === 0 || columnFilters[key].includes(values[key])
      );

      return matchesColumns;
    });
  }, [vehicles, columnFilters]);

  const addVehicle = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canManage) return;
    const id = vehicleId.trim();

    if (!/^\d{3,4}$/.test(id)) {
      setError('شناسه خودرو باید یک عدد سه یا چهار رقمی باشد.');
      return;
    }

    setSaving(true);
    setError('');
    setNotice('');

    try {
      const result = await client.post('/api/vehicles', { vehicle_id: id }) as {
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

  const confirmRemoveVehicle = async () => {
    const vehicle = vehicleToRemove;
    if (!canManage || !vehicle || saving) return;

    setSaving(true);
    setError('');
    setNotice('');

    try {
      await client.delete(`/api/vehicles/${vehicle.vehicle_id}`);
      setNotice(`عضویت خودرو ${vehicle.vehicle_id} از ناوگان حذف شد.`);
      setVehicleToRemove(null);
      await loadVehicles(false);
    } catch (err) {
      setError(readError(err));
      setVehicleToRemove(null);
    } finally {
      setSaving(false);
    }
  };

  const activeCount = vehicles.filter((vehicle) => vehicle.enabled).length;
  const disabledCount = vehicles.length - activeCount;

  return (
    <>
      <PageHeader
        title="فهرست خودروها"
        subtitle="مدیریت عضویت خودروها در گروه ناوگان Zabbix"
        showRefresh
        timestamp={lastUpdated}
        refreshing={refreshing}
        disabled={saving}
        onRefresh={() => void loadVehicles(false)}
        buttonLabel="بروزرسانی"
        onMenuClick={onMenuClick}
      />
      <section className="content-panel">
      <div className="vehicle-management-summary">
        <div className="vehicle-management-stat vehicle-management-stat--total">
          <span className="vehicle-management-stat__icon" aria-hidden="true">▦</span>
          <div><span>کل اعضا</span><strong>{vehicles.length.toLocaleString('fa-IR')}</strong></div>
        </div>
        <div className="vehicle-management-stat vehicle-management-stat--active">
          <span className="vehicle-management-stat__icon" aria-hidden="true">✓</span>
          <div><span>فعال</span><strong>{activeCount.toLocaleString('fa-IR')}</strong></div>
        </div>
        <div className="vehicle-management-stat vehicle-management-stat--disabled">
          <span className="vehicle-management-stat__icon" aria-hidden="true">Ⅱ</span>
          <div><span>غیرفعال</span><strong>{disabledCount.toLocaleString('fa-IR')}</strong></div>
        </div>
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
          <span className="vehicle-management-readonly__icon" aria-hidden="true">♙</span>
          <span>دسترسی مدیریت برای نقش فعلی فعال نیست. فهرست به‌صورت فقط‌خواندنی نمایش داده می‌شود.</span>
        </div>
      )}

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
        <DataGrid
          direction="rtl"
          clearFiltersLabel="پاک کردن همه فیلترها"
          hasActiveFilters={
            Object.values(columnFilters).some((values) => values.length > 0)
          }
          onClearFilters={() => {
            setColumnFilters({
              vehicle_id: [],
              name: [],
              host_id: [],
              enabled: [],
            });
          }}
        >
          <table className="vehicle-table">
            <thead>
              <tr>
                <th>
                  <span className="vehicle-table__filter-heading">
                    شناسه
                    <ColumnFilter label="شناسه" ariaLabel="فیلتر شناسه" selectAllLabel="انتخاب همه" clearFilterLabel="پاک کردن فیلتر" emptyLabel="مقداری وجود ندارد" closeLabel="بستن" direction="rtl"  options={filterOptions.vehicle_id} selected={columnFilters.vehicle_id} onChange={(values) => setColumnFilters((current) => ({ ...current, vehicle_id: values }))} />
                  </span>
                </th>
                <th>
                  <span className="vehicle-table__filter-heading">
                    نام Host در Zabbix
                    <ColumnFilter label="نام Host" ariaLabel="فیلتر نام Host" selectAllLabel="انتخاب همه" clearFilterLabel="پاک کردن فیلتر" emptyLabel="مقداری وجود ندارد" closeLabel="بستن" direction="rtl"  options={filterOptions.name} selected={columnFilters.name} onChange={(values) => setColumnFilters((current) => ({ ...current, name: values }))} />
                  </span>
                </th>
                <th>
                  <span className="vehicle-table__filter-heading">
                    شناسه Host
                    <ColumnFilter label="شناسه Host" ariaLabel="فیلتر شناسه Host" selectAllLabel="انتخاب همه" clearFilterLabel="پاک کردن فیلتر" emptyLabel="مقداری وجود ندارد" closeLabel="بستن" direction="rtl"  options={filterOptions.host_id} selected={columnFilters.host_id} onChange={(values) => setColumnFilters((current) => ({ ...current, host_id: values }))} />
                  </span>
                </th>
                <th>
                  <span className="vehicle-table__filter-heading">
                    وضعیت
                    <ColumnFilter label="وضعیت" ariaLabel="فیلتر وضعیت" selectAllLabel="انتخاب همه" clearFilterLabel="پاک کردن فیلتر" emptyLabel="مقداری وجود ندارد" closeLabel="بستن" direction="rtl"  options={filterOptions.enabled} selected={columnFilters.enabled} onChange={(values) => setColumnFilters((current) => ({ ...current, enabled: values }))} />
                  </span>
                </th>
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
                        onClick={(event) => {
                          setDialogAnchorPoint(
                            event.detail === 0
                              ? null
                              : { x: event.clientX, y: event.clientY }
                          );
                          setVehicleToRemove(vehicle);
                        }}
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
        </DataGrid>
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

      <ConfirmDialog
        open={vehicleToRemove !== null}
        placement="click"
        anchorPoint={dialogAnchorPoint ?? undefined}
        title={`حذف عضویت خودرو ${vehicleToRemove?.vehicle_id ?? ''}`}
        description="آیا می‌خواهید این خودرو از گروه ناوگان خارج شود؟"
        details="فقط عضویت خودرو از گروه vehicles حذف می‌شود. خود Host، سایر گروه‌های آن و تاریخچه مانیتورینگ در Zabbix باقی می‌مانند."
        confirmLabel="حذف از ناوگان"
        tone="danger"
        busy={saving}
        onConfirm={confirmRemoveVehicle}
        onCancel={() => {
          if (!saving) setVehicleToRemove(null);
        }}
      />
    </>
  );
}
