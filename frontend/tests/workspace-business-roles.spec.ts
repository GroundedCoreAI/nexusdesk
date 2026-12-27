import { expect, test } from '@playwright/test';

test('roles page manages unified roles and opens resource policy for the selected workspace and role', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('agent-platform-language', 'zh-CN'));
  const workspace = 'support';
  const builtin = { id: 'bf6f0907-883a-42f6-aac7-807a4f001244', name: 'operator', builtin: true,
    code: 'operator', is_protected: true, scope_type: 'WORKSPACE', actions: ['ticket.read'], rules: [] };
  const role = { id: 'b9e6d670-804e-4435-b21f-4acc9ca01235', scope_type: 'WORKSPACE', actions: [], rules: [], name: '售后授权', retired_at: null as string | null };
  const member = { id: 'member-one', name: '售后坐席', role: null, enabled: true, username: 'pending', identities: [] };
  let created = false;
  let assigned = false;
  let connectorRule: { status: string; id: string; subject_id: string; resource_id: string } | undefined;

  await page.route('**/api/v1/**', async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace('/api/v1', '');
    const method = request.method();
    if (path === '/me') return route.fulfill({ json: { role: 'admin', can_operate: true, permissions: ['role.manage'], tenant: 'local' } });
    if (path === '/policy') return route.fulfill({ json: { tool_allowed_hosts: [] } });
    if (path === '/members') return route.fulfill({ json: { items: [member], total: 1 } });
    if (path === '/authorization/directory/nodes') return route.fulfill({ json: { items: [] } });
    if (path === '/authorization/console/roles') return route.fulfill({ json: {
      items: (created ? [builtin, role] : [builtin]).map(item => ({ ...item, member_ids: assigned ? [member.id] : [] })),
      members: [member], revision: 1, editable_actions: ['ticket.read'],
    } });
    if (path === '/authorization/roles/preview' || path === '/authorization/members/roles/batch') {
      expect(request.postDataJSON().add).toEqual([role.id, builtin.id].sort());
      if (path.endsWith('preview')) return route.fulfill({ json: {
        digest: 'preview', expires_at: Math.floor(Date.now() / 1000) + 300, changes: [{ member_id: member.id, gained: ['ticket.read'], lost: [] }],
      } });
      assigned = true;
      return route.fulfill({ json: { event_id: 'event' } });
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
      return route.fulfill({ json: { items: created ? [builtin, role] : [builtin] } });
    }
    if (path === '/authorization/workspace/knowledge-rules') {
      expect(new URL(request.url()).searchParams.get('subject_id')).toBe(role.id);
      return route.fulfill({ json: { items: [], has_more: false } });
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
        expect(query.get('subject_type')).toBe('ROLE');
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
        subject_type: 'ROLE', subject_id: role.id, action: 'INVOKE', effect: 'ALLOW',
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
  await page.goto('/#/workspace-authorization?section=roles&workspace=' + workspace);
  await page.getByRole('button', { name: '新建角色' }).click();
  await dialog.getByRole('textbox', { name: '角色名称' }).fill(role.name);
  await dialog.getByRole('button', { name: '新建角色' }).click();
  await expect(page.locator('.rc-row[aria-pressed=true]')).toContainText(role.name);
  await page.getByRole('tab', { name: '成员管理' }).click();
  await expect(page.locator('.mc-grid')).toContainText('待分配');
  await page.locator('.mc-name').click();
  await page.locator('.mc-details').getByRole('button', {name:'分配角色'}).click();
  const editor = page.locator('.ant-modal');
  await editor.getByRole('checkbox', {name: '操作员'}).check();
  await editor.getByRole('checkbox', {name: role.name}).check();
  await editor.getByRole('button', {name:'预览变更'}).click();
  await editor.getByRole('button', {name:'确认变更'}).click();
  await page.locator('.mc-details').getByRole('button', {name:role.name}).click();
  await page.getByRole('tab', {name:'资源权限'}).click();
  await expect(page).toHaveURL(/section=roles&role=b9e6d670-804e-4435-b21f-4acc9ca01235/);
  await expect(page.locator('.rc-resources')).toBeVisible();
  await expect(page.getByRole('tab', { name: '工具', exact: true })).toHaveCount(0);
  await page.getByRole('tab', { name: '连接器', exact: true }).click();
  await page.locator('.authorization-rule-actions').getByRole('button', { name: '验证我的权限', exact: true }).click();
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
  const ruleRow = connectorTab.getByRole('row').filter({ hasText: '平台内置' });
  await expect(ruleRow).toBeVisible();
  await ruleRow.getByRole('button', { name: '查看详情', exact: true }).click();
  await expect(dialog.getByText('connector:platform-builtin', { exact: true })).toBeVisible();
  await dialog.getByRole('button', { name: '关闭', exact: true }).click();
  await connectorTab.getByRole('button', { name: '清除筛选' }).click();
  await ruleRow.getByRole('button', { name: '撤销', exact: true }).click();
  await page.getByRole('tooltip').getByRole('button', { name: /确\s*定/ }).click();
  await expect(ruleRow).toContainText('已撤销');

  await page.goto('/#/workspace-authorization?workspace=support&section=resources&resource=connector&role=b9e6d670-804e-4435-b21f-4acc9ca01235');
  await page.reload();
  await expect(page.getByRole('tab', { name: '连接器', exact: true })).toHaveAttribute('aria-selected', 'true');
  await expect(page.getByText(role.name, { exact: true }).first()).toBeVisible();
  await page.getByRole('combobox', { name: '工作区', exact: true }).click();
  await dropdown.getByText('培训工作区', { exact: true }).click();
  await expect(page).toHaveURL(/workspace=training&section=resources$/);
  await expect(page.getByRole('button', { name: '清除筛选' })).toHaveCount(0);
  await page.goBack();
  await expect(page).toHaveURL(/workspace=support&section=resources&resource=connector&role=b9e6d670-804e-4435-b21f-4acc9ca01235$/);
});
