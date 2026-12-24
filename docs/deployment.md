# 部署

网站是纯静态文件，部署在一台已有其他服务的 Linux 服务器上，由服务器上共享的 Caddy 网关直接读文件服务。原则是**只动自己的东西**：一个目录、一个网关片段，不改其他服务的任何配置。

- 地址：https://wanxiang.billpwchan.art/
- 服务器：`<server-ip>`，SSH 用户 `<ssh-user>`（具体值不写进仓库）
- 当前发布：见线上 `/release.json`
- 目录：`/srv/sites/wanxiang/releases/<发布号>`，`/srv/sites/wanxiang/current` 是指向当前版本的相对软链接；网关以只读方式挂载 `/srv/sites`
- 网关片段：`/config/sites-enabled/wanxiang.caddy`（源文件 `deploy/wanxiang.caddy`），包含安全头、CSP 和缓存规则
- 旧地址 `wanxiang.52-198-144-26.sslip.io` 继续可用，指向同一份文件；HTTPS 证书由网关自动管理

## 更新（常规流程）

```sh
node scripts/verify-site.mjs && node scripts/verify-ui.mjs      # 先在本地全部通过
python3 scripts/make_release.py                                  # 写 release.json，打包到 releases/wanxiang-static-<R>.tar.gz
R=<上一步打印的 release>
scp releases/wanxiang-static-$R.tar.gz <ssh-user>@<server-ip>:/tmp/   # 注意主机后面的冒号，漏了会在本地生成一个叫 <ssh-user>@… 的文件
ssh <ssh-user>@<server-ip> "sudo python3 - $R /tmp/wanxiang-static-$R.tar.gz" < deploy/update.py
GPU=1 node scripts/verify-ui.mjs https://wanxiang.billpwchan.art/  # 公网验收
```

`deploy/update.py` 在服务器上做的事：

1. 解压到新的 `releases/<R>`（拒绝覆盖已有版本、拒绝压缩包里的软链接和越界路径）；
2. 按 `release.json` 逐个核对 SHA-256，失败就删掉这个新目录；
3. 在同目录建临时软链接，再用 `os.replace` 原子替换 `current`；
4. 从公网请求 `/healthz` 和 `/release.json`，确认新版本在服务；失败就原子切回上一版并删掉新目录；
5. 成功后删除其他旧版本（服务器只保留当前版本）。

网关每次请求都重新解析 `current`，所以不重启、不重载任何东西。第一次部署时 `current` 不存在，同一个脚本照样可用。

## 改网关片段

安全头、CSP 或缓存规则改在 `deploy/wanxiang.caddy`，用服务器上共享网关自带的安装脚本装上：它先校验整个网关配置，再平滑重载，失败就恢复原片段。

```sh
scp deploy/wanxiang.caddy <ssh-user>@<server-ip>:/tmp/wanxiang.caddy
ssh <ssh-user>@<server-ip> '/opt/jchart/app/scripts/install_gateway_site_fragment.sh install wanxiang /tmp/wanxiang.caddy'
```

## 回退与撤下

服务器只保留当前版本。回退就是用旧的发布包重新走一遍更新流程（发布包在本地 `releases/`）。

撤下整个网站：`install_gateway_site_fragment.sh` 只管本站片段，把 `wanxiang.caddy` 从网关的 `sites-enabled` 移走并重载即可，`/srv/sites/wanxiang` 留着就能恢复。不要覆盖网关总配置、清理其他片段或停止其他容器。

## 隔离

静态网站没有数据库、账号、后台 API 或模型密钥，也没有自己的容器：网关以只读方式读 `/srv/sites/wanxiang/current`，没有新增主机端口，没有更改防火墙或其他应用。`deploy/verify_remote.py` 通过标准输入在服务器运行，核对线上文件与 `release.json`。

CSP 的 `script-src` 只允许 `'self'`（页面只有 `<script type="module" src="app.js">`，没有内联脚本和 `on*=` 属性）；`style-src` 保留 `'unsafe-inline'`，因为页面用了 style 属性。卡图在 `/assets/c/`，文件名是来源 URL 的摘要，长期缓存；HTML、JS、CSS 与数据使用 no-cache，后续更新会重新验证。全部请求素材来自同源，不依赖外部字体或图片 CDN。卡牌原始来源链接仅用于用户主动打开查证。

SSH 私钥仅在本机 SSH 客户端使用，未复制到服务器或网站目录。

## 发布记录

### 2026-11-27 改由共享网关直接服务

- 不再有 `wanxiang-guide` 容器：当前版本 `20260926-151739` 以硬链接搬到 `/srv/sites/wanxiang`，网关片段改为直接读文件（`root` + `file_server`），旧容器和 `/opt/wanxiang` 移除。
- 同时生效两条一直没上线的规则（以前改 Caddyfile 要重启容器）：`script-src` 去掉 `'unsafe-inline'`；长期缓存从已不存在的 `/assets/cards/*` 改到 `/assets/c/*`。
- 迁移前后首页、`app.js`、`app.css` 的状态码、内容摘要和响应头逐项一致（除新规则外）；公网 `GPU=1 node scripts/verify-ui.mjs` 51/51。

### 2026-09-23 深度研究版更新

- 发布 `20260923-074906`；前一版 `20260923-052344` 保留。
- 使用 `deploy/update.py` 核验 742 个文件后原子切换 `current`，无容器重启、无网关重载。
- 更新前后全部容器 ID、状态、启动时间、重启次数完全一致，全部网关片段摘要一致。
- 审计记录：`/opt/wanxiang/deploy/update-20260923-074906/`。
- 公网 HTTPS 首页、脚本、研究数据、原文与十个入口的头像/立绘逐字节匹配本地。

### 2026-09-23 本地推演版更新

- 发布 `20260923-132939`，前版 `20260923-074906` 保留。
- 核验 746 个静态文件后原子切换；所有容器 ID、状态、启动时间、重启次数与网关片段摘要不变。
- 无新增模型服务、API 密钥或后台进程；推演在浏览器 Web Worker 中执行。
- HTTPS 首页、四个推演文件、应用入口与数据共 10 个文件逐字节匹配；健康检查成功。
- 公网手机实测方案计算、第一步执行、撤销、研究入口与返回；无公网脚本错误、无损坏图片或外部图片请求。
- 审计：`/opt/wanxiang/deploy/update-20260923-132939/`。
- 后续发布增加运行 `node scripts/verify-planner.mjs`。

### 2026-09-26 v4「战术海报」+ 检索器验证版

- 发布 `20260926-025644`；前一版 `20260923-132939` 保留，可原子切回。
- 流程：`scripts/make_release.py` → scp 到 `/tmp` 并核对 SHA-256 → `sudo python3 - <release> <archive> < deploy/update.py`。
- 结果：1373 个文件摘要核验通过；`/healthz` ok；全部容器 ID/状态/启动时间/重启次数与网关片段摘要前后一致；没有重启容器、没有重载网关，未触碰服务器上的其他项目。
- 公网验收：`release.json`、首页、脚本、样式、证据数据、字体、GSAP、分享图逐字节匹配本地；`node scripts/verify-ui.mjs https://wanxiang.52-198-144-26.sslip.io/` 33/33 通过（生产 CSP 下无脚本错误）。

### 2026-09-26 文案清理 + 高清分层海报版

- 发布 `20260926-125503`；前一版 `20260926-025644` 保留，可原子切回。
- 1446 个文件摘要核验通过；`/healthz` ok；全部容器与网关片段摘要前后一致；未重启容器、未重载网关，未触碰其他项目。
- 公网验收：关键文件逐字节匹配；`verify-ui.mjs` 37/37；`verify-motion.mjs`（动效模式：视图过渡、平滑滚动、形变）无脚本错误。

### 2026-09-26 v5「冰晶」重构

- 发布 `20260926-145954`（全新前端：开局→对局副屏→路线页，官方棋手立绘 + 卡面原画，竖纹玻璃 WebGL），随后 `20260926-151739`（路线结论按机制推演 + 棋手全部对局口径重排，新增「体检」）。前一版 `20260926-125503` 保留，可原子切回。
- 769 个文件摘要核验通过；`/healthz` ok；全部容器与网关片段摘要前后一致；未重启容器、未重载网关，未触碰其他项目。
- 公网验收：关键文件逐字节匹配；`node scripts/verify-ui.mjs https://wanxiang.52-198-144-26.sslip.io/` 50/50（开 WebGL：`GPU=1`）。
- 发布包从约 60MB 降到 17MB：旧抠图、PNG 卡图、GSAP/Lenis 移到 `research/v4/retired/`，不再上线。
