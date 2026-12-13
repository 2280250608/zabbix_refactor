export interface VehicleOption {
  value: string;
  label: string;
}

export function dateToTehranTimestamp(date: string, end = false): string {
  if (!date) return '';
  const suffix = end ? 'T23:59:59+03:30' : 'T00:00:00+03:30';
  const timestamp = Math.floor(new Date(`${date}${suffix}`).getTime() / 1000);
  return Number.isFinite(timestamp) ? String(timestamp) : '';
}

export function dateToLocalDateTime(date: string, end = false): string {
  if (!date) return '';
  return `${date} ${end ? '23:59:59' : '00:00:00'}`;
}
