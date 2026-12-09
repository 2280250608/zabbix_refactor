import './Icon.css';
export type IconName = 'dashboard' | 'vehicles' | 'alerts' | 'history' | 'startup' | 'fleet' | 'menu' | 'refresh' | 'search' | 'plus';
export interface IconProps {
    name: IconName;
    glyph?: string;
    className?: string;
}
export declare function Icon({ name, glyph, className }: IconProps): import("react").JSX.Element;
