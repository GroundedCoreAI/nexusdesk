# Phase 1 · Admin Console Blue Style Migration — Implementation Breakdown

> 状态：**实现待重做**（2026-11-28）
> 依据：`../../README.md`（唯一目标与路线口径）、`docs/design/ui-spec.md` v2.2 §5.5、`03-technical-design.md`

## 实现路线

管理端全站只保留**一套蓝色视觉体系**。实现顺序：

直接改全局 Token（`tokens.css` / `theme.ts` / `design-system.css` /
`global.css @layer legacy`）→ 统一 Console Shell → 逐页清理 `features/*/*.css`
中的历史色值与局部颜色别名 → 删除 `styles/legacy-blue-console.css` 及 `main.tsx` 入口。
基准页面是视觉基准，与其余页面消费同一套 `--sk-*`，不是排除项。

## 任务拆解（按 `../../README.md` §6 顺序）

| 编号 | 范围 | 任务 | 溯源 |
|---|---|---|---|
| T-1 | `styles/tokens.css`、`theme.ts`、`design-system.css`、`global.css` | 统一蓝色设计 Token：全站单一 `--sk-*` 体系，清理历史色值 | FR-1 / 规范 §1、§5.5 |
| T-2 | `app/App.tsx`、`styles/workspace-shell.css`、`styles/console-sidebar.css` | 统一管理端 Console Shell；桌面侧边栏不隐藏 | FR-2 / FR-3 |
| T-3 | `features/models/*`、`features/agents/*`、`features/knowledge/*` | 逐页清理旧色值，直接消费 `--sk-*`；逐页真实 Chrome 检查 | FR-1 / AC-1、AC-2 |
| T-4 | `features/tools/*`、`features/service-apps/*` | 同上 | FR-1 / AC-1、AC-2 |
| T-5 | `features/conversations/*`、`features/handoff/*` | 同上 | FR-1 / AC-1、AC-2 |
| T-6 | `features/access-control/*`、`features/approval/*`、`features/channels/*` | 同上 | FR-1 / AC-1、AC-2 |
| T-7 | `features/evaluation/*`、`features/observability/*` 及审计页面 | 同上；补齐页面清单（未决项 4） | FR-1 / AC-1、AC-2 |
| T-8 | `styles/legacy-blue-console.css`、`main.tsx` | 过渡层随逐页清理完成而删除；移除入口引用 | 规范 §5.5 |
| T-9 | 全部页面 | 七组固定 CSS 视口逐页检查，真实 Chrome 截图为证 | AC-2 / `../../README.md` §7 |
| T-10 | 前端质量门禁 | 执行 typecheck、check:i18n、build | AC-4 |

## 现状与差距（如实记录）

- 当前代码仅有 T-2 的侧边栏状态调整（`App.tsx`）、`main.tsx` 引入过渡层、
  以及 `styles/legacy-blue-console.css` 本身；过渡层不属于目标态。
- T-1、T-3~T-8 均**未开始**：`tokens.css` 仍含历史令牌，
  `features/*` 仍保留历史色值，全局 Token 尚未统一。
- T-9 未执行；T-10 须在迁移完成后重跑。
- 因此本阶段**不得宣称完成**，也不得进入验收。

## 未决项

见 `../../README.md` §8：断点口径（问题 2）、最大宽度 1440 vs 1680（问题 3）、
页面清单补齐（问题 4）。这三项在实施 T-2 / T-7 前确认。
