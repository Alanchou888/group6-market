export const roles = ["Customer", "Vendor", "Staff", "Organizer"] as const
export type Role = (typeof roles)[number]
export type ActiveStatus = "Active" | "Inactive"

export const marketStatuses = ["Planning", "Applying", "Ready", "Ongoing", "Finished", "Cancelled"] as const
export type MarketStatus = (typeof marketStatuses)[number]

export const roleLabel: Record<Role, string> = {
  Customer: "消費者",
  Vendor: "攤商",
  Staff: "工作人員",
  Organizer: "主辦人員",
}

export const statusLabel: Record<MarketStatus | ActiveStatus, string> = {
  Planning: "規劃中",
  Applying: "開放報名",
  Ready: "即將舉辦",
  Ongoing: "舉辦中",
  Finished: "已結束",
  Cancelled: "已取消",
  Active: "啟用",
  Inactive: "停用",
}

export const workspacePath: Record<Role, string> = {
  Customer: "/account",
  Vendor: "/vendor",
  Staff: "/staff",
  Organizer: "/organizer",
}

export interface Page<T> {
  items: T[]
  page: number
  page_size: number
  total: number
}

export interface User {
  user_id: number
  user_name: string
  email: string
  status: ActiveStatus
  roles: Role[]
}

export interface VenueOption {
  venue_id: number
  venue_name: string
}

export interface Venue extends VenueOption {
  postal_code: string | null
  address: string
  status: ActiveStatus
}

export interface Market {
  market_id: number
  venue_id: number
  market_name: string
  description: string | null
  start_date: string
  end_date: string
  application_start: string
  application_end: string
  status: MarketStatus
  venue: Venue
}

export interface EventSession {
  session_id: number
  market_id: number
  session_date: string
  start_time: string
  end_time: string
}

export interface MarketDetail extends Market {
  sessions: EventSession[]
}
