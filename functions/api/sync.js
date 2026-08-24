/* =========================================================
   Cloudflare Pages Function · /api/sync
   — 全局共享一份状态（KV 单键 JSON），按 updatedAt 做
     每键「最后写入获胜」合并，实现手机 ↔ 电脑 双向同步。
   — 绑定：wrangler.toml 中 [[kv_namespaces]] binding="WORKBENCH"
   ========================================================= */
const STATE_KEY = "state";

export async function onRequest(context) {
  const { request, env } = context;
  const kv = env.WORKBENCH;
  if (!kv) {
    return new Response(JSON.stringify({ error: "KV 未绑定 WORKBENCH" }), {
      status: 500, headers: { "Content-Type": "application/json" }
    });
  }

  const noStore = { "Content-Type": "application/json", "Cache-Control": "no-store" };

  if (request.method === "GET") {
    let state;
    try { state = await kv.get(STATE_KEY, { type: "json" }); } catch (e) { state = null; }
    const docs = (state && state.docs) || {};
    return new Response(JSON.stringify({ docs }), { headers: noStore });
  }

  if (request.method === "POST") {
    let body;
    try { body = await request.json(); } catch (e) {
      return new Response(JSON.stringify({ error: "bad json" }), { status: 400, headers: noStore });
    }
    const incoming = (body && body.docs) || {};
    let state;
    try { state = await kv.get(STATE_KEY, { type: "json" }); } catch (e) { state = null; }
    const docs = (state && state.docs) || {};

    // 合并：逐键保留 updatedAt 较大的一方（相等时以客户端传入为准）
    for (const k in incoming) {
      const inc = incoming[k];
      if (!inc) continue;
      const incT = inc.updatedAt || 0;
      const curT = docs[k] ? (docs[k].updatedAt || 0) : 0;
      if (incT >= curT) docs[k] = { value: inc.value, updatedAt: incT };
    }

    try { await kv.put(STATE_KEY, JSON.stringify({ docs })); } catch (e) {
      return new Response(JSON.stringify({ error: "kv write failed" }), { status: 500, headers: noStore });
    }
    return new Response(JSON.stringify({ docs }), { headers: noStore });
  }

  return new Response(JSON.stringify({ error: "method not allowed" }), { status: 405, headers: noStore });
}
