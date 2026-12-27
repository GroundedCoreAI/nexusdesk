import { expect, test } from '@playwright/test';

test('limited service roles use shortcuts without requesting broader reports', async ({ page }) => {
  const requested: string[] = [];
  const permissions = ['conversation.read', 'metric.read'];
  const items = ['enterprise', 'conversations', 'business-analytics'].map(id => ({ id, allowed: true }));
  await page.route('**/api/v1/**', route => {
    const path = new URL(route.request().url()).pathname;
    requested.push(path);
    let json: unknown = {};
    if (path.endsWith('/me')) json = { role: 'custom', auth_source:'local', tenant:'local', permissions };
    if (path.endsWith('/menu-access')) json = { items };
    if (path.endsWith('/my-actions')) json = { actions: permissions };
    if (path.endsWith('/modules')) json = [];
    if (path.endsWith('/conversations')) json = { items: [], total: 0 };
    if (path.endsWith('/conversations/analytics')) json = { total: 31, channels: [] };
    if (path.endsWith('/system/settings/preferences')) json = {
      version: 1, values: { name: 'NexusDesk', language: 'zh-CN', timezone:'Asia/Shanghai' },
    };
    return route.fulfill({ json });
  });
  await page.goto('/#/overview');
  await expect(page).toHaveURL(/#\/enterprise$/);
  await page.locator('.ep-shortcuts').getByRole('button', { name: '会话工作台' }).click();
  await expect(page.locator('.conversation-workspace')).toBeVisible();
  await page.goto('/#/business-analytics');
  await expect(page.locator('.ant-statistic').filter({hasText:'全部会话'})).toContainText('31');
  for (const label of ['服务工单', '已计价模型费用', '已记录 Token']) {
    await expect(page.locator('.ant-statistic').filter({hasText:label})).toHaveCount(0);
  }
  expect(requested.filter(path => /\/(enterprise\/overview|agents|agents\/counts)$/.test(path))).toEqual([]);
});
