import { useResource } from "../../shared/hooks"
import type { Page } from "../../shared/types"
import {
  type ApplicationStatus, type AssignmentStatus, type BoothStatus, type Category,
  applicationLabel, assignmentLabel, boothLabel,
} from "./types"
import "./vendor-booth.css"

type Kind = { kind: "application"; status: ApplicationStatus } | { kind: "booth"; status: BoothStatus } | { kind: "assignment"; status: AssignmentStatus }

/** 與共用 StatusBadge 同款樣式，顯示 B 的審核、攤位與分配狀態。 */
export function FlowBadge(props: Kind) {
  const label = props.kind === "application" ? applicationLabel[props.status]
    : props.kind === "booth" ? boothLabel[props.status] : assignmentLabel[props.status]
  return <span className={`status status--${props.kind}-${props.status.toLowerCase()}`}>{label}</span>
}

export function money(value: string | number): string {
  return `NT$ ${Number(value).toLocaleString("zh-TW", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`
}

export function useCategories() {
  return useResource<Page<Category>>("/products/categories?page_size=100")
}
