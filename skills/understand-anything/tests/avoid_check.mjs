/* 拖动节点时邻居避让的最小验证：把 m 拖到邻居 nb 的位置上，按住不放时两者距离应被撑开 */
import { spawn } from "node:child_process";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
const ROOT = resolve(import.meta.dirname, "..");
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const port = Number(process.argv[2] || 9440);
const child = spawn(EDGE, ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
  "--force-device-scale-factor=1", "--user-data-dir=" + resolve(ROOT, "demo", "_avoid_profile"),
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
const mouse = (t, x, y) => send("Input.dispatchMouseEvent", { type: t, x, y, button: "left", buttons: t === "mouseReleased" ? 0 : 1, clickCount: 1 });
await sleep(2600);
await ev(`window.__ua.S.interact="select"`);

const pick = JSON.parse(await ev(`JSON.stringify((()=>{const U=window.__ua,r=document.querySelector('canvas').getBoundingClientRect();
  for(const m of U.D.nodes){
    if(!Number.isFinite(m.sx)) continue;
    const nbs=[...U.neighborsOf(m.id)].map(id=>U.D.byId.get(id)).filter(n=>n&&Number.isFinite(n.sx)&&n!==m);
    if(nbs.length<2) continue;
    const nb=nbs[0];
    const x=Math.round(m.sx+r.left), y=Math.round(m.sy+r.top);
    if(x<r.left+80||x>r.right-80||y<r.top+80||y>r.bottom-80) continue;
    return {m:m.id, nb:nb.id, x, y, tx:Math.round(nb.sx+r.left), ty:Math.round(nb.sy+r.top),
      d0:Math.hypot(nb.x-m.x, nb.y-m.y, nb.z-m.z)}; }
  return null;})())`));
const dist = () => ev(`(()=>{const U=window.__ua,a=U.D.byId.get(${JSON.stringify(pick.m)}),b=U.D.byId.get(${JSON.stringify(pick.nb)});
  return Math.hypot(b.px-a.px,b.py-a.py,b.pz-a.pz);})()`);
await mouse("mousePressed", pick.x, pick.y);
for (let i = 1; i <= 10; i++) await mouse("mouseMoved",
  pick.x + Math.round((pick.tx - pick.x) * i / 10), pick.y + Math.round((pick.ty - pick.y) * i / 10));
await sleep(200);
const dHold = await dist();
await mouse("mouseReleased", pick.tx, pick.ty);
await sleep(200);
console.log(JSON.stringify({ pair: [pick.m, pick.nb], d0: +pick.d0.toFixed(1), dHold: +dHold.toFixed(1) }));
ws.close(); child.kill(); process.exit(0);
