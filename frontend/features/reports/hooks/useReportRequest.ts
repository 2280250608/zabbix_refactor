import { useCallback, useEffect, useState } from 'react';
import type { ApiClient } from '../../../shared/types/api-client';

interface ReportResponse<T> {
  rows: T[];
  [key: string]: unknown;
}

export function useReportRequest<T>(
  client: ApiClient,
  path: string,
  params: Record<string, string | number | boolean>,
) {
  const [rows, setRows] = useState<T[]>([]);
  const [response, setResponse] = useState<ReportResponse<T> | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [lastUpdated, setLastUpdated] = useState<number>();
  const [revision, setRevision] = useState(0);
  const [requestKey, setRequestKey] = useState('');

  const reload = useCallback(() => setRevision((value) => value + 1), []);

  useEffect(() => {
    let active = true;
    const currentKey = JSON.stringify([path, params]);
    const filtersChanged = requestKey !== currentKey;

    if (filtersChanged) {
      setRequestKey(currentKey);
      setRows([]);
      setResponse(null);
      setLastUpdated(undefined);
      setLoading(true);
      setRefreshing(false);
    } else if (lastUpdated === undefined) {
      setLoading(true);
    } else {
      setRefreshing(true);
    }

    setError('');

    const load = async () => {
      try {
        const result = await client.get(path, params) as ReportResponse<T>;

        if (!result || !Array.isArray(result.rows)) {
          throw new Error('ساختار پاسخ گزارش معتبر نیست.');
        }

        if (active) {
          setRows(result.rows);
          setResponse(result);
          setLastUpdated(Math.floor(Date.now() / 1000));
        }
      } catch (err) {
        if (active) {
          setRows([]);
          setResponse(null);
          setError(err instanceof Error ? err.message : 'دریافت گزارش ناموفق بود.');
        }
      } finally {
        if (active) {
          setLoading(false);
          setRefreshing(false);
        }
      }
    };

    void load();

    return () => {
      active = false;
    };
  }, [client, path, params, revision]);

  return { rows, response, loading, refreshing, error, lastUpdated, reload };
}
