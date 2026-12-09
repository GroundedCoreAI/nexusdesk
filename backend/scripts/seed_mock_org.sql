-- Mock 组织架构：星海科技集团 + 8 个部门。
-- 幂等：id 由 uuid5 确定性生成，重复执行只会更新，不会产生重复节点。
-- 依赖：directory_nodes 的 namespace 必须先在 directory_sources 里存在。

INSERT INTO directory_sources (tenant_id, namespace, stream)
VALUES ('local', 'mock-org', 'mock-org')
ON CONFLICT (tenant_id, namespace) DO NOTHING;

INSERT INTO directory_nodes (tenant_id, namespace, id, external_id, kind, parent_id, active)
VALUES
    ('local', 'mock-org', '0703336c-dd05-5bc9-9b97-498c442674f1', '星海科技集团', 'ORGANIZATION', NULL, true),
    ('local', 'mock-org', '80f3bf49-e473-51c9-885f-77020036ce02', '客户服务部', 'DEPARTMENT', '0703336c-dd05-5bc9-9b97-498c442674f1', true),
    ('local', 'mock-org', '9126610a-eb9d-52ed-a4cc-428b07779e99', '售后客服部', 'DEPARTMENT', '0703336c-dd05-5bc9-9b97-498c442674f1', true),
    ('local', 'mock-org', '1a2d3663-01ea-5dd1-8723-99b0ad2f86bc', '财务部', 'DEPARTMENT', '0703336c-dd05-5bc9-9b97-498c442674f1', true),
    ('local', 'mock-org', '70fa0afc-18ac-5729-a175-29989cfc68b0', '运营部', 'DEPARTMENT', '0703336c-dd05-5bc9-9b97-498c442674f1', true),
    ('local', 'mock-org', '0d01e615-b211-546e-864a-13f0941068dc', '市场销售部', 'DEPARTMENT', '0703336c-dd05-5bc9-9b97-498c442674f1', true),
    ('local', 'mock-org', '5ba5426b-7807-5504-afa3-1042d145540b', '人力资源部', 'DEPARTMENT', '0703336c-dd05-5bc9-9b97-498c442674f1', true),
    ('local', 'mock-org', '935fd0b5-9397-5bf9-b963-5a130d88ad4a', '研发部', 'DEPARTMENT', '0703336c-dd05-5bc9-9b97-498c442674f1', true),
    ('local', 'mock-org', '55cffd20-8f42-507e-8420-806b84a5e2ce', '平台管理部', 'DEPARTMENT', '0703336c-dd05-5bc9-9b97-498c442674f1', true)
ON CONFLICT (tenant_id, namespace, external_id) DO UPDATE
   SET kind = EXCLUDED.kind,
       parent_id = EXCLUDED.parent_id,
       active = EXCLUDED.active;
