import { expect, test, type Page } from "@playwright/test"
import { randomUUID } from "node:crypto"

async function login(page:Page,role:string){
  await page.goto("/login")
  await page.getByLabel("電子郵件").fill(role+"@example.com")
  await page.getByLabel("密碼",{exact:true}).fill("MarketDemo!2026")
  await page.getByRole("button",{name:"登入",exact:true}).click()
  await expect(page.getByRole("link",{name:"我的帳號",exact:true})).toBeVisible()
}
async function chooseResource(page:Page,kind:string,label:string){
  const section=page.locator("section").filter({has:page.getByRole("heading",{name:kind,exact:true})})
  const select=section.getByLabel("選擇"+kind)
  await expect(select.locator("option")).not.toHaveCount(1)
  while(await section.getByRole("option",{name:label,exact:true}).count()===0){
    const next=section.getByRole("button",{name:"下一頁",exact:true})
    await expect(next).toBeEnabled()
    const first=select.locator("option").nth(1)
    const previous=await first.getAttribute("value")
    await next.click()
    await expect.poll(async()=> (await first.getAttribute("value"))!==previous).toBe(true)
  }
  await select.selectOption({label})
}

test("Organizer assigns resources, sees capacity conflict and reads sales",async({page})=>{
  await login(page,"organizer")
  await page.goto("/organizer/operations")
  const market=page.getByLabel("選擇市集")
  while(await page.getByRole("option",{name:"圓山週末農夫市集 · Ready",exact:true}).count()===0){
    const next=page.getByRole("button",{name:"下一頁",exact:true})
    await expect(next).toBeEnabled()
    const first=market.locator("option").first()
    const previous=await first.getAttribute("value")
    await next.click()
    await expect.poll(async()=> (await first.getAttribute("value"))!==previous).toBe(true)
  }
  await market.selectOption({label:"圓山週末農夫市集 · Ready"})
  await page.getByRole("button",{name:"器材",exact:true}).click()
  const name="驗收器材"+randomUUID().slice(0,7)
  await page.getByLabel("器材名稱").fill(name)
  await page.getByLabel("可調度總數").fill("2")
  const refreshed=page.waitForResponse(r=>new URL(r.url()).pathname==="/api/v1/equipment" && r.request().method()==="GET")
  await page.getByRole("button",{name:"新增主檔"}).click()
  await refreshed
  await expect(page.getByRole("status")).toHaveText("已儲存變更")
  await chooseResource(page,"器材",name+" Active")
  const quantity = page.getByRole("spinbutton", { name: "配置數量", exact: true })
  await quantity.fill("3")
  await page.getByRole("button",{name:"儲存配置"}).click()
  await expect(page.getByRole("alert")).toContainText("需要 3 件")
  await quantity.fill("2")
  await page.getByRole("button",{name:"儲存配置"}).click()
  await expect(page.getByRole("button",{name:"解除配置"})).toBeVisible()
  await page.getByRole("button",{name:"贊助商",exact:true}).click()
  await chooseResource(page,"贊助商","社區示範協會 Active")
  await page.getByRole("spinbutton", { name: "贊助金額", exact: true }).fill("500")
  await page.getByRole("button",{name:"儲存配置"}).click()
  await expect(page.getByRole("cell",{name:"500",exact:true})).toBeVisible()
  await page.getByRole("button",{name:"工作人員",exact:true}).click()
  await page.getByLabel("選擇工作人員").selectOption({label:"市集工作人員"})
  await page.getByRole("textbox", { name: "職務", exact: true }).fill("報到")
  await page.getByRole("button",{name:"儲存配置"}).click()
  await expect(page.getByRole("cell",{name:"報到"})).toBeVisible()
  await page.getByRole("button",{name:"營運報表"}).click()
  await expect(page.getByRole("cell",{name:"500",exact:true})).toBeVisible()
})
test("Staff and Vendor inspect their own assignments and sales",async({page})=>{
  await login(page,"staff")
  await page.goto("/staff/assignments")
  await expect(page.getByText(/入口引導/)).toBeVisible()
  await page.context().clearCookies()
  await login(page,"vendor")
  await page.goto("/vendor/analytics")
  await expect(page.getByRole("cell",{name:"紅心芭樂"})).toBeVisible()
})
