import { chromium } from '../frontend/node_modules/playwright/index.mjs'
import fs from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
const directory = new URL('../report/handoff/figures/',import.meta.url)
await fs.mkdir(directory,{recursive:true})
const browser=await chromium.launch({headless:true})
const page=await browser.newPage({viewport:{width:1440,height:1000},deviceScaleFactor:1})
const errors=[]
page.on('pageerror',e=>errors.push(String(e)))
await page.goto(process.env.E2E_BASE_URL??'http://127.0.0.1:18089')
await page.getByRole('heading',{name:'近期市集'}).waitFor()
await page.screenshot({path:fileURLToPath(new URL('homepage-current.png',directory)),fullPage:true})
await page.goto(new URL('/login',page.url()).href)
await page.getByLabel('電子郵件').fill('organizer@example.com')
await page.getByLabel('密碼',{exact:true}).fill('MarketDemo!2026')
await page.getByRole('button',{name:'登入',exact:true}).click()
await page.getByRole('heading',{name:'主辦總覽'}).waitFor()
await page.screenshot({path:fileURLToPath(new URL('organizer-current.png',directory)),fullPage:true})
await fs.writeFile(new URL('../results/browser-capture.json',directory),JSON.stringify({pages:[{url:'/',verified:'近期市集 visible'},{url:'/organizer',verified:'login completed, 主辦總覽 visible'}],page_errors:errors},null,2))
await browser.close()
if(errors.length)process.exitCode=1
