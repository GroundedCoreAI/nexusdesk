# 第 7 阶段 · 统一角色管理技术设计

> 角色模型已定稿 · 创建于 2026-12-15 · [需求](02-requirements.zh-CN.md) FR-1–12 · integration `9a424f2`。
> 已按[评审回复](09-design-review-response.zh-CN.md)与[定案结论](08-design-review.md)同步五项决策 A / B / A / B / A。

> 修订于 2026-12-16 · [四页交互稿](10-console-design.zh-CN.md)已定稿。5.1–5.4 补充接口与 0108 设计。

## 当前实现 · 0111_scoped_assignments · 2026-12-18

`roles` 以 UUID 标识租户内可复用的角色。内置代码只读，`builtin` 由代码派生。活动自定义名称在租户内忽略大小写去重。角色定义不存工作区。账号表删除 role，旧接口按需读取 projected_role。授权读取有效的分配与动作，策略引用 ROLE UUID。

| 对象 | 执行规则 |
|---|---|
| role_memberships | 角色、成员、业务和工作区联合唯一。仅 admin 使用双星号范围。viewer、operator 与自定义角色必须指定真实工作区。 |
| role_actions | 角色、动作、业务和工作区联合唯一。内置能力由版本化代码提供。可编辑动作与可转授动作分别由注册表控制。 |
| workspace_roles / effective_role_memberships | 前者展示租户目录，后者只返回当前范围生效的分配。目录可见性不产生访问权。 |
| 预览与提交 | 校验目录来源和有效期、修订号、成员、动作、匹配规则、五分钟摘要及幂等键。对变更重新鉴权，撤销受影响会话。同步目录证明仅用于明确选人和真实策略。 |
| 可恢复性 | 账号编辑、分配和恢复共享租户事务锁。移除初始管理员需要另一名可登录管理员。完全失锁后使用离线 recover_local_admin。 |

升级把历史 viewer 和 operator 展开到其租户当时已有的工作区，自定义角色只保留原范围。新增工作区不继承这些历史分配。无工作区的旧成员或自定义名称冲突会中止升级，须先核对。role_cutover_scopes 只供回退核对。遇到跨范围新绑定或无法表达的角色，回退会中止。以下保留原目标和拟议 SQL，实际结构以 0111 迁移为准。见[验收记录](07-acceptance-report.md)。

三类配置令牌和两类员工凭据通过 machine_profiles 中的独立清单解析。凭据类别不写入人员分配，未知类别没有权限。人员角色变更不自动修改机器清单。服务端继续校验要求真实人员会话的操作。工作台从 /me 的 permissions 分别读取 runtime.run 和 team.task.manage，控制聊天和派单。

## 1. 核心模型

```mermaid
flowchart TD
 U["成员"] --> M["角色分配 · 角色 UUID + 作用范围"]
 R["统一角色目录 · 系统管理员 / 操作员 / 查看者 / 自定义"] --> M
 M --> E["统一鉴权"]
 F["角色功能权限"] --> E
 P["菜单及资源规则"] --> E
 E --> A["有效权限和来源"]
```

每个角色在租户目录中拥有唯一 UUID。来源仅决定编辑保护。所有人员通过成员关系获得权限。角色名称、账号字段及初始创建者身份均不直接授予运行权限。两个前端共用同一判定。同一角色可在多个工作区复用，各自配置分配和策略。

| 决策（已定案） | 具体做法 |
|---|---|
| R1 | 每租户三个受保护的内置定义，内置功能集按产品版本固定、跨租户一致，界面与服务端均不允许编辑内置功能；`role_actions` 仅编辑自定义功能。允许任意内置与自定义组合，功能重叠时提示。内置只贡献固定能力，额外能力归因于叠加的角色；若业务要求内置角色互斥，须作为新决策项另评审。 |
| R2 | 角色定义归租户所有，成员和权限关联携带范围。租户授权必须明确选择租户范围。功能定义增加相互独立的 `inheritable` 与 `delegable` 标记，默认均为 false，二者互不推导。租户分配只继承注册表允许的元数据功能，不自动获得工作区业务资源授权。 |
| R3 | 保留常驻的系统管理员角色。引导流程在首次分配后结束，初始账号没有永久特权。 |
| R4 | 沿用资源拒绝优先（同范围、目标、版本、动作、有效时点内，不按角色来源排序）。保存前预览生效规则与失权明细，存在失权时须明确确认后保存。 |

## 2. 数据模型

拟在 `backend/migrations/versions/` 下接续 `0107_workspace_delivery`。开发前复核迁移头。0108_role_directory 建表，0109_role_subjects 迁移引用，0110_role_cleanup 在回滚窗口结束后清理旧存储。编号尚未预留。

```sql
CREATE TABLE roles (
  id uuid PRIMARY KEY,
  tenant_id text NOT NULL,
  code text NOT NULL,
  name text NOT NULL,
  builtin boolean NOT NULL DEFAULT false,
  revision bigint NOT NULL DEFAULT 1,
  retired_at timestamptz,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, code),
  CHECK (builtin = (code IN ('admin','operator','viewer'))),
  CHECK (NOT builtin OR retired_at IS NULL)
);

CREATE TABLE role_scopes (
  tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
  PRIMARY KEY (tenant_id, business_id, workspace_id),
  CHECK ((business_id = '*') = (workspace_id = '*'))
);

CREATE TABLE role_memberships (
  tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
  user_id uuid NOT NULL, role_id uuid NOT NULL,
  PRIMARY KEY (tenant_id, business_id, workspace_id, user_id, role_id),
  FOREIGN KEY (tenant_id, role_id) REFERENCES roles(tenant_id, id),
  FOREIGN KEY (tenant_id, user_id) REFERENCES enterprise_users(tenant_id, id),
  FOREIGN KEY (tenant_id, business_id, workspace_id) REFERENCES role_scopes
);

CREATE TABLE role_actions (
  tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
  role_id uuid NOT NULL, action_code text NOT NULL,
  inheritable boolean NOT NULL DEFAULT false,
  delegable boolean NOT NULL DEFAULT false,
  PRIMARY KEY (tenant_id, business_id, workspace_id, role_id, action_code),
  FOREIGN KEY (tenant_id, role_id) REFERENCES roles(tenant_id, id),
  FOREIGN KEY (tenant_id, business_id, workspace_id) REFERENCES role_scopes
);
```

- `inheritable` 决定租户分配的功能能否在工作区生效，`delegable` 决定能否授予他人，二者互不推导、默认均为 false。内置功能由产品目录按版本维护其 `inheritable`/`delegable` 属性，自定义功能存于 `role_actions`，且不能超出注册表允许的范围。注册表新增 `workspace.metadata.read` 与 `authorization.catalog.read` 两个继承功能码。

- 建立成员外键前确保 enterprise_users(tenant_id,id) 有唯一键。按角色和范围索引成员。撤销分配保留审计。功能码和可用范围由服务端注册表校验。
- 保留 (tenant, '*', '*') 表示租户级分配。禁止部分通配、空标识及真实工作区使用保留值。精确范围须在同一事务核验 tenant_workspaces，工作区删除时同步清理关联。禁止跨租户展开。
- 成员与功能按相同角色和相同范围关联。租户分配提供租户操作及 `inheritable` 标记的元数据功能；本地分配不能激活租户操作，本地功能也不能激活租户功能。创建工作区时按注册表初始化本地基础权限。新增功能经评审后再授予，不凭 `read` 后缀自动继承。功能首版归类：
  - 租户管理：成员管理、系统设置变更、租户角色定义管理要求租户分配 + 对应租户功能；选工作区不能授予。
  - 可继承元数据：仅工作区名称/ID 与权限目录元数据（`workspace.metadata.read`、`authorization.catalog.read`）；排除成员列表、统计数量、规则详情与业务内容。
  - 工作区显式授权：会话、工单、知识、团队任务、审批、导出、工作区凭据及业务写操作须本地分配。
- 初始化后的租户管理员可配置工作区、任命首位工作区管理者，无需先读取业务数据；新增业务访问须授予独立的合格接收人。
- resource_grants 和 knowledge_acl_bindings 均使用 ROLE 加 UUID。写入校验规范 UUID 及租户归属。保留 USER 等非角色主体。资源规则仅绑定真实工作区。0085 的复合外键要求真实范围对应 knowledge_acl_revisions 行。租户功能存于 role_actions，无需虚构知识版本或通配知识授权。

## 3. 初始化、管理与恢复

1. 按租户加锁，注册功能码，建立三个唯一角色定义，装载审核过的基础功能，并将初始用户分配到租户级系统管理员。引导完成标记同事务提交。重试只核对标记，不恢复已主动撤销的分配。不生成示例用户或岗位模板。
2. 租户级系统管理员拥有初始管理功能，操作员保留当前操作能力，查看者以读取为主。三个内置角色的名称、编码和基础功能受保护。管理操作必须具备对应功能及范围。本地管理者只可调整本地关联。修改共享定义需租户权限并预览所有受影响范围。
3. 每次写入计算受影响主体及权限前后差异。新增权利包括撤销角色、移除拒绝、变更 `inheritable`/`delegable` 标记，均须在操作者可委派的功能、目标及范围内。拒绝直接或经共享角色给自己扩权；唯一管理员不得通过先创建角色再分配给自己绕过校验。无法证明是授权范围子集时拒绝。提交前加锁复查最后一名具备租户恢复管理能力的有效成员，覆盖 SSO 和并发禁用路径。
4. 应急恢复建议独立验证受保护的本地应急凭据，签发仅限恢复的会话。该会话只准一次恢复操作，拒绝全部日常接口，用后撤销并要求重新正常登录。只允许为已核验的合格账号恢复租户管理员分配。记录尝试，应急标记不提供日常权限。普通分配变更时保持应急账号可用。

## 4. 有效权限

每次请求解析启用身份、可信租户和当前范围。本地与 SSO 登录依据有效分配，无需账号角色字符串。管理者可为同租户已启用的待授权成员直接分配首个角色。选择工作区前仅列出可进入的范围。嵌入应用继续独立校验。

| 步骤 | 判定 |
|---|---|
| 1 | 收集本范围有效角色 UUID，合并适用功能码。缺少所需功能立即拒绝。 |
| 2 | 菜单依次校验前置功能、匹配拒绝、允许和注册默认值。保留有权管理者的恢复入口。可见菜单不能授予接口权限。 |
| 3 | 受保护资源按租户、业务、工作区、目标、版本、动作和时间匹配有效规则。该次判定中任一适用主体拒绝优先于允许。保留知识纳管与文档校验。 |
| 4 | 向有权查看者返回结果、范围、贡献角色、决定性规则和版本。例如 A 允许 X，B 拒绝 X，则 X 被拒，Y 独立计算。移除 B 后重新判定。拒绝优先不按角色来源排序。 |

失权确认：预览返回失权、增权、决定性来源、范围、版本及服务端生成的预览摘要。存在失权时须明确确认，确认绑定操作者、拟变更内容与预览结果；提交时再次计算，成员、规则或有效期变化导致结果不同时返回 409 并要求重新预览。确认不能绕过鉴权。移除拒绝导致的增权同样需要委派校验。若变更将切断最后管理通道，提交前阻止。

> 资源示例限定为知识库 READ/SEARCH：`AclAction` 仅支持 `READ` 与 `SEARCH`（`acl.py`），知识库发布接口当前依赖 Admin，现有知识 ACL 无法表达按库的 PUBLISH 允许。双重校验示例使用纳管知识库的 READ；若需按库控制发布，须先增加明确的发布策略与迁移，禁止将读取权解释为发布权或在缺少策略时放行。

停用时锁定角色，同事务写入 retired_at、递增角色、租户及受影响知识权限版本并记录审计。成员、功能、菜单、资源查询在一致快照中排除已停用角色。缓存键包含范围、主体与版本，有效期不越过下次规则变化。恢复任务及产生副作用前重验，过期或无法核实的绑定拒绝执行。

## 5. 页面与接口

统一列表显示名称、来源、范围、成员数和状态。成员选择器直接多选 UUID，无需先选择类别。保存前展示作用范围及有效变化，包括因拒绝而失去的权限。搜索保留隐藏项，切换工作区后忽略旧响应。

| 拟议路由，前缀 /authorization | 契约 |
|---|---|
| GET /roles、POST /roles、PATCH /roles/{id} | 列出当前范围角色、新建空权限自定义角色、修改名称或状态。返回可用操作和版本。 |
| PUT /roles/{id}/actions | 按预期版本替换一个核验范围的功能关联。空集合仅清空该范围。 |
| PATCH /members/{id}/roles | 提交明确增删的 UUID、范围和预期版本。增删重叠时拒绝。邀请和 SSO 更新共用同一服务。 |
| POST /roles/preview | 无写入预览变更，返回失权/增权明细与服务端预览摘要；存在失权时须明确确认，确认绑定操作者、拟变更内容与预览结果。保存时按最新状态重新校验，结果不同返回 409 并要求重新预览。 |

401 会话无效，403 无权变更，404 对象不可见，409 版本冲突或最后管理者保护，422 范围或输入非法。租户归属由服务端确定。审计记录操作者、受影响主体、范围、差异和结果，不含凭据。

### 5.1 导航与兼容 · FR-11

89105d1 基线的 AuthorizationManagement.tsx 为管理员提供三个页签，其他人直接进入 WorkspaceAuthorization。App.tsx 还在 /access 挂载 GovernancePanel。保留该路径和其他控制项，在原位置与审计页复用判定浏览器。通用授权与知识治理批次沿用各自预览及提交契约。

调整 frontend/src/app/{App.tsx,ConsoleSidebar.tsx,hashRouter.ts} 和 features/authorization-governance/AuthorizationManagement.tsx。保留 #/workspace-authorization 根路径。先解析服务端能力。默认优先成员页，否则按展示顺序进入首个获准页。范围选择区分租户与业务下的工作区。同步目录绑定、资源规则、访问判定均要求精确工作区。

| 输入 | 解析结果 |
|---|---|
| section=organization / members / roles / audit | 分别使用节点与命名空间、成员 UUID、角色 UUID 或审计类型。旧 /members、/roles 保留查询上下文。tab=platform、tab=business 均进入统一目录。 |
| section=resources、/authorization-check 或 view=verify | 使用 WorkspaceAuthorization、WorkspaceRulePanel 与 AuthorizationCheck 进入通栏二级页。保留资源、成员或角色条件，校验优先于编辑。即使无目录权限，有权用户仍可从页头直达。 |
| platform=code | 经租户迁移映射解析后打开该 UUID 的菜单规则。冲突、歧义或越权标识均拒绝，禁止解析失败后展开全部。 |

按身份和范围在内存保留筛选、游标栈、滚动和焦点。个人信息、草稿、预览令牌不入 URL。脏表单离开前确认，取消旧请求并按范围及请求代次丢弃迟到响应。切换范围或会话清空关联状态。越权深链提供安全返回，不写入或回落默认工作区。仅资源权限者直达二级页，无能力则拒绝。

### 5.2 拟增 /authorization 控制台查询 · FR-7–10

扩展 applications/customer_service/authorization_console_routes.py 与 frontend/src/shared/api/workspaceAuthorization.ts。服务端从可信上下文解析租户与业务，验证请求范围，逐操作鉴权。仅返回可见字段，无权计数即使为零也省略。游标绑定范围、已应用条件与快照。快照失效时提示并重新查询。

| GET | 契约 |
|---|---|
| /console/capabilities | 返回当前范围可用页与操作。查看人员要求名单读取权，仅同步目录要求已授权绑定。角色分配要求范围内委派权。变更审计须明确审计读取权。判定查看和导出分别依赖治理能力。 |
| /directory/nodes | 返回来源状态、观测时间、版本及授权节点的命名空间、ID、父 ID、安全标签与直属人数。经 identity/directory.py 使用 0086 的目录源、节点、成员关系。无名称时用获准外部编号或脱敏标识。 |
| /console/members 与 /console/members/{id} | 按关键词、命名空间与节点、角色 UUID、账号启用和分配状态筛选。返回身份、分配版本、范围内角色及获准详情链接。仅关联有效直属成员，排除已移除或过期关系。保留待授权成员的首次分配入口。 |
| /roles/{id} | 包含范围内功能注册表、保护项、版本、摘要和成员过滤条件。PUT 前必须取得完整可编辑集合，保留隐藏动作及两个标记。具体成员校验复用 simulation.py。 |
| /audit/changes 与 /audit/changes/{id} | 按 UTC 左闭右开时间、类别、操作人、目标或受影响成员过滤。按 created_at、id 倒序。返回列表、下一游标及同一授权快照的可选聚合。详情独立重验。 |

经 persistence/store.py 使用 audit_records（0002、0050）与动作白名单。新写入在 details 保存已验证的范围类型及 ID、唯一类别、受影响 ID、脱敏差异、结果与可用关联标识。租户事件不能依赖辅助函数的默认工作区。排除范围不可证的历史事件，标注覆盖不完整，隐藏误导性总数。禁止暴露原始详情、IP 或凭据。authorizationGovernance.ts 独立访问 /authorization/governance/decisions 及其导出。复用审计存储，本地部门存储见 5.4。

### 5.3 原子分配 · FR-8

1. POST /roles/preview 接收一个核验范围、排序去重的成员 ID 及各自预期版本、互斥的增删 UUID 集合、可选目录来源/节点/版本。逐人核验并检查目录时效。返回增权、失权、未变化项、过期时间与绑定操作者的摘要。空变更不能提交。
2. POST /members/roles/batch 带原输入、摘要、失权确认与 Idempotency-Key。按 knowledge/acl_directory.py 的目录源 → 租户版本顺序加锁，再按 UUID 顺序锁相关角色与成员。重验直属关系、时效、委派、自提权、最后管理员和实际差异。冲突整批回滚。409 重新预览，403 清除无权详情。
3. 明确增删、版本递增、会话失效、单条审计事件和重试回执同事务提交。拟在 0108 增加 role_change_receipts，以租户、范围、操作者、请求键为联合键，保存载荷摘要及事件 ID。重试先验权再返回原回执。同键异载荷拒绝。超时仅用原键重试。回滚窗口内保留回执历史。

### 5.4 本地部门与导航联动 · D1–D5

**路由。** 在 frontend/src/app 维护一份按能力过滤的页面注册表，生成侧栏子项和页签。ConsoleSidebar.tsx 与 AuthorizationManagement.tsx 共用当前路由和带离开保护的导航方法。保留 workspace-authorization 菜单前提。资源二级页延续有权访问的来源页高亮，直接进入时仅高亮父级。仅可校验且无可用页签时父级直达校验。避免双份选中状态与重复历史记录。

**存储。** 拟在 0108_role_directory 增加 local_departments（tenant_id、id、parent_id、name、normalized_name、lead_user_id、revision、retired_at）和 local_department_members（tenant_id、department_id、user_id）。主外键均带租户，用户关联 enterprise_users。名称去首尾空格、折叠大小写后，在同级有效部门中唯一，含顶层。负责人以可延迟复合外键引用直属关系。不从 0086 复制本地记录。存在本地记录时须证明可无损恢复，否则禁止降级。

**接口。** 在 core_platform/platform_services/identity/directory.py 同级新增 local_departments.py，经 authorization_console_routes.py 挂载到 /authorization。GET /directory/nodes 按来源类型、命名空间和 UUID 区分本地与同步结果。本地数据归租户，工作区仅返回获准名单投影。管理须有租户分配和拟为租户管理员配置的 directory.local.manage 功能。部门负责人和受委派工作区管理者不因身份自动获得此能力。

| 拟增接口 | 契约 |
|---|---|
| POST /local-departments | 校验名称与可选有效上级，创建空部门，返回 ID 和版本。 |
| PATCH /local-departments/{id} | 修改名称、上级、可清空的负责人，或停用空节点。拒绝成环、无效上级、无效负责人和仍有有效子部门、成员或负责人的停用。 |
| POST /local-departments/{id}/members | 对明确租户用户 ID 执行添加、移除、调动。调动须有有效目标及原归属，保留其他归属，拒绝目标重复关系。 |

**事务。** 同载荷带 preview=true 先预览。提交携带绑定操作者的摘要、预期租户目录版本及幂等键。以租户授权版本行串行化修改，复核目录图、来源和全部用户 ID，关系、版本、审计与回执原子更新。跨租户或不可见返回 404，同步源禁止写入返回 403，版本冲突或依赖阻断返回 409，输入非法返回 422。返回脱敏前后路径和影响数量。记一条租户级组织及成员变更事件，不提供审计回放写接口。

**授权边界。** 本地归属和负责人仅作为组织信息。本地 ID 不进入 0086 同步、汇报关系或知识 ACL 证明。本地调岗保持显式角色与对象决策不变。上游同步关系变化仍可能经原证明路径影响既有 ACL。来自本地的批量分配在租户锁下核对本地版本与直属关系，无需同步游标。同步来源沿用 5.3 的锁顺序及时效检查。两类来源都不向未来加入者自动授角。数据范围仅用于解释。

## 6. 改造范围

下列后端路径相对 backend/src/agent_platform。切换前逐接口核定所需功能。未分类接口默认拒绝。

| 文件 | 改造内容 |
|---|---|
| deploy/container/bootstrap.py、core_platform/platform_services/identity/{local_admin,access,permissions}.py | 引导标记、人员实时取权、机器独立权限集。 |
| core_platform/platform_services/access_control/{routes,service}.py、business_capabilities/open_platform/{enterprise,routes}.py | 统一成员服务、待授权用户、SSO 与会话续验。 |
| core_platform/authorization/{repository,business_roles,menu_access,bindings,simulation}.py | 范围内 UUID 匹配，模拟与执行共用判定。 |
| applications/customer_service/{authorization_console_routes,menu_routes,menu_registry,customer_routes,metric_routes,runtime_routes}.py | 目录、菜单前提、客户读取、会话写入、指标及运行资源检查。 |
| business_capabilities/{knowledge,memory,approval,customer_service/service_apps}/routes.py 及 knowledge/{acl,acl_reads,acl_repository}.py | 区分知识读写发布、记忆读取、审批和应用访问，保留归属及 ACL 校验。 |
| applications/platform_runtime/api/{routes,system_settings,execution_credentials}.py | 逐动作校验任务。分开处理偏好读取、系统设置变更和凭据管理。 |
| core_platform/platform_services/model_gateway/{routes,management_routes}.py、monitoring/routes.py、core_platform/tool_gateway/routes.py | 分别检查模型管理、观测和工具执行及对应资源规则。 |
| frontend/src/features/{access-control,authorization-governance}、frontend-workspace/src/main.tsx | 统一选择器、有效权限和本地化标签，移除固定角色判断及分离矩阵。 |

## 7. 迁移、验证与回滚

1. 在副本演练 0101_menu_access → 0107_workspace_delivery → 候选版本和 0107 → 候选版本。Quickstart 自动迁移前暂停授权写入、排空后台任务并保存快照、有效时点和版本。原演示记录原样保留，不依赖已移除的初始化开关。
2. 按租户、来源类型和旧 ID 建唯一映射。为每个内置定义生成租户内 UUID。保留自定义 UUID。0099 的成员行仅含 role_id 和 user_id，须从 business_roles 取原范围，重建准确关系。保留禁用状态。待授权歧义用户单独核对。同名不能合并身份。
3. 账号原角色转换为租户成员关系，两种历史角色主体统一转为 ROLE 加 UUID。保留授权 ID、效果、版本、有效期和审计引用。切换前校验唯一性。运行时停止读取 enterprise_users.role 及 business_role_members。历史绑定仅用于追溯。
4. 以 0107 为基准，原 Reader 对应 team_task.read，原 Operator 对应 team_task.submit、team_task.control（取消、重试、重跑、修订）和 team_task.review（审批、验收、退回）。`team_task.review` 与派发、控制保持独立功能码。审核沿用现有归属约束：control 接口传 `user.actor`，`get_task` 按 `created_by` 过滤，`record_decision` 的写入同样限定创建者；保留原本有权的管理员和操作员对本人合格任务的 approve/accept/return，保留状态、归属与审计身份校验。查看者与自定义角色默认不增加审核权，0101 中不存在的动作单独列出并确认差异。本期不提供他人独立复核；若后续要求独立复核，须同步调整工作流（同工作区审核人指派、仅查看所分配任务、创建人与审核人分别记录、禁止自审、存量在途任务先落实合格审核人后再撤销原审核权），不得简单删除归属判断。
5. 为三类配置令牌及两类服务账号建立独立机器权限集快照。使用独立凭据权限集标识保留原有机器规则匹配。机器不进入人员成员表，不因转换获得人员专属操作。保留凭据存储，单测禁用令牌。
6. 对账分两份导出：功能对账与最终对象决策对账（含拒绝记录），比较主体、租户、业务、工作区、目标、动作、版本及时点，未解释差异必须为零。只有能证明原访问范围且整组结果等价时才补建本地成员关系；若授予本地管理员将扩大权限，改用更窄的迁移角色或停止。发布等无法等价表达的旧隐式权限单列、逐项确认后切换，禁止默认补齐全部工作区。开放写入前验证登录、恢复和双端。新增写入前可用原始行在副本逆向还原。新增写入后须核对差异，无法表示的分配阻止降级。

7. 回滚窗口关闭条件：对账完成、回滚演练通过、备份核验成功、旧读路径与后台任务全部退出后，由发布负责人记录关闭。此后才在独立版本交付 0110 清理旧存储；Quickstart 自动升级到 head，首版迁移图不得提前包含 0110。

不引入新运行开关或模型调用。保留 Quickstart 端口、凭据配置和密码策略。单元、数据库、浏览器用例见[测试方案](04-test-plan.zh-CN.md)，证据要求见[验收方案](05-acceptance-plan.zh-CN.md)。

## 0112 后的客服权限

| 功能 | 权限和数据边界 |
|---|---|
| 客服工作台 | 查看会话需要 `conversation.read`。缺少 `agent.read` 时直接进入会话列表，跳过员工查询。总览同时要求 `conversation.read` 和 `observability.read`。 |
| 企业入口 | 遵循菜单授权。没有 `observability.read` 时仅显示获准的快捷入口，不查询企业报表。 |
| 人工协同 | 查看队列需要 `conversation.read`，变更还需 `handoff.manage`。只有 `handoff.override` 可以覆盖接管归属。 |
| 工单 | 查看需要 `ticket.read`，更新还需 `ticket.manage`。版本校验前检查租户、业务、工作区、客户渠道和会话归属。分派另需 `platform.admin`。 |
| 客服分析 | 同时要求 `conversation.read` 和 `metric.read`。缺少 `ticket.read` 或 `application.read` 时分别省略工单字段或应用分组。Token 用量需要 `observability.read`，员工指标另需 `agent.read`，费用另需 `model.read`。 |

Quickstart 默认导入官方资源，可设置 `AGENT_SEED_EXECUTION_GOVERNANCE_DEMO=false` 跳过。生产环境仍需显式开启。按范围加锁导入，写入版本完成记录后重启不会重建已移除的样例。仅将内容未修改且版本为 1 的官方团队升级为实时客服模式，保留已有草稿。没有配置 S3 时，Quickstart 将 Skill 包按带范围的对象键计算哈希，保存在应用持久化数据目录。知识库存储和生产存储规则保持不变。
