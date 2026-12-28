# 软考高项知识库 · 前端

基于 Vue 3 + Vite + TypeScript 的知识库前端：知识地图、章节与文档阅读、混合检索、AI 流式问答、速记卡片与用户登录。数据与接口由同级目录 `../backend` 的 FastAPI 服务提供。

## 页面预览

### 知识地图（首页）

![知识地图](docs/screenshots/home.jpg)

### 文档阅读（目录 / 正文 / 速记点三栏常驻）

![文档阅读](docs/screenshots/document.jpg)

### 知识库搜索（混合检索 + 关键词高亮）

![知识库搜索](docs/screenshots/search.jpg)

### AI 知识库问答（流式输出 + 引用来源）

![AI 知识库问答](docs/screenshots/qa.jpg)

### 速记卡片

![速记卡片](docs/screenshots/highlights.jpg)

### 登录 / 注册

![登录](docs/screenshots/login.jpg)

## 功能特性

- **知识地图**：按三部分展示 24 章卡片（重要度星级、Day 映射、小节数），章节卡片点击可直接进入对应学习内容页，并提供「考点速记」快捷入口；同时汇总专项冲刺、参考资料、知识点对比与学习计划
- **文档阅读**：Markdown 渲染、Mermaid 图表渲染、表格横向滚动、`【口诀】【考点】【易错】【辨析】【公式】` 标注着色；左侧目录与右侧「速记点 / 用户笔记」面板随页面滚动常驻并支持页签切换，目录自动跟随当前小节，支持 `#sec-{sectionId}` 锚点直达；移动端通过顶部「目录 / 速记点 / 用户笔记」按钮以左右抽屉形式查看两侧内容
- **用户笔记**：选中正文文字后右击呼出笔记编辑框（移动端选中文字后点击选区旁「记笔记」浮动按钮，保留系统原生复制粘贴菜单），选择分类（考点-黄 / 必备-橙 / 易错-红 / 疑问-蓝 / 待复习-紫 / 其他-灰，颜色随分类自动对应）并写笔记；笔记按登录账号保存，右侧笔记面板支持按分类筛选，正文颜色标记与笔记卡片支持编辑、改分类、删除和双向定位
- **学习时长统计与排行榜**：文档阅读页自动统计本次学习、今日学习与当前文档累计时长（页面不可见或长时间无操作时暂停，单次学习不足 1 分钟不上报），定时按账号上报后台；`/leaderboard` 学习排行榜按今日 / 本周 / 本月 / 总榜展示用户名、用户学习目标、学习时长、学习天数、已学文档数与笔记数，并在个人卡片展示排名、连续学习天数与笔记数；个人中心可设置最多 60 字的学习目标 / 鼓励语（点击按钮后才调用 AI 生成 4 句推荐，支持「换一批」与点击填入，不点击不消耗 token，大模型不可用时使用内置文案兜底）
- **返回顶部**：全局悬浮按钮，页面滚动超过 360px 后出现
- **知识库搜索**：混合 / 关键词 / 语义三种模式，支持章节过滤，结果按小节聚合、关键词高亮
- **AI 问答**：SSE 流式输出、引用来源卡片点击跳回原文对应小节、章节范围限定、历史会话管理与删除；空态默认推荐问题由后端按小时 AI 生成并缓存，仅在有用户访问时触发生成，不访问不变化
- **速记卡片**：按口诀 / 考点 / 易错 / 辨析 / 公式筛选，支持章节过滤与分页加载
- **账号体系**：注册 / 登录，JWT 持久化，接口 401 自动跳转登录页

## 技术栈

| 类别 | 选型 |
| :--- | :--- |
| 框架 | Vue 3 + TypeScript + Vite |
| 状态与路由 | Pinia、Vue Router |
| UI 组件 | Element Plus + @element-plus/icons-vue |
| 请求 | axios（统一 `/api` 前缀与鉴权拦截） |
| 内容渲染 | markdown-it、highlight.js、Mermaid |
| 站点图标 | `public/favicon.ico`、`public/apple-touch-icon.png` |

## 快速开始

环境要求：Node.js 20.19+（或 22.12+）、npm；需先启动 `../backend` 服务（默认 `http://127.0.0.1:8000`）并完成知识库入库。

```bash
cd frontend
npm install
npm run dev       # 启动开发服务器 http://127.0.0.1:5173
npm run build     # 类型检查（vue-tsc）并构建到 dist/
npm run preview   # 本地预览构建产物
```

开发服务器已在 `vite.config.ts` 中配置代理：`/api` → `http://127.0.0.1:8000`，无需额外处理跨域。

## 目录结构

```
frontend/
├── public/
│   ├── favicon.ico             # 站点图标（多尺寸 ico）
│   └── apple-touch-icon.png    # iOS 主屏幕图标
├── docs/screenshots/           # README 页面截图
├── src/
│   ├── api/                    # http.ts（axios 实例）、index.ts（接口封装）
│   ├── components/             # MarkdownView.vue、BackToTop.vue
│   ├── layouts/                # MainLayout.vue（顶部导航与用户菜单）
│   ├── router/                 # 路由表与登录守卫
│   ├── stores/                 # auth.ts（token / user 持久化）
│   ├── styles/                 # main.css（全局样式、Markdown 排版、响应式）
│   ├── utils/                  # markdown.ts、mermaid.ts
│   ├── views/                  # 各页面视图
│   ├── App.vue / main.ts / types.ts
├── index.html
├── vite.config.ts
├── tsconfig.json
└── package.json
```

## 页面路由

| 路由 | 页面 | 说明 |
| :--- | :--- | :--- |
| `/login` | 登录 / 注册 | 登录成功后跳转 `redirect` 参数或首页 |
| `/` | 知识地图 | 24 章卡片与资料分组，顶部搜索入口 |
| `/chapters/:code` | 章节页 | 高频考点速记 + 学习内容文档列表，如 `/chapters/第8章` |
| `/documents/:id` | 文档阅读 | 三栏布局，支持 `#sec-{sectionId}` 锚点定位与上一篇/下一篇 |
| `/search` | 知识库搜索 | 查询参数：`q`、`mode=hybrid\|keyword\|semantic`、`chapter` |
| `/qa` | AI 问答 | 流式回答、引用卡片、历史会话；`?c={conversationId}` 定位会话 |
| `/highlights` | 速记卡片 | 按类型与章节筛选速记点 |
| `/leaderboard` | 学习排行榜 | 今日 / 本周 / 本月 / 总榜排行与个人学习数据 |

## 关键实现

- **Markdown 与 Mermaid**：`src/utils/markdown.ts` 基于 markdown-it 定制：`mermaid` 围栏交给 `src/utils/mermaid.ts` 渲染为 SVG；表格外层包裹滚动容器；外链新窗口打开；`【口诀】【考点】` 等标注着色；`renderHighlight()` 用于速记点的行内渲染（清理不配对的 `**`、失效图片引用与列表符号）；`stripMarkdown()` 用于搜索片段与引用摘要去噪
- **SSE 流式问答**：`QaView.vue` 使用 `fetch` + `ReadableStream` 解析 `event: citations / token / done / error`，逐字追加回答并在结束后刷新会话列表
- **认证**：token 保存在 localStorage，axios 请求拦截器统一附加 `Authorization: Bearer`，响应 401 时清理登录态并跳转 `/login`；路由守卫拦截未登录访问
- **阅读页交互**：左右侧栏使用 `position: sticky` 常驻视口，目录随当前小节自动高亮并滚动到可视区域；正文分节渲染，每个小节带 `id="sec-{sectionId}"` 供引用与目录跳转；用户笔记以小节渲染后纯文本偏移 + 原文 `quote` 双重定位，写入 `mark.user-note-mark` 着色并在右侧面板按文档顺序展示

## 构建与部署

`npm run build` 生成 `dist/` 静态文件，可交由 Nginx 等托管，并将 `/api` 反向代理到后端 `127.0.0.1:8000`。

## 相关文档

- 后端服务说明：[../backend/README.md](../backend/README.md)
- 知识内容源：仓库根目录 `.trae/skills/ruankao-gaoxiang/`
