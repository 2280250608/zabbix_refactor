import type { FailureTrendResponse } from '../types/failure-trend';

export interface FailureTrendApiClient {
  get(path: string): Promise<unknown>;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isFailureTrendResponse(value: unknown): value is FailureTrendResponse {
  if (!isRecord(value) || !Array.isArray(value.days)) {
    return false;
  }

  return value.days.every((day: unknown) =>
    isRecord(day) &&
    typeof day.date === 'string' &&
    typeof day.failures === 'number' &&
    typeof day.recoveries === 'number'
  );
}

export async function fetchFailureTrend(
  client: FailureTrendApiClient
): Promise<FailureTrendResponse> {
  const response = await client.get('/api/failure-trend');

  if (!isFailureTrendResponse(response)) {
    throw new Error('ساختار پاسخ گزارش روند معتبر نیست.');
  }

  return response;
}
