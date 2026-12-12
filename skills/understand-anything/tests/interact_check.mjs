/* 交互验收（真鼠标/键盘事件）：抓手 vs 点击两种模式
   用法：node tests/interact_check.mjs [端口]（自己拉起 headless Edge，跑完即退） */
import { spawn } from "node:child_process";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
const ROOT = resolve(import.meta.dirname, "..");
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const port = Number(process.argv[2] || 9360);
const child = spawn(EDGE, ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
  "--force-device-scale-factor=1", "--user-data-dir=" + resolve(ROOT, "demo", "_interact_profile"),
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
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async x => (await send("Runtime.evaluate", { expression: x, returnByValue: true })).result?.result?.value;
/* modifiers: 1 Alt / 2 Ctrl / 4 Meta / 8 Shift */
const mouse = (type, x, y, modifiers = 0) => send("Input.dispatchMouseEvent",
  { type, x, y, button: "left", buttons: type === "mouseReleased" ? 0 : 1, clickCount: 1, modifiers });
const key = async (k, code, keyCode) => {
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: k, code, windowsVirtualKeyCode: keyCode, text: k });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: k, code, windowsVirtualKeyCode: keyCode });
};
await sleep(2500);

const fresh = async (IP = "A") => JSON.parse(await ev(`JSON.stringify((()=>{const U=window.__ua,n=U.D.byId.get(${JSON.stringify(IP)}),r=document.querySelector('canvas').getBoundingClientRect();
  return {x:Math.round(n.sx+r.left),y:Math.round(n.sy+r.top),px:n.px,py:n.py};})())`));
const state = async (IP) => JSON.parse(await ev(`JSON.stringify((()=>{const U=window.__ua,n=U.D.byId.get(${JSON.stringify(IP)});
  return {sel:U.S.sel,moved:+Math.hypot(n.px-${0},n.py-${0}).toFixed(2),px:n.px,py:n.py,yaw:U.CAMT.yaw,interact:U.S.interact};})())`));

const pickNode = JSON.parse(await ev(`JSON.stringify((()=>{const U=window.__ua,r=document.querySelector('canvas').getBoundingClientRect();
  const n=U.D.nodes.find(x=>Number.isFinite(x.sx)&&x.sx>r.left+60&&x.sx<r.right-60&&x.sy>r.top+60&&x.sy<r.bottom-60);
  return {id:n.id};})())`));

const dragBy = async (p, dx, dy, { ctrl = false, steps = 6, settle = 140 } = {}) => {
  const mod = ctrl ? 2 : 0;
  await mouse("mousePressed", p.x, p.y, mod);
  for (let i = 1; i <= steps; i++) await mouse("mouseMoved", p.x + Math.round(dx * i / steps), p.y + Math.round(dy * i / steps), mod);
  await mouse("mouseReleased", p.x + dx, p.y + dy, mod);
  await sleep(settle);
};

const out = {};
/* 1) 默认抓手：按在节点上拖动 = 转相机 */
let p = await fresh(pickNode.id);
let before = JSON.parse(await ev(`JSON.stringify({yaw:window.__ua.CAMT.yaw,px:window.__ua.D.byId.get(${JSON.stringify(pickNode.id)}).px})`));
await dragBy(p, 80, 10);
let after = JSON.parse(await ev(`JSON.stringify({yaw:window.__ua.CAMT.yaw,px:window.__ua.D.byId.get(${JSON.stringify(pickNode.id)}).px,sel:window.__ua.S.sel})`));
out.grabDrag = { yawDelta: +(after.yaw - before.yaw).toFixed(3), nodeMoved: +Math.abs(after.px - before.px).toFixed(2) };

/* 2) 抓手模式下点击节点 = 选中 */
p = await fresh(pickNode.id);
await mouse("mousePressed", p.x, p.y);
await mouse("mouseReleased", p.x, p.y);
await sleep(150);
out.clickSelect = (await ev("window.__ua.S.sel")) === pickNode.id;

/* 3) 点击模式：按 H 切换，直接拖节点 */
await key("h", "KeyH", 72);
await sleep(120);
out.modeAfterH = await ev("window.__ua.S.interact");
p = await fresh(pickNode.id);
let b3 = JSON.parse(await ev(`JSON.stringify({yaw:window.__ua.CAMT.yaw,px:window.__ua.D.byId.get(${JSON.stringify(pickNode.id)}).px})`));
await dragBy(p, 70, 0);
let a3 = JSON.parse(await ev(`JSON.stringify({yaw:window.__ua.CAMT.yaw,px:window.__ua.D.byId.get(${JSON.stringify(pickNode.id)}).px})`));
out.selectDragNode = { nodeMoved: +Math.abs(a3.px - b3.px).toFixed(2), yawDelta: +(a3.yaw - b3.yaw).toFixed(3) };

/* 4) 点击模式：空白拖动仍然是转相机 */
const empty = { x: 760, y: 620 };
let b4 = await ev("window.__ua.CAMT.yaw");
await dragBy(empty, 60, 0);
let a4 = await ev("window.__ua.CAMT.yaw");
out.selectDragEmpty = { yawDelta: +(a4 - b4).toFixed(3) };

/* 5) 抓手模式下按住 Ctrl = 临时点击模式 */
await key("h", "KeyH", 72);          /* 回抓手 */
await sleep(120);
p = await fresh(pickNode.id);
await ev("window.__pxSnap = Object.fromEntries(window.__ua.D.nodes.map(n=>[n.id,[n.px,n.py,n.pz]]))");
await dragBy(p, 60, 0, { ctrl: true, settle: 20 });
let a5 = JSON.parse(await ev(`JSON.stringify({px:window.__ua.D.byId.get(${JSON.stringify(pickNode.id)}).px, yaw:window.__ua.CAMT.yaw, interact:window.__ua.S.interact})`));
out.ctrlTempDrag = { maxNodeMoved: +(await ev("Math.max(0,...window.__ua.D.nodes.map(n=>{const s=window.__pxSnap[n.id]||[n.px,n.py,n.pz];return Math.hypot(n.px-s[0],n.py-s[1],n.pz-s[2]);}))")).toFixed(2), mode: a5.interact };

/* 6) 知识图：点击模式拖动知识球 */
await ev(`window.__ua.setView('knowledge')`);
await ev(`window.__ua.S.interact='select'`);
await sleep(500);
const sphere = JSON.parse(await ev(`JSON.stringify((()=>{const U=window.__ua,r=document.querySelector('canvas').getBoundingClientRect();
  const idx=U.D.commGroups.findIndex(g=>Number.isFinite(g._sx)&&g._sx>r.left+40&&g._sx<r.right-40&&g._sy>r.top+40&&g._sy<r.bottom-40);
  const g=U.D.commGroups[idx];
  /* 抓在球壳内侧（避开节点），确保拿到的是「整颗球」而不是某个节点 */
  return {x:Math.round(g._sx+r.left+g._r*0.88),y:Math.round(g._sy+r.top),cx:g.cx,cy:g.cy,idx};})())`));
await dragBy(sphere, 50, 24, { settle: 30 });
const sc = JSON.parse(await ev("JSON.stringify({cx:window.__ua.D.commGroups[" + sphere.idx + "].cx, cy:window.__ua.D.commGroups[" + sphere.idx + "].cy})"));
out.sphereDrag = { moved: +Math.hypot(sc.cx - sphere.cx, sc.cy - sphere.cy).toFixed(2) };

/* 7) 导览结束恢复可见节点 */
await ev(`window.__ua.setView('structural')`);
await ev(`window.__ua.S.interact='grab'`);
const before7 = await ev("window.__ua.visibleNodes().length");
await ev("window.__ua.startTour(0)");
await sleep(250);
const during = await ev("window.__ua.visibleNodes().length");
await ev("window.__ua.endTour()");
await sleep(250);
const after7 = await ev("window.__ua.visibleNodes().length");
out.tourVisible = { before: before7, during, after: after7 };
out.pathMode = await ev(`(window.__ua.setClickMode('path'), window.__ua.S.clickMode)`);

console.log(JSON.stringify(out));
ws.close(); child.kill(); process.exit(0);
