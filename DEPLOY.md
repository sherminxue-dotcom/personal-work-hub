# 工作台 · 跨设备同步部署指南

把你重做的工作台（含手机版 `mobile.html`）部署到 Cloudflare Pages，
得到一个**任何网络都能打开的链接**，并且手机和电脑**共用同一份数据**自动双向同步。

> 你已经在用 Cloudflare（bus 到站 Worker），所以这一步很顺。
> 同步数据存在 Cloudflare KV（一个 JSON 文档），不经过任何其他服务器。

---

## 一、准备（只需一次）

1. 安装并登录 Wrangler（Cloudflare 官方命令行）：
   ```powershell
   npm install -g wrangler
   wrangler login        # 浏览器里授权，跟着提示走
   ```

2. 在 `personal-work-hub` 目录里创建一个 KV 命名空间（全局共享存储）：
   ```powershell
   cd personal-work-hub
   wrangler kv namespace create WORKBENCH
   ```
   命令会返回一段 JSON，里面有 `"id": "...."`。把它复制到 `wrangler.toml` 里，
   替换掉这一行的 `REPLACE_WITH_YOUR_KV_ID`：
   ```toml
   [[kv_namespaces]]
   binding = "WORKBENCH"
   id = "这里粘贴你的 id"
   ```

---

## 二、部署（每次更新前端后跑一次）

```powershell
wrangler pages deploy . --project-name workbench-sync
```

首次会让你确认创建 Pages 项目；之后每次部署都会生成新的预览，
并在末尾给出**生产域名**，类似：

```
https://workbench-sync.pages.dev
```

把这个域名发到手机（微信/备忘录都行），手机浏览器打开就是「手机版工作台」。
电脑上也用同一个链接打开，两边数据自动同步。

> 想绑定自己的域名？在 Cloudflare 仪表盘 → Pages → 你的项目 → 自定义域 里添加即可。

---

## 三、怎么用同步

- **同一个链接，手机和电脑都打开**，记录会自动双向同步：
  - 手机上记的待办、晨报、小结、关注词，电脑刷新后就有；反之亦然。
  - 顶部「同步」状态：显示「已同步 · 时间」= 云端正常；「离线 · 本地保存」= 当前没网，
    联网后自动补传。点一下同步胶囊可手动立即同步。
- **离线也能用**：没网时数据先存在本机，恢复网络后自动上传，不会丢。
- **天气定位 / 巴士链接**也跟着账号同步，换设备不用重新设。

### 如果你之前在电脑本地（file://）已经存了数据
本地文件打开和线上链接是**不同来源**，数据不互通。处理方式（一次性）：
1. 在电脑本地打开旧 `index.html` → 数据备份 → 导出 JSON。
2. 打开线上链接 → 更多 → 数据备份 → 导入恢复。
之后就以线上链接为准，两边同步。

---

## 四、文件说明

| 文件 | 作用 |
|---|---|
| `index.html` | 电脑版工作台（仪表盘），已接入同步 |
| `mobile.html` | **手机版**（底部标签导航），这就是你要的「手机链接」 |
| `sync.js` | 同步层：透明包装 localStorage，把记录推/拉到 KV |
| `functions/api/sync.js` | Cloudflare Pages 后端：按 updatedAt 合并两端数据 |
| `wrangler.toml` | Pages + KV 配置 |

---

## 五、注意事项 / 已知边界

- **同步模型**：每个数据键按「最后修改时间」获胜（LWW）。对单人在两部设备**先后**使用完全没问题。
  若**两部设备同时离线各改各的、再联网**，极个别情况下较晚同步的一方可能覆盖较早一方的整段（例如待办数组）。
  正常顺手使用不会触发；真要保险就勤点「立即同步」。
- **小结图片**以 base64 内嵌，多图时单条同步包会变大（几 MB 内 OK，KV 单值上限 25MB）。
- **删除/清空**也会同步：在手机点「清空全部」，电脑端也会清空，请确认后再操作。
- 想彻底重置云端数据：`wrangler kv key delete --binding=WORKBENCH state`（会清空所有同步内容）。

---

## 六、本地预览（不部署也能看界面）

直接用浏览器打开 `mobile.html` 或 `index.html` 即可，此时同步层会自动降级为「仅本机存储」，
界面、功能都不受影响，只是不同设备之间不互通——部署后才互通。
