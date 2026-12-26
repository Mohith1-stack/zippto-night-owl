import { useCallback, useEffect, useState } from 'react'
import { extractApiError, fetchHealth } from '../services/api'
import type { HealthStatus } from '../types/analytics'

export function useHealthCheck() {
  const [health, setHealth] = useState<HealthStatus | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await fetchHealth()
      setHealth(data)
    } catch (err) {
      setError(extractApiError(err))
      setHealth(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    fetchHealth()
      .then((data) => {
        if (active) {
          setHealth(data)
          setError(null)
        }
      })
      .catch((err) => {
        if (active) {
          setError(extractApiError(err))
          setHealth(null)
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  return { health, loading, error, refresh }
}
