# Phase 7 · Unified role directory and console review

> 2026-12-18 · The implementation review separates global definition changes from local grants. The former require a tenant administrator. The latter use the selected business and workspace. The original deliberations below are retained for traceability.

> Created 2026-12-15 · Revised 2026-12-16 · [Technical design](03-technical-design.md) · [Response](09-design-review-response.md) · [Console](10-console-design.md)

The owner adopted the role model and selected the four-view integration. The detailed console design is finalized. This record grants no deployment approval. The original Chinese review below preserves the alternatives considered before each decision.

| Decision | Adopted constraint | Console consequence |
|---|---|---|
| P1 · A | Product-versioned built-ins remain fixed. Combinations may add capabilities. | Attribute each extra action to its contributor. |
| P2 · B | Only allowlisted metadata can inherit. Delegation is independent. | A visible workspace does not confer access to its roster. |
| P3 · A | A matching deny prevails. Adding a role may reduce access. | Require confirmation of the current loss preview and recheck before commit. |
| P4 · B | Tenant administration grants no implicit business data access. | Verify READ against a governed library with local rights and policy. |
| P5 · A | Retain eligible creator review for existing tasks. | Keep review distinct from dispatch and control. |

The design retains tenant UUID validation, independent machine profiles, safe first assignment, last-admin protection, single-use recovery and both migration rehearsals. Check privilege gains even when removing a deny. Retire roles atomically and defer 0110 until the rollback window closes.

## Final console decisions · 2026-12-16

| ID | Adopted scope | 定案范围 |
|---|---|---|
| D1-B | Maintain local departments alongside read-only synchronized branches. | 本地部门可建、改、停用、设上级和负责人、增删调动成员，同步部门只读。 |
| D2-A | Assign roles to explicit current members only. | 批量只授予明确选中的当前成员，无自动继承。 |
| D3-A | Explain actual scope without adding row-level policies. | 仅解释真实范围，不新建行级权限策略。 |
| D4-B | Synchronize four sidebar children with the four tabs. | 组织与权限下四个子菜单与顶部页签同步。 |
| D5-A | Inspect changes and decisions without one-click rollback. | 变更与判定分开追溯，不提供一键回滚。 |

## Console review · 2026-12-16

Local organization edits change only explicit local links. Synced departments remain read-only. Batch assignment affects explicit IDs only. Scope is an explanation of existing policy. Change history and decision metadata require separate permissions. The review must cover stale directory data, incomplete audit history and verification-only bookmarks through AC-6–11. See the [test plan](04-test-plan.md) and [acceptance plan](05-acceptance-plan.md).

---

# 第 7 阶段 · 设计评审：统一角色目录方案

> 修订于 2026-12-16 · 以下保留原评审推演，各项以定案段为准。
> 评审日期 2026-12-15 · 基线 `integration@9a424f2` · 状态：五项业务决策已采纳（A / B / A / B / A），设计可定稿
> 关联：[业务目标](01-business-goals.zh-CN.md) · [需求](02-requirements.zh-CN.md) · [技术设计](03-technical-design.zh-CN.md) · [测试方案](04-test-plan.zh-CN.md) · [验收方案](05-acceptance-plan.zh-CN.md) · [评审回复](09-design-review-response.zh-CN.md)

> 本文是设计评审结论，聚焦设计模型与业务语义。不是验收通过证明，不授权实施。

## 0. 评审结论

当前方案（三个内置角色 + 统一角色目录 + 范围化成员与权限）**设计自洽，可行**。角色定义归租户、成员与权限关联携带范围、同一角色跨工作区复用三条原则成立，数据模型的外键前提均已核对：`enterprise_users(tenant_id,id)` 唯一键存在（0086），`tenant_workspaces` 主键存在（0045）。

前几轮讨论的核心问题已被方案吸收：主体类型分裂（统一为 ROLE + UUID）、机器凭据独立权限集（§7.5）、应急恢复链（§3.4）、最后管理者复查覆盖 SSO（§3.3）、待授权悖论（§4）、租户保留作用域（§2）、两条升级路径（§7.1）。这些不再是风险。

**五项设计取舍已由项目方采纳，组合为 A / B / A / B / A（依据[评审回复](09-design-review-response.zh-CN.md)），阻塞解除，设计可定稿。** 采纳结论与配套约束见第 2 节，五项观察项的处理意见见第 3 节。本文不涉及测试覆盖、文档状态或交付物问题。

## 1. 已关闭的旧风险

| 旧风险 | 关闭方式 | 设计位置 |
|---|---|---|
| `ROLE` 字符串与 `BUSINESS_ROLE` UUID 双主体 | 统一为 ROLE + UUID，写入校验租户归属 | §2、§7.3 |
| 机器凭据与人员角色绑定 | 独立权限集快照，`credential-profile` 标识，不进成员表 | §7.5 |
| 最后一个管理员被移除导致锁死 | 提交前加锁复查，覆盖 SSO 与并发；应急凭据恢复 | §3.3、§3.4 |
| 待授权用户无法被首次分配 | 凭启用的租户身份直接分配首个角色 | §4 |
| 租户级操作无法用角色表达 | `(tenant,'*','*')` 保留作用域 | §2 |
| 0101 与 0107 两条升级路径差异 | 两条路径对账，0101 缺失动作单独报批 | §7.1、§7.4 |

## 2. 业务决策（已定案）

五项决策采纳组合 **A / B / A / B / A**。每项下方记录定案结论与配套约束，作为开发写入 R1–R4 与表结构的依据。

### P1 · 内置角色的语义（定案 A）

三个属性互相抵消：**受保护**（名称、编码、基础功能不可改，R1/§3.2）、**可配置**（`role_actions` 可按范围增删，§2/§5）、**可组合**（任意内置与自定义叠加，R1/FR-3）。

叠加后果：内置角色从"能力承诺"退化为"名称保护"。查看者可被配上管理员能力，仍叫查看者、仍受保护；同名角色在不同租户/范围含义不同。G2"按范围解释权限"的锚点从概念变成某个 UUID 在某个范围的配置，跨租户审计与岗位模板失去统一口径。

| 选项 | 内容 | 代价 |
|---|---|---|
| A（建议） | 内置功能集全局固定、不可增删；范围差异全部交给自定义角色 | 灵活性下降，需更多自定义角色 |
| B | 明说内置只是带名称保护的可配置起点 | 接受同名不同义，G2 解释失去锚点 |

**定案 A。** 内置功能按产品版本固定、跨租户一致；`role_actions` 仅允许编辑自定义功能，界面禁用内置功能编辑、服务端拒绝写入。基础功能变更随产品版本评审并提供差异清单。内置角色只贡献其固定能力：查看者仅读取，叠加"知识编辑"后编辑权归因于后者，成员页显示实际可写。**若业务要求"查看者绝不能写"，需另设互斥约束——该项未在本期定案范围，如提出须作为新决策项评审。**

### P2 · "租户可继承的工作区功能"集合（定案 B）

§2 要求租户分配提供"明确可继承的工作区功能"，本地分配不能激活租户操作。但 `role_actions` 只有 `delegable` 一个维度，没有"可继承"标记，全文未定义该集合。

这是 G3/US-3"受委派管理者不因此获得租户管理权"的反向边界。集合为空则常驻系统管理员在每个工作区都无法做事（违背 R3）；集合为全部则单向隔离失效、工作区边界形同虚设。

| 选项 | 内容 | 代价 |
|---|---|---|
| A | 租户分配不继承任何工作区功能 | 系统管理员需逐工作区授权 |
| B（建议） | 定义可继承白名单（如读取类可继承、写与审批不可继承），作为 `role_actions` 独立维度 | 需逐功能归类并迁移 |
| C | 全部继承 | 回到租户管理员穿透所有工作区 |

**定案 B，首批小范围清单。** 有效功能定义增加相互独立的 `inheritable` 与 `delegable`，默认均为 false；内置功能由产品目录维护，自定义功能存 `role_actions`；注册表限定允许继承的功能，自定义配置不得越界。二者互不推导。首版归类：

| 分类 | 首版规则 |
|---|---|
| 租户管理 | 成员管理、系统设置变更、租户角色定义管理要求租户分配 + 对应租户功能；选工作区不能授予 |
| 可继承元数据 | 仅工作区名称/ID 与权限目录元数据，新增 `workspace.metadata.read`、`authorization.catalog.read`；排除成员列表、统计数量、规则详情、业务内容 |
| 工作区显式授权 | 会话、工单、知识、团队任务、审批、导出、工作区凭据及业务写操作须本地分配；不凭 `read` 后缀自动继承 |

初始化后的租户管理员可配置工作区、任命首位工作区管理者，无需先读业务数据；新增业务访问授予独立的合格接收人。唯一管理员不得通过创建角色再分配给自己绕过自提权校验（见观察项 1）。

### P3 · DENY 一票否决在多角色下的业务后果（定案 A）

旧模型一人一角色，DENY 优先只作用于单角色与非角色主体。新模型允许任意组合后，**增加一个角色可能减少权限**——新角色的 DENY 击败原有角色的 ALLOW。R1 的"重叠提示"针对无害的并集冗余，未覆盖有害的 DENY 冲突。极端场景：租户管理员被加授查看者角色，查看者的 DENY 击败管理员的 ALLOW。

| 选项 | 内容 | 代价 |
|---|---|---|
| A（建议） | 接受该语义，保存前强提示"新增此角色导致 X 从允许变拒绝" | 用户需理解 DENY 传递性 |
| B | 按主体类型优先级判定（USER > 自定义 > 内置） | 改变 G4 的升级等价性基准 |

**定案 A。** 保留同范围、目标、版本、动作、有效时点内的拒绝优先，不按角色来源排序，拒绝优先于前置条件与恢复入口之后执行。保存契约增加失权确认：预览返回失权、增权、决定性来源、范围、版本及服务端预览摘要；存在失权时须明确确认，确认绑定操作者、拟变更内容与预览结果；提交时重算，成员/规则/有效期变化导致结果不同返回 409 并要求重新预览，确认不绕过鉴权。移除拒绝导致的增权同样走委派校验。若某变更将切断最后管理通道，提交前阻止。

### P4 · 租户级分配是否获得工作区资源访问（定案 B）

§2 规定资源规则只绑定真实工作区，租户功能存于 `role_actions`；§4 要求功能与资源双条件通过。叠加结果是租户级分配"有功能无资源"：持有 `knowledge.publish` 却无任何知识库 ALLOW 规则，无法发布。§2 的"创建工作区时初始化本地基础权限"只对新建生效，存量工作区取决于旧 `ROLE=admin` 规则是否完整转换。若升级对账只比功能决策不比资源决策，租户管理员失权不会被发现（绕过 G4）。

| 选项 | 内容 | 代价 |
|---|---|---|
| A | 租户级分配生成所有工作区资源规则，新建工作区自动补齐 | 通配资源规则与知识版本处理复杂 |
| B（建议） | 否——租户管配置与成员，业务资源访问单独在工作区授权 | 与 P2 的"本地不能激活租户操作"对称；需在对账中单列资源决策 |

**定案 B。** 单凭租户成员关系不命中工作区资源规则；工作区有效分配、所需功能与适用资源策略必须共同满足，个人及组织规则也不能绕过功能前提。新工作区不自动产生资源授权，已有工作区规则保留原目标与效果。

**修正评审示例的事实错误**：原设计 §4 用"按知识库 X 授权 knowledge.publish"举例不成立——`AclAction` 仅 `READ`/`SEARCH`（`acl.py:14`），发布接口依赖 `user: Admin`（`routes.py:515`），现有 ACL 无法表达按库 PUBLISH。双重校验示例改用纳管知识库的 READ。若需按库控制发布，须先新增发布策略与迁移；禁止将读取权解释为发布权或在缺少策略时放行。

升级对账分两份导出：功能对账与最终对象决策对账（含拒绝记录），比较主体、租户、业务、工作区、目标、动作、版本、时点。只有能证明原访问范围且整组结果等价时才补建本地成员关系；若授予本地管理员将扩大权限，改用更窄的迁移角色或停止。发布等无法等价表达的旧隐式权限单列、逐项确认后切换，禁止默认补齐全部工作区。

### P5 · "操作员即审批人"是否借机修正（定案 A，本期）

代码事实：当前 `approve/accept/return` 与 `cancel/retry/revise` 共用 control 接口与 `Operator` 依赖（`routes.py:1046-1061`），旧系统中所有操作员都能审批。方案引入独立 `team_task.review` 功能码（§7.4），却将其整体映射给 Operator，旧缺陷被固化进新模型。对要求职责分离的组织，新模型无现成岗位划分：自定义角色不自动获得任务功能（§7.4），需从零配置。

| 选项 | 内容 | 代价 |
|---|---|---|
| A | 维持现状，Operator 得到 review | 升级等价性最简单 |
| B | 审批独立成岗位，Operator 只保留 submit/control | 需明确旧 Operator 审批权在升级中如何处置，对账复杂度上升 |

**定案 A（本期），但 `team_task.review` 与派发、控制保持独立功能码。** 采纳 A 而非 B 的代码依据：审核链路三重绑定创建者——control 接口传 `user.actor`（`routes.py:1051`）、`get_task` 按 `created_by=:actor` 过滤（`teams.py:469`）、`record_decision` 的 UPDATE 带 `WHERE created_by=:actor`（`teams.py:621`）。在本期直接撤销操作员审核权会导致在途任务无人可审。以 0107 为基准，保留原本有权的管理员和操作员对本人合格任务的 approve/accept/return，保留状态、归属与审计身份校验；查看者与自定义角色默认不增加审核权；0101 缺少的任务动作单列差异。**本取舍不提供他人独立复核能力。** 若后续要求独立复核，改选 B 并同步调整工作流（同工作区审核人指派、仅查看所分配任务、创建人与审核人分别记录、禁止自审、存量在途任务先落实合格审核人后再撤销原审核权），不能简单删除归属判断。

## 3. 设计层观察项（已答复，供实现时落实）

以下不是取舍题，是方案中已表述但需实现时保持一致的语义。项目方已采纳 09 文档第 3 节的全部处理意见：

1. **自提权偏序**：§3.3 的"新增权利须在操作者可委派范围内、拒绝直接或经共享角色自扩权、无法证明包含关系则拒绝"方向正确。实现时须覆盖"移除 DENY"和"新增 delegable 标志"两类扩权——方案已列出，不要遗漏。
2. **租户 "可继承" 与 "delegable" 两个维度的区分**：P2 定案后，`role_actions` 需同时表达"可委派"与"可继承"，二者不可混用。
3. **停用角色的快照一致性**：§4 要求成员、功能、菜单、资源查询在一致快照中排除停用角色。四套存储的版本刷新必须同事务，否则出现"功能已撤销、资源仍放行"的窗口。
4. **恢复会话的边界**：§3.4 规定恢复会话只能重建租户 Admin 分配、立即撤销并要求正常登录。实现时须确保恢复会话不能调用任何其他接口。
5. **0110 清理的触发条件**：§7.6 说回滚窗口结束后清理旧存储，但未定义触发事件。定案处理：对账完成、回滚演练通过、备份核验成功、旧读路径与后台任务全部退出后，由发布负责人记录关闭回滚窗口；此后在独立版本交付 0110，首版迁移图不得提前包含它（Quickstart 会自动升级到 head）。

## 4. 四页整合复核 · 2026-12-16

五项决策和观察已写入技术设计。项目方确认保留权限语义，按[四页交互设计](10-console-design.zh-CN.md)整合。组织检索不改变成员关系，批量仅针对明确 ID，数据范围解释已有策略，变更历史与判定元数据分别鉴权。详细设计已定稿，按 AC-6–11 核对目录过期、历史不完整和仅校验权限的书签等情况。此记录不代表实施或验收完成。
