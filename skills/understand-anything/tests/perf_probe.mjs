/* 大图性能体检：给任意已渲染的 dashboard 注入探针，用 CDP 读「布局 + 三视图单帧」耗时。
   用法：node tests/perf_probe.mjs demo/deerflow.html [端口]
   注：不依赖 dump-dom（Edge 新版 headless 不输出 DOM），也不需要 puppeteer。 */
import { readFileSync, writeFileSync } from "node:fs";
import { spawn } from "node:child_process";
import { setTimeout as sleep } from "node:timers/promises";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const htmlPath = resolve(process.argv[2] || "demo/deerflow.html");
const port = Number(process.argv[3] || 9333);
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";

const PROBE = `
<script>
(function(){
  function run(){
    var U = window.__ua; if (!U) return setTimeout(run, 200);
    var D = U.D, R = {};
    function bench(warm, n) {
      for (var w = 0; w < warm; w++) U.draw(performance.now());
      var xs = [];
      for (var i = 0; i < n; i++) { var t0 = performance.now(); U.draw(performance.now()); xs.push(performance.now() - t0); }
      xs.sort(function (a, b) { return a - b; });
      return Math.round(xs[Math.floor(n / 2)]);
    }
    try {
      R.nodes = D.nodes.length; R.edges = D.edges.length;
      var t = performance.now(), g = 0; U.layoutStructural();
      while (U.stepLayout(5000) && g++ < 500) {}
      R.layoutMs = Math.round(performance.now() - t); R.chunks = g;
      R.structDraw = bench(4, 8);
      d = performance.now(); U.setView("knowledge"); R.knowMs = Math.round(performance.now() - d);
      R.knowDraw = bench(4, 8);
      d = performance.now(); U.setView("domain"); R.domMs = Math.round(performance.now() - d);
      R.domDraw = bench(4, 8);
      U.collapseAllDomain(true);
      R.domCollapsedDraw = bench(4, 8);
      var dl = U.domainLayout();
      R.groups = dl.groups.size; R.cards = dl.cards.size; R.domEdges = dl.edges.length;
    } catch (e) { R.error = String(e && e.stack || e); }
    window.__perf = R;
  }
  if (document.readyState === "complete") run(); else window.addEventListener("load", run);
})();
</script></body>`;

const probePath = htmlPath.replace(/\.html$/, "._perf.html");
writeFileSync(probePath, readFileSync(htmlPath, "utf8").replace("</body>", PROBE), "utf8");

const edge = spawn(EDGE, [
  "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
  "--disable-crash-reporter", "--force-device-scale-factor=1",
  "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows",
  `--user-data-dir=${probePath}.profile`, `--remote-debugging-port=${port}`,
  "--window-size=1440,900", pathToFileURL(probePath).href + "?onboard=off",
], { stdio: "ignore" });

async function listPages() {
  try {
    const r = await fetch(`http://127.0.0.1:${port}/json/list`);
    return await r.json();
  } catch { return []; }
}

let page = null;
const deadline = Date.now() + 180000;
while (!page && Date.now() < deadline) {
  page = (await listPages()).find(t => t.type === "page" && t.url.includes("_perf.html"));
  if (!page) await sleep(250);
}
if (!page) { console.log("NO PAGE"); edge.kill(); process.exit(1); }

const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
let id = 0;
const pending = new Map();
ws.onmessage = ev => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
};
const send = (method, params = {}) => new Promise(r => {
  const mid = ++id; pending.set(mid, r); ws.send(JSON.stringify({ id: mid, method, params }));
});
const evalJs = async expr => {
  const r = await send("Runtime.evaluate", { expression: expr, returnByValue: true });
  return r.result && r.result.result && r.result.result.value;
};

let perf = null;
while (!perf && Date.now() < deadline) {
  perf = await evalJs("window.__perf ? JSON.stringify(window.__perf) : null");
  if (!perf) await sleep(500);
}
console.log(perf || "TIMEOUT");
ws.close();
edge.kill();
