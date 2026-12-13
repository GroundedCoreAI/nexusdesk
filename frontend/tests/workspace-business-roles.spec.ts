import { expect, test } from '@playwright/test';

test('roles page manages business roles and opens resource policy for the selected workspace and role', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('agent-platform-language', 'zh-CN'));
  const workspace = 'support';
  const role = { id: 'returns-role', name: '售后授权', retired_at: null as string | null };
  const member = { id: 'member-one', name: '售后坐席', role: 'operator', enabled: true, identities: [] };
  let created = false;
  let assigned = false;
  let connectorRule: { status: string; id: string; subject_id: string; resource_id: string } | undefined;

  await page.route('**/api/v1/**', async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace('/api/v1', '');
    const method = request.method();
    if (path === '/me') return route.fulfill({ json: { role: 'admin', tenant: 'local' } });
    if (path === '/policy') return route.fulfill({ json: { tool_allowed_hosts: [] } });
    if (path === '/roles') return route.fulfill({ json: { items: [{ name: 'admin', permissions: ['member.read'] }] } });
    if (path === '/permissions') return route.fulfill({ json: { items: [{ code: 'member.read' }] } });
    if (path === '/members') return route.fulfill({ json: { items: [member], total: 1, counts: { total: 1 } } });
    if (path === '/members/' + member.id) return route.fulfill({ json: member });
    if (path === '/authorization/workspace/member-roles') {
      expect(request.headers()['x-workspace-id']).toBe(workspace);
      return route.fulfill({ json: { items: assigned ? [{ ...role, member_id: member.id }] : [] } });
    }
    if (path === '/knowledge-workspace/search-library-choices') return route.fulfill({ json: { items: [] } });
    if (path === '/assistant-profiles') {
      expect(request.headers()['x-workspace-id']).toBe(workspace);
      return route.fulfill({ json: { items: [] } });
    }
    if (path === '/authorization/workspace/workspaces') {
      return route.fulfill({ json: { items: [{ workspace_id: workspace, name: '售后工作区' }, { workspace_id: 'training', name: '培训工作区' }] } });
    }
    if (path.startsWith('/authorization/workspace/') && request.headers()['x-workspace-id'] === 'training') {
      return route.fulfill({ json: { items: [] } });
    }
    if (path.startsWith('/authorization/workspace/')) {
      expect(request.headers()['x-workspace-id']).toBe(workspace);
    }
    if (path === '/authorization/workspace/roles') {
      if (method === 'POST') {
        role.name = request.postDataJSON().name;
        created = true;
        return route.fulfill({ status: 201, json: role });
      }
      return route.fulfill({ json: { items: created ? [role] : [] } });
    }
    if (path === '/authorization/workspace/roles/' + role.id) {
      if (method === 'PATCH') {
        role.name = request.postDataJSON().name;
        return route.fulfill({ json: role });
      }
      role.retired_at = new Date().toISOString();
      return route.fulfill({ status: 204 });
    }
    if (path === '/authorization/workspace/roles/' + role.id + '/members') {
      return route.fulfill({ json: { items: assigned ? [member] : [] } });
    }
    if (path.endsWith('/members/' + member.id)) {
      assigned = method === 'PUT';
      return route.fulfill({ status: 204 });
    }
    if (path === '/authorization/workspace/libraries') return route.fulfill({ json: { items: [] } });
    if (path === '/authorization/workspace/resources') {
      return route.fulfill({ json: {
        workspace_id: workspace, authorization_mode: 'enforce', items: [
          { resource_type: 'TOOL', resource_id: 'tool:customer.ticket.lookup', resource_version: 'v1', action: 'INVOKE' },
          { resource_type: 'CONNECTOR', resource_id: 'connector:platform-builtin', resource_version: 'v1', action: 'INVOKE' },
        ],
      } });
    }
    if (path === '/authorization/workspace/grants') {
      const query = new URL(request.url()).searchParams;
      const type = query.get('resource_type');
      if (type === 'CONNECTOR' && query.has('resource_id') && query.get('resource_id') !== 'connector:external') {
        expect(query.get('resource_id')).toBe('connector:platform-builtin');
        expect(query.get('resource_version')).toBe('v1');
        expect(query.get('subject_id')).toBe(role.id);
        expect(query.get('subject_type')).toBe('BUSINESS_ROLE');
      }
      return route.fulfill({ json: { items: type === 'CONNECTOR' && connectorRule ? [connectorRule] : [] } });
    }
    if (path === '/agents/tool-catalog') return route.fulfill({ json: { connectors: [
      { id: 'platform-builtin', kind: 'builtin', name: null, tools: [{ display_name: '客服工单' }] },
      { id: 'external', kind: 'collection', name: '外部库存', tools: [] },
    ] } });
    if (path === '/authorization/grants' && method === 'POST') {
      expect(request.headers()['x-workspace-id']).toBe(workspace);
      const body = request.postDataJSON();
      expect(body).toMatchObject({
        resource_type: 'CONNECTOR', resource_id: 'connector:platform-builtin', resource_version: 'v1',
        subject_type: 'BUSINESS_ROLE', subject_id: role.id, action: 'INVOKE', effect: 'ALLOW',
      });
      connectorRule = { ...body, id: 'connector-rule', status: 'ACTIVE' };
      return route.fulfill({ status: 201, json: { id: 'connector-rule' } });
    }
    if (path === '/authorization/grants/connector-rule' && method === 'DELETE' && connectorRule) {
      expect(request.headers()['x-workspace-id']).toBe(workspace);
      connectorRule.status = 'REVOKED';
      return route.fulfill({ status: 204 });
    }
    return route.fulfill({ json: [] });
  });

  const dropdown = page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden)');
  const dialog = page.getByRole('dialog');
  await page.goto('/#/roles?tab=platform&workspace=' + workspace);
  await expect(page.getByText('内置平台角色权限矩阵')).toBeVisible();
  await expect(page.getByText('member.read', { exact: true })).toBeVisible();
  await page.getByRole('tab', { name: '业务角色', exact: true }).click();
  await page.getByRole('button', { name: '创建业务角色' }).click();
  await dialog.getByRole('textbox', { name: '角色名称' }).fill(role.name);
  await dialog.getByRole('button', { name: '创建业务角色' }).click();
  const roleRow = page.getByRole('row').filter({ hasText: role.name });
  await expect(roleRow).toBeVisible();

  await page.getByRole('tab', { name: '成员管理', exact: true }).click();
  await page.getByRole('button', { name: '管理成员', exact: true }).click();
  await expect(page).toHaveURL(/member=member-one$/);
  await dialog.getByRole('combobox', { name: '业务角色', exact: true }).click();
  await dropdown.getByText(role.name, { exact: true }).click();
  await dialog.getByRole('button', { name: '分配业务角色' }).click();
  await dialog.getByRole('button', { name: role.name, exact: true }).click();
  await expect(page).toHaveURL(/section=roles&role=returns-role$/);
  await expect(dialog.getByRole('button', { name: member.name, exact: true })).toBeVisible();
  await dialog.getByRole('button', { name: '配置资源权限' }).click();
  await expect(page).toHaveURL(/workspace=support&section=resources&role=returns-role$/);
  await expect(page.getByRole('tab', { name: '工具', exact: true })).toHaveCount(0);
  await page.getByRole('tab', { name: '连接器', exact: true }).click();
  await page.locator('.authorization-rule-actions').getByRole('button', { name: '验证权限', exact: true }).click();
  await expect(dialog.getByRole('button', { name: '验证连接器调用' })).toBeVisible();
  await dialog.getByRole('button', { name: '关闭', exact: true }).click();

  await page.getByRole('tab', { name: '连接器', exact: true }).click();
  const connectorTab = page.getByRole('tabpanel', { name: '连接器', exact: true });
  await connectorTab.getByRole('combobox', { name: '选择连接器或工具', exact: true }).click();
  await dropdown.getByText('外部库存', { exact: true }).click();
  await expect(connectorTab.getByText('尚未接入授权校验')).toBeVisible();
  await expect(page.locator('.authorization-rule-actions').getByRole('button', { name: '新增授权' })).toBeDisabled();
  await connectorTab.getByRole('combobox', { name: '选择连接器或工具', exact: true }).click();
  await dropdown.getByText('平台内置 · 连接器整体', { exact: true }).click();
  await page.locator('.authorization-rule-actions').getByRole('button', { name: '新增授权', exact: true }).click();
  await expect(dialog.getByText(role.name, { exact: true })).toBeVisible();
  await dialog.getByRole('button', { name: '新增授权', exact: true }).click();
  const ruleRow = connectorTab.getByRole('row').filter({ hasText: '平台内置' }).filter({ hasText: '售后授权' });
  await expect(ruleRow).toBeVisible();
  await ruleRow.getByRole('button', { name: '查看详情', exact: true }).click();
  await expect(dialog.getByText('connector:platform-builtin', { exact: true })).toBeVisible();
  await dialog.getByRole('button', { name: '关闭', exact: true }).click();
  await connectorTab.getByRole('button', { name: '清除筛选' }).click();
  await ruleRow.getByRole('button', { name: '撤销', exact: true }).click();
  await page.getByRole('tooltip').getByRole('button', { name: /确\s*定/ }).click();
  await expect(ruleRow).toContainText('已撤销');

  await page.goto('/#/workspace-authorization?workspace=support&section=resources&resource=connector&role=returns-role');
  await page.reload();
  await expect(page.getByRole('tab', { name: '连接器', exact: true })).toHaveAttribute('aria-selected', 'true');
  await expect(page.getByText(role.name, { exact: true }).first()).toBeVisible();
  await page.getByRole('combobox', { name: '工作区', exact: true }).click();
  await dropdown.getByText('培训工作区', { exact: true }).click();
  await expect(page).toHaveURL(/workspace=training&section=resources$/);
  await expect(page.getByRole('button', { name: '清除筛选' })).toHaveCount(0);
  await page.goBack();
  await expect(page).toHaveURL(/workspace=support&section=resources&resource=connector&role=returns-role$/);
});
