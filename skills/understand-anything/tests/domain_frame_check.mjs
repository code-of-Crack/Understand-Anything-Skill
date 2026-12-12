/* 领域图框体适配验收（CDP）：
   1) 缩放只动相机，框体几何不变（不能随缩放变形）
   2) 展开的文件夹框贴合内容宽度，不再一律占满整列
   3) 文件拖出去 → 组框/层框自动扩大把文件包住；拖回来 → 缩回最外圈
   4) 组框拖出层外 → 层框跟着扩，不会出现「框在层外」 */
import { spawn } from "node:child_process";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
const ROOT = resolve(import.meta.dirname, "..");
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const port = Number(process.argv[2] || 9552);
const child = spawn(EDGE, ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
  "--force-device-scale-factor=1", "--user-data-dir=" + resolve(ROOT, "demo", "_frame_profile"),
  "--remote-debugging-port=" + port, "--window-size=1440,900",
  pathToFileURL(resolve(ROOT, "demo", "dashboard.html")).href + "?onboard=off&view=domain"], { stdio: "ignore" });
let page = null;
for (let i = 0; i < 90 && !page; i++) {
  try { const l = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json(); page = l.find(t => t.type === "page"); }
  catch { await sleep(250); }
}
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
let id = 0; const pend = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } };
const send = (m, p = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method: m, params: p })); });
const ev = async x => (await send("Runtime.evaluate", { expression: x, returnByValue: true })).result?.result?.value;
const J = async expr => {
  const r = await send("Runtime.evaluate", { expression: `JSON.stringify((()=>{const U=window.__ua,S=U.S,L=U.domainLayout();${expr}})())`, returnByValue: true });
  if (r.result?.exceptionDetails) throw new Error("eval failed: " + JSON.stringify(r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text));
  const v = r.result?.result?.value;
  if (v === undefined) throw new Error("eval returned undefined: " + expr);
  return JSON.parse(v);
};
await sleep(2600);

/* 找一个至少 2 个文件的组并展开 */
const pick = await J(`const g=[...L.groups.values()].find(x=>x.ids.length>=2);
  U.toggleDomainGroup(g.key); return {key:g.key, ids:g.ids.slice()};`);
await sleep(200);
const geo = expr => J(`const g=L.groups.get(${JSON.stringify(pick.key)}); const b=L.bands.find(x=>x.id===g.layer);
  const c=L.cards.get(${JSON.stringify(pick.ids[0])});
  ${expr}`);

const out = {};
/* 1) 缩放不变形 */
const before = await geo(`return {gx:g.x,gy:g.y,gw:g.w,gh:g.h,cx:c.x,cy:c.y,bw:b.w,bh:b.h};`);
await ev(`window.__ua.setDomainZoom(0.55)`); await sleep(120);
const zoomedOut = await geo(`return {gx:g.x,gy:g.y,gw:g.w,gh:g.h,cx:c.x,cy:c.y,bw:b.w,bh:b.h};`);
await ev(`window.__ua.setDomainZoom(1.8)`); await sleep(120);
const zoomedIn = await geo(`return {gx:g.x,gy:g.y,gw:g.w,gh:g.h,cx:c.x,cy:c.y,bw:b.w,bh:b.h};`);
await ev(`window.__ua.setDomainZoom(1)`); await sleep(120);
const same = o => ["gx", "gy", "gw", "gh", "cx", "cy", "bw", "bh"].every(k => Math.abs(o[k] - before[k]) < 0.5);
out.zoomStable = same(zoomedOut) && same(zoomedIn);

/* 2) 框贴合内容宽度（不再一律占满整列） */
const tight = await geo(`return {w:g.w, boxW:L.boxW, cols:Math.min(L.cols, g.ids.length),
  expect:Math.min(L.cols,g.ids.length)*168+(Math.min(L.cols,g.ids.length)-1)*10+18};`);
out.fitsContent = Math.abs(tight.w - tight.expect) < 1.5 && tight.w < tight.boxW;

/* 3) 卡片拖出去 → 框跟着长；拖回来 → 缩回 */
const nominal = await geo(`return {gw:g.w,gh:g.h,bw:b.w,bh:b.h,card:{x:c.x,y:c.y}};`);
await ev(`(()=>{const U=window.__ua;U.S.modOff[${JSON.stringify(pick.ids[0])}]={x:220,y:140};U.touchDomain();})()`);
await sleep(120);
const grown = await geo(`const c2=L.cards.get(${JSON.stringify(pick.ids[0])});
  return {gw:g.w,gh:g.h,bw:b.w,bh:b.h,
    inside:c2.x>=g.x-1&&c2.y>=g.y-1&&c2.x+c2.w<=g.x+g.w+1&&c2.y+c2.h<=g.y+g.h+1,
    tightR:Math.abs((g.x+g.w)-(c2.x+c2.w+9))<1.5,
    tightB:Math.abs((g.y+g.h)-(c2.y+c2.h+9))<1.5,
    grew:g.w>${nominal.gw}+0.5&&g.h>${nominal.gh}+0.5};`);
out.cardGrowsFrame = { inside: grown.inside, grew: grown.grew, tightR: grown.tightR, tightB: grown.tightB, dw: Math.round(grown.gw - nominal.gw), dh: Math.round(grown.gh - nominal.gh) };

await ev(`(()=>{const U=window.__ua;U.S.modOff[${JSON.stringify(pick.ids[0])}]={x:0,y:0};U.touchDomain();})()`);
await sleep(120);
const shrunk = await geo(`return {gw:g.w,gh:g.h,bw:b.w,bh:b.h};`);
out.cardShrinksFrame = Math.abs(shrunk.gw - nominal.gw) < 1.5 &&
  Math.abs(shrunk.gh - nominal.gh) < 1.5 && Math.abs(shrunk.bw - nominal.bw) < 1.5;

/* 4) 组拖出层外 → 层框扩大把组包住 */
await ev(`(()=>{const U=window.__ua;const k=${JSON.stringify(pick.key)};U.S.groupOff[k]={x:320,y:60};U.touchDomain();})()`);
await sleep(120);
const groupOut = await geo(`const g2=L.groups.get(${JSON.stringify(pick.key)});
  return {inside:g2.x>=b.x-1&&g2.y>=b.y-1&&g2.x+g2.w<=b.x+b.w+1&&g2.y+g2.h<=b.y+b.h+1,
    bandGrew:b.w>${nominal.bw}+200};`);
out.groupGrowsBand = groupOut;

/* 复位 */
await ev(`(()=>{const U=window.__ua;U.S.modOff={};U.S.groupOff={};U.S.layerOff={};U.touchDomain();})()`);
await sleep(100);

const fail = [];
if (!out.zoomStable) fail.push("缩放改变了框体几何");
if (!out.fitsContent) fail.push("文件夹框宽度不贴合内容");
if (!out.cardGrowsFrame.inside || !out.cardGrowsFrame.grew) fail.push("卡片拖出后外框没有扩大包住它");
if (!out.cardGrowsFrame.tightR || !out.cardGrowsFrame.tightB) fail.push("外框扩大后没有贴合卡片最外圈（有多余留白）");
if (!out.cardShrinksFrame) fail.push("卡片拖回后外框没有缩回");
if (!out.groupGrowsBand.inside || !out.groupGrowsBand.bandGrew) fail.push("组拖出层外后层框没有扩大");
console.log(JSON.stringify({ ...out, ok: fail.length === 0, fail }));
ws.close(); child.kill(); process.exit(fail.length ? 1 : 0);
