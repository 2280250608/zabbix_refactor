import { useCallback, useEffect, useRef, useState } from 'react';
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

  const previousFilterKeyRef = useRef<string | null>(null);
  const hasLoadedRef = useRef(false);

  const reload = useCallback(() => setRevision((value) => value + 1), []);

  const filterParams = Object.keys(params).reduce<
    Record<string, string | number | boolean>
  >((result, key) => {
    if (key !== 'page' && key !== 'page_size') {
      result[key] = params[key];
    }
    return result;
  }, {});

  const filterKey = JSON.stringify([path, filterParams]);

  useEffect(() => {
    let active = true;
    const filtersChanged = previousFilterKeyRef.current !== filterKey;
    previousFilterKeyRef.current = filterKey;

    if (filtersChanged) {
      hasLoadedRef.current = false;
      setRows([]);
      setResponse(null);
      setLastUpdated(undefined);
      setLoading(true);
      setRefreshing(false);
    } else if (hasLoadedRef.current) {
      setRefreshing(true);
    } else {
      setLoading(true);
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
          hasLoadedRef.current = true;
        }
      } catch (err) {
        if (active) {
          if (filtersChanged) {
            setRows([]);
            setResponse(null);
          }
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
  }, [client, path, params, filterKey, revision]);

  return { rows, response, loading, refreshing, error, lastUpdated, reload };
}
