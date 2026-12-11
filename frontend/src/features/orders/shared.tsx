import type { ReactNode } from "react"
import { timestampLabel } from "../../shared/dates"
import { Table } from "../../shared/ui"
import type { InventoryStatus, Order, OrderStatus } from "./types"
import "./orders.css"

/** Money arrives as a decimal string ("1234.50"); keep it exact and add separators. */
export function money(value: string): string {
  const [whole, fraction = "00"] = value.split(".")
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",")
  return `NT$ ${grouped}${fraction === "00" ? "" : `.${fraction.padEnd(2, "0")}`}`
}

/** Cents as an integer, so a price preview never goes through floating point. */
export function cents(value: string): number {
  const [whole, fraction = ""] = value.split(".")
  return Number(whole) * 100 + Number(fraction.padEnd(2, "0").slice(0, 2))
}

export function fromCents(value: number): string {
  return `${Math.floor(value / 100)}.${String(value % 100).padStart(2, "0")}`
}

export const orderStatusLabel: Record<OrderStatus, string> = {
  Pending: "待取貨",
  Completed: "已完成",
  Cancelled: "已取消",
}

const orderStatusClass: Record<OrderStatus, string> = {
  Pending: "status--applying",
  Completed: "status--active",
  Cancelled: "status--cancelled",
}

export function OrderStatusBadge({ order }: { order: Pick<Order, "status" | "is_overdue"> }) {
  if (order.status === "Pending" && order.is_overdue) return <span className="status status--cancelled">已逾期</span>
  return <span className={`status ${orderStatusClass[order.status]}`}>{orderStatusLabel[order.status]}</span>
}

export function InventoryStatusBadge({ status }: { status: InventoryStatus }) {
  return <span className={`status ${status === "OnSale" ? "status--active" : "status--inactive"}`}>
    {status === "OnSale" ? "販售中" : "停售"}
  </span>
}

export function clockLabel(iso: string): string {
  return timestampLabel(iso).slice(11)
}

export function PickupNote({ order }: { order: Order }) {
  if (order.status === "Completed" && order.completed_time) return <p className="muted">{timestampLabel(order.completed_time)} 完成取貨</p>
  if (order.status === "Cancelled" && order.cancelled_time) return <p className="muted">{timestampLabel(order.cancelled_time)} 取消，庫存已回補</p>
  if (order.is_overdue) return <p className="order-warning">已超過 {clockLabel(order.pickup_deadline)} 的取貨期限，系統會自動取消。</p>
  return <p className="order-deadline">請於 <strong>{clockLabel(order.pickup_deadline)}</strong> 前到攤位付款取貨</p>
}

export function OrderLines({ order }: { order: Order }) {
  return <Table columns={["商品", "單價", "數量", "小計"]}>
    {order.items.map(item => <tr key={item.product_id}>
      <td>{item.product_name}</td><td>{money(item.unit_price)}</td><td>{item.qty}</td><td>{money(item.subtotal)}</td>
    </tr>)}
    <tr className="order-total"><td colSpan={3}>總金額</td><td>{money(order.total_amount)}</td></tr>
  </Table>
}

export function OrderCard({ order, viewer, actions }: { order: Order; viewer: "customer" | "vendor"; actions?: ReactNode }) {
  return <article className="panel order-card" aria-label={`訂單 #${order.order_id}`}>
    <div className="order-card-heading">
      <h2>訂單 #{order.order_id}</h2>
      <OrderStatusBadge order={order}/>
    </div>
    <p className="order-card-meta">
      {viewer === "customer" ? `${order.market_name}・${order.brand_name}・攤位 ${order.booth_no}` : `${order.customer_name}・${order.market_name}・攤位 ${order.booth_no}`}
      ・{timestampLabel(order.order_time)} 下單
    </p>
    <PickupNote order={order}/>
    <OrderLines order={order}/>
    {actions && <div className="actions">{actions}</div>}
  </article>
}

export const orderStatusFilters: { value: OrderStatus | ""; label: string }[] = [
  { value: "", label: "全部" },
  { value: "Pending", label: "待取貨" },
  { value: "Completed", label: "已完成" },
  { value: "Cancelled", label: "已取消" },
]
