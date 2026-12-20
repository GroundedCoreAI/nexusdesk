# NexusDesk 沙箱总体设计 Review 报告

> 评审对象 · [sandbox-architecture.md](sandbox-architecture.md) · [sandbox-architecture.en.md](sandbox-architecture.en.md)  
> 关联参考 · [Phase 1 技术设计](../../requirement/sandbox/phase-1-execution-isolation/03-technical-design.md) · [Phase 2 技术设计](../../requirement/sandbox/phase-2-business-simulation/03-technical-design.md)  
> 评审日期 · 2026-12-19  
> 评审人 · JackChow  
> 评审结论 · **评审通过，可进入实际任务拆分和开发**（P0/P1 意见已对照修订闭环）

---

## 一、 总体评估与基线核验

经过对照后端代码库核验，本次沙箱总体设计的方向**高度可行、边界克制**，没有过度设计自研调度器或容器控制器：

1. **信任边界划分正确**：现有 [sandbox_provider.py](../../../backend/src/agent_platform/core_platform/agent_execution/host/sandbox_provider.py) 仅提供本地受控进程的 `rlimit` / `cgroup` 限制，明确不提供 namespace、syscall 过滤与出站网络隔离，且禁止运行不可信代码。方案决定不复用本地 `execution_sandbox_provider`、不回退本地执行，而是引入外部 OpenSandbox 作为隔离执行面，决策完全合理。
2. **代码基线引用准确**：
   - Alembic 当前 head 为 [0112_roles_service_merge.py](../../../backend/migrations/versions/0112_roles_service_merge.py)，后续拟新增 `0113_sandbox_jobs` 符合现状。
   - 引用的包校验逻辑（[importing.py](../../../backend/src/agent_platform/business_capabilities/skill_library/importing.py)）、定义测试表 `skill_test_runs`（[0076_skill_library.py](../../../backend/migrations/versions/0076_skill_library.py)）、应用装配（[platform_services.py](../../../backend/src/agent_platform/applications/platform_runtime/platform_services.py)）、运行时工厂（[runtime_factory.py](../../../backend/src/agent_platform/applications/platform_runtime/runtime_factory.py)）、`MockTools`（[evaluation/service.py](../../../backend/src/agent_platform/business_capabilities/evaluation/service.py)）及服务应用（[service.py](../../../backend/src/agent_platform/business_capabilities/customer_service/service_apps/service.py)）均与实际代码结构匹配。
3. **阶段解耦合理**：Phase 2（业务试跑）首期计算工具也走模拟结果，不强依赖 Phase 1（OpenSandbox）上线，两条线可独立并行推进与验收。

---

## 二、 需调整与补充的关键问题

为避免进入研发与联调阶段后出现“架构假设与上游 SDK 能力不匹配”或“生产可用性受阻”，请开发团队重点针对以下问题调整设计：

### [P0-1] 核实 `create` 响应丢失后的关联 ID 反查能力，补充不可反查时的兜底设计

- **原文位置**：第 4 节“提交后响应丢失 -> 标记状态未知，利用不含业务信息的关联 ID 到原部署核查。禁止自动重复创建。”
- **问题描述**：
  当 `Sandbox.create` 发生网络超时或响应丢失时，NexusDesk 尚未拿到上游返回的 `instance_id`。此时要通过“关联 ID（correlation metadata）”到原部署核查，**强依赖 OpenSandbox Server 与 Python SDK 原生支持按自定义 metadata 查询/过滤实例**。如果上游 SDK 仅支持按 `instance_id` 查询而无法按 metadata 反查，该恢复路径将无法闭环。
- **修改建议**：
  1. 在第 8 节“兼容性验证”中，将 **“按自定义 correlation ID 反查未确认实例”** 列为 P0 必测项。
  2. 在第 4 节补充说明：若上游 SDK 不支持按 metadata 反查，明确该场景下的降级策略（例如：记录本地创建意图超时，依赖远端极短 TTL 自动过期，并在 TTL 窗口期后才允许同请求或同作用域恢复，避免孤儿实例长期残留）。

### [P0-2] 收敛“清理未知即暂停整个作用域”的熔断粒度与恢复机制

- **原文位置**：第 4 节“无法验证销毁 -> 单独记录清理未知，禁止返回成功。暂停该作用域的新任务，运维核实原实例消失后恢复。”
- **问题描述**：
  方案第 1 节明确“不自建回收服务 / garbage collector”。在此前提下，若仅因一次偶发网络抖动或上游接口超时导致 `destroy()` / `inspect` 返回“清理未知”，就直接**暂停整个作用域（租户/工作区）的新任务**并强制等待运维人工核实后才能恢复，会导致生产可用性风险过高（单次抖动引发局部不可用，且运维介入成本高）。
- **修改建议**：
  1. 在触发“暂停作用域”前，增加**有限次数的退避重试/延迟复检**（或在收到清理未知后，先标记该单次任务为 `cleanup_unknown` 并记录审计告警，仅在连续多次出现清理未知或达到阈值时才触发作用域级熔断）。
  2. 明确“作用域级暂停”的粒度（建议细化到 `workspace` 或 `skill` 维度，而非整个 `tenant`）以及**自动恢复条件**（例如：超过远端实例 `TTL + 缓冲时间` 后，若再次 `inspect` 确认消失或无活跃实例，允许自动解除暂停，而非完全依赖人工工单恢复）。

### [P1-1] 明确 `dns+nft` 在开发（Docker Desktop）与生产隔离运行时（Docker / Kata）的兼容边界

- **原文位置**：第 6 节“每次创建显式指定默认拒绝和空白名单，使用 `dns+nft`……普通 Docker 共享宿主机内核。需要独立内核时可验证 Kata。当前内置出站策略与 gVisor 不兼容。”
- **问题描述**：
  1. macOS 下的 **Docker Desktop** 与生产 Linux 节点的网络栈、`nftables` 支持及桥接 IP 可达性差异很大，开发阶段容易出现“本地跑不通 `dns+nft` 而绕过验证”的情况。
  2. 既然已确认 gVisor 与内置 egress sidecar 不兼容，而普通 Docker 又共享宿主机内核，若未来要向独立内核（Kata）演进，文档尚未说明 OpenSandbox 的 `dns+nft` egress sidecar 与 Kata 是否兼容。
- **修改建议**：
  1. 在第 6 节与第 8 节中明确开发期（macOS Docker Desktop）与测试/生产期（专用 Linux 节点）的环境基线：哪些控制项必须在 Linux 节点验收，开发机不作为网络策略验收依据。
  2. 若后续规划使用 Kata 提供强内核隔离，将 **“Kata + `dns+nft` egress sidecar 兼容性”** 纳入远期准入前置条件；在未验证前，明确不可信多租户代码保持禁用。

### [P1-2] 明确 `python-offline-v1` 预装依赖治理与 ReAct 同步调用的延迟预算

- **原文位置**：第 3 节（`python-offline-v1`、`scripts/main.py`）与第 6 节（`并发 1，命令上限 30s，TTL 90s`）。
- **问题描述**：
  1. 禁止运行时动态安装依赖后，Skill 能否跑通完全取决于 `python-offline-v1` 镜像内置了哪些包。文档未说明预装包的清单边界（纯标准库还是含常见数据处理库）及镜像版本升级策略。
  2. 首期禁用跨租户 warm pool，每次调用都要完整经历 `create -> 写文件 -> commands.run -> destroy -> inspect`。对于 `POST /skills/{skill_key}/sandbox-runs` 可通过请求 ID 异步查询状态，但 **ReAct 工具调用** 是在单次对话轮次内同步等待结果的，容器冷启动与销毁延迟叠加到多步推理中，可能引发对话超时或体验劣化。
- **修改建议**：
  1. 在第 3 节或第 6 节补充 `python-offline-v1` 的依赖清单原则（例如：首期仅 Python 标准库 + 指定的纯计算安全包清单，由平台统一维护镜像摘要）。
  2. 区分 **Skill 测试接口**（异步提交 + 轮询/取消）与 **ReAct 工具调用**（同步 await）两类调用链路的超时与等待策略；在兼容性试验中必须采集 `create + write + run + destroy` 的 P95 端到端耗时，若冷启动耗时过高，需在设计中评估是否需要同租户/单工作区内的受控复用或调整 ReAct 工具超时预算。

### [P1-3] 在总体架构中显式固化 Phase 2 试跑的“零副作用”防旁路校验

- **原文位置**：第 5 节“试跑采用单轮、空历史、独立内存上下文。禁止真实业务工具、客户记忆、知识检索、队列、通知和工单写入。”
- **问题描述**：
  [service.py](../../../backend/src/agent_platform/business_capabilities/customer_service/service_apps/service.py) 体积较大（4000+ 行），[runtime_factory.py](../../../backend/src/agent_platform/applications/platform_runtime/runtime_factory.py) 也耦合了较多真实执行依赖（如知识库授权、ToolGateway、ModelGateway、EventBus 等）。在抽取“只读快照解析”和构建“受限 ReAct 上下文”时，存在遗漏隐式副作用（如 LangGraph checkpointer 写库、内置工具泄露、EventBus 落库）的工程风险。
- **修改建议**：
  在总体架构第 5 节或第 8 节明确：**Phase 2 验收必须包含“零副作用探针测试（tripwire tests）”**（与 Phase 2 技术设计对齐），在集成测试中强制断言：试跑全程对业务表、真实会话历史、Operation Ledger、队列及真实 HTTP/连接器 Handler 的调用次数与数据增量均为 0。

---

## 三、 建议的文档修订清单（Action Items）

请开发团队对照上述评审意见，更新以下文档内容（修改中文版后请同步更新 [sandbox-architecture.en.md](sandbox-architecture.en.md)）：

| 目标章节 | 修订动作 |
|---|---|
| **第 3 节 执行接口与主流程** | 1. 明确 `POST /skills/{skill_key}/sandbox-runs` 为异步提交还是同步等待，并与 ReAct 同步工具调用的超时预算对齐。<br>2. 补充 `python-offline-v1` 镜像预装包边界说明。 |
| **第 4 节 状态、幂等与故障恢复** | 1. 补充“关联 ID 反查”若不被上游 SDK 支持时的 TTL 兜底与并发保护方案。<br>2. 细化“清理未知”的退避重试、熔断粒度（workspace/skill 级）与基于 TTL 的自动恢复条件。 |
| **第 5 节 业务试跑** | 显式补充对只读快照抽取与 ReAct 受限上下文的“零副作用集成探针测试”要求，防止隐式依赖旁路。 |
| **第 6 节 部署、安全与运维** | 区分 macOS 开发环境与专用 Linux 节点在 `dns+nft` 上的验证职责；补充未来 Kata 路线的 egress 兼容前置验证说明。 |
| **第 8 节 实施与验收** | 在“1. 兼容性验证”中增加：**按 correlation ID 反查实例能力验证**、**端到端 P95 冷启动耗时采集**（用于校准 30s/90s 时限与 ReAct 体验）。 |

---

## 四、 复核与签字确认

- **复核结果**：设计团队已对照上述 P0/P1 意见完成 [sandbox-architecture.md](sandbox-architecture.md) 与 [sandbox-architecture.en.md](sandbox-architecture.en.md) 修订，并同步更新了第 9 节 ReAct 全链路回放及对应测试/验收计划，核心门禁与边界已闭环。
- **开发阶段跟进项**（不阻塞任务拆分与启动）：
  1. 明确 `execution_steps` 随 Phase 1 建表，[Phase 2 技术设计](../../requirement/sandbox/phase-2-business-simulation/03-technical-design.md) 复用写入而不另起冲突迁移。
  2. 明确 Skill 异步测试在应用进程丢失后，由客户端轮询 `GET /skills/{skill_key}/sandbox-runs/{request_id}` 触发单次互斥到期复核。
  3. 在 API 契约中补齐技能测试与试跑的步骤查询端点路径。
- **最终结论**：**评审通过，可进入实际任务拆分和开发。**
- **评审人**：JackChow
- **签字日期**：2026-12-19
