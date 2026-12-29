// Draws every nth frame with Chrome. usage: node render.mjs PART PARTS
import { spawn } from 'node:child_process'
import { mkdirSync, writeFileSync } from 'node:fs'
const [part, parts] = process.argv.slice(2).map(Number), port = 9400 + part, FPS = 30
mkdirSync('frames', { recursive: true })
const chrome = spawn('google-chrome', ['--headless=new', '--no-sandbox', '--hide-scrollbars', `--remote-debugging-port=${port}`, `--user-data-dir=/tmp/c${part}`, '--window-size=1920,1080', 'about:blank'], { stdio: 'ignore' })
let page; for (let i = 0; i < 80 && !page; i++) { await new Promise((r) => setTimeout(r, 250)); page = await fetch(`http://127.0.0.1:${port}/json`).then((r) => r.json()).then((l) => l.find((p) => p.type === 'page')).catch(() => null) }
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise((r) => { ws.onopen = r }); let n = 0; const wait = new Map()
ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id) { const [ok, bad] = wait.get(d.id); wait.delete(d.id); d.error ? bad(new Error(d.error.message)) : ok(d.result) } }
const send = (method, params = {}) => new Promise((ok, bad) => { wait.set(++n, [ok, bad]); ws.send(JSON.stringify({ id: n, method, params })) })
const run = async (expression) => { const r = await send('Runtime.evaluate', { expression, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description); return r.result.value }
await send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false })
await send('Page.navigate', { url: 'http://localhost:4190/film/index.html' }); while (!(await run('window.ready === true'))) await new Promise((r) => setTimeout(r, 200))
const film = await run('film'); if (part === 0) writeFileSync('film.json', JSON.stringify(film))
for (let f = part; f < Math.ceil(film.end * FPS); f += parts) { await run(`seek(${f / FPS})`); const { data } = await send('Page.captureScreenshot', { format: 'jpeg', quality: 95 }); writeFileSync(`frames/${String(f).padStart(5, '0')}.jpg`, Buffer.from(data, 'base64')) }
await send('Browser.close').catch(() => {}); chrome.kill(); process.exit(0)
