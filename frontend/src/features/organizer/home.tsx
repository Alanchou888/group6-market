import { ArrowRight, CalendarDays, MapPin, Users } from "lucide-react"
import { Link } from "react-router-dom"
import { useResource } from "../../shared/hooks"
import type { Page } from "../../shared/types"
import { PageHeading, Result } from "../../shared/ui"

const panels = [
  { label: "市集活動", endpoint: "/markets?internal=true&page_size=1", to: "/organizer/markets", icon: CalendarDays },
  { label: "場地", endpoint: "/venues?page_size=1", to: "/organizer/venues", icon: MapPin },
  { label: "使用者", endpoint: "/users?page_size=1", to: "/organizer/users", icon: Users },
]

function DashboardCard({ label, endpoint, to, icon: Icon }: (typeof panels)[number]) {
  const data = useResource<Page<unknown>>(endpoint)
  return <article className="dashboard-card panel">
    <div className="dashboard-card-label"><Icon size={20}/><h2>{label}</h2></div>
    <Result resource={data}>{list => <p className="stat">{list.total}</p>}</Result>
    <Link className="text-link flex gap-2 items-center" to={to}>查看{label}<ArrowRight size={16}/></Link>
  </article>
}

export function OrganizerHome() {
  return <>
    <PageHeading title="主辦總覽" detail="管理市集活動、場地與帳號權限。" />
    <div className="dashboard-grid">{panels.map(panel => <DashboardCard key={panel.to} {...panel}/>)}</div>
  </>
}
