import { Ban, CircleCheck, Clock3, ShoppingBasket, X } from "lucide-react"
import { type FormEvent, useRef, useState } from "react"
import { Link, useLocation } from "react-router-dom"
import { api, ApiError, query } from "../../shared/api"
import { observe } from "../../shared/behavior"
import { timestampLabel } from "../../shared/dates"
import { formText, useAction, useResource } from "../../shared/hooks"
import { Section } from "../../shared/layout"
import type { Page } from "../../shared/types"
import { Button, Empty, Failure, Field, FilterPanel, Input, Pager, Result, Select, useToast } from "../../shared/ui"
import { useSession } from "../auth/session"
import { cents, clockLabel, fromCents, money } from "./shared"
import type { InventoryFacets, Order, OrderWindow, PublicInventory } from "./types"

interface Basket {
  assignment_id: number
  booth: string
  lines: Record<number, { name: string; price: string; qty: number }>
}

const windowCopy: Record<OrderWindow, { text: string; icon: typeof Clock3 }> = {
  open: { text: "現在開放預訂。送出後請在 10 分鐘內到攤位付款取貨，逾時會自動取消。", icon: ShoppingBasket },
  upcoming: { text: "尚未開賣，營業時段開始後才能預訂。", icon: Clock3 },
  closed: { text: "本場已結束販售，目前無法預訂。", icon: Ban },
}

export function OrderWindowNotice({ window }: { window: OrderWindow }) {
  const { text, icon: Icon } = windowCopy[window]
  return <p className={`order-window order-window--${window}`} role="status"><Icon size={18} aria-hidden="true"/>{text}</p>
}

const emptyFilters = { q: "", vendor_id: "", category_id: "", min_price: "", max_price: "" }

export function MarketInventory({ marketId }: { marketId: number }) {
  const [filters, setFilters] = useState(emptyFilters)
  const [page, setPage] = useState(1)
  const facets = useResource<InventoryFacets>(`/inventory/facets?market_id=${marketId}`)
  const items = useResource<Page<PublicInventory>>(`/inventory${query({ market_id: marketId, ...filters, page })}`)
  const [basket, setBasketState] = useState<Basket | null>(null)
  const [notice, setNotice] = useState("")
  const [placed, setPlaced] = useState<Order | null>(null)
  // One UUID per booking intent: retries reuse it, any change to the basket starts a new intent.
  const token = useRef<string | null>(null)
  const filterForm = useRef<HTMLFormElement>(null)
  const saleWindow = facets.data?.order_window ?? "closed"

  function setBasket(next: Basket | null) {
    token.current = null
    setBasketState(next)
  }

  function add(item: PublicInventory, qty: number) {
    setPlaced(null)
    const booth = `${item.brand_name}・${item.booth_no}`
    const line = { name: item.product_name, price: item.selling_price, qty }
    if (basket && basket.assignment_id !== item.assignment_id) {
      setNotice(`一次預訂只能包含同一攤位的商品，已改為選擇「${booth}」。`)
      setBasket({ assignment_id: item.assignment_id, booth, lines: { [item.product_id]: line } })
      return
    }
    setNotice("")
    setBasket({ assignment_id: item.assignment_id, booth, lines: { ...basket?.lines, [item.product_id]: line } })
  }

  function remove(productId: number) {
    if (!basket) return
    const lines = { ...basket.lines }
    delete lines[productId]
    setBasket(Object.keys(lines).length ? { ...basket, lines } : null)
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setFilters({
      q: formText(form, "q").trim(), vendor_id: formText(form, "vendor_id"), category_id: formText(form, "category_id"),
      min_price: formText(form, "min_price"), max_price: formText(form, "max_price"),
    })
    setPage(1)
  }

  return <Section title="商品與預訂">
    {facets.data && <OrderWindowNotice window={saleWindow}/>}
    <form ref={filterForm} onSubmit={search}>
      <FilterPanel>
        <Field label="商品關鍵字"><Input type="search" name="q" maxLength={100} placeholder="商品、說明或品牌"/></Field>
        <Field label="品牌"><Select name="vendor_id" defaultValue="">
          <option value="">全部品牌</option>
          {facets.data?.brands.map(brand => <option key={brand.vendor_id} value={brand.vendor_id}>{brand.brand_name}</option>)}
        </Select></Field>
        <Field label="分類"><Select name="category_id" defaultValue="">
          <option value="">全部分類</option>
          {facets.data?.categories.map(item => <option key={item.category_id} value={item.category_id}>{item.category_name}</option>)}
        </Select></Field>
        <Field label="最低價"><Input type="number" name="min_price" min={0} step="0.01" inputMode="decimal"/></Field>
        <Field label="最高價"><Input type="number" name="max_price" min={0} step="0.01" inputMode="decimal"/></Field>
        <div className="actions filter-actions">
          <Button type="submit" variant="secondary">篩選商品</Button>
          <Button variant="plain" onClick={() => { filterForm.current?.reset(); setFilters(emptyFilters); setPage(1) }}>清除</Button>
        </div>
      </FilterPanel>
    </form>
    <Result resource={items}>{data => <>
      {data.items.length ? <ul className="product-list" aria-label="商品清單">
        {data.items.map(item => <ProductRow key={`${item.assignment_id}:${item.product_id}`} item={item}
          chosen={basket?.assignment_id === item.assignment_id && item.product_id in basket.lines}
          canOrder={saleWindow === "open" && item.order_window === "open"} onAdd={qty => add(item, qty)}/>)}
      </ul> : <Empty title="目前沒有符合條件的上架商品。"/>}
      <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage}/>
    </>}</Result>
    {notice && <p className="muted mt-3" role="status">{notice}</p>}
    {basket && <OrderBasket basket={basket} token={token} canOrder={saleWindow === "open"} remove={remove}
      done={order => { setBasket(null); setPlaced(order); items.reload() }}/>}
    {placed && <div className="order-success" role="status">
      <strong><CircleCheck size={18} className="inline mr-1" aria-hidden="true"/>預訂成功，訂單編號 #{placed.order_id}</strong>
      <span>請於 {timestampLabel(placed.pickup_deadline)} 前到「{placed.brand_name}・{placed.booth_no}」付款取貨，金額 {money(placed.total_amount)}。</span>
      <Link className="text-link" to="/account/orders">查看我的訂單</Link>
    </div>}
  </Section>
}

function ProductRow({ item, chosen, canOrder, onAdd }: {
  item: PublicInventory; chosen: boolean; canOrder: boolean; onAdd: (qty: number) => void
}) {
  const [qty, setQty] = useState("1")
  const amount = Number(qty)
  const valid = Number.isInteger(amount) && amount >= 1 && amount <= Math.min(item.remaining_qty, 999)
  return <li className={chosen ? "product-row product-row--chosen" : "product-row"}>
    <div>
      <h3>{item.product_name}</h3>
      <p>{item.brand_name}・攤位 {item.booth_no}・{item.category_name}</p>
      <details onToggle={event => {
        if (event.currentTarget.open) {
          observe("view_product", { product_id: item.product_id, market_id: item.market_id, vendor_id: item.vendor_id })
          observe("view_vendor", { vendor_id: item.vendor_id })
        }
      }}><summary className="text-link">商品與攤商資訊</summary>
      {item.description && <p>{item.description}</p>}
      <p>{item.brand_name}・{item.category_name}</p></details>
      <p><span className="product-price">{money(item.selling_price)}</span>　剩 {item.remaining_qty} 件</p>
    </div>
    {canOrder && <div className="product-buy">
      {item.remaining_qty > 0 ? <>
        <Input type="number" aria-label={`${item.product_name} 數量`} min={1} max={Math.min(item.remaining_qty, 999)} step={1}
          value={qty} onChange={event => setQty(event.target.value)}/>
        <Button variant="secondary" disabled={!valid} onClick={() => onAdd(amount)}>{chosen ? "更新數量" : "加入預訂"}</Button>
      </> : <span className="status status--inactive">已售完</span>}
    </div>}
  </li>
}

function OrderBasket({ basket, token, canOrder, remove, done }: {
  basket: Basket; token: { current: string | null }; canOrder: boolean; remove: (productId: number) => void
  done: (order: Order) => void
}) {
  const { user } = useSession()
  const location = useLocation()
  const action = useAction()
  const toast = useToast()
  const lines = Object.entries(basket.lines)
  const total = lines.reduce((sum, [, line]) => sum + cents(line.price) * line.qty, 0)
  const isCustomer = Boolean(user?.roles.includes("Customer"))

  function submit() {
    token.current ??= crypto.randomUUID()
    const request_token = token.current
    void action.run(async () => {
      try {
        const order = await api<Order>("/orders", {
          method: "POST",
          body: {
            assignment_id: basket.assignment_id, request_token,
            items: lines.map(([productId, line]) => ({ product_id: Number(productId), qty: line.qty })),
          },
        })
        toast(`預訂成功，請於 ${clockLabel(order.pickup_deadline)} 前取貨`)
        done(order)
      } catch (error) {
        if (error instanceof ApiError && error.code === "request_token_reused") token.current = null
        throw error
      }
    })
  }

  return <div className="panel order-basket" role="region" aria-label="預訂清單">
    <div className="section-heading"><h3>預訂清單｜{basket.booth}</h3></div>
    <ul>{lines.map(([productId, line]) => <li key={productId}>
      <span>{line.name} × {line.qty}</span>
      <span>{money(fromCents(cents(line.price) * line.qty))}
        <Button variant="plain" aria-label={`移除 ${line.name}`} onClick={() => remove(Number(productId))}><X size={15}/></Button>
      </span>
    </li>)}</ul>
    <p className="order-sum"><span>預估金額</span><span>{money(fromCents(total))}</span></p>
    <Failure message={action.error}/>
    {!user ? <p><Link className="text-link" to="/login" state={{ from: location.pathname }}>登入後預訂</Link></p>
      : !isCustomer ? <p className="muted">請使用消費者帳號預訂。</p>
      : <div className="actions">
        <Button disabled={action.busy || !canOrder} onClick={submit}>{action.busy ? "送出中" : "送出預訂"}</Button>
        <span className="muted">實際金額以送出時的售價為準。</span>
      </div>}
  </div>
}
