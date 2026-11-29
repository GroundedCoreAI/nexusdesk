# Phase 1 · Admin Console Blue Style Migration — Technical Design

> 状态：**实现待重做**（2026-11-28）
> 创建：2026-11-28
> 依据：`01-business-goals.md`、`02-requirements.md`、`../../README.md`（唯一目标与路线口径）、`docs/design/ui-spec.md` v2.2 §5.5

## 改动总览

| 层 | 文件 | 改动 |
|---|---|---|
| 全局 Token | `styles/tokens.css`、`styles/theme.ts`、`styles/design-system.css`、`styles/global.css @layer legacy` | 统一为单一蓝色 `--sk-*` 体系；清理历史字面色值与局部颜色别名 |
| Console Shell | `app/App.tsx`、`styles/workspace-shell.css`、`styles/console-sidebar.css` | 统一管理端 Header / 侧边栏 / 页面容器 / 密度；桌面侧边栏不隐藏 |
| 业务页面样式 | `features/*/*.css` | 逐页清理历史色值与局部颜色别名，直接消费 `--sk-*`；不改业务 TSX、API、路由、权限 |
| 样式入口 | `main.tsx` | 删除 `styles/legacy-blue-console.css` 的引入 |
| 过渡层 | `styles/legacy-blue-console.css` | 随 T-8 删除；不属于目标架构 |

## 数据模型

无数据库迁移、无数据模型变更。

## 核心流程

### 1. 单一视觉体系

```text
tokens.css / theme.ts / design-system.css / global.css
  └─ 全站唯一 --sk-* 蓝色体系（主色 / 表面 / 状态 / 圆角 / 阴影 / 字阶）
       ├─ 基准页面：登录页 / 企业工作台 / 平台总览 / Skill 能力库（同体系，作为对照）
       └─ 管理端页面：直接消费同一套 --sk-*，逐页删除历史色值
            ├─ Shell / header / sider / content
            ├─ panel / card / metric / table / form
            ├─ 按钮 / 输入框 / 标签 / 状态色 / 八种交互状态
            └─ 视口密度媒体查询
```

禁止：排除选择器、第二套色值基线、以覆盖代替清理。

### 2. 桌面密度

视口分级按 `../../README.md` §5 的七组固定尺寸；低高度压缩 Header、
卡片内边距、表格行高，宽屏设合理最大宽度但不放大元素；侧边栏始终保留；
内容区域允许纵向滚动，页面级不得横向溢出。

所有规则基于 CSS 视口（`innerWidth` / `innerHeight` 与 CSS 媒体查询），
不读取或换算 `devicePixelRatio`。

> 断点取值与规范 §5.2 五档的对齐方式、最大宽度 1440 vs 1680 属于未决项 2、3，
> 实施前确认；确认前不得新增 `1180 / 1365 / 1600 / 991.98` 等断点值。

## 配置

无新增配置项。

## 测试方案

| 层 | 用例 |
|---|---|
| 静态 | typecheck、i18n key 校验、生产构建；CSS 源码扫描确认仅使用 `--sk-*` |
| 视觉 | 七组固定 CSS 视口、真实 Chrome、逐页截图；侧边栏、横向溢出、卡片/表格密度、八种状态 |
| 回归 | 基准页面与管理端页面同体系且无回归；业务 API / 路由 / 权限无变化 |

## 上线与回滚

- 无数据库迁移。
- 回滚可移除 `main.tsx` 中过渡层入口与 `App.tsx` 的 sidebar 状态调整；
  全局 Token 改动按文件粒度单独回滚。
- 逐页清理按页面粒度提交，便于单页回滚；不修改业务逻辑。
