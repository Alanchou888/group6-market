import { MapPin, Plus } from "lucide-react"
import { type FormEvent, useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import { api, query } from "../../shared/api"
import { dateRange } from "../../shared/dates"
import { formText, useAction, useResource } from "../../shared/hooks"
import { Section } from "../../shared/layout"
import type { Market, Page, Venue } from "../../shared/types"
import {
  BackLink, Button, ConfirmDialog, Empty, Failure, Field, FilterPanel, Input, LinkButton,
  PageHeading, Pager, Result, SearchBar, Select, StatusBadge, Table, useToast,
} from "../../shared/ui"

export function VenueAdminList() {
  const [q, setQuery] = useState("")
  const [status, setStatus] = useState("")
  const [page, setPage] = useState(1)
  const venues = useResource<Page<Venue>>(`/venues${query({ q, status, page })}`)
  return <>
    <PageHeading title="場地管理" action={<LinkButton to="/organizer/venues/new"><Plus size={18}/>新增場地</LinkButton>} />
    <FilterPanel>
      <SearchBar placeholder="場地名稱或地址" value={q} onChange={text => { setQuery(text); setPage(1) }} />
      <Field label="場地狀態"><Select value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}>
        <option value="">全部</option><option value="Active">啟用</option><option value="Inactive">停用</option>
      </Select></Field>
    </FilterPanel>
    <Result resource={venues}>{data => <>
      {data.items.length ? <Table columns={["場地名稱", "地址", "狀態", "操作"]}>{data.items.map(venue =>
        <tr key={venue.venue_id}>
          <td><Link className="table-link" to={`/organizer/venues/${venue.venue_id}`}>{venue.venue_name}</Link></td>
          <td>{venue.address}</td><td><StatusBadge status={venue.status}/></td>
          <td><Link className="text-link" to={`/organizer/venues/${venue.venue_id}/edit`}>編輯</Link></td>
        </tr>)}</Table> : <Empty title="找不到符合條件的場地。" />}
      <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage} />
    </>}</Result>
  </>
}

function VenueForm({ venue }: { venue?: Venue }) {
  const action = useAction()
  const toast = useToast()
  const navigate = useNavigate()
  const id = venue?.venue_id
  const returnTo = id ? `/organizer/venues/${id}` : "/organizer/venues"
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void action.run(async () => {
      const result = await api<Venue>(id ? `/venues/${id}` : "/venues", {
        method: id ? "PUT" : "POST",
        body: {
          venue_name: formText(form, "venue_name"),
          postal_code: formText(form, "postal_code").trim() || null,
          address: formText(form, "address"),
        },
      })
      toast(id ? "場地已更新" : "場地已建立")
      navigate(`/organizer/venues/${result.venue_id}`)
    })
  }
  return <>
    <BackLink to={returnTo}>{id ? "返回場地" : "返回場地列表"}</BackLink>
    <PageHeading title={id ? "編輯場地" : "新增場地"} />
    <form className="panel form-stack form-wide" onSubmit={submit}>
      <Field label="場地名稱"><Input name="venue_name" defaultValue={venue?.venue_name} required maxLength={100}/></Field>
      <Field label="郵遞區號"><Input name="postal_code" inputMode="numeric" defaultValue={venue?.postal_code ?? ""} maxLength={6}/></Field>
      <Field label="地址"><Input name="address" defaultValue={venue?.address} required maxLength={200}/></Field>
      <Failure message={action.error}/>
      <div className="actions">
        <Button type="submit" disabled={action.busy}>儲存場地</Button><LinkButton to={returnTo} variant="plain">返回</LinkButton>
      </div>
    </form>
  </>
}

export function VenueEditor() {
  const { venueId } = useParams()
  const venue = useResource<Venue>(venueId ? `/venues/${venueId}` : null)
  return venueId ? <Result resource={venue}>{data => <VenueForm venue={data}/>}</Result> : <VenueForm />
}

function VenueStatusDialog({ venue, close, done }: { venue: Venue; close: () => void; done: () => void }) {
  const action = useAction()
  const toast = useToast()
  const next = venue.status === "Active" ? "Inactive" : "Active"
  const title = next === "Inactive" ? "停用場地" : "啟用場地"
  return <ConfirmDialog title={title} text={next === "Inactive" ? "停用後無法選作新活動的場地，既有活動仍可查詢。" : "啟用後可在新增市集時選擇此場地。"}
    busy={action.busy} error={action.error} close={close} confirm={() => void action.run(async () => {
      await api(`/venues/${venue.venue_id}/status`, { method: "PATCH", body: { status: next } })
      toast(next === "Inactive" ? "場地已停用" : "場地已啟用")
      done()
    })} />
}

export function VenueAdminDetail() {
  const { venueId } = useParams()
  const [page, setPage] = useState(1)
  const [confirm, setConfirm] = useState(false)
  const venue = useResource<Venue>(`/venues/${venueId}`)
  const related = useResource<Page<Market>>(`/venues/${venueId}/markets${query({ page })}`)
  return <>
    <BackLink to="/organizer/venues">返回場地列表</BackLink>
    <Result resource={venue}>{data => <>
      <PageHeading title={data.venue_name} action={<>
        <LinkButton to={`/organizer/venues/${venueId}/edit`} variant="secondary">編輯場地</LinkButton>
        <Button variant={data.status === "Active" ? "danger" : "primary"} onClick={() => setConfirm(true)}>
          {data.status === "Active" ? "停用場地" : "啟用場地"}
        </Button>
      </>}/>
      <div className="panel venue-details"><StatusBadge status={data.status}/><p className="venue-line">
        <MapPin size={18}/>{data.postal_code && `${data.postal_code} `}{data.address}
      </p></div>
      <Section title="場地相關市集"><Result resource={related}>{list => <>
        {list.items.length ? <Table columns={["市集活動", "日期", "狀態"]}>{list.items.map(market => <tr key={market.market_id}>
          <td><Link className="table-link" to={`/organizer/markets/${market.market_id}`}>{market.market_name}</Link></td>
          <td>{dateRange(market.start_date, market.end_date)}</td><td><StatusBadge status={market.status}/></td>
        </tr>)}</Table> : <Empty title="這個場地目前沒有市集紀錄。" />}
        <Pager page={list.page} pageSize={list.page_size} total={list.total} onChange={setPage}/>
      </>}</Result></Section>
      {confirm && <VenueStatusDialog venue={data} close={() => setConfirm(false)} done={() => { setConfirm(false); venue.reload() }} />}
    </>}</Result>
  </>
}
