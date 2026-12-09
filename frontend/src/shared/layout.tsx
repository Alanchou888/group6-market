import { CalendarDays, ChevronDown, ClipboardList, Compass, LayoutDashboard, MapPin, Menu, Package, Store, Tent, Users, X } from "lucide-react"
import { type ReactNode, useState } from "react"
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom"
import { useSession } from "../features/auth/session"
import { type Role, roleLabel, workspacePath } from "./types"
import { buttonClass } from "./ui"

export function Logo() {
  return <Link className="logo" to="/" aria-label="集日首頁">
    <span className="logo-symbol"><Store size={22} strokeWidth={2.2} /></span><span>集日</span>
  </Link>
}

function SiteHeader() {
  const { user, ready, activeRole, selectRole } = useSession()
  const navigate = useNavigate()
  return <header className="site-header">
    <div className="site-header-inner">
      <Logo />
      <nav className="primary-nav" aria-label="網站導覽">
        <NavLink to="/markets"><Compass size={17} />探索市集</NavLink>
        <NavLink to="/vendors"><Store size={17} />攤商品牌</NavLink>
        {user && activeRole && activeRole !== "Customer" && <NavLink to={workspacePath[activeRole]}>
          <LayoutDashboard size={17}/>{activeRole === "Organizer" ? "主辦後台" : `${roleLabel[activeRole]}工作區`}
        </NavLink>}
      </nav>
      <div className="nav-account">
        {user && user.roles.length > 1 && <label className="role-select">
          <select aria-label="切換角色" value={activeRole ?? ""} onChange={event => {
            const role = event.target.value as Role
            selectRole(role)
            navigate(workspacePath[role])
          }}>
            {user.roles.map(role => <option key={role} value={role}>{roleLabel[role]}</option>)}
          </select><ChevronDown size={14} aria-hidden="true" />
        </label>}
        {ready && (user
          ? <Link to="/account" className={buttonClass("secondary")}>我的帳號</Link>
          : <Link to="/login" className={buttonClass("primary")}>登入</Link>)}
      </div>
    </div>
  </header>
}

function Footer() {
  return <footer className="site-footer">
    <div className="footer-inner">
      <Logo />
      <Link to="/markets">探索市集</Link>
    </div>
  </footer>
}

export function PublicLayout() {
  const { pathname } = useLocation()
  const editorial = pathname === "/"
  return <div className={editorial ? "site editorial-site" : "site"}>
    <a href="#main" className="skip-link">跳到主要內容</a><SiteHeader />
    <main id="main" className="public-main"><Outlet /></main><Footer />
  </div>
}

interface WorkspaceLink {
  label: string
  to: string
  icon?: typeof CalendarDays
  end?: boolean
  pending?: boolean
}

const workspaceLinks: Record<Role, WorkspaceLink[]> = {
  Customer: [
    { label: "個人資料", to: "/account", end: true, icon: Users },
    { label: "帳號設定", to: "/account/settings" },
    { label: "我的訂單", to: "/account/orders", pending: true },
  ],
  Organizer: [
    { label: "總覽", to: "/organizer", end: true, icon: LayoutDashboard },
    { label: "市集活動", to: "/organizer/markets", icon: CalendarDays },
    { label: "場地管理", to: "/organizer/venues", icon: MapPin },
    { label: "使用者與角色", to: "/organizer/users", icon: Users },
    { label: "攤商與攤位", to: "/organizer/vendors", icon: Tent },
    { label: "報表與營運", to: "/organizer/operations", pending: true },
  ],
  Vendor: [
    { label: "攤商工作區", to: "/vendor", end: true, icon: Store },
    { label: "商品管理", to: "/vendor/products", icon: Package },
    { label: "攤位申請", to: "/vendor/applications", icon: ClipboardList },
    { label: "分配結果", to: "/vendor/assignments", icon: Tent },
    { label: "商品與庫存", to: "/vendor/inventory", pending: true },
    { label: "攤位訂單", to: "/vendor/orders", pending: true },
  ],
  Staff: [
    { label: "工作人員工作區", to: "/staff", end: true, icon: Users, pending: true },
    { label: "市集工作安排", to: "/staff/assignments", pending: true },
  ],
}

function Sidebar({ role }: { role: Role }) {
  const [expanded, setExpanded] = useState(false)
  const label = role === "Customer" ? "我的帳號" : role === "Organizer" ? "主辦後台" : `${roleLabel[role]}工作區`
  return <aside className="sidebar">
    <button type="button" className="sidebar-toggle" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>
      {expanded ? <X size={19}/> : <Menu size={19}/>} {label}
    </button>
    <p className="sidebar-title">{label}</p>
    <nav className={expanded ? "workspace-nav expanded" : "workspace-nav"} aria-label={label}>
      {workspaceLinks[role].map(({ to, label, icon: Icon, end, pending }) => <NavLink key={to} to={to} end={end} onClick={() => setExpanded(false)}>
        {Icon && <Icon size={18} aria-hidden="true" />}<span>{label}</span>{pending && <span className="pending-label">待整合</span>}
      </NavLink>)}
    </nav>
  </aside>
}

export function WorkspaceLayout({ role }: { role: Role }) {
  const { pathname } = useLocation()
  return <div className="site workspace">
    <a href="#main" className="skip-link">跳到主要內容</a><SiteHeader />
    <div className="workspace-grid">
      <Sidebar role={role} />
      <main id="main" className="workspace-main" key={pathname}><Outlet /></main>
    </div>
  </div>
}

export function Section({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return <section className="section">
    <div className="section-heading"><h2>{title}</h2>{action}</div>
    {children}
  </section>
}
