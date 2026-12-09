import './DataGrid.css';
import type { ReactNode } from 'react';
export interface DataGridProps {
    children: ReactNode;
    hasActiveFilters: boolean;
    onClearFilters: () => void;
    clearFiltersLabel?: string;
    direction?: 'ltr' | 'rtl';
}
export declare function DataGrid({ children, hasActiveFilters, onClearFilters, clearFiltersLabel, direction, }: DataGridProps): import("react").JSX.Element;
