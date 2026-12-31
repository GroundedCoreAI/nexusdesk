# NexusDesk 沙箱总体设计

**简体中文** · [English](sandbox-architecture.en.md)

> 状态 · 设计草案，尚未实现、部署或验收  
> 创建 · 2026-12-19  
> 依据 · [模块架构](../overview.md)、[Agent 执行平台](../agent-execution-platform-v2.md)、[授权架构](../authorization/authorization-architecture.md)、[分阶段需求](../../requirement/sandbox/README.md)  
> 修订 · 2026-12-19 · 增加第 9 节，明确 ReAct 逐步落库、沙箱观测和历史回放。  
> 修订 · 2026-12-19 · 将仅凭数据库回放 ReAct 执行路径列为强制验收条件。

> 修订 · 2026-12-19 · 对照[团队评审](sandbox-architecture-review.md)补充创建与清理恢复、调用预算、环境验收和试跑探针。以下阈值为试验初值。

[直接查看第 9 节 · 运行详情与 ReAct 回放](#9-运行详情与-react-全链路回放)

## 1. 设计决策

NexusDesk 首期只接入 **OpenSandbox**，通过官方异步 Python SDK 执行经过审核的 Python Skill。每次调用使用一个短生命周期实例。NexusDesk 判断谁可以运行哪一版代码、可以使用哪些数据，以及结果能否交付。OpenSandbox 负责隔离环境、文件传输、命令执行与销毁。

业务试跑复用现有评测模块的 `MockTools`。例如，计算两件单价 1250 分的商品总价时，脚本可以得到 2500 分。演练退款时，模拟工具只展示拟退款 2500 分，平台不会发起支付请求。脚本的输出永远不能充当退款授权。

| 决策 | 原因和边界 |
|---|---|
| 一个部署使用一个沙箱后端 | 复用现有 Docker 部署经验。无需自建 Runner、调度器、容器管理器或回收服务。 |
| 先接技能测试，再开放指定 Agent 工具 | 先证明某个包确实在隔离环境中执行，再把已发布版本授予指定 Agent。普通声明式 Skill 沿用原路径。 |
| 保留 CubeSandbox 接入位置 | 以应用接口隔离 SDK 差异。首期不安装 Cube SDK，不双写、不自动切换。 |
| 业务试跑与真实预览分开 | 当前预览使用真实会话、队列与账本。试跑只使用合成数据、内存上下文和模拟工具。 |

首期不开放任意 Shell、模型生成代码、动态安装依赖、跨任务持久化工作区或不可信多租户执行。Codex CLI 的既有只读会话与技能包加载保持独立，后续迁移需单独设计凭据、联网与会话恢复。

## 2. 组件及信任边界

```mermaid
flowchart TB
    subgraph ND["NexusDesk"]
        A["Skill 测试"] --> P["身份、资源授权、版本校验"]
        B["ReAct 已授权工具"] --> P
        P --> S["SandboxService"]
        S --> I["SandboxBackend"]
        I --> O["OpenSandboxAdapter"]
        S --> R["执行记录、私有步骤与审计"]
        T["服务应用试跑"] --> M["受限 ReAct 上下文"]
        M --> F["MockTools 与合成数据"]
        M -.-> G["经明确授权的 Model Gateway"]
        M --> R
    end
    subgraph OS["独立 OpenSandbox 部署"]
        C["生命周期服务"] --> W["单次任务实例"]
        D["受保护的执行端点"] --> W
        N["出站策略和资源限制"] --> W
    end
    O --> C
    O --> D
```

浏览器和模型只接触业务参数与 NexusDesk 请求 ID。只有后端适配器持有 SDK 连接配置。管理端点和执行端点都必须限制访问，禁止公开暴露。任务实例不接收 Docker Socket、宿主机目录、数据库连接、对象存储凭据、模型密钥或 SDK 管理令牌。

| 模块 | 职责 |
|---|---|
| [技能库](../../../backend/src/agent_platform/business_capabilities/skill_library/) | 解析草稿或发布版本，校验输入输出、包摘要、入口与归属。保留现有定义测试和发布证据。 |
| [应用装配](../../../backend/src/agent_platform/applications/platform_runtime/platform_services.py) | 给技能库和 Agent 工具注入同一个执行接口。工具沿用 [PlatformTools](../../../backend/src/agent_platform/core_platform/platform_services/integrations/business_tools/platform_tools.py) 的注册与授权链路。 |
| 拟新增的 SandboxService | 负责应用层幂等、授权复核、期限、结果交付和审计。不直接操作容器。 |
| 拟新增的 `core_platform/platform_services/integrations/sandbox/` | 提供 `SandboxBackend` 契约和 OpenSandbox 适配器，统一超时、错误、结果和清理状态。 |
| [现有 RuntimeHost](../../../backend/src/agent_platform/core_platform/agent_execution/host/) | 继续管理原有受信进程。远程任务没有本地子进程，不能在本地重复启动，也不能失败后回退到本地执行。 |

## 3. 执行接口与主流程

建议新增 `POST /skills/{skill_key}/sandbox-runs`，使用同一资源下的请求 ID 查询状态和取消。由服务端从登录上下文取得租户、业务、工作区与操作者。客户端只提交请求 ID、预期草稿修订号、包摘要和业务输入。查询和取消时重新鉴权，不允许调用者提供上游实例 ID。

### 两类调用共用同一执行接口（P1-2）

- **Skill 测试异步提交。** 完成鉴权、幂等登记和容量预留后返回 `202 Accepted`，附请求 ID 和状态地址。客户端通过 `GET /skills/{skill_key}/sandbox-runs/{request_id}` 轮询，通过同路径的 `DELETE` 请求取消。取消保留审计。任务在应用进程内异步执行，不因浏览器断开而取消。进程丢失时只核查和清理，禁止重放。轮询仅返回脱敏结果摘要及清理状态。
- **ReAct 工具同步等待。** 整个调用服从工具策略时限与父 Run 剩余时间中更短的一项，包含校验、创建、传输、执行、销毁和核查。预留清理时间，余额不足时不启动。命令上限 30 秒不能作为每一步的独立预算。超时后不返回迟到结果，未完成的清理按第 4 节处理。
- **镜像契约。** `python-offline-v1` 首期只承诺 Python 标准库，不预装第三方业务包。平台维护 Python 精确版本、包清单与镜像摘要。补丁生成新摘要，经同包回归后推广，保留旧摘要用于回滚。新增依赖或不兼容变更采用新逻辑版本并重新授权。每个任务固定解析时的摘要，禁止运行时安装。

| 内部接口 | 输入 | 结果 |
|---|---|---|
| `execute` | 请求 ID、逻辑运行环境、校验后的文件与输入、截止时间、保存实例引用的回调 | 有大小限制的结果、稳定错误分类、清理状态 |
| `cancel` | 服务端按权限解析出的实例引用 | 已终止或状态未知 |
| `inspect` | 原部署的实例引用或预先登记的关联 ID | 运行中、已不存在或未知 |

```mermaid
sequenceDiagram
    participant U as 技能测试或授权工具
    participant S as SandboxService
    participant A as OpenSandboxAdapter
    participant O as OpenSandbox
    U->>S: 提交请求 ID、预期版本和输入
    S->>S: 鉴权、幂等检查、校验包与策略
    opt 技能测试已受理
        S-->>U: 202 与状态地址
    end
    S->>A: execute
    A->>O: 创建实例，指定限额、出站策略和 TTL
    O-->>A: 实例引用
    A->>S: 保存引用并复核取消状态
    alt 仍有授权且未取消
        A->>O: 写入文件并运行固定命令
        O-->>A: 有界结果或错误
    else 已经撤权或取消
        A->>A: 跳过执行
    end
    A->>O: 销毁并核实实例状态
    A-->>S: 结果与清理状态
    S->>S: 校验输出、复核归属并记录终态
    alt Skill 测试
        U->>S: 轮询状态
        S-->>U: 脱敏摘要与清理状态
    else ReAct 工具
        S-->>U: 在剩余预算内返回结果或错误
    end
```

1. **确定可执行内容。** 草稿测试要求 `skill.test`、资源权限和已审核的包摘要。Agent 调用要求有效运行身份、工具权限以及固定的 Agent 版本和 Skill 发布版本。授权只取交集。依据实际文件判定可执行性，风险标签不能豁免隔离。
2. **验证文件。** 按当前作用域从 Skill 对象存储取包，核对桶、对象键、大小和摘要，复用 [导入检查](../../../backend/src/agent_platform/business_capabilities/skill_library/importing.py)。拒绝链接、路径穿越、超限解压和未批准的入口。首期只允许 `scripts/main.py`。
3. **运行固定任务。** 服务端将 `python-offline-v1` 映射到固定镜像摘要。通过文件 API 写入代码和 JSON 输入，命令不拼接用户文本。执行前核对实例策略、授权、版本和取消意图。任何前置条件失败都停止执行并清理已创建的实例。
4. **交付结果。** 校验 JSON Schema、输出大小和当前权限。父 Run 取消、归属变化或授权失效后丢弃迟到结果。技能包运行记录与原有 `skill_test_runs` 分开，不能替代发布所需的定义测试。

## 4. 状态、幂等与故障恢复

兼容性试验无需改库。产品集成阶段拟通过 Alembic 增加 `sandbox_jobs`，迁移编号在开发时按实际 head 确认。每条记录保存作用域、操作者、来源、请求 ID、输入指纹、版本和摘要、逻辑环境、后端、部署标识、私有实例引用、可选父 Run、时间、结果分类及清理状态。禁止保存原始输入输出、文件内容、密钥和 SDK 异常原文。

以作用域、操作者、来源和请求 ID 建立唯一约束。同键同内容返回已有状态，同键不同内容返回冲突。创建与销毁远程实例期间不持有数据库事务。状态变更使用条件更新，终态只能写入一次。

| 场景 | 处理 |
|---|---|
| 校验失败或后端不可用 | 拒绝或明确报错，不执行本地命令，不改走其他后端。 |
| 创建过程中取消 | 先持久化取消意图，拿到引用后跳过执行并销毁。 |
| 命令超时、输出超限或父 Run 取消 | 请求终止和销毁，丢弃迟到结果。客户端崩溃由有限 TTL 兜底。 |

### 创建结果未知（P0-1）

发送前在同一事务内登记创建意图、唯一随机 `correlation_id`、原部署、截止时间和容量预留。把该 ID 写入上游 metadata，禁止 SDK、代理和应用重复提交创建请求。若响应丢失，记录 `create_unknown`，与正常路径分开处理。重试同一请求 ID 只返回原状态。

OpenSandbox 1.3.1 的[生命周期规范](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.3.1/specs/sandbox-lifecycle.yml)和 [Python 过滤模型](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.3.1/sdks/sandbox/python/src/opensandbox/models/sandboxes.py)声明支持 metadata 过滤。适配器在原部署调用 `SandboxManager.list_sandbox_infos`，以 `SandboxFilter(metadata=...)` 遍历全部页和生命周期状态。只有一个精确匹配且归属可证时才绑定引用并清理，绝不补跑脚本。多条或归属不明时告警，禁止猜测删除。

过滤不可用、查询失败或过早返回空集时，保留该任务的容量占用，等待最晚可能创建时间加 TTL 和缓冲期（初值 90 + 15 秒）。届时用可信的完整清单或独占部署无活跃实例的证据复核。无可证明的时间上界或无法核实消失时转人工。时间经过本身不能证明清理成功。恢复后只允许新请求 ID 发起新任务。

### 清理未知与自动恢复（P0-2）

- 销毁未确认时，只对该任务记录 `cleanup_unknown` 和告警。对只读核查按 1、2、4 秒间隔最多追加三次，受剩余时限约束。只在原实例归属明确时尝试终止。每轮失败只计一次。
- 按租户、业务、工作区、Skill 和部署联合计数。同一范围连续三轮复核失败才暂停该 Skill 的新调用，轮次至少相隔 10 秒。其他范围仅受真实容量限制。试验并发为 1 时，未知实例占满唯一名额会暂时返回繁忙，这与熔断不同。
- 后续状态查询、取消或新请求在准入前按到期时间触发单次互斥复核，无独立回收服务。已知实例经可信核查消失即可释放名额。熔断后在 TTL 加缓冲期届满且全部相关实例确认消失时自动恢复。证据不足继续隔离并升级给运维。后续清理确认不能把已失败任务改为成功。

执行结果与清理结果独立记录。只有输出校验通过、结果仍获授权且清理已核实，才可返回成功。[官方 Python SDK](https://open-sandbox.ai/sdks/python) 的 `close()` 仅释放客户端连接，清理路径必须显式调用 `destroy()`。

## 5. 业务试跑

在 [服务应用预览](../../../backend/src/agent_platform/business_capabilities/customer_service/service_apps/service.py) 旁增加独立的 `POST /service-apps/{key}/simulations`。复用只读快照解析、[RuntimeFactory](../../../backend/src/agent_platform/applications/platform_runtime/runtime_factory.py) 的依赖注入方式和 [MockTools](../../../backend/src/agent_platform/business_capabilities/evaluation/service.py) 的参数校验。按当前应用、Agent 版本和操作者权限裁剪工具列表。

| 入口 | 模型 | 数据与副作用 |
|---|---|---|
| 离线演练，默认 | 固定场景和脚本化响应 | 只读合成数据，模拟写入和转人工。无外部模型请求。 |
| 真实模型试跑 | 显式选择已授权的 Model Gateway 配置 | 仅发送已审核指令和合成数据。调用前提示外发范围和费用，保留正常用量记录。 |
| 现有真实预览 | 沿用现有模型 | 继续使用真实调试会话和原有写入规则，不能作为试跑的回退路径。 |

试跑采用单轮、空历史、独立内存上下文。禁止真实业务工具、客户记忆、知识检索、队列、通知和工单写入。缺少模拟数据时返回阻止原因。写入只展示拟执行动作，不签发真实确认凭证。只保存脱敏审计、独立的试跑诊断步骤和获准的模型用量，切换模式或作用域后丢弃旧响应。首期计算工具也使用模拟结果，未来如需真实计算，只能通过同一个 OpenSandbox 接口传入合成数据。

### 必验的零副作用探针（P1-3）

探针从快照读取前持续到异步任务结束。对真实会话、工具和内置 Handler、HTTP 连接器、记忆、检索、队列、EventBus、持久化检查点及 OpenSandbox 设置调用即失败的监测。核对业务表、会话历史、操作账本、队列、事件发件箱和检查点的写入尝试及提交前后差异均为零。允许必要的只读配置与授权查询、脱敏审计、仅属于当前试跑的脱敏诊断写入，以及显式网关模式的模型调用和用量记录。正常、拒绝、异常和超时路径均需提供证据。

## 6. 部署、安全与运维

先在独立环境运行 [OpenSandbox Docker 试验](https://open-sandbox.ai/getting-started/)，保留现有 Quickstart 项目、端口和卷。生产建议使用专用 Linux 执行节点，限制应用到管理及执行端点的网络访问。现有共享生产主机资源余量有限，未暴露 KVM 设备。该主机不承担不可信任务。

| 试验参数 | 建议初值 |
|---|---|
| 并发与算力 | 同时 1 个任务，0.5 CPU，256 MiB 内存 |
| 时限 | 命令上限 30 秒，与 Skill 和父 Run 剩余时间取最小值。远端实例 TTL 为 90 秒。 |
| 数据与进程 | 每个输出流最多 64 KiB，服从更严格的 Skill 限制。验证临时存储、进程数和上游日志都有上限。 |
| 网络 | 每次创建显式指定默认拒绝和空白名单，使用 `dns+nft`。分别验证 DNS 与直连 IP 均受限。 |
| 工作负载 | 非 root 用户、权限收缩、固定镜像、独立临时空间，不允许动态下载依赖或跨任务复用。 |

这些参数是待测起点。通过真实实例核对实际生效的控制项，缺少必要控制时拒绝执行。参见[出站网络](https://open-sandbox.ai/guides/network-security)和[运行时兼容矩阵](https://github.com/opensandbox-group/OpenSandbox/blob/main/docs/guides/secure-container.md)。普通 Docker 共享宿主机内核。需要独立内核时可验证 Kata。当前内置出站策略与 gVisor 不兼容。

**验收环境（P1-1）。** macOS Docker Desktop 仅验证 SDK、文件与端点联通性，不能证明网络隔离。专用 Linux Docker 节点必须验证 `dns+nft` 已加载、域名和直连 IP 均被拒绝、控制端点受保护、资源限额与销毁实际生效。验证失败不得降级为仅 DNS。上游列出 Kata 支持出站组件，但切换前须在目标 Kata 环境重跑上述验证。未验证或未独立批准时，不可信多租户执行继续关闭。

设置仅描述后端选择、服务地址、凭据引用、作用域和资源限额。密钥由环境文件或密钥服务管理。遵守[平台配置规范](../overview.md)，不增加关闭基础能力的开关。没有明确授权就拒绝执行。现有 `execution_sandbox_provider` 继续服务原有路径，不可信执行保持关闭。

## 7. CubeSandbox 兼容边界

兼容目标是保持 Skill、Agent 和前端调用契约稳定。OpenSandbox 与 [CubeSandbox Python SDK](https://github.com/TencentCloud/CubeSandbox/blob/master/sdk/python/README.md) 的实例、网络和清理语义不同，不能只更换服务 URL。

| 契约 | OpenSandbox 首期 | CubeSandbox 未来 |
|---|---|---|
| 运行环境 | 逻辑名称映射到固定镜像 | 同名环境映射到已审核模板 |
| 执行与清理 | 官方 SDK 文件、命令、销毁与 TTL | 独立适配路径、超时单位、终止与过期，验证行为等价 |
| 数据迁移 | 不跨实例保留状态 | 不假设快照、运行中会话或凭据可移植 |

只有在兼容主机上通过相同的文件、结果、隔离、取消、清理和跨租户用例后，才可考虑切换。先停止新任务并核实原部署实例已清理，再发布新适配器并选择后端。回滚遵循相同顺序，旧实例 ID 永远只发往原部署。

## 8. 实施与验收

1. **兼容性验证。** 在专用 Linux 节点强制模拟创建成功但响应丢失，使用官方 SDK 验证关联 ID 反查、不可反查时的 TTL 与独立核查路径，并确认无跨租户误删。验证第 6 节网络和资源限制。对每次新实例采集从创建到写入、执行、销毁及核实消失的端到端耗时，计算 P95，分列镜像缓存命中、拉取、失败和超时。用结果校准 30 秒命令上限、90 秒 TTL 和 ReAct 预算，不设固定性能通过线。预算不足时先保留异步测试，评估调整工具预算。任何工作区内复用须另审状态清除和隔离，首期不复用。

2. **执行隔离。** 先完成技能测试，再接入固定版本的 Agent 工具。集成后注入创建与销毁故障，验证并发去重、容量预留、自动解除熔断及两类调用的实际预算。按[技术设计](../../requirement/sandbox/phase-1-execution-isolation/03-technical-design.md)和[验收方案](../../requirement/sandbox/phase-1-execution-isolation/05-acceptance-plan.md)核对。
3. **业务试跑。** 验证模拟工具、模型用量和生产数据零写入。按[技术设计](../../requirement/sandbox/phase-2-business-simulation/03-technical-design.md)和[验收方案](../../requirement/sandbox/phase-2-business-simulation/05-acceptance-plan.md)核对。
4. **生产放行与回滚。** 受控样例通过只证明该范围可用。不可信多租户执行需另行取得安全与运维批准，绑定版本、租户、批次、证据及撤销条件。回滚时撤销调用授权、排空实例、保留审计并回退应用版本，禁止通过本地执行维持表面成功。

## 9. 运行详情与 ReAct 全链路回放

### 9.1 观测目标与现有入口

从「运行详情」打开同一个 Run，实时观看、断线重连、关闭页面后重开，都应能回答以下问题。模型进行了几轮调用，每轮请求了哪些工具，授权是否通过，沙箱在哪一步耗时或失败，哪些工具结果实际进入下一轮，以及运行为什么结束。**回放只读数据库，不重新调用模型、工具或沙箱。**

首期 ReAct 循环留在 NexusDesk，沙箱只执行工具中的计算。平台在调用边界记录事实，沙箱内无需数据库、遥测服务或网络凭据。保留[现有运行详情契约](../../requirement/run-inspector/phase-1-detail/02-requirements.md)和[平台观测边界](../ai-assistant/platform-observability-v2.md)。

| 当前证据 | 现有行为 | 兼容性要求 |
|---|---|---|
| [RuntimeEngine](../../../backend/src/agent_platform/core_platform/agent_runtime/engine.py) 和 [Worker](../../../backend/src/agent_platform/core_platform/agent_runtime/worker.py) | 已发出模型和工具起止事件。工具可并行，流式增量只通知在线客户端。 | 保留事件名、载荷契约、游标和终态。新增可持久回放的分支、结果回填与异常记录。 |
| [Repository](../../../backend/src/agent_platform/core_platform/agent_runtime/repository.py) | 运行事件由数据库分配序号，写入受所有权和租约保护。 | 沿用防重和租约校验。诊断数据不新增公共 SSE、业务 Outbox 或通知消息。 |
| [运行详情查询](../../../backend/src/agent_platform/core_platform/platform_services/observability/service.py) 和 [RunOverview](../../../frontend/src/shared/components/RunOverview.tsx) | 当前详情时间线只返回最近 200 条元数据。模型、工具和用量另查。 | 原详情接口与三个页签保持可用，新增按游标读取完整步骤的能力。 |
| [Trace 与 useRunStream](../../../frontend/src/shared/components/ui.tsx) | 在线增量与已持久化轮次边界共同驱动界面。 | 首屏读持久化步骤，实时事件仅提示刷新或展示临时文本。历史回放不依赖浏览器内存。 |

### 9.2 每一步的记录边界

每个有耗时的动作分别记录开始及其成功、失败、拒绝、取消、超时或未知结果。分支和因果关系在发生时记录。现有事件已表达的事实只关联其序号，禁止重复计数。

| 层级 | 必须可回放的事实 | 关键关联 |
|---|---|---|
| Run | 入队、开始、结束、取消、耗尽轮次或工具次数、错误码 | `run_id`、`trace_id`、`lease_epoch` |
| 模型轮次 | `model.started`、`model.completed` 或异常、首字、用量、工具数量、路由到工具或最终回复 | `round`、`gateway_call_id`、`model_seq` |
| 工具分支 | 请求顺序、授权结论、参数校验、实际调用、结果状态、结果长度和版本 | `call_id`、`operation_id`、`tool_index` |
| 沙箱任务 | 准入、包校验、容量预留、创建、写文件、执行、输出校验、销毁、核实、关联反查与恢复 | `job_id`、逻辑环境、受审版本、耗时、字节数、限额与实际可测资源 |
| 观察与下一轮 | 哪些结果已构成工具消息、回填顺序、下一轮实际接收的引用、丢弃或中断原因 | `observation_id`、`parent_step_id`、`consumed_by_round` |

每次工具请求在创建并行任务前分配平台步骤 ID，显式传入对应分支。模型给出的 `call_id` 只在该轮内关联，平台工具账本的 `operation_id` 与它分开。两个同名工具即使反序完成，也按模型请求顺序回填。只有下一轮模型实际收到对应工具消息时，才标记为已消费。授权拒绝、未启动、失败、被取消的同级任务均要可见。模型请求了工具不代表工具已执行。

**示例：两轮 ReAct，第一轮两个并行工具。** 下图是合成验收场景，耗时和状态用于说明展示方式。

```text
Run R1  已完成 · 2 轮 · 2 次工具调用 · 1 个沙箱
├─ 第 1 轮  模型请求 2 个工具
│  ├─ #1  查询订单  → 允许 → 成功 → 观察 O1（后完成）
│  ├─ #2  金额计算  → 允许 → Skill v3 → 任务 J1
│  │  ├─ 校验包 → 创建 320 ms → 写入 25 ms → 执行 80 ms
│  │  └─ 校验结果 → 销毁 40 ms → 核实消失 → 观察 O2（先完成）
│  └─ 回填顺序 O1、O2
└─ 第 2 轮  接收 O1、O2 → 模型未请求工具 → 最终回复 → Run 完成
```

沙箱进程内的函数调用不自动可见。若需展示内部处理进度，已审核脚本可在固定 JSON 结果中附带有界、预注册的步骤代码和相对耗时。适配器验证条数、顺序与类型，标为「脚本自报」，与平台实测分开。脚本记录不能确立授权、成功或清理状态。进程崩溃时缺失的内部步骤标为未知。未来若整个 Agent 移入沙箱，必须先验证引擎原生事件导出、序号去重、断线补传和缺口标记，才能声称具备同等观测能力。

### 9.3 持久化与一致性

- **单一事实来源。** `runtime_events` 保持 Run 生命周期、模型和工具事件的权威来源。用量沿用 `runtime_usage_ledger`，调用记录沿用 `gateway_calls` 与 `tool_calls`。`sandbox_jobs` 保存任务当前状态。拟通过共享 Alembic 迁移增加私有 `execution_steps`，只存结构化步骤、已有事件引用和缺少的关联信息。无需引入新中间件。
- **分流。** `live_run` 使用现有运行 ID，独立测试 `skill_test` 使用请求 ID，试跑 `simulation` 使用试跑 ID。三者共享只读展示格式，按来源、租户、业务、工作区、对象和操作者隔离。试跑只写脱敏诊断、审计及获准的模型用量，不创建真实会话、运行、任务或工具账本。没有模型的独立测试只显示任务阶段，不虚构轮次。
- **写入。** 每个来源对象独立分配递增 `step_seq`。同一逻辑事件重投复用稳定 ID，真实重试分配新的 `attempt`。已有运行事件与其私有引用在同一事务提交。任务状态与阶段记录也在同一事务提交。外部调用先记录意图，再发请求，结束后追加结果，不跨网络持锁。步骤不能采样或依赖前端回传。
- **失败语义。** 无法可靠写入开始记录时，不发起新的受控调用。结果写入失败不能重放外部操作，必须优先清理并标记记录不完整。崩溃后未闭合步骤显示「中断／未知」。旧租约不能追加运行步骤。Run 终止后只允许原任务追加带来源的清理核查记录，不改写 Run 终态、耗时或 SSE 游标。
- **隐私。** 只保存允许的结构化字段、脱敏结果类别、长度与错误码，不记录模型私有推理、原始提示词、逐 Token 增量、工具原始参数、文件、输出流、密钥或上游实例引用。沙箱工具在引擎生成 `tool.started` 前关闭原始参数记录，不能依靠截断脱敏。新步骤保留期不得超过对应作用域的执行事件保留期。过期或缺失必须显示缺口。

### 9.4 现有运行详情如何增强

在原有 `GET /observability/runs/{rid}/detail` 旁增加只读 `GET /observability/runs/{rid}/steps?after=0&limit=100`。返回 `items`、`next_after`、`has_more`、`watermark`、`coverage` 和缺口原因。首次读取固定高水位，翻页到水位后再增量追赶。每页重查观测权限、业务范围与运行归属。技能测试和试跑使用各自资源下的授权查询，不接受任意来源 ID。

1. **执行时间线。** 保留截图中的总耗时、排队、执行、首字和 Token 指标。按轮次展开模型、并行工具、沙箱阶段和回填结果，支持从失败点定位所属轮次。超过 200 条可继续加载。刷新、断线与重复事件按步骤序号合并。
2. **模型与工具。** 串联模型网关、工具账本和沙箱任务。区分调用次数与阶段次数、并行墙钟耗时与累计工作量。沙箱耗时已包含在工具耗时内。优先使用终态用量，只有覆盖完整时才回退到轮次汇总。缺失值显示未知。
3. **运行配置。** 分别显示配置的技能与实际执行的版本、逻辑环境和限制。旧 Run、Codex、数据已过期或无额外步骤时保留原时间线，明确标注覆盖度，禁止推测历史过程。试跑和技能测试复用同一组件，醒目标注来源。

### 9.5 验收标准

**强制验收条件（AC-6 / C5）：关闭浏览器后，必须仅凭 PostgreSQL 中的持久化记录完整还原一次 ReAct Loop 的可观测执行路径。** 此条件适用于新版本产生且仍在保留期内的完整运行。缺少必要步骤或因果关系时，该项不通过，不能以界面能打开或已提示缺口代替。

1. **隔离回放环境。** 记录第 9.2 节合成场景的预期调用和结果，关闭原浏览器。在无缓存的新会话和全新读取进程中，以授权身份仅凭 Run ID 打开运行详情。禁用 SSE 和外部执行依赖。预期记录仅供测试对比，禁止作为回放输入。
2. **逐项核对。** 必须还原两轮模型、两次并行工具调用、一个沙箱的全部阶段及清理结论。工具完成顺序为 O2、O1，回填顺序为 O1、O2，第二轮实际消费两条观察。终态、耗时和 Token 用量与原始执行记录一致。
3. **证明无重执行。** 保存脱敏步骤对照表、数据库断言和调用计数。回放期间新增模型、工具、沙箱调用和计费用量均为零。按[测试用例 P1-IT-09 至 P1-IT-11](../../requirement/sandbox/phase-1-execution-isolation/04-test-plan.md)及[验收项 C5](../../requirement/sandbox/phase-1-execution-isolation/05-acceptance-plan.md)留证。

异常与历史兼容另行核验。旧版本、已过期或中断的记录应如实展示覆盖范围，不补造步骤。验证并发反序、跨轮复用调用 ID、拒绝、超时、租约更换、取消后清理、客户端崩溃、写库失败、重复投递、超过 200 步、过期缺口和越权访问。检查旧接口、SSE 顺序、Token、工具次数与业务副作用保持原语义。没有这些证据前，完整兼容仍是设计目标。
