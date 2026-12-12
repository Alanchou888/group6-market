import { randomUUID } from "node:crypto"
import { expect, type Page, test } from "@playwright/test"

const demoPassword = "MarketDemo!2026"

async function signIn(page: Page, email: string, password = demoPassword) {
  await page.goto("/login")
  await page.getByLabel("電子郵件").fill(email)
  await page.getByLabel("密碼", { exact: true }).fill(password)
  await page.getByRole("button", { name: "登入", exact: true }).click()
  await expect(page.getByRole("link", { name: "我的帳號", exact: true })).toBeVisible()
}

test("clear resets unsubmitted and submitted venue, date and status filters", async ({ page }) => {
  await page.goto("/markets")
  const keywords = page.getByRole("searchbox", { name: "關鍵字" })
  const venue = page.getByRole("combobox", { name: "場地", exact: true })
  const status = page.getByRole("combobox", { name: "狀態", exact: true })
  const start = page.getByLabel("起始日期")
  const end = page.getByLabel("結束日期")
  await keywords.fill("松菸")
  await venue.selectOption({ label: "松山文創園區" })
  await status.selectOption("Applying")
  await start.fill("2000-01-01")
  await end.fill("2000-01-02")
  await page.getByRole("button", { name: "清除" }).click()
  await expect(keywords).toHaveValue("")
  await expect(venue).toHaveValue("")
  await expect(status).toHaveValue("")
  await expect(start).toHaveValue("")
  await expect(end).toHaveValue("")

  await venue.selectOption({ label: "松山文創園區" })
  await status.selectOption("Applying")
  await page.getByRole("button", { name: "搜尋", exact: true }).click()
  await expect(page.getByRole("link", { name: "松菸手作生活集", exact: true })).toBeVisible()
  await expect(page.getByText("1 場市集", { exact: true })).toBeVisible()
  await start.fill("2000-01-01")
  await end.fill("2000-01-02")
  await page.getByRole("button", { name: "搜尋", exact: true }).click()
  await expect(page.getByText("找不到符合條件的市集。")).toBeVisible()
  await page.getByRole("button", { name: "清除" }).click()
  await expect(page).toHaveURL(/\/markets$/)
  await expect(venue).toHaveValue("")
  await expect(status).toHaveValue("")
  await expect(page.getByRole("article").first()).toBeVisible()
})

test("public results paginate records loaded from the back end", async ({ page, request }) => {
  const suffix = randomUUID().slice(0, 10)
  const title = `分頁驗收 ${suffix}`
  const login = await request.post("/api/v1/auth/login", {
    data: { email: "organizer@example.com", password: demoPassword },
  })
  expect(login.status()).toBe(200)
  const venue = await request.post("/api/v1/venues", { data: { venue_name: title, address: "示範路 777 號" } })
  expect(venue.status()).toBe(201)
  const venueId: number = (await venue.json()).venue_id
  for (let index = 1; index <= 13; index++) {
    const day = `2098-02-${String(index).padStart(2, "0")}`
    const market = await request.post("/api/v1/markets", { data: {
      venue_id: venueId, market_name: `${title} 第 ${index} 場`, start_date: day, end_date: day,
      application_start: "2098-01-01T10:00:00+08:00", application_end: "2098-01-31T18:00:00+08:00",
    } })
    expect(market.status()).toBe(201)
    const published = await request.patch(`/api/v1/markets/${(await market.json()).market_id}/status`, { data: { status: "Applying" } })
    expect(published.status()).toBe(200)
  }
  await page.goto(`/markets?${new URLSearchParams({ q: title })}`)
  await expect(page.getByText("13 場市集", { exact: true })).toBeVisible()
  await expect(page.getByRole("article")).toHaveCount(12)
  await page.getByRole("button", { name: "下一頁" }).click()
  await expect(page.getByRole("article")).toHaveCount(1)
  await expect(page.getByRole("link", { name: `${title} 第 13 場` })).toBeVisible()
  await page.getByRole("button", { name: "上一頁" }).click()
  await expect(page.getByRole("article")).toHaveCount(12)
})

test("an organizer cannot remove a session with orders and can dismiss the message", async ({ page }) => {
  await signIn(page, "organizer@example.com")
  await page.getByRole("navigation", { name: "主辦後台" }).getByRole("link", { name: "市集活動" }).click()
  await page.getByLabel("搜尋關鍵字").fill("小農秋收交換會")
  await page.getByRole("row").filter({ hasText: "小農秋收交換會" }).getByRole("link", { name: "管理時段" }).click()
  await page.getByRole("button", { name: "移除", exact: true }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByRole("button", { name: "移除時段", exact: true }).click()
  await expect(dialog.getByRole("alert")).toContainText("已有訂單")
  await page.keyboard.press("Escape")
  await expect(dialog).toHaveCount(0)
  await expect(page.getByRole("cell", { name: "10:00" })).toBeVisible()
})

test("an invalidated session returns a signed-in browser to login", async ({ page, request }) => {
  const email = `revocation-${randomUUID().slice(0, 12)}@example.com`
  const registered = await request.post("/api/v1/auth/register", {
    data: { email, user_name: "會話驗收帳號", password: "BrowserRevocation!2026" },
  })
  expect(registered.status()).toBe(201)
  const accountId: number = (await registered.json()).user_id
  await signIn(page, email, "BrowserRevocation!2026")
  await expect(page.getByRole("heading", { name: "個人資料" })).toBeVisible()
  const admin = await request.post("/api/v1/auth/login", {
    data: { email: "organizer@example.com", password: demoPassword },
  })
  expect(admin.status()).toBe(200)
  const suspension = await request.patch(`/api/v1/users/${accountId}/access`, { data: { roles: ["Customer"], status: "Inactive" } })
  expect(suspension.status()).toBe(200)
  await page.getByLabel("姓名").fill("停用後的變更")
  await page.getByRole("button", { name: "儲存個人資料" }).click()
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByRole("heading", { name: "登入集日" })).toBeVisible()
})

test("mobile organizer navigation opens and shows registered extension destinations", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await signIn(page, "multi@example.com")
  const mobileMenu = page.getByRole("button", { name: "主辦後台" })
  await expect(mobileMenu).toHaveAttribute("aria-expanded", "false")
  await mobileMenu.click()
  await page.getByRole("link", { name: /報表與營運/ }).click()
  await expect(page.getByRole("heading", { name: "報表與營運" })).toBeVisible()
  await expect(page.getByLabel("選擇市集")).toBeVisible()
  await page.getByLabel("切換角色").selectOption("Vendor")
  await page.getByRole("button", { name: "攤商工作區" }).click()
  await page.getByRole("link", { name: /商品與庫存/ }).click()
  await expect(page.getByRole("heading", { name: "商品與庫存" })).toBeVisible()
  await expect(page.getByText("此功能由 C 模組開發，目前待整合。")).toHaveCount(0)
  await page.goto("/a-page-that-does-not-exist")
  await expect(page.getByRole("heading", { name: "找不到頁面" })).toBeVisible()
  await page.getByRole("link", { name: "返回首頁" }).click()
  await expect(page.getByRole("heading", { name: "近期市集" })).toBeVisible()
})

test("organizer status buttons and a venue date conflict appear correctly in the UI", async ({ page, request }) => {
  const venueName = `狀態驗收場地 ${randomUUID().slice(0, 10)}`
  const login = await request.post("/api/v1/auth/login", {
    data: { email: "organizer@example.com", password: demoPassword },
  })
  expect(login.status()).toBe(200)
  const venue = await request.post("/api/v1/venues", { data: { venue_name: venueName, address: "示範路 78 號" } })
  expect(venue.status()).toBe(201)
  const existing = await request.post("/api/v1/markets", { data: {
    venue_id: (await venue.json()).venue_id, market_name: "已佔用的場次", start_date: "2097-04-09", end_date: "2097-04-09",
    application_start: "2097-04-01T09:00:00+08:00", application_end: "2097-04-08T10:00:00+08:00",
  } })
  expect(existing.status()).toBe(201)

  await signIn(page, "organizer@example.com")
  await page.goto("/organizer/markets/new")
  await page.getByRole("textbox", { name: "活動名稱" }).fill("狀態流程驗收")
  await page.getByRole("combobox", { name: "場地", exact: true }).selectOption({ label: venueName })
  await page.getByLabel("活動開始日").fill("2097-04-09")
  await page.getByLabel("活動結束日").fill("2097-04-10")
  await page.getByLabel("開放申請時間").fill("2097-04-01T09:00")
  await page.getByLabel("申請截止時間").fill("2097-04-08T10:00")
  await page.getByRole("button", { name: "儲存市集" }).click()
  await expect(page.getByRole("alert")).toContainText("已有日期重疊的市集")
  await page.getByLabel("活動開始日").fill("2097-04-10")
  await page.getByRole("button", { name: "儲存市集" }).click()
  await expect(page.getByRole("heading", { name: "狀態流程驗收" })).toBeVisible()

  for (const action of ["開放報名", "結束報名", "開始營業", "結束活動"]) {
    await page.getByRole("button", { name: action, exact: true }).click()
  }
  await expect(page.getByText("已結束", { exact: true })).toBeVisible()
  await page.getByRole("link", { name: "查看公開頁" }).click()
  await expect(page.getByText("已結束", { exact: true })).toBeVisible()
})
