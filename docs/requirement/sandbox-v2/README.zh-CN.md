# NexusDesk 沙箱 v2 · 阶段路线图与需求摘要

> 待评审 · 2026-12-27 · 基于 `64e507ad` · [总体设计](../../architecture/sandbox/codex-opensandbox.md) · [英文索引及完整文档](README.md) · [原沙箱验收范围](../sandbox/README.md)

## 目标与依赖

**首个用户可验证的成果是可继续修改的 Excel。** 数字员工在沙箱内把 CSV 转成工作簿。实例销毁后，用户可在新任务中基于上一版加图表。后续软件开发也沿用“保存结果、重建实例”的原则。

```mermaid
flowchart LR
    P0[0 协议验证] --> P1[1 部署与镜像] --> P2[2 归属与回收] --> P3[3 模型与工具授权] --> P4[4 远程 CLI] --> P5[5 办公与文件]
    P5 --> P6[6 交互开发] --> P9[9 切换演练]
    P5 -.-> P7[7 专业工具]
    P5 -.-> P8[8 启动优化]
```

编号仅用于 v2。P0 表示核心需求，P1 表示扩展或优化。阶段 0 允许记录双向通道暂不可用，但 CLI 必须有可行路径，双向问题未解决前不能进入阶段 6。阶段 7 和 8 可独立开展，未纳入发布的功能保持关闭。切换演练需覆盖实际启用的可选项。工期待协议验证后评估。

## 分阶段需求

### 0 · 远程执行可行性验证（P0）

- **FR-1** 验证固定镜像、网络隔离及实例归属，旧计算验收不能代替新验证。
- **FR-2** 验证 CLI 安全输入、实时事件、取消和销毁。
- **FR-3** 验证 App Server 双向通信与断线行为，不能支持时明确关闭。

[业务目标](phase-0-protocol-qualification/01-business-goals.md) · [需求与验收标准](phase-0-protocol-qualification/02-requirements.md) · [技术设计](phase-0-protocol-qualification/03-technical-design.md) · [测试方案](phase-0-protocol-qualification/04-test-plan.md) · [验收方案](phase-0-protocol-qualification/05-acceptance-plan.md)

### 1 · 独立部署与通用镜像（P0）

- **FR-1** Quickstart 与单机生产自动部署独立服务，应用重复升级不重建它。
- **FR-2** 外部模式仅连接指定 HTTPS 端点，检查失败不自动另起服务。
- **FR-3** 在执行节点预拉固定摘要镜像，分开报告服务、环境和授权状态。

[业务目标](phase-1-deployment-images/01-business-goals.md) · [需求与验收标准](phase-1-deployment-images/02-requirements.md) · [技术设计](phase-1-deployment-images/03-technical-design.md) · [测试方案](phase-1-deployment-images/04-test-plan.md) · [验收方案](phase-1-deployment-images/05-acceptance-plan.md)

### 2 · 实例归属、配额与故障恢复（P0）

- **FR-1** 每次执行独占实例，先持久化意图再创建，多个 Worker 不能重复领取。
- **FR-2** 创建或执行回执丢失时先核对归属，禁止盲目重试。
- **FR-3** 撤销、超时和清理状态分别追踪，未知占用继续计入配额。

[业务目标](phase-2-ownership-recovery/01-business-goals.md) · [需求与验收标准](phase-2-ownership-recovery/02-requirements.md) · [技术设计](phase-2-ownership-recovery/03-technical-design.md) · [测试方案](phase-2-ownership-recovery/04-test-plan.md) · [验收方案](phase-2-ownership-recovery/05-acceptance-plan.md)

### 3 · 模型代理、MCP 与授权（P0）

- **FR-1** 模型请求走受限推理入口，长期凭证不进入沙箱。
- **FR-2** 按任务分发 MCP 工具，业务写操作按参数审批并防重。
- **FR-3** 执行中撤权立即阻断新请求，沙箱不能直连平台内部服务。

[业务目标](phase-3-model-tool-authority/01-business-goals.md) · [需求与验收标准](phase-3-model-tool-authority/02-requirements.md) · [技术设计](phase-3-model-tool-authority/03-technical-design.md) · [测试方案](phase-3-model-tool-authority/04-test-plan.md) · [验收方案](phase-3-model-tool-authority/05-acceptance-plan.md)

### 4 · Codex CLI 沙箱内执行与启动观测（P0）

- **FR-1** CLI 和子进程只在沙箱运行，远程异常不切回本机。
- **FR-2** 技能按授权只读分发，工具清单只描述能力。
- **FR-3** 分别记录排队、分配、文件准备、Codex 就绪与模型首响。

[业务目标](phase-4-remote-cli/01-business-goals.md) · [需求与验收标准](phase-4-remote-cli/02-requirements.md) · [技术设计](phase-4-remote-cli/03-technical-design.md) · [测试方案](phase-4-remote-cli/04-test-plan.md) · [验收方案](phase-4-remote-cli/05-acceptance-plan.md)

### 5 · 用户资料、S3 与办公成果交付（P0）

- **FR-1** 只加载本次授权的附件，默认不挂载 S3，保留现有文件限制。
- **FR-2** 本地编辑和校验真实文件，未通过检查的产物不得下载。
- **FR-3** 产物按版本私有保存，下载、复用及删除后都重新检查权限。

[业务目标](phase-5-files-office/01-business-goals.md) · [需求与验收标准](phase-5-files-office/02-requirements.md) · [技术设计](phase-5-files-office/03-technical-design.md) · [测试方案](phase-5-files-office/04-test-plan.md) · [验收方案](phase-5-files-office/05-acceptance-plan.md)

### 6 · 交互式开发与跨实例恢复（P0）

- **FR-1** 双向通道支持审批、打断和断线，不能静默改用 CLI。
- **FR-2** 在实例内修改、构建、测试 Python 和 Node 项目并交付变更。
- **FR-3** 会话与文件分开保存，新实例只恢复获准的指定版本。

[业务目标](phase-6-interactive-development/01-business-goals.md) · [需求与验收标准](phase-6-interactive-development/02-requirements.md) · [技术设计](phase-6-interactive-development/03-technical-design.md) · [测试方案](phase-6-interactive-development/04-test-plan.md) · [验收方案](phase-6-interactive-development/05-acceptance-plan.md)

### 7 · 浏览器、研究与多媒体工具（P1）

- **FR-1** 授权搜索发现来源，浏览器按目标策略访问、截图并保留出处。
- **FR-2** OCR 和媒体处理按需启用，产物经格式和资源校验。
- **FR-3** 动态安装默认关闭，授权后只允许锁定依赖和任务私有目录。

[业务目标](phase-7-specialist-tools/01-business-goals.md) · [需求与验收标准](phase-7-specialist-tools/02-requirements.md) · [技术设计](phase-7-specialist-tools/03-technical-design.md) · [测试方案](phase-7-specialist-tools/04-test-plan.md) · [验收方案](phase-7-specialist-tools/05-acceptance-plan.md)

### 8 · 启动优化与可选空白预热池（P1）

- **FR-1** 先按缓存、文件大小和模型延迟定位瓶颈，无收益时保持零预热。
- **FR-2** 仅预热没有用户数据的空白实例，独占领取后用完销毁。
- **FR-3** 仅明确空池时允许按配额新建，领取不明时冻结并核对。

[业务目标](phase-8-startup-optimization/01-business-goals.md) · [需求与验收标准](phase-8-startup-optimization/02-requirements.md) · [技术设计](phase-8-startup-optimization/03-technical-design.md) · [测试方案](phase-8-startup-optimization/04-test-plan.md) · [验收方案](phase-8-startup-optimization/05-acceptance-plan.md)

### 9 · 生产切换、回滚与旧链路退出（P0）

- **FR-1** 撤下应用内 Codex 和本地启动入口，保留其他引擎需要的能力。
- **FR-2** 演练在途任务排空、损失回执和回滚，保留原端点清理能力。
- **FR-3** 独立评审生产和不可信多租户放行，回放与业务模拟无真实调用。

[业务目标](phase-9-cutover-operations/01-business-goals.md) · [需求与验收标准](phase-9-cutover-operations/02-requirements.md) · [技术设计](phase-9-cutover-operations/03-technical-design.md) · [测试方案](phase-9-cutover-operations/04-test-plan.md) · [验收方案](phase-9-cutover-operations/05-acceptance-plan.md)

## 共同约束

- OpenSandbox 是唯一执行后端。无通用工作环境接口，不直接调 Docker，不回退到宿主。一次执行独占一个实例，原有离线计算和模拟权限保持独立。
- 启动速度从部署时预拉镜像、运行时分段观测做起。缓存命中、无排队且输入不超过 1 MiB 时，就绪 P95 10 秒只是优化目标。Quickstart 默认零空闲实例。只有确认瓶颈在实例创建时，才试用一次性空白预热池。
- 附件按授权按需传输，数据库与私有 S3/MinIO 都要覆盖。保留单次最多 10 个附件、合计 100 MiB 及类型限制。默认不挂载用户目录。大型只读数据集挂载留待有测量依据后另行评审。
- 数据库当前迁移头为 `0122_sandbox_wiki_merge`，0123、0124 是拟用编号。阶段验收、生产路由、不可信多租户执行分别判断，后两项需要独立放行记录。
- 各阶段只含规划文档。开发完成并实际测试、验收后再形成报告。每阶段内部从业务目标、用户故事、功能需求一直追踪到测试和验收。
