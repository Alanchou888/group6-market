import { Plus } from "lucide-react"
import { type FormEvent, useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import { api, query } from "../../shared/api"
import { dateLabel, dateRange, taipeiInput, timeLabel, timestampLabel } from "../../shared/dates"
import { formText, useAction, useResource } from "../../shared/hooks"
import { Section } from "../../shared/layout"
import { type EventSession, type Market, type MarketDetail, type MarketStatus, marketStatuses, type Page, statusLabel, type VenueOption } from "../../shared/types"
import {
  BackLink, Button, ConfirmDialog, DatePicker, Empty, Failure, Field, FilterPanel, Input,
  LinkButton, Modal, PageHeading, Pager, Result, SearchBar, Select, StatusBadge, Table, TextArea, useToast,
} from "../../shared/ui"
import { SessionsSummary } from "./public"

const nextStatus: Partial<Record<MarketStatus, MarketStatus>> = {
  Planning: "Applying", Applying: "Ready", Ready: "Ongoing", Ongoing: "Finished",
}
const transitions: Partial<Record<MarketStatus, string>> = {
  Applying: "開放報名", Ready: "結束報名", Ongoing: "開始營業", Finished: "結束活動",
}

export function MarketAdminList() {
  const [q, setQuery] = useState("")
  const [status, setStatus] = useState("")
  const [page, setPage] = useState(1)
  const markets = useResource<Page<Market>>(`/markets${query({ internal: true, q, status, page })}`)
  return <>
    <PageHeading title="市集活動" action={<LinkButton to="/organizer/markets/new"><Plus size={18}/>新增市集</LinkButton>} />
    <FilterPanel>
      <SearchBar placeholder="市集名稱、場地或地址" value={q} onChange={value => { setQuery(value); setPage(1) }} />
      <Field label="活動狀態"><Select value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}>
        <option value="">全部</option>
        {marketStatuses.map(value => <option key={value} value={value}>{statusLabel[value]}</option>)}
      </Select></Field>
    </FilterPanel>
    <Result resource={markets}>{data => <>
      {data.items.length ? <Table columns={["活動名稱", "場地", "日期", "狀態", "操作"]}>{data.items.map(market => <tr key={market.market_id}>
        <td><Link className="table-link" to={`/organizer/markets/${market.market_id}`}>{market.market_name}</Link></td>
        <td>{market.venue.venue_name}</td><td>{dateRange(market.start_date, market.end_date)}</td><td><StatusBadge status={market.status}/></td>
        <td><Link className="text-link" to={`/organizer/markets/${market.market_id}/sessions`}>管理時段</Link></td>
      </tr>)}</Table> : <Empty title="找不到符合條件的市集。" />}
      <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage} />
    </>}</Result>
  </>
}

function MarketForm({ market }: { market?: MarketDetail }) {
  const id = market?.market_id
  const returnTo = id ? `/organizer/markets/${id}` : "/organizer/markets"
  const venues = useResource<VenueOption[]>("/venues/directory")
  const action = useAction()
  const toast = useToast()
  const navigate = useNavigate()
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void action.run(async () => {
      const appStart = formText(form, "application_start")
      const appEnd = formText(form, "application_end")
      const result = await api<Market>(id ? `/markets/${id}` : "/markets", {
        method: id ? "PUT" : "POST",
        body: {
          market_name: formText(form, "market_name"),
          venue_id: Number(formText(form, "venue_id")),
          description: formText(form, "description").trim() || null,
          start_date: formText(form, "start_date"), end_date: formText(form, "end_date"),
          application_start: market && appStart === taipeiInput(market.application_start) ? market.application_start : `${appStart}:00+08:00`,
          application_end: market && appEnd === taipeiInput(market.application_end) ? market.application_end : `${appEnd}:00+08:00`,
        },
      })
      toast(id ? "市集已更新" : "市集已建立")
      navigate(`/organizer/markets/${result.market_id}`)
    })
  }
  return <>
    <BackLink to={returnTo}>{id ? "返回市集" : "返回市集列表"}</BackLink>
    <PageHeading title={id ? "編輯市集" : "新增市集"} />
    <Result resource={venues}>{items => <form className="panel form-stack form-wide" onSubmit={submit}>
      <Field label="活動名稱"><Input name="market_name" defaultValue={market?.market_name} required maxLength={100}/></Field>
      <Field label="場地"><Select name="venue_id" required defaultValue={market?.venue_id ?? ""}>
        <option value="" disabled>選擇場地</option>
        {market && items.every(item => item.venue_id !== market.venue_id) &&
          <option value={market.venue_id}>{market.venue.venue_name}（已停用）</option>}
        {items.map(venue => <option key={venue.venue_id} value={venue.venue_id}>{venue.venue_name}</option>)}
      </Select></Field>
      {!market && items.length === 0 && <p><Link to="/organizer/venues/new" className="text-link">新增可用場地</Link></p>}
      <div className="form-grid">
        <Field label="活動開始日"><DatePicker name="start_date" defaultValue={market?.start_date} required/></Field>
        <Field label="活動結束日"><DatePicker name="end_date" defaultValue={market?.end_date} required/></Field>
        <Field label="開放申請時間"><Input type="datetime-local" name="application_start"
          defaultValue={market && taipeiInput(market.application_start)} required/></Field>
        <Field label="申請截止時間" hint="使用臺北時間，須早於第一個營業時段。"><Input type="datetime-local" name="application_end"
          defaultValue={market && taipeiInput(market.application_end)} required/></Field>
      </div>
      <Field label="活動介紹"><TextArea name="description" maxLength={1000} defaultValue={market?.description ?? ""}/></Field>
      <Failure message={action.error}/>
      <div className="actions"><Button type="submit" disabled={action.busy || (!market && !items.length)}>儲存市集</Button>
        <LinkButton to={returnTo} variant="plain">返回</LinkButton></div>
    </form>}</Result>
  </>
}

export function MarketEditor() {
  const { marketId } = useParams()
  const market = useResource<MarketDetail>(marketId ? `/markets/${marketId}?internal=true` : null)
  return marketId ? <Result resource={market}>{data => <MarketForm market={data}/>}</Result> : <MarketForm />
}

function CancelMarket({ id, close, done }: { id: number; close: () => void; done: () => void }) {
  const action = useAction()
  const toast = useToast()
  return <ConfirmDialog title="取消市集" text="活動將標為已取消，既有資料仍會保留。" close={close}
    busy={action.busy} error={action.error} confirm={() => void action.run(async () => {
      await api(`/markets/${id}/status`, { method: "PATCH", body: { status: "Cancelled" } })
      toast("市集已取消")
      done()
    })} />
}

export function MarketAdminDetail() {
  const { marketId } = useParams()
  const market = useResource<MarketDetail>(`/markets/${marketId}?internal=true`)
  const [confirm, setConfirm] = useState(false)
  const action = useAction()
  const toast = useToast()
  return <>
    <BackLink to="/organizer/markets">返回市集列表</BackLink>
    <Result resource={market}>{data => {
      const next = nextStatus[data.status]
      return <>
        <PageHeading title={data.market_name} action={<>
          <LinkButton to={`/organizer/markets/${marketId}/edit`} variant="secondary">編輯市集</LinkButton>
          <LinkButton to={`/organizer/markets/${marketId}/sessions`}>管理營業時段</LinkButton>
        </>}/>
        <div className="panel form-stack">
          <dl className="facts">
            <div><dt>活動狀態</dt><dd><StatusBadge status={data.status}/></dd></div>
            <div><dt>市集場地</dt><dd><Link className="text-link" to={`/organizer/venues/${data.venue_id}`}>{data.venue.venue_name}</Link></dd></div>
            <div><dt>活動日期</dt><dd>{dateRange(data.start_date, data.end_date)}</dd></div>
            <div><dt>攤商申請（臺北時間）</dt><dd>{timestampLabel(data.application_start)} 至 {timestampLabel(data.application_end)}</dd></div>
          </dl>
          {data.description && <p className="description">{data.description}</p>}
          <Failure message={action.error}/>
          <div className="actions">
            {data.status !== "Planning" && <LinkButton to={`/markets/${marketId}`} variant="plain">查看公開頁</LinkButton>}
            {next && <>
              <Button variant="secondary" disabled={action.busy} onClick={() => void action.run(async () => {
                await api(`/markets/${marketId}/status`, { method: "PATCH", body: { status: next } })
                toast("活動狀態已更新")
                market.reload()
              })}>{transitions[next]}</Button>
              <Button variant="danger" disabled={action.busy} onClick={() => setConfirm(true)}>取消市集</Button>
            </>}
          </div>
        </div>
        <Section title="營業時段"><SessionsSummary sessions={data.sessions}/></Section>
        {confirm && <CancelMarket id={data.market_id} close={() => setConfirm(false)}
          done={() => { setConfirm(false); market.reload() }} />}
      </>
    }}</Result>
  </>
}

function EditSession({ market, session, date, close, done }: {
  market: MarketDetail; session?: EventSession; date: string; close: () => void; done: () => void
}) {
  const action = useAction()
  const toast = useToast()
  const base = `/markets/${market.market_id}/sessions`
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void action.run(async () => {
      const start = formText(form, "start_time")
      const end = formText(form, "end_time")
      await api(session ? `${base}/${session.session_id}` : base, {
        method: session ? "PUT" : "POST",
        body: {
          session_date: formText(form, "session_date"),
          start_time: session && start === timeLabel(session.start_time) ? session.start_time : start,
          end_time: session && end === timeLabel(session.end_time) ? session.end_time : end,
        },
      })
      toast(session ? "營業時段已更新" : "營業時段已新增")
      done()
    })
  }
  return <Modal title={session ? "編輯營業時段" : "新增營業時段"} close={close} busy={action.busy}>
    <form onSubmit={submit} className="form-stack">
      <Field label="營業日期"><DatePicker name="session_date" min={market.start_date} max={market.end_date}
        defaultValue={session?.session_date ?? (date >= market.start_date && date <= market.end_date ? date : market.start_date)} required /></Field>
      <div className="form-grid">
        <Field label="開始時間"><Input type="time" name="start_time" defaultValue={session && timeLabel(session.start_time)} required/></Field>
        <Field label="結束時間"><Input type="time" name="end_time" defaultValue={session && timeLabel(session.end_time)} required/></Field>
      </div>
      <Failure message={action.error}/>
      <div className="actions justify-end"><Button type="submit" disabled={action.busy}>儲存時段</Button></div>
    </form>
  </Modal>
}

function DeleteSession({ session, close, done }: { session: EventSession; close: () => void; done: () => void }) {
  const action = useAction()
  const toast = useToast()
  return <ConfirmDialog title="移除時段" text={`${dateLabel(session.session_date)} ${timeLabel(session.start_time)} 至 ${timeLabel(session.end_time)}`}
    busy={action.busy} error={action.error} close={close} confirm={() => void action.run(async () => {
      await api(`/markets/${session.market_id}/sessions/${session.session_id}`, { method: "DELETE" })
      toast("營業時段已移除")
      done()
    })} />
}

export function SessionAdmin() {
  const { marketId } = useParams()
  const market = useResource<MarketDetail>(`/markets/${marketId}?internal=true`)
  const [date, setDate] = useState("")
  const [editor, setEditor] = useState<EventSession | "new" | null>(null)
  const [removal, setRemoval] = useState<EventSession | null>(null)
  const sessions = useResource<EventSession[]>(`/markets/${marketId}/sessions${query({ internal: true, on_date: date })}`)
  return <>
    <BackLink to={`/organizer/markets/${marketId}`}>返回市集</BackLink>
    <Result resource={market}>{data => <>
      <PageHeading title="營業時段" detail={data.market_name} action={<Button onClick={() => setEditor("new")}><Plus size={18}/>新增營業時段</Button>}/>
      <FilterPanel><Field label="依日期查看"><DatePicker value={date} onChange={event => setDate(event.target.value)}/></Field>
        {date && <Button variant="plain" onClick={() => setDate("")}>查看全部</Button>}</FilterPanel>
      <Result resource={sessions}>{items => items.length ? <Table columns={["營業日期", "開始時間", "結束時間", "操作"]}>{items.map(session =>
        <tr key={session.session_id}><td>{dateLabel(session.session_date)}</td><td>{timeLabel(session.start_time)}</td><td>{timeLabel(session.end_time)}</td>
          <td><div className="actions nowrap">
            <Button variant="plain" onClick={() => setEditor(session)}>編輯</Button>
            <Button variant="danger" onClick={() => setRemoval(session)}>移除</Button>
          </div></td></tr>)}</Table> : <Empty title="這個日期範圍內沒有營業時段。" />}</Result>
      {editor && <EditSession market={data} session={editor === "new" ? undefined : editor} date={date}
        close={() => setEditor(null)} done={() => { setEditor(null); sessions.reload() }}/>}
      {removal && <DeleteSession session={removal} close={() => setRemoval(null)} done={() => { setRemoval(null); sessions.reload() }}/>}
    </>}</Result>
  </>
}
