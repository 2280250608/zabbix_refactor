import { useMemo, useState } from 'react';
import type { ApiClient } from '../../../shared/types/api-client';
import { ColumnFilter, DataGrid } from '../../../shared/components/DataGrid';
import { formatTime } from '../../../shared/utils/format-time';
import { ReportPageFrame } from '../components/ReportPageFrame';
import { useReportRequest } from '../hooks/useReportRequest';
import { dateToTehranTimestamp, type VehicleOption } from '../utils/report-utils';

interface StartupRow {
  vehicle_id: string;
  vehicle_name: string;
  startup_timestamp: number;
}

interface StartupResponse {
  rows: StartupRow[];
  vehicle_options?: VehicleOption[];
  history_days?: number;
}

export function StartupReportPage({
  client,
  onMenuClick,
}: {
  client: ApiClient;
  onMenuClick: () => void;
}) {
  const [vehicleId, setVehicleId] = useState('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');

  const params = useMemo(() => {
    const value: Record<string, string> = {};
    if (vehicleId) value.vehicle_id = vehicleId;
    const start = dateToTehranTimestamp(from);
    const end = dateToTehranTimestamp(to, true);
    if (start) value.from = start;
    if (end) value.to = end;
    return value;
  }, [vehicleId, from, to]);

  const report = useReportRequest<StartupRow>(client, '/api/startup-report', params);
  const response = report.response as StartupResponse | null;
  const options = response?.vehicle_options || [];

  const selectedVehicle = options.find((item) => item.value === vehicleId);
  const vehicleFilterOptions = options.map((item) => `${item.label} (${item.value})`);
  const selectedVehicleLabel = selectedVehicle
    ? `${selectedVehicle.label} (${selectedVehicle.value})`
    : '';

  return (
    <ReportPageFrame
      title="گزارش راه‌اندازی"
      subtitle="سوابق راه‌اندازی مجدد روترها"
      onMenuClick={onMenuClick}
      onRefresh={report.reload}
      lastUpdated={report.lastUpdated}
      refreshing={report.refreshing}
      loading={report.loading}
      error={report.error}
      emptyMessage="رخداد راه‌اندازی در بازه انتخاب‌شده ثبت نشده است."
    >
      {report.rows.length ? (
        <>
        <p className="report-retention-note">
          تاریخچه قابل دسترس: {response?.history_days || 7} روز اخیر
        </p>
        <DataGrid
          direction="rtl"
          hasActiveFilters={Boolean(vehicleId || from || to)}
          onClearFilters={() => {
            setVehicleId('');
            setFrom('');
            setTo('');
          }}
          clearFiltersLabel="پاک کردن همه فیلترها"
        >
          <table className="vehicle-table vehicle-report-table">
            <thead>
              <tr>
                <th>
                  <span className="vehicle-table__filter-heading">
                    زمان راه‌اندازی{' '}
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
                    (item) => `${item.label} (${item.value})` === values[0],
                    );
                    setVehicleId(selected?.value || '');
                    }}
                    clearFilterLabel="همه خودروها"
                    closeLabel="بستن"
                    />
                  </span>
                </th>
                <th>شناسه خودرو</th>
              </tr>
            </thead>
            <tbody>
              {report.rows.map((row, index) => (
                <tr key={`${row.vehicle_id}-${row.startup_timestamp}-${index}`}>
                  <td>{formatTime(row.startup_timestamp)}</td>
                  <td>{row.vehicle_name || row.vehicle_id}</td>
                  <td>{row.vehicle_id}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </DataGrid>
        </>
      ) : <div className="state-panel"><strong>رخدادی مطابق فیلترها پیدا نشد.</strong></div>}
    </ReportPageFrame>
  );
}
