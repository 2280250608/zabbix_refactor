import './Metric.css';
import type { ReactNode } from 'react';

export type MetricTone =
  | 'info'
  | 'success'
  | 'danger'
  | 'warning'
  | 'neutral';

export interface MetricBreakdownItem {
  label: string;
  value: number;
  color?: string;
}

export interface MetricVehicleCodeGroup {
  codes: string[];
  color: string;
}

export interface MetricProps {
  label: string;
  value: number;
  tone: MetricTone;
  icon: ReactNode;
  hint?: string;
  breakdown?: MetricBreakdownItem[];
  secondary?: MetricBreakdownItem;
  formatValue?: (value: number) => string;
  className?: string;
  vehicleCodes?: string[];
  vehicleCodeGroups?: MetricVehicleCodeGroup[];
  onVehicleCodeClick?: (code: string) => void;
}

export function Metric({
  label,
  value,
  tone,
  icon,
  hint,
  breakdown,
  secondary,
  formatValue = String,
  className,
  vehicleCodes,
  vehicleCodeGroups,
  onVehicleCodeClick,
}: MetricProps) {
  const classes = [
    'metric-card',
    `metric-card--${tone}`,
    className,
  ].filter(Boolean).join(' ');


  return (
    <article
      className={classes}
    >
      {vehicleCodes && vehicleCodes.length > 0 && (
        <div
          className="metric-card__vehicle-overlay"
          aria-label={`کد خودروها: ${vehicleCodes.length}`}
          dir="rtl"
        >
          <strong>کد خودروها ({vehicleCodes.length.toLocaleString('fa-IR')})</strong>
          <div className="metric-card__vehicle-codes" dir="ltr">
            {vehicleCodeGroups?.length
              ? vehicleCodeGroups.flatMap((group) =>
                  group.codes.map((code) => (
                    <button
                      key={code}
                      type="button"
                      className="metric-card__vehicle-code"
                      style={{ color: group.color, backgroundColor: `${group.color}20` }}
                      onClick={() => onVehicleCodeClick?.(code)}
                      disabled={!onVehicleCodeClick}
                    >
                      {code}
                    </button>
                  )),
                )
              : vehicleCodes.map((code) => (
                  <button
                    key={code}
                    type="button"
                    className="metric-card__vehicle-code"
                    onClick={() => onVehicleCodeClick?.(code)}
                    disabled={!onVehicleCodeClick}
                  >
                    {code}
                  </button>
                ))}
          </div>
        </div>
      )}
      <div className="metric-card__top">
        <span>{label}</span>
        <span className="metric-card__icon">{icon}</span>
      </div>

      <strong className="metric-card__value" dir="ltr">
        {formatValue(value)}
      </strong>

      <div className="metric-card__details">
        {secondary && secondary.value > 0 && (
          <div className="metric-card__secondary">
            <span>{secondary.label}</span>
            <b>{formatValue(secondary.value)}</b>
          </div>
        )}

        {breakdown?.length ? (
          <div className="metric-card__breakdown">
            {breakdown.map((item) => (
              <span key={item.label} style={item.color ? { color: item.color } : undefined}>
                {item.label}: <b>{formatValue(item.value)}</b>
              </span>
            ))}
          </div>
        ) : hint ? (
          <span className="metric-card__hint">{hint}</span>
        ) : null}
      </div>
    </article>
  );
}
