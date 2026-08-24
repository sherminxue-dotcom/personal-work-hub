/* =========================================================
   sync.js · 工作台跨设备同步层
   — 透明包装 window.localStorage：对「需同步」的键，
     本地照常落盘（离线可用），并异步把变更推到 Cloudflare KV；
     定时拉取远端，按 updatedAt 做「最后写入获胜」合并。
   — 无需后端时（file:// 或部署前）自动降级为纯本地存储。
   ========================================================= */
(function () {
  // 真实 localStorage（捕获一次，之后用包装对象替换 window.localStorage）
  const realLS = window.localStorage;

  // 需要同步的键（含按日期前缀）
  const SYNC_PREFIXES = [
    "wb_workbench_tasks", // 待办数组
    "wb_follow",          // 关注词数组
    "wb_brief_",          // 每日晨报（按日期）
    "wb_summary_",        // 每日小结（按日期，含图片 base64）
    "wb_wx_loc",          // 天气定位
    "wb_bus_url"          // 巴士自定义源
  ];
  const isSynced = (k) => SYNC_PREFIXES.some((p) => k === p || k.startsWith(p));

  const META_KEY = "__wb_meta"; // { key: updatedAt }
  const API = "/api/sync";

  const getMeta = () => { try { return JSON.parse(realLS.getItem(META_KEY) || "{}"); } catch (e) { return {}; } };
  const setMeta = (m) => { try { realLS.setItem(META_KEY, JSON.stringify(m)); } catch (e) {} };

  let dirty = new Set();
  let pushTimer = null;
  let retryTimer = null;
  let enabled = null;       // null=未知, true=已连, false=离线
  let firstPullDone = false;

  const setStatus = (t) => {
    const el = document.getElementById("sync-text");
    if (el) el.textContent = t;
    const dot = document.querySelector(".sync .dot");
    if (dot) dot.style.background = enabled === false ? "var(--faint)" : "var(--low)";
  };

  function schedulePush() {
    if (pushTimer) return;
    pushTimer = setTimeout(doPush, 1000);
  }
  function scheduleRetry() {
    if (retryTimer) return;
    retryTimer = setTimeout(() => { retryTimer = null; if (dirty.size) doPush(); }, 8000);
  }

  async function doPush() {
    pushTimer = null;
    if (enabled === false) return;
    const m = getMeta();
    const docs = {};
    dirty.forEach((k) => { docs[k] = { value: realLS.getItem(k), updatedAt: m[k] || 0 }; });
    dirty.clear();
    if (!Object.keys(docs).length) return;
    try {
      const r = await fetch(API, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ docs })
      });
      if (!r.ok) throw new Error("http " + r.status);
      const data = await r.json();
      if (data && data.docs) adopt(data.docs);
      enabled = true;
      setStatus("已同步 · " + new Date().toLocaleTimeString());
    } catch (e) {
      enabled = false;
      setStatus("离线 · 本地保存");
      Object.keys(docs).forEach((k) => dirty.add(k)); // 稍后重试
      scheduleRetry();
    }
  }

  // 远端 → 本地：仅当远端更新时间更新时才覆盖
  function adopt(docs) {
    const m = getMeta();
    for (const k in docs) {
      const d = docs[k];
      if (!isSynced(k)) continue;
      if ((d.updatedAt || 0) > (m[k] || 0)) {
        if (d.value === null || d.value === undefined) realLS.removeItem(k);
        else realLS.setItem(k, d.value);
        m[k] = d.updatedAt;
      }
    }
    setMeta(m);
  }

  async function pull() {
    let pulled = false;
    try {
      const r = await fetch(API, { method: "GET", headers: { "Cache-Control": "no-store" } });
      if (!r.ok) throw new Error("http " + r.status);
      const data = await r.json();
      if (data && data.docs) adopt(data.docs);
      enabled = true;
      setStatus("已同步 · " + new Date().toLocaleTimeString());
      pulled = true;
    } catch (e) {
      enabled = false;
      setStatus("离线 · 本地保存");
    } finally {
      firstPullDone = true;
      if (window.__wbSeedIfEmpty) window.__wbSeedIfEmpty(); // 先灌示例（仅当两端都空）
      if (window.__wbReload) window.__wbReload();           // 再用最新数据刷新界面
    }
    return pulled;
  }

  // 包装对象：读/删直接走真实存储；写同步键时记录 updatedAt 并标记脏
  const wrapper = {
    get length() { return realLS.length; },
    key(i) { return realLS.key(i); },
    getItem(k) { return realLS.getItem(k); },
    removeItem(k) {
      realLS.removeItem(k);
      if (isSynced(k)) { const m = getMeta(); delete m[k]; setMeta(m); dirty.add(k); schedulePush(); }
    },
    setItem(k, v) {
      realLS.setItem(k, String(v));
      if (isSynced(k)) { const m = getMeta(); m[k] = Date.now(); setMeta(m); dirty.add(k); schedulePush(); }
    },
    clear() { realLS.clear(); }
  };
  try {
    Object.defineProperty(window, "localStorage", { value: wrapper, configurable: true, writable: true });
  } catch (e) {
    try { window.localStorage = wrapper; } catch (_) {}
  }

  window.WB_Sync = {
    pull,
    push: doPush,
    isEnabled: () => enabled,
    force: () => { if (window.WB_Sync) { window.WB_Sync.push(); window.WB_Sync.pull(); } },
    reload: () => { if (window.__wbReload) window.__wbReload(); }
  };

  // 初始化：DOM 就绪后首次拉取；之后每 30s 轻量同步
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", pull);
  else pull();
  setInterval(pull, 30000);

  // 页面隐藏/关闭前尽量把脏数据推一次
  window.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden" && dirty.size) doPush(); });
  window.addEventListener("pagehide", () => { if (dirty.size) doPush(); });
})();
