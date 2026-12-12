/* 领域图三级拖拽验收（CDP 真鼠标）：组框整块可拖、层内空白拖整层、文件拖不出所在文件夹 */
import { spawn } from "node:child_process";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
const ROOT = resolve(import.meta.dirname, "..");
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const port = Number(process.argv[2] || 9430);
const child = spawn(EDGE, ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
  "--force-device-scale-factor=1", "--user-data-dir=" + resolve(ROOT, "demo", "_domain_profile"),
  "--remote-debugging-port=" + port, "--window-size=1440,900",
  pathToFileURL(resolve(ROOT, "demo", "dashboard.html")).href + "?onboard=off&view=domain"], { stdio: "ignore" });
let page = null;
for (let i = 0; i < 80 && !page; i++) {
  try { const l = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json(); page = l.find(t => t.type === "page"); }
  catch { await sleep(250); }
}
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
let id = 0; const pend = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async x => (await send("Runtime.evaluate", { expression: x, returnByValue: true })).result?.result?.value;
const mouse = (type, x, y) => send("Input.dispatchMouseEvent", { type, x, y, button: "left", buttons: type === "mouseReleased" ? 0 : 1, clickCount: 1 });
const drag = async (x, y, dx, dy, steps = 6) => {
  await mouse("mousePressed", x, y);
  for (let i = 1; i <= steps; i++) await mouse("mouseMoved", x + Math.round(dx * i / steps), y + Math.round(dy * i / steps));
  await mouse("mouseReleased", x + dx, y + dy);
  await sleep(150);
};
await sleep(2600);

const R = `document.querySelector('canvas').getBoundingClientRect()`;
const toScreen = (wx, wy) => `Math.round(${R}.left + (${wx})*z + (S.domainPanX||0))`;
const probe = async expr => JSON.parse(await ev(`JSON.stringify((()=>{const U=window.__ua,S=U.S,L=U.domainLayout(),r=${R},z=S.domainZoom||1;${expr}})())`));
const out = {};

/* 1) 收起组框：整框拖动 */
let g = await probe(`const g=[...L.groups.values()].find(x=>x.collapsed);return {key:g.key,ids:g.ids.slice(),
  sx:${toScreen("g.x+g.w/2", "g.y+g.h/2")},sy:Math.round(r.top+(g.y+g.h/2)*z+(S.domainPanY||0))};`);
await drag(g.sx, g.sy, 40, 18);
const offAfter = JSON.parse(await ev("JSON.stringify(window.__ua.S.groupOff)"));
out.collapsedBox = { dx: offAfter[g.key]?.x, dy: offAfter[g.key]?.y };

/* 2) 展开组：拖标题条 / 拖框内空白都能整组动 */
await ev(`window.__ua.toggleDomainGroup(${JSON.stringify(g.key)})`);
await sleep(200);
const hdr = await probe(`const g=L.groups.get(${JSON.stringify(g.key)});
  return {sx:${toScreen("g.x+g.w/2", "g.y+12")},sy:Math.round(r.top+(g.y+12)*z+(S.domainPanY||0))};`);
await drag(hdr.sx, hdr.sy, 24, 12);
const off2 = JSON.parse(await ev("JSON.stringify(window.__ua.S.groupOff)"));
out.expandedHeader = { dx: off2[g.key]?.x, dy: off2[g.key]?.y };

/* 3) 层头：拖整层 */
const band = await probe(`const b=L.bands.find(b=>!b.collapsed);
  return {id:b.id, sx:${toScreen("b.x+40", "b.y+10")}, sy:Math.round(r.top+(b.y+10)*z+(S.domainPanY||0)), w:b.w, h:b.h};`);
await drag(band.sx, band.sy, 0, 30);
const off3 = JSON.parse(await ev("JSON.stringify(window.__ua.S.layerOff)"));
out.bandDrag = { dy: off3[band.id]?.y };

/* 4) 文件拖出文件夹 → 必须被夹在框内 */
const card = await probe(`const c=[...L.cards.values()][0]; const g=L.groups.get(c.group);
  return {id:c.id,key:c.group,gx:g.x,gy:g.y,gw:g.w,gh:g.h,cx:c.x,cy:c.y,cw:c.w,ch:c.h,
  sx:${toScreen("c.x+c.w/2", "c.y+c.h/2")},sy:Math.round(r.top+(c.y+c.h/2)*z+(S.domainPanY||0))};`);
await drag(card.sx, card.sy, 900, 400);
out.cardClamp = await probe(`const c=L.cards.get(${JSON.stringify(card.id)}); const g=L.groups.get(${JSON.stringify(card.key)});
  return {inside: c.x>=g.x-1 && c.y>=g.y-1 && c.x+c.w<=g.x+g.w+1 && c.y+c.h<=g.y+g.h+1,
          offset:S.modOff[${JSON.stringify(card.id)}]||null};`);
out.hierarchy = await probe(`const c=L.cards.get(${JSON.stringify(card.id)}); return {group:c.group, expected:${JSON.stringify(card.key)}};`);

/* 5) 复位后偏移清空 */
await ev(`window.__ua.collapseAllDomain(true)`);
await ev(`(()=>{const b=document.querySelector('[data-act="domainReset"]'); if(b) b.click();})()`);
await sleep(200);
out.resetClears = (await ev("Object.keys(window.__ua.S.modOff).length + Object.keys(window.__ua.S.groupOff).length + Object.keys(window.__ua.S.layerOff).length")) === 0;

out.groups = await ev("window.__ua.domainLayout().groups.size");
out.cards = await ev("window.__ua.domainLayout().cards.size");
console.log(JSON.stringify(out));
ws.close(); child.kill(); process.exit(0);
