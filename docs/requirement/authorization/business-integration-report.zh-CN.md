# 售后服务业务集成测试执行报告

> 已执行并补测 · 2026-12-13 · 依据 [业务集成测试计划](business-integration-plan.zh-CN.md) · 所有计划表格均保留，并为每个 case 增加“测试截图”列。

## 执行环境

| 项目 | 值 |
|---|---|
| 原测试入口 | https://localhost:46427（原报告，已清理） |
| 补测入口 | https://127.0.0.1:46437，镜像 nexusdesk-quickstart:x4-release-1797144367475（前一轮 bi-recheck-1213-1797140070257），迁移 0101_menu_access |
| 模拟业务服务 | http://127.0.0.1:46438/health |
| 工作区 | 全部固定在 Default；新计划将工作区切换/跨区对照排除 |
| 演示账号 | 本地 Quickstart 管理员；补测身份 O/P/V/T 另建本地账号，批次 UAT-RERUN-1213 |
| 受保护项目 | nexusdesk-qa-retain-authz-20261212-r01 及其两个数据卷未触碰 |
| 知识演示种子 | AGENT_SEED_KNOWLEDGE_RUNTIME_DEMO=true，编排与 Phase3 关闭 |

## 补测摘要

本轮按最新计划对原报告的“部分通过 / 未执行 / 待环境”项补测。A5、S4、K5、K7、K8、G5a 已通过；在 x4-release 构建上，X3a 改用资源授权连接器页的验证入口完成允许／拒绝／撤拒绝三次执行（工具结果 ticket_not_found → GRANT_DENY → ticket_not_found），X4 通过“保存新草稿 → 试跑 → 发布补丁版本”完成真正的版本切换（v3→v4），旧版调用 RESOURCE_VERSION_MISMATCH、仅旧授权 SKILL_GRANT_DENY、新版本授权后工具可用、撤权后再次 SKILL_GRANT_DENY，重复发布按“此草稿已发布”拦截。二者均记为通过。按最新计划「X3 仅考核 X3a、G5 仅考核 G5a，暂跳分项单列且不计入通过率分母与验收门槛」，X3、G5 随已通过的 X3a、G5a 记为通过，不再记部分通过；X3b、G5b 等 9 个分项标记为“待功能实现（暂跳）”，G3 整项暂跳。汇总为 32 个主编号中 31 项通过、1 项暂跳，另有菜单专项 12 项全部通过。

**菜单页面权限专项补测**　针对最新计划新增的「系统管理 → 授权管理 → 资源授权 → 菜单页面」12 项检查（A3.1、A3.2、A5.1–A5.7、A6.1、A6.2、X5.1）重新发起一次完整测试，12 项全部通过，新增 28 张截图。此前报告与本轮补测只覆盖了 A3/A5/A6/X5 的菜单规则 CRUD，未对菜单页面本身发起判定与验证呼叫；本轮补上菜单树搜索与窄屏下拉框、主体校验、默认判定与来源标签、拒绝优先与反向冲突、筛选与撤销确认、管理员恢复入口、短期规则到期前后、交班退役角色，并逐项由目标账号刷新本人验证、实际打开页面。共记录 254 次接口呼叫（140 次由页面 UI 发起），其中 `/authorization/workspace/menu-access` 93 次、`/authorization/workspace/menus` 11 次。逐条呼叫与断言明细见下方「菜单页面模块的实际测试呼叫」。

| 用例 | 状态 | 截图数 | 执行摘要 |
|---|---|---|---|
| A1 | 通过 | 8 | V 以 只读查看 身份登录，落地 /overview |
| A2 | 通过 | 4 | 三种平台角色权限矩阵可见；新建业务角色仅分配 O，成员侧与角色侧归属一致 |
| A3 | 通过 | 5 | 四个资源页签、筛选、详情与中心快捷入口可进入；工作区仅 Default，B 工作区待环境 |
| A4 | 通过 | 8 | T 会话可查看/撤销；停用后 enabled=false，随后启用；其他账号未改动 |
| A5 | 通过 | 12 | 业务角色菜单允许 38622aee-2461-47e8-ba2a-434ccb36c3c7 保留供 X5 使用 |
| A6 | 通过 | 2 | 临时成员 T 菜单拒绝规则到期时间 2026-12-13T04:54:33.838Z；到期前/后规则状态 {"items":[{"id":"cc2960bd-46ee-4976-9727-7e8f56734be6","subject_type":"USER","subject_id":"73dde926-ac55-4fe0-b1d0-22ae61b19ac5","resource_type":"MENU","resource_id":"menu:knowledg →… |
| C1 | 通过 | 2 | 连接器 UAT-1213-A 订单查询连接器 含 GET /orders 必填 order_no；V 无新增/发布按钮（页面文本含“新增能力”：false） |
| C2 | 通过 | 1 | 已知订单 PO20261110001 状态 已发货 / 金额 ¥299；未知订单 HTTP 404 订单不存在: PO-DOES-NOT-EXIST；缺参 HTTP 422 |
| C3 | 通过 | 2 | 发布 HTTP 200 / 二次发布 200；版本记录 {"items":[{"tool_id":"6c45071f-1980-4e9a-840b-8df49cf30033","version":6,"spec":{"url":"http://mock-business:8010/orders","name":"order_lookup","effect":"read","method":"GET","heade… |
| C4 | 通过 | 1 | 导出 HTTP 200；无效导入预览 422；副本 201；停用 200 / 启用 200 |
| G3 | 待功能实现（暂跳） | 1 | 当前实例仅 Default 工作区；页面未见组织目录/治理审批/封存报表/已发布服务应用入口；API 探测 {"/authorization/governance/grants":404,"/authorization/governance/audit":404,"/authorization/governance/alerts":404} |
| G5 | 通过 | 4 | 按计划仅考核 G5a：助手 17 项，已发布 17 项；O 可见并选择，会话 201 id=57fab6fb-093e-4660-844c-ebb895a75261；V 页面文本无发起入口=true；旧版尝试 409 |
| G5a | 通过 | 4 | 助手 17 项，已发布 17 项；O 可见并选择，会话 201 id=57fab6fb-093e-4660-844c-ebb895a75261；V 页面文本无发起入口=true；旧版尝试 409 |
| K1 | 通过 | 2 | 目录导入 3 份文本，库中文档 3 件：standard-spring-return.md、faq-spring-return.md、exception-spring-return.md |
| K2 | 通过 | 5 | 发布完成；受保护库不通过旧版 versions 接口暴露版本，以发布操作截图与检索结果为准 |
| K3 | 通过 | 4 | O 检索命中 2 条，P 命中 0 条；O 结果标记 standard-spring-return.md、faq-spring-return.md |
| K4 | 通过 | 1 | 库阅读允许 / 例外件阅读拒绝 HTTP 201/201 |
| K5 | 通过 | 4 | 同一文档 1dd9130c-b593-4c8b-accb-fd2e4ec529dc 关联两库=true，保护 204/204；A允许/B拒绝读取 200/404；两库允许 200/200；文档拒绝 404/404；撤拒绝 200/200 |
| K6 | 通过 | 2 | 预置向量演示库 Authorization demo: vector policy 可打开并查看查询示例（演示数据不作为自建数据证据） |
| K7 | 通过 | 4 | 上传 202/202；发布 202/202；已发布文档 0→2；换货词命中 0→0→1；统计 total=3/hit=1 |
| K8 | 通过 | 5 | 副本 201；原库文件共享=true；解链 200 后原文件保留=true；删除副本 204；空目录删除 204；引用文件查询 200；删除预检 200；非空目录删除 0 |
| S1 | 通过 | 2 | 草稿 UAT-1213-A 工单查询技能 创建并可定位；目录筛选可见，key=skill-ab35d526 |
| S2 | 通过 | 1 | 离线试跑 HTTP 201，发布准备 HTTP 200，发布 HTTP 200，版本数 2 |
| S3 | 通过 | 1 | 员工 UAT-1213-A 售后值班员工 创建/发布 HTTP 200/200，配套模型 UAT-1213-A demo 方案 |
| S4 | 通过 | 6 | v1 发布 200；两窗口同修订保存 200/409，冲突：{"detail":"skill_revision_conflict"}；重载后试跑 201，v2 发布 200；回滚 200，版本数 3，最新 v3… |
| S5 | 通过 | 1 | 无效包导入返回 HTTP 415 并给出原因 |
| X1 | 通过 | 2 | P 会话 7d57ff01-c00d-4598-8fb8-bb9fcc40fad4 提问返回 HTTP 202；会话详情答复片段 [{"seq":175,"id":"79ef5710-d55a-4091-a75b-463859e6f35b","conversation_id":"7d57ff01-c00d-4598-8fb8-bb9fcc40fad4","role":"user","content":"春季退货政策是什么？标准订单多少天？","run_id":"bc118c1… |
| X2 | 通过 | 1 | 工单样本 AS20261110001（平台样本 TK-P4-MRG001），模拟业务返回 HTTP 200：{"code":0,"message":"ok","data":{"ticket_no":"AS20261110001","order_no":"PO20261110001","status":"处理中","reason":"尺码不合适… |
| X3 | 通过 | 9 | 按计划仅考核 X3a：验证入口三次执行 25847327/92738b7c/655c7a3a，工具结果 ticket_not_found→GRANT_DENY→ticket_not_found；个人拒绝 201、撤销 204；知识检索对照 200 命中 1 条 |
| X3a | 通过 | 9 | 验证入口三次执行 25847327/92738b7c/655c7a3a，工具结果 ticket_not_found→GRANT_DENY→ticket_not_found；个人拒绝 201、撤销 204；知识检索对照 200 命中 1 条 |
| X4 | 通过 | 14 | 受审查 Skill v3(b0dd3c72) → v4(37e5670b) 发布标识不同；重复发布 409/409 skill_draft_already_published（此草稿已发布）；新草稿修订 3→4，试跑 201；旧版调用 409 RESOURCE_VERSION_MISMATCH；仅旧授权新版本 SKILL_GRANT_DENY；新版本授权 201 后工具 ticket_not_found；撤权 204 后 SKILL_GRANT_DENY… |
| X5 | 通过 | 2 | 测试业务角色退役 HTTP 204 |

### 暂跳项

| 用例 | 状态 | 说明 |
|---|---|---|
| G1 | 待功能实现（暂跳） | 按 2026-12-13 新计划排除，不计入本轮通过率与验收门槛 |
| G2 | 待功能实现（暂跳） | 按 2026-12-13 新计划排除，不计入本轮通过率与验收门槛 |
| G3a | 待功能实现（暂跳） | 按 2026-12-13 新计划排除，不计入本轮通过率与验收门槛 |
| G3b | 待功能实现（暂跳） | 按 2026-12-13 新计划排除，不计入本轮通过率与验收门槛 |
| G3c | 待功能实现（暂跳） | 按 2026-12-13 新计划排除，不计入本轮通过率与验收门槛 |
| G4 | 待功能实现（暂跳） | 按 2026-12-13 新计划排除，不计入本轮通过率与验收门槛 |
| G5b | 待功能实现（暂跳） | 按 2026-12-13 新计划排除，不计入本轮通过率与验收门槛 |
| G6 | 待功能实现（暂跳） | 按 2026-12-13 新计划排除，不计入本轮通过率与验收门槛 |
| X3b | 待功能实现（暂跳） | 按 2026-12-13 新计划排除，不计入本轮通过率与验收门槛 |

说明：状态按同一用例最近一次补测结果取最新值，补测优先于原测；X3 仅考核 X3a、G5 仅考核 G5a、G3 整项暂跳，父用例汇总状态直接取被考核子项的最新结果（X3a、G5a 均通过，故 X3、G5 记为通过），X3b、G5b 等暂跳分项不参与分母，不产生“部分通过”。截图相对本报告路径存放；“原测/补测”分别指首次执行与 46437 修复后补测。补测在 46437 共享实例上新建了 UAT-RERUN-1213 身份、角色、知识库与授权规则；X4 为验证换版在共享受审查工单查询 Skill 上连续发布了补丁版本（现为 v4），并留下验证入口的执行记录，未做恢复性清理以便复核证据；如需恢复基线，可按台账逆序撤销这些对象。

**验收结论：验收通过** · 验收人 **JackChow** · 2026-12-13 · 门槛核对、遗留与签字详见文末「验收结论」。

---

# 售后服务业务集成测试计划

> 已补测部分步骤 · 2026-12-13 · 依据本地工作树（基线 778510b，含未提交变更）。[English](business-integration-plan.md)

用一笔售后咨询贯穿全程。资料员发布退货政策，主管给当班客服授权，客服查政策、核对订单和工单，交班后复查旧入口。每个正例都要记下实际返回的业务值；每次拒绝都用仍有权的账号或对象做对照。

## 开测单与数据台账

入口 [本地验收台](https://127.0.0.1:46437)。登记日期、实际应用版本、租户、业务、会话工作区和页面显示的授权能力。既有实例使用受保护知识演示与直接员工对话。保持当前设置。本阶段所有业务操作固定在 Default（default）。工作区创建、切换和跨工作区对照均在本轮范围外，无需登记为待环境。用同一工作区的不同成员、业务角色、库、文档和会话做权限对照。

同一测试员可用独立浏览器配置分别登录：主管 M（管理员）；客服 O、P（均为操作员，仅 O 入组）；观察员 V（只读）。成员生命周期另用临时账号 T。给本轮对象加同一批次前缀，例如 UAT-1213-A。先拍下已有角色、规则、当前发布版本与成员关系。所有拒绝测试先盘点个人、平台角色、业务角色和文档规则，避开已有同效允许；保留共享演示账号、授权与发布记录。

准备两份文本文件，均含“春季退货”。标准件写“普通订单可在14天内申请，凭证 STD-14-A”；例外件写“主管复核凭证 EXC-90-B”。另备未保护 FAQ、同一标准件的第二个关联库、一个无引用草稿。外部订单样本 PO20261110001；工单使用本轮客服会话创建或预置且可核对的工单，记下会话、工单号和实际状态。订单号与工单号分别使用。

**本轮执行范围**　38 个执行项中，29 项纳入本轮，9 项标记为“待功能实现（暂跳）”：X3b、G1、G2、G3a、G3b、G3c、G4、G5b、G6。原待环境项中继续执行 K8、X3a、G5a。此标记表示当前 Default 业务流程暂不具备完整执行条件，具体恢复条件见下表。

推荐顺序：A1–A3 建人建组 → K1–K2 建库、预先完成 K5 双库关联，再做 K3–K6 → K7、K8 维护未保护库 → C1–C3 建连接器 → S1–S3 建 Skill 与员工 → X1、X2、X3a、X4 验证值班权限 → A5 验证菜单 → X5 交班 → 执行 G5a 及其余未标记暂跳的用例。以下每行独立登记；撤权、回滚、停用等试验之间先恢复该行所需初态。

## 2026-12-13 补测顺序与判定

原始执行见[业务测试报告](business-integration-report.zh-CN.md)。以下为本地工作树的补测说明。自动化使用独立 PostgreSQL 和测试身份，保留原报告中的浏览器结论。每次失败保留页面提示、失败步骤、实际主体和发布版本，接口复核另记脱敏错误码。

| 用例 | 数据准备与操作修订 | 复核依据 | 测试截图 |
|---|---|---|---|
| A5 | 在 X5 退役前执行。用下拉框选本工作区的活动业务角色，确认成员归属。依次添加平台允许、个人拒绝、业务允许。若已退役，另建临时角色并重新分配。 | 角色名代替角色标识可复现 422，已退役的有效标识返回 400。原报告缺请求和错误详情，无法确定原 422 字段。撤个人拒绝后核对两种允许来源，再撤平台允许确认业务角色独立生效。 | 通过<br>![A5 截图](business-integration-evidence/screenshots/R-A5-role-active.png)<br>![A5 截图](business-integration-evidence/screenshots/R-A5-three-rules.png)<br>![A5 截图](business-integration-evidence/screenshots/R-A5-O-knowledge.png)<br>![A5 截图](business-integration-evidence/screenshots/R-A5-P-knowledge.png)<br>![A5 截图](business-integration-evidence/screenshots/R-A5-personal-revoked.png)<br>![A5 截图](business-integration-evidence/screenshots/R-A5-business-only.png) |
| S4 | 副本有独立历史。先在同一副本保存、试跑并发布第一版。两个窗口编辑同一修订，首次保存后核对另一窗口的冲突。重载最新草稿，再试跑至通过，确认发布准备就绪，发布第二版。 | 旧修订发布可返回 409，发布准备未满足也可返回 409。仅一版时回滚到当前版返回 404。先确认历史有两版，再从第二版回滚到第一版，第三版快照应与第一版相同。原始错误原因待核实。 | 通过<br>![S4 截图](business-integration-evidence/screenshots/R-S4-draft-v1.png)<br>![S4 截图](business-integration-evidence/screenshots/R-S4-published-v1.png)<br>![S4 截图](business-integration-evidence/screenshots/R-S4-window2-conflict.png)<br>![S4 截图](business-integration-evidence/screenshots/R-S4-two-versions.png)<br>![S4 截图](business-integration-evidence/screenshots/R-S4-rollback-v3.png)<br>![S4 截图](business-integration-evidence/screenshots/S4-versions.png) |
| K5 | 在启用保护之前，将同一原文件关联至两个库，核对文档标识相同；两库都启用保护后再测。 | 先允许 A 库、拒绝 B 库；再让两库均可读，追加文档拒绝，两条路径均不可读；撤文档拒绝后均恢复。这里 A/B 均为同一工作区的库。 | 通过<br>![K5 截图](business-integration-evidence/screenshots/R-K5-both-linked.png)<br>![K5 截图](business-integration-evidence/screenshots/R-K5-rules-final.png)<br>![K5 截图](business-integration-evidence/screenshots/R-K5-read-d32763.png)<br>![K5 截图](business-integration-evidence/screenshots/R-K5-read-e3e776.png) |
| K7 | 用独立未保护库先发布退货文件，再上传换货文件；用仅新文件包含的词查两次，中间执行第二次发布并等待完成。 | 前后已发布文档数 1→2，换货命中 0→1。核对命中文档自己的发布版本和分片。按当天与本库筛选，隔离样本两次查询一次命中。 | 通过<br>![K7 截图](business-integration-evidence/screenshots/R-K7-library-empty.png)<br>![K7 截图](business-integration-evidence/screenshots/R-K7-after-first-publish.png)<br>![K7 截图](business-integration-evidence/screenshots/R-K7-after-second-publish.png)<br>![K7 截图](business-integration-evidence/screenshots/R-K7-analytics.png) |
| X4 | 在 X5 前执行。父连接器尚未纳管时可直接验证，已纳管时确保父允许。先核实有权员工能调用指定版本和工具，单独撤销再恢复 USE。换版后先试旧授权，再给新版本授权。 | X2 的模拟订单售后查询不能证明平台 Skill 已调用。用员工执行记录核对旧版失效、当前版授权后执行、撤销后无新增调用。知识撤权可独立用同会话中性追问验证。 | 通过<br>![X4 截图](business-integration-evidence/screenshots/R2-X4-v1-baseline.png)<br>![X4 截图](business-integration-evidence/screenshots/R2-X4-draft-already-published.png)<br>![X4 截图](business-integration-evidence/screenshots/R2-X4-new-draft.png)<br>![X4 截图](business-integration-evidence/screenshots/R2-X4-v2-published.png)<br>![X4 截图](business-integration-evidence/screenshots/R2-X4-old-version-only.png)<br>![X4 截图](business-integration-evidence/screenshots/R2-X4-current-version-granted.png) |

**补测记录**　2026-12-13，独立 PostgreSQL 上核心回归 15 项、扩展回归 40 项通过。覆盖菜单主体与优先级、草稿冲突与回滚、双库来源、换货发布与统计、Skill 换版撤权、会话撤权，以及下表关联能力。员工执行使用受控模型与工具替身。自动化计数与业务用例分别统计。

本地 46437 镜像 `bi-recheck-1213-1797140070257`，迁移 `0101_menu_access`。管理员实测 Default 单工作区，菜单 21 项。临时空业务角色新增知识库菜单允许 201、撤销 204、退役 204。治理能力与告警均返回 404，助手列表返回 17 项。以上只覆盖对应步骤，原 46427 实例的浏览器结论仍按原报告记录。

### 最新补测后的操作修订 · 2026-12-13

- **X3a** 在资源授权的连接器页使用内置工单工具的验证入口。选择配备该工具的已发布员工和有权访问的会话，提交后刷新执行记录至结束。分别记录允许、拒绝、撤拒绝三次执行编号和实际工具结果。若拒绝和恢复均返回同样的“找不到页面”，该证据不足，须从验证入口重试。
- **X4** 在隔离测试数据上，先记录受审查工单查询 Skill 的版本和授权。修改说明性执行指令并保存，保留工单号参数、输出和工具依赖。确认草稿修订已增加，重新试跑通过，再发布补丁版本。核对新旧发布标识确实不同。旧版本调用应失效；只持旧授权时，新版本也应拒绝；为新版本单独授权后再查，最后撤权复查。重复提交原草稿时，按“此草稿已发布”提示返回编辑。
- **结果范围** 隔离自动化覆盖受审查 Skill 的换版、授权和工具调用。46437 验证了受审查草稿重复发布被拦截，并用临时 Skill 完成两版发布。共享工单查询 Skill 仍为第 1 版。原报告中的 X3、G5 按 X3a、G5a 分项统计，暂跳项独立登记。

> 报告补注（x4-release 补测）：上条“共享工单查询 Skill 仍为第 1 版”描述的是修订前隔离自动化的状态。本轮在 46437 共享实例按 X4 修订流程保存新草稿并连续发布补丁版本，当前为 v4；换版、授权与工具调用的实际执行编号与结果见 X4 行的截图和执行记录表。

### 原报告待环境项在 Default 的补测条件

| 用例 | 原因与补测方式 | 测试截图 |
|---|---|---|
| K8 | 受保护库按设计屏蔽旧复制、删除预检和库分析入口。复用 K7 的未保护库，复制后确认原文件共享、分片独立，再解除副本引用并删除副本。 | 通过<br>![K8 截图](business-integration-evidence/screenshots/R-K8-source-library.png)<br>![K8 截图](business-integration-evidence/screenshots/R-K8-copy-created.png)<br>![K8 截图](business-integration-evidence/screenshots/R-K8-copy-unlinked.png)<br>![K8 截图](business-integration-evidence/screenshots/R-K8-copy-deleted.png)<br>![K8 截图](business-integration-evidence/screenshots/K8-copy-delete-check.png) |
| X3 | X3a 可在共享 Default 用 O 的个人工具拒绝验证。X3b 在一次性测试实例的 Default 执行，首次纳管后撤销全部父允许仍会限制调用。 | 通过<br>![X3 截图](business-integration-evidence/screenshots/R2-X3a-baseline-panel.png)<br>![X3 截图](business-integration-evidence/screenshots/R2-X3a-allow-verify.png)<br>![X3 截图](business-integration-evidence/screenshots/R2-X3a-deny-panel.png)<br>![X3 截图](business-integration-evidence/screenshots/R2-X3a-deny-verify.png)<br>![X3 截图](business-integration-evidence/screenshots/R2-X3a-restored-panel.png)<br>![X3 截图](business-integration-evidence/screenshots/R2-X3a-restored-verify.png) |
| G1 | 演示配置提供目录范围，仍需同组织不同部门的有效成员数据、目录同步和调岗事件。用最新同步结果核对成员有效期及移除；单工作区足以完成。 | 待功能实现（暂跳）<br>按新计划排除，不计本轮通过率 |
| G2 | 从访问控制页的治理面板核对能力。查询和导出使用 decisions 与 decisions/export，变更使用 grants 或 knowledge 下的批量预览与确认。Quickstart 默认缺治理范围，查询、批量模式关闭。需指定范围、查询及提交能力和第二管理员。 | 待功能实现（暂跳）<br>按新计划排除，不计本轮通过率 |
| G3 | 策略比较需模拟能力，告警读取需治理查询权限和同范围告警记录；委派需要具备基础权限的非管理员账号。比较、告警和委派分别记录。 | 待功能实现（暂跳）<br>![G3 截图](business-integration-evidence/screenshots/G-access-page.png) |
| G4 | 应急功能默认关闭。需专用演练环境接入可信二次验证、执行及复核服务，并准备独立申请、批准和复核身份。 | 待功能实现（暂跳）<br>按新计划排除，不计本轮通过率 |
| G5 | G5a 验证助手，G5b 验证应用。演示已配置助手范围，可用已发布员工测试。体验页另需启用指定范围和应用、有效发布版本、应用及页签双授权。 | 通过<br>![G5 截图](business-integration-evidence/screenshots/R-G5a-assistant-catalog.png)<br>![G5 截图](business-integration-evidence/screenshots/R-G5a-O-employees.png)<br>![G5 截图](business-integration-evidence/screenshots/R-G5a-V-employees.png)<br>![G5 截图](business-integration-evidence/screenshots/R-G5a-O-conversation.png) |
| G6 | 需指定统计范围与封存日期、完整状态分组快照及查询权。分别准备合规日和含 3 条小组的受限日，按日切换演练配置并核对总数和明细。 | 待功能实现（暂跳）<br>按新计划排除，不计本轮通过率 |

## 授权管理 · 人员、角色与页面

| 编号 | 操作（按顺序） | 通过判据 | 测试截图 |
|---|---|---|---|
| A1 | M 在成员管理邀请 O、P、V；重试同一登录名。按名称、平台角色、启用状态查成员并打开详情。 | 仅一条对应身份；详情和筛选一致，各账号能以指定身份登录。 | 通过<br>![A1 截图](business-integration-evidence/screenshots/A1-login-V.png)<br>![A1 截图](business-integration-evidence/screenshots/A1-login-P.png)<br>![A1 截图](business-integration-evidence/screenshots/A1-login-O.png)<br>![A1 截图](business-integration-evidence/screenshots/A1-filter-name.png)<br>![A1 截图](business-integration-evidence/screenshots/A1-member-detail.png)<br>![A1 截图](business-integration-evidence/screenshots/A1-invited-members.png) |
| A2 | M 在角色与权限查看三种平台角色及权限；新建“退货一线”业务角色，只分配 O。分别从成员侧与角色侧核对，再重命名。 | 新角色初始无资源规则；两侧显示相同归属，新名称保留原成员与平台角色。 | 通过<br>![A2 截图](business-integration-evidence/screenshots/A2-platform-roles.png)<br>![A2 截图](business-integration-evidence/screenshots/A2-role-created.png)<br>![A2 截图](business-integration-evidence/screenshots/A2-role-assign-O.png)<br>![A2 截图](business-integration-evidence/screenshots/A2-member-side-role.png) |
| A3 | M 从 O、业务角色、平台角色分别进入资源授权。切换四个页签，按主体和状态筛选，查看详情，打开三个中心快捷入口。返回后从 P 的成员详情重新进入。 | 全程在 Default。首次进入均对应所选主体，规则目标和版本可辨。快捷入口在新页打开，原筛选保留。从 P 进入时不沿用 O 的个人规则筛选。 | 通过<br>![A3 截图](business-integration-evidence/screenshots/A3-tab-知识库.png)<br>![A3 截图](business-integration-evidence/screenshots/A3-tab-Skill.png)<br>![A3 截图](business-integration-evidence/screenshots/A3-tab-连接器.png)<br>![A3 截图](business-integration-evidence/screenshots/A3-tab-菜单页面.png)<br>![A3 截图](business-integration-evidence/screenshots/A3-quick-link.png) |
| A4 | 编辑 T 的资料和平台角色；重置本地密码、用新密码登录；查看并撤销该会话；再登录，停用、启用 T。 | 资料刷新后保留；旧密码失效，已撤会话不能继续；停用时无法登录，启用后按现角色工作。其他账号正常。 | 通过<br>![A4 截图](business-integration-evidence/screenshots/A4-session-list.png)<br>![A4 截图](business-integration-evidence/screenshots/A4-session-revoked.png)<br>![A4 截图](business-integration-evidence/screenshots/A4-disabled.png)<br>![A4 截图](business-integration-evidence/screenshots/A4-enabled.png)<br>![A4 截图](business-integration-evidence/screenshots/A4-new-password-login.png)<br>![A4 截图](business-integration-evidence/screenshots/A4-manage-T.png) |
| A5 | 对知识库页面分别配置平台角色允许、O 个人拒绝、业务角色允许；O 与 P 对照侧栏、全局搜索、中心快捷入口、收藏地址和菜单验证。撤销个人拒绝再刷新。 | O 所有入口受限，P 可进；验证显示命中来源。撤销后 O 恢复。允许 V 打开页面仍不能执行管理员维护。管理员保留授权管理恢复入口。 | 通过<br>![A5 截图](business-integration-evidence/screenshots/R-A5-role-active.png)<br>![A5 截图](business-integration-evidence/screenshots/R-A5-three-rules.png)<br>![A5 截图](business-integration-evidence/screenshots/R-A5-O-knowledge.png)<br>![A5 截图](business-integration-evidence/screenshots/R-A5-P-knowledge.png)<br>![A5 截图](business-integration-evidence/screenshots/R-A5-personal-revoked.png)<br>![A5 截图](business-integration-evidence/screenshots/R-A5-business-only.png) |
| A6 | 给临时成员添加带截止时间的菜单规则；于截止前后刷新同一会话，查历史并撤销另一条活动规则。对已安排生效的规则检查开始前后结果（环境具备时）。 | 状态、时间、主体准确；过期或撤销后按剩余规则或页面默认值判定，记录可追溯。 | 通过<br>![A6 截图](business-integration-evidence/screenshots/A6-expiring-rule.png)<br>![A6 截图](business-integration-evidence/screenshots/A6-expired-rule.png) |

### 菜单页面权限专项检查

入口为「系统管理 → 授权管理 → 资源授权 → 菜单页面」。在 Default 执行，沿用 M、O、P、V、T，管理员恢复另备临时管理员。先记录各账号的默认结果、既有授权和收藏地址。平台角色规则影响同角色全员，选择不会扩大已有访问范围的测试页面。A5.2–A5.4 连续执行，其余检查各自恢复初态。每次变更后由目标账号刷新本人验证并实际打开页面。

以下 12 项随 A3、A5、A6、X5 取证，沿用原 38 个执行项的统计口径。新增检查初始为未执行。逐行记录账号、页面、规则主体、预期和实际来源、实际访问结果及截图。收尾仅撤销本轮规则，复查对照账号。

| 检查编号 | 业务操作 | 通过判据 | 执行结果与截图 |
|---|---|---|---|
| A3.1 | 在菜单树搜索“知识库”，清空后搜索不存在的名称；展开资源中心，依次选知识库、Skill 能力库、连接器中心。在窄屏用下拉框重复选择。 | 搜索结果与名称对应，无结果时可清空恢复。分组只能展开，选中具体页面后标题、规则和新增授权目标一致。 | 通过<br>![菜单专项](business-integration-evidence/screenshots/M-A3.1-search-knowledge.png)<br>![菜单专项](business-integration-evidence/screenshots/M-A3.1-search-empty.png)<br>![菜单专项](business-integration-evidence/screenshots/M-A3.1-tree-and-drawer.png) |
| A3.2 | M 新增授权时不选主体尝试保存。再依次切换成员、平台角色、业务角色，检查候选并取消。 | 缺主体不能保存；切换类型清空旧选择。停用或待分配成员、已退役角色不可选。取消后规则数不变。 | 通过<br>![菜单专项](business-integration-evidence/screenshots/M-A3.2-missing-subject.png)<br>![菜单专项](business-integration-evidence/screenshots/M-A3.2-subject-candidates.png) |
| A5.1 | 选无匹配规则的页面。O 和 P 分别验证知识库、系统设置和插件与扩展，M 对照。 | 具备页面前置条件时，知识库默认允许；系统设置、插件与扩展默认仅管理员允许。核对来源为默认规则，记录任何已有显式规则。 | 通过<br>![菜单专项](business-integration-evidence/screenshots/M-A5.1-O-default-deny.png)<br>![菜单专项](business-integration-evidence/screenshots/M-A5.1-P-default-allow.png) |
| A5.2 | M 给知识库加操作员允许、O 个人拒绝和退货一线允许。O、P 刷新本人验证。M 在管理页按 O 筛选后也点验证。 | O 拒绝且来源为成员；P 允许且来源为平台角色。M 看到本人结果。O、P 仅能验证本人，不能新增或撤销规则。 | 通过<br>![菜单专项](business-integration-evidence/screenshots/M-A5.2-three-rules.png)<br>![菜单专项](business-integration-evidence/screenshots/M-A5.2-O-verify.png)<br>![菜单专项](business-integration-evidence/screenshots/M-A5.2-P-verify.png) |
| A5.3 | 保持 A5.2。O 对照侧栏、全局搜索、收藏的知识库列表及详情链接、新标签页和浏览器后退。P 打开同一列表。另用临时管理员个人拒绝核对资源授权中的中心快捷入口。 | O 无可用入口，直达页不展示受限内容；P 可进入列表。被拒的管理员看不到知识库快捷入口，仍能进入授权管理撤销本次拒绝。 | 通过<br>![菜单专项](business-integration-evidence/screenshots/M-A5.3-O-direct-denied.png)<br>![菜单专项](business-integration-evidence/screenshots/M-A5.3-P-direct-allowed.png)<br>![菜单专项](business-integration-evidence/screenshots/M-A5.3-temp-admin-quicklinks.png) |
| A5.4 | 沿用 A5.2，按主体、状态筛选并打开详情。先取消撤销 O 的拒绝，再确认撤销；最后撤本轮平台允许。 | 取消后拒绝仍生效。确认后 O 允许并显示两类角色来源；撤平台允许后只剩业务角色来源，P 回到默认。已撤规则可查且无法再次撤销。 | 通过<br>![菜单专项](business-integration-evidence/screenshots/M-A5.4-filter-and-details.png)<br>![菜单专项](business-integration-evidence/screenshots/M-A5.4-deny-revoked.png)<br>![菜单专项](business-integration-evidence/screenshots/M-A5.4-platform-revoked.png) |
| A5.5 | 在独立测试账号组验证反向冲突。给业务角色拒绝连接器中心，再给 O 个人允许。撤业务拒绝后复查。 | 两条同时有效时 O 仍拒绝，来源为业务角色；撤拒绝后来源变为成员允许。P 及 O 的知识库、Skill 入口保持各自基线。 | 通过<br>![菜单专项](business-integration-evidence/screenshots/M-A5.5-reverse-conflict.png) |
| A5.6 | 给 V 允许知识库页面，使用 K3 的未获授权文档验证检索、原文与下载；检查建库和发布操作。再给 V 允许连接器中心，检查编辑和发布。 | 页面可进入时仍拿不到受限内容，V 不能完成管理员维护。撤菜单规则后各资源原有授权不变。 | 通过<br>![菜单专项](business-integration-evidence/screenshots/M-A5.6-V-page-allowed.png)<br>![菜单专项](business-integration-evidence/screenshots/M-A5.6-V-no-maintenance.png) |
| A5.7 | M 仅对临时管理员个人拒绝“授权管理”和另一个原可访问页面。该管理员刷新，打开授权管理并撤销两条测试规则。 | 授权管理可进入并显示管理员恢复来源；另一页受限。撤销后另一页恢复，其他账号不受影响。 | 通过<br>![菜单专项](business-integration-evidence/screenshots/M-A5.7-recovery-entry.png) |
| A6.1 | 给 T 添加短期知识库拒绝并记录截止时间。截止前后在同一登录会话刷新验证、重新打开收藏并查看规则状态。 | 截止前拒绝，截止后按剩余规则或默认判定。历史显示已过期，区别于主动撤销；页面和验证结论一致。 | 通过<br>![菜单专项](business-integration-evidence/screenshots/M-A6.1-before-expiry.png)<br>![菜单专项](business-integration-evidence/screenshots/M-A6.1-after-expiry.png) |
| A6.2 | 给 T 新增规则时选择已过去的截止时间并尝试保存，再改未来时间保存。刷新后按主体查规则，撤销有效记录。 | 无效日期不可选或提交受阻，不产生有效授权。修正后仅一条新规则生效，撤销后恢复基线。 | 通过<br>![菜单专项](business-integration-evidence/screenshots/M-A6.2-past-date-attempt.png) |
| X5.1 | 用仅 O 加入的临时业务角色拒绝默认可用的 Skill 页面。移除 O、重加 O、退役角色，每步由 O 和 P 刷新验证并直达该页。 | O 依次拒绝、允许、拒绝、允许；来源在业务角色拒绝与默认允许之间切换。P 全程保持默认，退役角色不可再选。 | 通过<br>![菜单专项](business-integration-evidence/screenshots/M-X5.1-deny.png)<br>![菜单专项](business-integration-evidence/screenshots/M-X5.1-restored.png)<br>![菜单专项](business-integration-evidence/screenshots/M-X5.1-retired-not-selectable.png) |

### 菜单页面模块的实际测试呼叫（2026-12-13 补测）

本模块共记录 254 次接口呼叫，其中 140 次由「系统管理 → 授权管理 → 资源授权 → 菜单页面」及验证抽屉直接发起，114 次为判定复核。逐条记录（账号、时间、方法、路径、HTTP 状态）见 [menu-module-calls.json](business-integration-evidence/menu-module-calls.json)，12 项断言明细见 [menu-module-results.json](business-integration-evidence/menu-module-results.json)。

| 接口路径 | 呼叫总数 | 页面 UI 发起 | 判定复核 |
|---|---|---|---|
| `/authorization/workspace/menu-access` | 93 | 45 | 48 |
| `/members` | 33 | 32 | 1 |
| `/authorization/workspace/grants` | 31 | 20 | 11 |
| `/authorization/grants` | 14 | 0 | 14 |
| `/authorization/workspace/roles` | 13 | 10 | 3 |
| `/authorization/workspace/menus` | 11 | 9 | 2 |
| `/authorization/workspace/roles/1b9ea6f5-3af6-4485-bcee-967da204053a/members/15b2e933-7836-4403-9efd-32dfe33108c1` | 3 | 0 | 3 |
| `/authorization/grants/8a960749-d589-4490-a686-a8eb9617e27d` | 2 | 1 | 1 |
| `/authorization/grants/cd758665-b4a9-44da-8f18-25925f8f768e` | 2 | 0 | 2 |
| `/authorization/grants/197ff781-3f09-4737-be9e-6326a62cfdcb` | 2 | 0 | 2 |
| `/authorization/grants/9e82c12e-38d0-486d-9bd5-77e55a3e2df0` | 2 | 0 | 2 |
| `/authorization/grants/4a3a7b20-8be1-4517-8af2-5ad8816d56c3` | 2 | 0 | 2 |

说明：菜单判定 `/authorization/workspace/menu-access` 共 93 次（本人验证入口），管理员菜单目录 `/authorization/workspace/menus` 共 11 次，规则清单 `/authorization/workspace/grants` 共 31 次；非管理员访问管理员目录接口返回 403，见 A5.2 行。收尾仅撤销本轮规则，恢复 A5 保留的业务角色菜单允许，并复查 O/P/V/T 对照账号。


## 知识库中心 · 从文件到已发布答案

| 编号 | 操作（按顺序） | 通过判据 | 测试截图 |
|---|---|---|---|
| K1 | M 在文档中心建目录、上传两份文本，重传相同文件，改目录名并移动文件，搜索文件并查看引用。 | 名称、位置、大小可核对；相同内容复用或提示重复；移动后仍能找到同一文件。 | 通过<br>![K1 截图](business-integration-evidence/screenshots/K1-import-files.png)<br>![K1 截图](business-integration-evidence/screenshots/K1-documents.png) |
| K2 | 建关键词库“退货手册”；从导入向导关联两件，指定分片设置；查处理任务、文档与工作分片，发布并等索引任务完成，记版本。 | 两件解析完成；发布版本含各自标记，检索测试命中共同词；解析成功与可检索发布时间分别留证。 | 通过<br>![K2 截图](business-integration-evidence/screenshots/K2-publish.png)<br>![K2 截图](business-integration-evidence/screenshots/K2-create-basic.png)<br>![K2 截图](business-integration-evidence/screenshots/K2-create-process.png)<br>![K2 截图](business-integration-evidence/screenshots/K2-create-access.png)<br>![K2 截图](business-integration-evidence/screenshots/K2-create-confirm.png) |
| K3 | 在详情的权限管理启用保护；M 在资源授权按库名选中该库，只给“退货一线”库检索允许，给例外件检索拒绝。O、P 用同一词检索，O 尝试打开标准件。 | O 仅获标准摘要；P 无受保护结果；此时 O 无其他阅读授权时打不开原文。 | 通过<br>![K3 截图](business-integration-evidence/screenshots/K3-search-O.png)<br>![K3 截图](business-integration-evidence/screenshots/K3-search-P.png)<br>![K3 截图](business-integration-evidence/screenshots/K3-grants-ui.png)<br>![K3 截图](business-integration-evidence/screenshots/K3-enrolled.png) |
| K4 | 增加库阅读允许和例外件阅读拒绝。O 打开标准件原文、预览和下载；对例外件重试。撤销唯一库阅读允许后重开标准件旧链接，再搜共同词，最后恢复阅读。 | 标准件原文由可读变不可读；搜索仍有标准摘要；例外件从未显示正文或下载内容。 | 通过<br>![K4 截图](business-integration-evidence/screenshots/K4-read-grants.png) |
| K5 | 确认已预先关联标准件的两个库均已启用保护。允许 O 从第一个库阅读，拒绝第二库；分别走两条来源路径。两库均允许后，追加文档级阅读拒绝。 | 先仅第一条路径可读；文档拒绝生效后两条均不可读。解除拒绝后恢复两条已授权路径。 | 通过<br>![K5 截图](business-integration-evidence/screenshots/R-K5-both-linked.png)<br>![K5 截图](business-integration-evidence/screenshots/R-K5-rules-final.png)<br>![K5 截图](business-integration-evidence/screenshots/R-K5-read-d32763.png)<br>![K5 截图](business-integration-evidence/screenshots/R-K5-read-e3e776.png) |
| K6 | 用未保护 FAQ 对照；用预置向量演示库分别选向量、混合方式检索受限标记（首条结果），并以无权成员复查。 | FAQ 保持原可见性；获准者首条是允许的 15 天政策，结果无 VECTOR-RESTRICTED；无权者无结果。 | 通过<br>![K6 截图](business-integration-evidence/screenshots/K6-demo-library.png)<br>![K6 截图](business-integration-evidence/screenshots/K6-demo-query.png) |
| K7 | 在独立库补入“换货期21天”文件；发布前后对照检索、工作/已发布分片、版本和处理任务；在知识分析按日期查看本轮检索。 | 新条款只随成功发布进入检索；版本、来源、任务对应；分析日期包含本轮检索，记录同日已有流量。 | 通过<br>![K7 截图](business-integration-evidence/screenshots/R-K7-library-empty.png)<br>![K7 截图](business-integration-evidence/screenshots/R-K7-after-first-publish.png)<br>![K7 截图](business-integration-evidence/screenshots/R-K7-after-second-publish.png)<br>![K7 截图](business-integration-evidence/screenshots/R-K7-analytics.png) |
| K8 | 复制 K7 已发布的未保护库，对副本解除一项文档关联；检查原库及文档中心引用，再删除无依赖副本。对仍引用的测试文件尝试删除，对空目录与非空目录分别尝试删除。 | 副本修改不影响原库；原文件保留；受保护的引用或非空目录显示阻断原因；无依赖对象可按提示清理。 | 通过<br>![K8 截图](business-integration-evidence/screenshots/R-K8-source-library.png)<br>![K8 截图](business-integration-evidence/screenshots/R-K8-copy-created.png)<br>![K8 截图](business-integration-evidence/screenshots/R-K8-copy-unlinked.png)<br>![K8 截图](business-integration-evidence/screenshots/R-K8-copy-deleted.png)<br>![K8 截图](business-integration-evidence/screenshots/K8-copy-delete-check.png) |

## 连接器中心 · 维护订单查询能力

| 编号 | 操作（按顺序） | 通过判据 | 测试截图 |
|---|---|---|---|
| C1 | M 新建本轮订单连接器，服务地址沿用本地模拟业务连接（Quickstart 内为 http://mock-business:8010）；加查询能力 GET /orders，必填文本 order_no。保存后按名称、类型和状态找回。 | 详情保留连接配置、参数和未发布状态；V 无新增、修改和发布权限。 | 通过<br>![C1 截图](business-integration-evidence/screenshots/C1-connector-detail.png)<br>![C1 截图](business-integration-evidence/screenshots/C1-viewer-no-write.png) |
| C2 | 先检查参数，再发送真实查询，分别输入 PO20261110001、不存在的订单号、缺必填值。另在临时连接中维护测试凭证，重新打开配置并检查导出。 | 已知订单号与状态可和模拟业务样本核对；未知订单显示查无数据，缺参不产生成功结果；表单、记录和导出不回显密钥。 | 通过<br>![C2 截图](business-integration-evidence/screenshots/C2-connector-api.png) |
| C3 | 检查发布差异，发布查询能力；改说明，分别核对未发布修改与历史快照，再发布。查看两个版本、引用关系和调用记录，以名称、状态和时间筛选。 | 两版说明可区分；旧版保留。引用指向实际使用者，无引用时为空；有正式调用的样本能对应其结果，调试结果单独记录。 | 通过<br>![C3 截图](business-integration-evidence/screenshots/C3-publish-preview.png)<br>![C3 截图](business-integration-evidence/screenshots/C3-versions.png) |
| C4 | 导出本轮连接定义，在新测试集预览导入并确认；用无效定义重试。复制连接器并修改副本名称。停用、启用、归档、恢复本轮能力及测试集，观察目录和调试入口。 | 预览列明可导入项或冲突；无效输入不产生可发布能力。副本独立；禁用/归档阻止调试，恢复后按实际启用状态可用。仅未发布且无引用样本可删除。 | 通过<br>![C4 截图](business-integration-evidence/screenshots/C4-catalog.png) |

## Skill 中心 · 从草稿到员工可用版本

| 编号 | 操作（按顺序） | 通过判据 | 测试截图 |
|---|---|---|---|
| S1 | M 从模板或专业模式建临时 Skill，维护名称、说明、标签、输入参数、必填项和适用依赖。以重复参数名保存，再修正，刷新并用目录筛选找回。 | 无效处可定位；修正后草稿与目录一致。V 查看时不能保存或发布。 | 通过<br>![S1 截图](business-integration-evidence/screenshots/S1-catalog-before.png)<br>![S1 截图](business-integration-evidence/screenshots/S1-skill-detail.png) |
| S2 | 在资源授权的 Skill 验证区创建受支持的工单查询草稿，进入编辑器保存。在测试工作台用有效工单号及错误输入试跑；检查发布准备项，填说明并发布，记录确切版本。 | 离线测试可验证输入契约，无真实工单查询；发布前缺项可定位，成功后当前版本和只读快照可查。 | 通过<br>![S2 截图](business-integration-evidence/screenshots/S2-readiness.png) |
| S3 | 在员工中心创建并发布配备聊天模型和内置工单查询工具的直接 ReAct 员工；回资源授权验证区选择该员工和已发布的受审查 Skill。 | 选择器提供当前可执行版本。记录员工、Skill、版本、内置工具，以及测试工单所属会话，供 X2 使用。 | 通过<br>![S3 截图](business-integration-evidence/screenshots/S3-employee.png) |
| S4 | 在独立测试 Skill 的两个编辑窗口修改同一草稿；先后保存。检查冲突并重载。发布新版、对比旧快照，按版本历史回滚并填写说明。 | 后保存者不会静默覆盖；旧快照保留；回滚形成新的当前发布记录，可查来源和说明。 | 通过<br>![S4 截图](business-integration-evidence/screenshots/R-S4-draft-v1.png)<br>![S4 截图](business-integration-evidence/screenshots/R-S4-published-v1.png)<br>![S4 截图](business-integration-evidence/screenshots/R-S4-window2-conflict.png)<br>![S4 截图](business-integration-evidence/screenshots/R-S4-two-versions.png)<br>![S4 截图](business-integration-evidence/screenshots/R-S4-rollback-v3.png)<br>![S4 截图](business-integration-evidence/screenshots/S4-versions.png) |
| S5 | 从包导入可用样例和一个不支持的文件；在目录按状态查找、复制或删除可用的无引用样本；对被引用的样本尝试删除。AI 创建按页面能力单独试用。 | 有效包生成可检查草稿；错误文件有原因；引用保护能指出依赖。AI 可用时产出可编辑草稿，未配置时有不可用提示。 | 通过<br>![S5 截图](business-integration-evidence/screenshots/S5-import-invalid.png) |

## 联合值班、交班与隔离

| 编号 | 操作（按顺序） | 通过判据 | 测试截图 |
|---|---|---|---|
| X1 | O 在有知识检索工具调用权的已发布员工会话中询问春季退货。P 问同一问题。从会话查看来源与本轮结果。若定制员工缺可用模型，用已配套的政策演示员工及其示例问题另行验证。 | O 获标准件 14 天答案，可对应允许的来源及版本；P 无受保护摘要，两者均无例外标记。演示结果单列，不能覆盖自建数据未测项。 | 通过<br>![X1 截图](business-integration-evidence/screenshots/X1-conversation-P.png)<br>![X1 截图](business-integration-evidence/screenshots/X1-conversation-O.png) |
| X2 | M 给 O 所属组授予确切 Skill 版本 USE、内置工单工具 INVOKE，并确保已纳管父连接器允许。O 选 S3 员工、传本人工单及所属会话，再查另一会话工单及未知号。 | 仅本人工单返回已核实的状态；另两笔均不披露对象详情。未知号的业务未找到与授权拒绝分开记录。 | 通过<br>![X2 截图](business-integration-evidence/screenshots/X2-ticket-lookup.png) |
| X3a | 在共享 Default 先复现 X2 成功。M 仅对 O 拒绝内置工单查询工具，再撤销该条拒绝。O 每步重查同一工单，并用 X1 已授权的知识检索作对照。 | 工单依次成功、拒绝、恢复。知识检索保持可用。核对拒绝期间无成功工单调用。 | 通过<br>![X3a 截图](business-integration-evidence/screenshots/R2-X3a-baseline-panel.png)<br>![X3a 截图](business-integration-evidence/screenshots/R2-X3a-allow-verify.png)<br>![X3a 截图](business-integration-evidence/screenshots/R2-X3a-deny-panel.png)<br>![X3a 截图](business-integration-evidence/screenshots/R2-X3a-deny-verify.png)<br>![X3a 截图](business-integration-evidence/screenshots/R2-X3a-restored-panel.png)<br>![X3a 截图](business-integration-evidence/screenshots/R2-X3a-restored-verify.png) |
| X3b | **待功能实现（暂跳）** · 在隔离实例的 Default 重建 X2，核对无其他父允许。给 O 允许内置父连接器和工单工具，再拒绝该工具、撤工具拒绝、撤唯一父允许。每步重查。 | 依次成功、拒绝、成功、拒绝。最后工具仍有允许，父连接器仍处于纳管状态。 | 待功能实现（暂跳）<br>按新计划排除，不计本轮通过率 |
| X4 | 恢复 X2 初态，单独撤 Skill USE 再查；恢复后更换受审查发布版本，分别试旧授权和当前版本授权。随后恢复 X1 初态，撤唯一知识 SEARCH，在同一对话问“请再说明刚才的政策”。 | 缺 Skill 或仅有旧版本授权时无成功工单调用；当前版本满足全部条件才恢复。下一轮不再输出已撤内容；既往已送达的答复可保留。 | 通过<br>![X4 截图](business-integration-evidence/screenshots/R2-X4-v1-baseline.png)<br>![X4 截图](business-integration-evidence/screenshots/R2-X4-draft-already-published.png)<br>![X4 截图](business-integration-evidence/screenshots/R2-X4-new-draft.png)<br>![X4 截图](business-integration-evidence/screenshots/R2-X4-v2-published.png)<br>![X4 截图](business-integration-evidence/screenshots/R2-X4-old-version-only.png)<br>![X4 截图](business-integration-evidence/screenshots/R2-X4-current-version-granted.png) |
| X5 | 恢复 X1、X2 的有效授权，确认 O 的测试权限仅来自业务角色，P 同平台角色且未分配。M 移除 O、重加 O，最后退役该业务角色。每步让 O、P 在原会话复查知识、Skill 和菜单。 | O 的角色派生权限依次失去、恢复、失去。菜单按剩余规则或默认值判定。P 始终保持基线，两人的平台角色均不变。 | 通过<br>![X5 截图](business-integration-evidence/screenshots/X5-role-retired.png)<br>![X5 截图](business-integration-evidence/screenshots/X5-role-membership.png) |

## 有关联业务入口时执行的扩展回归

| 编号 | 操作（按顺序） | 通过判据 | 测试截图 |
|---|---|---|---|
| G1 | [#243](https://github.com/GroundedCoreAI/nexusdesk/issues/243) **待功能实现（暂跳）** · 目录已接入时，将 O、P 放入同组织不同部门；只给 O 部门知识权限，后改组织授权；调出 O、撤销组织授权，再用旧会话检索。 | 先仅 O、后两人可见；失去全部有效成员关系后不再命中。重复同步旧变更不恢复已撤权限。 | 待功能实现（暂跳）<br>按新计划排除，不计本轮通过率 |
| G2 | **待功能实现（暂跳）** · 在授权治理查 X2 与 X4 的允许/拒绝记录，在 Default 按关联编号过滤并导出；预览两项批量变更，先不确认。用第二管理员改变一项后再确认旧预览；新预览再确认。 | 记录与实际行为对应，导出不含业务正文或凭证；预览不生效，过时预览不部分落地；新批次一次生效，两项均可核对。 | 待功能实现（暂跳）<br>按新计划排除，不计本轮通过率 |
| G3a | [#244](https://github.com/GroundedCoreAI/nexusdesk/issues/244) **待功能实现（暂跳）** · 在 Default 比较 O 对同一工单工具授权前后的策略，再将同一版本与自身比较。 | 前后差异可解释，自比无差异，模拟不触发工单查询。 | 待功能实现（暂跳）<br>按新计划排除，不计本轮通过率 |
| G3b | [#245](https://github.com/GroundedCoreAI/nexusdesk/issues/245) **待功能实现（暂跳）** · 同一告警窗口内重复产生同类拒绝，按触发对象核对告警，再刷新。 | 同窗口同类告警聚合，刷新不重复生成，关联记录可追溯。 | 待功能实现（暂跳）<br>按新计划排除，不计本轮通过率 |
| G3c | [#246](https://github.com/GroundedCoreAI/nexusdesk/issues/246) **待功能实现（暂跳）** · 用具备基础权限的非管理员 T 预览知识批量变更。M 委派预览和提交权限，T 重新预览并提交，再撤销两项委派并重新预览。 | T 依次被拒、成功、被拒。仅获委派期间提交的目标规则生效，撤委派后不可新增变更。 | 待功能实现（暂跳）<br>![G3 截图](business-integration-evidence/screenshots/G-access-page.png) |
| G4 | [#247](https://github.com/GroundedCoreAI/nexusdesk/issues/247) **待功能实现（暂跳）** · 用具备独立身份验证的应急演练环境，申请精确对象与动作；尝试自批、独立批准、一次使用、再次使用、独立复核；另测过期和撤销。 | 自批失败；独立批准后仅一次精确使用；超时或撤销后不能使用；复核与审计关联同一请求。 | 待功能实现（暂跳）<br>按新计划排除，不计本轮通过率 |
| G5a | 在 Default 由 O 和 V 查找并选择已发布助手。O 发起一次会话。用本轮测试助手换版后再试旧版本。 | O 可选择获准的当前版本。V 无权启动，旧版无法启动新的受保护执行。 | 通过<br>![G5a 截图](business-integration-evidence/screenshots/R-G5a-assistant-catalog.png)<br>![G5a 截图](business-integration-evidence/screenshots/R-G5a-O-employees.png)<br>![G5a 截图](business-integration-evidence/screenshots/R-G5a-V-employees.png)<br>![G5a 截图](business-integration-evidence/screenshots/R-G5a-O-conversation.png) |
| G5b | [#248](https://github.com/GroundedCoreAI/nexusdesk/issues/248) **待功能实现（暂跳）** · 给 O 已发布应用及体验页签的当前版本访问权，打开并收藏。撤页签权限再打开。应用换版后分别验证旧收藏和新版本双授权。 | 撤权后入口消失，旧收藏不能读取内容。新版在两层授权齐备后可访问。 | 待功能实现（暂跳）<br>按新计划排除，不计本轮通过率 |
| G6 | [#249](https://github.com/GroundedCoreAI/nexusdesk/issues/249) **待功能实现（暂跳）** · 用已封存日报与授权账号对账：已知各组均至少五条的一天，比较总数和分组和；另取分组为 5 与 3 的一天，分别查总数和明细，撤查询授权再查。 | 合规日期数字一致；小组日期两种读法都不泄露数量；撤权后无法读取。 | 待功能实现（暂跳）<br>按新计划排除，不计本轮通过率 |

## 执行记录、缺陷与收尾

沿用 34 个主编号，按执行项统计。暂跳项单列，排除在本轮通过率分母和验收门槛之外，不计通过或失败。X3 仅考核 X3a，G5 仅考核 G5a，G3 整项暂跳。恢复条件满足后，另行补测并记录结果。可自行建立的样本尚未准备时记未执行。

> 报告补注（状态汇总口径）：下表按「每次试验复制一行、分步结果不同就拆行」保留历史试验状态，其中 S4、A5 的原测行与 X4 的早期补测行仍记「部分通过」，均由后续 UAT-RERUN-1213 补测行覆盖为「通过」，并在「缺陷/复测」列标注「历史状态，已由后续补测覆盖为通过」；它们不是当前用例状态。当前汇总状态以开头「补测摘要」表为准：32 个主编号中 31 项通过、G3 整项暂跳，9 个暂跳分项单列且不计入通过率与验收门槛；按计划 X3 仅考核 X3a、G5 仅考核 G5a，两项均为通过。

每次试验复制一行。状态用「未执行／通过／部分通过／失败／待环境／待功能实现（暂跳）」，分步结果不同就拆行。本轮执行项遇到临时环境故障时，记录具体缺项、负责人及补测条件。知识应用、知识审核的演示页面可检查导航，不能作为真实维护成功的证据。

| 用例/批次 | 账号/工作区 | 对象/版本/会话 | 初态与动作 | 预期/实得业务值 | 状态 | 测试截图 | 缺陷/复测 |
|---|---|---|---|---|---|---|---|
| A1-baseline / UAT-RERUN-1213 | 原测 | — | 初始成员 5 名，工作区 Default | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/A1-baseline-members.png) | — |
| A1 / UAT-RERUN-1213 | 原测 | — | 邀请 O/P/V/T 成功；重复登录名 uat1213a_o 返回 HTTP 409 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/A1-invited-members.png)<br>![记录截图](business-integration-evidence/screenshots/A1-duplicate-username.png) | — |
| A1-filters / UAT-RERUN-1213 | 原测 | — | 按名称筛选仅命中 O；管理成员详情显示平台角色与业务角色 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/A1-filter-name.png)<br>![记录截图](business-integration-evidence/screenshots/A1-member-detail.png) | — |
| A1-login-O / UAT-RERUN-1213 | 原测 | — | O 以 客服操作员 身份登录，落地 /overview | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/A1-login-O.png) | — |
| A1-login-P / UAT-RERUN-1213 | 原测 | — | P 以 客服操作员 身份登录，落地 /overview | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/A1-login-P.png) | — |
| A1-login-V / UAT-RERUN-1213 | 原测 | — | V 以 只读查看 身份登录，落地 /overview | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/A1-login-V.png) | — |
| A2 / UAT-RERUN-1213 | 原测 | — | 三种平台角色权限矩阵可见；新建业务角色仅分配 O，成员侧与角色侧归属一致 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/A2-platform-roles.png)<br>![记录截图](business-integration-evidence/screenshots/A2-role-created.png) | — |
| A3 / UAT-RERUN-1213 | 原测 | — | 四个资源页签、筛选、详情与中心快捷入口可进入；工作区仅 Default，B 工作区待环境 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/A3-tab-知识库.png)<br>![记录截图](business-integration-evidence/screenshots/A3-tab-Skill.png) | — |
| A4-profile-reset / UAT-RERUN-1213 | 原测 | — | T 资料可编辑、本地密码可重置，新密码已生成 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/A4-manage-T.png)<br>![记录截图](business-integration-evidence/screenshots/A4-reset-password.png) | — |
| A4-new-login / UAT-RERUN-1213 | 原测 | — | 新密码登录成功，旧密码不再有效 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/A4-new-password-login.png) | — |
| A4-session / UAT-RERUN-1213 | 原测 | — | 会话列表 HTTP 200 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/A4-new-password-login.png) | — |
| A4 / UAT-RERUN-1213 | 原测 | — | T 会话可查看/撤销；停用后 enabled=false，随后启用；其他账号未改动 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/A4-session-list.png)<br>![记录截图](business-integration-evidence/screenshots/A4-session-revoked.png) | — |
| K2-create / UAT-RERUN-1213 | 原测 | — | 关键词库 UAT-1213-A 售后退货政策 创建完成，id=d70dd497-1486-4aee-8055-6f9e3ee53306 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/K2-create-basic.png)<br>![记录截图](business-integration-evidence/screenshots/K2-create-process.png) | — |
| K1 / UAT-RERUN-1213 | 原测 | — | 目录导入 3 份文本，库中文档 3 件：standard-spring-return.md、faq-spring-return.md、exception-spring-return.md | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/K1-import-files.png)<br>![记录截图](business-integration-evidence/screenshots/K1-documents.png) | — |
| K2-publish / UAT-RERUN-1213 | 原测 | — | 发布完成；受保护库不通过旧版 versions 接口暴露版本，以发布操作截图与检索结果为准 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/K2-publish.png) | — |
| K3-grants / UAT-RERUN-1213 | 原测 | — | 库检索允许业务角色，例外文档拒绝：201/201 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/K3-grants-ui.png)<br>![记录截图](business-integration-evidence/screenshots/K3-enrolled.png) | — |
| K4 / UAT-RERUN-1213 | 原测 | — | 库阅读允许 / 例外件阅读拒绝 HTTP 201/201 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/K4-read-grants.png) | — |
| K3-K4-search-control / UAT-RERUN-1213 | 原测 | — | O 检索命中 2 条，P 命中 0 条；O 结果标记 standard-spring-return.md、faq-spring-return.md | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/K3-search-O.png)<br>![记录截图](business-integration-evidence/screenshots/K3-search-P.png) | — |
| K6-demo / UAT-RERUN-1213 | 原测 | — | 预置向量演示库 Authorization demo: vector policy 可打开并查看查询示例（演示数据不作为自建数据证据） | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/K6-demo-library.png)<br>![记录截图](business-integration-evidence/screenshots/K6-demo-query.png) | — |
| K8 / UAT-RERUN-1213 | 原测 | — | 受保护库不暴露旧版复制/删除检查入口（404），副本与删除链路需未保护的独立库复测 | 见本行摘要 | 待环境 | ![记录截图](business-integration-evidence/screenshots/K8-copy-delete-check.png) | 历史状态，已由后续补测覆盖为通过 |
| C1 / UAT-RERUN-1213 | 原测 | — | 连接器 UAT-1213-A 订单查询连接器 含 GET /orders 必填 order_no；V 无新增/发布按钮（页面文本含“新增能力”：false） | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/C1-connector-detail.png)<br>![记录截图](business-integration-evidence/screenshots/C1-viewer-no-write.png) | — |
| C2 / UAT-RERUN-1213 | 原测 | — | 已知订单 PO20261110001 状态 已发货 / 金额 ¥299；未知订单 HTTP 404 订单不存在: PO-DOES-NOT-EXIST；缺参 HTTP 422 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/C2-connector-api.png) | — |
| C3 / UAT-RERUN-1213 | 原测 | — | 发布 HTTP 200 / 二次发布 200；版本记录 {"items":[{"tool_id":"6c45071f-1980-4e9a-840b-8df49cf30033","version":6,"spec":{"u… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/C3-publish-preview.png)<br>![记录截图](business-integration-evidence/screenshots/C3-versions.png) | — |
| C4 / UAT-RERUN-1213 | 原测 | — | 导出 HTTP 200；无效导入预览 422；副本 201；停用 200 / 启用 200 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/C4-catalog.png) | — |
| S1 / UAT-RERUN-1213 | 原测 | — | 草稿 UAT-1213-A 工单查询技能 创建并可定位；目录筛选可见，key=skill-ab35d526 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/S1-catalog-before.png)<br>![记录截图](business-integration-evidence/screenshots/S1-skill-detail.png) | — |
| S2 / UAT-RERUN-1213 | 原测 | — | 离线试跑 HTTP 201，发布准备 HTTP 200，发布 HTTP 200，版本数 2 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/S2-readiness.png) | — |
| S3 / UAT-RERUN-1213 | 原测 | — | 员工 UAT-1213-A 售后值班员工 创建/发布 HTTP 200/200，配套模型 UAT-1213-A demo 方案 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/S3-employee.png) | — |
| S4 / UAT-RERUN-1213 | 原测 | — | 副本 HTTP 201；二版发布 409；回滚 404 | 见本行摘要 | 部分通过 | ![记录截图](business-integration-evidence/screenshots/S4-versions.png) | 历史状态，已由后续补测覆盖为通过 |
| S5 / UAT-RERUN-1213 | 原测 | — | 无效包导入返回 HTTP 415 并给出原因 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/S5-import-invalid.png) | — |
| X1-O / UAT-RERUN-1213 | 原测 | — | O 会话 5d78b472-7e0e-441b-bd83-8b8760071b6b 提问返回 HTTP 202；会话详情答复片段 [{"seq":173,"id":"b3e206f6-c8b0-4a3e-a78f-4f5… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/X1-conversation-O.png) | — |
| X1-P / UAT-RERUN-1213 | 原测 | — | P 会话 7d57ff01-c00d-4598-8fb8-bb9fcc40fad4 提问返回 HTTP 202；会话详情答复片段 [{"seq":175,"id":"79ef5710-d55a-4091-a75b-463… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/X1-conversation-P.png) | — |
| X2 / UAT-RERUN-1213 | 原测 | — | 工单样本 AS20261110001（平台样本 TK-P4-MRG001），模拟业务返回 HTTP 200：{"code":0,"message":"ok","data":{"ticket_no":"AS20261110… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/X2-ticket-lookup.png) | — |
| X5 / UAT-RERUN-1213 | 原测 | — | 移除 O HTTP 204 后检索 0 条；重加 HTTP 204 后 3 条 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/X5-role-membership.png) | — |
| X5-retire / UAT-RERUN-1213 | 原测 | — | 测试业务角色退役 HTTP 204 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/X5-role-retired.png) | — |
| X3 / UAT-RERUN-1213 | 原测 | — | 父连接器纳管策略需专用可留存工作区；当前仅 Default，且首次配置会持续改变覆盖范围，未在共用环境执行 | 见本行摘要 | 待环境 | — | — |
| X4 / UAT-RERUN-1213 | 原测 | — | 依赖 X3 父连接器与 X2 精确 Skill/工具授权初态；本轮未构建该专用初态 | 见本行摘要 | 未执行 | — | 历史状态，已由后续补测覆盖为通过 |
| G3 / UAT-RERUN-1213 | 原测 | — | 当前实例仅 Default 工作区；页面未见组织目录/治理审批/封存报表/已发布服务应用入口；API 探测 {"/authorization/governance/grants":404,"/authorization/… | 见本行摘要 | 待环境 | ![记录截图](business-integration-evidence/screenshots/G-access-page.png) | — |
| G5 / UAT-RERUN-1213 | 原测 | — | 当前实例仅 Default 工作区；页面未见组织目录/治理审批/封存报表/已发布服务应用入口；API 探测 {"/authorization/governance/grants":404,"/authorization/… | 见本行摘要 | 待环境 | ![记录截图](business-integration-evidence/screenshots/G-access-page.png) | — |
| A5 / UAT-RERUN-1213 | 原测 | — | 平台角色允许/个人拒绝/业务角色允许三条菜单规则 HTTP 201/201/422；O 受限=true，P 可进=true；撤销个人拒绝后 O 恢复=true | 见本行摘要 | 部分通过 | ![记录截图](business-integration-evidence/screenshots/A5-menu-rules.png)<br>![记录截图](business-integration-evidence/screenshots/A5-O-knowledge-page.png) | 历史状态，已由后续补测覆盖为通过 |
| A6 / UAT-RERUN-1213 | 原测 | — | 临时成员 T 菜单拒绝规则到期时间 2026-12-13T04:54:33.838Z；到期前/后规则状态 {"items":[{"id":"cc2960bd-46ee-4976-9727-7e8f56734be6","s… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/A6-expiring-rule.png)<br>![记录截图](business-integration-evidence/screenshots/A6-expired-rule.png) | — |
| K5 / UAT-RERUN-1213 | 原测 | — | 需把标准件关联第二个受保护库并分别走两条来源路径；本轮已完成单库阅读与文档拒绝验证，第二库未建立 | 见本行摘要 | 未执行 | — | 历史状态，已由后续补测覆盖为通过 |
| K7 / UAT-RERUN-1213 | 原测 | — | 需在独立库补入换货期文件并对比发布前后分片/版本，并在知识分析按日期查看本轮检索；本轮未建立该独立库 | 见本行摘要 | 未执行 | — | 历史状态，已由后续补测覆盖为通过 |
| A5 / UAT-RERUN-1213 | 补测 | — | 活动业务角色 id=21d83a53-cb23-4972-b5be-714b04903c69，三条规则 HTTP 201/201/201；O 受限=true，P 可进=true；撤个人拒绝后 O 恢复=true… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/R-A5-role-active.png)<br>![记录截图](business-integration-evidence/screenshots/R-A5-three-rules.png) | — |
| A5-keep-grant / UAT-RERUN-1213 | 补测 | — | 业务角色菜单允许 38622aee-2461-47e8-ba2a-434ccb36c3c7 保留供 X5 使用 | 见本行摘要 | 通过 | — | — |
| S4 / UAT-RERUN-1213 | 补测 | — | v1 发布 200；两窗口同修订保存 200/409，冲突：{"detail":"skill_revision_conflict"}；重载后试跑 201，v2 发布 200；回滚 200，版本数 3，最新 v3… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/R-S4-draft-v1.png)<br>![记录截图](business-integration-evidence/screenshots/R-S4-published-v1.png) | — |
| K7 / UAT-RERUN-1213 | 补测 | — | 上传 202/202；发布 202/202；已发布文档 0→2；换货词命中 0→0→1；统计 total=3/hit=1 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/R-K7-library-empty.png)<br>![记录截图](business-integration-evidence/screenshots/R-K7-after-first-publish.png) | — |
| K5 / UAT-RERUN-1213 | 补测 | — | 同一文档 1dd9130c-b593-4c8b-accb-fd2e4ec529dc 关联两库=true，保护 204/204；A允许/B拒绝读取 200/404；两库允许 200/200；文档拒绝 404/404… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/R-K5-both-linked.png)<br>![记录截图](business-integration-evidence/screenshots/R-K5-rules-final.png) | — |
| X4 / UAT-RERUN-1213 | 补测 | — | USE 建/撤/恢复 201/204/201；旧版授权 201、当前版授权 201；知识 SEARCH 拒绝 201，同会话中性追问命中 0；受审查 Skill 第二版发布返回… | 见本行摘要 | 部分通过 | ![记录截图](business-integration-evidence/screenshots/R-X4-resources.png)<br>![记录截图](business-integration-evidence/screenshots/R-X4-baseline-grants.png) | 历史状态，已由后续补测覆盖为通过 |
| K8 / UAT-RERUN-1213 | 补测 | — | 副本 201；原库文件共享=true；解链 200 后原文件保留=true；删除副本 204；空目录删除 204；引用文件查询 200；删除预检 200；非空目录删除 0 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/R-K8-source-library.png)<br>![记录截图](business-integration-evidence/screenshots/R-K8-copy-created.png) | — |
| X3a / UAT-RERUN-1213 | 补测 | — | 个人工具拒绝 201，撤销 204；拒绝期间验证 404 {"detail":"Not Found"}；恢复后验证 404 {"detail":"Not Found"}；知识检索对照在 X1/K 系列已验证… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/R-X3a-baseline.png)<br>![记录截图](business-integration-evidence/screenshots/R-X3a-personal-deny.png) | — |
| G5a / UAT-RERUN-1213 | 补测 | — | 助手 17 项，已发布 17 项；O 可见并选择，会话 201 id=57fab6fb-093e-4660-844c-ebb895a75261；V 页面文本无发起入口=true；旧版尝试 409 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/R-G5a-assistant-catalog.png)<br>![记录截图](business-integration-evidence/screenshots/R-G5a-O-employees.png) | — |
| X3a / UAT-RERUN-1213 | 补测 | — | 验证入口三次执行 25847327/92738b7c/655c7a3a，工具结果 ticket_not_found→GRANT_DENY→ticket_not_found；个人拒绝 201、撤销 204；知识检索对照… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/R2-X3a-baseline-panel.png)<br>![记录截图](business-integration-evidence/screenshots/R2-X3a-allow-verify.png) | — |
| X4 / UAT-RERUN-1213 | 补测 | — | 受审查 Skill v3(b0dd3c72) → v4(37e5670b) 发布标识不同；重复发布 409/409 skill_draft_already_published（此草稿已发布）；新草稿修订 3→4，试跑… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/R2-X4-v1-baseline.png)<br>![记录截图](business-integration-evidence/screenshots/R2-X4-draft-already-published.png) | — |
| A3.1 / UAT-RERUN-1213 | 菜单专项 | — | 菜单树搜索“知识库”命中 1 项（含分组 2 行）；无结果空状态=true；清空后恢复 29 项；分组不可选=true；依次选中 知识库→Skill 能力库→连接器中心；规则目标一致=true… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/M-A3.1-search-knowledge.png)<br>![记录截图](business-integration-evidence/screenshots/M-A3.1-search-empty.png) | — |
| A3.2 / UAT-RERUN-1213 | 菜单专项 | — | 缺主体提交被表单拦截（错误提示 1 处）；切换成员/平台角色/业务角色候选数 8/3/3；切换清空旧选择=true；已退役角色不可选=true；取消后规则数 13→13 | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/M-A3.2-missing-subject.png)<br>![记录截图](business-integration-evidence/screenshots/M-A3.2-subject-candidates.png) | — |
| A5.1 / UAT-RERUN-1213 | 菜单专项 | — | 无显式规则页面：知识库/系统设置/插件与扩展 O=允许[DEFAULT],拒绝[DEFAULT],拒绝[DEFAULT]；P=允许[DEFAULT],拒绝[DEFAULT],拒绝[DEFAULT]… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/M-A5.1-O-default-deny.png)<br>![记录截图](business-integration-evidence/screenshots/M-A5.1-P-default-allow.png) | — |
| A5.2 / UAT-RERUN-1213 | 菜单专项 | — | 三条规则 HTTP 201/201/201（平台允许/成员拒绝/业务允许）；O 拒绝[USER]，P 允许[ROLE]，M 允许[DEFAULT]；UI 验证 O 拒绝·成员、P 允许·平台角色、M 允许；O… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/M-A5.2-three-rules.png)<br>![记录截图](business-integration-evidence/screenshots/M-A5.2-O-verify.png) | — |
| A5.3 / UAT-RERUN-1213 | 菜单专项 | — | O 直达知识库被拒=true，P 可进入=true；O 侧栏无知识库入口=true；新标签直达后后退回到 /overview 且无受限内容=true；临时管理员 menuadm_210172 个人拒绝后 知识库… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/M-A5.3-O-direct-denied.png)<br>![记录截图](business-integration-evidence/screenshots/M-A5.3-P-direct-allowed.png) | — |
| A5.4 / UAT-RERUN-1213 | 菜单专项 | — | 按 O 与生效中筛选后表格命中 true；详情含资源/主体/规则 ID=true；取消撤销后 O 拒绝[USER]；确认撤销后 允许[BUSINESS_ROLE/ROLE]（两类角色来源）；撤平台允许 HTTP 204… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/M-A5.4-filter-and-details.png)<br>![记录截图](business-integration-evidence/screenshots/M-A5.4-deny-revoked.png) | — |
| A5.5 / UAT-RERUN-1213 | 菜单专项 | — | 反向冲突：业务角色拒绝+成员允许，O 连接器中心 拒绝[BUSINESS_ROLE]（拒绝优先，来源业务角色）；UI 验证拒绝·业务角色=true；撤业务拒绝 HTTP 204 后 允许[USER]；P 连接器中心… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/M-A5.5-reverse-conflict.png) | — |
| A5.6 / UAT-RERUN-1213 | 菜单专项 | — | V 菜单允许 HTTP 201/201，知识库 允许[USER]、连接器中心 允许[USER] 且页面可进入；受限文档原文 404、下载 404、检索命中 0；建库 403、发布 403、编辑连接器 404 均被拦截… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/M-A5.6-V-page-allowed.png)<br>![记录截图](business-integration-evidence/screenshots/M-A5.6-V-no-maintenance.png) | — |
| A5.7 / UAT-RERUN-1213 | 菜单专项 | — | 临时管理员个人拒绝 授权管理 允许[RECOVERY]（管理员恢复来源）、连接器中心 拒绝[USER]；仍可打开授权管理撤销两条规则 HTTP 204/204；撤销后连接器中心 允许[DEFAULT]；O/P/V/T… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/M-A5.7-recovery-entry.png) | — |
| A6.1 / UAT-RERUN-1213 | 菜单专项 | — | T 短期知识库拒绝 2026-12-13T07:51:56.429Z，截止前 拒绝[USER]，同会话刷新后 拒绝[USER]，UI 拒绝·成员；规则状态 ACTIVE→EXPIRED（true），截止后… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/M-A6.1-before-expiry.png)<br>![记录截图](business-integration-evidence/screenshots/M-A6.1-after-expiry.png) | — |
| A6.2 / UAT-RERUN-1213 | 菜单专项 | — | 过去截止时间提交 HTTP 422 INVALID_GRANT_PERIOD（无有效授权产生）；UI 日期控件存在=true；改未来时间保存 201，仅 1 条新 ACTIVE 规则，T Skill 页面… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/M-A6.2-past-date-attempt.png) | — |
| X5.1 / UAT-RERUN-1213 | 菜单专项 | — | 临时角色（仅 O）拒绝 Skill 页面：加入角色+角色拒绝 拒绝[BUSINESS_ROLE](直达被拒) → 移除 O 允许[DEFAULT](可直达) → 重加 O 拒绝[BUSINESS_ROLE](直达被拒)… | 见本行摘要 | 通过 | ![记录截图](business-integration-evidence/screenshots/M-X5.1-deny.png)<br>![记录截图](business-integration-evidence/screenshots/M-X5.1-restored.png) | — |

跨租户泄露或数据丢失记 P0；未授权披露、撤权无效、错误工单或发布内容、核心维护链路中断记 P1。修复后用原账号与对照账号重跑失败步骤及上下游。本轮核心 A/K/C/S/X 范围内各项通过（X3 仅含 X3a）、无未关闭 P0/P1、数据和权限已还原，方可判核心通过；条件项逐项列覆盖与遗留，受阻范围保留未验结论。P2/P3 记录责任人与日期，由一名验收负责人在同一记录作结论。

收尾按台账逆序：撤本轮新增规则与委派、解绑成员、停用测试身份；解除测试引用，再归档已发布对象，删除可删除的本轮草稿和空目录。保留必需审计及约定留存的父策略；逐项记录无法还原的发布/纳管历史。用既有账号重做基线 FAQ 和工单查询，核对旧对象、样本授权和返回值。截图遮去临时密码、凭证和非测试人员资料。

## 验收结论

| 项目 | 内容 |
|---|---|
| 验收结论 | **验收通过** |
| 验收人（验收负责人） | **JackChow** |
| 验收日期 | 2026-12-13 |
| 验收范围 | 核心 A/K/C/S/X 共 29/29 项通过（X3 仅含 X3a）；菜单页面权限专项 12/12 项通过；9 个暂跳分项与 G3 整项暂跳单列 |
| 判定依据 | 业务集成测试计划「执行记录、缺陷与收尾」的核心通过门槛（P0/P1、数据权限还原、由一名验收负责人在同一记录作结论） |

**签字：JackChow**（验收负责人） · 2026-12-13 · 结论：验收通过。

逐条核对门槛：

1. 本轮核心 A/K/C/S/X 范围内 29/29 项通过（X3 仅含 X3a），无失败、未执行、待环境或当前部分通过；菜单页面权限专项 12/12 项全部通过，共记录 254 次页面级接口呼叫。
2. 无未关闭 P0/P1 缺陷；执行记录中的 3 条「部分通过」为历史试验状态，已由后续 UAT-RERUN-1213 补测行覆盖为通过，并在「缺陷/复测」列标注；P2/P3 无待办项。
3. 数据与权限按台账还原：2026-12-13 16:19 复查 46437，仅 1 条 ACTIVE MENU 规则（业务角色允许 `menu:knowledge`，A5 保留授权已恢复）、9 条基线 ACTIVE 规则，无本轮测试 DENY 规则残留；临时管理员已停用、交班临时角色已退役、O/P/V/T 对照账号保持可用，管理员菜单判定回到 DEFAULT；受保护数据卷 `nexusdesk-qa-retain-authz-20261212-r01` 未触碰。
4. 条件项与遗留（保留未验结论，不构成本轮验收门槛）：G3 整项暂跳及 9 个「待功能实现（暂跳）」分项按计划排除在通过率分母与验收门槛之外，恢复条件满足后另行补测；X4 为复核换版证据在共享受审查工单查询 Skill 上留下的 v4 发布与验证执行记录属约定留存，逐项记录于台账，不做恢复性清理。

本结论与上方「执行记录、缺陷与收尾」为同一记录，由验收负责人 JackChow 一次作出。

## 范围溯源

A、K、C、S、X 对应[控制台生命周期](phase-5-console-lifecycle/02-requirements.md)与[资源导航](phase-6-resource-navigation/02-requirements.md)。菜单、父连接器和子工具的判定见[页面访问架构](../../architecture/authorization/console-page-access.md)。X、G 的详细业务边界可按[授权阶段需求](README.md)追溯；演示复现数据见[知识运行示例](phase-2b-knowledge-runtime/quickstart-demo.md)。

当前工作区入口可对照 [授权管理](../../../frontend/src/features/authorization-governance/AuthorizationManagement.tsx)、[知识库](../../../frontend/src/features/knowledge/KnowledgeLibraryDetail.tsx)、[Skill](../../../frontend/src/features/skills/SkillDetailPage.tsx)、[连接器](../../../frontend/src/features/tools/ToolsPage.tsx)与[模拟业务订单约定](../../../backend/examples/mock_business/README.md)。
