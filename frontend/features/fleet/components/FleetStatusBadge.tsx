import type { Status } from '../../../shared/types/fleet';
import { statusLabel } from '../../../shared/utils/status';
import { StatusBadge } from '../../../shared/components/StatusBadge';
import type { BadgeTone } from '../../../shared/components/StatusBadge';

const STATUS_TONES: Record<Status, BadgeTone> = {
  healthy: 'success',
  problem: 'danger',
  unknown: 'neutral',
  disconnected: 'warning',
  unstable: 'warning',
};

export function FleetStatusBadge({ status }: { status?: Status }) {
  const value = status || 'unknown';

  return (
    <StatusBadge
      label={statusLabel(value)}
      tone={STATUS_TONES[value]}
    />
  );
}
