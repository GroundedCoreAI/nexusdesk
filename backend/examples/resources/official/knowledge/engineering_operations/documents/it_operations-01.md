# Linux 参考指南

> 状态：样板 · 待业务负责人审核 · 非生产制度文件｜来源类型：官方标准 / 上游项目官方文档｜核对日期：2026-12-15｜适用版本：RFC/ISO/官方项目文档 2026-12 核对版｜生效日期：审核通过后由维护人填写

## 适用范围

用于服务器日常巡检、权限与进程管理、服务启停与日志查看，覆盖文件系统层次、用户权限、常见诊断命令。面向运维与开发者排障场景，不替代发行版手册。

## 前置条件

具备目标主机的合法访问与最小必要权限；记录发行版与内核版本（uname -a、/etc/os-release）；变更类操作需确认回滚方式与维护窗口。

## 操作步骤

1. 按 FHS 定位文件：配置在 /etc，可变数据在 /var，程序与库在 /usr，临时文件在 /tmp；不要向系统目录写入应用数据。
2. 用最小权限操作：日常用普通账号，提权用 sudo；检查文件属主、属组与位权限（ls -l），对敏感文件收紧到最小可读范围。
3. 查看资源与服务状态：用 ps/top 看进程与 CPU，free 看内存，df/du 看磁盘，ss 看监听端口；systemd 服务用 systemctl status 与 journalctl -u 查日志。
4. 变更前后留痕：修改配置前备份，记录命令与时间；用 systemctl 重启服务后确认状态与端口恢复。
5. 定期巡检与清理：检查磁盘增长、失败登录、异常计划任务与过期证书，形成可复核的巡检记录。

## 验证方法

变更后用相同命令复测状态；核对服务是否监听预期端口、日志是否出现新错误；用 id 与 sudo -l 确认权限边界；关键配置改动通过版本库与 diff 复核，而非手工记忆。

## 限制与风险

命令输出随发行版与内核版本变化，务必以目标系统 man 手册为准；直接修改系统文件或强杀进程可能造成服务中断。删除操作不可轻易撤销，生产环境执行前须确认影响范围与备份。

## 依据与生效

- Linux man-pages project（命令与系统调用手册，如 man 7 inode、man 1 ps）https://www.kernel.org/doc/man-pages/
- Filesystem Hierarchy Standard 3.0（目录结构与用途，/etc /var /usr 等）https://refspecs.linuxfoundation.org/fhs.shtml
- systemd Documentation — systemctl / journalctl（服务管理与日志查询）https://www.freedesktop.org/wiki/Software/systemd/
- The Linux Documentation Project — Linux Administrator's Guide

- 适用版本：RFC/ISO/官方项目文档 2026-12 核对版；当前状态为样板 · 待业务负责人审核 · 非生产制度文件。
- 本文件为公开资料摘编与通用操作参考，不构成企业正式制度或法律意见；正式使用前须由业务与合规负责人审核并填写生效日期。
