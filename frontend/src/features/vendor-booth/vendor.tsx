import { Plus } from "lucide-react"
import { type FormEvent, type ReactNode, useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { ApiError, api, errorMessage, query } from "../../shared/api"
import { timestampLabel } from "../../shared/dates"
import { formText, useAction, useResource } from "../../shared/hooks"
import { Section } from "../../shared/layout"
import type { Market, Page } from "../../shared/types"
import {
  Button, ConfirmDialog, Empty, Failure, Field, FilterPanel, Input, LinkButton, Loading, Modal, PageHeading, Pager,
  Result, SearchBar, Select, StatusBadge, Table, TextArea, useToast,
} from "../../shared/ui"
import type { Application, Assignment, Product, VendorProfile } from "./types"
import { FlowBadge, money, useCategories } from "./ui"

/** 讀取自己的品牌；尚未建檔時回傳 null。 */
function useMyVendor() {
  const [state, setState] = useState<{ vendor?: VendorProfile | null; error?: string }>({})
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    api<VendorProfile>("/vendors/me", { signal: controller.signal })
      .then(vendor => setState({ vendor }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        if (error instanceof ApiError && error.code === "vendor_profile_required") setState({ vendor: null })
        else setState({ error: errorMessage(error) })
      })
    return () => controller.abort()
  }, [revision])
  return { ...state, reload: () => setRevision(value => value + 1) }
}

function RequireBrand({ children }: { children: (vendor: VendorProfile) => ReactNode }) {
  const mine = useMyVendor()
  if (mine.error) return <Failure message={mine.error} onRetry={mine.reload}/>
  if (mine.vendor === undefined) return <Loading/>
  if (mine.vendor === null) return <Empty title="請先建立品牌資料，才能管理商品與申請攤位。" action={<LinkButton to="/vendor">建立品牌</LinkButton>}/>
  return <>{children(mine.vendor)}</>
}

// ------------------------------------------------------------ 品牌資料（工作區首頁）

function BrandForm({ vendor, done }: { vendor: VendorProfile | null; done: (vendor: VendorProfile) => void }) {
  const action = useAction()
  const toast = useToast()
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void action.run(async () => {
      const saved = await api<VendorProfile>(vendor ? "/vendors/me" : "/vendors", {
        method: vendor ? "PUT" : "POST",
        body: {
          brand_name: formText(form, "brand_name"), phone: formText(form, "phone"),
          description: formText(form, "description").trim() || null,
        },
      })
      toast(vendor ? "品牌資料已更新" : "品牌已建立")
      done(saved)
    })
  }
  return <form className="panel form-stack form-wide" onSubmit={submit}>
    <Field label="品牌名稱"><Input name="brand_name" defaultValue={vendor?.brand_name} required maxLength={50}/></Field>
    <Field label="聯絡電話" hint="僅主辦人員可見。"><Input name="phone" type="tel" defaultValue={vendor?.phone} required maxLength={20}
      pattern="[0-9+\-#() ]+"/></Field>
    <Field label="品牌介紹"><TextArea name="description" defaultValue={vendor?.description ?? ""} maxLength={500}/></Field>
    <Failure message={action.error}/>
    <div className="actions"><Button type="submit" disabled={action.busy}>{vendor ? "儲存品牌資料" : "建立品牌"}</Button></div>
  </form>
}

export function VendorHome() {
  const mine = useMyVendor()
  const applications = useResource<Page<Application>>("/applications?mine=true&page_size=1")
  const products = useResource<Page<Product>>("/products?mine=true&page_size=1")
  return <>
    <PageHeading title="攤商工作區" detail="維護品牌、商品，並申請市集攤位。"/>
    {mine.error ? <Failure message={mine.error} onRetry={mine.reload}/> : mine.vendor === undefined ? <Loading/> : <>
      {mine.vendor && <div className="dashboard-grid">
        <article className="dashboard-card panel"><h2>我的商品</h2>
          <Result resource={products}>{data => <p className="stat">{data.total}</p>}</Result>
          <Link className="text-link" to="/vendor/products">管理商品</Link></article>
        <article className="dashboard-card panel"><h2>攤位申請</h2>
          <Result resource={applications}>{data => <p className="stat">{data.total}</p>}</Result>
          <Link className="text-link" to="/vendor/applications">查看申請</Link></article>
      </div>}
      <Section title={mine.vendor ? "品牌資料" : "建立品牌資料"} action={mine.vendor && <StatusBadge status={mine.vendor.status}/>}>
        {mine.vendor === null && <p className="muted mb-4">每個帳號可建立一個品牌，建立後即可上架商品與申請攤位。</p>}
        <BrandForm key={mine.vendor?.vendor_id ?? "new"} vendor={mine.vendor} done={() => mine.reload()}/>
      </Section>
    </>}
  </>
}

// ------------------------------------------------------------ 商品

function ProductDialog({ product, close, done }: { product?: Product; close: () => void; done: () => void }) {
  const categories = useCategories()
  const action = useAction()
  const toast = useToast()
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void action.run(async () => {
      await api(product ? `/products/${product.product_id}` : "/products", {
        method: product ? "PUT" : "POST",
        body: {
          category_id: Number(formText(form, "category_id")), product_name: formText(form, "product_name"),
          base_price: formText(form, "base_price"), description: formText(form, "description").trim() || null,
        },
      })
      toast(product ? "商品已更新" : "商品已新增")
      done()
    })
  }
  return <Modal title={product ? "編輯商品" : "新增商品"} close={close} busy={action.busy}>
    <Result resource={categories}>{list => <form className="form-stack" onSubmit={submit}>
      <Field label="商品名稱"><Input name="product_name" defaultValue={product?.product_name} required maxLength={100}/></Field>
      <Field label="商品分類"><Select name="category_id" defaultValue={product?.category_id ?? ""} required>
        <option value="" disabled>選擇分類</option>
        {list.items.map(item => <option key={item.category_id} value={item.category_id}>{item.category_name}</option>)}
      </Select></Field>
      <Field label="基本售價" hint="實際售價於上架庫存時設定。"><Input name="base_price" type="number" min="0" step="0.01" max="99999999.99"
        defaultValue={product?.base_price} required/></Field>
      <Field label="商品介紹"><TextArea name="description" defaultValue={product?.description ?? ""} maxLength={500}/></Field>
      <Failure message={action.error}/>
      <div className="actions justify-end"><Button variant="secondary" onClick={close} disabled={action.busy}>返回</Button>
        <Button type="submit" disabled={action.busy}>儲存商品</Button></div>
    </form>}</Result>
  </Modal>
}

function ProductStatusDialog({ product, close, done }: { product: Product; close: () => void; done: () => void }) {
  const action = useAction()
  const toast = useToast()
  const next = product.status === "Active" ? "Inactive" : "Active"
  return <ConfirmDialog title={next === "Inactive" ? "停用商品" : "啟用商品"}
    text={next === "Inactive" ? "停用後不會出現在公開商品列表，歷史訂單仍可查詢。" : "啟用後會出現在公開商品列表。"}
    busy={action.busy} error={action.error} close={close} confirm={() => void action.run(async () => {
      await api(`/products/${product.product_id}/status`, { method: "PATCH", body: { status: next } })
      toast(next === "Inactive" ? "商品已停用" : "商品已啟用")
      done()
    })}/>
}

export function VendorProducts() {
  const [q, setQuery] = useState("")
  const [status, setStatus] = useState("")
  const [page, setPage] = useState(1)
  const [editing, setEditing] = useState<Product | "new">()
  const [toggling, setToggling] = useState<Product>()
  const products = useResource<Page<Product>>(`/products${query({ mine: true, q, status, page })}`)
  return <>
    <PageHeading title="商品管理" action={<Button onClick={() => setEditing("new")}><Plus size={18}/>新增商品</Button>}/>
    <RequireBrand>{() => <>
      <FilterPanel>
        <SearchBar placeholder="商品名稱或介紹" value={q} onChange={value => { setQuery(value); setPage(1) }}/>
        <Field label="商品狀態"><Select value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}>
          <option value="">全部</option><option value="Active">啟用</option><option value="Inactive">停用</option>
        </Select></Field>
      </FilterPanel>
      <Result resource={products}>{data => <>
        {data.items.length ? <Table columns={["商品", "分類", "基本售價", "狀態", "操作"]}>{data.items.map(product => <tr key={product.product_id}>
          <td><strong>{product.product_name}</strong>{product.description && <div className="muted">{product.description}</div>}</td>
          <td>{product.category_name}</td><td>{money(product.base_price)}</td><td><StatusBadge status={product.status}/></td>
          <td><div className="row-actions">
            <Button variant="secondary" onClick={() => setEditing(product)}>編輯</Button>
            <Button variant={product.status === "Active" ? "danger" : "secondary"} onClick={() => setToggling(product)}>
              {product.status === "Active" ? "停用" : "啟用"}</Button>
          </div></td>
        </tr>)}</Table> : <Empty title="還沒有商品，先新增第一項商品。"/>}
        <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage}/>
      </>}</Result>
      {editing && <ProductDialog product={editing === "new" ? undefined : editing} close={() => setEditing(undefined)}
        done={() => { setEditing(undefined); products.reload() }}/>}
      {toggling && <ProductStatusDialog product={toggling} close={() => setToggling(undefined)}
        done={() => { setToggling(undefined); products.reload() }}/>}
    </>}</RequireBrand>
  </>
}

// ------------------------------------------------------------ 攤位申請

function ApplyDialog({ market, application, close, done }: {
  market?: Market; application?: Application; close: () => void; done: () => void
}) {
  const action = useAction()
  const toast = useToast()
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const note = formText(new FormData(event.currentTarget), "application_note").trim() || null
    void action.run(async () => {
      if (application) await api(`/applications/${application.application_id}`, { method: "PATCH", body: { application_note: note } })
      else await api("/applications", { method: "POST", body: { market_id: market?.market_id, application_note: note } })
      toast(application ? "申請說明已更新" : "申請已送出")
      done()
    })
  }
  const name = application?.market_name ?? market?.market_name
  return <Modal title={application ? "修改申請說明" : "申請攤位"} close={close} busy={action.busy}>
    <form className="form-stack" onSubmit={submit}>
      <p className="muted">{name}</p>
      <Field label="申請說明" hint="例如販售內容、需要的電源或桌椅。"><TextArea name="application_note" maxLength={500}
        defaultValue={application?.application_note ?? ""}/></Field>
      <Failure message={action.error}/>
      <div className="actions justify-end"><Button variant="secondary" onClick={close} disabled={action.busy}>返回</Button>
        <Button type="submit" disabled={action.busy}>{application ? "儲存說明" : "送出申請"}</Button></div>
    </form>
  </Modal>
}

function WithdrawDialog({ application, close, done }: { application: Application; close: () => void; done: () => void }) {
  const action = useAction()
  const toast = useToast()
  return <ConfirmDialog title="撤回申請" text={`確定撤回「${application.market_name}」的攤位申請？申請期間內可重新送出。`}
    busy={action.busy} error={action.error} close={close} confirm={() => void action.run(async () => {
      await api(`/applications/${application.application_id}/withdraw`, { method: "POST" })
      toast("申請已撤回")
      done()
    })}/>
}

export function VendorApplications() {
  const [page, setPage] = useState(1)
  const [status, setStatus] = useState("")
  const [applying, setApplying] = useState<Market>()
  const [editing, setEditing] = useState<Application>()
  const [withdrawing, setWithdrawing] = useState<Application>()
  const open = useResource<Page<Market>>("/markets?status=Applying&page_size=100")
  const mine = useResource<Page<Application>>(`/applications${query({ mine: true, status, page })}`)
  const reload = () => { open.reload(); mine.reload() }
  return <>
    <PageHeading title="攤位申請" detail="申請開放報名中的市集，並追蹤審核與分配結果。"/>
    <RequireBrand>{() => <>
      <Section title="開放報名的市集"><Result resource={open}>{markets => {
        const applied = new Map(mine.data?.items.map(item => [item.market_id, item]))
        return markets.items.length ? <Table columns={["市集", "申請期間", "操作"]}>{markets.items.map(market => {
          const existing = applied.get(market.market_id)
          const now = Date.now()
          const inWindow = new Date(market.application_start).getTime() <= now && now < new Date(market.application_end).getTime()
          return <tr key={market.market_id}>
            <td><Link className="table-link" to={`/markets/${market.market_id}`}>{market.market_name}</Link></td>
            <td>{timestampLabel(market.application_start)} 至 {timestampLabel(market.application_end)}</td>
            <td>{existing && existing.status !== "Cancelled" ? <FlowBadge kind="application" status={existing.status}/>
              : <Button disabled={!inWindow} onClick={() => setApplying(market)}>{inWindow ? "申請攤位" : "尚未開放"}</Button>}</td>
          </tr>
        })}</Table> : <Empty title="目前沒有開放報名的市集。"/>
      }}</Result></Section>
      <Section title="我的申請" action={<Select aria-label="申請狀態" value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}>
        <option value="">全部狀態</option><option value="Pending">待審核</option><option value="Waitlisted">候補中</option>
        <option value="Approved">已通過</option><option value="Rejected">未通過</option><option value="Cancelled">已撤回／退出</option>
      </Select>}>
        <Result resource={mine}>{data => <>
          {data.items.length ? <Table columns={["市集", "送出時間", "說明", "狀態", "分配攤位", "操作"]}>{data.items.map(item => <tr key={item.application_id}>
            <td>{item.market_name}</td><td>{timestampLabel(item.apply_time)}</td>
            <td>{item.application_note ?? <span className="muted">未填寫</span>}</td>
            <td><FlowBadge kind="application" status={item.status}/></td>
            <td>{item.active_booth_no ?? <span className="muted">—</span>}</td>
            <td>{(item.status === "Pending" || item.status === "Waitlisted") && <div className="row-actions">
              <Button variant="secondary" onClick={() => setEditing(item)}>修改說明</Button>
              <Button variant="danger" onClick={() => setWithdrawing(item)}>撤回</Button>
            </div>}</td>
          </tr>)}</Table> : <Empty title="尚未送出任何申請。"/>}
          <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage}/>
        </>}</Result>
      </Section>
      {applying && <ApplyDialog market={applying} close={() => setApplying(undefined)} done={() => { setApplying(undefined); reload() }}/>}
      {editing && <ApplyDialog application={editing} close={() => setEditing(undefined)} done={() => { setEditing(undefined); reload() }}/>}
      {withdrawing && <WithdrawDialog application={withdrawing} close={() => setWithdrawing(undefined)}
        done={() => { setWithdrawing(undefined); reload() }}/>}
    </>}</RequireBrand>
  </>
}

// ------------------------------------------------------------ 分配結果

export function VendorAssignments() {
  const [page, setPage] = useState(1)
  const assignments = useResource<Page<Assignment>>(`/assignments${query({ mine: true, page })}`)
  return <>
    <PageHeading title="分配結果" detail="主辦人員分配的攤位。取消後保留紀錄，重新分配會出現新的一筆。"/>
    <RequireBrand>{() => <Result resource={assignments}>{data => <>
      {data.items.length ? <Table columns={["市集", "攤位", "區域", "租金", "分配時間", "狀態"]}>{data.items.map(item => <tr key={item.assignment_id}>
        <td><Link className="table-link" to={`/markets/${item.market_id}`}>{item.market_name}</Link></td>
        <td><strong>{item.booth_no}</strong></td><td>{item.area ?? "—"}</td><td>{money(item.rental_fee)}</td>
        <td>{timestampLabel(item.assigned_time)}</td><td><FlowBadge kind="assignment" status={item.status}/></td>
      </tr>)}</Table> : <Empty title="目前還沒有攤位分配。" action={<LinkButton to="/vendor/applications" variant="secondary">查看申請</LinkButton>}/>}
      <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage}/>
    </>}</Result>}</RequireBrand>
  </>
}
