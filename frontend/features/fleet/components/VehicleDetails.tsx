import {
  createContext, useCallback, useContext, useEffect,
  useMemo, useRef, useState, type ReactNode,
} from 'react';
import type { ApiClient } from '../../../shared/types/api-client';
import type { Vehicle, VehicleSummary, EquipmentCheck, EquipmentMetric } from '../../../shared/types/fleet';

interface DetailsContextValue {
  openVehicleDetails: (vehicle: VehicleSummary) => void;
}

const DetailsContext = createContext<DetailsContextValue | null>(null);

function statusClass(value: unknown): string {
  return ['healthy', 'problem', 'unknown', 'disconnected', 'unstable'].includes(String(value))
    ? String(value)
    : 'unknown';
}

function statusLabel(value: unknown): string {
  const labels: Record<string, string> = {
    healthy: 'سالم',
    problem: 'دارای مشکل',
    unknown: 'بدون داده',
    disconnected: 'قطع ارتباط',
    unstable: 'پینگ ناپایدار',
  };
  return labels[statusClass(value)];
}



function formatDate(value: unknown): string {
  if (value === null || value === undefined || value === '') {
    return 'داده در دسترس نیست';
  }

  const date = typeof value === 'number' || /^\d+(\.\d+)?$/.test(String(value))
    ? new Date(Number(value) * 1000)
    : new Date(String(value));

  return Number.isNaN(date.getTime())
    ? 'داده در دسترس نیست'
    : date.toLocaleString('fa-IR');
}

function StatusPill({ value }: { value?: unknown }) {
  const status = statusClass(value);
  return (
    <span className={`status-pill ${status}`}>
      <span className="status-dot" />
      {statusLabel(status)}
    </span>
  );
}

function CheckRow({ title, item }: { title: string; item?: EquipmentCheck }) {
  const status = statusClass(item?.status);
  const valueText = item?.value === undefined
    ? ''
    : ` · مقدار: ${String(item.value)}`;

  return (
    <div className="check-row">
      <span>{title}</span>
      <span className={`${status}-label`}>
        {statusLabel(status)}{valueText}
      </span>
    </div>
  );
}

function EquipmentCard({
  title, icon, status, children,
}: {
  title: string;
  icon: string;
  status: unknown;
  children: ReactNode;
}) {
  return (
    <article className="equipment-card">
      <div className="equipment-head">
        <div className="equipment-title">
          <span className="equipment-icon">{icon}</span>
          {title}
        </div>
        <StatusPill value={status} />
      </div>
      <div className="check-list">{children}</div>
    </article>
  );
}

function metricText(metric?: EquipmentMetric): string {
  if (!metric || typeof metric.value !== 'number') {
    return 'داده در دسترس نیست';
  }

  return `${metric.value.toLocaleString('fa-IR')} ${metric.unit}`;
}

function EquipmentGrid({ equipment }: { equipment: Vehicle['equipment'] }) {
  const router = equipment.router;
  const wifi = equipment.wifi;
  const nvr = equipment.nvr;
  const cameraGroup = equipment.cameras;
  const cameras = Array.isArray(cameraGroup?.items) ? cameraGroup.items : [];

  const hasEquipment = Boolean(router || wifi || nvr || cameraGroup);

  if (!hasEquipment) {
    return (
      <div className="equipment-grid">
        <div className="empty-state equipment-empty">
          اطلاعات تجهیزات در دسترس نیست
        </div>
      </div>
    );
  }

  return (
    <div className="equipment-grid">
      {router && (
        <EquipmentCard title="روتر MikroTik" icon="⌁" status={router.status}>
          <CheckRow title="دسترسی SNMP" item={router.checks?.snmp} />
          <CheckRow title="Ping روتر" item={router.checks?.ping} />
          <div className="check-row">
            <span>میزان ازدست‌رفتن بسته‌ها</span>
            <span>{metricText(router.metrics?.icmp_loss)}</span>
          </div>
          <div className="check-row">
            <span>زمان پاسخ Ping</span>
            <span>{metricText(router.metrics?.response_time)}</span>
          </div>
          <div className="check-row">
            <span>وضعیت اینترنت</span>
            <span className="unknown-label">مانیتور نمی‌شود</span>
          </div>
        </EquipmentCard>
      )}

      {wifi && (
        <EquipmentCard title="شبکه Wi-Fi" icon="◉" status={wifi.status}>
          <CheckRow
            title="وضعیت رابط بی‌سیم"
            item={wifi.checks?.operational_status}
          />
        </EquipmentCard>
      )}

      {nvr && (
        <EquipmentCard title="دستگاه NVR" icon="▤" status={nvr.status}>
          <CheckRow title="Ping" item={nvr.checks?.ping} />
          <CheckRow title="سرویس HTTP" item={nvr.checks?.http} />
          <CheckRow title="سرویس RTSP" item={nvr.checks?.rtsp} />
        </EquipmentCard>
      )}

      {cameraGroup && cameras.length === 0 && (
        <div className="empty-state equipment-empty">
          اطلاعات دوربین‌ها در دسترس نیست
        </div>
      )}

      {cameras.map((camera) => (
        <EquipmentCard
          key={String(camera.id)}
          title={`دوربین ${camera.id}`}
          icon="◉"
          status={camera.status}
        >
          <CheckRow title="Ping" item={camera.checks?.ping} />
          <CheckRow title="دریافت تصویر (Snapshot)" item={camera.checks?.snapshot} />
        </EquipmentCard>
      ))}
    </div>
  );
}

export function VehicleDetailsProvider({ children, client }: { children: ReactNode; client: ApiClient }) {
  const [selected, setSelected] = useState<VehicleSummary | null>(null);
  const [details, setDetails] = useState<Vehicle | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState('');
  const requestSequence = useRef(0);

  const close = useCallback(() => {
    requestSequence.current += 1;
    setSelected(null);
    setDetails(null);
    setLoading(false);
    setLoadError('');
  }, []);

  const openVehicleDetails = useCallback((vehicle: VehicleSummary) => {
    const requestId = ++requestSequence.current;
    setSelected(vehicle);
    setDetails(null);
    setLoading(true);
    setLoadError('');

    void client.get('/api/vehicle', { id: vehicle.vehicle_id })
      .then((payload: unknown) => {
        if (requestId !== requestSequence.current) return;

        if (
          !payload ||
          typeof payload !== 'object' ||
          !('vehicle_id' in payload) ||
          !('equipment' in payload) ||
          String((payload as { vehicle_id: unknown }).vehicle_id) !== vehicle.vehicle_id
        ) {
          throw new Error('پاسخ جزئیات خودرو معتبر نیست.');
        }

        setDetails(payload as Vehicle);
      })
      .catch((error: unknown) => {
        if (requestId !== requestSequence.current) return;
        setLoadError(
          error instanceof Error ? error.message : 'دریافت جزئیات خودرو ناموفق بود.'
        );
      })
      .finally(() => {
        if (requestId === requestSequence.current) setLoading(false);
      });
  }, [client]);

  useEffect(() => {
    if (!selected) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') close();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [selected, close]);

  const contextValue = useMemo(
    () => ({ openVehicleDetails }),
    [openVehicleDetails],
  );

  const health = details?.health || selected?.health;
  const healthStatus = statusClass(health?.status);
  const equipment = details?.equipment || {};

  let noticeClass = 'success';
  let noticeText = 'وضعیت کلی سلامت خودرو سالم است و داده سلامت در بازه مجاز دریافت شده است.';

  if (healthStatus === 'disconnected') {
    noticeClass = 'disconnected';
    noticeText = 'ارتباط روتر قطع است؛ وضعیت تجهیزات متصل به روتر در این شرایط قابل ارزیابی نیست.';
  } else if (healthStatus === 'problem') {
    noticeClass = 'danger';
    noticeText = 'حداقل یک تجهیز این خودرو دارای اختلال است. تجهیزات دارای مشکل را در کارت‌های زیر بررسی کن.';
  } else if (healthStatus === 'unknown') {
    noticeClass = 'warning';
    noticeText = 'اطلاعات کافی برای تعیین وضعیت سلامت خودرو در دسترس نیست. وضعیت تجهیزات بر اساس داده‌های موجود نمایش داده می‌شود.';
  }

  return (
    <DetailsContext.Provider value={contextValue}>
      {children}

      {selected && (
        <div
          className="vehicle-detail-overlay"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) close();
          }}
        >
          <section
            className="vehicle-detail-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="vehicle-detail-title"
            dir="rtl"
          >
            <header className="vehicle-modal-header">
              <div className="vehicle-modal-heading">
                <h2 id="vehicle-detail-title">خودرو {selected.vehicle_id}</h2>
                <span>
                  آخرین ارزیابی سلامت: {formatDate(health?.calculated_at)}
                </span>
              </div>
              <div className="vehicle-modal-actions">
                <StatusPill value={healthStatus} />
                <button type="button" className="modal-close" onClick={close} aria-label="بستن">
                  ×
                </button>
              </div>
            </header>

            <div className="vehicle-modal-body">
              {loading ? (
                <div className="vehicle-detail-loading" role="status">
                  در حال دریافت جزئیات و وضعیت تجهیزات خودرو...
                </div>
              ) : loadError ? (
                <div className="vehicle-detail-error" role="alert">
                  <p>دریافت جزئیات خودرو با خطا مواجه شد.</p>
                  <p>{loadError}</p>
                  <button
                    type="button"
                    onClick={() => selected && openVehicleDetails(selected)}
                  >
                    تلاش مجدد
                  </button>
                </div>
              ) : details ? (
                <>
                  <div className={`health-notice ${noticeClass}`}>
                    {noticeText}
                  </div>
                  <EquipmentGrid equipment={equipment} />
                </>
              ) : null}
            </div>
          </section>
        </div>
      )}
    </DetailsContext.Provider>
  );
}

export function useVehicleDetails() {
  const context = useContext(DetailsContext);
  if (!context) {
    throw new Error('useVehicleDetails must be used inside VehicleDetailsProvider');
  }
  return context;
}
