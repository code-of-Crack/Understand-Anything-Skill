/* 知识球物理验收：拖球时内部粒子滞后（惯性）→ 松手后撞壁反弹 → 最终回位且不出球 */
import { spawn } from "node:child_process";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { writeFileSync } from "node:fs";
import { setTimeout as sleep } from "node:timers/promises";
const ROOT = resolve(import.meta.dirname, "..");
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const port = Number(process.argv[2] || 9480);
const child = spawn(EDGE, ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
  "--force-device-scale-factor=1", "--user-data-dir=" + resolve(ROOT, "demo", "_sph_profile"),
  "--remote-debugging-port=" + port, "--window-size=1440,900",
  pathToFileURL(resolve(ROOT, "demo", "dashboard.html")).href + "?onboard=off&view=knowledge"], { stdio: "ignore" });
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
const mouse = (t, x, y) => send("Input.dispatchMouseEvent", { type: t, x, y, button: "left", buttons: t === "mouseReleased" ? 0 : 1, clickCount: 1 });
const shot = async name => {
  const r = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(resolve(ROOT, "demo", "preview", name), Buffer.from(r.result.data, "base64"));
};
await sleep(2800);
await ev(`window.__ua.S.interact = "select"`);

const info = JSON.parse(await ev(`JSON.stringify((()=>{const U=window.__ua,r=document.querySelector('canvas').getBoundingClientRect();
  const idx=U.D.commGroups.findIndex(g=>Number.isFinite(g._sx)&&g._r>60&&g._sx>r.left+80&&g._sx<r.right-80&&g._sy>r.top+100&&g._sy<r.bottom-100);
  const g=U.D.commGroups[idx];
  return {idx, x:Math.round(g._sx+r.left+g._r*0.9), y:Math.round(g._sy+r.top), R:g.R, n:(g.nodeIds||[]).length};})())`));

const stat = () => ev(`(()=>{const U=window.__ua,g=U.D.commGroups[${info.idx}];
  let maxLag=0,out=0,count=0;
  for(const id of g.nodeIds||[]){const n=U.D.byId.get(id); if(!n)continue; count++;
    maxLag=Math.max(maxLag, Math.hypot(n.x-n.px,n.y-n.py,n.z-n.pz));
    if(U.SPH_LIVE.has(n)) out++;}
  const d=Math.max(...[...U.SPH_LIVE].map(n=>Math.hypot(n.px-g.cx,n.py-g.cy,n.pz-g.cz)));
  return JSON.stringify({live:U.SPH_LIVE.size,maxLag:+maxLag.toFixed(2),farMax:+(Number.isFinite(d) ? d/(g.R||1) : 0).toFixed(2),nodes:count});})()`);

/* 拖球：每步 14px（接近真人速度），最后一步再甩一下 */
await mouse("mousePressed", info.x, info.y);
for (let i = 1; i <= 9; i++) {
  const px = i * (i > 6 ? 30 : 14), py = i * (i > 6 ? 14 : 5);
  await mouse("mouseMoved", info.x + px, info.y + py);
  await sleep(22);
}
await sleep(120);
const mid = JSON.parse(await stat());
await shot("knowledge-slosh.png");
await mouse("mouseReleased", info.x + 270, info.y + 126);
await sleep(2600);
const after = JSON.parse(await stat());

console.log(JSON.stringify({
  sphere: info,
  midDrag: mid,
  afterRelease: after,
  inertia: mid.maxLag > 6,
  contained: mid.farMax <= 0.92 && after.farMax <= 0.92,
  settled: after.live === 0 && after.maxLag < 3.0
}));
ws.close(); child.kill(); process.exit(0);
