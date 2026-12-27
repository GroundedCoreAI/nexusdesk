import { test, expect } from '@playwright/test';
import en from '../src/i18n/locales/en.json' with { type: 'json' };
import hi from '../src/i18n/locales/hi.json' with { type: 'json' };
import zhCN from '../src/i18n/locales/zh-CN.json' with { type: 'json' };
import zhTW from '../src/i18n/locales/zh-TW.json' with { type: 'json' };

test('Quickstart permission console keeps navigation and scoped details in sync', async ({ page }) => {
  test.skip(process.env.E2E_PERMISSION_CONSOLE !== '1', 'Requires a local Quickstart with prefilled login and department fixtures');
  await page.addInitScript(() => localStorage.setItem('agent-platform-language','zh-CN'));
  await page.route(/^https:\/\/fonts\./, route => route.abort());
  await page.goto('/#/workspace-authorization?section=organization', { waitUntil:'domcontentloaded' });
  await page.locator('input[autocomplete=current-password]').press('Enter');
  const tabs = page.locator('.authz-tabs');
  const selected = page.locator('.console-sider [aria-current=page]');
  await expect(selected).toHaveText('组织架构');
  await page.locator('.org-person').first().click();
  await expect(selected).toHaveText('成员管理');
  await expect(page.locator('.mc-details')).toBeVisible();
  await expect(page.locator('.mc-grid tr[aria-selected=true]')).toHaveCount(1);
  const details = page.locator('.mc-details');
  const assignments = details.locator('.mc-card');
  const count = await assignments.count();
  await details.getByRole('button', {name:'分配角色'}).click();
  const editor = page.locator('.ant-modal');
  await editor.locator('input[type=checkbox]:enabled:not(:checked)').first().check();
  await editor.getByRole('button', {name:'预览变更'}).click();
  await expect(editor.getByRole('button', {name:'确认变更'})).toBeVisible();
  await editor.getByRole('button', {name:/取\s*消/}).click();
  await expect(editor).toBeHidden();
  await expect(assignments).toHaveCount(count);
  await page.locator('.mc-details .mc-card .mc-link').first().click();
  await expect(selected).toHaveText('角色管理');
  await expect(page.locator('.rc-column').first()).toBeVisible();
  await page.goBack();
  await expect(page.locator('.mc-details')).toBeVisible();
  if (await page.locator('.ant-drawer .mc-details').isVisible()) await page.keyboard.press('Escape');
  await page.locator('.console-sider').getByRole('button',{ name:'授权审计' }).click();
  await expect(tabs.getByRole('tab',{ selected:true })).toHaveText('授权审计');
  await expect(page.locator('.audit-events tbody tr[data-row-key]').first()).toBeVisible();
  await page.locator('.audit-events tbody tr[data-row-key]').first().click();
  await expect(page.locator('.ant-drawer .ant-descriptions')).toBeVisible();
  await page.keyboard.press('Escape');
  await tabs.getByRole('tab',{ name:'角色管理' }).click();
  await expect(page.locator('.rc-row[aria-pressed=true]').first()).toBeVisible();
  await expect(page.locator('.authz-heading').getByRole('button', { name: '资源授权' })).toHaveCount(0);
  await page.getByRole('tab',{name:'资源权限'}).click();
  await expect(page.locator('.authorization-resources')).toBeVisible();
  await page.goto('/#/workspace-authorization?section=organization', { waitUntil:'domcontentloaded' });
  await page.locator('.org-person').first().waitFor();
  const locales = [
    ['zh-CN', zhCN], ['zh-TW', zhTW], ['en', en], ['hi', hi],
  ] as const;
  const views = [
    ['permission.organization', '.org-person'],
    ['permission.members', '.mc-grid tbody tr'],
    ['permission.roles', '.rc-row'],
    ['permission.audit', '.audit-events tbody tr[data-row-key]'],
  ] as const;
  for (const [locale, labels] of locales) {
    await page.locator('.language-switch').press('Enter');
    await page.locator(`.language-option [lang="${locale}"]`).click();
    await expect(page.locator('html')).toHaveAttribute('lang', locale);
    for (const [index, [labelKey, selector]] of views.entries()) {
      const tab = page.locator('.authz-tabs').getByRole('tab').nth(index);
      await tab.click();
      await expect(tab).toHaveAttribute('aria-selected', 'true');
      await expect(tab).toContainText(labels[labelKey]);
      await expect(page.locator(selector).first()).toBeVisible();
    }
  }
  await page.setViewportSize({width:390,height:844});
  for (let index=0; index<views.length; index++) {
    const tab=page.locator('.authz-tabs').getByRole('tab').nth(index);
    await tab.click();
    await expect(tab).toHaveAttribute('aria-selected','true');
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  }
});
