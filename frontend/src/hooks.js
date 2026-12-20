import { useCallback, useEffect, useState } from 'react'

/** Run one server action at a time and keep any problem as a plain message. */
export function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const run = useCallback(async (action) => {
    setBusy(true)
    setError('')
    try {
      return await action()
    } catch (problem) {
      setError(problem.message)
      return null
    } finally {
      setBusy(false)
    }
  }, [])

  return { run, busy, error }
}

/** Load data from the server. With `refreshEvery`, changes made in another window appear by themselves. */
export function useServerData(load, refreshEvery) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    const update = () =>
      load().then((result) => active && setData(result), (problem) => active && setError(problem.message))
    update()
    const timer = refreshEvery && setInterval(update, refreshEvery)
    return () => {
      active = false
      clearInterval(timer)
    }
  }, [load, refreshEvery])

  return { data, setData, error }
}
