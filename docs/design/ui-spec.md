# NexusDesk UI 设计规范

> **v2.2 · 通用版** · 生效范围：`frontend/src` 下全部页面与组件
> 单一令牌来源：`frontend/src/styles/tokens.css`
> 基准实现：登录页、`/enterprise`、`/overview`、`/skills`
> **全站只保留一套蓝色 `--sk-*` 视觉体系**；代码迁移逐页进行，须以真实 Chrome 检查为证。

---

## 0. 适用范围与分层

### 0.1 这份规范是什么

本规范是**通用设计系统**：不规定「某页该多高」，只规定三件事——

1. **视觉语言**：全站同一套令牌（L1）
2. **组件契约**：结构、五态、可变量 / 不变量、尺寸推导，与页面无关（L2）
3. **页面声明**：每页登记自己选用的皮肤选项与密度档（L3）

页面上的值由「选项 + 档位 + 推导」得出，不由抄某个页面得出。

### 0.2 分层模型

| 层 | 内容 | 强制范围 | 变更方式 |
|---|---|---|---|
| **L0 准入流程** | 逐组件还原表 + 验收（第 6、8 章） | 每次样式改动 | 流程固定 |
| **L1 视觉语言** | 色彩、字阶、间距刻度、圆角、阴影、动效 | 全站，无例外 | 改令牌值 → 主版本 +1，同步全部消费方 |
| **L2 组件契约** | 结构、五态、可变量 / 不变量、尺寸推导、皮肤选项 | 全站 | 新增选项 → 次版本 +0.1 |
| **L3 页面骨架** | 区块顺序、栅格、皮肤选项取值、密度档、各视口档列数 | 每页一份登记 | 登记表增行，不改 L1 / L2 |

**优先级**：L1 > L2 > 皮肤选项声明 > 个人习惯。规范未覆盖的场景，先用 L1 令牌组合 + L2 契约推导；仍不足 → 走 9.1 例外登记，**禁止私加值**。

### 0.3 判定顺序（新页面 / 改版必须走）

```
查 L1 令牌 → 查 L2 组件契约 → 查 2.2 皮肤选项 → 查附录 A 页面登记
→ 产出 6.2 逐组件还原表 → 按表写代码 → 跑第 8 章验收
```

---

## 1. L1 视觉语言（全站强制）

### 1.1 令牌单一来源

所有组件只引用 `styles/tokens.css` 的 `--sk-*`，组件 CSS 内不得重新定义同名变量。按类别：

| 类别 | 令牌 | 说明 |
|---|---|---|
| 品牌蓝 / 文字 / 描边 / 表面 / 状态 / 强调色 | `--sk-blue*`、`--sk-ink*`、`--sk-muted`、`--sk-faint`、`--sk-line*`、`--sk-card*`、`--sk-chip`、`--sk-input`、`--sk-success*`、`--sk-warning*`、`--sk-neutral*`、`--sk-danger`、`--sk-trend`、`--sk-accent-*` | 语义固定，值见 tokens.css |
| 渐变 | `--sk-page-gradient`、`--sk-header-gradient`、`--sk-hero-gradient`、`--sk-card-soft-gradient`、`--sk-side-gradient`、`--sk-guide-gradient` | 1.3 登记表 |
| 字阶 | `--sk-fs-display`、`--sk-fs-value`、`--sk-fs-h2`、`--sk-fs-title`、`--sk-fs-lead`、`--sk-fs-body`、`--sk-fs-label`、`--sk-fs-sm`、`--sk-fs-xs` | 8 档 + 1 扩展档，见 1.4 |
| 圆角 | `--sk-r-xs` … `--sk-r-pill` | 8 档，见 1.6 |
| 阴影 | `--sk-shadow-sm`、`--sk-shadow-card`、`--sk-shadow-hover` | 3 档 |
| 动效 | `--sk-duration: 160ms`、`--sk-ease: ease` | |
| 间距基准 | `--sk-space-unit: 4px` | **v2.0 新增**，见 1.5 |
| 反色前景 | `--sk-on-accent: #ffffff` | **v2.0 新增**，用于实底图标 / 主色填充上的文字 |

> 新增令牌必须同步写进本表，并按 9.3 升次版本。

### 1.2 色彩规则

1. **组件 CSS 内禁止字面色值**（`#RRGGBB`、`rgb()`、`rgba()`）。唯一例外：`mask-image` / `-webkit-mask-image` 渐隐遮罩里的 `#000` 与 `transparent`，以及 1.3 已登记的装饰渐变，且必须在附录 B 登记。
2. 不新增颜色。确有需要 → 9.1 例外。
3. 主色只表达「可交互」与「当前状态」；信息性图标用 `--sk-accent-*`。
4. 实底强调色上的文字 / 图标一律用 `--sk-on-accent`，不得写 `#fff`。
5. 文字对比度 ≥ 4.5:1；`--sk-muted` 只用于 ≤ 14px 的次要文案，不用于正文段落。
6. 同一语义存在多个近似值时只用左列令牌；收敛允许 1–2 级色差，视觉不可接受 → 走例外，**不允许私加色值**。

### 1.3 渐变登记表

| 名称 | 载体 | 用途 |
|---|---|---|
| 页面底 | `--sk-page-gradient` | `.console-content` |
| 页头 | `--sk-header-gradient` | `.console-header` |
| Hero（默认） | `--sk-hero-gradient` | `heroStyle: gradient` |
| Hero（浅色） | `--sk-guide-gradient` + 白色 radial | `heroStyle: light`，登记于附录 B |
| 指标卡 / 侧栏卡 / 使用指南卡 | `--sk-card-soft-gradient`、`--sk-side-gradient`、`--sk-guide-gradient` | 大面积容器 |
| 插画渐隐遮罩 | `mask-image: radial-gradient(... #000 ... transparent)` | 横幅插画左缘，**仅限 mask**，登记于附录 B |
| 名次徽章 | 金 / 银蓝 / 紫 | 前三名 |

**规则**：渐变只用于大面积容器与登记过的遮罩，不用于按钮、标签等小控件；新增渐变先入本表。

### 1.4 字阶

| 令牌 | 字号 / 行高 | 字重 | 用途 |
|---|---|---|---|
| `--sk-fs-display` | 32 / 1.25 | 700 | 横幅主标题（spacious / comfortable） |
| `--sk-fs-display-sm` | 22 / 1.3 | 700 | **扩展档**：compact 档横幅标题（v2.0 正式并入） |
| `--sk-fs-value` | 28 / 1.3 | 600 | 指标数值 |
| `--sk-fs-h2` | 20 / 1.4 | 600 | 区块标题 |
| `--sk-fs-title` | 16 / 23px | 600 | 卡片名称、面板标题 |
| `--sk-fs-lead` | 16 / 1.7 | 400 | 横幅副标 |
| `--sk-fs-body` | 14 / 20px | 400 | 正文、按钮、输入 |
| `--sk-fs-label` | 13 / 1.6 | 400 / 500 | 辅助文案、列表行 |
| `--sk-fs-sm` | 12 / 18px | 500 | 描述、胶囊、计数 |
| `--sk-fs-xs` | 11 / 1 | 500 | 标签、轴标、kbd |

- 字重只允许 **400 / 500 / 600 / 700**。
- 组件内**禁止裸 px 字号**（`font-size: 17px` 这类），一律走令牌。
- 需要新字号 → 登记为 `--sk-fs-*` 扩展档并升次版本，禁止写字面值。
- 密度档允许标题降一档（3.2），但必须来自上表，不得自造中间值。

### 1.5 间距刻度

基准 `--sk-space-unit: 4px`。所有 `padding` / `margin` / `gap` 取值必须属于：

```
4 6 8 10 12 14 16 18 20 22 24 28 32 40
```

- 页面级留白取 4 的倍数（8 / 12 / 16 / 20 / 24 / 28 / 32 / 40）；组件内微调允许半档（6 / 10 / 14 / 18 / 22）。
- **禁止 5 / 7 / 9 / 11 / 13 / 17 / 25** 等非刻度值。
- 「色彩必须令牌化」与「间距可写刻度字面值」是不同约束：间距只要落在集合内即合规，不强制 `calc()`，避免为形式感增加代码复杂度。
- 颜色必须令牌化，间距只需合刻度 —— 这是 L1 唯一的双轨规则。

### 1.6 形状、阴影、动效

| 项 | 规则 |
|---|---|
| 圆角 | 只用 `--sk-r-*`：容器 14 / 16，控件 8 / 12，胶囊 999，圆形 50%。禁止 3px / 11px 这类中间值 |
| 描边 | 统一 `1px solid`，三档 `--sk-line` / `--sk-line-soft` / `--sk-line-strong`；禁止 0.5px 与 2px |
| 阴影 | 3 档，表达层级不用于装饰；hover 只从 `card` 升 `hover` 一级；禁止叠加 |
| 动效 | 160ms / ease，只动 `transform / opacity / border-color / background / box-shadow`；位移 ≤ 2px；禁止布局属性参与过渡、> 240ms、入场动画 |
| 降级 | `@media (prefers-reduced-motion: reduce)` 中关闭全部过渡与位移，强制项 |

### 1.7 L1 禁止项汇总（可机检）

| 禁止 | 允许出口 |
|---|---|
| 字面色值 | 1.3 登记的遮罩渐变 + 附录 B 登记 |
| 裸 px 字号 | 1.4 扩展档令牌 |
| 非刻度间距 | 1.5 集合 |
| 非令牌圆角 / 描边 / 阴影 | 1.6 令牌 |
| `!important` | 提升选择器权重或 `ConfigProvider`（覆盖 antd 内联样式） |
| 组件内重定义同名 `--sk-*` | 在 tokens.css 定义并登记 |

---

## 2. L2 组件契约（全站强制，与页面无关）

### 2.1 通用写法

**尺寸 = 内容 + 留白**。容器高度由内容决定，禁止写死高度（曾因 190px + `overflow:hidden` 裁掉列表末行）。

| 分类 | 内容 | 是否可随页面变化 |
|---|---|---|
| **不变量** | 结构顺序、五态、圆角档、焦点环、截断规则、列表末行无分隔线 | 否，全站一致 |
| **可变量** | padding、gap、图标容器尺寸、控件高、字号降档、区块栅格 | 是，由第 3 章密度档与附录 A 声明 |

每个可交互组件必须定义五态（2.9），缺一不可。列表 / 网格末行不得被裁切。

### 2.2 皮肤选项表（通用化核心）

差异不再是「违规」，而是**在附录 A 声明的合法选项**。整页声明一次，全页一致；区内混档需在附录 B 登记。

| 维度 | 可选值 | 默认 | 构造规则 |
|---|---|---|---|
| `cardSurface` | `border`：`1px solid var(--sk-line)` + `--sk-card`<br>`shadow`：`--sk-shadow-card` 白底、无描边 | `border` | 二选一，不得混用叠加 |
| `iconStyle` | `outline`：accent `-bg` 淡底 + 同色前景<br>`solid`：语义实底 + `--sk-on-accent` 前景 | `outline` | 图标容器尺寸由密度档定 |
| `heroStyle` | `gradient`：`--sk-hero-gradient` + 装饰圆环<br>`light`：`--sk-guide-gradient` + 白色 radial | `gradient` | 插画右侧 + 渐隐遮罩，见 2.4 |
| `density` | `compact` / `comfortable` / `spacious` | `comfortable` | 第 3 章 |
| `chartLegend` | `inline`（图表区右上） / `below`（图表下方） | `below` | 由容器宽度推导 |

### 2.3 容器卡

- 结构：面板头（标题 + 可选文字链接） → 内容区；内容区可为网格 / 列表 / 图表。
- 表面按 `cardSurface` 声明；圆角 `--sk-r-xl`（14）或 `--sk-r-2xl`（16）。
- 内距由密度档；内容溢出自撑高度，禁止 `height` 写死。
- 五态中 `hover` 仅升描边或阴影一级，不引起布局抖动。

### 2.4 横幅 Hero

- 结构顺序固定：eyebrow → 标题 → 副标 → 可选 CTA；插画绝对定位右侧。
- 底色按 `heroStyle` 声明；插画宽由 L3 登记，左缘用 1.3 登记的渐隐遮罩。
- **高度由内容 + 上下 padding 推导，不写死 174px**；标题字号由密度档取 `--sk-fs-display` 或 `--sk-fs-display-sm`。
- 标题与副标单行不截断（窄屏除外）。

### 2.5 指标卡

- 结构：图标容器 + 文字块（标签 → 数值 → 涨跌 / 元信息），右可挂迷你趋势线。
- 图标按 `iconStyle`；容器尺寸由密度档。
- 数值用 `--sk-fs-value`，compact 档可降 `--sk-fs-h2`；标签 `--sk-fs-sm` / 600；涨跌 `--sk-trend`。
- 卡片高度由内容 + padding 推导，不写死 128px。同排卡片 `align-items: stretch` 对齐。

### 2.6 列表 / 待办行

- 列结构由附录 A 声明（状态点 / 图标 + 内容 + 标签 + 时间等组合均可）。
- 行分隔 `1px solid var(--sk-line)`，末行无分隔线；标题单行 `nowrap + ellipsis`；时间 `--sk-fs-xs` + `--sk-faint` 不换行。
- 行内距由密度档；整列高度自撑，禁止 `overflow: hidden` 裁末行。

### 2.7 图表（内联 SVG）

- 不引入图表库；网格线 `--sk-line`，双系列 `--sk-blue` / `--sk-accent-teal`，线宽 2、圆角端点。
- 轴标签与图例 `--sk-fs-xs` + `--sk-faint`；图例色点 6px 圆，位置按 `chartLegend`。
- **`viewBox` 宽由容器实测推导，高度必须给固定像素值或由父容器明确 resolve；禁止在 grid / flex 链里用 `svg { height: 100% }`** —— 该写法解析失败时会回退到 viewBox 固有比例，静默撑高整行（企业工作台实测把中部行从 224 撑到 266）。
- 悬浮游标 / tooltip 用绝对定位，不参与布局高度。

### 2.8 环形进度

`conic-gradient(var(--sk-trend) var(--pct), var(--sk-chip) 0)` + `::before` 盖 `--sk-card` 底做内圈。直径由密度档；中心数值 `--sk-fs-label` / 600，环下标签 `--sk-fs-xs` + `--sk-muted`。

### 2.9 交互控件与五态矩阵

| 状态 | 表现 |
|---|---|
| default | 见各组件契约 |
| hover | 描边升 `--sk-line-strong` 或阴影升一级，位移 ≤ 2px |
| active / selected | 主色填充 + `--sk-on-accent` 文字，或 `--sk-blue-soft` 底 + `--sk-blue` 文字 |
| `focus-visible` | `outline: 2px solid var(--sk-blue); outline-offset: 1px` |
| disabled | `opacity: .45`，`cursor: not-allowed`，不响应 hover |

- **焦点环覆盖 `button` / `a` / `input` / `select` / `textarea`**，不含例外。
- 若设计稿要求「彩色禁用态」（如快捷入口保持全彩），走 9.1 例外登记，**不得直接改全局 disabled 值**，也不得用更高特异性规则偷偷覆盖。
- 按钮文案 ≤ 6 个汉字；带图标时图标在前、间距 8。

### 2.10 导航胶囊 / 标签 / 芯片

- 状态词表固定：已发布 / 草稿 / 已归档，不新增；其他状态用标签表达。
- 胶囊高由密度档，激活态主色填充 + `--sk-on-accent`；计数必须是独立芯片，不写成尾随文本。
- 标签 `--sk-fs-xs`，底 `--sk-blue-tint`，字 `--sk-blue-ink`，最多 3 个；例外标记用 warning 配色。

---

## 3. 密度档（v2.0 新增维度）

### 3.1 档位定义

| 档 | 容器 padding | 区块 gap | 图标容器 | 控件高 | 字号 | 典型场景 |
|---|---|---|---|---|---|---|
| `compact` | 12 / 14 / 16 | 8 / 10 / 12 | 30 / 32 / 34 | 30 / 34 | 标题可降一档 | 一屏工作台、驾驶舱 |
| `comfortable` | 16 / 18 / 20 | 12 / 14 / 16 | 40 / 44 / 52 | 36 / 40 | 8 档原值 | 默认，目录 / 列表页 |
| `spacious` | 24 / 28 / 32 | 20 / 24 | 52 / 56 / 64 | 40 / 44 | 8 档原值 | 落地页、空状态 |

档内所有值必须落在 1.5 刻度集合；整页一档，声明在附录 A。

### 3.2 选用规则

1. 目标是「一屏放下」→ `compact`；内容型目录页 → `comfortable`。
2. 标题降档只能从 1.4 表取（如 `--sk-fs-display` → `--sk-fs-display-sm`），禁止自造 19px / 25px。
3. **视口变化需要更紧凑时切换密度档，不得为此新增断点值**。`1400` / `1401` 这类成对规避值在 v2.0 下无必要：在 1280 视口档声明 `compact` 即可。
4. 同一页面混档需在附录 B 登记原因。

---

## 4. L3 页面骨架（登记制）

### 4.1 规则

- 每页在**附录 A** 占一行，声明：区块顺序、栅格、皮肤选项取值、密度档、各视口档列数。
- 新增页面 = 登记表增一行，**不改 L1 / L2、不追加章节**。
- 侧列宽度、卡片最小高、区块高度均为**页面级声明值**，不是全站常量。
- 骨架登记后，区块顺序不可随意调换；侧列卡高度自适应，禁止写死。

### 4.2 栅格声明格式

```
主区: minmax(0,1fr) [侧列宽]  |  中部: minmax(0,a) minmax(0,b) ...  |  指标: repeat(n, minmax(0,1fr))
```

列数在每个视口档各自声明（第 5 章只定义视口，不定义列数）。

### 4.3 共享 shell

页头 / 侧栏等跨页共享样式放在 `styles/` 下全局引入，**不得放进懒加载页面的 CSS**（曾导致 `/enterprise` 页头无样式）。页面前缀按 7.1 登记。

---

## 5. 响应式与真实视口

### 5.1 视口档位表（只定义视口，不定义列数）

| 档 | 范围（CSS px） | 说明 |
|---|---|---|
| XL | ≥ 1551 | 宽屏 |
| L | 1281–1550 | 常见桌面 |
| M | 1101–1280 | **设计基准档** |
| S | 761–1100 | 侧列下移 |
| XS | 521–760 / ≤ 520 | 窄屏 / 手机 |

### 5.2 断点规则

1. 断点值只用 `1551 / 1280 / 1100 / 760 / 520`，**禁止新增 `991.98` / `1400` / `1401` 这类规避值**。
2. 列数、侧列位置、侧列宽由附录 A 在该档声明；规范不再统一规定。
3. 密度优先于新断点：紧凑诉求走第 3 章。
4. 任一档不得出现内容溢出；**列数变化优先于侧列宽度变化**。

### 5.3 设计基准与验证方式

- 基准视口：Windows 物理 1920×1200 @ 150% → **CSS 1280×800，DPR 1.5**（M 档）。
- 验证必须用**真实 Google Chrome**（Playwright `channel: 'chrome'`，`viewport: null` 或显式 1280×800，`--start-maximized`），不得只用无头默认视口推断。
- 四档 `1551 / 1280 / 1100 / 760` 逐档检查无横向溢出、无重叠、无文字截断。

### 5.4 Desktop management-console contract

The management-console routes use the **same** blue workbench language as the
approved reference pages (login, `/overview`, `/enterprise`, `/skills`), but keep
their existing information architecture. The reference pages are the visual
**baseline**, not an exception to the migration — they consume the same `--sk-*`
tokens as every other console page. This is a desktop-first contract; mobile is a
graceful fallback, not a competing layout target.

| Area | Contract |
|---|---|
| Console shell | `min-height: 100vh`; page background `--sk-page-gradient`; content width is `min(100%, 1440px)` with `16/24/32px` horizontal padding by density. |
| Header | 64px compact / 72px comfortable; title, description, actions align on one baseline; low-height view hides only secondary description text. |
| Sidebar | Never hidden on desktop. Expanded width 184px; collapsed icon rail 72px; sticky full-height rail with visible selected state. |
| Page surface | Default `cardSurface: border`, `density: comfortable`; use `compact` for workspaces with dense tables or split panes. |
| Panel/card | 1px `--sk-line`, `--sk-card`, `--sk-r-lg`, `--sk-shadow-card`; hover raises border/shadow only and never changes layout. |
| Table/list | Header uses `--sk-card-soft`; rows have `--sk-line-soft`; row action controls remain visible at 1280 CSS px; horizontal overflow belongs to a local scroll wrapper. |
| Form/control | Control heights 36px comfortable / 32px compact; focus ring follows 2.9; primary actions use `--sk-blue`, secondary actions use `--sk-card` + `--sk-line`. |
| Drawer/modal | Drawer body scrolls independently; modal/drawer width is capped at 720px unless the page declaration says otherwise; actions remain reachable at 344px CSS height. |
| Empty/error/loading | Preserve the same shell and page heading; use a bounded panel, not a full-screen takeover. Error text is readable and retry action remains above the fold. |
| Status | Use `--sk-success-*`, `--sk-warning-*`, `--sk-danger-*`, or `--sk-neutral-*`; blue is reserved for active/in-progress states. |
| Low-height strategy | At `max-height: 560px`, switch to compact density, reduce shell chrome, and let the content area scroll. Do not scale the whole page with transforms. |
| Wide-screen strategy | At `min-width: 1551px`, cap readable content at 1440px; do not enlarge cards or typography just because more pixels are available. |

The management-console CSS must use the documented viewport breakpoints
`1551 / 1280 / 1100 / 760 / 520`. Device pixel ratio is not an input to layout
decisions. The browser's CSS viewport (`innerWidth`, `innerHeight`) is the only
runtime sizing signal.

### 5.5 单一视觉体系（强制项 / v2.2 新增）

管理端全站**只保留一套**视觉体系：`tokens.css` 的 `--sk-*` 蓝色工作台令牌。

| 条款 | 规则 |
|---|---|
| 5.5.1 唯一主色 | 主色、导航选中态、页签、按钮、链接、状态色一律取 `--sk-*`；禁止在组件或全局另设主色 / 状态色别名 |
| 5.5.2 单一体系 | 基准页面与所有管理端页面消费同一套令牌；禁止用排除选择器或作用域覆盖维持第二套体系；基准页面是基准，不是例外 |
| 5.5.3 直接消费 | 各页样式直接消费 `--sk-*`；禁止以更高优先级覆盖代替删除历史色值；`styles/legacy-blue-console.css` 及其 `main.tsx` 入口随逐页清理完成删除（T-8） |
| 5.5.4 状态齐全 | 每页 five states + loading / empty / error 均须实现：default / hover / focus / selected / disabled / loading / empty / error；焦点环覆盖 button / a / input / select / textarea |
| 5.5.5 验收 | 8.1 机检 + 七组桌面 CSS 视口真实 Chrome 逐页检查；未执行的检查不得写成通过 |

> 5.5 优先于 5.4 与附录 A 的任何页面声明。
> 路线口径与实施顺序见 `docs/requirement/console-blue-style-migration/README.md`。

---

## 6. 逐组件还原流程（准入条件）

### 6.1 硬性要求

**动代码之前必须产出 6.2 的四列表**。没有表就写样式 = 跳过准入，Review 可直接打回。这张表同时是规范缺陷的探针：某章大量落在「修订规范 / 例外登记」即说明该章该重写。

### 6.2 四列差异表

| 组件 | 规范定义（章:值 / 选项） | 稿子实测值 | 处置 |
|---|---|---|---|

填写示例（企业工作台 Hero，真实数据）：

| 组件 | 规范定义 | 稿子实测 | 处置 |
|---|---|---|---|
| Hero 高度 | 2.4 内容 + padding 推导，不写死 | 118px | 沿用（compact 档推导结果） |
| Hero 底色 | 2.2 `heroStyle: gradient \| light` | 浅蓝 + 白色 radial | **声明** `light`（附录 A） |
| 卡片表面 | 2.2 `cardSurface: border \| shadow` | 无描边 + 软阴影 | **声明** `shadow` |
| 指标图标 | 2.2 `iconStyle: outline \| solid` | 实底 + 白图标 | **声明** `solid` + `--sk-on-accent` |
| 横幅标题 | 1.4 `--sk-fs-display` 32 | 22 | 降档 `--sk-fs-display-sm`（已登记） |
| 中部行密度 | 3.1 compact | 一屏放下 | **声明** `compact` |
| 断点 | 5.2 五档 | 原实现 1400/1401 | **删除**，改用密度档 |
| 白字 | 1.2.4 `--sk-on-accent` | 原实现 `#fff` ×3 | **迁移**（9.2） |

### 6.3 处置四选一

| 处置 | 适用 | 后续动作 |
|---|---|---|
| 沿用 | 规范值或推导结果即符合稿子 | 直接落地 |
| 声明选项 | 差异属于 2.2 / 3.1 已有选项 | 填入附录 A，不写代码外逻辑 |
| 新增令牌 / 扩展档 | 新字号、新语义色 | 写进 1.1 / 1.4 表 + 升次版本 |
| 修订规范 / 例外登记 | 现有契约确实不适用 | 走 9.1，登记后才可落地 |

### 6.4 执行顺序

先表 → 评审确认 → 按表写代码 → 跑第 8 章验收 → 表随改动一并提交。**禁止先写代码再补表**。

---

## 7. 命名与文件组织

### 7.1 前缀

| 前缀 | 含义 | 登记 |
|---|---|---|
| `sk-` | 全站可复用组件 | 无需登记 |
| `is-` | 状态修饰（`is-active` / `is-list`） | 紧随组件类 |
| 页面前缀 | 页面级区块（`skills-` / `ov-` / `ep-`） | 在附录 A 随页面登记 |

### 7.2 禁止项

- 三层以上选择器嵌套。
- **以元素标签直接限定组件**（`.panel h2` / `.trend > small`）；页面根内的语义标签若必须使用，改用类或在附录 B 登记。
- `!important`；覆盖 antd 内联样式用提升权重或 `ConfigProvider`。
- 组件内重定义同名 `--sk-*` 变量（登录页曾因此出现「同一尺寸两个来源」）。

### 7.3 文件与引入顺序

```
tokens.css → shell / 全局（workspace-shell、console-sidebar、design-system）→ 页面 / 组件 CSS
```

共享 shell 样式全局引入，不随懒加载页面加载（4.3）。

---

## 8. 验收清单

### 8.1 机检规则（未跑完不得合入）

| 规则 | 检查命令 | 允许命中 |
|---|---|---|
| 无字面色值 | `grep -nE '#[0-9a-fA-F]{3,8}\|rgba?\(' <组件.css>` | 仅 1.3 登记遮罩 + 附录 B 条目 |
| 无裸 px 字号 | `grep -nE 'font-size:[[:space:]]*[0-9]+px' <组件.css>` | 0 |
| 间距合规 | `grep -nE '(padding\|margin\|gap):[^;]*px'` 数值 ∈ 1.5 集合 | 集合内 |
| 无 `!important` | `grep -n '!important' <组件.css>` | 0 |
| 断点合规 | `grep -n '@media' <组件.css>` | 仅 5 档 + `prefers-reduced-motion` |
| 令牌已登记 | `tokens.css` 每个 `--sk-*` 在 1.1 有条目 | 全命中 |
| 焦点环覆盖 | 交互元素选择器含 `button / a / input / select / textarea` | 全覆盖 |
| **单一视觉体系（5.5）** | 源码扫描：全站样式仅引用 `--sk-*`；组件 CSS 无自有主色 / 状态色别名、无 `:not(...)` 排除选择器、`legacy-blue-console.css` 入口不存在 | **0** |
| **状态齐全（5.5.4）** | 每页核对 default / hover / focus / selected / disabled / loading / empty / error | 8/8 |

### 8.2 人工项

- [ ] 6.2 四列还原表已产出并随改动提交
- [ ] 附录 A 已登记本页皮肤选项与密度档
- [ ] 卡片 / 列表末行未被裁切，同行页脚对齐
- [ ] 四语言 i18n 键齐全（插值写进 key）
- [ ] `typecheck` / `npm run build` 通过

### 8.3 真实浏览器验证

按 5.3 用真实 Chrome 在 `1551 / 1280 / 1100 / 760` 四档截图，逐档确认无横向溢出、无重叠、无 JS 错误。

---

## 9. 例外、存量与版本

### 9.1 例外登记

格式（附录 B 逐条填写）：

```
文件:行号 | 违反条款 | 新值 | 原因 | owner | 目标态 / 失效期限
```

登记后由规范维护者裁定：并入令牌 / 批准一次性例外 / 驳回。**未登记的偏离视为缺陷，Review 可直接打回。**

### 9.2 存量偏离与迁移清单

| 文件 | 当前偏离 | 目标态 | 轮次 |
|---|---|---|---|
| `features/enterprise/enterprise.css` | `#fff` ×3、`#000` ×2（遮罩）、`rgba(255,255,255,.95/.85)`；裸字号 10 处；非刻度间距；`1400/1401` 断点；`.ep-shortcut:disabled{opacity:1}`；元素选择器 | 白字 → `--sk-on-accent`；遮罩登记附录 B；字号 → 1.4 扩展档；间距 → 1.5 集合；删断点改密度档；禁用态 → 9.1 例外；标签选择器 → 类 | 下一轮 |
| `features/overview/overview.css` | `rgba(255,255,255,.9/.74)`、`#000` ×2、`15px / 10px / 25px` 裸字号 | 同上；25px → `--sk-fs-display-sm` 或 h2 | 下一轮 |
| `styles/workspace-shell.css` | `.ov-global-search .anticon { font-size: 16px }` | → `--sk-fs-title` | 下一轮 |
| `styles/console-sidebar.css` | 深色主题字面色值、`!important` ×11、10px 字号 | 深色主题按 9.1 登记为独立皮肤；`!important` → 权重 / `ConfigProvider`；字号 → 8 档 | 后续 |
| `tokens.css` | `--sk-fs-display-sm` 已存在但未登记；缺 `--sk-space-unit` / `--sk-on-accent` | 补登记 + 新增 2 个令牌 | 下一轮 |

> **当前状态说明**：表中偏离通过「声明选项 / 登记」成为合法项，但代码尚未按表迁移；在迁移完成前，8.1 机检对历史文件按附录 B 存量条目豁免，新增改动一律严格机检。

### 9.3 版本规则

| 变更 | 版本号 |
|---|---|
| 新增令牌 / 新增皮肤选项 / 登记表增行 | 次版本 +0.1 |
| 修改既有令牌值 | 主版本 +1，同步全部消费方 |
| 适用范围 / 分层结构变更 | 主版本 +1 |

| 版本 | 日期 | 变更 |
|---|---|---|
| **v2.0** | 2026-11-28 | **通用化重构**：适用范围改为全站；引入 L0–L3 分层、皮肤选项表、密度档、页面登记制、逐组件还原流程、可机检验收；既有令牌值未改；适用范围变更影响全部消费方，故主版本 +1 |
| **v2.1** | 2026-11-28 | Added the desktop management-console shell, density, low-height, drawer, table, and wide-screen contracts; aligned responsive verification to CSS viewport breakpoints and real Chrome evidence. |
| **v2.2** | 2026-11-28 | **新增 §5.5 单一视觉体系硬约束**：全站唯一 `--sk-*` 蓝色体系；禁止第二套基线与排除选择器；禁止以覆盖代替清理；补齐八种状态要求。适用范围未变、既有令牌值未改，属新增强制条款，次版本 +0.1 |

---

## 附录 A · 页面骨架登记表

| 页面 | 区块顺序 | 栅格 | 皮肤选项 | 密度 | 各视口档列数（XL / L / M / S / XS） |
|---|---|---|---|---|---|
| `/skills` | 页头 80 → Hero 174 → 分类栏 38 → 主体（主列 + 侧列 378）→ 分页 | 主区 `1fr + 378px`；指标 4 等分；卡片网格 4 列 | 全默认（border / outline / gradient / legend below） | `comfortable` | 4 / 3 / 2 / 3(侧列下移) / 2→1 |
| `/overview` | 页头 → Hero → 场景入口行 → dashboard（主列 + 侧列 288） | 主区 `1fr + 288px` | 默认；助手浮窗走 `--sk-side-gradient` | `compact` | 侧列并入主区 / 1280 两列 / 1100 单列 |
| `/enterprise` | 页头 56 → Hero 118 → 指标 5 卡 → 中部三栏（1.9 / .92 / 1）→ 底部三栏（1.2 / 1 / 1.15）→ 快捷入口 3×2 | 中部三栏、底部三栏；侧栏 184 | **`cardSurface: shadow`、`iconStyle: solid`、`heroStyle: light`、`chartLegend: inline`** | `compact` | 三栏 / 三栏 / 三栏(紧凑) / 单列 / 单列 |
| `/models/*` | 页头 → 筛选 / 标签 → 主内容（卡片、表格或表单）→ 抽屉/弹窗 | `minmax(0,1fr)` with local scroll wrappers | `border / outline / light / comfortable` | `comfortable` | 1 / 1 / 1 / 1 / 1 |
| `/agents` | 页头 → 工具栏 → Agent card grid → 分页 | `repeat(3,minmax(0,1fr))` → 2 → 1; workspace keeps 184px local nav | `border / outline / light / compact` | `comfortable` | 4 / 3 / 2 / 1 / 1 |
| `/knowledge` | 页头 → folder sidebar + document workspace → ingestion drawer | `220px minmax(0,1fr)`; local overflow | `border / outline / light / comfortable` | `comfortable` | 1 / 1 / 1 / stacked / stacked |
| `/tools` | 页头 → collection sidebar → API list/detail workspace | `240px minmax(0,1fr)`; detail pane local scroll | `border / outline / light / comfortable` | `comfortable` | 1 / 1 / 1 / stacked / stacked |
| `/service-apps` | 页头 → catalog hero → filter → application cards/table → detail tabs | `repeat(3,minmax(0,1fr))` → 2 → 1 | `border / outline / light / comfortable` | `comfortable` | 3 / 3 / 2 / 1 / 1 |
| `/conversations` | 页头 → conversation list + chat + inspector | `260px minmax(0,1fr) 280px`; inspector below at S/XS | `border / outline / light / compact` | `compact` | 3 panes / 3 panes / 2 panes / stacked / stacked |
| `/handoff` | 页头 → queue + detail | `320px minmax(0,1fr)` | `border / outline / light / comfortable` | `comfortable` | 2 panes / 2 panes / 2 panes / stacked / stacked |
| `/memory` | 页头 → tabs → toolbar → table/drawer | `minmax(0,1fr)` | `border / outline / light / comfortable` | `comfortable` | 1 / 1 / 1 / 1 / 1 |
| `/evaluation` | 页头 → filters → summary → report sections | `repeat(4,minmax(0,1fr))` → 2 → 1 | `border / outline / light / comfortable` | `comfortable` | 4 / 4 / 2 / 1 / 1 |
| `/observability` | 页头 → filters → execution governance panels | `repeat(2,minmax(0,1fr))` | `border / outline / light / compact` | `compact` | 2 / 2 / 2 / 1 / 1 |
| `/access`, `/members`, `/roles`, `/security` | 页头 → form/table panels → drawer where applicable | `repeat(2,minmax(0,1fr))` → 1 | `border / outline / light / comfortable` | `comfortable` | 2 / 2 / 2 / 1 / 1 |
| `/approvals`, `/extensions`, `/open-platform`, `/channels` | 页头 → toolbar → table/cards → detail surface | page-local declarations; no global fixed width | `border / outline / light / comfortable` | `comfortable` | page-local / page-local / 1 / 1 / 1 |

> 表中高度（80 / 174 / 118 / 56）为**该页登记值**，不是全站常量；按 2.1 由内容 + 留白推导得出后登记。

## 附录 B · 例外与存量登记

| 文件:行号 | 条款 | 值 | 原因 | owner | 目标态 |
|---|---|---|---|---|---|
| `enterprise.css:30` | 1.3 / 1.2 | 白色 radial 叠加 | `heroStyle: light` 浅色横幅 | frontend | **并入 1.3 表，批准** |
| `enterprise.css:88–89` | 1.2.1 | `#000` in `mask-image` | 插画左缘渐隐 | frontend | **并入 1.3 遮罩例外，批准** |
| `enterprise.css:42/113/198` | 1.2.4 | `#fff` | 实底上的白字 / 白图标 | frontend | 迁移 `--sk-on-accent`，v2.1 前消除 |
| `enterprise.css:69` | 1.2.1 | `rgba(255,255,255,.85)` | CTA 半透底 | frontend | 迁移 `--sk-card` + opacity，v2.1 前消除 |
| `enterprise.css:112/163/336/360/398/468/479/488/489/501` | 1.4 | 10 处裸 px 字号 | 逐区压缩时顺手写 | frontend | 归并 1.4 档位，v2.1 前消除 |
| `enterprise.css:184/236/245/246/298/299/314/315/377/451` 等 | 1.5 | 5 / 7 / 9 / 11 / 13px | 同上 | frontend | 归并刻度集合，v2.1 前消除 |
| `enterprise.css:474/484` | 5.2 | `min-width:1401` / `max-width:1400` | 为 1280 档做紧凑化 | frontend | **删除**，改附录 A 密度声明 |
| `enterprise.css:327` | 2.9 | `disabled{opacity:1}` | 稿子要求快捷入口保持全彩 | frontend | **转为 9.1 一次性例外，批准**（不改全局值） |
| `enterprise.css:47/155/298/400/403` 等 | 7.2 | 元素标签限定组件 | 历史写法 | frontend | 改类选择器，v2.1 前消除 |
| `overview.css:53/55/76/77` | 1.2 / 1.3 | 白色 rgba / `#000` 遮罩 | 同 enterprise | frontend | 白底 → 令牌；遮罩并入 1.3，批准 |
| `overview.css:110/314/397/538` | 1.4 | `15px / 10px / 10px / 25px` | 同上 | frontend | 归并 1.4 档位 |
| `console-sidebar.css` 全文件 | 1.2 / 7.2 | 深色主题色值、`!important` ×11 | 深色侧栏不在 L1 浅色令牌覆盖范围 | frontend | 登记为独立皮肤，后续专项收敛 |
| `tokens.css:61` | 1.1 / 9.3 | `--sk-fs-display-sm: 22px` | 新增时未登记 | frontend | **v2.0 正式并入 1.4，批准** |
| `tokens.css`（待加） | 1.1 | `--sk-space-unit` / `--sk-on-accent` | 通用化所需 | frontend | v2.1 落地 |

---

**Review 快速判定**：改动是否满足「先出 6.2 表 → 值能追溯到 L1 令牌 / L2 契约 / 附录 A 声明 / 附录 B 登记」这四条之一。追溯不到的值 = 缺陷，直接打回。
