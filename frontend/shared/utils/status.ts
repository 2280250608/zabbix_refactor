import type { Status } from '../types/fleet';

const STATUS_LABELS: Record<Status, string> = {
  healthy: 'سالم',
  problem: 'دارای مشکل',
  unknown: 'بدون داده',
  disconnected: 'قطع ارتباط',
  unstable: 'پینگ ناپایدار',
};

export function statusLabel(status?: Status): string {
  return status ? STATUS_LABELS[status] : 'نامشخص';
}
