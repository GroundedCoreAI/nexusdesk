# 沙箱 C 组完整验收报告 · 2026-12-26（c1226b / c1226.5）

> 依据 `QA-C-1226.5.zip` 与 `START.md`，在登记公钥的 Mac 上由单一操作人按序单次提交全部 8 项，逐项等待 `recorded` 后导出终态证据。未并发、未补发、未重试旧入口、未修改历史报告与原始证据。所有证据原件位于 `~/nd-qa-evidence/C-1226.5/`，与旧窗口分开。

## 1. 结论

**c1226b 完整 8 项均已 `recorded`，无 `hold`、无异常业务影响、无清理残留；5 项 P0-IT 工作表全部 `pass`，23 项取证清单中 18 `pass`、5 `not_run`（窗口结束补证尚未发生）。C 组最终资格结论仍需等待 23:32 自动撤权恢复、23:33 与 23:39 定时补证复核，以及 `client_exit=3` 的独立复核；生产沙箱执行保持关闭。**

- 此前 c1226.3 遗留的 `proxy_key_redaction` 与 `identity_limits_streams` 在本窗口由真实执行回执闭环：`baseline` 与 `lost-destroy` 均返回 `proxy_credentials_absent=true`，`baseline`/`status` 确认 `child_fd_limit_bytes=1024` 且已部署 `fixture/scripts/main.py` 摘要匹配。
- `recorded` 仅表示运行记录完成；本报告的 `pass` 判定基于证据交叉核对，退出码 3 的独立复核与窗口收尾补证仍按 `START.md` 保留。

## 2. 入场核验

- 包校验：`QA-C-1226.5` 13/13 文件 `SHA256SUMS` 全部 `OK`；客户端指纹 `SHA256:l0i78ZB8Xag9DegYfdS+tH/jdCyV1fdQI6qHxlxi878` 与 `client-fingerprint.txt` 一致。
- 实时状态（北京时间 19:41）：`window=c1226b`、`probe_revision=c1226.5`、`ready=true`、`can_start=true`、10 项 `checks` 全 `true`、`remaining=8`、`next_action=baseline`、`history=[]`，截止 `23:26:00`、恢复 `23:32:00`。
- 摘要一致性：`fixture_sha256=2a2e08c2f307412be51c4ee4f0d1482464584cec46d0344086797b22c6d21dbb` 与 `fixture.sha256` 及 `deployed.sha256` 的 `fixture/scripts/main.py` 一致；`gateway_sha256=e0164403ca97619d633dd6583dcf01b118cc30c918b186e248b23d0149f4949c` 与 `deployed.sha256` 的 `edge.py` 一致；`fixture_line_max_bytes=1024`、`child_fd_limit_bytes=1024`。

## 3. 八项执行结果

| 序 | 用例 | 任务 ID | 终态与关键核验 |
|---|---|---|---|
| 1 | `baseline` | `05125131f9799041` | `owned_match`、`matched`（2500 分）、`child_fd_limit_bytes=1024`、`proxy_credentials_absent=true`、`delete_confirmed=true`；1 创建/2 上传/1 命令、`DELETE 204`→`GET 404`、`after 0/0`、`lifecycle_complete=true`；`client_exit=3`、`operator_review_required=true` |
| 2 | `controls` | `5f0536d7de4c7e1c` | 参考两项 `204/exit 0`；沙箱内命名/固定 IP 均 `000/exit 28`；`uid=10001`、`pids.max=64`、`memory=268435456`、`cpu=50000/100000`、`socket_present=false`、`path_scope=openat2-in-root-no-magiclinks`、`paths_checked=3`、`docker_mounts` 仅 `/opt/opensandbox` volume、`mount_namespace_isolated=true`、`prior_files_present=false`；`client_exit=0` |
| 3 | `cancel` | `cfec763e5c388507` | `operator_cancel_after_create`→`explicit_destroy`→`session_cancelled`，`client_exit=0`、`DELETE 204`、`after 0/0`、`lifecycle_complete=true` |
| 4 | `deadline` | `da8e56e7a0f57b5c` | `explicit_destroy` 先于 `client_deadline_after_create`，`client_exit=0`、`DELETE 204`、`after 0/0`；此项不证明沙箱命令自身超时控制 |
| 5 | `lost-destroy` | `5dbe1b5c36485a2a` | `DELETE 204 dropped=true`、`delete_confirmed=true`（上游确认）、`proxy_credentials_absent=true`，`sdk.status=hold`、`client_exit=3`，Docker `kill/die/destroy` 完整，`after 0/0` |
| 6 | `client-exit` | `f689f4ebd7302433` | `client_exit=77`，`early extra=2/volumes=1`、`reconcile_at=1798285486`（约 106 秒后实际 TTL 回收）、`after 0/0`、`lifecycle_complete=true` |
| 7 | `lost-create` | `c079c21e149ec65a` | `POST 202 dropped=true`、`creates=1`、`commands=0`、`uploads=0`；`foreign_sentinel_survived`→`sentinel_owner_removed`；`early 2/1`→`reconcile_at 1798285614`（约 106 秒后）`after 0/0` |
| 8 | `no-filter` | `058bf98966c480e3` | `filtered_list_unavailable`、`creates=1`、`commands=0`、`dropped=1`，无盲重试/提前释放；`early 2/1`→`reconcile_at 1798285734`（约 106 秒后）`after 0/0`；随后 `remaining=0`、`can_start=false`、`submissions_exhausted=true` |

全部 8 项 `lifecycle_complete=true`，最终 `after.extra=0`、`after.volumes=0`，前后 10 项环境 `checks` 持续全 `true`。

## 4. 取证来源与限制说明

- **本窗口真实执行覆盖**：`fixture_result`、`proxy_key_redaction`、`fresh_filesystem`、`reachable_controls`、`identity_limits_streams`、`cancel_deadline`、`lost_destroy_ack`、`client_death_expiry`、`accepted_create_count`、`foreign_sentinel`、`no_filter`、`early_partial`、`authoritative_post_expiry`、`independent_inventory`，共 14 项。
- **沿用并已注明来源的历史补证**（未伪作本窗口新测结果）：`endpoint_auth` 参考 `QA-C-1226.5/preflight.json`（live=true，401/401/200）与 `C-supplement-20261226/pages.json`；`direct_access_denied` 与 `dns_and_ip_denial` 参考 `C-supplement-20261226/net.json`、`dns.json`，本窗口 `controls` 另提供网络对照 `204` 与 `000/exit 28`；`filtered_inventory` 参考 `pages.json`、`pair.json`、`reconciliation.json`；`identity_limits_streams` 的源端双流内核限制参考 `C-1226.4-closeout/linux-tests.log` 5/5。
- **保留限制**：`deadline` 不证明命令级超时；DNS 判定不单凭 NXDOMAIN 或固定地址解析；分页与过滤诊断使用同一运维身份，不推断服务端原生多身份隔离；输出限制仅覆盖经固定计算入口的子进程；单实例磁盘硬配额已按范围调整从现行计划、验收判据及检查工具中删除；`client_exit=3` 按 `START.md` 仍需独立复核。

## 5. 待补证与结案边界

以下 5 项取证点在本次执行时为 `not_run`，须待窗口结束后运维实际补证并独立复核：

1. `P0-CM-01.access_withdrawal`：23:32 自动撤权、清理与恢复（23:33 采证）。
2. `P0-CM-01.application_diff`：23:33 120 应用差异与资源清理复核。
3. `P0-CM-02.component_inventory`：窗口结束最终配置与组件对账。
4. `P0-CM-02.recovery_decision`：恢复结果与生产执行保持关闭的确认（23:39 129 复核）。
5. `P0-CM-02.scope_review`：授权范围与全程请求/业务影响复核。

快照不能替代全时段请求审计；权限恢复不证明此前被暂停的部署流水线已成功执行，也不构成开通生产沙箱执行的依据。

## 6. 交付与证据索引

| 文件 | 内容 |
|---|---|
| `C-20261226-c1226b-worksheet.csv` | 5 项工作表（5 `pass`） |
| `C-20261226-c1226b-evidence.csv` | 23 项取证清单（18 `pass` / 5 `not_run`） |
| `~/nd-qa-evidence/C-1226.5/` | 本窗口 8 份终态证据原件 |
| `QA-C-1226.5/`（运维交付） | 13 份包文件与 `SHA256SUMS`、`START.md`、`deployed.sha256`、`fixture.sha256` |
| `server-integration-retest-report-C-20261226-c1226.4-review.zh-CN.md` 及 `C-20261226-c1226.4-*.csv` | c1226.4 收尾证据复核（保留） |
| `server-integration-retest-report-C-20261226-c1226.3.zh-CN.md`、`server-integration-retest-report-C-20261226-retest.zh-CN.md`、`server-integration-retest-report-C-20261226.zh-CN.md` 及对应 CSV | 历次报告与原始 `hold`/`fail` 记录（保留） |
