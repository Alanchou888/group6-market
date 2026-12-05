import { createContext, type ReactNode, useCallback, useContext, useEffect, useRef, useState } from "react"
import { Link, Navigate, useLocation } from "react-router-dom"
import { api, ApiError, errorMessage, SESSION_EXPIRED_EVENT } from "../../shared/api"
import { Failure, Loading } from "../../shared/ui"
import { roles, type Role, type User } from "../../shared/types"

type SessionValue = {
  user: User | null
  ready: boolean
  error: string
  activeRole: Role | null
  selectRole: (role: Role) => void
  setUser: (user: User | null) => void
  sync: () => Promise<User | null>
}

const SessionContext = createContext<SessionValue | null>(null)

export function SessionProvider({ children }: { children: ReactNode }) {
  const { pathname } = useLocation()
  const [user, setCurrentUser] = useState<User | null>(null)
  const [ready, setReady] = useState(false)
  const [error, setError] = useState("")
  const [preferredRole, setPreferredRole] = useState<Role | null>(null)
  const requestNumber = useRef(0)

  const setUser = useCallback((value: User | null) => {
    requestNumber.current += 1
    setCurrentUser(value)
    setError("")
    setReady(true)
  }, [])

  const sync = useCallback(async () => {
    const request = ++requestNumber.current
    setError("")
    try {
      const current = await api<User>("/users/me")
      if (request === requestNumber.current) setCurrentUser(current)
      return current
    } catch (error) {
      if (request === requestNumber.current) {
        setCurrentUser(null)
        if (!(error instanceof ApiError && error.status === 401)) setError(errorMessage(error))
      }
      return null
    } finally {
      if (request === requestNumber.current) setReady(true)
    }
  }, [])

  useEffect(() => {
    const expire = () => setUser(null)
    window.addEventListener(SESSION_EXPIRED_EVENT, expire)
    void sync()
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, expire)
  }, [setUser, sync])
  const roleChoices = user?.roles
  const routeRole = roles.find(role => role !== "Customer" && pathname.split("/")[1] === role.toLowerCase())
  const requestedRole = routeRole ?? preferredRole
  const activeRole = requestedRole && roleChoices?.includes(requestedRole)
    ? requestedRole
    : roles.find(role => roleChoices?.includes(role)) ?? null

  return <SessionContext.Provider value={{
    user, ready, error, activeRole, selectRole: setPreferredRole, setUser, sync,
  }}>{children}</SessionContext.Provider>
}

export function useSession() {
  const session = useContext(SessionContext)
  if (!session) throw new Error("SessionProvider is missing")
  return session
}

export function RequireRole({ role, children }: { role?: Role; children: ReactNode }) {
  const { user, ready, error, sync } = useSession()
  const location = useLocation()
  if (!ready) return <main className="content-wrap"><Loading /></main>
  if (error) return <main className="content-wrap"><Failure message={error} onRetry={() => void sync()} /></main>
  if (!user) return <Navigate to="/login" state={{ from: location.pathname + location.search }} replace />
  if (role && !user.roles.includes(role)) {
    return <main className="content-wrap"><Failure message="你的帳號沒有此工作區的權限。" /><Link className="text-link" to="/account">返回我的帳號</Link></main>
  }
  return children
}
