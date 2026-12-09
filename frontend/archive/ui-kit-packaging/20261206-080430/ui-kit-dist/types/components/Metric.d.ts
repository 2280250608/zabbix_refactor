import './Metric.css';
import type { ReactNode } from 'react';
export type MetricTone = 'info' | 'success' | 'danger' | 'warning' | 'neutral';
export interface MetricBreakdownItem {
    label: string;
    value: number;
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
export declare function Metric({ label, value, tone, icon, hint, breakdown, secondary, formatValue, className, }: MetricProps): import("react").JSX.Element;
