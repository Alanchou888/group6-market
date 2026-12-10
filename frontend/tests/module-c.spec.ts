import { execFileSync } from "node:child_process"
import { randomUUID } from "node:crypto"
import { type APIRequestContext, type APIResponse, expect, type Page, request as playwrightRequest, test } from "@playwright/test"

/*
 * Module C browser flows. The market, booth, products, approved application and assignment are
 * created through the A and B APIs; results are read back from PostgreSQL with psql.
 * E2E_COMPOSE_PROJECT names the Compose project behind E2E_BASE_URL.
 */

const demoPassword = "MarketDemo!2026"
const project = process.env.E2E_COMPOSE_PROJECT ?? "group6-market"
const baseURL = process.env.E2E_BASE_URL ?? "http://127.0.0.1:8080"

function sql(statement: string): string {
  return execFileSync("docker", [
    "compose", "-p", project, "exec", "-T", "db", "sh", "-c",
    'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -At -q',
  ], { input: statement, encoding: "utf8" }).trim()
}

const taipeiDate = (time: number) => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Taipei" }).format(new Date(time))

async function signIn(page: Page, email: string) {
  await page.context().clearCookies()
  await page.goto("/login")
  await page.getByLabel("電子郵件").fill(email)
  await page.getByLabel("密碼", { exact: true }).fill(demoPassword)
  await page.getByRole("button", { name: "登入", exact: true }).click()
  await expect(page.getByRole("link", { name: "我的帳號", exact: true })).toBeVisible()
}

async function apiAs(email: string): Promise<APIRequestContext> {
  const context = await playwrightRequest.newContext({ baseURL })
  const login = await context.post("/api/v1/auth/login", { data: { email, password: demoPassword } })
  expect(login.status()).toBe(200)
  return context
}

async function expectStatus(response: Promise<APIResponse>, status = 201) {
  const result = await response
  expect(result.status(), await result.text()).toBe(status)
  return result.json()
}

const suffix = randomUUID().slice(0, 8)
const marketName = `預訂驗收市集 ${suffix}`
const guava = `驗收芭樂 ${suffix}`
const jam = `驗收果醬 ${suffix}`
const state = { marketId: 0, assignmentId: 0, guavaId: 0, jamId: 0, firstOrder: 0, secondOrder: 0 }

test.describe.serial("module C inventory, ordering and pickup", () => {
  test.beforeAll(async () => {
    const organizer = await apiAs("organizer@example.com")
    const vendor = await apiAs("vendor@example.com")
    const now = Date.now()
    const today = taipeiDate(now)
    const yesterday = taipeiDate(now - 86_400_000)
    const venue = await expectStatus(organizer.post("/api/v1/venues", {
      data: { venue_name: `預訂驗收場地 ${suffix}`, address: "臺北市驗收路 3 號" },
    }))
    // B accepts applications only while the window is open, so the market keeps it open for the next hour first.
    const draft = {
      venue_id: venue.venue_id, market_name: marketName, description: "C 模組瀏覽器驗收",
      start_date: today, end_date: today,
      application_start: new Date(now - 86_400_000).toISOString(), application_end: new Date(now + 3_600_000).toISOString(),
    }
    state.marketId = (await expectStatus(organizer.post("/api/v1/markets", { data: draft }))).market_id
    await expectStatus(organizer.patch(`/api/v1/markets/${state.marketId}/status`, { data: { status: "Applying" } }), 200)

    const category = await expectStatus(organizer.post("/api/v1/products/categories", { data: { category_name: `驗收分類 ${suffix}` } }))
    const booth = await expectStatus(organizer.post("/api/v1/booths", {
      data: { market_id: state.marketId, booth_no: "E2E", rental_fee: "0" },
    }))
    for (const [key, product_name, base_price] of [["guavaId", guava, "55"], ["jamId", jam, "25"]] as const) {
      state[key] = (await expectStatus(vendor.post("/api/v1/products", {
        data: { category_id: category.category_id, product_name, base_price },
      }))).product_id
    }
    const application = await expectStatus(vendor.post("/api/v1/applications", { data: { market_id: state.marketId } }))
    await expectStatus(organizer.patch(`/api/v1/applications/${application.application_id}/review`, { data: { status: "Approved" } }), 200)
    state.assignmentId = (await expectStatus(organizer.post("/api/v1/assignments", {
      data: { application_id: application.application_id, booth_id: booth.booth_id },
    }))).assignment_id

    // A requires the window to close before the first session, so close it before adding today's all-day session.
    await expectStatus(organizer.put(`/api/v1/markets/${state.marketId}`, {
      data: {
        ...draft,
        application_start: `${taipeiDate(now - 2 * 86_400_000)}T09:00:00+08:00`, application_end: `${yesterday}T18:00:00+08:00`,
      },
    }), 200)
    await expectStatus(organizer.post(`/api/v1/markets/${state.marketId}/sessions`, {
      data: { session_date: today, start_time: "00:00", end_time: "23:59:59" },
    }))
    for (const status of ["Ready", "Ongoing"]) {
      await expectStatus(organizer.patch(`/api/v1/markets/${state.marketId}/status`, { data: { status } }), 200)
    }
    await Promise.all([organizer.dispose(), vendor.dispose()])
  })

  test.afterAll(async () => {
    // Close the acceptance market; any order left Pending by a failed step is expired by order-expirer.
    const organizer = await apiAs("organizer@example.com")
    await organizer.patch(`/api/v1/markets/${state.marketId}/status`, { data: { status: "Finished" } })
    await organizer.dispose()
  })

  test("a vendor stocks, prices and restocks products for the assigned booth", async ({ page }) => {
    await signIn(page, "vendor@example.com")
    await page.goto("/vendor/inventory")
    await expect(page.getByRole("heading", { name: "商品與庫存" })).toBeVisible()
    for (const [productId, price, stock] of [[state.guavaId, "60", "3"], [state.jamId, "25", "1"]] as const) {
      await page.getByRole("button", { name: "上架商品" }).click()
      const dialog = page.getByRole("dialog", { name: "上架商品" })
      await dialog.getByLabel("攤位分配").selectOption(String(state.assignmentId))
      await dialog.getByLabel("商品").selectOption(String(productId))
      await dialog.getByLabel("備貨量").fill(stock)
      await dialog.getByLabel("實際售價").fill(price)
      await dialog.getByRole("button", { name: "上架商品" }).click()
      await expect(dialog).toHaveCount(0)
    }
    await page.getByLabel("攤位分配").selectOption(String(state.assignmentId))
    const row = page.getByRole("row").filter({ hasText: guava })
    await expect(row).toContainText("NT$ 60")
    await row.getByRole("button", { name: "補貨" }).click()
    const restock = page.getByRole("dialog", { name: "補貨" })
    await restock.getByLabel("補貨數量").fill("2")
    await restock.getByRole("button", { name: "補貨" }).click()
    await expect(restock).toHaveCount(0)
    await expect(row.getByRole("cell").nth(4)).toHaveText("5")
    expect(sql(`SELECT stocked_qty || '|' || remaining_qty || '|' || selling_price || '|' || status FROM inventory
                WHERE assignment_id = ${state.assignmentId} ORDER BY product_id`).split("\n")).toEqual(["5|5|60.00|OnSale", "1|1|25.00|OnSale"])
  })

  test("a customer reserves from the public market page and sees a stock conflict", async ({ page }) => {
    await page.goto(`/markets?${new URLSearchParams({ q: marketName })}`)
    await page.getByRole("link", { name: marketName }).click()
    await expect(page.getByText("現在開放預訂。")).toBeVisible()
    await expect(page.getByRole("listitem").filter({ hasText: guava })).toContainText("剩 5 件")
    await expect(page.getByRole("button", { name: "加入預訂" })).toHaveCount(2)

    await signIn(page, "customer@example.com")
    await page.goto(`/markets/${state.marketId}`)
    await page.getByLabel(`${guava} 數量`).fill("2")
    await page.getByRole("listitem").filter({ hasText: guava }).getByRole("button", { name: "加入預訂" }).click()
    await page.getByRole("listitem").filter({ hasText: jam }).getByRole("button", { name: "加入預訂" }).click()
    const basket = page.getByRole("region", { name: "預訂清單" })
    await expect(basket).toContainText("NT$ 145")
    await basket.getByRole("button", { name: "送出預訂" }).click()
    const success = page.getByRole("status").filter({ hasText: "預訂成功，訂單編號" })
    await expect(success).toContainText("前到")
    state.firstOrder = Number((await success.textContent())?.match(/#(\d+)/)?.[1])
    expect(state.firstOrder).toBeGreaterThan(0)
    await expect(page.getByRole("listitem").filter({ hasText: jam })).toContainText("已售完")
    expect(sql(`SELECT o.status || '|' || o.total_amount || '|' || string_agg(i.product_id || ':' || i.qty || '@' || i.unit_price, ',' ORDER BY i.product_id)
                FROM customer_order o JOIN order_item i USING (order_id) WHERE o.order_id = ${state.firstOrder} GROUP BY o.order_id`))
      .toBe(`Pending|145.00|${state.guavaId}:2@60.00,${state.jamId}:1@25.00`)

    // Another customer takes one unit while this basket waits, so the server rejects the stale quantity.
    await page.getByLabel(`${guava} 數量`).fill("3")
    await page.getByRole("listitem").filter({ hasText: guava }).getByRole("button", { name: "加入預訂" }).click()
    const rival = await apiAs("multi@example.com")
    const taken = await rival.post("/api/v1/orders", { data: {
      assignment_id: state.assignmentId, request_token: randomUUID(), items: [{ product_id: state.guavaId, qty: 1 }],
    } })
    expect(taken.status()).toBe(201)
    await basket.getByRole("button", { name: "送出預訂" }).click()
    await expect(basket.getByRole("alert")).toContainText("庫存不足，目前剩 2 件")
    expect(sql(`SELECT count(*) FROM customer_order o JOIN app_user u USING (user_id)
                WHERE o.assignment_id = ${state.assignmentId} AND u.email = 'customer@example.com'`)).toBe("1")
    const released = await rival.post(`/api/v1/orders/${(await taken.json()).order_id}/cancel?scope=customer`)
    expect(released.status()).toBe(200)
    await rival.dispose()

    await page.getByLabel(`${guava} 數量`).fill("1")
    await page.getByRole("listitem").filter({ hasText: guava }).getByRole("button", { name: "更新數量" }).click()
    await basket.getByRole("button", { name: "送出預訂" }).click()
    const second = page.getByRole("status").filter({ hasText: "預訂成功，訂單編號" })
    await expect(second).toBeVisible()
    state.secondOrder = Number((await second.textContent())?.match(/#(\d+)/)?.[1])
    expect(state.secondOrder).toBeGreaterThan(state.firstOrder)
    expect(sql(`SELECT remaining_qty FROM inventory WHERE assignment_id = ${state.assignmentId} AND product_id = ${state.guavaId}`)).toBe("2")
  })

  test("the customer cancels a reservation from the order page", async ({ page }) => {
    await signIn(page, "customer@example.com")
    await page.getByRole("navigation", { name: "我的帳號" }).getByRole("link", { name: "我的訂單" }).click()
    await expect(page.getByRole("heading", { name: "我的訂單" })).toBeVisible()
    const card = page.getByRole("article", { name: `訂單 #${state.secondOrder}` })
    await expect(card).toContainText("待取貨")
    await expect(card).toContainText("前到攤位付款取貨")
    await card.getByRole("button", { name: "取消訂單" }).click()
    await page.getByRole("dialog").getByRole("button", { name: "取消訂單" }).click()
    await expect(card).toContainText("已取消")
    await expect(card).toContainText("庫存已回補")
    expect(sql(`SELECT status || '|' || (cancelled_time >= order_time) || '|' || (completed_time IS NULL)
                FROM customer_order WHERE order_id = ${state.secondOrder}`)).toBe("Cancelled|true|true")
    expect(sql(`SELECT remaining_qty FROM inventory WHERE assignment_id = ${state.assignmentId} AND product_id = ${state.guavaId}`)).toBe("3")
    await expect(page.getByRole("article", { name: `訂單 #${state.firstOrder}` }).getByRole("button", { name: "取消訂單" })).toBeVisible()
  })

  test("the vendor confirms pickup and filters orders by state", async ({ page }) => {
    await signIn(page, "vendor@example.com")
    await page.goto("/vendor/orders")
    await expect(page.getByRole("button", { name: "待取貨" })).toHaveAttribute("aria-pressed", "true")
    const card = page.getByRole("article", { name: `訂單 #${state.firstOrder}` })
    await expect(card).toContainText("逛集會員")
    await card.getByRole("button", { name: "確認取貨" }).click()
    await page.getByRole("dialog", { name: "確認取貨" }).getByRole("button", { name: "確認已取貨" }).click()
    await expect(page.getByText("已確認取貨")).toBeVisible()
    await expect(card).toHaveCount(0)
    await page.getByRole("button", { name: "已完成" }).click()
    await expect(card).toContainText("完成取貨")
    await page.getByRole("button", { name: "已取消" }).click()
    await expect(page.getByRole("article", { name: `訂單 #${state.secondOrder}` })).toContainText("已取消")
    expect(sql(`SELECT status || '|' || (completed_time BETWEEN order_time AND order_time + interval '10 minutes') || '|' || (cancelled_time IS NULL)
                FROM customer_order WHERE order_id = ${state.firstOrder}`)).toBe("Completed|true|true")
  })

  test("workspaces refuse the other role and closed markets cannot be ordered", async ({ page }) => {
    await signIn(page, "customer@example.com")
    await page.goto("/vendor/inventory")
    await expect(page.getByText("你的帳號沒有此工作區的權限。")).toBeVisible()
    await page.goto("/markets")
    await page.getByLabel("關鍵字").fill("小農秋收交換會")
    await page.getByRole("button", { name: "搜尋", exact: true }).click()
    await page.getByRole("link", { name: "小農秋收交換會" }).click()
    await expect(page.getByText("本場已結束販售，目前無法預訂。")).toBeVisible()
    await expect(page.getByRole("listitem").filter({ hasText: "紅心芭樂" })).toBeVisible()
    await expect(page.getByRole("button", { name: "加入預訂" })).toHaveCount(0)

    await signIn(page, "vendor@example.com")
    await page.goto("/account/orders")
    await expect(page.getByText("只有消費者帳號可以查看預訂紀錄。")).toBeVisible()
  })
})
