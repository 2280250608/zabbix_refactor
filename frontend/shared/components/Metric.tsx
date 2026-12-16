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
