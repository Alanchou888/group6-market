import { ArrowRight, CalendarDays, Clock3, MapPin } from "lucide-react"
import { type FormEvent, useRef } from "react"
import { Link, useParams, useSearchParams } from "react-router-dom"
import { query } from "../../shared/api"
import { dateLabel, dateRange, taipeiToday, timeLabel, timestampLabel } from "../../shared/dates"
import { formText, useResource } from "../../shared/hooks"
import { Section } from "../../shared/layout"
import { type EventSession, type Market, type MarketDetail, marketStatuses, type Page, statusLabel, type VenueOption } from "../../shared/types"
import { BackLink, Button, DatePicker, Empty, Field, FilterPanel, Input, LinkButton, PageHeading, Pager, Result, Select, StatusBadge } from "../../shared/ui"
import { MarketInventory } from "../orders/catalogue"
import { MarketExhibitors } from "../vendor-booth/public"
import "./home.css"

function MarketCard({ market }: { market: Market }) {
  return <article className="market-card">
    <div className="card-top"><span className="market-date">{dateRange(market.start_date, market.end_date)}</span><StatusBadge status={market.status}/></div>
    <h2><Link to={`/markets/${market.market_id}`}>{market.market_name}<ArrowRight size={18} aria-hidden="true" /></Link></h2>
    <p className="venue-line"><MapPin size={16} aria-hidden="true" />{market.venue.venue_name}</p>
    {market.description && <p className="market-excerpt">{market.description}</p>}
  </article>
}

function MarketAgendaItem({ market }: { market: Market }) {
  const { start_date: start, end_date: end } = market
  const sameYear = start.slice(0, 4) === end.slice(0, 4)
  const format = (date: string) => dateLabel(sameYear ? date.slice(5) : date)
  return <li className="market-agenda-item">
    <p className="market-agenda-date">
      <time dateTime={start}>{format(start)}</time>
      {start !== end && <>–<time dateTime={end}>{format(end)}</time></>}
    </p>
    <h3><Link to={`/markets/${market.market_id}`}>
      {market.market_name}<ArrowRight size={18} aria-hidden="true" />
    </Link></h3>
    <p className="market-agenda-meta"><span>{market.venue.venue_name}</span><StatusBadge status={market.status}/></p>
  </li>
}

export function Home() {
  const upcoming = useResource<Page<Market>>(`/markets${query({ date_from: taipeiToday(), page_size: 3 })}`)
  return <div className="market-home content-wrap">
    <div className="market-hero">
      <div className="market-hero-copy">
        <h1>週末，<wbr/>去逛市集。</h1>
        <p>從在地農產到創作者的手作，找一場想去的市集。</p>
        <LinkButton to="/markets">探索市集<ArrowRight size={18} aria-hidden="true" /></LinkButton>
      </div>
      <div className="market-hero-photos">
        <img className="market-hero-photo" src="/market-editorial.webp" width="1536" height="1024" alt="樹蔭下的市集攤棚，攤商和訪客在陳列新鮮蔬菜的攤位前交談" fetchPriority="high" />
        <img className="market-hero-inset" src="/market-ceramics.webp" width="640" height="427" alt="攤商手捧陶碗，桌面陳列手作陶器" />
      </div>
    </div>
    <div className="market-agenda">
      <Section title="近期市集" action={<Link className="market-agenda-all text-link" to="/markets">查看全部<ArrowRight size={16} aria-hidden="true"/></Link>}>
        <Result resource={upcoming}>{data => data.items.length ? <ul className="market-agenda-grid" role="list">
          {data.items.map(market => <MarketAgendaItem key={market.market_id} market={market} />)}
        </ul> : <Empty title="目前沒有近期活動。" action={<LinkButton to="/markets" variant="secondary">瀏覽歷年市集</LinkButton>} />}</Result>
      </Section>
    </div>
  </div>
}

export function MarketSearch() {
  const [params, setParams] = useSearchParams()
  const searchForm = useRef<HTMLFormElement>(null)
  const page = Math.max(1, Number(params.get("page")) || 1)
  const filters = {
    q: params.get("q") ?? "", status: params.get("status") ?? "", venue_id: params.get("venue_id") ?? "",
    date_from: params.get("date_from") ?? "", date_to: params.get("date_to") ?? "",
  }
  const venues = useResource<VenueOption[]>("/venues/directory")
  const markets = useResource<Page<Market>>(`/markets${query({ ...filters, page })}`)
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setParams(query({
      q: formText(form, "q").trim(), status: formText(form, "status"),
      venue_id: formText(form, "venue_id"), date_from: formText(form, "date_from"), date_to: formText(form, "date_to"),
    }).slice(1))
  }
  return <div className="content-wrap search-page">
    <PageHeading title="探索市集" detail="依地點、日期或活動狀態搜尋。" />
    <form key={JSON.stringify(filters)} ref={searchForm} onSubmit={submit}>
      <FilterPanel>
        <Field label="關鍵字"><Input type="search" name="q" placeholder="市集、場地或地址" defaultValue={filters.q} maxLength={100}/></Field>
        <Field label="場地"><Select name="venue_id" defaultValue={filters.venue_id}>
          <option value="">全部場地</option>
          {filters.venue_id && !venues.data?.some(venue => String(venue.venue_id) === filters.venue_id) &&
            <option value={filters.venue_id}>指定場地</option>}
          {venues.data?.map(venue => <option key={venue.venue_id} value={venue.venue_id}>{venue.venue_name}</option>)}
        </Select></Field>
        <Field label="狀態"><Select name="status" defaultValue={filters.status}>
          <option value="">全部狀態</option>
          {marketStatuses.filter(value => value !== "Planning").map(value => <option key={value} value={value}>{statusLabel[value]}</option>)}
        </Select></Field>
        <Field label="起始日期"><DatePicker name="date_from" defaultValue={filters.date_from}/></Field>
        <Field label="結束日期"><DatePicker name="date_to" defaultValue={filters.date_to}/></Field>
        <div className="actions filter-actions">
          <Button type="submit">搜尋</Button>
          <Button variant="plain" onClick={() => {
            searchForm.current?.reset()
            setParams({})
          }}>清除</Button>
        </div>
      </FilterPanel>
    </form>
    <Result resource={markets}>{data => <>
      <p className="results-count" role="status">{data.total} 場市集</p>
      {data.items.length ? <div className="market-grid">{data.items.map(market => <MarketCard key={market.market_id} market={market}/>)}</div>
        : <Empty title="找不到符合條件的市集。" />}
      <Pager page={data.page} pageSize={data.page_size} total={data.total}
        onChange={page => setParams(query({ ...filters, page }).slice(1))} />
    </>}</Result>
  </div>
}

export function SessionsSummary({ sessions }: { sessions: EventSession[] }) {
  if (!sessions.length) return <Empty title="營業時段尚未公布。" />
  return <ul className="schedule-list">{sessions.map(session => <li key={session.session_id}>
    <span><CalendarDays size={16}/>{dateLabel(session.session_date)}</span>
    <span><Clock3 size={16}/>{timeLabel(session.start_time)} 至 {timeLabel(session.end_time)}</span>
  </li>)}</ul>
}

export function MarketPublicDetail() {
  const { marketId } = useParams()
  const market = useResource<MarketDetail>(`/markets/${marketId}`)
  return <div className="content-wrap detail-page">
    <BackLink to="/markets">探索市集</BackLink>
    <Result resource={market}>{data => <>
      <div className="detail-banner">
        <StatusBadge status={data.status}/>
        <h1>{data.market_name}</h1>
        <div className="detail-meta">
          <span><CalendarDays size={18}/>{dateRange(data.start_date, data.end_date)}</span>
          <span><MapPin size={18}/>{data.venue.venue_name}</span>
        </div>
      </div>
      <div className="public-detail-grid">
        <div>
          {data.description && <Section title="活動介紹"><p className="description">{data.description}</p></Section>}
          <Section title="營業時段"><SessionsSummary sessions={data.sessions} /></Section>
          <MarketExhibitors marketId={data.market_id}/>
          <MarketInventory marketId={data.market_id} />
        </div>
        <aside className="detail-facts panel">
          <h2>場地資訊</h2><p><strong>{data.venue.venue_name}</strong></p>
          <p>{data.venue.postal_code && `${data.venue.postal_code} `}{data.venue.address}</p>
          {data.status === "Applying" && <><h2>攤商申請</h2>
            <p>{timestampLabel(data.application_start)} 至<br/>{timestampLabel(data.application_end)}</p>
            <p><Link className="text-link" to="/vendor/applications">前往攤商工作區申請</Link></p>
          </>}
        </aside>
      </div>
    </>}</Result>
  </div>
}
