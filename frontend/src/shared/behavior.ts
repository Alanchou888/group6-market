type Action = "search_market" | "view_market" | "search_product" | "view_product" | "view_vendor"
const observations = new Map<string, number>()

export function observe(action: Action, fields: Record<string, unknown>) {
  const key = JSON.stringify([action, fields])
  const now = Date.now()
  if (now - (observations.get(key) ?? 0) < 2000) return
  observations.set(key, now)
  if (observations.size > 100) observations.delete(observations.keys().next().value!)
  let session = sessionStorage.getItem("market-behavior-session")
  if (!session) {
    session = crypto.randomUUID()
    sessionStorage.setItem("market-behavior-session", session)
  }
  void fetch("/api/v1/behavior/events", {
    method: "POST", credentials: "same-origin", keepalive: true,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ event_id: crypto.randomUUID(), session_id: session, action, ...fields }),
  }).catch(() => undefined)
}

export function observeRead(path: string, result: unknown) {
  if (/^\/(organizer|vendor|staff|account)(\/|$)/.test(location.pathname)) return
  const url = new URL(path, location.origin)
  const route = url.pathname
  const fields: Record<string, unknown> = {}
  let action: Action
  if (route === "/markets" || route === "/inventory" || route === "/products") {
    if (url.searchParams.has("internal") || url.searchParams.has("date_from") && !location.pathname.startsWith("/markets")) return
    action = route === "/markets" ? "search_market" : "search_product"
    fields.keyword = url.searchParams.get("q") ?? ""
    fields.result_count = (result as { total: number }).total
    for (const name of ["market_id", "vendor_id", "category_id"]) {
      const value = url.searchParams.get(name)
      if (value) fields[name] = Number(value)
    }
    fields.filters = Object.fromEntries(["status", "date_from", "date_to", "min_price", "max_price"]
      .filter(name => url.searchParams.has(name)).map(name => [name, url.searchParams.get(name)]))
  } else {
    const match = route.match(/^\/(markets|products|vendors)\/(\d+)$/)
    if (!match) return
    action = match[1] === "markets" ? "view_market" : match[1] === "products" ? "view_product" : "view_vendor"
    fields[match[1] === "markets" ? "market_id" : match[1] === "products" ? "product_id" : "vendor_id"] = Number(match[2])
  }
  observe(action, fields)
}
