import { randomUUID } from "node:crypto"
import { type APIRequestContext, type Browser, expect, type Page, test } from "@playwright/test"

const demoPassword = "MarketDemo!2026"
const marketName = "松菸手作生活集"

async function login(page: Page, email: string, password = demoPassword) {
  await page.goto("/login")
  await page.getByLabel("電子郵件").fill(email)
  await page.getByLabel("密碼", { exact: true }).fill(password)
  await page.getByRole("button", { name: "登入", exact: true }).click()
  await expect(page.getByRole("link", { name: "我的帳號", exact: true })).toBeVisible()
}

/** 註冊會員，再以 Organizer 授予 Vendor 角色（沿用 A 的授權流程）。 */
async function newVendorAccount(request: APIRequestContext, label: string) {
  const email = `${label}-${randomUUID().slice(0, 8)}@example.com`
  const registered = await request.post("/api/v1/auth/register", { data: { user_name: label, email, password: demoPassword } })
  expect(registered.status()).toBe(201)
  const userId: number = (await registered.json()).user_id
  expect((await request.post("/api/v1/auth/login", { data: { email: "organizer@example.com", password: demoPassword } })).status()).toBe(200)
  const granted = await request.patch(`/api/v1/users/${userId}/access`, { data: { status: "Active", roles: ["Customer", "Vendor"] } })
  expect(granted.status()).toBe(200)
  return email
}

async function organizerPage(browser: Browser) {
  const context = await browser.newContext()
  const page = await context.newPage()
  await login(page, "organizer@example.com")
  await page.goto("/organizer/vendors")
  await expect(page.getByRole("heading", { name: "攤商與攤位" })).toBeVisible()
  const label = `${marketName}（開放報名）`
  while (await page.getByRole("option", { name: label, exact: true }).count() === 0) {
    const next = page.getByRole("group", { name: "市集分頁" }).getByRole("button", { name: "下一頁", exact: true })
    await expect(next).toBeEnabled()
    const first = page.getByLabel("市集", { exact: true }).locator("option").first()
    const previous = await first.getAttribute("value")
    await next.click()
    await expect.poll(async () => (await first.getAttribute("value")) !== previous).toBe(true)
  }
  await page.getByLabel("市集", { exact: true }).selectOption({ label: `${marketName}（開放報名）` })
  return page
}

test("vendor manages brand and products, applies; organizer builds booths, reviews, assigns, cancels and reassigns", async ({ page, browser, request }) => {
  const unique = randomUUID().slice(0, 6)
  const brand = `瀏覽器攤商 ${unique}`
  const vendorEmail = await newVendorAccount(request, "vendor-e2e")

  // ---- Vendor：建立品牌、商品並申請攤位
  await login(page, vendorEmail)
  await page.goto("/vendor")
  await expect(page.getByRole("heading", { name: "建立品牌資料" })).toBeVisible()
  await page.getByLabel("品牌名稱").fill(brand)
  await page.getByLabel("聯絡電話").fill("0912-345678")
  await page.getByLabel("品牌介紹").fill("自然染布與手縫小物")
  await page.getByRole("button", { name: "建立品牌" }).click()
  await expect(page.getByText("品牌已建立")).toBeVisible()
  await expect(page.getByRole("heading", { name: "品牌資料" })).toBeVisible()

  const sidebar = page.getByRole("navigation", { name: "攤商工作區" })
  await sidebar.getByRole("link", { name: "商品管理" }).click()
  await page.getByRole("button", { name: "新增商品" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("商品名稱").fill(`藍染手帕 ${unique}`)
  await dialog.getByLabel("商品分類").selectOption({ label: "農產" })
  await dialog.getByLabel("基本售價").fill("280")
  await dialog.getByRole("button", { name: "儲存商品" }).click()
  await expect(page.getByText("商品已新增")).toBeVisible()
  const productRow = page.getByRole("row", { name: new RegExp(`藍染手帕 ${unique}`) })
  await expect(productRow).toContainText("NT$ 280")
  await productRow.getByRole("button", { name: "停用" }).click()
  await dialog.getByRole("button", { name: "停用商品" }).click()
  await expect(productRow.getByText("停用", { exact: true })).toBeVisible()
  await productRow.getByRole("button", { name: "啟用" }).click()
  await dialog.getByRole("button", { name: "啟用商品" }).click()
  await expect(productRow.getByText("啟用", { exact: true })).toBeVisible()

  await sidebar.getByRole("link", { name: "攤位申請" }).click()
  await page.getByRole("row", { name: new RegExp(marketName) }).getByRole("button", { name: "申請攤位" }).click()
  await dialog.getByLabel("申請說明").fill("需要一張桌子")
  await dialog.getByRole("button", { name: "送出申請" }).click()
  await expect(page.getByText("申請已送出")).toBeVisible()
  const myApplication = page.getByRole("region", { name: /送出時間/ }).getByRole("row", { name: new RegExp(marketName) })
  await expect(myApplication).toContainText("待審核")
  await myApplication.getByRole("button", { name: "修改說明" }).click()
  await dialog.getByLabel("申請說明").fill("需要一張桌子與電源")
  await dialog.getByRole("button", { name: "儲存說明" }).click()
  await expect(myApplication).toContainText("需要一張桌子與電源")

  // ---- Organizer：建攤、審核、分配、取消、重新分配
  const admin = await organizerPage(browser)
  const adminDialog = admin.getByRole("dialog")
  for (const no of [`E${unique}`, `F${unique}`]) {
    await admin.getByRole("button", { name: "新增攤位" }).click()
    await adminDialog.getByLabel("攤位編號").fill(no)
    await adminDialog.getByLabel("區域").fill("驗收區")
    await adminDialog.getByLabel("租金").fill("600")
    await adminDialog.getByRole("button", { name: "儲存攤位" }).click()
    await expect(admin.getByRole("row", { name: new RegExp(no) })).toBeVisible()
  }
  await admin.getByRole("button", { name: "新增攤位" }).click()
  await adminDialog.getByLabel("攤位編號").fill(`E${unique}`)
  await adminDialog.getByLabel("租金").fill("1")
  await adminDialog.getByRole("button", { name: "儲存攤位" }).click()
  await expect(adminDialog.getByRole("alert")).toContainText("相同的攤位編號")
  await adminDialog.getByRole("button", { name: "返回" }).click()

  await admin.getByRole("tab", { name: "申請審核" }).click()
  await admin.getByRole("searchbox").fill(brand)
  const reviewRow = admin.getByRole("row", { name: new RegExp(brand) })
  await reviewRow.getByRole("button", { name: "通過" }).click()
  await adminDialog.getByRole("button", { name: "通過" }).click()
  await expect(reviewRow).toContainText("已通過")
  await reviewRow.getByRole("button", { name: "分配攤位" }).click()
  await adminDialog.getByLabel("攤位").selectOption({ label: `E${unique}・驗收區・NT$ 600` })
  await adminDialog.getByRole("button", { name: "確認分配" }).click()
  await expect(admin.getByText("攤位已分配")).toBeVisible()
  await expect(reviewRow).toContainText(`E${unique}`)

  await admin.getByRole("tab", { name: "攤位" }).click()
  await admin.getByRole("row", { name: new RegExp(`E${unique}`) }).getByRole("button", { name: "關閉" }).click()
  await adminDialog.getByRole("button", { name: "關閉攤位" }).click()
  await expect(adminDialog.getByRole("alert")).toContainText("生效中的分配")
  await adminDialog.getByRole("button", { name: "返回" }).click()

  await admin.getByRole("tab", { name: "分配紀錄" }).click()
  await admin.getByRole("searchbox").fill(brand)
  await admin.getByRole("row", { name: new RegExp(`E${unique}`) }).getByRole("button", { name: "取消分配" }).click()
  await adminDialog.getByRole("button", { name: "取消分配" }).click()
  await expect(admin.getByText("分配已取消")).toBeVisible()
  await expect(admin.getByRole("row", { name: new RegExp(`E${unique}`) })).toContainText("已取消")

  await admin.getByRole("tab", { name: "申請審核" }).click()
  await admin.getByRole("searchbox").fill(brand)
  await reviewRow.getByRole("button", { name: "分配攤位" }).click()
  await adminDialog.getByLabel("攤位").selectOption({ label: `E${unique}・驗收區・NT$ 600` })
  await adminDialog.getByRole("button", { name: "確認分配" }).click()
  await expect(reviewRow).toContainText(`E${unique}`)

  await admin.getByRole("tab", { name: "分配紀錄" }).click()
  await admin.getByRole("searchbox").fill(brand)
  const activeRow = admin.getByRole("row", { name: new RegExp(`E${unique}.*生效中`) })
  await activeRow.getByRole("button", { name: "重新分配" }).click()
  await adminDialog.getByLabel("攤位").selectOption({ label: `F${unique}・驗收區・NT$ 600` })
  await adminDialog.getByRole("button", { name: "確認分配" }).click()
  await expect(admin.getByText("已重新分配攤位")).toBeVisible()
  await expect(admin.getByRole("row", { name: new RegExp(`F${unique}.*生效中`) })).toBeVisible()
  await expect(admin.getByRole("row", { name: new RegExp(`E${unique}.*已取消`) })).toHaveCount(2)

  await admin.getByRole("tab", { name: "攤位" }).click()
  await admin.getByRole("row", { name: new RegExp(`E${unique}`) }).getByRole("button", { name: "關閉" }).click()
  await adminDialog.getByRole("button", { name: "關閉攤位" }).click()
  await expect(admin.getByText("攤位已關閉")).toBeVisible()

  // ---- Vendor 看到分配結果；公開頁列出參展攤商
  await page.goto("/vendor/assignments")
  await expect(page.getByRole("row", { name: new RegExp(`F${unique}.*生效中`) })).toBeVisible()
  await expect(page.getByRole("row", { name: new RegExp(`E${unique}.*已取消`) })).toHaveCount(2)
  await page.getByRole("link", { name: "攤商品牌" }).click()
  await page.getByRole("searchbox").fill(brand)
  await page.getByRole("link", { name: brand }).click()
  await expect(page.getByRole("heading", { name: `藍染手帕 ${unique}` })).toBeVisible()
  await page.goto("/markets")
  await page.getByLabel("關鍵字").fill("松菸手作")
  await page.getByRole("combobox", { name: "狀態", exact: true }).selectOption("Applying")
  await page.getByRole("button", { name: "搜尋", exact: true }).click()
  await page.getByRole("link", { name: marketName, exact: true }).click()
  await expect(page.getByRole("heading", { name: "參展攤商" })).toBeVisible()
  await expect(page.getByRole("link", { name: brand })).toBeVisible()
})

test("vendors cannot see or change another vendor's data", async ({ page, request }) => {
  const ownerEmail = await newVendorAccount(request, "owner-e2e")
  const otherEmail = await newVendorAccount(request, "other-e2e")
  const owner = request  // 獨立於瀏覽器頁面的 Cookie
  expect((await owner.post("/api/v1/auth/login", { data: { email: ownerEmail, password: demoPassword } })).status()).toBe(200)
  expect((await owner.post("/api/v1/vendors", { data: { brand_name: `所有者 ${randomUUID().slice(0, 4)}`, phone: "0900" } })).status()).toBe(201)
  const product = await owner.post("/api/v1/products", { data: { category_id: 1, product_name: "私有商品", base_price: "99" } })
  expect(product.status()).toBe(201)
  const productId: number = (await product.json()).product_id
  const markets = await (await owner.get("/api/v1/markets?status=Applying")).json()
  const marketId: number = markets.items.find((item: { market_name: string }) => item.market_name === marketName).market_id
  const application = await owner.post("/api/v1/applications", { data: { market_id: marketId } })
  expect(application.status()).toBe(201)
  const applicationId: number = (await application.json()).application_id

  await login(page, otherEmail)
  await page.goto("/vendor/products")
  await expect(page.getByText("請先建立品牌資料")).toBeVisible()
  await page.goto("/vendor")
  await page.getByLabel("品牌名稱").fill(`旁觀者 ${randomUUID().slice(0, 4)}`)
  await page.getByLabel("聯絡電話").fill("0900")
  await page.getByRole("button", { name: "建立品牌" }).click()
  await expect(page.getByText("品牌已建立")).toBeVisible()
  await page.goto("/vendor/products")
  await expect(page.getByText("私有商品")).toHaveCount(0)
  await page.goto("/vendor/applications")
  await expect(page.getByText("尚未送出任何申請。")).toBeVisible()

  const other = page.context().request
  const edit = await other.put(`/api/v1/products/${productId}`, { data: { category_id: 1, product_name: "改掉", base_price: "1" } })
  expect(edit.status()).toBe(403)
  const withdraw = await other.post(`/api/v1/applications/${applicationId}/withdraw`)
  expect(withdraw.status()).toBe(403)
  const review = await other.patch(`/api/v1/applications/${applicationId}/review`, { data: { status: "Approved" } })
  expect(review.status()).toBe(403)
  await page.goto("/organizer/vendors")
  await expect(page.getByRole("alert")).toContainText("沒有此工作區的權限")
})
