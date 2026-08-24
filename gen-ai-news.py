#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI 日报晨报 自动生成脚本（卡片版 + 工作台数据 JS）
- 调用 aihot 日报接口；当日无则回退最近一期（索引 -> 最近日期）
- 产出：
    ai-daily-cards.html        独立卡片晨报（单文件，可 iframe / 独立打开）
    ai-daily-compact.html      极简列表版（备用）
    news-data.js               供 personal-work-hub/index.html 的「今日 AI 晨报」面板加载
依赖：仅 Python 标准库
"""
import urllib.request, urllib.error, json, os, datetime, html

API = "https://aihot.virxact.com/api/v1"
HERE = os.path.dirname(os.path.abspath(__file__))
# 若脚本放在 personal-work-hub 内，则 HUB=脚本目录；否则用上层
HUB = HERE if os.path.exists(os.path.join(HERE, "index.html")) else os.path.join(HERE, "personal-work-hub")
UA = "aihot-skill/1.2.1 (+https://aihot.virxact.com/aihot-skill/)"

FIXED = ["模型发布/更新", "产品发布/更新", "行业动态", "论文研究", "技巧与观点"]

def get_json(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def beijing_date(iso):
    dt = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(
        datetime.timezone(datetime.timedelta(hours=8)))
    wd = ["周一","周二","周三","周四","周五","周六","周日"][dt.weekday()]
    return f"{dt.year}年{dt.month}月{dt.day}日 {wd}"

def load_daily():
    today = datetime.date.today().isoformat()
    try:
        obj = get_json(f"{API}/dailies/{today}")
        return obj["report"], today
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    # 回退：取最近一期
    idx = get_json(f"{API}/dailies?limit=7")
    # 兼容两种返回结构：{ "dailies": [...] } 或 { "items": [...] }
    listing = idx.get("dailies") or idx.get("items") or []
    dates = [d.get("date") for d in listing if d.get("date")]
    if not dates:
        raise RuntimeError("无可用日报索引")
    latest = sorted(dates)[-1]
    obj = get_json(f"{API}/dailies/{latest}")
    return obj["report"], latest

def short(summary, maxlen=40):
    s = (summary or "").strip()
    for sep in ["。", "！", "？", "\n"]:
        idx = s.find(sep)
        if 0 < idx < 60:
            s = s[:idx]
            break
    return s if len(s) <= maxlen else s[:maxlen] + "…"

def build(report):
    date_str = report["date"]
    aihot_link = report.get("links", {}).get("aihot", "https://aihot.virxact.com/")
    api_sections = {s["label"]: s["items"] for s in report.get("sections", [])}
    sections_out, counter = [], 0
    for label in FIXED:
        items = api_sections.get(label, [])
        numbered = []
        for it in items:
            counter += 1
            numbered.append({"n": counter, "item": it})
        sections_out.append({"label": label, "items": numbered})
    return sections_out, counter, date_str, aihot_link

def render_cards(sections_out, total, date_human, aihot_link):
    sections_html = []
    for sec in sections_out:
        label, items = sec["label"], sec["items"]
        if not items:
            continue
        cards = []
        for e in items:
            n, it = e["n"], e["item"]
            title = it["title"]
            href = it.get("links", {}).get("aihot") or it.get("links", {}).get("original") or "#"
            sm = short(it.get("summary", ""))
            src = it.get("source", {}).get("name", "")
            cards.append(f'''
      <a class="card" href="{html.escape(href)}" target="_blank" rel="noopener noreferrer">
        <div class="top"><span class="num">{n:02d}</span><span class="tag">{html.escape(label)}</span></div>
        <div class="title">{html.escape(title)}</div>
        <div class="sum">{html.escape(sm)}</div>
        <div class="src">{html.escape(src)} ↗</div>
      </a>''')
        sections_html.append(f'''
    <section class="block">
      <h2 class="blk-title">{html.escape(label)}</h2>
      <div class="grid">{''.join(cards)}</div>
    </section>''')
    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI 晨报 · {date_human}</title>
<style>
  :root {{ --bg:#0d1117; --card:#161b22; --line:#232a33; --text:#e6edf3; --dim:#8b949e; --accent:#58a6ff; --accent2:#bc8cff; }}
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ background:var(--bg); color:var(--text);
    font-family:-apple-system,"PingFang SC","Microsoft YaHei",Roboto,sans-serif;
    line-height:1.5; padding:18px 16px 30px; }}
  .hd {{ font-size:16px; font-weight:800; margin-bottom:4px; }}
  .hd span {{ color:var(--accent); }}
  .sub {{ font-size:12px; color:var(--dim); margin-bottom:18px; }}
  .block {{ margin-bottom:22px; }}
  .blk-title {{ font-size:13px; font-weight:700; letter-spacing:1px; color:var(--dim); margin-bottom:10px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(240px,1fr)); gap:12px; }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:12px;
    padding:13px 14px; display:flex; flex-direction:column; gap:7px; text-decoration:none;
    color:var(--text); transition:.16s; }}
  .card:hover {{ border-color:var(--accent); transform:translateY(-2px); box-shadow:0 6px 18px rgba(0,0,0,.35); }}
  .top {{ display:flex; align-items:center; gap:8px; }}
  .num {{ font-size:11px; font-weight:800; color:#0d1117; background:linear-gradient(135deg,var(--accent),var(--accent2));
    border-radius:5px; min-width:24px; height:19px; display:inline-flex; align-items:center; justify-content:center; }}
  .tag {{ font-size:11px; color:var(--dim); }}
  .title {{ font-size:14px; font-weight:700; line-height:1.4; }}
  .sum {{ font-size:12px; color:var(--dim); line-height:1.45; }}
  .src {{ font-size:11px; color:var(--accent); margin-top:auto; }}
  .ft {{ margin-top:20px; font-size:11px; color:var(--dim); }}
  .ft a {{ color:var(--accent); }}
  @media (max-width:520px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
</style>
</head>
<body>
  <div class="hd">AI 晨报 · <span>{date_human}</span></div>
  <div class="sub">共 {total} 条 · 点击卡片看原文</div>
  {''.join(sections_html)}
  <div class="ft">数据源：<a href="{html.escape(aihot_link)}" target="_blank" rel="noopener noreferrer">AIHOT</a> 每日精选 · 内容版权归原作者</div>
</body>
</html>'''

def render_newsdata(sections_out, total, date_str, aihot_link):
    # 扁平化为带 cat 的条目，供 index.html 的 CAT 映射使用
    cat_map = {  # 中文版块 -> 现有面板的 cat key
        "模型发布/更新": "ai-models", "产品发布/更新": "ai-products",
        "行业动态": "industry", "论文研究": "paper", "技巧与观点": "tip",
    }
    items = []
    for sec in sections_out:
        for e in sec["items"]:
            it = e["item"]
            items.append({
                "n": e["n"], "cat": cat_map.get(sec["label"], "tip"),
                "title": it["title"], "summary": short(it.get("summary", ""), 60),
                "source": it.get("source", {}).get("name", ""),
                "url": it.get("links", {}).get("aihot") or it.get("links", {}).get("original"),
            })
    payload = {
        "date": date_str, "total": total, "source": aihot_link,
        "updatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "items": items,
    }
    return "window.AI_NEWS=" + json.dumps(payload, ensure_ascii=False) + ";\n"

def main():
    report, used_date = load_daily()
    sections_out, total, date_str, aihot_link = build(report)
    date_human = beijing_date(date_str + "T00:00:00+08:00")

    cards = render_cards(sections_out, total, date_human, aihot_link)
    with open(os.path.join(HUB, "ai-daily-cards.html"), "w", encoding="utf-8") as f:
        f.write(cards)

    newsdata = render_newsdata(sections_out, total, date_str, aihot_link)
    with open(os.path.join(HUB, "news-data.js"), "w", encoding="utf-8") as f:
        f.write(newsdata)

    print(f"OK date={date_str} total={total} used_date={used_date} -> {HUB}")

if __name__ == "__main__":
    main()
