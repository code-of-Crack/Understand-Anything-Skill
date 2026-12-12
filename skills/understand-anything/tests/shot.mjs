/* 截图：关系配色 / tooltip / 侧栏收起 / 领域图组框拖动 */
import { spawn } from "node:child_process";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { writeFileSync } from "node:fs";
import { setTimeout as sleep } from "node:timers/promises";
const ROOT = resolve(import.meta.dirname, "..");
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const port = Number(process.argv[2] || 9450);
const child = spawn(EDGE, ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
  "--force-device-scale-factor=1", "--user-data-dir=" + resolve(ROOT, "demo", "_shot_profile"),
  "--remote-debugging-port=" + port, "--window-size=1440,900",
  pathToFileURL(resolve(ROOT, "demo", "dashboard.html")).href + "?onboard=off&view=structural"], { stdio: "ignore" });
let page = null;
for (let i = 0; i < 80 && !page; i++) {
  try { const l = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json(); page = l.find(t => t.type === "page"); }
  catch { await sleep(250); }
}
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
let id = 0; const pend = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } };
const send = (m, p = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method: m, params: p })); });
const ev = async x => {
  const r = await send("Runtime.evaluate", { expression: x, returnByValue: true });
  if (r.result?.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description || "eval error");
  return r.result?.result?.value;
};
const shot = async name => {
  const r = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(resolve(ROOT, "demo", "preview", name), Buffer.from(r.result.data, "base64"));
};
const mouse = (t, x, y) => send("Input.dispatchMouseEvent", { type: t, x, y, button: "left", buttons: t === "mouseReleased" ? 0 : 1, clickCount: 1 });
await sleep(2800);

/* 1) 结构图：连线按关系类型着色 */
await shot("edge-colors.png");

/* 2) tooltip：悬停「抓手」按钮 */
const box = JSON.parse(await ev(`JSON.stringify((()=>{const b=document.querySelector('[data-act="toggleInteract"]');const r=b.getBoundingClientRect();
  return {x:Math.round(r.left+r.width/2),y:Math.round(r.top+r.height/2)};})())`));
await send("Input.dispatchMouseEvent", { type: "mouseMoved", x: box.x, y: box.y });
await sleep(300);
const tip = await ev(`(()=>{const t=document.getElementById("tipLayer");return JSON.stringify({on:t.classList.contains("on"),text:t.textContent});})()`);
await shot("tooltip.png");

/* 3) 侧栏收起 */
const minBtn = JSON.parse(await ev(`JSON.stringify((()=>{const b=document.querySelector('[data-act="toggleSide"]');const r=b.getBoundingClientRect();
  return {x:Math.round(r.left+r.width/2),y:Math.round(r.top+r.height/2)};})())`));
await mouse("mousePressed", minBtn.x, minBtn.y);
await mouse("mouseReleased", minBtn.x, minBtn.y);
await sleep(420);
const side = await ev(`JSON.stringify({side:window.__ua.S.side,w:document.getElementById("sidebar").getBoundingClientRect().width,restore:!document.getElementById("sideRestore").classList.contains("hidden")})`);
await shot("sidebar-min.png");
await ev(`window.__ua.S.side="open";window.__ua.sync&&window.__ua.sync()`);
await sleep(260);

/* 4) 领域图：全部展开 + 拖一个组框 */
await ev(`window.__ua.setView("domain")`);
await sleep(300);
await ev(`window.__ua.collapseAllDomain(false)`);
await sleep(300);
await ev(`window.__ua.fitDomain()`);
await sleep(300);
const g = JSON.parse(await ev(`JSON.stringify((()=>{const U=window.__ua,L=U.domainLayout(),r=document.querySelector('canvas').getBoundingClientRect(),z=U.S.domainZoom||1;
  const all=[...L.groups.values()].map(x=>({x:Math.round(r.left+(x.x+x.w/2)*z+(U.S.domainPanX||0)),y:Math.round(r.top+(x.y+12)*z+(U.S.domainPanY||0))}));
  const c=all.find(p=>p.x>r.left+60&&p.x<r.right-220&&p.y>r.top+90&&p.y<r.bottom-140)||all[0];
  return c;})())`));
await mouse("mousePressed", g.x, g.y);
for (let i = 1; i <= 6; i++) await mouse("mouseMoved", g.x + i * 9, g.y + i * 4);
await mouse("mouseReleased", g.x + 54, g.y + 24);
await sleep(260);
const dom = await ev(`JSON.stringify({groupOff:window.__ua.S.groupOff,modOff:Object.keys(window.__ua.S.modOff).length,layerOff:window.__ua.S.layerOff,zoom:window.__ua.S.domainZoom})`);
await shot("domain-grip.png");

console.log(JSON.stringify({ tip: JSON.parse(tip), side: JSON.parse(side), dom: JSON.parse(dom) }));
ws.close(); child.kill(); process.exit(0);
