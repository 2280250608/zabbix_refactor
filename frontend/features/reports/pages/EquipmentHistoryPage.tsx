import { useEffect, useMemo, useState } from 'react';
import type { ApiClient } from '../../../shared/types/api-client';
import { ColumnFilter, DataGrid } from '../../../shared/components/DataGrid';
import { ReportPageFrame } from '../components/ReportPageFrame';
import { useReportRequest } from '../hooks/useReportRequest';
import { dateToLocalDateTime } from '../utils/report-utils';
import { formatDateTime } from '../../../shared/utils/format-time';

interface EquipmentRow {
  itemid: string;
  vehicle_id: string;
  vehicle_name: string;
  equipment: string;
  equipment_label: string;
  check: string;
  status: string;
  status_label: string;
  start_text: string | null;
  end_text: string | null;
  duration_text: string | null;
  failure_state_label: string;
  description: string;
  router_dependency?: boolean;
}

interface EquipmentResponse {
  rows: EquipmentRow[];
  vehicle_options?: { id: string; name: string }[];
  pagination?: {
    page: number;
    page_size: number;
    total: number;
    total_pages: number;
  };
}

const STATUS_OPTIONS = [
  ['healthy', 'سالم'],
  ['problem', 'دارای مشکل'],
  ['unknown', 'بدون داده'],
  ['unstable', 'ناپایدار'],
  ['severe_network_instability', 'ناپایداری شدید شبکه'],
  ['disconnected', 'قطع ارتباط'],
  ['monitoring_error', 'خطای پایش'],
];

export function EquipmentHistoryPage({
  client,
  onMenuClick,
}: {
  client: ApiClient;
  onMenuClick: () => void;
}) {
  const [vehicleId, setVehicleId] = useState('');
  const [equipment, setEquipment] = useState('');
  const [status, setStatus] = useState('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const params = useMemo(() => {
    const value: Record<string, string> = {};
    if (vehicleId) value.vehicle_id = vehicleId;
    if (equipment) value.equipment = equipment;
    if (status) value.status = status;
    const start = dateToLocalDateTime(from);
    const end = dateToLocalDateTime(to, true);
    if (start) value.from = start;
    if (end) value.to = end;
    return value;
  }, [vehicleId, equipment, status, from, to]);

  useEffect(() => {
    setPage(1);
  }, [vehicleId, equipment, status, from, to]);

  const requestParams = useMemo(
    () => ({ ...params, page: String(page), page_size: String(pageSize) }),
    [params, page, pageSize],
  );

  const report = useReportRequest<EquipmentRow>(
    client,
    '/api/report',
    requestParams,
  );
  const response = report.response as EquipmentResponse | null;
  const options = response?.vehicle_options || [];
  const pagination = response?.pagination;

  const hasActiveFilters = Boolean(vehicleId || equipment || status || from || to);
  const vehicleFilterOptions = options.map((item) => `${item.name} (${item.id})`);
  const selectedVehicle = options.find((item) => item.id === vehicleId);
  const selectedVehicleLabel = selectedVehicle
    ? `${selectedVehicle.name} (${selectedVehicle.id})`
    : '';
  const equipmentOptions = [
    ['router', 'روتر'],
    ['nvr', 'NVR'],
    ['camera', 'دوربین'],
    ['wifi', 'Wi-Fi'],
  ];
  const selectedEquipmentLabel = equipmentOptions.find(([value]) => value === equipment)?.[1] || '';
  const selectedStatusLabel = STATUS_OPTIONS.find(([value]) => value === status)?.[1] || '';

  return (
    <ReportPageFrame
      title="تاریخچه تجهیزات"
      subtitle="گزارش وضعیت و خرابی تجهیزات در بازه زمانی"
      onMenuClick={onMenuClick}
      onRefresh={report.reload}
      lastUpdated={report.lastUpdated}
      refreshing={report.refreshing}
      loading={report.loading}
      error={report.error}
      emptyMessage="داده‌ای برای نمایش وجود ندارد."
    >
      {report.rows.length ? (
        <DataGrid
          mode="pagination"
          direction="rtl"
          hasActiveFilters={hasActiveFilters}
          onClearFilters={() => {
            setVehicleId('');
            setEquipment('');
            setStatus('');
            setFrom('');
            setTo('');
            setPage(1);
          }}
          clearFiltersLabel="پاک کردن همه فیلترها"
          pagination={{
            page,
            pageSize,
            totalItems: pagination?.total ?? 0,
            onPageChange: setPage,
            onPageSizeChange: (size) => {
              if (size === pageSize) return;
              setPageSize(size);
              setPage(1);
            },
            minRowHeight: 44,
            previousLabel: 'قبلی',
            nextLabel: 'بعدی',
            pageLabel: 'صفحه',
            ofLabel: 'از',
            showingLabel: 'نمایش',
          }}
        >
          <table className="vehicle-table vehicle-report-table vehicle-table--wide">
            <thead>
              <tr>
                <th>
                  <span className="vehicle-table__filter-heading">
                    خودرو{' '}
                    <ColumnFilter
                    label="خودرو"
                    ariaLabel="فیلتر خودرو"
                    options={vehicleFilterOptions}
                    selected={selectedVehicleLabel ? [selectedVehicleLabel] : []}
                    singleSelect
                    direction="rtl"
                    onChange={(values) => {
                    const selected = options.find(
                    (item) => `${item.name} (${item.id})` === values[0],
                    );
                    setVehicleId(selected?.id || '');
                    }}
                    clearFilterLabel="همه خودروها"
                    closeLabel="بستن"
                    />
                  </span>
                </th>
                <th>
                  <span className="vehicle-table__filter-heading">
                    تجهیز / بررسی{' '}
                    <ColumnFilter
                    label="تجهیز"
                    ariaLabel="فیلتر تجهیز"
                    options={equipmentOptions.map((item) => item[1])}
                    selected={selectedEquipmentLabel ? [selectedEquipmentLabel] : []}
                    singleSelect
                    direction="rtl"
                    onChange={(values) => {
                    setEquipment(
                    equipmentOptions.find((item) => item[1] === values[0])?.[0] || '',
                    );
                    }}
                    clearFilterLabel="همه تجهیزات"
                    closeLabel="بستن"
                    />
                  </span>
                </th>
                <th>
                  <span className="vehicle-table__filter-heading">
                    وضعیت{' '}
                    <ColumnFilter
                    label="وضعیت"
                    ariaLabel="فیلتر وضعیت"
                    options={STATUS_OPTIONS.map((item) => item[1])}
                    selected={selectedStatusLabel ? [selectedStatusLabel] : []}
                    singleSelect
                    direction="rtl"
                    onChange={(values) => {
                    setStatus(STATUS_OPTIONS.find((item) => item[1] === values[0])?.[0] || '');
                    }}
                    clearFilterLabel="همه وضعیت‌ها"
                    closeLabel="بستن"
                    />
                  </span>
                </th>
                <th>
                  <span className="vehicle-table__filter-heading">
                    شروع{' '}
                    <ColumnFilter
                    label="بازه تاریخ"
                    ariaLabel="فیلتر بازه تاریخ"
                    mode="date-range"
                    dateRange={{ from, to }}
                    direction="rtl"
                    fromDateLabel="از تاریخ"
                    toDateLabel="تا تاریخ"
                    clearFilterLabel="پاک کردن بازه"
                    closeLabel="بستن"
                    onDateRangeChange={(range) => {
                    setFrom(range.from);
                    setTo(range.to);
                    }}
                    />
                  </span>
                </th>
                <th>پایان</th><th>مدت</th>
                <th>وضعیت رخداد</th><th className="vehicle-table__description">توضیحات</th>
              </tr>
            </thead>
            <tbody>
              {report.rows.map((row, index) => (
                <tr key={`${row.itemid}-${row.start_text || index}`}>
                  <td>{row.vehicle_name || row.vehicle_id}</td>
                  <td>{row.equipment_label || row.equipment} / {row.check}</td>
                  <td>{row.status_label || row.status}</td>
                  <td>{formatDateTime(row.start_text)}</td>
                  <td>{formatDateTime(row.end_text)}</td>
                  <td>{row.duration_text || '—'}</td>
                  <td>{row.failure_state_label || '—'}</td>
                  <td className="vehicle-table__description">
                    {row.description || '—'}
                    {row.router_dependency ? ' (وابسته به وضعیت روتر)' : ''}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </DataGrid>
      ) : <div className="state-panel"><strong>موردی مطابق فیلترها پیدا نشد.</strong></div>}
    </ReportPageFrame>
  );
}
