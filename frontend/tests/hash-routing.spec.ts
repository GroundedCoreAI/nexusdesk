import { defaultSettings } from '../src/features/system-settings/settings';
import { test, expect } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  let agent = { id: 'agent-1', name: '路由助手', description: '', draft: { system_prompt: 'test', tool_names: [], knowledge_base_ids: [], max_model_rounds: 6, model_profile_id: null, model_profile_version: null }, draft_revision: 1, published_version: null, archived: false, work_enabled: true };
  await page.route('**/api/v1/**', async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace('/api/v1', '');
    if (path === '/system/settings/preferences') return route.fulfill({ json: { version: 1, values: defaultSettings } });
    if (path === '/me') return route.fulfill({ json: { role: 'admin', can_operate: true, permissions: ['role.manage'], tenant: 'test' } });
    if (path === '/agents/config-schema') return route.fulfill({ json: { fields: [] } });
    if (path === '/agents/tool-catalog') return route.fulfill({ json: { connectors: [] } });
    if (path === '/skills/options/agent-bindings') return route.fulfill({ json: [] });
    if (path === '/agents/catalog') return route.fulfill({ json: { items: [agent], total: 1, page: 1, page_size: 12 } });
    if (path === '/agents' && request.method() === 'POST') {
      const body = request.postDataJSON();
      agent = { ...agent, name: body.name, description: body.description, draft: body.config };
      return route.fulfill({ status: 201, json: agent });
    }
    if (path === '/agents/profile/options') return route.fulfill({ json: { departments: [], owners: [] } });
    if (path === '/agents/agent-1/profile') {
      return route.fulfill({ json: request.postDataJSON() });
    }
    if (path === '/agents/agent-1/work-status') {
      agent = { ...agent, work_enabled: request.postDataJSON().enabled };
      return route.fulfill({ json: { work_enabled: agent.work_enabled } });
    }
    if (path === '/agents/agent-1') return route.fulfill({ json: agent });
    if (path === '/agents/missing') return route.fulfill({ status: 404, json: { detail: 'agent_not_found' } });
    if (path.startsWith('/model-gateway/catalog/') || path === '/agents/agent-1/conversations') return route.fulfill({ json: { items: [], total: 0, page: 1, page_size: 12 } });
    if (['/tools', '/knowledge-bases', '/modules'].includes(path)) return route.fulfill({ json: [] });
    return route.fulfill({ json: {} });
  });
});

test('top pages and gateway tabs survive refresh and browser history', async ({ page }) => {
  await page.goto('/#/models/profiles');
  await expect(page.getByRole('button', { name: '新建配置方案', exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('button', { name: '新建配置方案', exact: true })).toBeVisible();
  await page.getByRole('button', { name: '渠道管理', exact: true }).click();
  await expect(page).toHaveURL(/#\/models\/connections$/);
  await page.getByRole('navigation').getByRole('button', { name: 'AI 员工' }).click();
  await page.getByRole('navigation').getByRole('button', { name: '员工管理' }).click();
  await expect(page).toHaveURL(/#\/employees$/);
  await page.reload();
  await expect(page.locator('.agent-card')).toHaveCount(1);
  await page.goBack();
  await expect(page.getByRole('button', { name: '新建渠道', exact: true })).toBeVisible();
  await page.goBack();
  await expect(page.getByRole('button', { name: '新建配置方案', exact: true })).toBeVisible();
  await page.goForward();
  await expect(page).toHaveURL(/#\/models\/connections$/);
});

test('agent deep links and dirty Back cancellation preserve history and form', async ({ page }) => {
  await page.goto('/#/agents?scope=mine');
  await expect(page).toHaveURL(/#\/employees\?scope=mine$/);
  await page.goto('/#/employees');
  await page.getByRole('button', { name: '查看员工 路由助手', exact: true }).click();
  await expect(page).toHaveURL(/#\/employees\/agent-1\/overview$/);
  await expect(page.getByText('草稿能力摘要', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: '能力配置', exact: true }).click();
  await expect(page).toHaveURL(/#\/employees\/agent-1\/config$/);
  await page.reload();
  await expect(page.getByRole('heading', { name: '模型配置' })).toBeVisible();
  await expect(page.getByRole('heading', { name: '执行引擎' })).toBeVisible();
  await expect(page.getByLabel('试聊消息', { exact: true })).toBeHidden();
  await page.getByRole('button', { name: '工作记录', exact: true }).click();
  await expect(page).toHaveURL(/#\/employees\/agent-1\/conversations$/);
  await page.reload();
  await expect(page.getByLabel('会话来源')).toBeVisible();
  await page.goBack();
  await page.goBack();
  await page.getByRole('button', { name: '修改名称' }).click();
  await page.getByLabel('AI 员工名称').fill('未保存修改');
  await expect(page).toHaveURL(/#\/employees\/agent-1\/overview$/);
  page.once('dialog', dialog => dialog.dismiss());
  await page.goBack();
  await expect(page).toHaveURL(/#\/employees\/agent-1\/overview$/);
  page.once('dialog', dialog => dialog.accept());
  await page.goBack();
  await expect(page).toHaveURL(/#\/employees$/);
  await page.goForward();
  await expect(page).toHaveURL(/#\/employees\/agent-1\/overview$/);
  await expect(page.locator('.agent-topbar strong').first()).toHaveText('路由助手');
  await page.goForward();
  await page.goForward();
  await expect(page.getByLabel('会话来源')).toBeVisible();
});

test('new draft gets a permanent URL; missing agent and invalid paths recover', async ({ page }) => {
  await page.goto('/#/agents/new/config');
  await page.getByLabel('AI 员工名称').fill('新路由助手');
  await page.getByRole('button', { name: '保存草稿', exact: true }).click();
  await expect(page).toHaveURL(/#\/employees\/agent-1\/config$/);
  await page.reload();
  await page.getByRole('button', { name: '员工概览', exact: true }).click();
  await expect(page.locator('.agent-topbar strong').first()).toHaveText('新路由助手');
  await page.goto('/#/agents/missing/config');
  await expect(page.getByRole('alert')).toContainText('无法打开 AI 员工');
  await page.getByRole('button', { name: '返回列表', exact: true }).click();
  await expect(page).toHaveURL(/#\/employees$/);
  await page.goto('/#/not-a-page');
  await expect(page).toHaveURL(/#\/overview$/);
  await page.evaluate(() => { window.location.hash = '/another-invalid-page'; });
  await expect(page).toHaveURL(/#\/overview$/);
});

test('work intake edits preserve unsaved configuration', async ({ page }) => {
  await page.goto('/#/employees/agent-1/config');
  await page.getByLabel('行为指令').fill('未保存的行为指令');
  await page.getByRole('button', { name: '停用接单', exact: true }).click();
  await page.getByRole('dialog').getByRole('button', { name: /^确\s*认$/ }).click();
  await expect(page.getByRole('button', { name: '启用接单', exact: true })).toBeVisible();
  await expect(page.getByLabel('行为指令')).toHaveValue('未保存的行为指令');
});

test('employee creation saves the draft and the profile before opening the overview', async ({ page }) => {
  await page.goto('/#/employees');
  await page.getByRole('button', { name: '创建 AI 员工' }).click();
  await expect(page).toHaveURL(/#\/employees\/new\/wizard$/);
  await page.getByLabel('AI 员工名称').fill('新员工');
  await page.getByLabel('员工编号').fill('EMP-21');
  // 创建页已收敛为单页：组织字段并入基础信息，没有步骤条也没有「下一步」，
  // 能力配置留到详情页补全，因此填完基础信息即可保存草稿。
  await expect(page.getByLabel('人工负责人')).toBeVisible();
  const profileRequest = page.waitForRequest(request =>
    request.method() === 'PATCH' && request.url().endsWith('/agents/agent-1/profile'));
  await page.getByRole('button', { name: '保存草稿' }).click();
  expect((await profileRequest).postDataJSON()).toEqual({ employee_no: 'EMP-21' });
  await expect(page).toHaveURL(/#\/employees\/agent-1\/overview$/);
});
