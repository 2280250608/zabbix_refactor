import { Icon } from './Icon';
import { RefreshControls } from './RefreshControls';

interface PageHeaderProps {
  title: string;
  subtitle: string;
  showRefresh?: boolean;
  timestamp?: number;
  refreshing?: boolean;
  disabled?: boolean;
  onRefresh?: () => void;
  buttonLabel?: string;
  onMenuClick: () => void;
}

export function PageHeader({
  title,
  subtitle,
  showRefresh = false,
  timestamp,
  refreshing = false,
  disabled = false,
  onRefresh,
  buttonLabel = 'بروزرسانی',
  onMenuClick,
}: PageHeaderProps) {
  return (
    <header className="topbar">
      <div className="topbar__title">
        <button
          className="mobile-menu-button"
          type="button"
          aria-label="باز کردن منو"
          onClick={onMenuClick}
        >
          <Icon name="menu" />
        </button>
        <div>
          <div className="breadcrumb">
            مدیریت ناوگان <span>/</span> {title}
          </div>
          <h1>{title}</h1>
          <p>{subtitle}</p>
        </div>
      </div>

      <div className="topbar__actions">
        {showRefresh && onRefresh && (
          <RefreshControls
            timestamp={timestamp}
            refreshing={refreshing}
            disabled={disabled}
            onRefresh={onRefresh}
            buttonLabel={buttonLabel}
          />
        )}
      </div>
    </header>
  );
}
