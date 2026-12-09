import './ColumnFilter.css';
export interface ColumnFilterProps {
    label: string;
    options: string[];
    selected: string[];
    onChange: (values: string[]) => void;
    ariaLabel?: string;
    selectAllLabel?: string;
    clearFilterLabel?: string;
    emptyLabel?: string;
    closeLabel?: string;
    direction?: 'ltr' | 'rtl';
}
export declare function ColumnFilter({ label, options, selected, onChange, ariaLabel, selectAllLabel, clearFilterLabel, emptyLabel, closeLabel, direction, }: ColumnFilterProps): import("react").JSX.Element;
