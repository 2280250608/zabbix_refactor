import { useEffect, useState } from 'react';
import {
  fetchFailureTrend,
  type FailureTrendApiClient,
} from '../services/failure-trend-service';
import type { FailureTrendResponse } from '../types/failure-trend';

interface FailureTrendState {
  data: FailureTrendResponse | null;
  loading: boolean;
  error: string;
}

export function useFailureTrend(
  client: FailureTrendApiClient
): FailureTrendState {
  const [data, setData] = useState<FailureTrendResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');

    fetchFailureTrend(client)
      .then((result) => {
        if (active) setData(result);
      })
      .catch((reason: unknown) => {
        if (!active) return;
        setError(
          reason instanceof Error
            ? reason.message
            : 'دریافت روند ناموفق بود'
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [client]);

  return { data, loading, error };
}
