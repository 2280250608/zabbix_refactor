import './Icon.css';

export type IconName =
  | 'dashboard'
  | 'vehicles'
  | 'alerts'
  | 'history'
  | 'startup'
  | 'fleet'
  | 'menu'
  | 'refresh'
  | 'search'
  | 'plus';

export interface IconProps {
  name: IconName;
  glyph?: string;
  className?: string;
}

const ICONS: Record<IconName, string> = {
  dashboard: '▦',
  vehicles: '▣',
  alerts: '◉',
  history: '◷',
  startup: '↻',
  fleet: 'F',
  menu: '☰',
  refresh: '↻',
  search: '⌕',
  plus: '+',
};

export function Icon({ name, glyph, className }: IconProps) {
  const classes = ['ui-icon', className].filter(Boolean).join(' ');

  return (
    <span className={classes} aria-hidden="true">
      {glyph ?? ICONS[name]}
    </span>
  );
}
