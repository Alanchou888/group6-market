import { Empty, LinkButton, PageHeading } from "../../shared/ui"

export function PendingModule({ title, owner }: { title: string; owner: "B" | "C" | "D" }) {
  return <>
    <PageHeading title={title}/>
    <Empty title={`此功能由 ${owner} 模組開發，目前待整合。`}/>
  </>
}

export function NotFound() {
  return <div className="content-wrap">
    <PageHeading title="找不到頁面"/>
    <LinkButton to="/">返回首頁</LinkButton>
  </div>
}
