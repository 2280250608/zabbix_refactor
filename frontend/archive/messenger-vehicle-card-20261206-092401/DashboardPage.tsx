import { useEffect, useState } from 'react';
import type { FleetResponse, Vehicle } from '../../../shared/types/fleet';
import { useVehicleDetails } from '../../fleet/components/VehicleDetails';
import { Metric } from '../../../shared/components/Metric';
import { PageHeader } from '../../../shared/components/PageHeader';
import { FleetStatusBadge } from '../../fleet/components/FleetStatusBadge';
import { Pagination } from '../components/Pagination';
import { FailureTrendPanel } from '../../reports/components/FailureTrendPanel';
import type { FailureTrendApiClient } from '../../reports/services/failure-trend-service';

const formatMetricValue = (value: number) => value.toLocaleString('fa-IR');

export function DashboardPage({
  fleet,
  client,
  refreshing,
  onRefresh,
  onMenuClick,
}: {
  fleet: FleetResponse | null;
  client: FailureTrendApiClient;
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
  const noData = (counts?.healthy_without_data ?? 0) + (counts?.problem_without_data ?? 0);
  const denominator = Math.max(total, 1);
  const noDataPercent = Math.min(100, noData / denominator * 100);

  const distribution = [
    { label: 'سالم', value: healthy, color: '#29c58a' },
    { label: 'دارای مشکل', value: problem, color: '#f06b76' },
    { label: 'نامشخص', value: unknown, color: '#8294aa' },
    { label: 'قطع ارتباط', value: disconnected, color: '#eab75b' },
  ];

  const gradient = distribution.reduce((result, item, index) => {
    const start = distribution.slice(0, index).reduce((sum, part) => sum + part.value, 0) / denominator * 100;
    const end = start + item.value / denominator * 100;
    return [...result, `${item.color} ${start}% ${end}%`];
  }, [] as string[]).join(', ');

  const hasNoData = (vehicle: Vehicle) =>
    vehicle.equipment.router?.checks?.snmp?.status !== 'healthy';

  const attentionVehicles = fleet?.vehicles.filter(
    (vehicle) => vehicle.health.status !== 'healthy' || hasNoData(vehicle)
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
            tone="danger"
            formatValue={formatMetricValue}
            icon="!"
            hint="نیازمند بررسی"
            breakdown={[
              { label: 'با داده', value: counts?.problem_with_data ?? 0 },
              { label: 'بدون داده', value: counts?.problem_without_data ?? 0 },
            ]}
          />
          <Metric label="قطع ارتباط" value={disconnected} tone="warning" formatValue={formatMetricValue} icon="!" hint="عدم پاسخ‌گویی روتر" />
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
              <span className="section-kicker">FLEET HEALTH</span>
              <h2>سلامت کلی ناوگان</h2>
              <p>توزیع خودروها بر اساس آخرین وضعیت معتبر</p>
            </div>
            <span className="legacy-live-tag"><i /> وضعیت جاری</span>
          </div>

          <div className="health-summary legacy-donut-layout">
            <div
              className="health-donut legacy-donut"
              style={{ background: `conic-gradient(${gradient})` }}
              aria-label={`توزیع سلامت ${total} خودرو؛ ${noData} خودرو بدون داده`}
            >
              <div
                className="health-donut__data-ring"
                style={{
                  background: `conic-gradient(#9a6a3a 0 ${noDataPercent}%, rgba(154,106,58,.14) ${noDataPercent}% 100%)`,
                }}
                title={`بدون داده: ${noData}`}
              />
              <div className="health-donut__center">
                <strong>{total.toLocaleString('fa-IR')}</strong>
                <span>خودرو</span>
              </div>
            </div>
            <div className="health-legend">
              {distribution.map((item) => (
                <div className="health-legend__item" key={item.label}>
                  <span><i style={{ background: item.color }} />{item.label}</span>
                  <strong>{item.value.toLocaleString('fa-IR')}</strong>
                </div>
              ))}
              <div className="health-legend__item health-legend__item--no-data">
                <span><i />بدون داده</span>
                <strong>{noData.toLocaleString('fa-IR')}</strong>
              </div>
            </div>
          </div>

          <FailureTrendPanel client={client} />
        </article>

        <article className="content-panel legacy-attention-panel">
          <div className="section-heading">
            <div>
              <span className="section-kicker">FLEET ATTENTION</span>
              <h2>نیازمند بررسی</h2>
              <p>خودروهای دارای مشکل یا فاقد داده SNMP</p>
            </div>
            <span className="legacy-attention-count">{attentionVehicles.length.toLocaleString('fa-IR')}</span>
          </div>

          <div className="attention-list">
            {visibleAttentionVehicles.map((vehicle) => (
              <button type="button" className="attention-row" key={vehicle.vehicle_id} onClick={() => openVehicleDetails(vehicle)}>
                <div>
                  <strong>{vehicle.name}</strong>
                </div>
                <div className="attention-row__badges">
                  <FleetStatusBadge status={vehicle.health.status} />
                  <span className={`attention-row__data-badge ${hasNoData(vehicle) ? 'attention-row__data-badge--missing' : 'attention-row__data-badge--available'}`}>
                    {hasNoData(vehicle) ? 'بدون داده' : 'با داده'}
                  </span>
                </div>
              </button>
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
