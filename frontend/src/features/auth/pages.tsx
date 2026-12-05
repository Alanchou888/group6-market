import { LogOut, Store } from "lucide-react"
import { type FormEvent, startTransition, useState } from "react"
import { Link, useLocation, useNavigate } from "react-router-dom"
import { api } from "../../shared/api"
import { formText, useAction } from "../../shared/hooks"
import { roleLabel, type User, workspacePath } from "../../shared/types"
import { Button, Failure, Field, Input, LinkButton, PageHeading, useToast } from "../../shared/ui"
import { useSession } from "./session"

export function AuthPage({ register = false }: { register?: boolean }) {
  const { setUser, selectRole } = useSession()
  const action = useAction()
  const toast = useToast()
  const navigate = useNavigate()
  const location = useLocation()
  const title = register ? "建立市集帳號" : "登入集日"

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void action.run(async () => {
      const user = await api<User>(register ? "/auth/register" : "/auth/login", {
        method: "POST",
        body: {
          email: formText(form, "email"),
          password: formText(form, "password"),
          ...(register ? { user_name: formText(form, "user_name") } : {}),
        },
      })
      setUser(user)
      const role = user.roles.includes("Organizer") ? "Organizer" : user.roles[0]
      selectRole(role)
      const from: unknown = location.state?.from
      toast(register ? "帳號已建立" : "已登入")
      navigate(typeof from === "string" && /^\/(?!\/)/.test(from) ? from : workspacePath[role], { replace: true })
    })
  }

  return <div className="auth-wrap">
    <div className="auth-aside"><Store size={44} /><p>集日</p><span>市集活動與營運平台</span></div>
    <div className="auth-body">
      <h1>{title}</h1>
      <form className="form-stack" onSubmit={submit}>
        {register && <Field label="姓名"><Input name="user_name" autoComplete="name" required maxLength={50} /></Field>}
        <Field label="電子郵件"><Input name="email" type="email" autoComplete="email" required maxLength={100} /></Field>
        <Field label="密碼" hint={register ? "至少 10 個字元" : undefined}>
          <Input name="password" type="password" autoComplete={register ? "new-password" : "current-password"}
            required minLength={register ? 10 : 1} maxLength={128} />
        </Field>
        <Failure message={action.error} />
        <Button type="submit" disabled={action.busy}>{action.busy ? "處理中" : register ? "註冊" : "登入"}</Button>
      </form>
      <p className="auth-switch">{register ? "已有帳號？" : "第一次使用集日？"}
        <Link className="text-link" to={register ? "/login" : "/register"} state={location.state}>{register ? "登入" : "建立帳號"}</Link>
      </p>
    </div>
  </div>
}

export function ProfilePage() {
  const { user, selectRole } = useSession()
  if (!user) return null
  return <>
    <PageHeading title="個人資料" action={<LinkButton to="/account/settings" variant="secondary">帳號設定</LinkButton>} />
    <div className="account-sections">
      <ProfileForm key={user.user_id} user={user}/>
      <section className="panel form-stack">
        <h2>我的角色</h2>
        <div className="role-links">{user.roles.map(role => <Link key={role} to={workspacePath[role]}
          className="role-chip" onClick={() => selectRole(role)}>{roleLabel[role]}</Link>)}</div>
      </section>
    </div>
  </>
}

function ProfileForm({ user }: { user: User }) {
  const { setUser } = useSession()
  const action = useAction()
  const toast = useToast()
  const [email, setEmail] = useState(user.email)
  const changeEmail = email.trim().toLowerCase() !== user.email

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void action.run(async () => {
      const updated = await api<User>("/users/me", {
        method: "PATCH",
        body: {
          user_name: formText(form, "user_name"),
          ...(changeEmail ? { email, current_password: formText(form, "current_password") } : {}),
        },
      })
      setUser(updated)
      setEmail(updated.email)
      toast("個人資料已更新")
    })
  }

  return <form className="panel form-stack" onSubmit={submit}>
    <h2>基本資料</h2>
    <Field label="姓名"><Input name="user_name" defaultValue={user.user_name} required maxLength={50}/></Field>
    <Field label="電子郵件"><Input name="email" type="email" value={email} onChange={event => setEmail(event.target.value)}
      autoComplete="email" required maxLength={100}/></Field>
    {changeEmail && <Field label="目前密碼" hint="變更登入信箱前需確認目前密碼。">
      <Input name="current_password" type="password" autoComplete="current-password" required maxLength={128}/>
    </Field>}
    <Failure message={action.error}/>
    <div className="actions"><Button type="submit" disabled={action.busy}>儲存個人資料</Button></div>
  </form>
}

export function AccountSettings() {
  const { setUser } = useSession()
  const usePassword = useAction()
  const useLogout = useAction()
  const navigate = useNavigate()
  const toast = useToast()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const element = event.currentTarget
    const form = new FormData(element)
    void usePassword.run(async () => {
      await api("/users/me/password", {
        method: "POST", body: { current_password: formText(form, "current"), new_password: formText(form, "new") },
      })
      element.reset()
      toast("密碼已更新")
    })
  }

  return <>
    <PageHeading title="帳號設定" />
    <div className="account-sections">
      <form className="panel form-stack" onSubmit={submit}>
        <h2>變更密碼</h2>
        <Field label="目前密碼"><Input name="current" type="password" autoComplete="current-password" required maxLength={128} /></Field>
        <Field label="新密碼" hint="至少 10 個字元">
          <Input name="new" type="password" autoComplete="new-password" required minLength={10} maxLength={128} />
        </Field>
        <Failure message={usePassword.error} />
        <div className="actions"><Button type="submit" disabled={usePassword.busy}>更新密碼</Button></div>
      </form>
      <section className="panel form-stack">
        <h2>登入狀態</h2>
        <Failure message={useLogout.error} />
        <div className="actions"><Button variant="secondary" disabled={useLogout.busy} onClick={() => void useLogout.run(async () => {
          await api("/auth/logout", { method: "POST" })
          startTransition(() => {
            navigate("/", { replace: true })
            setUser(null)
          })
          toast("已登出")
        })}><LogOut size={18}/>登出</Button></div>
      </section>
    </div>
  </>
}
