/* 巡检截图：主视图 / 画像三档 / 追踪 / 路径模式 / 移动端 / 新手引导 */
import { spawn } from "node:child_process";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { writeFileSync } from "node:fs";
import { setTimeout as sleep } from "node:timers/promises";
const ROOT = resolve(import.meta.dirname, "..");
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const port = Number(process.argv[2] || 9460);
const url = pathToFileURL(resolve(ROOT, "demo", "dashboard.html")).href + "?onboard=off&view=structural";
const child = spawn(EDGE, ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
  "--force-device-scale-factor=1", "--user-data-dir=" + resolve(ROOT, "demo", "_walk_profile"),
  "--remote-debugging-port=" + port, "--window-size=1440,900", url], { stdio: "ignore" });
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
await sleep(2800);

const settle = async (ms = 420) => sleep(ms);

/* 结构图（学习档，默认） */
await shot("structural.png");

/* 画像三档 */
for (const p of ["overview", "learn", "deep"]) {
  await ev(`window.__ua.setPersona("${p}")`);
  await settle(650);
  await shot(`persona-${p}.png`);
}
await ev(`window.__ua.setPersona("learn")`);
await settle(600);

/* 追踪：选一个枢纽文件 */
const hub = await ev(`(()=>{const U=window.__ua;const c=new Map();for(const e of U.D.edges){if(e.type==="contains")continue;c.set(e.source,(c.get(e.source)||0)+1);}
  const top=[...c.entries()].sort((a,b)=>b[1]-a[1])[0];return top?top[0]:U.D.nodes.find(n=>n.type==="file").id;})()`);
await ev(`window.__ua.selectNode(${JSON.stringify(hub)}); window.__ua.startTrace(${JSON.stringify(hub)})`);
await settle(700);
await shot("trace.png");
await ev(`window.__ua.startTrace(null)`);
await settle(400);

/* 领域图：收起 / 展开 */
await ev(`window.__ua.setView("domain")`);
await settle(650);
await shot("domain.png");
await ev(`window.__ua.collapseAllDomain(false)`);
await settle(300);
await ev(`window.__ua.fitDomain()`);
await settle(500);
await shot("domain-expanded.png");

/* 知识图 */
await ev(`window.__ua.setView("knowledge")`);
await settle(800);
await shot("knowledge.png");

/* 路径模式：依次点三个节点 */
await ev(`window.__ua.setView("structural"); window.__ua.setClickMode("path")`);
await settle(700);
await ev(`(()=>{const U=window.__ua;const ids=U.D.nodes.filter(n=>Number.isFinite(n.sx)).slice(0,24)
  .filter((_,i)=>i%8===0).slice(0,3).map(n=>n.id);for(const id of ids)U.togglePathNode(id);})()`);
await settle(500);
await shot("path-mode.png");
await ev(`window.__ua.setClickMode("normal")`);
await settle(300);

/* 移动端 */
await send("Emulation.setDeviceMetricsOverride", { width: 500, height: 1000, deviceScaleFactor: 1, mobile: true });
await settle(700);
await shot("mobile.png");
await send("Emulation.clearDeviceMetricsOverride");
await settle(500);

/* 新手引导（新 profile 首次打开） */
await ev(`window.__ua.dismissOnboard && window.__ua.dismissOnboard(false)`);
await ev(`(()=>{try{localStorage.removeItem("ua-onboarding-dismissed-v1");}catch(e){} window.__ua.S.onboard=true; window.__ua.sync && window.__ua.sync();})()`);
await settle(500);
await shot("onboarding.png");

console.log("shots ok");
ws.close(); child.kill(); process.exit(0);
