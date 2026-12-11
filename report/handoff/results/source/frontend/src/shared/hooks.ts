import { useEffect, useRef, useState } from "react"
import { api, errorMessage } from "./api"

export interface Resource<T> {
  data?: T
  error?: string
  pending: boolean
  reload: () => void
}

export function useResource<T>(path: string | null): Resource<T> {
  const [revision, setRevision] = useState(0)
  const observedPath = useRef<string | null>(null)
  const [result, setResult] = useState<{ key: string; data?: T; error?: string }>()
  const key = `${path}:${revision}`
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    api<T>(path, { signal: controller.signal, trackRead: observedPath.current !== path })
      .then(data => {
        if (!controller.signal.aborted) {
          observedPath.current = path
          setResult({ key, data })
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setResult({ key, error: errorMessage(error) })
      })
    return () => controller.abort()
  }, [key, path])
  const current = result?.key === key ? result : undefined
  return {
    data: current?.data, error: current?.error, pending: Boolean(path && !current),
    reload: () => setRevision(number => number + 1),
  }
}

export function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError("")
    try {
      await action()
    } catch (error) {
      setError(errorMessage(error))
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, run }
}

export function formText(form: FormData, key: string): string {
  return String(form.get(key) ?? "")
}
