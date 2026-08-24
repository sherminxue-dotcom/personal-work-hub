#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
时代少年团 动态抓取脚本
- B站：抓取官方账号（mid=3546630773016865）最新投稿，可标记「团综/综艺」相关。
- 微博：尽力用访客 Cookie 抓取「时代少年团」相关最新微博；失败则回退为链接+说明。
输出：tnt-data.js  （window.TNT_DATA = {...}），供 index.html 直接 <script> 加载。
依赖：仅 Python 标准库（urllib / json / ssl / re / time）。
"""
import urllib.request, urllib.parse, json, ssl, re, time, os, sys

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
HERE = os.path.dirname(os.path.abspath(__file__))

# ---------- 配置 ----------
BILI_MID = 3546630773016865          # 时代少年团 官方 B站 UID
BILI_COUNT = 12                       # 抓取最新条数
# 团综 / 综艺 关键词（命中则高亮标记）
VARIETY_KW = ["团综", "综艺", "on fire", "少年on", "浅炸", "名侦探", "去野", "接招", "练习生"]

# 微博：搜索「时代少年团」相关最新微博（含官方 + 粉丝讨论）
WEIBO_QUERY = "时代少年团"
WEIBO_COUNT = 10


def http_get(url, headers=None, data=None, timeout=25):
    h = {"User-Agent": UA, "Accept": "*/*", "Connection": "close"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                return r.status, r.read().decode("utf-8", "replace"), r.headers
        except Exception as e:
            if attempt == 2:
                return None, f"ERR {type(e).__name__}: {e}", {}
            time.sleep(1.5 * (attempt + 1))


def get_buvid():
    """B站未带 buvid3 时空间接口极易被限流（-799）。先取一次指纹 cookie。"""
    st, body, _ = http_get("https://api.bilibili.com/x/frontend/finger/spi")
    if st != 200:
        return ""
    try:
        d = json.loads(body)
        b3 = d.get("data", {}).get("b_3", "")
        b4 = d.get("data", {}).get("b_4", "")
        if b3:
            return f"buvid3={b3};" + (f" buvid4={b4};" if b4 else "")
    except Exception:
        pass
    return ""


def fetch_bilibili():
    out = {"ok": False, "reason": "", "link": f"https://space.bilibili.com/{BILI_MID}",
           "videos": [], "variety": []}
    cookie = get_buvid()
    base_headers = {"Referer": f"https://space.bilibili.com/{BILI_MID}"}
    if cookie:
        base_headers["Cookie"] = cookie
    url = (f"https://api.bilibili.com/x/space/arc/search?mid={BILI_MID}"
           f"&ps={BILI_COUNT}&pn=1&order=pubdate")
    for attempt in range(4):
        st, body, _ = http_get(url, base_headers)
        if st != 200:
            out["reason"] = f"B站接口返回状态 {st}"
            time.sleep(3)
            continue
        try:
            d = json.loads(body)
        except Exception:
            out["reason"] = "B站接口返回非 JSON"
            time.sleep(3)
            continue
        if d.get("code") != 0:
            out["reason"] = f"B站接口错误：{d.get('message')}"
            time.sleep(3 * (attempt + 1))
            continue
        break
    try:
        d = json.loads(body)
    except Exception:
        out["reason"] = "B站接口返回非 JSON"
        return out
    if d.get("code") != 0:
        out["reason"] = f"B站接口错误：{d.get('message')}"
        return out
    vlist = d.get("data", {}).get("list", {}).get("vlist", [])
    for v in vlist:
        title = v.get("title", "").strip()
        is_var = any(k.lower() in title.lower() for k in VARIETY_KW)
        pic = v.get("pic", "") or ""
        if pic.startswith("//"):
            pic = "https:" + pic
        item = {
            "title": title,
            "bvid": v.get("bvid", ""),
            "link": f"https://www.bilibili.com/video/{v.get('bvid','')}",
            "created": int(v.get("created", 0)),
            "play": int(v.get("play", 0) or 0),
            "danmaku": int(v.get("video_review", 0) or 0),
            "duration": v.get("length", ""),
            "pic": pic,
            "variety": is_var,
        }
        out["videos"].append(item)
        if is_var:
            out["variety"].append(item)
    out["ok"] = True
    return out


def get_weibo_visitor_cookie():
    """尽力获取微博访客 Cookie（SUB/SUBP）。失败返回空字符串。"""
    t = str(int(time.time() * 1000))
    enter = (f"https://passport.weibo.com/visitor/visitor?a=enter&cb=visitor"
             f"&_={t}")
    st, body, _ = http_get(enter)
    if st != 200:
        return ""
    try:
        m = re.search(r'"tid"\s*:\s*"([^"]+)"', body)
        c = re.search(r'"conf"\s*:\s*"([^"]+)"', body)
        tid = m.group(1) if m else None
        conf = c.group(1) if c else "0"
    except Exception:
        return ""
    if not tid:
        return ""
    time.sleep(0.6)
    t2 = str(int(time.time() * 1000))
    inc = (f"https://passport.weibo.com/visitor/visitor?a=incarnate&t={tid}"
           f"&w=2&c={conf}&cb=incarnate&_={t2}")
    st, body, _ = http_get(inc)
    if st != 200:
        return ""
    try:
        sub = re.search(r'"sub"\s*:\s*"([^"]+)"', body)
        subp = re.search(r'"subp"\s*:\s*"([^"]+)"', body)
        if sub:
            return f"SUB={sub.group(1)}; " + (f"SUBP={subp.group(1)};" if subp else "")
    except Exception:
        return ""
    return ""


def fetch_weibo():
    out = {"ok": False, "reason": "", "link": "https://s.weibo.com/weibo?q=" +
           urllib.parse.quote(WEIBO_QUERY), "posts": []}
    # 优先使用用户提供的真实 Cookie（在环境变量 WEIBO_COOKIE 或 weibo_cookie.txt 中）
    cookie = os.environ.get("WEIBO_COOKIE", "").strip()
    if not cookie and os.path.exists(os.path.join(HERE, "weibo_cookie.txt")):
        with open(os.path.join(HERE, "weibo_cookie.txt"), encoding="utf-8") as f:
            cookie = f.read().strip()
    if not cookie:
        cookie = get_weibo_visitor_cookie()
    if not cookie:
        out["reason"] = "未能获取微博 Cookie（接口登录墙），已回退为官网链接"
        return out
    container = "100103type=1&q=" + urllib.parse.quote(WEIBO_QUERY)
    url = ("https://m.weibo.cn/api/container/getIndex?containerid=" +
           urllib.parse.quote(container) + "&page=1")
    st, body, _ = http_get(url, {"Cookie": cookie, "Referer": "https://m.weibo.cn/"})
    if st != 200:
        out["reason"] = f"微博接口返回状态 {st}"
        return out
    try:
        d = json.loads(body)
    except Exception:
        out["reason"] = "微博接口返回非 JSON（Cookie 可能失效）"
        return out
    if d.get("ok") != 1:
        out["reason"] = f"微博接口未授权：{d.get('msg','')}"
        return out
    cards = d.get("data", {}).get("cards", [])
    seen = 0
    for card in cards:
        if seen >= WEIBO_COUNT:
            break
        mb = card.get("mblog")
        if not mb:
            continue
        raw = re.sub(r"<[^>]+>", "", mb.get("text", ""))
        raw = re.sub(r"[\u200b\u3000]+", " ", raw).strip()
        created = mb.get("created_at", "")
        out["posts"].append({
            "text": raw[:140],
            "created": created,
            "reposts": int(mb.get("reposts_count", 0) or 0),
            "comments": int(mb.get("comments_count", 0) or 0),
            "likes": int(mb.get("attitudes_count", 0) or 0),
            "link": f"https://m.weibo.cn/detail/{mb.get('bid','')}",
            "user": (mb.get("user", {}) or {}).get("screen_name", ""),
        })
        seen += 1
    if out["posts"]:
        out["ok"] = True
    else:
        out["reason"] = "微博访客 Cookie 有效但无内容返回"
    return out


def main():
    print("抓取 B站 动态…")
    bili = fetch_bilibili()
    print(f"  B站 ok={bili['ok']} 视频数={len(bili['videos'])} 团综相关={len(bili['variety'])}"
          + (f"  ({bili['reason']})" if not bili['ok'] else ""))
    print("抓取 微博 动态…")
    weibo = fetch_weibo()
    print(f"  微博 ok={weibo['ok']} 条数={len(weibo['posts'])}"
          + (f"  ({weibo['reason']})" if not weibo['ok'] else ""))

    data = {
        "updatedAt": int(time.time()),
        "bilibili": bili,
        "weibo": weibo,
        "varietyKeywords": VARIETY_KW,
    }
    js = "window.TNT_DATA = " + json.dumps(data, ensure_ascii=False, indent=2) + ";\n"
    out_path = os.path.join(HERE, "tnt-data.js")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(js)
    print(f"已写入 {out_path}（{len(js)} 字节）")


if __name__ == "__main__":
    main()
