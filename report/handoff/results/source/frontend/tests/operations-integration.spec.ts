import { randomUUID } from "node:crypto"
import { expect, test, type Page, type APIResponse } from "@playwright/test"

const prefix = "/api/v1"
const password = "MarketDemo!2026"
async function session(page: Page, email: string) {
  const result = await page.request.post(prefix+"/auth/login", {data:{email,password}})
  expect(result.status()).toBe(200)
}
async function record(response: Promise<APIResponse>) {
  const result = await response
  expect(result.ok(), await result.text()).toBeTruthy()
  return result.json()
}
test("two organizers claim one booth, two buyers reserve one item, D reconciles the sale",async({browser})=>{
  const pages = await Promise.all(Array.from({length:4},()=>browser.newPage()))
  const [admin,rival,vendor,buyer]=pages
  try {
    await Promise.all([session(admin,"organizer@example.com"),session(rival,"multi@example.com"),
      session(vendor,"vendor@example.com"),session(buyer,"customer@example.com")])
    const now=Date.now(), tag=randomUUID().slice(0,8)
    const day=new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Taipei"}).format(new Date(now))
    const post=(p:Page,path:string,data:unknown)=>p.request.post(prefix+path,{data})
    const venue=await record(post(admin,"/venues",{venue_name:"競爭驗收 "+tag,address:"測試路 1 號"}))
    const draft={venue_id:venue.venue_id,market_name:"跨模組驗收 "+tag,start_date:day,end_date:day,
      application_start:new Date(now-86400000).toISOString(),application_end:new Date(now+3600000).toISOString()}
    const market=await record(post(admin,"/markets",draft))
    const mid=market.market_id, path=prefix+"/markets/"+mid
    const status=(s:string)=>record(admin.request.patch(path+"/status",{data:{status:s}}))
    await status("Applying")
    const application=await record(post(vendor,"/applications",{market_id:mid}))
    await record(admin.request.patch(prefix+"/applications/"+application.application_id+"/review",{data:{status:"Approved"}}))
    const booth=await record(post(admin,"/booths",{market_id:mid,booth_no:"A1",rental_fee:"0"}))
    const claims=await Promise.all([admin,rival].map(p=>post(p,"/assignments",{application_id:application.application_id,booth_id:booth.booth_id})))
    expect(claims.map(r=>r.status()).sort()).toEqual([201,409])
    const assignment=(await claims.find(r=>r.status()===201)!.json()).assignment_id
    const category=await record(post(admin,"/products/categories",{category_name:"競爭 "+tag}))
    const product=await record(post(vendor,"/products",{category_id:category.category_id,product_name:"最後一件 "+tag,base_price:"33"}))
    await record(admin.request.put(path,{data:{...draft,application_start:new Date(now-3*86400000).toISOString(),
      application_end:new Date(now-2*86400000).toISOString()}}))
    await record(post(admin,"/markets/"+mid+"/sessions",{session_date:day,start_time:"00:00",end_time:"23:59:59"}))
    await status("Ready")
    await status("Ongoing")
    await record(vendor.request.put(prefix+"/inventory/"+assignment+"/"+product.product_id,{data:{selling_price:"33",stocked_qty:1}}))
    for(const p of [buyer,rival]){
      await p.goto("/markets/"+mid)
      await p.getByRole("button",{name:"加入預訂"}).click()
    }
    const baskets=[buyer,rival].map(p=>p.getByRole("region",{name:"預訂清單"}))
    const replies=Promise.all([buyer,rival].map(p=>p.waitForResponse(r=>r.url().endsWith("/api/v1/orders")&&r.request().method()==="POST")))
    await Promise.all(baskets.map(b=>b.getByRole("button",{name:"送出預訂"}).click()))
    const orders=await replies
    expect(orders.map(r=>r.status()).sort()).toEqual([201,409])
    const id=(await orders.find(r=>r.status()===201)!.json()).order_id
    await vendor.goto("/vendor/orders")
    await vendor.getByRole("article",{name:"訂單 #"+id,exact:true}).getByRole("button",{name:"確認取貨"}).click()
    await vendor.getByRole("button",{name:"確認已取貨"}).click()
    await expect.poll(async()=>Number((await record(admin.request.get(prefix+"/analytics/markets/"+mid+"/overview"))).revenue)).toBe(33)
    await status("Finished")
  } finally {
    await Promise.all(pages.map(p=>p.context().close()))
  }
})
