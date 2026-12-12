/* 大图可读性验收：节点必须看得见，关系边默认隐藏，点选后才展开它的边。
   同时守住性能：8854 节点 / 34k 边的结构图单帧应远低于「把边全画出来」的开销。 */
import { spawn } from "node:child_process";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { writeFileSync, existsSync } from "node:fs";
import { setTimeout as sleep } from "node:timers/promises";
const ROOT = resolve(import.meta.dirname, "..");
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const port = Number(process.argv[2] || 9531);
const file = resolve(ROOT, "demo", process.argv[3] || "deerflow.html");
/* 大图演示体积大、默认不入库：仓库里没有这张图时跳过而不是失败 */
if (!existsSync(file)) {
  console.log(JSON.stringify({ skipped: true, reason: "缺少大图演示：" + file + "（用 ua.py render 生成，或传 demo/dashboard.html）" }));
  process.exit(0);
}
const child = spawn(EDGE, ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
  "--force-device-scale-factor=1", "--user-data-dir=" + resolve(ROOT, "demo", "_lod_profile"),
  "--remote-debugging-port=" + port, "--window-size=1440,900",
  pathToFileURL(file).href + "?onboard=off&view=structural"], { stdio: "ignore" });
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
const shot = async n => {
  const r = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(resolve(ROOT, "demo", "preview", n), Buffer.from(r.result.data, "base64"));
};
await sleep(6000);
const before = JSON.parse(await ev(`JSON.stringify((()=>{const U=window.__ua;
  const bench=()=>{for(let w=0;w<3;w++)U.draw(performance.now());const xs=[];for(let i=0;i<6;i++){const t=performance.now();U.draw(performance.now());xs.push(performance.now()-t);}xs.sort((a,b)=>a-b);return Math.round(xs[3]);};
  return {nodes:U.D.nodes.length, edges:U.D.edges.length, draw:bench(),
    hint:document.getElementById('stageHint').textContent,
    bright:(()=>{const c=document.querySelector('canvas'),g=c.getContext('2d');
      const d=g.getImageData(c.width*0.25|0,c.height*0.2|0,c.width*0.5|0,c.height*0.6|0).data;let n=0;
      for(let i=0;i<d.length;i+=4) if(Math.max(d[i],d[i+1],d[i+2])>70) n++;
      return n;})()};})())`));
await shot("struct-lod.png");
const hub = await ev(`(()=>{const U=window.__ua;const c=new Map();for(const e of U.D.edges){if(e.type!=="calls")continue;c.set(e.target,(c.get(e.target)||0)+1);}
  return [...c.entries()].sort((a,b)=>b[1]-a[1])[0][0];})()`);
const after = JSON.parse(await ev(`JSON.stringify((()=>{const U=window.__ua;U.selectNode(${JSON.stringify(hub)});
  const bench=()=>{for(let w=0;w<3;w++)U.draw(performance.now());const xs=[];for(let i=0;i<6;i++){const t=performance.now();U.draw(performance.now());xs.push(performance.now()-t);}xs.sort((a,b)=>a-b);return Math.round(xs[3]);};
  const id=${JSON.stringify(hub)};
  return {incoming:(U.D.byNode.get(id)||[]).filter(c=>c.dir==="in").length, draw:bench()};})())`));
await sleep(800);
await shot("struct-lod-selected.png");

const fail = [];
if (!(before.nodes > 3500)) fail.push("节点数不足，无法验证大图 LOD");
if (!before.hint.includes("关系边已隐藏")) fail.push("缺少「关系边已隐藏」提示");
if (!(before.bright > 5000)) fail.push("节点几乎不可见（亮像素只有 " + before.bright + "）");
if (!(before.draw < 60)) fail.push("结构图单帧过慢：" + before.draw + "ms");
if (!(after.incoming > 0)) fail.push("点选后没有展开任何入边");
if (!(after.draw < 90)) fail.push("点选后单帧过慢：" + after.draw + "ms");
console.log(JSON.stringify({
  nodes: before.nodes, edges: before.edges,
  hintHidden: before.hint.includes("关系边已隐藏"),
  brightPixels: before.bright,
  drawBefore: before.draw, drawAfter: after.draw, selectedIncoming: after.incoming,
  ok: fail.length === 0, fail
}));
ws.close(); child.kill(); process.exit(fail.length ? 1 : 0);
