import { useState } from "react"
import { Link } from "react-router-dom"
import { api, query } from "../../shared/api"
import { useAction, useResource } from "../../shared/hooks"
import type { Page } from "../../shared/types"
import { Button, ConfirmDialog, Empty, Failure, Field, FilterPanel, PageHeading, Pager, Result, Select, useToast } from "../../shared/ui"
import { useSession } from "../auth/session"
import { OrderCard, orderStatusFilters } from "./shared"
import type { Order } from "./types"

export function CustomerOrders() {
  const { user } = useSession()
  if (!user?.roles.includes("Customer")) return <>
    <PageHeading title="我的訂單"/>
    <Failure message="只有消費者帳號可以查看預訂紀錄。"/>
    <p className="mt-3"><Link className="text-link" to="/account">返回我的帳號</Link></p>
  </>
  return <CustomerOrderList/>
}

function CustomerOrderList() {
  const [status, setStatus] = useState("")
  const [page, setPage] = useState(1)
  const [cancelling, setCancelling] = useState<Order | null>(null)
  const orders = useResource<Page<Order>>(`/orders${query({ scope: "customer", status, page })}`)
  return <>
    <PageHeading title="我的訂單" detail="預訂後請在 10 分鐘內到攤位付款取貨，逾時系統會自動取消並釋出商品。"/>
    <FilterPanel>
      <Field label="訂單狀態"><Select value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}>
        {orderStatusFilters.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}
      </Select></Field>
    </FilterPanel>
    <Result resource={orders}>{data => <>
      {data.items.length ? <div className="order-list">{data.items.map(order => <OrderCard key={order.order_id} order={order} viewer="customer"
        actions={order.status === "Pending" && <Button variant="danger" onClick={() => setCancelling(order)}>取消訂單</Button>}/>)}
      </div> : <Empty title="目前沒有符合條件的訂單。" action={<Link className="text-link" to="/markets">逛逛市集</Link>}/>}
      <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage}/>
    </>}</Result>
    {cancelling && <CancelOrder order={cancelling} scope="customer" close={() => setCancelling(null)}
      done={() => { setCancelling(null); orders.reload() }}/>}
  </>
}

export function CancelOrder({ order, scope, close, done }: {
  order: Order; scope: "customer" | "vendor"; close: () => void; done: () => void
}) {
  const action = useAction()
  const toast = useToast()
  return <ConfirmDialog title="取消訂單" text={`取消訂單 #${order.order_id} 後，商品會回到可售數量。這個動作無法復原。`}
    busy={action.busy} error={action.error} close={() => { close(); if (action.error) done() }}
    confirm={() => void action.run(async () => {
      await api<Order>(`/orders/${order.order_id}/cancel${query({ scope })}`, { method: "POST" })
      toast("訂單已取消")
      done()
    })}/>
}
