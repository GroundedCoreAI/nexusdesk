# 网络诊断参考指南

> 状态：样板 · 待业务负责人审核 · 非生产制度文件｜来源类型：官方标准 / 上游项目官方文档｜核对日期：2026-12-15｜适用版本：RFC/ISO/官方项目文档 2026-12 核对版｜生效日期：审核通过后由维护人填写

## 适用范围

用于定位连通性、DNS 解析、端口监听与链路故障：按层次从物理连通到应用端口逐步排查。适用于 Linux/容器网络的基础诊断，不覆盖复杂路由与 BGP 场景。

## 前置条件

记录源与目标地址、端口、协议与预期结果；确认是否有防火墙、代理或安全组策略；在变更窗口内操作，避免对生产链路做破坏性测试。

## 操作步骤

1. 先验证本机与网关：用 ip addr/ip route 看地址与路由，ping 网关确认基础连通；ICMP 被禁时不可用 ping 结论否定 TCP 可达性。
2. 检查 DNS：用 dig/nslookup 确认域名解析到预期地址，注意 ttl 与缓存；必要时对比不同解析服务器结果。
3. 检查端口与监听：目标侧用 ss -lntp 确认服务监听地址与端口（注意 0.0.0.0 与 127.0.0.1 的差别）；源侧用 curl -v 或 nc 测试 TCP 连接与 TLS 握手。
4. 定位链路： traceroute/mtr 观察逐跳延迟与丢包，区分本地网络、运营商与目标侧问题；对容器网络核对网桥、端口映射与安全组。
5. 留存证据：记录命令、时间、输出与变更，按‘现象—假设—验证—结论’形成排障记录。

## 验证方法

用至少两种工具交叉验证同一结论（如 curl 与 ss）；对比故障时与正常时的输出差异；修复后用相同步骤复测；确认私有地址与公网地址的使用符合 RFC 1918 预期。

## 限制与风险

ping 不通不等于服务不可用，ICMP 常被视为低优先级或被丢弃；单次 traceroute 的跳点延迟可能误导，需多点多次采样。防火墙、负载均衡与代理会改变路径表现，结论需结合拓扑理解。

## 依据与生效

- RFC 9293: Transmission Control Protocol (TCP) https://www.rfc-editor.org/rfc/rfc9293
- RFC 792: Internet Control Message Protocol (ICMP，ping/traceroute 依据) https://www.rfc-editor.org/rfc/rfc792
- RFC 1918: Address Allocation for Private Internets（私有地址段）https://www.rfc-editor.org/rfc/rfc1918
- RFC 9499: Domain Names - Concepts and Facilities（DNS 基础）https://www.rfc-editor.org/rfc/rfc9499

- 适用版本：RFC/ISO/官方项目文档 2026-12 核对版；当前状态为样板 · 待业务负责人审核 · 非生产制度文件。
- 本文件为公开资料摘编与通用操作参考，不构成企业正式制度或法律意见；正式使用前须由业务与合规负责人审核并填写生效日期。
