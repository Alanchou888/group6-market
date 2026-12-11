import { Plus } from "lucide-react"
import { type FormEvent, useState } from "react"
import { useSearchParams } from "react-router-dom"
import { api, query } from "../../shared/api"
import { dateRange, timestampLabel } from "../../shared/dates"
import { formText, useAction, useResource } from "../../shared/hooks"
import { Section } from "../../shared/layout"
import { type Market, type Page, statusLabel } from "../../shared/types"
import {
  Button, ConfirmDialog, Empty, Failure, Field, FilterPanel, Input, Modal, PageHeading, Pager, Result,
  SearchBar, Select, StatusBadge, Table, useToast,
} from "../../shared/ui"
import type { Application, ApplicationStatus, Assignment, Booth, Category } from "./types"
import { FlowBadge, money, useCategories } from "./ui"

const tabs = [
  { key: "booths", label: "攤位" },
  { key: "applications", label: "申請審核" },
  { key: "assignments", label: "分配紀錄" },
  { key: "categories", label: "商品分類" },
] as const
type Tab = (typeof tabs)[number]["key"]

export function OrganizerVendors() {
  const [params, setParams] = useSearchParams()
  const marketPage = Math.max(1, Number(params.get("market_page")) || 1)
  const markets = useResource<Page<Market>>(`/markets${query({ internal: true, page_size: 100, page: marketPage })}`)
  const tab = (tabs.find(item => item.key === params.get("tab"))?.key ?? "booths") as Tab
  const selected = params.get("market")
  function update(values: Record<string, string>) {
    setParams(query({ market: selected, tab, market_page: marketPage, ...values }).slice(1), { replace: true })
  }
  return <>
    <PageHeading title="攤商與攤位" detail="依市集管理攤位、審核攤商申請並分配攤位。"/>
    <Result resource={markets}>{list => {
      const fallback = list.items.find(item => item.status === "Applying") ?? list.items[0]
      const market = list.items.find(item => String(item.market_id) === selected) ?? fallback
      return <>
        <FilterPanel>
          <Field label="市集"><Select value={market?.market_id ?? ""} onChange={event => update({ market: event.target.value })}>
            {list.items.map(item => <option key={item.market_id} value={item.market_id}>
              {item.market_name}（{statusLabel[item.status]}）</option>)}
          </Select></Field>
          {market && <p className="muted">{dateRange(market.start_date, market.end_date)}・{market.venue.venue_name}・<StatusBadge status={market.status}/></p>}
        </FilterPanel>
        <div role="group" aria-label="市集分頁"><Pager page={list.page} pageSize={list.page_size} total={list.total}
          onChange={page => update({ market_page: String(page), market: "" })}/></div>
        <div className="tab-list" role="tablist" aria-label="攤商與攤位管理">
          {tabs.map(item => <button key={item.key} type="button" role="tab" aria-selected={tab === item.key}
            onClick={() => update({ tab: item.key })}>{item.label}</button>)}
        </div>
        {tab === "categories" ? <CategoryAdmin/>
          : !market ? <Empty title="尚未建立市集活動。"/>
          : tab === "booths" ? <BoothAdmin key={market.market_id} market={market}/>
          : tab === "applications" ? <ApplicationAdmin key={market.market_id} market={market}/>
          : <AssignmentAdmin key={market.market_id} market={market}/>}
      </>
    }}</Result>
  </>
}

// ------------------------------------------------------------ 攤位

function BoothDialog({ market, booth, close, done }: { market: Market; booth?: Booth; close: () => void; done: () => void }) {
  const action = useAction()
  const toast = useToast()
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const body = {
      booth_no: formText(form, "booth_no"), area: formText(form, "area").trim() || null, rental_fee: formText(form, "rental_fee"),
    }
    void action.run(async () => {
      await api(booth ? `/booths/${booth.booth_id}` : "/booths", {
        method: booth ? "PUT" : "POST", body: booth ? body : { ...body, market_id: market.market_id },
      })
      toast(booth ? "攤位已更新" : "攤位已建立")
      done()
    })
  }
  return <Modal title={booth ? "編輯攤位" : "新增攤位"} close={close} busy={action.busy}>
    <form className="form-stack" onSubmit={submit}>
      <Field label="攤位編號"><Input name="booth_no" defaultValue={booth?.booth_no} required maxLength={20}/></Field>
      <Field label="區域"><Input name="area" defaultValue={booth?.area ?? ""} maxLength={50}/></Field>
      <Field label="租金"><Input name="rental_fee" type="number" min="0" step="0.01" defaultValue={booth?.rental_fee} required/></Field>
      <Failure message={action.error}/>
      <div className="actions justify-end"><Button variant="secondary" onClick={close} disabled={action.busy}>返回</Button>
        <Button type="submit" disabled={action.busy}>儲存攤位</Button></div>
    </form>
  </Modal>
}

function BoothStatusDialog({ booth, close, done }: { booth: Booth; close: () => void; done: () => void }) {
  const action = useAction()
  const toast = useToast()
  const next = booth.status === "Open" ? "Closed" : "Open"
  return <ConfirmDialog title={next === "Closed" ? "關閉攤位" : "開放攤位"}
    text={next === "Closed" ? `關閉攤位 ${booth.booth_no} 後無法再分配。仍有生效分配時須先取消分配。` : `重新開放攤位 ${booth.booth_no}。`}
    busy={action.busy} error={action.error} close={close} confirm={() => void action.run(async () => {
      await api(`/booths/${booth.booth_id}/status`, { method: "PATCH", body: { status: next } })
      toast(next === "Closed" ? "攤位已關閉" : "攤位已開放")
      done()
    })}/>
}

function BoothAdmin({ market }: { market: Market }) {
  const [q, setQuery] = useState("")
  const [status, setStatus] = useState("")
  const [page, setPage] = useState(1)
  const [editing, setEditing] = useState<Booth | "new">()
  const [toggling, setToggling] = useState<Booth>()
  const booths = useResource<Page<Booth>>(`/booths${query({ market_id: market.market_id, q, status, page })}`)
  return <Section title="攤位" action={<Button onClick={() => setEditing("new")}><Plus size={18}/>新增攤位</Button>}>
    <FilterPanel>
      <SearchBar placeholder="攤位編號或區域" value={q} onChange={value => { setQuery(value); setPage(1) }}/>
      <Field label="攤位狀態"><Select value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}>
        <option value="">全部</option><option value="Open">開放</option><option value="Closed">關閉</option>
      </Select></Field>
    </FilterPanel>
    <Result resource={booths}>{data => <>
      {data.items.length ? <Table columns={["攤位", "區域", "租金", "狀態", "目前攤商", "操作"]}>{data.items.map(booth => <tr key={booth.booth_id}>
        <td><strong>{booth.booth_no}</strong></td><td>{booth.area ?? "—"}</td><td>{money(booth.rental_fee)}</td>
        <td><FlowBadge kind="booth" status={booth.status}/></td><td>{booth.assigned_brand_name ?? <span className="muted">未分配</span>}</td>
        <td><div className="row-actions">
          <Button variant="secondary" onClick={() => setEditing(booth)}>編輯</Button>
          <Button variant={booth.status === "Open" ? "danger" : "secondary"} onClick={() => setToggling(booth)}>
            {booth.status === "Open" ? "關閉" : "開放"}</Button>
        </div></td>
      </tr>)}</Table> : <Empty title="這場市集還沒有攤位。"/>}
      <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage}/>
    </>}</Result>
    {editing && <BoothDialog market={market} booth={editing === "new" ? undefined : editing} close={() => setEditing(undefined)}
      done={() => { setEditing(undefined); booths.reload() }}/>}
    {toggling && <BoothStatusDialog booth={toggling} close={() => setToggling(undefined)} done={() => { setToggling(undefined); booths.reload() }}/>}
  </Section>
}

// ------------------------------------------------------------ 申請審核與分配

const reviewActions: Partial<Record<ApplicationStatus, { to: ApplicationStatus; label: string; variant: "primary" | "secondary" | "danger" }[]>> = {
  Pending: [{ to: "Approved", label: "通過", variant: "primary" }, { to: "Waitlisted", label: "候補", variant: "secondary" }, { to: "Rejected", label: "拒絕", variant: "danger" }],
  Waitlisted: [{ to: "Approved", label: "通過", variant: "primary" }, { to: "Rejected", label: "拒絕", variant: "danger" }],
}

/** 選擇同場、開放且尚未分配的攤位。重新分配時先取消原分配再建立新分配。 */
function AssignDialog({ market, application, previous, close, done }: {
  market: Market; application: { application_id: number; brand_name: string }; previous?: Assignment; close: () => void; done: () => void
}) {
  const booths = useResource<Page<Booth>>(`/booths${query({ market_id: market.market_id, status: "Open", page_size: 100 })}`)
  const action = useAction()
  const toast = useToast()
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const boothId = Number(formText(new FormData(event.currentTarget), "booth_id"))
    void action.run(async () => {
      if (previous) await api(`/assignments/${previous.assignment_id}/cancel`, { method: "POST" })
      await api("/assignments", { method: "POST", body: { application_id: application.application_id, booth_id: boothId } })
      toast(previous ? "已重新分配攤位" : "攤位已分配")
      done()
    })
  }
  return <Modal title={previous ? "重新分配攤位" : "分配攤位"} close={close} busy={action.busy}>
    <Result resource={booths}>{list => {
      const free = list.items.filter(booth => booth.active_assignment_id === null)
      return <form className="form-stack" onSubmit={submit}>
        <p className="muted">{application.brand_name}{previous && `（目前攤位 ${previous.booth_no}，確認後會先取消原分配）`}</p>
        {free.length ? <Field label="攤位"><Select name="booth_id" required defaultValue="">
          <option value="" disabled>選擇攤位</option>
          {free.map(booth => <option key={booth.booth_id} value={booth.booth_id}>{booth.booth_no}{booth.area && `・${booth.area}`}・{money(booth.rental_fee)}</option>)}
        </Select></Field> : <Empty title="沒有可分配的開放攤位，請先新增或開放攤位。"/>}
        <Failure message={action.error}/>
        <div className="actions justify-end"><Button variant="secondary" onClick={close} disabled={action.busy}>返回</Button>
          <Button type="submit" disabled={action.busy || !free.length}>確認分配</Button></div>
      </form>
    }}</Result>
  </Modal>
}

function ReviewDialog({ application, to, label, close, done }: {
  application: Application; to: ApplicationStatus; label: string; close: () => void; done: () => void
}) {
  const action = useAction()
  const toast = useToast()
  const exit = to === "Cancelled"
  return <ConfirmDialog title={label}
    text={exit ? `「${application.brand_name}」將退出本場市集，若已有分配會一併取消並保留紀錄。` : `將「${application.brand_name}」的申請設為${label}。`}
    busy={action.busy} error={action.error} close={close} confirm={() => void action.run(async () => {
      await api(`/applications/${application.application_id}/review`, { method: "PATCH", body: { status: to } })
      toast(exit ? "已處理退出" : `申請已${label}`)
      done()
    })}/>
}

function ApplicationAdmin({ market }: { market: Market }) {
  const [q, setQuery] = useState("")
  const [status, setStatus] = useState("")
  const [page, setPage] = useState(1)
  const [review, setReview] = useState<{ application: Application; to: ApplicationStatus; label: string }>()
  const [assigning, setAssigning] = useState<Application>()
  const applications = useResource<Page<Application>>(`/applications${query({ market_id: market.market_id, q, status, page })}`)
  return <Section title="申請審核">
    <FilterPanel>
      <SearchBar placeholder="品牌名稱" value={q} onChange={value => { setQuery(value); setPage(1) }}/>
      <Field label="申請狀態"><Select value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}>
        <option value="">全部</option><option value="Pending">待審核</option><option value="Waitlisted">候補中</option>
        <option value="Approved">已通過</option><option value="Rejected">未通過</option><option value="Cancelled">已撤回／退出</option>
      </Select></Field>
    </FilterPanel>
    <Result resource={applications}>{data => <>
      {data.items.length ? <Table columns={["品牌", "送出時間", "說明", "狀態", "攤位", "操作"]}>{data.items.map(item => <tr key={item.application_id}>
        <td><strong>{item.brand_name}</strong></td><td>{timestampLabel(item.apply_time)}</td>
        <td>{item.application_note ?? <span className="muted">未填寫</span>}</td>
        <td><FlowBadge kind="application" status={item.status}/></td><td>{item.active_booth_no ?? "—"}</td>
        <td><div className="row-actions">
          {reviewActions[item.status]?.map(option => <Button key={option.to} variant={option.variant}
            onClick={() => setReview({ application: item, to: option.to, label: option.label })}>{option.label}</Button>)}
          {item.status === "Approved" && !item.active_assignment_id && <Button onClick={() => setAssigning(item)}>分配攤位</Button>}
          {item.status === "Approved" && <Button variant="danger" onClick={() => setReview({ application: item, to: "Cancelled", label: "處理退出" })}>處理退出</Button>}
        </div></td>
      </tr>)}</Table> : <Empty title="這場市集還沒有符合條件的申請。"/>}
      <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage}/>
    </>}</Result>
    {review && <ReviewDialog {...review} close={() => setReview(undefined)} done={() => { setReview(undefined); applications.reload() }}/>}
    {assigning && <AssignDialog market={market} application={assigning} close={() => setAssigning(undefined)}
      done={() => { setAssigning(undefined); applications.reload() }}/>}
  </Section>
}

function CancelAssignmentDialog({ assignment, close, done }: { assignment: Assignment; close: () => void; done: () => void }) {
  const action = useAction()
  const toast = useToast()
  return <ConfirmDialog title="取消分配" text={`取消「${assignment.brand_name}」在攤位 ${assignment.booth_no} 的分配。紀錄會保留，之後可重新分配。`}
    busy={action.busy} error={action.error} close={close} confirm={() => void action.run(async () => {
      await api(`/assignments/${assignment.assignment_id}/cancel`, { method: "POST" })
      toast("分配已取消")
      done()
    })}/>
}

function AssignmentAdmin({ market }: { market: Market }) {
  const [q, setQuery] = useState("")
  const [status, setStatus] = useState("")
  const [page, setPage] = useState(1)
  const [cancelling, setCancelling] = useState<Assignment>()
  const [moving, setMoving] = useState<Assignment>()
  const assignments = useResource<Page<Assignment>>(`/assignments${query({ market_id: market.market_id, q, status, page })}`)
  return <Section title="分配紀錄">
    <FilterPanel>
      <SearchBar placeholder="品牌或攤位編號" value={q} onChange={value => { setQuery(value); setPage(1) }}/>
      <Field label="分配狀態"><Select value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}>
        <option value="">全部</option><option value="Active">生效中</option><option value="Cancelled">已取消</option>
      </Select></Field>
    </FilterPanel>
    <Result resource={assignments}>{data => <>
      {data.items.length ? <Table columns={["攤位", "品牌", "分配時間", "狀態", "操作"]}>{data.items.map(item => <tr key={item.assignment_id}>
        <td><strong>{item.booth_no}</strong>{item.area && <div className="muted">{item.area}</div>}</td><td>{item.brand_name}</td>
        <td>{timestampLabel(item.assigned_time)}</td><td><FlowBadge kind="assignment" status={item.status}/></td>
        <td>{item.status === "Active" && <div className="row-actions">
          <Button variant="secondary" onClick={() => setMoving(item)}>重新分配</Button>
          <Button variant="danger" onClick={() => setCancelling(item)}>取消分配</Button>
        </div>}</td>
      </tr>)}</Table> : <Empty title="這場市集還沒有分配紀錄。"/>}
      <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage}/>
    </>}</Result>
    {cancelling && <CancelAssignmentDialog assignment={cancelling} close={() => setCancelling(undefined)}
      done={() => { setCancelling(undefined); assignments.reload() }}/>}
    {moving && <AssignDialog market={market} application={moving} previous={moving} close={() => setMoving(undefined)}
      done={() => { setMoving(undefined); assignments.reload() }}/>}
  </Section>
}

// ------------------------------------------------------------ 商品分類

function CategoryDialog({ category, close, done }: { category?: Category; close: () => void; done: () => void }) {
  const action = useAction()
  const toast = useToast()
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const name = formText(new FormData(event.currentTarget), "category_name")
    void action.run(async () => {
      await api(category ? `/products/categories/${category.category_id}` : "/products/categories", {
        method: category ? "PUT" : "POST", body: { category_name: name },
      })
      toast(category ? "分類已更新" : "分類已新增")
      done()
    })
  }
  return <Modal title={category ? "編輯分類" : "新增分類"} close={close} busy={action.busy}>
    <form className="form-stack" onSubmit={submit}>
      <Field label="分類名稱"><Input name="category_name" defaultValue={category?.category_name} required maxLength={50}/></Field>
      <Failure message={action.error}/>
      <div className="actions justify-end"><Button variant="secondary" onClick={close} disabled={action.busy}>返回</Button>
        <Button type="submit" disabled={action.busy}>儲存分類</Button></div>
    </form>
  </Modal>
}

function CategoryAdmin() {
  const categories = useCategories()
  const [editing, setEditing] = useState<Category | "new">()
  return <Section title="商品分類" action={<Button onClick={() => setEditing("new")}><Plus size={18}/>新增分類</Button>}>
    <p className="muted mb-4">共享分類供所有攤商建立商品時選擇，名稱不可重複。</p>
    <Result resource={categories}>{data => data.items.length ? <Table columns={["分類名稱", "操作"]}>{data.items.map(item => <tr key={item.category_id}>
      <td>{item.category_name}</td><td><Button variant="secondary" onClick={() => setEditing(item)}>編輯</Button></td>
    </tr>)}</Table> : <Empty title="尚未建立商品分類。"/>}</Result>
    {editing && <CategoryDialog category={editing === "new" ? undefined : editing} close={() => setEditing(undefined)}
      done={() => { setEditing(undefined); categories.reload() }}/>}
  </Section>
}
