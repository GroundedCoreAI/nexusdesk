import { expect, test } from '@playwright/test';
import { defaultSettings } from '../src/features/system-settings/settings';

test('bind the default assistant, send a message and reopen history', async ({page}) => {
  const agent = { id: '16aec525-85f6-40cc-a916-c0ed4f74e65a', name: '工作助手', resource_mode: 'global', engine_id: 'react', published_version: 2 };
  const settings = { version: 1, values: {...defaultSettings} };
  let sent = '';
  await page.route('**/api/v1/**', async route => {
    const req = route.request();
    const path = new URL(req.url()).pathname.slice(7);
    const respond = (json: unknown) => route.fulfill({json});
    if (path === '/me') return respond({role:'admin', permissions:['runtime.run','role.manage','settings.manage','settings.read'], tenant:'test', actor:'admin'});
    if (path === '/system/settings/preferences') return respond(settings);
    if (path === '/system/settings/general') {
      Object.assign(settings.values, req.postDataJSON().values);
      settings.version++;
      return respond(settings);
    }
    if (path.endsWith('/assistant/candidates')) return respond([agent]);
    if (path.endsWith('/assistant/sessions')) {
      if (req.method() === 'POST') return respond({id:'c1'});
      return respond({agent:settings.values.assistantAgentId ? agent : null,
        sessions:sent ? [{id:'c1', title:sent, agent_id:agent.id, updated_at:new Date().toISOString()}] : []});
    }
    if (path === '/conversations/c1/messages') {
      sent = req.postDataJSON().content;
      return respond({run:{id:'r1'}});
    }
    if (path === '/conversations/c1') return respond({id:'c1', agent_id:agent.id,
      messages:sent ? [{id:'m1', role:'user',content:sent},{id:'m2',role:'assistant',content:'已完成查询'}] : [],
      runs:sent ? [{id:'r1',status:'completed'}] : []});
    return respond({});
  });
  await page.goto('/#/system-settings');
  await page.locator('.ss-binding .ant-select').click({timeout:10000});
  await page.locator('.ant-select-item-option').filter({hasText:agent.name}).click();
  await page.locator('.ss-actions button[type=submit]').click();
  await expect.poll(() => settings.values.assistantAgentId).toBe(agent.id);
  await page.locator('.system-assistant-launcher').click();
  const panel = page.locator('#system-assistant-panel');
  await panel.locator('textarea').fill('查询订单');
  await panel.locator('textarea').press('Enter');
  await expect(panel.getByText('已完成查询')).toBeVisible();
  await panel.getByRole('button',{name:'新会话'}).click();
  await expect(panel.getByText('已完成查询')).toHaveCount(0);
  await panel.locator('.ant-select').click();
  await page.locator('.ant-select-item-option').filter({hasText:'查询订单'}).click();
  await expect(panel.getByText('已完成查询')).toBeVisible();
});
