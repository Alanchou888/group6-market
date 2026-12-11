import { observeRead } from "./behavior"

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code: string,
    public readonly details: { field: string; message: string }[] = [],
  ) {
    super(message)
  }
}

export const SESSION_EXPIRED_EVENT = "market-session-expired"

export async function api<T>(
  path: string,
  options: { method?: string; body?: unknown; signal?: AbortSignal; trackRead?: boolean } = {},
): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    method: options.method ?? "GET",
    credentials: "same-origin",
    signal: options.signal,
    headers: options.body === undefined ? undefined : { "Content-Type": "application/json" },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  })
  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    const checkingSession = path === "/users/me" && (options.method ?? "GET") === "GET"
    if (!checkingSession && response.status === 401 && payload?.error?.code === "authentication_required") {
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
    }
    throw new ApiError(
      payload?.error?.message ?? "暫時無法完成操作，請稍後再試。",
      response.status,
      payload?.error?.code ?? "request_failed",
      payload?.error?.details,
    )
  }
  if (response.status === 204) return undefined as T
  const result = await response.json()
  if (options.trackRead && (options.method ?? "GET") === "GET" && !options.signal?.aborted) observeRead(path, result)
  return result
}

export function query(values: Record<string, string | number | boolean | undefined | null>): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(values)) {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value))
  }
  return params.size ? `?${params}` : ""
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const item = error.details.find(({ message }) => message.startsWith("Value error, "))
    return item ? item.message.replace("Value error, ", "") : error.message
  }
  return "連線中斷，請再試一次。"
}
