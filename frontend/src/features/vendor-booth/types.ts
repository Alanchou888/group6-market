import type { ActiveStatus, MarketStatus } from "../../shared/types"

export type BoothStatus = "Open" | "Closed"
export type ApplicationStatus = "Pending" | "Approved" | "Waitlisted" | "Rejected" | "Cancelled"
export type AssignmentStatus = "Active" | "Cancelled"

export interface VendorPublic {
  vendor_id: number
  brand_name: string
  description: string | null
  status: ActiveStatus
}

export interface VendorProfile extends VendorPublic {
  user_id: number
  phone: string
}

export interface Category {
  category_id: number
  category_name: string
}

export interface Product {
  product_id: number
  vendor_id: number
  brand_name: string
  category_id: number
  category_name: string
  product_name: string
  description: string | null
  base_price: string
  status: ActiveStatus
}

export interface Booth {
  booth_id: number
  market_id: number
  booth_no: string
  area: string | null
  rental_fee: string
  status: BoothStatus
  active_assignment_id: number | null
  assigned_vendor_id: number | null
  assigned_brand_name: string | null
}

export interface Application {
  application_id: number
  vendor_id: number
  brand_name: string
  market_id: number
  market_name: string
  market_status: MarketStatus
  application_start: string
  application_end: string
  apply_time: string
  application_note: string | null
  status: ApplicationStatus
  active_assignment_id: number | null
  active_booth_id: number | null
  active_booth_no: string | null
}

export interface Assignment {
  assignment_id: number
  application_id: number
  booth_id: number
  booth_no: string
  area: string | null
  rental_fee: string
  market_id: number
  market_name: string
  vendor_id: number
  brand_name: string
  assigned_time: string
  status: AssignmentStatus
}

export const applicationLabel: Record<ApplicationStatus, string> = {
  Pending: "待審核", Approved: "已通過", Waitlisted: "候補中", Rejected: "未通過", Cancelled: "已撤回／退出",
}
export const boothLabel: Record<BoothStatus, string> = { Open: "開放", Closed: "關閉" }
export const assignmentLabel: Record<AssignmentStatus, string> = { Active: "生效中", Cancelled: "已取消" }
