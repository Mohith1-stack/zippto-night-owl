import { useCallback, useEffect, useState } from 'react';
import axios from 'axios';
import { extractApiError } from '../services/api';

export interface AsyncState<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
  refetch: () => void;
}

export function useApiQuery<T>(
  fetcher: (signal: AbortSignal) => Promise<T>,
  enabled = true,
): AsyncState<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState<boolean>(enabled);
  const [error, setError] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState<number>(0);

  const refetch = useCallback(() => {
    setReloadToken((n) => n + 1);
  }, []);

  useEffect(() => {
    if (!enabled) {
      return undefined;
    }
    const controller = new AbortController();
    let mounted = true;

    async function run() {
      setLoading(true);
      setError(null);
      try {
        const result = await fetcher(controller.signal);
        if (mounted) {
          setData(result);
        }
      } catch (err) {
        if (mounted && !axios.isCancel(err)) {
          setError(extractApiError(err));
        }
      } finally {
        if (mounted) {
          setLoading(false);
        }
      }
    }

    void run();
    return () => {
      mounted = false;
      controller.abort();
    };
  }, [fetcher, enabled, reloadToken]);

  return { data, loading: enabled ? loading : false, error, refetch };
}
