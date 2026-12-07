import { Plus, RefreshCw } from "lucide-react"
import { type FormEvent, useEffect, useRef, useState } from "react"
import { api, query } from "../../shared/api"
import { dateRange } from "../../shared/dates"
import { formText, useAction, useResource } from "../../shared/hooks"
import { type MarketStatus, type Page, statusLabel } from "../../shared/types"
import {
  Button, Empty, Failure, Field, FilterPanel, Input, Modal, PageHeading, Pager, Result, Select, Table, useToast,
} from "../../shared/ui"
import { CancelOrder } from "./customer"
import { InventoryStatusBadge, money, OrderCard, orderStatusFilters } from "./shared"
import type { InventoryOptions, ManagedInventory, Order, OrderStatus } from "./types"

type InventoryDialog = { kind: "create" } | { kind: "edit"; row: ManagedInventory } | { kind: "restock"; row: ManagedInventory }

const marketLabel = (status: string) => statusLabel[status as MarketStatus] ?? status
const editable = (row: ManagedInventory) =>
  row.assignment_status === "Active" && row.market_status !== "Finished" && row.market_status !== "Cancelled"

export function VendorInventory() {
  const options = useResource<InventoryOptions>("/inventory/manage/options")
  const [assignment, setAssignment] = useState("")
  const [status, setStatus] = useState("")
  const [page, setPage] = useState(1)
  const [dialog, setDialog] = useState<InventoryDialog | null>(null)
  const rows = useResource<Page<ManagedInventory>>(`/inventory/manage${query({ assignment_id: assignment, status, page })}`)
  const ready = Boolean(options.data?.assignments.length && options.data.products.length)
  return <>
    <PageHeading title="商品與庫存" detail="設定各攤位的實際售價、備貨與販售狀態。可售數量會隨預訂、取消自動更新。"
      action={<Button disabled={!ready} onClick={() => setDialog({ kind: "create" })}><Plus size={18}/>上架商品</Button>}/>
    <Result resource={options}>{data => !data.brand_name
      ? <Empty title="尚未建立攤商品牌資料，請先在攤商工作區完成品牌與商品設定。"/>
      : <>
        {!data.assignments.length && <p className="muted mb-4">目前沒有可上架的攤位分配。核准分配後即可在此上架商品。</p>}
        <FilterPanel>
          <Field label="攤位分配"><Select value={assignment} onChange={event => { setAssignment(event.target.value); setPage(1) }}>
            <option value="">全部攤位</option>
            {data.assignments.map(item => <option key={item.assignment_id} value={item.assignment_id}>
              {item.market_name}・{item.booth_no}</option>)}
          </Select></Field>
          <Field label="販售狀態"><Select value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}>
            <option value="">全部</option><option value="OnSale">販售中</option><option value="OffSale">停售</option>
          </Select></Field>
        </FilterPanel>
        <Result resource={rows}>{page => <>
          {page.items.length ? <Table columns={["市集與攤位", "商品", "售價", "備貨", "可售", "待取貨", "已售出", "狀態", "操作"]}>
            {page.items.map(row => <tr key={`${row.assignment_id}:${row.product_id}`}>
              <td>{row.market_name}<br/><span className="muted">攤位 {row.booth_no}・{marketLabel(row.market_status)}</span></td>
              <td>{row.product_name}</td>
              <td>{money(row.selling_price)}</td>
              <td className="qty-cell">{row.stocked_qty}</td>
              <td className="qty-cell">{row.remaining_qty}</td>
              <td className="qty-cell">{row.pending_qty}</td>
              <td className="qty-cell">{row.completed_qty}</td>
              <td><InventoryStatusBadge status={row.status}/></td>
              <td>{editable(row) ? <div className="actions">
                <Button variant="secondary" onClick={() => setDialog({ kind: "edit", row })}>調整</Button>
                <Button variant="secondary" onClick={() => setDialog({ kind: "restock", row })}>補貨</Button>
              </div> : <span className="muted">{row.assignment_status === "Active" ? "活動已結束" : "分配已取消"}</span>}</td>
            </tr>)}
          </Table> : <Empty title="還沒有符合條件的庫存。"/>}
          <Pager page={page.page} pageSize={page.page_size} total={page.total} onChange={setPage}/>
        </>}</Result>
      </>}</Result>
    {dialog && options.data && <InventoryEditor dialog={dialog} options={options.data} close={() => setDialog(null)}
      done={() => { setDialog(null); rows.reload() }}/>}
  </>
}

function InventoryEditor({ dialog, options, close, done }: {
  dialog: InventoryDialog; options: InventoryOptions; close: () => void; done: () => void
}) {
  const action = useAction()
  const toast = useToast()
  const [price, setPrice] = useState(dialog.kind === "create" ? options.products[0]?.base_price ?? "" : dialog.row.selling_price)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void action.run(async () => {
      if (dialog.kind === "restock") {
        await api(`/inventory/${dialog.row.assignment_id}/${dialog.row.product_id}/restock`, {
          method: "POST", body: { qty: Number(formText(form, "qty")) },
        })
        toast("已補貨")
      } else {
        const assignmentId = dialog.kind === "create" ? formText(form, "assignment_id") : dialog.row.assignment_id
        const productId = dialog.kind === "create" ? formText(form, "product_id") : dialog.row.product_id
        await api(`/inventory/${assignmentId}/${productId}`, {
          method: "PUT",
          body: {
            selling_price: formText(form, "selling_price"), status: formText(form, "status"),
            ...(dialog.kind === "create" ? { stocked_qty: Number(formText(form, "stocked_qty")) } : {}),
          },
        })
        toast(dialog.kind === "create" ? "商品已上架" : "庫存設定已更新")
      }
      done()
    })
  }

  const title = { create: "上架商品", edit: "調整售價與狀態", restock: "補貨" }[dialog.kind]
  return <Modal title={title} close={close} busy={action.busy}>
    <form className="form-stack" onSubmit={submit}>
      {dialog.kind !== "create" && <p className="muted">{dialog.row.product_name}・{dialog.row.market_name} 攤位 {dialog.row.booth_no}
        {dialog.kind === "restock" && `｜目前備貨 ${dialog.row.stocked_qty}、可售 ${dialog.row.remaining_qty}`}</p>}
      {dialog.kind === "create" && <>
        <Field label="攤位分配"><Select name="assignment_id" required>
          {options.assignments.map(item => <option key={item.assignment_id} value={item.assignment_id}>
            {item.market_name}・攤位 {item.booth_no}（{dateRange(item.start_date, item.end_date)}）</option>)}
        </Select></Field>
        <Field label="商品"><Select name="product_id" required onChange={event => {
          const product = options.products.find(item => String(item.product_id) === event.target.value)
          if (product) setPrice(product.base_price)
        }}>
          {options.products.map(item => <option key={item.product_id} value={item.product_id}>{item.product_name}（{item.category_name}）</option>)}
        </Select></Field>
        <Field label="備貨量" hint="上架後的數量變更請使用補貨。"><Input type="number" name="stocked_qty" min={0} max={1000000} step={1} required defaultValue={10}/></Field>
      </>}
      {dialog.kind === "restock"
        ? <Field label="補貨數量"><Input type="number" name="qty" min={1} max={1000000} step={1} required defaultValue={1}/></Field>
        : <div className="form-grid">
          <Field label="實際售價" hint="既有訂單保留下單時的價格。"><Input type="number" name="selling_price" min={0} max={99999999.99} step="0.01" required
            value={price} onChange={event => setPrice(event.target.value)}/></Field>
          <Field label="販售狀態"><Select name="status" defaultValue={dialog.kind === "edit" ? dialog.row.status : "OnSale"}>
            <option value="OnSale">販售中</option><option value="OffSale">停售</option>
          </Select></Field>
        </div>}
      <Failure message={action.error}/>
      <div className="actions justify-end">
        <Button variant="secondary" disabled={action.busy} onClick={close}>返回</Button>
        <Button type="submit" disabled={action.busy}>{action.busy ? "儲存中" : title}</Button>
      </div>
    </form>
  </Modal>
}

export function VendorOrders() {
  const options = useResource<InventoryOptions>("/inventory/manage/options")
  const [status, setStatus] = useState<OrderStatus | "">("Pending")
  const [assignment, setAssignment] = useState("")
  const [page, setPage] = useState(1)
  const [completing, setCompleting] = useState<Order | null>(null)
  const [cancelling, setCancelling] = useState<Order | null>(null)
  const orders = useResource<Page<Order>>(`/orders${query({ scope: "vendor", status, assignment_id: assignment, page })}`)
  const reload = useRef(orders.reload)
  reload.current = orders.reload
  useEffect(() => {
    const timer = setInterval(() => reload.current(), 30_000)
    return () => clearInterval(timer)
  }, [])
  return <>
    <PageHeading title="攤位訂單" detail="顧客到攤位付款後，請在下單 10 分鐘內確認取貨。逾時訂單會自動取消並回補庫存。"
      action={<Button variant="secondary" onClick={orders.reload}><RefreshCw size={17}/>重新整理</Button>}/>
    <FilterPanel>
      <div className="actions" role="group" aria-label="訂單狀態">
        {orderStatusFilters.map(item => <Button key={item.value} variant={status === item.value ? "primary" : "secondary"}
          aria-pressed={status === item.value} onClick={() => { setStatus(item.value); setPage(1) }}>{item.label}</Button>)}
      </div>
      {options.data && options.data.assignments.length > 1 && <Field label="攤位分配">
        <Select value={assignment} onChange={event => { setAssignment(event.target.value); setPage(1) }}>
          <option value="">全部攤位</option>
          {options.data.assignments.map(item => <option key={item.assignment_id} value={item.assignment_id}>{item.market_name}・{item.booth_no}</option>)}
        </Select>
      </Field>}
    </FilterPanel>
    <Result resource={orders}>{data => <>
      {data.items.length ? <div className="order-list">{data.items.map(order => <OrderCard key={order.order_id} order={order} viewer="vendor"
        actions={order.status === "Pending" && <>
          <Button disabled={order.is_overdue} onClick={() => setCompleting(order)}>確認取貨</Button>
          <Button variant="danger" onClick={() => setCancelling(order)}>取消訂單</Button>
        </>}/>)}
      </div> : <Empty title="目前沒有符合條件的訂單。"/>}
      <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage}/>
    </>}</Result>
    {completing && <CompleteOrder order={completing} close={() => setCompleting(null)}
      done={() => { setCompleting(null); orders.reload() }}/>}
    {cancelling && <CancelOrder order={cancelling} scope="vendor" close={() => setCancelling(null)}
      done={() => { setCancelling(null); orders.reload() }}/>}
  </>
}

function CompleteOrder({ order, close, done }: { order: Order; close: () => void; done: () => void }) {
  const action = useAction()
  const toast = useToast()
  return <Modal title="確認取貨" close={() => { close(); if (action.error) done() }} busy={action.busy}>
    <p className="muted mb-4">確認 {order.customer_name} 已付款 {money(order.total_amount)}，並取走訂單 #{order.order_id} 的商品？</p>
    <Failure message={action.error}/>
    <div className="actions justify-end mt-5">
      <Button variant="secondary" disabled={action.busy} onClick={() => { close(); if (action.error) done() }}>返回</Button>
      <Button disabled={action.busy} onClick={() => void action.run(async () => {
        await api<Order>(`/orders/${order.order_id}/complete`, { method: "POST" })
        toast("已確認取貨")
        done()
      })}>{action.busy ? "處理中" : "確認已取貨"}</Button>
    </div>
  </Modal>
}
