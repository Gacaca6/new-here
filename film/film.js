// Every picture is a pure function of the time, so any frame can be drawn on its own.
const $ = (s) => document.querySelector(s), script = await (await fetch('script.json')).json(), long = await (await fetch('audio/durations.json')).json()
const HOLD = { '06': .5, '07': .7, '09': 1.6, '10': .5, '12': 2.6 }
const at = {}; let end = .7; for (const [id] of script) { at[id] = end; end += long[id] + .32 + (HOLD[id] ?? 0) }
const clamp = (x) => Math.min(1, Math.max(0, x)), out = (x) => 1 - (1 - clamp(x)) ** 4, both = (x) => { x = clamp(x); return x < .5 ? 4 * x ** 3 : 1 - (2 - 2 * x) ** 3 / 2 }
const show = (s, on) => { $(s).style.visibility = on ? 'visible' : 'hidden' }, esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;')
const README = ['### Installation', '', '```bash', '# 1. Clone the repo', 'git clone https://github.com/<your-org>/hanobus.git', 'cd hanobus', '', '# 2. Install dependencies', 'npm install', '', '# 3. Configure environment variables', 'cp .env.example .env.local', '# then fill in your Firebase + Google M…', '', '# 4. Start the dev server', 'npm run dev', '```']
const FIX = { 66: 'git clone https://github.com/Gacaca6/hanobusappdev.git', 67: 'cd hanobusappdev' }
$('#lines').innerHTML = README.map((l, i) => `<div data-n="${62 + i}"><i>${62 + i}</i><span class="in">${esc(l)}</span></div>`).join('') + '<p class="pen" id="n1" style="left:470px;top:62px">This is a blank!</p><p class="pen" id="n2" style="left:380px;top:218px">No such folder.</p>'
const CMDS = ['git clone https://github.com/…', 'cd hanobus', 'npm install', 'cp .env.example .env.local', 'npm run dev']
$('#page').innerHTML += CMDS.map((c, i) => `<div class="cmd" style="top:${80 + i * 106}px"><b>C${i + 1}</b>${c}</div>`).join('')
const ANS = [['{"use": "C1"}', 'on the page', 1], ['{"use": "C2"}', 'on the page', 1], ['{"use": "yarn install"}', 'refused: not on the page', 0], ['{"use": "C3"}', 'on the page', 1]]
$('#ai').innerHTML += ANS.map(([a, t, y], i) => `<div class="ans ${y ? 'yes' : 'no'}" style="top:${80 + i * 106}px">${a}<em>${t}</em></div>`).join('')

// The terminal: [when, command, answer, class, typing speed]. Commands and answers are from the recorded visit.
const T = at, W = T['07'] + .55, SECOND = T['08'] + .25
const first = [
  [T['04'] + 1.0, 'git clone https://github.com/<your-org>/hanobus.git', '✗ <your-org> is a blank to fill in', 'bad', 45],
  [T['05'] - .25, 'git clone https://github.com/Gacaca6/hanobusappdev.git', '✓ (a helper told me)', 'help', 400],
  [T['05'] + .55, 'cd hanobus', '✗ bash: cd: hanobus: No such file or directory', 'bad', 16],
  [T['06'] + .5, 'cd hanobusappdev', '✓ (a helper told me)', 'help', 60],
  [T['06'] + 1.4, 'npm install', '✓', 'ok', 60], [T['06'] + 2.2, 'cp .env.example .env.local', '✓', 'ok', 80], [T['06'] + 3.0, 'npm run dev', '✓ http://localhost:3000', 'ok', 60],
]
const gap = Math.max(.6, (T['09'] - SECOND - .5) / 5), second = ['git clone https://github.com/Gacaca6/hanobusappdev.git', 'cd hanobusappdev', 'npm install', 'cp .env.example .env.local', 'npm run dev'].map((c, i) => [SECOND + i * gap, c, i === 4 ? '✓ http://localhost:3000\n  HanoBus - Kigali Bus Tracker' : '✓', 'ok', 90])
export const events = [...first, ...second].map(([t, c, , k, v]) => ({ t, keys: c.length, v, bad: k === 'bad' }))
function terminal(t) {
  const list = t < W + .8 ? first : second; let html = ''
  for (const [s, c, a, k, v] of list) { if (t < s) break; const n = Math.floor((t - s) * v); html += `$ ${esc(c.slice(0, n))}`; if (n < c.length) return html + '<span class="cur">_</span>'; html += '\n'; if (t > s + c.length / v + .12) html += `<span class="${k}">${esc(a)}</span>\n` }
  return html + `$ ${Math.floor(t * 2) % 2 ? '' : '<span class="cur">_</span>'}`
}
const line = (n) => $(`#lines [data-n="${n}"] .in`)
window.seek = (t) => {
  // hello
  show('#hello', t < T['03'] - .1); show('#sheet', t >= T['02'] && t < T['03'] - .1)
  const drop = out(t / .55), side = both((t - T['02'] + .1) / .7)
  $('#hello .badge').style.transform = `translate(${-475 * side}px, ${(1 - drop) * -900 + 40 * side}px) rotate(${-3 - (1 - drop) * 9}deg) scale(${1 - .22 * side})`
  $('#name').style.clipPath = `inset(-20% ${100 - 100 * both((t - T['01'] - .45) / 1.05)}% -20% 0)`
  $('#sheet h2').style.opacity = out((t - T['02'] - .35) / .4); const table = $('#sheet table'); table.style.opacity = out((t - T['02'] - .35) / .4)
  document.querySelectorAll('.no').forEach((e, i) => { e.style.clipPath = `inset(0 ${100 - 100 * clamp((t - T['02'] - 1.1 - i * .7) / .3)}% 0 0)` })
  // work
  const work = t >= T['03'] - .1 && t < T['09'] + .9; show('#work', work)
  if (work) {
    const a = out((t - T['03'] + .1) / .7), b = out((t - T['03'] - 3.2) / .7); $('#readme').style.transform = `translateX(${-960 * (1 - a)}px)`; $('#pc').style.transform = `translateX(${960 * (1 - b)}px)`
    const fixed = t > T['06'] + 1.2, k = both((t - T['06'] - 1.2) / .6)
    for (const n of [66, 67]) { const e = line(n), stuck = t > (n === 66 ? T['04'] + 1.9 : T['05'] + 1.5); e.textContent = fixed ? FIX[n] : README[n - 62]; e.style.background = fixed ? 'var(--green-wash)' : stuck ? 'var(--red-wash)' : t > (n === 66 ? T['04'] + .5 : T['05'] + .4) ? 'oklch(93% .045 240)' : ''; e.style.textDecoration = stuck && !fixed ? 'underline wavy var(--red) 3px' : ''; e.style.clipPath = fixed ? `inset(0 ${100 - 100 * k}% 0 0)` : '' }
    for (const [id, s] of [['#n1', T['04'] + 2.3], ['#n2', T['05'] + 1.8]]) { $(id).style.clipPath = `inset(-20% ${100 - 100 * clamp((t - s) / .6)}% -20% 0)`; $(id).style.opacity = 1 - clamp((t - T['06'] - .9) / .3) }
    $('#term').innerHTML = terminal(t)
    const w = both((t - W) / .75); $('#wipe').style.display = t > W && t < SECOND ? '' : 'none'; $('#wipe').style.width = `${100 * w}%`; $('#wipe').style.setProperty('--x', w)
    $('#gone').style.opacity = clamp((t - W - .75) / .2) * (1 - clamp((t - SECOND + .3) / .25)); $('#gone').style.display = t < SECOND ? '' : 'none'
    $('#pcname').textContent = t < W + .8 ? 'An empty computer' : 'The same one, wiped'; $('#speed').textContent = t > T['04'] + 1 ? 'a real run, shortened and sped up' : ''
  }
  // pull request
  show('#pr', t >= T['09'] + .9 && t < T['10'] - .1); $('.window').style.transform = `translateY(${1000 * (1 - out((t - T['09'] - .9) / .7))}px)`
  const s = clamp((t - T['09'] - 2.5) / .16); $('#stamp').style.opacity = s; $('#stamp').style.transform = `rotate(-6deg) scale(${2.2 - 1.2 * s ** 2})`
  // rule
  show('#rule', t >= T['10'] - .1 && t < T['11'] - .1)
  document.querySelectorAll('.cmd').forEach((e, i) => { e.style.opacity = out((t - T['10'] - i * .09) / .4); const hot = ANS.some(([a], j) => a.includes(`C${i + 1}"`) && t > T['10'] + 1.5 + j * .95); e.style.borderColor = hot ? 'var(--pen)' : '' })
  document.querySelectorAll('.ans').forEach((e, i) => { const x = out((t - T['10'] - 1.5 - i * .95) / .4); e.style.opacity = x; e.style.transform = `translateX(${60 * (1 - x)}px)` }); $('#ai h3').style.opacity = out((t - T['10'] - 1.1) / .4)
  // two computers
  show('#two', t >= T['11'] - .1 && t < T['12'] - .1)
  if (t >= T['11'] - .1 && t < T['12'] - .1) {
    const u = t - T['11']; $('#keeps').style.opacity = out((u + .1) / .4); $('#forgets').style.opacity = out((u - 1.2) / .4)
    $('#diary').innerHTML = ['29 Dec  hanobusappdev', '29 Dec  PWAverse', 'Tonight, 02:15 …'].slice(0, Math.floor(clamp((u - 1) / 2.4) * 3.99)).map((d) => `<li class="pen">${d}</li>`).join('')
    const loop = Math.max(0, u - 1.7) % 1.7, rows = CMDS.map((c) => c.replace('…', 'you/yours').replace('hanobus', 'yours')).slice(0, Math.floor(loop / .22)); $('#mini').textContent = loop > 1.35 ? '' : rows.map((r) => '$ ' + r).join('\n')
  }
  // goodbye
  show('#bye', t >= T['12'] - .1); const g = out((t - T['12'] + .1) / .6); $('#bye .badge').style.transform = `translateX(${-900 * (1 - g)}px) rotate(-3deg)`
  $('.big').style.opacity = out((t - T['12'] - .3) / .4); $('.url').style.opacity = out((t - T['12'] - .9) / .4)
  // captions
  const now = caps.find((c) => t >= c[0] && t < c[1]); $('#cap').textContent = now ? now[2] : ''
}
// Captions: split at sentence and comma ends, timed by length.
export const caps = []
for (const [id, text] of script) {
  const parts = []; for (const p of text.replace('Fly dot I O', 'Fly.io').replace('from: your org?', 'from “your-org”?').match(/.+?[.,?:](?=\s|$)\s*/g)) parts.length && (parts.at(-1) + p).length <= 68 && !(/[.?]\s*$/.test(parts.at(-1)) && parts.at(-1).length > 30) ? parts.push(parts.pop() + p) : parts.push(p)
  const all = parts.join('').length; let a = at[id]; for (const p of parts) { const b = a + long[id] * p.length / all; caps.push([a, b + (p === parts.at(-1) ? .28 : 0), p.trim()]); a = b }
}
window.film = { end, at, caps, wipe: W, stamp: at['09'] + 2.5, events, name: at['01'] + .45 }
await document.fonts.load('40px Pen'); await document.fonts.load('40px Form'); await document.fonts.load('40px Code'); await $('.window img').decode()
seek(+new URLSearchParams(location.search).get('t') || 0); window.ready = true
