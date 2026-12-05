import { type FormEvent, useState } from "react"
import { api, query } from "../../shared/api"
import { formText, useAction, useResource } from "../../shared/hooks"
import { type Page, roleLabel, roles, type User } from "../../shared/types"
import {
  Button, Empty, Failure, Field, FilterPanel, Modal, PageHeading, Pager, Result, SearchBar,
  Select, StatusBadge, Table, useToast,
} from "../../shared/ui"
import { useSession } from "../auth/session"

function UserAccessEditor({ user, close, done }: { user: User; close: () => void; done: (user: User) => void }) {
  const action = useAction()
  const toast = useToast()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void action.run(async () => {
      const updated = await api<User>(`/users/${user.user_id}/access`, {
        method: "PATCH", body: { status: formText(form, "status"), roles: form.getAll("role") },
      })
      toast("帳號權限已更新")
      done(updated)
    })
  }

  return <Modal title="編輯帳號權限" close={close} busy={action.busy}>
    <p className="muted mb-4">{user.user_name}（{user.email}）</p>
    <form className="form-stack" onSubmit={submit}>
      <Field label="帳號狀態"><Select name="status" defaultValue={user.status}>
        <option value="Active">啟用</option><option value="Inactive">停用</option>
      </Select></Field>
      <fieldset className="role-checks"><legend>允許角色</legend>{roles.map(role => <label key={role}>
        <input type="checkbox" name="role" value={role} defaultChecked={user.roles.includes(role)}/>{roleLabel[role]}
      </label>)}</fieldset>
      <Failure message={action.error}/>
      <div className="actions justify-end"><Button type="submit" disabled={action.busy}>儲存權限</Button></div>
    </form>
  </Modal>
}

export function UserAdmin() {
  const [q, setQuery] = useState("")
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<User | null>(null)
  const users = useResource<Page<User>>(`/users${query({ q, page })}`)
  const { user, sync } = useSession()
  return <>
    <PageHeading title="使用者與角色"/>
    <FilterPanel><SearchBar value={q} placeholder="姓名或電子郵件" onChange={value => { setQuery(value); setPage(1) }}/></FilterPanel>
    <Result resource={users}>{data => <>
      {data.items.length ? <Table columns={["姓名", "電子郵件", "角色", "狀態", "操作"]}>{data.items.map(item => <tr key={item.user_id}>
        <td>{item.user_name}</td><td>{item.email}</td>
        <td>{item.roles.map(role => roleLabel[role]).join("、")}</td><td><StatusBadge status={item.status}/></td>
        <td><Button variant="plain" onClick={() => setSelected(item)}>編輯權限</Button></td>
      </tr>)}</Table> : <Empty title="找不到符合條件的帳號。" />}
      <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage}/>
    </>}</Result>
    {selected && <UserAccessEditor user={selected} close={() => setSelected(null)} done={updated => {
      setSelected(null)
      if (updated.user_id === user?.user_id) void sync()
      users.reload()
    }}/>}
  </>
}
