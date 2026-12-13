import { useMemo, useState } from 'react';
import type { ApiClient } from '../../../shared/types/api-client';
import { ColumnFilter, DataGrid } from '../../../shared/components/DataGrid';
import { formatTime } from '../../../shared/utils/format-time';
import { ReportPageFrame } from '../components/ReportPageFrame';
import { useReportRequest } from '../hooks/useReportRequest';
import { dateToTehranTimestamp, type VehicleOption } from '../utils/report-utils';

interface AlertRow {
  eventid: string;
  vehicle_id: string;
  vehicle_name: string;
  alert_type: string;
  alert_label: string;
  occurrence_time: number;
  acknowledged: boolean;
  acknowledgement_time: number | null;
  acknowledged_by_name: string;
  status: string;
}

interface AlertResponse {
  rows: AlertRow[];
  vehicle_options?: VehicleOption[];
}

export function AlertsHistoryPage({
  client,
  onMenuClick,
}: {
  client: ApiClient;
  onMenuClick: () => void;
}) {
  const [vehicleId, setVehicleId] = useState('');
  const [alertType, setAlertType] = useState('');
  const [ackStatus, setAckStatus] = useState('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');

  const params = useMemo(() => {
    const value: Record<string, string> = {};
    if (vehicleId) value.vehicle_id = vehicleId;
    if (alertType) value.alert_type = alertType;
    const start = dateToTehranTimestamp(from);
    const end = dateToTehranTimestamp(to, true);
    if (start) value.from = start;
    if (end) value.to = end;
    return value;
  }, [vehicleId, alertType, from, to]);

  const report = useReportRequest<AlertRow>(client, '/api/alerts/history', params);
  const options = (report.response as AlertResponse | null)?.vehicle_options || [];

  const rows = useMemo(
    () => report.rows.filter((row) =>
      !ackStatus || (ackStatus === 'acknowledged' ? row.acknowledged : !row.acknowledged)
    ),
    [report.rows, ackStatus],
  );

  const vehicleFilterOptions = options.map((item) => `${item.label} (${item.value})`);
  const selectedVehicle = options.find((item) => item.value === vehicleId);
  const selectedVehicleLabel = selectedVehicle
    ? `${selectedVehicle.label} (${selectedVehicle.value})`
    : '';
  const alertTypeOptions = [
    ['reboot', 'هشدار ON/OFF'],
    ['overnight', 'روشن‌ماندن از روز قبل'],
  ];
  const ackStatusOptions = [
    ['acknowledged', 'تأییدشده'],
    ['unacknowledged', 'تأییدنشده'],
  ];

  return (
    <ReportPageFrame
      title="تاریخچه هشدارها"
      subtitle="سوابق هشدارها و رخدادهای ثبت‌شده"
      onMenuClick={onMenuClick}
      onRefresh={report.reload}
      lastUpdated={report.lastUpdated}
      refreshing={report.refreshing}
      loading={report.loading}
      error={report.error}
      emptyMessage="هشداری در این بازه ثبت نشده است."
    >
      {rows.length ? (
        <DataGrid
          direction="rtl"
          hasActiveFilters={Boolean(vehicleId || alertType || ackStatus || from || to)}
          onClearFilters={() => {
            setVehicleId('');
            setAlertType('');
            setAckStatus('');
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
                    زمان رخداد{' '}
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
                <th>
                  <span className="vehicle-table__filter-heading">
                    نوع هشدار{' '}
                    <ColumnFilter
                    label="نوع هشدار"
                    ariaLabel="فیلتر نوع هشدار"
                    options={alertTypeOptions.map((item) => item[1])}
                    selected={alertTypeOptions.filter((item) => item[0] === alertType).map((item) => item[1])}
                    singleSelect
                    direction="rtl"
                    onChange={(values) => {
                    setAlertType(alertTypeOptions.find((item) => item[1] === values[0])?.[0] || '');
                    }}
                    clearFilterLabel="همه هشدارها"
                    closeLabel="بستن"
                    />
                  </span>
                </th>
                <th>
                  <span className="vehicle-table__filter-heading">
                    وضعیت تأیید{' '}
                    <ColumnFilter
                    label="وضعیت تأیید"
                    ariaLabel="فیلتر وضعیت تأیید"
                    options={ackStatusOptions.map((item) => item[1])}
                    selected={ackStatusOptions.filter((item) => item[0] === ackStatus).map((item) => item[1])}
                    singleSelect
                    direction="rtl"
                    onChange={(values) => {
                    setAckStatus(ackStatusOptions.find((item) => item[1] === values[0])?.[0] || '');
                    }}
                    clearFilterLabel="همه وضعیت‌ها"
                    closeLabel="بستن"
                    />
                  </span>
                </th>
                <th>زمان تأیید</th><th>تأییدکننده</th><th>شناسه رخداد</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.eventid}>
                  <td>{formatTime(row.occurrence_time)}</td>
                  <td>{row.vehicle_name || row.vehicle_id}</td>
                  <td>{row.alert_label || row.alert_type}</td>
                  <td>{row.acknowledged ? 'تأییدشده' : 'تأییدنشده'}</td>
                  <td>{formatTime(row.acknowledgement_time || undefined)}</td>
                  <td>{row.acknowledged_by_name || '—'}</td>
                  <td>{row.eventid}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </DataGrid>
      ) : <div className="state-panel"><strong>هشداری مطابق فیلترها پیدا نشد.</strong></div>}
    </ReportPageFrame>
  );
}
