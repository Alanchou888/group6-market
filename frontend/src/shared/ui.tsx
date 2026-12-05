import { ArrowLeft, ChevronLeft, ChevronRight, CircleAlert, CircleCheck, Search, X } from "lucide-react"
import {
  cloneElement, createContext, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactElement, type ReactNode,
  type SelectHTMLAttributes, type TextareaHTMLAttributes, useContext, useEffect, useId, useRef, useState,
} from "react"
import { Link } from "react-router-dom"
import type { Resource } from "./hooks"
import { type ActiveStatus, type MarketStatus, statusLabel } from "./types"

export type Variant = "primary" | "secondary" | "danger" | "plain"
export const buttonClass = (variant: Variant = "primary") => `button button--${variant}`

export function Button({
  variant = "primary", type = "button", className = "", ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return <button type={type} className={`${buttonClass(variant)} ${className}`} {...props} />
}

export function LinkButton({ to, variant, children }: { to: string; variant?: Variant; children: ReactNode }) {
  return <Link to={to} className={buttonClass(variant)}>{children}</Link>
}

export function BackLink({ to, children }: { to: string; children: ReactNode }) {
  return <Link className="back-link" to={to}><ArrowLeft size={16} />{children}</Link>
}

export function PageHeading({ title, detail, action }: { title: string; detail?: string; action?: ReactNode }) {
  return <div className="page-heading">
    <div><h1>{title}</h1>{detail && <p>{detail}</p>}</div>
    {action && <div className="actions">{action}</div>}
  </div>
}

export function Field({ label, children, hint }: {
  label: string
  children: ReactElement<{ id?: string; "aria-describedby"?: string }>
  hint?: string
}) {
  const generatedId = useId()
  const fieldId = children.props.id ?? generatedId
  const hintId = `${fieldId}-hint`
  return <div className="field">
    <label htmlFor={fieldId}>{label}</label>
    {cloneElement(children, { id: fieldId, "aria-describedby": hint ? hintId : children.props["aria-describedby"] })}
    {hint && <small id={hintId}>{hint}</small>}
  </div>
}

export function Input(props: InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={`control ${props.className ?? ""}`} />
}

export function Select(props: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={`control ${props.className ?? ""}`} />
}

export function TextArea(props: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea rows={4} {...props} className={`control ${props.className ?? ""}`} />
}

export function DatePicker(props: Omit<InputHTMLAttributes<HTMLInputElement>, "type">) {
  return <Input type="date" {...props} />
}

export function SearchBar({ value, placeholder, onChange }: { value: string; placeholder: string; onChange: (value: string) => void }) {
  return <label className="search-bar">
    <Search size={17} aria-hidden="true" />
    <Input type="search" aria-label="搜尋關鍵字" maxLength={100} placeholder={placeholder} value={value} onChange={event => onChange(event.target.value)} />
  </label>
}

export function FilterPanel({ children }: { children: ReactNode }) {
  return <div className="filter-panel">{children}</div>
}

export function StatusBadge({ status }: { status: MarketStatus | ActiveStatus }) {
  return <span className={`status status--${status.toLowerCase()}`}>{statusLabel[status]}</span>
}

export function Empty({ title, action }: { title: string; action?: ReactNode }) {
  return <div className="empty"><p>{title}</p>{action}</div>
}

export function Failure({ message, onRetry }: { message: string; onRetry?: () => void }) {
  if (!message) return null
  return <div className="failure" role="alert">
    <CircleAlert size={19} aria-hidden="true" /><span>{message}</span>
    {onRetry && <Button variant="secondary" onClick={onRetry}>重試</Button>}
  </div>
}

export function Loading() {
  return <div className="loading" role="status" aria-label="載入中">
    <span /><span /><span />
  </div>
}

export function Result<T>({ resource, children }: { resource: Resource<T>; children: (data: T) => ReactNode }) {
  if (resource.pending) return <Loading />
  if (resource.error) return <Failure message={resource.error} onRetry={resource.reload} />
  return resource.data === undefined ? null : children(resource.data)
}

export function Pager({ page, pageSize, total, onChange }: { page: number; pageSize: number; total: number; onChange: (page: number) => void }) {
  const last = Math.max(1, Math.ceil(total / pageSize))
  if (last === 1 && page === 1) return null
  return <nav className="pager" aria-label="結果分頁">
    <Button variant="secondary" disabled={page <= 1} aria-label="上一頁" onClick={() => onChange(page - 1)}><ChevronLeft size={17} /></Button>
    <span aria-live="polite">{page} / {last}</span>
    <Button variant="secondary" disabled={page >= last} aria-label="下一頁" onClick={() => onChange(page + 1)}><ChevronRight size={17} /></Button>
  </nav>
}

export function Table({ columns, children }: { columns: string[]; children: ReactNode }) {
  return <div className="table-scroll" tabIndex={0} role="region" aria-label={columns.join("、")}>
    <table><thead><tr>{columns.map(label => <th key={label} scope="col">{label}</th>)}</tr></thead><tbody>{children}</tbody></table>
  </div>
}

export function Modal({ title, children, close, busy = false }: { title: string; children: ReactNode; close: () => void; busy?: boolean }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const headingId = useId()
  useEffect(() => {
    const element = dialog.current
    element?.showModal()
    return () => element?.close()
  }, [])
  return <dialog ref={dialog} className="modal" aria-labelledby={headingId} onCancel={event => {
    event.preventDefault()
    if (!busy) close()
  }}>
    <div className="modal-heading">
      <h2 id={headingId}>{title}</h2>
      <Button variant="plain" aria-label="關閉" disabled={busy} onClick={close}><X size={20} /></Button>
    </div>
    {children}
  </dialog>
}

export function ConfirmDialog({ title, text, confirm, busy, error, close }: {
  title: string; text: string; confirm: () => void; busy: boolean; error: string; close: () => void
}) {
  return <Modal title={title} close={close} busy={busy}>
    <p className="muted mb-4">{text}</p><Failure message={error} />
    <div className="actions justify-end mt-5">
      <Button variant="secondary" disabled={busy} onClick={close}>返回</Button>
      <Button variant="danger" disabled={busy} onClick={confirm}>{busy ? "處理中" : title}</Button>
    </div>
  </Modal>
}

const ToastContext = createContext<(message: string) => void>(() => {})

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<{ message: string }>()
  useEffect(() => {
    if (!toast) return
    const timeout = window.setTimeout(() => setToast(undefined), 3500)
    return () => window.clearTimeout(timeout)
  }, [toast])
  return <ToastContext.Provider value={message => setToast({ message })}>
    {children}
    <div className="toast-region" aria-live="polite">
      {toast && <div className="toast"><CircleCheck size={19}/>{toast.message}</div>}
    </div>
  </ToastContext.Provider>
}

export const useToast = () => useContext(ToastContext)
