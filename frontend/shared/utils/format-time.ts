export function formatTime(timestamp?: number): string {
  if (!timestamp) return '—';
  return new Intl.DateTimeFormat('fa-IR-u-ca-persian-nu-arabext', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(timestamp * 1000));
}


export function formatDateTime(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—';

  const raw = String(value).trim();
  let date: Date;

  if (typeof value === 'number' || /^\d+$/.test(raw)) {
    date = new Date(Number(value) * 1000);
  } else {
    const dateTimeParts = raw.split(/[ T]/);
    const dateParts = dateTimeParts[0].split('-').map(Number);
    const timeParts = (dateTimeParts[1] || '00:00:00').split(':').map(Number);

    if (
      dateParts.length !== 3 ||
      dateParts.some(Number.isNaN) ||
      timeParts.length < 2 ||
      timeParts.some(Number.isNaN)
    ) {
      date = new Date(raw);
    } else {
      const [year, month, day] = dateParts;
      const [hour, minute, second = 0] = timeParts;

      date = new Date(year, month - 1, day, hour, minute, second);

      if (
        date.getFullYear() !== year ||
        date.getMonth() !== month - 1 ||
        date.getDate() !== day
      ) return '—';
    }
  }

  if (Number.isNaN(date.getTime())) return '—';

  return new Intl.DateTimeFormat('fa-IR-u-ca-persian-nu-arabext', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date);
}

export function formatPersianDate(date?: string): string {
  if (!date) return '—';

  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(date);
  if (!match) return '—';

  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const value = new Date(year, month - 1, day, 12);

  if (
    value.getFullYear() !== year ||
    value.getMonth() !== month - 1 ||
    value.getDate() !== day
  ) {
    return '—';
  }

  return new Intl.DateTimeFormat('fa-IR-u-ca-persian-nu-arabext', {
    month: '2-digit',
    day: '2-digit',
  }).format(value);
}
