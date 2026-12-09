import './StatusBadge.css';
export type BadgeTone = 'success' | 'danger' | 'warning' | 'neutral';
export interface StatusBadgeProps {
    label: string;
    tone?: BadgeTone;
}
export declare function StatusBadge({ label, tone }: StatusBadgeProps): import("react").JSX.Element;
