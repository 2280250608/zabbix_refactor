import { useEffect, useState } from 'react';
import type { FleetResponse, Vehicle } from '../../../shared/types/fleet';
import { useVehicleDetails } from '../../fleet/components/VehicleDetails';
import { Metric } from '../../../shared/components/Metric';
import { PageHeader } from '../../../shared/components/PageHeader';
import { VehicleCard } from '../../fleet/components/VehicleCard';
import { Pagination } from '../components/Pagination';
import { FailureTrendPanel } from '../../reports/components/FailureTrendPanel';
import type { ApiClient } from '../../../shared/types/api-client';
import { isPingUnstable } from '../../../shared/utils/status';

const formatMetricValue = (value: number) => value.toLocaleString('fa-IR');

type HealthSlice = {
  label: string;
  value: number;
  color: string;
  vehicleCodes: string[];
};

function ringPoints(start: number, end: number, rx: number, ry: number, inner: number, offset: number, step = 4) {
  const count = Math.max(2, Math.ceil(Math.abs(end - start) / step));
  const angles = Array.from({ length: count + 1 }, (_, i) =>
    (start + (end - start) * i / count + offset) * Math.PI / 180
  );
  const outer = angles.map(a => [150 + Math.cos(a) * rx, 104 + Math.sin(a) * ry]);
  const inside = [...angles].reverse().map(a => [
    150 + Math.cos(a) * rx * inner,
    104 + Math.sin(a) * ry * inner,
  ]);
  return { angles, outer, inside };
}

function polygonPath(points: number[][], dy = 0) {
  if (!points.length) return '';
  return points.map((point, i) =>
    `${i ? 'L' : 'M'}${point[0].toFixed(2)},${(point[1] + dy).toFixed(2)}`
  ).join(' ') + ' Z';
}

function visibleLowerArc(start: number, end: number, offset: number, rx: number, ry: number, depth: number) {
  const count = Math.max(2, Math.ceil(Math.abs(end - start) / 3));
  const points: number[][] = [];
  for (let i = 0; i <= count; i++) {
    const a = (start + (end - start) * i / count + offset) * Math.PI / 180;
    if (Math.sin(a) >= 0) {
      points.push([150 + Math.cos(a) * rx, 104 + Math.sin(a) * ry]);
    }
  }
  if (points.length < 2) return '';
  return polygonPath([...points, ...points.slice().reverse().map(([x, y]) => [x, y + depth])]);
}

function Health3DChart({ distribution, total, noData, noDataVehicleCodes }: {
  distribution: HealthSlice[];
  total: number;
  noData: number;
  noDataVehicleCodes: string[];
}) {
  const [rotation, setRotation] = useState(-90);
  const [hovered, setHovered] = useState<HealthSlice | null>(null);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setRotation(current => (current + 0.6) % 360);
    }, 30);

    return () => window.clearInterval(timer);
  }, []);
  const denominator = distribution.reduce((sum, item) => sum + item.value, 0) || 1;
  let cursor = 0;

  const slices = distribution.map(item => {
    const start = cursor;
    const end = cursor + item.value / denominator * 360;
    cursor = end;
    return { ...item, start, end };
  }).filter(item => item.value > 0);

  // Fixed ray at -90deg selects the health slice passing beneath it.
  const indicatorAngle = ((-90 - rotation) % 360 + 360) % 360;
  const activeSlice = slices.find(slice =>
    indicatorAngle >= slice.start && indicatorAngle < slice.end
  ) ?? slices[slices.length - 1] ?? null;

  const noDataColor = '#55b8e8';
  const noDataRatio = total > 0 ? Math.min(noData, total) / total : 0;
  const noDataEnd = -90 + noDataRatio * 360;
  const noDataTrack = ringPoints(-90, 270, 139, 77, .84, rotation);
  const noDataSlice = ringPoints(-90, noDataEnd, 139, 77, .84, rotation);
  const noDataOuterSide = noData > 0
    ? visibleLowerArc(-90, noDataEnd, rotation, 139, 77, 18)
    : '';
  const noDataInnerAngles = noDataSlice.angles.filter(a => Math.sin(a) >= 0);
  const noDataInnerSide = noDataInnerAngles.length > 1
    ? polygonPath([
        ...noDataInnerAngles.map(a => [150 + Math.cos(a) * 139 * .84, 104 + Math.sin(a) * 77 * .84]),
        ...noDataInnerAngles.slice().reverse().map(a => [150 + Math.cos(a) * 139 * .84, 104 + Math.sin(a) * 77 * .84 + 18]),
      ])
    : '';

  return (
    <div className="health3d-wrap">
      <svg
        className="health3d-chart"
        viewBox="0 0 300 225"
        role="img"
        aria-label={`نمودار سه‌بعدی سلامت ${total} خودرو`}
        onPointerLeave={() => setHovered(null)}
      >
        <defs>
          <filter id="health3d-shadow" x="-30%" y="-30%" width="160%" height="180%">
            <feGaussianBlur stdDeviation="7" />
          </filter>
          {slices.map((slice, i) => (
            <linearGradient key={i} id={`health3d-${i}`} x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor={slice.color} />
              <stop offset="100%" stopColor={slice.color} stopOpacity=".72" />
            </linearGradient>
          ))}
          <linearGradient id="health3d-no-data" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor={noDataColor} />
            <stop offset="100%" stopColor="#2785bd" />
          </linearGradient>
        </defs>

        <ellipse cx="150" cy="116" rx="140" ry="77" fill="#000" opacity=".32" filter="url(#health3d-shadow)" />

        <path
          d={visibleLowerArc(-90, 270, rotation, 139, 77, 18)}
          fill="#17283a"
        />
        <path
          d={polygonPath([...noDataTrack.outer, ...noDataTrack.inside])}
          fill="#26394d"
          stroke="rgba(255,255,255,.12)"
          strokeWidth="1"
        />
        {noData > 0 && (
          <g>
            {noDataOuterSide && <path d={noDataOuterSide} fill="#2785bd" opacity=".75" />}
            {noDataInnerSide && <path d={noDataInnerSide} fill="#2785bd" opacity=".55" />}
            <path
              d={polygonPath([...noDataSlice.outer, ...noDataSlice.inside])}
              fill="url(#health3d-no-data)"
              stroke="rgba(255,255,255,.35)"
              strokeWidth="1"
              className="health3d-segment"
              onPointerEnter={() => setHovered({
                label: 'بدون داده',
                value: noData,
                color: noDataColor,
                vehicleCodes: noDataVehicleCodes,
              })}
              onPointerLeave={() => setHovered(null)}
            >
              <title>{`بدون داده: ${noData.toLocaleString('fa-IR')} خودرو`}</title>
            </path>
          </g>
        )}

        {slices.map((slice, i) => {
          const points = ringPoints(slice.start, slice.end, 112, 62, .53, rotation);
          const outerSide = visibleLowerArc(slice.start, slice.end, rotation, 112, 62, 18);
          const innerAngles = points.angles.filter(a => Math.sin(a) >= 0);
          const innerSide = innerAngles.length > 1
            ? polygonPath([
                ...innerAngles.map(a => [150 + Math.cos(a) * 112 * .53, 104 + Math.sin(a) * 62 * .53]),
                ...innerAngles.slice().reverse().map(a => [150 + Math.cos(a) * 112 * .53, 104 + Math.sin(a) * 62 * .53 + 18]),
              ])
            : '';
          const top = polygonPath([...points.outer, ...points.inside]);
          const percent = (slice.value / denominator * 100).toFixed(1);

          return (
            <g key={slice.label}>
              {outerSide && <path d={outerSide} fill={slice.color} opacity=".58" />}
              {innerSide && <path d={innerSide} fill={slice.color} opacity=".42" />}
              <path
                d={top}
                fill={`url(#health3d-${i})`}
                stroke="rgba(255,255,255,.24)"
                strokeWidth="1"
                className="health3d-segment"
                onPointerEnter={() => setHovered(slice)}
                onPointerLeave={() => setHovered(null)}
              >
                <title>{`${slice.label}: ${slice.value.toLocaleString('fa-IR')} خودرو (${percent}٪)`}</title>
              </path>
            </g>
          );
        })}

        <line x1="150" y1="104" x2="150" y2="23" stroke="rgba(255,255,255,.9)" strokeWidth="1.5" strokeDasharray="3 3" pointerEvents="none" />
        <circle cx="150" cy="27" r="3" fill="#fff" stroke="#17283a" strokeWidth="1" pointerEvents="none" />
        <ellipse cx="150" cy="104" rx="58" ry="32" fill="#101b2a" stroke="rgba(255,255,255,.16)" />
        <text x="150" y="101" textAnchor="middle" className="health3d-total">
          {activeSlice ? `${(activeSlice.value / denominator * 100).toLocaleString('fa-IR', { maximumFractionDigits: 1 })}٪` : '—'}
        </text>
        <text x="150" y="118" textAnchor="middle" className="health3d-caption">
          {activeSlice?.label ?? 'بدون بخش'}
        </text>
      </svg>

      <div className="health3d-hint">رینگ داخلی: وضعیت سلامت | رینگ بیرونی: بدون داده — چرخش خودکار</div>
      <div className="health3d-tooltip" aria-live="polite">
        {hovered ? (
          <>
            <strong style={{ color: hovered.color }}>{hovered.label}</strong>
            <span>{hovered.value.toLocaleString('fa-IR')} خودرو</span>
            <small>{(hovered.value / denominator * 100).toLocaleString('fa-IR', { maximumFractionDigits: 1 })}٪ از ناوگان</small>
            <div className="health3d-tooltip__codes" dir="ltr">
              {hovered.vehicleCodes.length
                ? hovered.vehicleCodes.join('، ')
                : 'خودرویی در این دسته وجود ندارد'}
            </div>
          </>
        ) : (
          <span>برای مشاهده جزئیات، روی یک بخش بروید</span>
        )}
      </div>
    </div>
  );
}


export function DashboardPage({
  fleet,
  client,
  refreshing,
  onRefresh,
  onMenuClick,
}: {
  fleet: FleetResponse | null;
  client: ApiClient;
  refreshing: boolean;
  onRefresh: () => void;
  onMenuClick: () => void;
}) {
  const { openVehicleDetails } = useVehicleDetails();
  const [attentionPage, setAttentionPage] = useState(1);

  const counts = fleet?.counts;
  const total = counts?.total || 0;
  const healthy = counts?.healthy || 0;
  const problem = counts?.problem || 0;
  const unknown = counts?.unknown || 0;
  const disconnected = counts?.disconnected || 0;
  const unstable = counts?.unstable || 0;
  const noData = (counts?.healthy_without_data ?? 0) + (counts?.problem_without_data ?? 0);

  const isInPingUnstableGroup = (vehicle: Vehicle) =>
    isPingUnstable(vehicle) ||
    vehicle.equipment.router?.severe_network_instability?.severe === true;

  const vehicles = fleet?.vehicles || [];
  const codesFor = (predicate: (vehicle: Vehicle) => boolean) =>
    vehicles.filter(predicate).map((vehicle) => vehicle.vehicle_id).sort();

  const pingUnstableCount = vehicles.filter(isInPingUnstableGroup).length;

  const remainingCount = (status: Vehicle['health']['status']) =>
    fleet?.vehicles.filter(
      (vehicle) => vehicle.health.status === status && !isInPingUnstableGroup(vehicle)
    ).length || 0;

  const distribution: HealthSlice[] = [
    {
      label: 'سالم',
      value: remainingCount('healthy'),
      color: '#29c58a',
      vehicleCodes: codesFor((v) => v.health.status === 'healthy' && !isInPingUnstableGroup(v)),
    },
    {
      label: 'دارای مشکل',
      value: remainingCount('problem'),
      color: '#f06b76',
      vehicleCodes: codesFor((v) => v.health.status === 'problem' && !isInPingUnstableGroup(v)),
    },
    {
      label: 'پینگ ناپایدار',
      value: pingUnstableCount,
      color: '#a78bfa',
      vehicleCodes: codesFor(isInPingUnstableGroup),
    },
    {
      label: 'نامشخص',
      value: remainingCount('unknown'),
      color: '#8294aa',
      vehicleCodes: codesFor((v) => v.health.status === 'unknown' && !isInPingUnstableGroup(v)),
    },
    {
      label: 'قطع ارتباط',
      value: remainingCount('disconnected'),
      color: '#eab75b',
      vehicleCodes: codesFor((v) => v.health.status === 'disconnected' && !isInPingUnstableGroup(v)),
    },
  ];


  const hasNoData = (vehicle: Vehicle) =>
    vehicle.equipment.router?.checks?.snmp?.status !== 'healthy';

  const problemCodes = codesFor((v) => v.health.status === 'problem');
  const disconnectedCodes = codesFor((v) => v.health.status === 'disconnected');
  const noDataCodes = codesFor((v) =>
    (v.health.status === 'healthy' || v.health.status === 'problem') && hasNoData(v)
  );
  const attentionVehicles = fleet?.vehicles.filter(
    (vehicle) =>
      vehicle.health.status !== 'healthy' ||
      hasNoData(vehicle) ||
      isPingUnstable(vehicle) ||
      vehicle.equipment.router?.severe_network_instability?.severe === true
  ) || [];
  const attentionPageSize = 7;
  const attentionTotalPages = Math.max(1, Math.ceil(attentionVehicles.length / attentionPageSize));
  const visibleAttentionVehicles = attentionVehicles.slice(
    (attentionPage - 1) * attentionPageSize,
    attentionPage * attentionPageSize
  );

  useEffect(() => {
    if (attentionPage > attentionTotalPages) setAttentionPage(attentionTotalPages);
  }, [attentionPage, attentionTotalPages]);


  return (
    <>
      <PageHeader
        title="داشبورد ناوگان"
        subtitle="نمای کلی سلامت خودروها و تجهیزات متصل"
        showRefresh
        timestamp={fleet?.generated_at}
        refreshing={refreshing}
        onRefresh={onRefresh}
        buttonLabel="بروزرسانی"
        onMenuClick={onMenuClick}
      />
      <section className="legacy-kpi-grid" aria-label="خلاصه وضعیت ناوگان">
        <div className="legacy-kpi-main">
          <Metric
            label="کل خودروها"
            value={total}
            tone="info"
            formatValue={formatMetricValue}
            icon="▣"
            hint="خودروهای ثبت‌شده در سامانه"
            secondary={{ label: 'نامشخص', value: unknown }}
          />
          <Metric
            label="سالم"
            value={healthy}
            tone="success"
            formatValue={formatMetricValue}
            icon="✓"
            hint="وضعیت عادی"
            breakdown={[
              { label: 'با داده', value: counts?.healthy_with_data ?? 0 },
              { label: 'بدون داده', value: counts?.healthy_without_data ?? 0 },
            ]}
          />
          <Metric
            label="دارای مشکل"
            value={problem}
            vehicleCodes={problemCodes}
            onVehicleCodeClick={(code) => {
              const vehicle = vehicles.find((item) => item.vehicle_id === code);
              if (vehicle) openVehicleDetails(vehicle);
            }}
            tone="danger"
            formatValue={formatMetricValue}
            icon="!"
            hint="نیازمند بررسی"
            breakdown={[
              { label: 'با داده', value: counts?.problem_with_data ?? 0 },
              { label: 'بدون داده', value: counts?.problem_without_data ?? 0 },
            ]}
          />
          <Metric
            label="قطع ارتباط"
            value={disconnected}
            tone="warning"
            formatValue={formatMetricValue}
            icon="!"
            hint="عدم پاسخ‌گویی روتر"
            vehicleCodes={disconnectedCodes}
            onVehicleCodeClick={(code) => {
              const vehicle = vehicles.find((item) => item.vehicle_id === code);
              if (vehicle) openVehicleDetails(vehicle);
            }}
          />
          <Metric
            label="پینگ ناپایدار"
            value={unstable}
            vehicleCodes={codesFor(isInPingUnstableGroup)}
            onVehicleCodeClick={(code) => {
              const vehicle = vehicles.find((item) => item.vehicle_id === code);
              if (vehicle) openVehicleDetails(vehicle);
            }}
            vehicleCodeGroups={[
              {
                codes: codesFor((v) =>
                  v.equipment.router?.severe_network_instability?.severe === true
                ),
                color: '#f06b76',
              },
              {
                codes: codesFor((v) =>
                  isInPingUnstableGroup(v) &&
                  v.equipment.router?.severe_network_instability?.severe !== true
                ),
                color: '#a78bfa',
              },
            ]}
            tone="info"
            formatValue={formatMetricValue}
            icon="≈"
            breakdown={[
              { label: 'شدید', value: counts?.unstable_severe ?? 0, color: '#f06b76' },
              { label: 'جزئی', value: counts?.unstable_partial ?? 0, color: '#a78bfa' },
            ]}
          />
        </div>

        <div className="legacy-kpi-divider" aria-hidden="true" />

        <div className="legacy-kpi-unknown">
          <Metric label="بدون داده" value={noData} tone="neutral" formatValue={formatMetricValue} icon="?" hint="فاقد داده SNMP روتر" />
        </div>
      </section>

      <section className="legacy-overview-grid">
        <article className="content-panel legacy-fleet-overview">
          <div className="section-heading">
            <div>
              <h2>سلامت کلی ناوگان</h2>
              <p>توزیع خودروها بر اساس آخرین وضعیت معتبر</p>
            </div>
            <span className="legacy-live-tag"><i /> وضعیت جاری</span>
          </div>

          <div className="health-summary legacy-donut-layout">
            <Health3DChart
              distribution={distribution}
              total={total}
              noData={noData}
              noDataVehicleCodes={noDataCodes}
            />
            <div className="health-legend">
              {distribution.map((item) => (
                <div className="health-legend__item" key={item.label} title={item.vehicleCodes.join(', ')}>
                  <span><i style={{ background: item.color }} />{item.label}</span>
                  <strong>{item.value.toLocaleString('fa-IR')}</strong>
                </div>
              ))}
            </div>
          </div>

          <FailureTrendPanel client={client} />
        </article>

        <article className="content-panel legacy-attention-panel">
          <div className="section-heading">
            <div>
              <h2>نیازمند بررسی</h2>
              <p>خودروهای دارای مشکل، فاقد داده SNMP یا ارتباط شبکه ناپایدار</p>
            </div>
            <span className="legacy-attention-count">{attentionVehicles.length.toLocaleString('fa-IR')}</span>
          </div>

          <div className="attention-list">
            {visibleAttentionVehicles.map((vehicle) => (
              <VehicleCard
                key={vehicle.vehicle_id}
                vehicle={vehicle}
                client={client}
                showMessenger
                onSelect={() => openVehicleDetails(vehicle)}
              />
            ))}
            {attentionVehicles.length === 0 && (
              <div className="dashboard-empty">خودروی نیازمند بررسی ثبت نشده است.</div>
            )}
          </div>
          <Pagination page={attentionPage} totalPages={attentionTotalPages} onPageChange={setAttentionPage} />
        </article>
      </section>
    </>
  );
}
