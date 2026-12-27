import { expect, test } from '@playwright/test';

test('the legacy verification link opens the matching workspace authorization panels', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('agent-platform-language', 'zh-CN'));
  await page.route('**/api/v1/**', async route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith('/system/settings/preferences')) return route.fulfill({
      json: { values: { name: 'NexusDesk', language: 'zh-CN', timezone: 'Asia/Shanghai' } },
    });
    if (path === '/api/v1/me') return route.fulfill({ json: { role: 'admin', can_operate: true, permissions: ['role.manage'], tenant: 'local' } });
    if (path.startsWith('/api/v1/authorization/workspace/') || path === '/api/v1/skills/authorization-check'
      || path === '/api/v1/assistant-profiles') {
      return route.fulfill({ json: { items: [] } });
    }
    if (path === '/api/v1/knowledge-workspace/search-library-choices') {
      return route.fulfill({ json: { items: [{ id: 'returns', name: '售后政策' }] } });
    }
    return route.fulfill({ json: [] });
  });

  await page.goto('/#/authorization-check');
  await expect(page).toHaveURL(/#\/workspace-authorization\?view=verify$/);
  await expect(page.getByText('验证当前登录账号的实际权限')).toBeVisible();
  await page.getByRole('dialog').getByRole('button', { name: '关闭', exact: true }).click();
  await page.getByRole('tab', { name: 'Skill', exact: true }).click();
  await page.locator('.authorization-rule-actions').getByRole('button', { name: '验证权限', exact: true }).click();
  await expect(page.getByText('暂无可用于授权验证的已发布 Skill', { exact: true })).toBeVisible();
  await expect(page.getByText('这里仅列出已发布且通过审核的工单查询 Skill。', { exact: false })).toBeVisible();
  await expect(page.getByRole('button', { name: '运行已审核查询 Skill' })).toBeDisabled();

  await page.getByRole('dialog').getByRole('button', { name: '关闭', exact: true }).click();
  await page.getByRole('tab', { name: '知识库', exact: true }).click();
  await page.locator('.authorization-rule-actions').getByRole('button', { name: '验证权限', exact: true }).click();
  const query = page.getByLabel('查询内容').first();
  await expect(query).toHaveAttribute('placeholder', '例如：普通订单收到后多少天内可以申请退货？');
  await page.getByRole('combobox', { name: '查询示例', exact: true }).first().click();
  const dropdown = page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden)');
  await expect(dropdown.getByText('特别审批订单的退货规则', { exact: true })).toBeVisible();
  await dropdown.getByText('普通订单退货期限', { exact: true }).click();
  await expect(query).toHaveValue('普通订单收到后多少天内可以申请退货？');
});


test('connector and tool verification show scoped runtime results without requiring a Skill', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('agent-platform-language', 'zh-CN'));
  const reasons = ['CONNECTOR_GRANT_DENY', 'GRANT_DENY'];
  let runCount = 0;
  await page.route('**/api/v1/**', async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (path.endsWith('/system/settings/preferences')) return route.fulfill({
      json: { values: { name: 'NexusDesk', language: 'zh-CN', timezone: 'Asia/Shanghai' } },
    });
    if (path === '/api/v1/me') return route.fulfill({ json: { role: 'operator', can_operate: true, tenant: 'local' } });
    expect(path).not.toMatch(/^\/api\/v1\/authorization\/workspace\//);
    if (path === '/api/v1/assistant-profiles') {
      return route.fulfill({ json: { items: [{ agent_id: 'agent', name: '工单助理', version: 2 }] } });
    }
    if (path === '/api/v1/runs') {
      expect(request.headers()['x-workspace-id']).toBe('default');
      expect(request.postDataJSON()).toMatchObject({ profile: { agent_id: 'agent', version: 2 } });
      expect(request.postDataJSON()).not.toHaveProperty('query_skill_version');
      return route.fulfill({ status: 202, json: { id: 'run-' + runCount++, status: 'queued' } });
    }
    if (/\/runs\/run-\d\/events$/.test(path)) {
      expect(request.headers()['x-workspace-id']).toBe('default');
      const reason = reasons[Number(path.split('/')[4].slice(-1))];
      const toolEvent = { name: 'ticket_lookup', call_id: 'call', ok: false, error: reason };
      return route.fulfill({ contentType: 'text/event-stream', body:
        `id: 1\nevent: tool.completed\ndata: ${JSON.stringify(toolEvent)}\n\nid: 2\nevent: run.completed\ndata: {}\n\n` });
    }
    return route.fulfill({ json: { items: [] } });
  });

  await page.goto('/#/workspace-authorization');
  await expect(page.getByRole('link', { name: '管理业务角色' })).toHaveCount(0);
  for (const [index, tab] of ['连接器', '工具'].entries()) {
    await page.goto('/#/workspace-authorization?resource=' + (index === 0 ? 'connector' : 'tool'));
    const panel = page.getByRole('tabpanel', { name: '连接器', exact: true });
    await panel.getByRole('combobox', { name: '已发布 AI 员工' }).click();
    await page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden)')
      .getByText('工单助理', { exact: true }).click();
    await panel.getByRole('combobox', { name: '查询示例' }).click();
    await page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden)')
      .getByText('查询客服工单状态', { exact: true }).click();
    await panel.getByRole('button', { name: '验证' + tab + '调用' }).click();
    await expect(panel.getByText(reasons[index], { exact: true })).toBeVisible();
  }
  expect(runCount).toBe(2);
  await expect(page.getByRole('tab', { name: '成员管理' })).toHaveCount(0);
});

test('resource tabs share rule controls and retain exact historical metadata', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('agent-platform-language', 'zh-CN'));
  const baseRule = { subject_id: 'operator', subject_type: 'ROLE', effect: 'ALLOW', status: 'ACTIVE', expires_at: null };
  await page.route('**/api/v1/**', async route => {
    const url = new URL(route.request().url());
    const params = url.searchParams;
    const path = url.pathname;
    if (path.endsWith('/system/settings/preferences')) return route.fulfill({
      json: { values: { name: 'NexusDesk', language: 'zh-CN', timezone: 'Asia/Shanghai' } },
    });
    if (path === '/api/v1/me') return route.fulfill({ json: { role: 'admin', can_operate: true, permissions: ['role.manage'], tenant: 'local' } });
    if (path === '/api/v1/skills') return route.fulfill({ json: { items: [], total: 0 } });
    if (path.endsWith('/libraries')) return route.fulfill({
      json: { items: [{ id: 'library', name: '售后政策', enrolled: true }] },
    });
    if (path.endsWith('/knowledge-rules')) return route.fulfill({ json: { items: [{
      ...baseRule, id: 'binding', library_id: 'library', library_name: '售后政策', document_title: '例外处理',
      target_kind: 'DOCUMENT', target_id: 'legacy-document-id', action: 'SEARCH',
    }] } });
    if (path.endsWith('/grants')) {
      const type = params.get('resource_type');
      const state = params.get('rule_state');
      if (state) expect(state).toBe('EXPIRED');
      return route.fulfill({ json: { items: type === 'SKILL' ? [{
        ...baseRule, id: 'old-rule', resource_id: 'skill:customer.ticket-lookup-query',
        resource_version: 'old-release-uuid', resource_name: '工单查询 Skill', version_label: '1.1.0',
        is_current_version: false, rule_state: 'EXPIRED', action: 'USE',
      }] : [] } });
    }
    if (path.endsWith('/agents/tool-catalog')) return route.fulfill({ json: { connectors: [] } });
    return route.fulfill({ json: { items: [], authorization_mode: 'enforce' } });
  });

  await page.goto('/#/workspace-authorization?section=resources');
  await expect(page.locator('.authz-heading')).toBeVisible();
  await expect(page.locator('.authz-heading').getByRole('button', { name: '资源授权' })).toHaveCount(0);
  await expect(page.getByRole('cell', { name: /售后政策.*例外处理/ })).toBeVisible();
  for (const tab of ['知识库', 'Skill', '连接器', '菜单页面']) {
    await page.getByRole('tab', { name: tab, exact: true }).click();
    const panel = page.getByRole('tabpanel', { name: tab, exact: true });
    await expect(panel.getByRole('columnheader')).toHaveText(tab === '菜单页面'
      ? ['授权对象', '授权效果', '状态', '到期时间', '操作']
      : ['资源', '授权对象', '权限', '授权效果', '状态', '到期时间', '操作']);
    await expect(panel.getByRole('combobox', { name: '筛选规则状态' })).toBeVisible();
    await expect(page.locator('.authorization-rule-actions').getByRole('button', { name: '验证权限', exact: true })).toBeVisible();
  }

  await page.getByRole('tab', { name: 'Skill', exact: true }).click();
  const panel = page.getByRole('tabpanel', { name: 'Skill', exact: true });
  await expect(panel.getByText('Skill 能力库为空')).toBeVisible();
  await expect(panel.getByRole('cell', { name: /工单查询 Skill.*1.1.0.*历史版本/ })).toBeVisible();
  await expect(panel.getByText('old-release-uuid', { exact: true })).toHaveCount(0);
  await panel.getByRole('combobox', { name: '筛选规则状态' }).click();
  const expiredRequest = page.waitForResponse(response => new URL(response.url()).searchParams.get('rule_state') === 'EXPIRED');
  await page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden) .ant-select-item-option-content')
    .getByText('已过期', { exact: true }).click();
  expect((await expiredRequest).ok()).toBeTruthy();
  await expect(panel.getByRole('button', { name: '撤销', exact: true })).toHaveCount(0);
  await panel.getByRole('button', { name: '查看详情', exact: true }).click();
  await expect(page.getByRole('dialog').getByText('old-release-uuid', { exact: true })).toBeVisible();
});

test('menu decisions gate shortcuts, deep links, aliases and recovery from errors', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('agent-platform-language', 'zh-CN'));
  let failed = false;
  let blocked = false;
  let libraryReads = 0;
  const access = () => ({ items: ['workspace-authorization','knowledge','skills','tools','extensions'].map(id => ({
    id, resource_id: 'menu:' + id, resource_version: 'v1', label_key: id, group: 'resources',
    allowed: id !== 'knowledge' && !(id === 'workspace-authorization' && blocked), sources: ['ROLE'],
  })) });
  await page.route('**/api/v1/**', route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith('/system/settings/preferences')) return route.fulfill({
      json: { values: { name: 'NexusDesk', language: 'zh-CN', timezone: 'Asia/Shanghai' } },
    });
    if (path === '/api/v1/me') return route.fulfill({ json: { role: 'admin', can_operate: true, permissions: ['role.manage'], menu_access: access() } });
    if (path.endsWith('/menu-access')) return route.fulfill({ status: failed ? 503 : 200, json: access() });
    if (path.startsWith('/api/v1/knowledge-workspace/')) libraryReads++;
    return route.fulfill({ json: { items: [], connectors: [], authorization_mode: 'enforce' } });
  });
  await page.goto('/#/knowledge/manage/create');
  await expect(page.getByText('当前账号无权访问此页面。')).toBeVisible();
  expect(libraryReads).toBe(0);
  await page.getByRole('button', { name: '资源中心', exact: true }).click();
  await expect(page.getByRole('navigation').getByRole('button', { name: '知识库' })).toHaveCount(0);
  await page.goto('/#/workspace-authorization?section=resources');
  await expect(page.locator('.authz-heading')).toBeVisible();
  await expect(page.locator('.authz-heading').getByRole('button', { name: '资源授权' })).toHaveCount(0);
  await expect(page.getByRole('link', { name: '前往知识库管理' })).toHaveCount(0);
  await page.getByRole('tab', { name: 'Skill', exact: true }).click();
  const link = page.getByRole('link', { name: '前往 Skill 能力库' });
  await expect(link).toHaveAttribute('href', '#/skills');
  await expect(link).toHaveAttribute('target', '_blank');
  blocked = true;
  await page.goto('/#/roles');
  await expect(page.getByText('当前账号无权访问此页面。')).toBeVisible();
  blocked = false;
  await page.goto('/#/workspace-authorization?resource=menu');
  await expect(page.getByRole('tab', { name: '菜单页面' })).toBeVisible();
  failed = true;
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect(page.getByText('无法读取页面权限，请重试。')).toBeVisible();
  failed = false;
  blocked = true;
  await page.getByRole('button', { name: /重\s*试/ }).click();
  await expect(page.getByText('当前账号无权访问此页面。')).toBeVisible();
  await page.goto('/#/roles');
  await expect(page.getByText('当前账号无权访问此页面。')).toBeVisible();
  await expect(page.getByRole('tab', { name: '角色与权限' })).toHaveCount(0);
});

test('knowledge tool ignores a successful ticket call during verification', async ({ page }) => {
  await page.route('**/api/v1/**', route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith('/system/settings/preferences')) return route.fulfill({
      json: { values: { name: 'NexusDesk', language: 'zh-CN', timezone: 'Asia/Shanghai' } },
    });
    if (path.endsWith('/me')) return route.fulfill({ json: { role: 'admin', can_operate: true, permissions: ['role.manage'] } });
    if (path.endsWith('/resources')) return route.fulfill({ json: {
      authorization_mode: 'enforce', items: [{ resource_id: 'tool:knowledge.search',
        tool_name: 'knowledge_search', resource_version: 'v1', resource_type: 'TOOL', action: 'INVOKE' }],
    } });
    if (path.endsWith('/assistant-profiles')) return route.fulfill({ json: {
      items: [{ agent_id: 'agent', name: '知识助手', version: 1 }],
    } });
    if (path.endsWith('/runs')) return route.fulfill({ json: { id: 'check', status: 'queued' } });
    if (path.endsWith('/check/events')) return route.fulfill({
      contentType: 'text/event-stream',
      body: 'id: 1\nevent: tool.completed\ndata: {"name":"ticket_lookup","ok":true,"call_id":"other"}\n\n'
        + 'id: 2\nevent: tool.completed\ndata: {"name":"knowledge_search","ok":false,"error":"GRANT_DENY","call_id":"kb"}\n\n'
        + 'id: 3\nevent: run.completed\ndata: {}\n\n',
    });
    return route.fulfill({ json: { items: [], connectors: [] } });
  });
  await page.goto('/#/workspace-authorization?resource=connector');
  await page.getByRole('combobox', { name: '选择连接器或工具' }).click();
  await page.locator('.ant-select-item-option-content').filter({ hasText: '知识检索' }).click();
  await page.getByRole('button', { name: '验证权限', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('combobox', { name: '已发布 AI 员工' }).click();
  await page.locator('.ant-select-item-option-content').getByText('知识助手').click();
  await dialog.getByRole('combobox', { name: '查询示例' }).click();
  await page.locator('.ant-select-item-option-content').getByText('普通订单退货期限').click();
  await dialog.getByRole('button', { name: '验证工具调用' }).click();
  await expect(dialog.getByText('GRANT_DENY')).toBeVisible();
  await expect(dialog.getByText('调用成功')).toHaveCount(0);
});

test('library access respects workspace availability and requires explicit confirmation', async ({ page }) => {
  let enabled = false;
  let writes = 0;
  await page.addInitScript(() => localStorage.setItem('agent-platform-language', 'zh-CN'));
  await page.route('**/api/v1/**', route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith('/me')) return route.fulfill({ json: { permissions: ['role.manage'], tenant: 'local' } });
    if (path.endsWith('/preferences')) return route.fulfill({ status: 403, json: {} });
    if (path.endsWith('/libraries/kb/enrollment')) {
      expect(route.request().method()).toBe('PUT');
      writes++;
      return route.fulfill({ status: 204 });
    }
    if (path.endsWith('/libraries')) return route.fulfill({ json: {
      items: [{ id: 'kb', name: '产品手册', enrolled: writes > 0, enabled: true }],
    } });
    return route.fulfill({ json: path.endsWith('/extensions/ui') ? [] : {
      items: [], connectors: [], knowledge_protection: enabled, authorization_mode: 'enforce',
    } });
  });
  await page.goto('/#/workspace-authorization?section=resources');
  async function selectLibrary() {
    await page.getByRole('combobox', { name: '选择知识库' }).click();
    await page.locator('.ant-select-item-option').filter({ hasText: '产品手册' }).click();
  }
  await selectLibrary();
  const panel = page.locator('.library-access');
  await expect(panel).toContainText('知识库访问范围');
  await expect(panel).toContainText('拥有知识库读取权限的成员可以访问。');
  await expect(panel).toContainText('仅允许指定成员、角色访问。');
  const restricted = page.getByRole('radio', { name: '指定成员访问' });
  await expect(page.getByRole('radio', { name: '按角色权限访问' })).toBeChecked();
  await expect(restricted).toBeDisabled();
  await expect(page.getByText(/当前工作区暂不支持/)).toBeVisible();
  enabled = true;
  await page.reload();
  await selectLibrary();
  await page.getByRole('button', { name: '配置权限' }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('产品手册');
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  expect(writes).toBe(0);
  await restricted.click();
  await dialog.getByRole('button', { name: '确认切换' }).click();
  await expect(restricted).toBeChecked();
  await expect(page.getByRole('radio', { name: '按角色权限访问' })).toBeDisabled();
  expect(writes).toBe(1);
});
