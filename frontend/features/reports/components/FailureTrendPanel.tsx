import { useFailureTrend } from '../hooks/useFailureTrend';
import { formatPersianDate } from '../../../shared/utils/format-time';
import type { FailureTrendApiClient } from '../services/failure-trend-service';

interface FailureTrendPanelProps {
  client: FailureTrendApiClient;
}

const trendSeries = [
  { label: 'خرابی باقی‌مانده از قبل', color: '#ef5350' },
  { label: 'خرابی جدید', color: '#f59e0b' },
  { label: 'رفع خرابی', color: '#22c58b' },
  { label: 'خرابی تأییدشده', color: '#8b5cf6' },
  { label: 'بازیابی تأییدشده', color: '#38bdf8' },
];

export function FailureTrendPanel({ client }: FailureTrendPanelProps) {
  const { data: trend, loading, error } = useFailureTrend(client);

  const trendGroups = (trend?.days || []).map((day, index) => ({
    key: day.date || day.date_label || String(index),
    label: day.label || '—',
    date: formatPersianDate(day.date),
    values: [
      Number(day.carried_failures || 0),
      Number(day.failures || 0),
      Number(day.recoveries || 0),
      Number(day.confirmed_failures || 0),
      Number(day.confirmed_recoveries || 0),
    ],
  }));

  const longFailures = Number(trend?.long_failures || 0);
  const longRecoveries = Number(trend?.long_recoveries || 0);
  const hasLongSummary =
    trend?.long_failures !== undefined ||
    trend?.long_recoveries !== undefined;

  if (hasLongSummary) {
    trendGroups.push({
      key: 'summary',
      label: 'مجموع',
      date: 'بلندمدت',
      values: [0, 0, 0, longFailures, longRecoveries],
    });
  }

  const maxTrend = Math.max(1, ...trendGroups.flatMap((group) => group.values));

  return (
    <div className="legacy-failure-trend">
      <div className="legacy-trend-heading">
        <h3>روند خرابی و رفع خرابی</h3>
        <span>۷ روز اخیر</span>
      </div>

      <div className="legacy-trend-legend">
        {trendSeries.map((series) => (
          <span key={series.label}>
            <i style={{ background: series.color }} />
            {series.label}
          </span>
        ))}
        {hasLongSummary && (
          <span className="legacy-trend-summary-label">
            مجموع خرابی و بازیابی طولانی
          </span>
        )}
      </div>

      {trend ? (
        trendGroups.length > 0 ? (
          <div className="legacy-trend-chart">
            <div className="legacy-trend-axis">
              {[4, 3, 2, 1, 0].map((step) => (
                <span key={step}>
                  {Math.round(maxTrend * step / 4).toLocaleString('fa-IR')}
                </span>
              ))}
            </div>
            <div className="legacy-trend-plot">
              {trendGroups.map((group) => (
                <div className="legacy-trend-group" key={group.key}>
                  <div className="legacy-trend-bars">
                    {group.values.map((value, index) => (
                      <span
                        key={index}
                        className="legacy-trend-bar-wrap"
                        title={`${trendSeries[index].label}: ${value.toLocaleString('fa-IR')}`}
                      >
                        <small className="legacy-trend-value">
                          {value.toLocaleString('fa-IR')}
                        </small>
                        <span
                          className="legacy-trend-bar"
                          style={{
                            height: `${value > 0 ? Math.max(2, value / maxTrend * 84) : 0}%`,
                            background: trendSeries[index].color,
                          }}
                        />
                      </span>
                    ))}
                  </div>
                  <small>{group.label}</small>
                  <small className="legacy-trend-date">{group.date}</small>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="dashboard-empty">برای این بازه داده‌ای ثبت نشده است.</div>
        )
      ) : (
        <div className="dashboard-empty">
          {error || (loading ? 'در حال دریافت تاریخچه روند...' : 'داده‌ای برای نمایش وجود ندارد.')}
        </div>
      )}
    </div>
  );
}
