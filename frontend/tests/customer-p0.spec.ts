import { expect, test } from '@playwright/test';

test('customer overview to claim, related ticket and source conversation', async ({ page }) => {
  let claimed = false;
  const errors: string[] = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/api/v1/**', async route => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname.slice('/api/v1'.length);
    const reply = (json: unknown) => route.fulfill({ json });
    const row = { id: 'c1', external_id: 'customer-001', mode: claimed ? 'human' : 'waiting',
      channel: 'application', application_id: 'app-1234', application_version: 7,
      updated_at: '2026-12-17T01:00:00Z', messages: [], actions: [], runs: [] };
    if (path === '/system/settings/preferences') return reply({ values: {
      name: 'NexusDesk', language: 'zh-CN', timezone: 'Asia/Shanghai', compactDates: false } });
    if (path === '/me') return reply({ role: 'admin', actor: 'staff', tenant: 'test' });
    if (path === '/conversations/overview') return reply({ bot: 0, human: 0, closed: 0,
      waiting: 1, pending: 1, approvals: 0, trend: [{ day: '2026-12-17', chats: 17, tickets: 1 }] });
    if (path === '/handoffs') return reply([{ id: 'h1', conversation_id: 'c1', revision: 1,
      status: claimed ? 'active' : 'waiting', reason: '人工处理', assignee: claimed ? 'staff' : null }]);
    if (path === '/handoffs/h1/transition') {
      expect(req.postDataJSON()).toMatchObject({ operation: 'claim', revision: 1 });
      claimed = true;
      return reply({});
    }
    if (path === '/conversations/c1') return reply(row);
    if (path === '/conversations') return reply({ items: [row], total: 1, page: 1, page_size: 10 });
    if (path === '/tickets' && url.searchParams.get('cid') === 'c1') return reply([{
      id: 't1', conversation_id: 'c1', title: '关联维修', status: 'open', ticket_no: 'TK-01', revision: 1 }]);
    if (path === '/agents/counts') return reply({items: [], total: 0});
    if (['/modules', '/agents', '/extensions/ui'].includes(path)) return reply([]);
    return reply({});
  });
  await page.goto('/#/overview');
  await expect(page.locator('.ov-metric strong').first()).toHaveText('17');
  await page.locator('.ov-todo a[href*="handoff"]').click();
  await page.getByRole('button', { name: /接\s*管$/, exact: false }).last().click();
  await expect(page).toHaveURL(/focus=c1/);
  await expect(page.getByText(/app-1234.*v7/)).toBeVisible();
  await page.locator('a[href*="tickets?cid=c1"]').click();
  await page.getByText('关联维修').first().click();
  await page.locator('a[href*="focus=c1"]').click();
  await expect(page).toHaveURL(/focus=c1/);
  expect(errors).toEqual([]);
});
