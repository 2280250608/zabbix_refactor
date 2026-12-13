import type { Status, Vehicle } from '../types/fleet';

export function normalizeStatus(value: unknown): Status {
  const statuses: Status[] = [
    'healthy', 'problem', 'unknown', 'disconnected', 'unstable',
  ];
  return statuses.includes(value as Status) ? value as Status : 'unknown';
}

export function isPingUnstable(vehicle: Pick<Vehicle, 'equipment'>): boolean {
  return normalizeStatus(
    vehicle.equipment.router?.checks?.ping?.status
  ) === 'unstable';
}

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
