import { useState } from "react"
import { api, query } from "../../shared/api"
import { useAction, useResource } from "../../shared/hooks"
import { Button, ConfirmDialog, Field, FilterPanel, Input, PageHeading, Pager, Result, Select, Table } from "../../shared/ui"

type Row = Record<string, string | number>
type Page = { items: Row[]; total: number; page_size: number }
const labels: Record<string,string> = {
  sponsor_id:"贊助商編號", equipment_id:"器材編號", user_id:"人員編號", market_id:"市集編號",
  sponsor_name:"贊助商名稱", contact_name:"聯絡人", phone:"電話", email:"電子郵件", sponsor_amount:"贊助金額",
  sponsor_content:"實物贊助", equipment_name:"器材名稱", total_qty:"可調度總數", qty:"配置數量",
  duty:"職務", user_name:"姓名", status:"狀態", product_id:"商品編號", product_name:"商品",
  quantity:"成交件數", revenue:"成交金額", orders:"成交訂單", vendors:"成交攤商", booths:"全部攤位",
  assigned:"有效分配攤位", sponsorship:"現金贊助",
}
function Grid({rows, columns}:{rows:Row[];columns:string[]}) {
  if (!rows.length) return <p>尚無資料</p>
  return <Table columns={columns.map(k => labels[k] ?? k)}>{rows.map((row,i) =>
    <tr key={i}>{columns.map(k=><td key={k}>{row[k] ?? "—"}</td>)}</tr>)}</Table>
}

type Report = {orders:number;vendors:number;quantity:number;revenue:number;products:Row[];applications:Record<string,number>;assignment_rate:number;items:Row[];total:number;page_size:number}
function Sales({market}:{market?:string}) {
  const [start,setStart]=useState(""), [end,setEnd]=useState(""), [product,setProduct]=useState(""), [event,setEvent]=useState(""), [page,setPage]=useState(1)
  const path=market ? "/analytics/markets/"+market+"/overview" : "/analytics/vendors/me/sales"
  const result=useResource<Report>(path+query({start,end,page,product_id:product,market_id:event}))
  return <section><PageHeading title={market?"市集營運統計":"品牌銷售統計"} detail="成交依臺北取貨完成日期及成交單價計算。"/>
    <FilterPanel><Field label="起日"><Input type="date" value={start} onChange={e=>{setStart(e.target.value);setPage(1)}}/></Field>
    <Field label="迄日"><Input type="date" value={end} onChange={e=>{setEnd(e.target.value);setPage(1)}}/></Field>
    {!market && <><Field label="市集編號"><Input type="number" min="1" value={event} onChange={e=>{setEvent(e.target.value);setPage(1)}}/></Field>
    <Field label="商品編號"><Input type="number" min="1" value={product} onChange={e=>{setProduct(e.target.value);setPage(1)}}/></Field></>}</FilterPanel>
    <Result resource={result}>{r=><><Grid rows={[r as unknown as Row]} columns={market?["orders","vendors","quantity","revenue","sponsorship","booths","assigned"]:["orders","quantity","revenue"]}/>
      {market && <><p>目前有效分配攤位占全場攤位 {(100*r.assignment_rate).toFixed(1)}%。</p><p>申請狀態　{Object.entries(r.applications).map(([s,n])=>s+" "+n).join("、")||"尚無申請"}</p></>}
      <h3>商品銷量排行</h3><Grid rows={r.products??r.items} columns={["product_id","product_name","quantity","revenue"]}/>
      {!market && <Pager page={page} pageSize={r.page_size} total={r.total} onChange={setPage}/>}</>}</Result></section>
}
export function VendorAnalytics(){return <Sales/>}

type Shift={market_id:number;market_name:string;venue:string;start_date:string;end_date:string;status:string;duty:string;sessions:{session_date:string;start_time:string;end_time:string}[]}
export function StaffAssignments(){
  const shifts=useResource<Shift[]>("/staff/me")
  return <><PageHeading title="工作人員工作區" detail="我的市集指派與營業時段（臺北時間）"/><Result resource={shifts}>{rows=>rows.length?rows.map(s=><article className="panel" key={s.market_id}><h2>{s.market_name} {s.status==="Cancelled"?"（已取消）":""}</h2><p>{s.duty} · {s.venue}</p><p>{s.start_date} 至 {s.end_date}</p>{s.sessions.map(t=><p key={t.session_date+t.start_time}>{t.session_date}　{t.start_time} 至 {t.end_time}</p>)}</article>):<p>尚無指派</p>}</Result></>
}

type Kind = "sponsors"|"staff"|"equipment"
const config = {
  sponsors:{title:"贊助商",id:"sponsor_id",name:"sponsor_name",master:["sponsor_name","contact_name","phone","email"],fields:["sponsor_amount","sponsor_content"]},
  staff:{title:"工作人員",id:"user_id",name:"user_name",master:[],fields:["duty"]},
  equipment:{title:"器材",id:"equipment_id",name:"equipment_name",master:["equipment_name","total_qty"],fields:["qty"]},
}
function Fields({keys,row}:{keys:string[];row?:Row}){
  return <>{keys.map(k=><Field key={k} label={labels[k]}><Input name={k} defaultValue={row?.[k]??""}
    required={["duty","qty","sponsor_name","equipment_name","total_qty"].includes(k)}
    type={["qty","total_qty","sponsor_amount"].includes(k)?"number":"text"} min={k==="qty"?1:0} step={k==="sponsor_amount"?"0.01":undefined}/></Field>)}</>
}
function values(form:HTMLFormElement){
  const data:Record<string,string|number|null>={}
  new FormData(form).forEach((v,k)=>{data[k]=["qty","total_qty","sponsor_amount"].includes(k)?Number(v):String(v)||null})
  return data
}
function Resources({kind,market,closed}:{kind:Kind;market:string;closed:boolean}){
  const c=config[kind], [page,setPage]=useState(1), [id,setId]=useState(""), [confirm,setConfirm]=useState(false), [notice,setNotice]=useState("")
  const base="/"+kind, link=base+"/markets/"+market
  const masters=useResource<Page>(kind==="staff"?null:base+query({page}))
  const eligible=useResource<Row[]>(kind==="staff"?"/staff/eligible":null)
  const assignments=useResource<Row[]>(link)
  const choices=kind==="staff"?eligible.data:masters.data?.items
  const selected=choices?.find(r=>String(r[c.id])===id), existing=assignments.data?.find(r=>String(r[c.id])===id)
  const action=useAction()
  function change(path:string,method:string,body?:unknown){
    setNotice("")
    void action.run(async()=>{await api(path,{method,body});masters.reload();eligible.reload();assignments.reload();setConfirm(false);setNotice("已儲存變更")})
  }
  return <section><h2>{c.title}</h2><Field label={"選擇"+c.title}><Select value={id} onChange={e=>{setId(e.target.value);setNotice("")}}>
    <option value="">{kind==="staff"?"請選擇":"新增主檔"}</option>{choices?.map(r=><option key={r[c.id]} value={r[c.id]}>{r[c.name]} {r.status}</option>)}</Select></Field>
    {masters.data && <Pager page={page} pageSize={masters.data.page_size} total={masters.data.total} onChange={p=>{setPage(p);setId("")}}/>}
    <p role="alert">{action.error||masters.error||eligible.error}</p><p role="status">{notice}</p>
    {kind!=="staff" && <form key={kind+id} onSubmit={e=>{e.preventDefault();change(base+(id?"/"+id:""),id?"PUT":"POST",values(e.currentTarget))}}>
      <Fields keys={c.master} row={selected}/><Button type="submit" disabled={action.busy}>{id?"更新主檔":"新增主檔"}</Button>
      {selected && <Button disabled={action.busy} variant="secondary" onClick={()=>change(base+"/"+id+"/status","PATCH",{status:selected.status==="Active"?"Inactive":"Active"})}>{selected.status==="Active"?"停用":"啟用"}</Button>}</form>}
    <h3>本場配置</h3><Result resource={assignments}>{rows=><Grid rows={rows} columns={[c.id,...(kind==="staff"?["user_name"]:[]),...c.fields]}/>}</Result>
    {!closed && id && <form key={market+id+JSON.stringify(existing)} onSubmit={e=>{e.preventDefault();change(link+"/"+id,"PUT",values(e.currentTarget))}}>
      <Fields keys={c.fields} row={existing}/><Button type="submit" disabled={action.busy}>儲存配置</Button>
      {existing && <Button variant="danger" onClick={()=>setConfirm(true)}>解除配置</Button>}</form>}
    {closed && <p>此市集已結束或取消，配置僅供查詢。</p>}
    {confirm && <ConfirmDialog title="解除配置" text="確定解除這筆市集配置？" busy={action.busy} error={action.error} close={()=>setConfirm(false)} confirm={()=>change(link+"/"+id,"DELETE")}/>}</section>
}
export function Operations(){
  const [kind,setKind]=useState<Kind|"report">("report"), [market,setMarket]=useState(""), [page,setPage]=useState(1)
  const markets=useResource<Page>("/markets"+query({internal:true,page}))
  return <><PageHeading title="報表與營運"/><Result resource={markets}>{data=>{
    const current=data.items.find(m=>String(m.market_id)===market)??data.items[0]
    if(!current)return <p>尚無市集</p>
    return <><Field label="選擇市集"><Select value={current.market_id} onChange={e=>setMarket(e.target.value)}>{data.items.map(m=><option key={m.market_id} value={m.market_id}>{m.market_name} · {m.status}</option>)}</Select></Field>
      <Pager page={page} pageSize={data.page_size} total={data.total} onChange={setPage}/><div className="actions">{(["report","sponsors","staff","equipment"] as const).map(k=><Button key={k} variant={k===kind?"primary":"secondary"} onClick={()=>setKind(k)}>{k==="report"?"營運報表":config[k].title}</Button>)}</div>
      {kind==="report"?<Sales market={String(current.market_id)}/>:<Resources key={kind+current.market_id} kind={kind} market={String(current.market_id)} closed={["Cancelled","Finished"].includes(String(current.status))}/>}</>
  }}</Result></>
}
