export type InventoryStatus = "OnSale" | "OffSale"
export type OrderStatus = "Pending" | "Completed" | "Cancelled"
export type OrderWindow = "open" | "upcoming" | "closed"
export type OrderScope = "customer" | "vendor"

export interface PublicInventory {
  assignment_id: number
  product_id: number
  product_name: string
  description: string | null
  category_id: number
  category_name: string
  vendor_id: number
  brand_name: string
  booth_no: string
  market_id: number
  market_name: string
  selling_price: string
  remaining_qty: number
  order_window: OrderWindow
}

export interface InventoryFacets {
  brands: { vendor_id: number; brand_name: string }[]
  categories: { category_id: number; category_name: string }[]
  order_window: OrderWindow | null
}

export interface ManagedInventory {
  assignment_id: number
  product_id: number
  product_name: string
  product_status: string
  market_id: number
  market_name: string
  market_status: string
  booth_no: string
  assignment_status: string
  stocked_qty: number
  remaining_qty: number
  pending_qty: number
  completed_qty: number
  selling_price: string
  status: InventoryStatus
}

export interface AssignmentOption {
  assignment_id: number
  market_id: number
  market_name: string
  market_status: string
  start_date: string
  end_date: string
  booth_no: string
}

export interface InventoryOptions {
  brand_name: string | null
  assignments: AssignmentOption[]
  products: { product_id: number; product_name: string; category_name: string; base_price: string }[]
}

export interface OrderItem {
  product_id: number
  product_name: string
  unit_price: string
  qty: number
  subtotal: string
}

export interface Order {
  order_id: number
  status: OrderStatus
  order_time: string
  pickup_deadline: string
  is_overdue: boolean
  completed_time: string | null
  cancelled_time: string | null
  total_amount: string
  request_token: string
  assignment_id: number
  market_id: number
  market_name: string
  booth_no: string
  brand_name: string
  customer_name: string
  items: OrderItem[]
}
