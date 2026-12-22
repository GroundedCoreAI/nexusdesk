import { test, expect } from '@playwright/test';

test('sidebar stays in place during authorization and restores after reload', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 500 });
  const items = ['overview', 'tickets', 'memory', 'conversations', 'knowledge', 'tools', 'models',
    'employees', 'access', 'system-settings', 'extensions', 'security', 'open-platform', 'service-apps',
    'workspace-authorization', 'evaluation'].map(id => ({ id, allowed: true }));
  let pause: Promise<void> | undefined;
  await page.route('**/api/v1/**', async route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith('/preferences')) return route.fulfill({ status: 403, json: {} });
    if (path.endsWith('/extensions/capabilities')) return route.fulfill({ json: { capabilities: { items: [] } } });
    if (path.endsWith('/me')) return route.fulfill({ json: {
      tenant: 'test', actor: 'admin', permissions: ['role.manage', 'settings.manage'], menu_access: { items },
    } });
    if (path.endsWith('/menu-access')) {
      await pause;
      return route.fulfill({ json: { items } });
    }
    return route.fulfill({ json: path.endsWith('/extensions/ui') ? [] : {} });
  });
  await page.goto('/#/overview');
  const nav = page.locator('.console-nav');
  const top = () => nav.evaluate(el => el.scrollTop);
  await nav.locator('.nav-item-system > button').click();
  await nav.evaluate(el => { el.scrollTop = el.scrollHeight; });
  const before = await top();
  expect(before).toBeGreaterThan(0);
  let resume!: () => void;
  pause = new Promise<void>(resolve => { resume = resolve; });
  const pending = page.waitForRequest('**/menu-access');
  await nav.locator('.nav-item-extensions button').click();
  await pending;
  expect(await top()).toBe(before);
  resume();
  await expect(page.locator('.module-extensions .console-frame-state')).toHaveCount(0);
  await page.goBack();
  await expect(page).toHaveURL(/overview$/);
  await expect.poll(top).toBe(before);
  await page.reload();
  await expect(nav.locator('.nav-item-extensions button')).toBeInViewport();
  await expect.poll(top).toBe(before);
  await nav.locator('.nav-item-system > button').click();
  await page.keyboard.press('Control+k');
  await page.locator('.ant-modal input').fill('插件与扩展');
  await page.keyboard.press('Enter');
  await expect(nav.locator('.nav-item-extensions [aria-current]')).toBeInViewport();
});
