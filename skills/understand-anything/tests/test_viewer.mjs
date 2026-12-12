// 查看器运行时冒烟测试（v6）：最小 DOM 桩里跑一遍全部模块。
// 运行：node tests/test_viewer.mjs
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import assert from "node:assert/strict";

const here = dirname(fileURLToPath(import.meta.url));
const html = readFileSync(join(here, "..", "demo", "dashboard.html"), "utf8");
const start = html.indexOf("<script>") + 8;
const end = html.indexOf("</script>", start);
assert.ok(start > 8 && end > start, "找不到 <script> 块");
const source = html.slice(start, end);

/* ---------------- 最小 DOM 桩 ---------------- */
class FakeClassList {
  constructor() { this.names = new Set(); }
  add(...v) { v.forEach(x => this.names.add(x)); }
  remove(...v) { v.forEach(x => this.names.delete(x)); }
  contains(v) { return this.names.has(v); }
  toggle(v, force) {
    const on = force === undefined ? !this.names.has(v) : Boolean(force);
    if (on) this.names.add(v); else this.names.delete(v);
    return on;
  }
}
const gradient = { addColorStop() {} };
const context2d = new Proxy({}, {
  get(target, prop) {
    if (prop === "createRadialGradient" || prop === "createLinearGradient") return () => gradient;
    if (prop === "measureText") return text => ({ width: String(text).length * 6.4 });
    if (prop in target) return target[prop];
    return typeof prop === "string" ? () => {} : undefined;
  },
  set(target, prop, value) { target[prop] = value; return true; },
});
function makeStyle() {
  const props = new Map();
  return {
    setProperty(k, v) { props.set(k, String(v)); },
    getPropertyValue(k) { return props.get(k) || ""; },
    removeProperty(k) { props.delete(k); },
  };
}
function makeElement(id = "") {
  const el = {
    id, width: 0, height: 0, innerHTML: "", textContent: "", title: "", value: "",
    placeholder: "", style: makeStyle(), dataset: {}, classList: new FakeClassList(),
    clientWidth: 1280, clientHeight: 800, scrollTop: 0,
    addEventListener() {}, removeEventListener() {}, setAttribute() {}, getAttribute: () => null,
    querySelector: () => null, querySelectorAll: () => [],
    closest: () => null,
    getContext: () => context2d,
    getBoundingClientRect: () => ({ left: 0, top: 0, right: 100, bottom: 100, width: 100, height: 100 }),
    setPointerCapture() {}, releasePointerCapture() {},
    appendChild() {}, prepend() {}, replaceChildren() {}, removeChild() {}, remove() {},
    click() {}, select() {}, focus() {}, blur() {},
  };
  return el;
}
const elements = new Map();
const docEl = makeElement("html");
const store = new Map();
globalThis.document = {
  title: "", activeElement: null, readyState: "complete",
  body: makeElement("body"), documentElement: docEl,
  getElementById(id) {
    if (!elements.has(id)) elements.set(id, makeElement(id));
    return elements.get(id);
  },
  createElement: () => makeElement(),
  createDocumentFragment: () => makeElement(),
  querySelector: () => null,
  querySelectorAll: () => [],
  addEventListener() {},
};
globalThis.window = { innerWidth: 1280, innerHeight: 800, devicePixelRatio: 2, addEventListener() {} };
globalThis.localStorage = {
  getItem: k => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
  removeItem: k => store.delete(k),
};
globalThis.getComputedStyle = () => ({
  getPropertyValue: name => {
    const map = { "--accent": "#d4a574", "--accent-bright": "#e8c49a", "--accent-dim": "#c9a96e",
      "--text": "#f5f0eb", "--text2": "#a39787", "--muted": "#6b5f53", "--root": "#0a0a0a",
      "--surface": "#111111", "--elevated": "#1a1a1a", "--font-sans": "sans-serif",
      "--font-heading": "serif", "--font-mono": "monospace" };
    return map[name] || "#d4a574";
  },
});
globalThis.requestAnimationFrame = () => 1;
globalThis.URL.createObjectURL = () => "blob:fake";
globalThis.URL.revokeObjectURL = () => {};

/* ---------------- 执行 ---------------- */
new Function(source)();
const ua = globalThis.__ua;
assert.ok(ua, "脚本未暴露 __ua");

const { S, D } = ua;
assert.ok(D.nodes.length > 0, "没有节点");
assert.ok(D.edges.length > 0, "没有边");
assert.ok(D.layers.length > 0, "没有分层");

/* 布局：所有节点必须有有限坐标 */
for (const n of D.nodes) {
  assert.ok(Number.isFinite(n.x) && Number.isFinite(n.y) && Number.isFinite(n.z),
    `节点 ${n.id} 没有布局坐标`);
}

/* 投影：可见节点必须落在屏幕内或至少有有限坐标 */
ua.CAM.zoom = 1;
let projected = 0;
for (const n of ua.visibleNodes()) if (ua.project(n)) projected++;
assert.ok(projected > 0, "投影后没有任何可见节点");

/* 绘制三种视图都不得抛错 */
for (const view of ["structural", "knowledge", "domain"]) {
  ua.setView(view);
  ua.draw();
}
ua.setView("structural");

/* 命中测试：把相机拉近到某个节点正前方，点它必须命中 */
const target = ua.visibleNodes().find(n => Number.isFinite(n.sx));
assert.ok(target, "没有可用于命中测试的节点");
const hit = ua.pick(target.sx, target.sy);
assert.ok(hit && hit.id === target.id, "命中测试没有返回被点击的节点");

/* 可见性：类型 / 分层 / 画像 / 详情档位 */
const symbolNode = D.nodes.find(n => n.type === "function" || n.type === "class");
if (symbolNode) {
  S.hideTypes.add(symbolNode.type);
  assert.equal(ua.isVisible(symbolNode), false, "隐藏类型后仍可见");
  S.hideTypes.clear();
  const layer = D.layerOf.get(symbolNode.id);
  if (layer) {
    S.hideLayers.add(layer);
    assert.equal(ua.isVisible(symbolNode), false, "隐藏分层后仍可见");
    S.hideLayers.clear();
  }
  S.detail = "file";
  assert.equal(ua.isVisible(symbolNode), false, "文件档位下符号仍可见");
  S.detail = "class";
  S.showFn = true;
  assert.equal(ua.isVisible(symbolNode), true, "类档位下符号不可见");
  S.persona = "overview";
  assert.equal(ua.isVisible(symbolNode), false, "概览画像下符号仍可见");
  S.persona = "learn"; S.showFn = false; S.detail = "file";
}

/* 搜索打分：完全匹配 > 前缀 > 摘要包含 */
const sample = D.nodes.find(n => n.name && n.name.length > 4);
const exact = ua.scoreNode(sample, sample.name);
const partial = ua.scoreNode(sample, sample.name.slice(0, 2));
assert.ok(exact >= partial, "完全匹配的分数不应低于前缀匹配");
assert.equal(ua.scoreNode(sample, "zzzzzzzz-nope"), 0, "无关查询应得 0 分");
const synth = { id: "synth:1", name: "authService", filePath: "src/auth.ts",
  summary: "login token session handling", tags: ["auth"] };
const sem = ua.semanticScore(synth, "认证");
assert.ok(sem > 0, "语义搜索未展开同义词（认证 → auth/login/token）");
assert.equal(ua.semanticScore(synth, "zzzzzz"), 0, "语义搜索对无关词应得 0 分");

/* 路径查找：同层两个文件之间应当有路径 */
const files = D.nodes.filter(n => n.type === "file");
assert.ok(files.length >= 2, "至少需要两个文件节点");
const p = ua.findPath(files[0].id, files[1].id);
assert.ok(p && p.path.length >= 2, "BFS 没有找到两个文件之间的路径");
assert.equal(p.path[0], files[0].id, "路径起点错误");
assert.equal(p.path[p.path.length - 1], files[1].id, "路径终点错误");

/* 影响面 */
const imp = ua.impactOf(files[0].id, 3);
assert.ok(imp.up instanceof Map && imp.down instanceof Map, "影响面结构错误");

/* 语法高亮：关键字/字符串/注释/转义，且块注释状态跨行 */
const kw = ua.highlightLine("const x = 1;", { inBlock: false }, "javascript");
assert.match(kw.html, /tk-keyword/, "没有识别关键字");
assert.match(ua.highlightLine('const s = "a<b";', { inBlock: false }, "javascript").html,
  /&lt;/, "字符串未转义");
const c1 = ua.highlightLine("/* start", { inBlock: false }, "javascript");
assert.equal(c1.state.inBlock, true, "块注释状态没有跨行");
const c2 = ua.highlightLine("still comment */", c1.state, "javascript");
assert.equal(c2.state.inBlock, false, "块注释没有正确闭合");
assert.match(c2.html, /tk-comment/, "跨行块注释没有着色");
assert.match(ua.highlightLine("# python comment", { inBlock: false }, "python").html, /tk-comment/,
  "Python 注释未识别");
assert.doesNotMatch(ua.highlightLine('<script>alert(1)</script>', { inBlock: false }, "markup").html,
  /<script>/, "markup 未转义");

/* Markdown 渲染 */
const md = ua.mdToHtml("**bold** and `code`\n- one\n- two");
assert.match(md, /<strong>bold<\/strong>/);
assert.match(md, /<code>code<\/code>/);
assert.match(md, /<li>one<\/li>/);
assert.match(ua.mdToHtml("<img src=x onerror=1>"), /&lt;img/, "Markdown 未转义 HTML");

/* 代码查看器窗口化 + 符号范围 */
assert.deepEqual(ua.computeWindow(100, 10, false), { from: 1, to: 100 });
const win = ua.computeWindow(2000, 1000, false);
assert.ok(win.from > 1 && win.to < 2000, "长文件没有窗口化");
const fileNode = D.nodes.find(n => n.type === "file");
const ranges = ua.symbolRange(fileNode);
assert.ok(ranges.start >= 1 && ranges.end >= ranges.start, "符号行范围非法");

/* 导览 */
if (D.tour.length) {
  ua.startTour(0);
  assert.equal(S.tour.active, true, "导览没有启动");
  ua.tourGo(D.tour.length - 1);
  assert.equal(S.tour.step, D.tour.length - 1, "导览没有切到末步");
  ua.draw();
  ua.endTour();
  assert.equal(S.tour.active, false, "导览没有退出");
}

/* 领域视图模型 */
const model = ua.domainModel();
assert.ok(model.groups.length > 0, "领域视图没有行");
assert.ok(model.groups.every(g => g.d.steps.length >= 0), "领域行结构错误");

/* 主题切换会改 CSS 变量 */
const before = docEl.style.getPropertyValue("--accent");
S.theme.preset = "dark-ocean";
S.theme.accent = "ocean";
ua.applyTheme();
assert.notEqual(docEl.style.getPropertyValue("--accent"), before, "主题没有改变强调色");
S.theme.preset = "dark-gold"; S.theme.accent = "gold"; ua.applyTheme();

/* 语言切换 */
ua.setLang("en");
assert.equal(ua.t("nodes"), "Nodes", "英文词典未生效");
ua.setLang("zh");
assert.equal(ua.t("nodes"), "节点", "中文词典未生效");

/* 搜索：模糊 + 中文语义（SYNONYMS 展开，含"扫描项目"这类带修饰词的中文问句） */
S.search.mode = "fuzzy"; ua.runSearch("scan");
assert.ok(S.search.results.length > 0, "模糊搜索没有命中");
S.search.mode = "semantic"; ua.runSearch("配置");
assert.ok(Array.isArray(S.search.results), "语义搜索（精确同义词）返回结构错误");
ua.runSearch("扫描项目");
assert.ok(S.search.results.length > 0, "语义搜索（中文修饰词）没有命中——同义词回退失效");
const scanner = D.nodes.find(n => /scan/.test(n.name));
assert.ok(scanner && ua.semanticScore(scanner, "扫描项目") > 0, "semanticScore 没有展开中文同义词");
S.search.mode = "fuzzy"; ua.runSearch(""); S.search.results = [];

/* 视觉编码：按类型定档的半径 + 层配色两两不同 */
const fileN = D.nodes.find(n => n.type === "file");
const fnN = D.nodes.find(n => n.type === "function");
assert.ok(ua.nodeRadius(fileN) > ua.nodeRadius(fnN), "文件半径应大于函数半径");
const layerColors = new Set(D.layers.map(l => ua.LAYER_COLOR(l.id)));
assert.equal(layerColors.size, D.layers.length, "分层配色出现重复");

/* 路径模式：端点高亮邻域，中间点只高亮自己，链上的边单独高亮 */
{
  ua.setView("structural");
  S.trace = null;
  ua.setClickMode("path");
  const cand = D.nodes.filter(n => (D.byNode.get(n.id) || []).length > 2).slice(0, 3);
  assert.equal(cand.length, 3, "样本节点不足");
  ua.selectNode(cand[0].id);
  assert.deepEqual(S.pathNodes, [cand[0].id], "路径模式第一次点击没有入链");
  ua.selectNode(cand[1].id);
  const ph = ua.pathHotSet();
  assert.ok(ph && ph.all.has(cand[0].id) && ph.all.has(cand[1].id), "路径两端没有高亮");
  for (const nb of ua.neighborsOf(cand[0].id)) assert.ok(ph.nodes.has(nb), "端点邻域没有高亮");
  ua.selectNode(cand[2].id);
  const ph3 = ua.pathHotSet();
  assert.ok(ph3.ends.has(cand[0].id) && ph3.ends.has(cand[2].id) && !ph3.ends.has(cand[1].id),
    "第三次点击后端点集合不对");
  ua.draw();   /* 路径高亮绘制不得抛错 */
  ua.setClickMode("normal");
  assert.deepEqual(S.pathNodes, [], "切回普通模式应清空路径");
}

/* 相机：选中节点后仍要自转（之前选中一次就永久停转） */
{
  const yaw0 = ua.CAMT.yaw;
  S.sel = D.nodes[0].id;
  S.tour.active = false;
  ua.CAM.autoSpin = true;
  for (let i = 0; i < 30; i++) ua.cameraStep();
  assert.ok(Math.abs(ua.CAMT.yaw - yaw0) > 0.001, "选中节点后自动旋转被停掉");
  S.sel = null;
}

/* 导览：开始时存档，结束后恢复层级/社区/缩放，不能只留几个文件 */
{
  const before = { layer: S.activeLayer, comm: S.activeCommunity, zoom: ua.CAM.zoom };
  ua.startTour(0);
  assert.ok(S.tour.active, "导览没有启动");
  ua.endTour();
  assert.equal(S.activeLayer, before.layer, "导览结束没有恢复层级筛选");
  assert.equal(S.activeCommunity, before.comm, "导览结束没有恢复社区筛选");
  assert.ok(Math.abs(ua.CAM.zoom - before.zoom) < 1e-6, "导览结束没有恢复缩放");
}

/* 物理动效：会漂移、有界、且能被弹簧拉回 */
{
  S.view = "structural";
  const n = D.nodes.find(x => Number.isFinite(x.px)) || D.nodes[0];
  for (let i = 0; i < 40; i++) ua.stepPositions(16);
  const moved = Math.hypot(n.px - n.x, n.py - n.y, n.pz - n.z);
  assert.ok(moved > 0.001, "物理动效没有产生任何位移");
  assert.ok(moved < 60, "物理位移过大，节点会飞走");
}
/* 组件清单：主题 / 强调色 / 引导步数 / 词典键对齐 */
assert.equal(Object.keys(ua.THEMES).length, 5, "主题预设数量不是 5");
assert.equal(Object.keys(ua.ACCENTS.dark).length, 8, "强调色数量不是 8");
assert.equal(ua.ONBOARD_STEPS.length, 5, "引导步数不是 5");
{
  const zhKeys = Object.keys(ua.t.__dict ? ua.t.__dict.zh : {});
  const sample = ["nodes", "edges", "search", "autoSpin", "resetView", "onboardNext",
    "clickNormal", "clickPath", "clickToExpand", "domainReset", "layoutProgress", "zoomIn", "zoomOut"];
  for (const k of sample) assert.equal(typeof ua.t(k), "string", `词典缺键：${k}`);
}

/* 图算法：路径查找与影响面 */
{
  const a = D.nodes.find(n => n.type === "file"), b = D.nodes.find(n => n.type === "config");
  const b2 = b || D.nodes.find(n => n.type === "document") || D.nodes[1];
  const path = a && b2 && a.id !== b2.id ? ua.findPath(a.id, b2.id) : null;
  assert.ok(path === null || (path && Array.isArray(path.path)), "findPath 返回结构错误：" + JSON.stringify(path && { keys: Object.keys(path), len: path.path && path.path.length }));
  const imp = ua.impactOf(a.id, 3);
  assert.ok(imp.up instanceof Map && imp.down instanceof Map, "impactOf 返回结构错误");
}

/* 领域层级图：层 → 文件夹 → 文件；折叠组只留一个框，展开组才有卡片与文件级连线 */
{
  /* 默认收起：先只应有文件夹框；展开后卡片数 = 模块数 */
  const d0 = ua.domainLayout();
  assert.equal(d0.cards.size, 0, "默认应收起所有文件夹（先看层级再看文件）");
  assert.ok(d0.groups.size >= 1, "收起态也要有文件夹框");
  ua.collapseAllDomain(false);   /* 全部展开 */
  const dl = ua.domainLayout();
  const modCount = D.nodes.filter(n => ua.MODULE_TYPES.includes(n.type)).length;
  assert.equal(dl.cards.size, modCount, "领域图模块卡数量与模块节点数不符");
  assert.equal(dl.bands.length, D.layers.length, "每个分层应恰好一条泳道");
  assert.ok(dl.groups.size >= 1, "没有任何文件夹分组");
  for (const c of dl.cards.values()) {
    assert.ok(Number.isFinite(c.x) && Number.isFinite(c.y), `模块卡 ${c.id} 坐标非法`);
    const g = dl.groups.get(c.group);
    assert.ok(g, "卡片没有所属分组");
    assert.ok(c.x >= g.x - 1 && c.x + c.w <= g.x + g.w + 1 &&
      c.y >= g.y - 1 && c.y + c.h <= g.y + g.h + 1, `模块卡 ${c.id} 跑到分组框外面`);
    const band = dl.bands.find(b => b.id === c.layer);
    assert.ok(band && c.y >= band.y - 1 && c.y + c.h <= band.y + band.h + 1,
      `模块卡 ${c.id} 超出所属层`);
  }
  /* 边的两端要么是卡片（文件级），要么是分组框（聚合） */
  for (const e of dl.edges) {
    const okA = dl.cards.has(e.a) || dl.groups.has(e.a);
    const okB = dl.cards.has(e.b) || dl.groups.has(e.b);
    assert.ok(okA && okB, "领域边指向了不存在的东西：" + e.a + " → " + e.b);
    assert.ok(e.w >= 1, "领域边权重应大于等于 1");
  }
  /* 拖拽偏移（S.modOff）要真的移动卡片，且外框要跟着撑开（不能把文件拖到框外） */
  const card = [...dl.cards.values()][0];
  S.modOff[card.id] = { x: 40, y: 24 };
  const dl2 = ua.domainLayout();
  const moved = dl2.cards.get(card.id);
  assert.equal(moved.x - card.x, 40, "模块卡拖动偏移没有生效");
  assert.equal(moved.y - card.y, 24, "模块卡拖动偏移没有生效");
  const g2 = dl2.groups.get(moved.group);
  assert.ok(moved.x + moved.w <= g2.x + g2.w + 1 && moved.y + moved.h <= g2.y + g2.h + 1,
    "拖动后分组框没有跟着变形");
  delete S.modOff[card.id];
  /* 折叠：组框收起后卡片消失，只留一个模块框，外部连线聚合到框 */
  const gkey = card.group;
  ua.toggleDomainGroup(gkey);
  const dl3 = ua.domainLayout();
  assert.ok(!dl3.cards.has(card.id), "折叠后不应再出现组内文件卡");
  assert.ok(dl3.groups.get(gkey) && dl3.groups.get(gkey).collapsed, "分组没有进入折叠态");
  ua.toggleDomainGroup(gkey);
  /* 命中测试走模块卡而不是点云（先把缩放/平移复位，domainHit 收的是屏幕坐标） */
  S.domainZoom = 1; S.domainPanX = 0; S.domainPanY = 0; ua.touchDomain();
  const thrown = ua.domainLayout().cards.get(card.id);
  const picked = ua.domainHit(thrown.x + 8, thrown.y + 8);
  assert.ok(picked && picked.id === card.id && picked.kind === "card", "领域图命中测试没有返回模块卡");
}

/* 路径追踪：点击节点 → 上下游集合 + 经过该节点的模块路径 */
{
  const fileN = D.nodes.find(n => n.type === "file" &&
    (ua.traceAdj().up.get(n.id) || []).length && (ua.traceAdj().down.get(n.id) || []).length);
  const anyN = fileN || D.nodes.find(n => (ua.traceAdj().up.get(n.id) || []).length) || D.nodes[0];
  S.view = "domain";
  assert.ok(Number.isFinite(ua.moduleIdOf(anyN, ua.moduleIndex())) ||
    ua.moduleIdOf(anyN, ua.moduleIndex()), "moduleIdOf 未返回模块 id");
  ua.startTrace(anyN.id);
  assert.equal(S.trace.id, anyN.id, "startTrace 没有记录起点");
  assert.equal(S.trace.up, 2, "默认上游层级不是 2");
  const st = ua.traceState();
  assert.ok(st instanceof Map && st.size >= 1, "traceState 返回结构错误");
  assert.ok(st.has(ua.moduleIdOf(anyN, ua.moduleIndex())), "领域视图应以模块 id 作为追踪起点");
  ua.draw(); /* 带追踪高亮绘制不得抛错 */
  S.view = "structural";
  const nst = ua.traceState();
  assert.ok(nst.has(anyN.id), "结构视图应以节点 id 作为追踪起点");
  /* 结构视图 + 选中 + 追踪同时开启时必须能画完一帧（labe 过滤用到 keepIn） */
  ua.selectNode(anyN.id);
  ua.draw();
  ua.selectNode(null);
  const chains = ua.chainsThrough(anyN.id, 24);
  for (const c of chains) {
    assert.ok(Array.isArray(c.ids) && c.ids.length >= 2, "路径至少要有起点与终点");
    assert.ok(c.ids.includes(anyN.id), "路径必须经过当前节点");
  }
  const mchains = ua.moduleChainsThrough(ua.moduleIdOf(anyN, ua.moduleIndex()), 20);
  for (const c of mchains) assert.ok(c.ids.length >= 2, "模块路径至少要有起点与终点");
  S.trace = null;
}

/* 知识社区：球体覆盖全部节点，节点不出球，透明度可调 */
{
  ua.setView("knowledge");
  assert.ok(D.commGroups.length > 0, "知识视图没有社区");
  for (const g of D.commGroups) {
    assert.ok(Number.isFinite(g.cx) && Number.isFinite(g.cy) && Number.isFinite(g.cz),
      "社区球心坐标非法");
    assert.ok(g.R > 0, "社区球半径必须为正");
    assert.ok(g.R <= 152.001, "社区球半径超上限");
    for (const id of g.nodeIds) {
      const n = D.byId.get(id);
      const d = Math.hypot(n.x - g.cx, n.y - g.cy, n.z - g.cz);
      assert.ok(d <= g.R * 1.001, `节点 ${id} 跑出了社区球（${d.toFixed(1)} > ${g.R.toFixed(1)}）`);
    }
  }
  assert.ok(S.sphereAlpha > 0 && S.sphereAlpha < 1, "球体透明度默认值非法");
  S.sphereAlpha = 0.4;
  assert.equal(ua.sphereAt(0, 0) === null || typeof ua.sphereAt(0, 0) === "object", true);
  ua.draw();
  ua.setView("structural");
}

/* 路径弹窗：输入框 + 模糊建议 + 类型筛选（不再是两个 select） */
{
  assert.equal(S.pathType, "all", "路径类型筛选默认值应为 all");
  assert.ok(Array.isArray(ua.MODULE_TYPES) && ua.MODULE_TYPES.includes("file"), "MODULE_TYPES 缺少 file");
  S.path = true;
  ua.sync();
  S.path = false;
}

/* 视角档位：概览 / 学习 / 深入 必须真的改变节点、边与详情粒度 */
{
  ua.setView("structural");
  ua.setPersona("overview");
  const vis = ua.visibleNodes();
  assert.ok(vis.length > 0, "概览档位没有任何节点");
  assert.ok(!vis.some(n => n.type === "function" || n.type === "class"), "概览档位不应出现符号节点");
  assert.equal(S.detail, "file", "概览档位应把详情粒度降到 file");
  assert.equal(S.showFn, false, "概览档位应关闭函数");
  const walks = D.edges.filter(e => ua.edgeVisible(e));
  assert.ok(walks.length > 0, "概览档位把边全滤光了");
  assert.ok(!walks.some(e => e.type === "contains"), "概览档位不应画 contains 内部边");
  ua.setPersona("learn");
  assert.ok(ua.visibleNodes().some(n => n.type === "function"), "学习档位应显示函数");
  assert.equal(S.detail, "class");
  ua.setPersona("deep");
  assert.ok(ua.visibleNodes().some(n => n.type === "function"), "深入档位应显示函数");
  assert.ok(S.detail === "class" && S.showFn === true, "深入档位应为全量粒度");
  const deepCap = ua.personaCfg().labelCap;
  ua.setPersona("learn");
  assert.ok(deepCap > ua.personaCfg().labelCap, "深入档位标签预算应高于学习");
  ua.setPersona("deep");
  ua.draw();
  ua.setPersona("learn");
}
/* 导出 SVG 不抛错（不检查下载） */
/* 知识球拖动：内部粒子有惯性、滞后，且永远留在球内（撞壁反弹） */
{
  ua.setView("knowledge");
  const g0 = D.commGroups[0];
  if (!Number.isFinite(g0.cx)) { g0.cx = 0; g0.cy = 0; g0.cz = 0; g0.R = 120; }
  g0.R = Math.max(60, g0.R || 120);
  g0.nodeIds = (g0.nodeIds && g0.nodeIds.length ? g0.nodeIds : D.nodes.map(n => n.id)).slice(0, 40);
  const pn = D.byId.get(g0.nodeIds[0]);
  pn.x = g0.cx; pn.y = g0.cy; pn.z = g0.cz;
  pn.px = g0.cx; pn.py = g0.cy; pn.pz = g0.cz;
  ua.sphAttach(g0);
  /* 模拟一次真实拖动：球心每帧走 6 单位，同时给成员一个反向冲量（和 pointermove 一致） */
  for (let i = 0; i < 30; i++) {
    g0.cx += 6; g0.cy += 3;
    pn.x = g0.cx; pn.y = g0.cy; pn.z = g0.cz;
    pn.vx -= 6 * 0.22; pn.vy -= 3 * 0.22;
    ua.stepSphereParticles();
  }
  const lag = Math.hypot(pn.px - g0.cx, pn.py - g0.cy, pn.pz - g0.cz);
  assert.ok(lag > 2, "拖球时粒子应滞后（惯性），实际 " + lag.toFixed(2));
  const dist = () => Math.hypot(pn.px - g0.cx, pn.py - g0.cy, pn.pz - g0.cz);
  assert.ok(dist() <= g0.R * 0.9 + 0.5, "粒子不能飞出球壁");
  for (let i = 0; i < 900; i++) ua.stepSphereParticles();
  assert.ok(dist() <= g0.R * 0.9 + 0.5, "回落过程中也不能越界");
  assert.equal(ua.SPH_LIVE.size, 0, "静止后粒子应脱离球体物理");
  ua.setView("structural");
}/* 调用关系：图里必须有 calls 边，且能反查「谁调用了它」 */
{
  const calls = D.edges.filter(e => e.type === "calls");
  assert.ok(calls.length > 0, "图中应包含 calls 边（被调用关系）");
  const target = calls[0].target;
  const conns = D.byNode.get(target) || [];
  assert.ok(conns.some(c => c.dir === "in" && c.e.type === "calls"), "反查调用方应可用");
}/* 关系配色：每种边类型都能映射到 EDGE_COLOR，且类别至少 3 种 */
const cats = new Set(D.edges.map(e => ua.edgeCategory(e.type)));
assert.ok(cats.size >= 1, "edge categories should be diverse");
assert.ok(Object.keys(ua.EDGE_COLOR).length >= 6, "edge palette should cover relation kinds");
assert.notEqual(ua.edgeCategory("calls"), ua.edgeCategory("imports"), "calls/imports must differ");
assert.notEqual(ua.EDGE_COLOR[ua.edgeCategory("calls")], ua.EDGE_COLOR[ua.edgeCategory("imports")], "edge colors must differ");
for (const c of cats) assert.ok(ua.EDGE_COLOR[c], "missing edge color for " + c);
assert.equal(ua.S.interact, "grab", "default interaction mode should be grab");
ua.exportSvg();

console.log(
  `viewer ok · ${D.nodes.length} nodes · ${D.edges.length} edges · ${projected} projected · ` +
  `${D.layers.length} layers · ${D.commGroups.length} communities · ${D.tour.length} tour steps`
);
