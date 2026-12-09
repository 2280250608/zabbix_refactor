import { formatTime } from '../utils/format-time';

export function LastUpdated({ timestamp }: { timestamp?: number }) {
  return (
    <div className="server-time">
      <span className="server-time__icon">◷</span>
      <div>
        <small>آخرین بروزرسانی</small>
        <strong>{timestamp ? formatTime(timestamp) : 'در انتظار داده'}</strong>
      </div>
    </div>
  );
}
