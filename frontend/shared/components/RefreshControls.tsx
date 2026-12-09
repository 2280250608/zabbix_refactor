import { Icon } from './Icon';
import { formatTime } from '../utils/format-time';

interface RefreshControlsProps {
  timestamp?: number;
  refreshing: boolean;
  disabled?: boolean;
  onRefresh: () => void;
  buttonLabel: string;
}

export function RefreshControls({
  timestamp,
  refreshing,
  disabled = false,
  onRefresh,
  buttonLabel,
}: RefreshControlsProps) {
  return (
    <div className="refresh-actions">
      <div className="server-time">
        <span className="server-time__icon">◷</span>
        <div>
          <small>آخرین بروزرسانی</small>
          <strong>{timestamp ? formatTime(timestamp) : 'در انتظار داده'}</strong>
        </div>
      </div>
      <button
        type="button"
        className="button button--primary"
        onClick={onRefresh}
        disabled={refreshing || disabled}
      >
        <Icon name="refresh" />
        {refreshing ? 'در حال دریافت' : buttonLabel}
      </button>
    </div>
  );
}
