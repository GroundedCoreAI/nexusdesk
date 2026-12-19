import { defaultSettings } from '../src/features/system-settings/settings';
import { expect, test, type Page } from '@playwright/test';
import en from '../src/i18n/locales/en.json' with { type: 'json' };
import hi from '../src/i18n/locales/hi.json' with { type: 'json' };
import zhCN from '../src/i18n/locales/zh-CN.json' with { type: 'json' };
import zhTW from '../src/i18n/locales/zh-TW.json' with { type: 'json' };

const roleId = 'b9e6d670-804e-4435-b21f-4acc9ca01235';
const member = { id: 'one', name: 'Ravi', username: 'ravi', enabled: true, identities: [], roles: ['Support'] };
const directory = {
  revision: 1, members: [member], sync: { status: 'unavailable' },
  items: [{ id: 'sales', namespace: 'local', source: 'local', name: 'Sales', parent_id: null, member_ids: [member.id] }],
};

async function setup(page: Page, language: string) {
  await page.addInitScript(lang => localStorage.setItem('agent-platform-language', lang), language);
  await page.route(/^https:\/\/fonts\./, route => route.abort());
  let failAudit = true;
  await page.route('**/api/v1/**', route => {
    const request = route.request();
    const path = new URL(request.url()).pathname.slice('/api/v1'.length);
    const workspace = request.headers()['x-workspace-id'];
    const json = (value: unknown) => route.fulfill({ json: value });
    switch (path) {
      case '/system/settings/preferences': return json({ version: 1, values: defaultSettings });
      case '/me': return json({ user_id: 'admin', permissions: ['role.manage'], tenant: 'local', can_operate: true });
      case '/policy': return json({ tool_allowed_hosts: [] });
      case '/members': return json({ items: [member], total: 1 });
      case '/authorization/directory/nodes': return json(directory);
      case '/authorization/workspace/workspaces':
        return json({ items: ['alpha','beta'].map(name => ({ name, workspace_id: name })) });
      case '/authorization/console/roles':
        return json({
          revision: 1, members: [member], editable_actions: ['ticket.read', 'team.manage', 'team.task.control'],
          items: [{ id: roleId, name: 'Support ' + workspace, scope_type: 'WORKSPACE',
            member_ids: [member.id], actions: ['ticket.read'], rules: [] }],
        });
      case '/authorization/roles/preview':
        expect(request.postDataJSON().remove).toEqual([roleId]);
        return json({
          expires_at: Math.floor(Date.now() / 1000) + 120,
          changes: [{ member_id: member.id, gained: [], lost: ['ticket.read'] }],
        });
      case '/authorization/audit/changes': {
        if (failAudit) return route.fulfill({ status: 503, json: {} });
        const first = new URL(request.url()).searchParams.get('page') === '1';
        return json({
          complete: false, has_more: first, total: null, members: null, roles: null, resources: null,
          operations: ['authorization.role.create'],
          items: [{ id: first ? 'event' : 'older', actor: first ? 'Ravi' : 'Priya', target: workspace, action: 'authorization.role.create',
            created_at: new Date().toISOString(), delta: {} }],
        });
      }
      default: return json([]);
    }
  });
  return () => { failAudit = false; };
}

for (const [language, labels] of Object.entries({ en, hi, 'zh-CN': zhCN, 'zh-TW': zhTW })) {
  test.describe(language, () => {
    test.use({ reducedMotion: 'reduce', locale: language });
    test('keyboard navigation, scoped draft and history', async ({ page }) => {
      await setup(page, language);
      await page.goto('/#/workspace-authorization?workspace=alpha&section=organization');
      const active = page.locator('.authz-tabs [aria-selected=true]');
      await expect(active).toHaveText(labels['permission.organization']);
      await expect(page.locator('html')).toHaveAttribute('lang', language);
      await page.locator('.org-person').press('Enter');
      await expect(active).toHaveText(labels['permission.members']);
      await page.locator('.mc-details .mc-card .mc-link').press('Enter');
      await expect(active).toHaveText(labels['permission.roles']);
      await expect(page.locator('.console-sider [aria-current=page]')).toHaveText(labels['permission.roles']);
      await page.getByRole('button', { name: labels['roleConsole.edit'] }).press('Enter');
      const added = page.locator('.rc-column input[type=checkbox]').last();
      await added.press('Space');
      await expect(added).toBeChecked();
      const original = page.url();
      const alternative = language === 'en' ? 'hi' : 'en';
      for (const [locale, caption] of [
        [alternative, (alternative === 'hi' ? hi : en)['permission.roles']],
        [language, labels['permission.roles']],
      ]) {
        await page.locator('.language-switch').press('Enter');
        await page.locator(`.language-option [lang="${locale}"]`).click();
        await expect(active).toHaveText(caption);
        await expect(added).toBeChecked();
        await expect(page).toHaveURL(original);
      }
      page.once('dialog', dialog => dialog.dismiss());
      await page.goBack();
      await expect(page).toHaveURL(original);
      await expect(added).toBeChecked();
      await page.setViewportSize({ width: 1024, height: 768 });
      const picker = page.locator('.authorization-picker .ant-select');
      await picker.click();
      page.once('dialog', dialog => dialog.accept());
      await page.keyboard.press('ArrowDown');
      await page.keyboard.press('Enter');
      await expect(page).toHaveURL(/workspace=beta&section=roles$/);
      await expect(page.locator('.rc-index')).toContainText('Support beta');
      await expect(page.locator('.rc-footer')).toHaveCount(0);
      await page.goBack();
      await expect(page).toHaveURL(original);
      await expect(page.locator('.rc-main')).toContainText('Support alpha');
      await expect(added).not.toBeChecked();
      await page.reload();
      await expect(page.locator('.rc-main')).toContainText('Support alpha');
    });

    test('localized member loss and distinct nested action previews', async ({ page }) => {
      await setup(page, language);
      await page.goto('/#/workspace-authorization?workspace=alpha&section=members&member=one');
      const details = page.locator('.mc-details');
      await details.getByRole('button', { name: labels['memberConsole.assign'] }).click();
      const modal = page.locator('.ant-modal');
      await modal.getByRole('checkbox').uncheck();
      await modal.getByRole('button', { name: labels['memberConsole.preview'] }).click();
      await expect(modal).toContainText(labels['actionHelp.ticket.read']);
      const apply = modal.getByRole('button', { name: labels['memberConsole.apply'] });
      await expect(apply).toBeDisabled();
      await modal.getByRole('checkbox').press('Space');
      await expect(apply).toBeEnabled();
      await page.keyboard.press('Escape');
      await expect(modal).toBeHidden();
      await details.locator('.mc-card .mc-link').click();
      await page.getByRole('button', { name: labels['roleConsole.edit'] }).click();
      const search = page.getByRole('textbox', { name: labels['roleConsole.actions'] });
      await search.fill('team.task.control');
      await page.locator('.rc-column').getByRole('checkbox').check();
      await search.clear();
      await expect(page.locator('.rc-column input:checked')).toHaveCount(2);
      await page.getByRole('button', { name: labels['roleConsole.preview'] }).click();
      await expect(modal).toContainText(labels['actionHelp.team.task.control']);
      await expect(modal).not.toContainText(labels['actionHelp.team.manage']);
    });

    test('mobile and 200% equivalent viewport, audit retry and focus', async ({ page }) => {
      const recover = await setup(page, language);
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto('/#/workspace-authorization?workspace=alpha&section=organization&node=sales&namespace=local');
      const tab = (name: string) => page.locator('.authz-tabs').getByRole('tab', { name });
      const checkWidth = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width);
      await expect(page.locator('.org-person')).toBeVisible();
      await checkWidth();
      await page.locator('.org-person').click();
      await expect(page.locator('.mc-details')).toContainText('Ravi');
      await checkWidth();
      await page.locator('.mc-details .mc-card .mc-link').click();
      await expect(page.locator('.rc-main')).toBeVisible();
      await checkWidth();
      await tab(labels['permission.audit']).press('Enter');
      const retry = page.locator('.authz-audit .ant-alert button');
      await expect(retry).toBeVisible();
      recover();
      await retry.press('Enter');
      const detail = page.locator('.audit-events tbody button');
      await expect(detail).toBeVisible();
      await checkWidth();
      await detail.press('Enter');
      await expect(page.locator('.ant-drawer .ant-descriptions')).toContainText('Ravi');
      await page.keyboard.press('Escape');
      await expect(detail).toBeFocused();
      await expect(page.locator('.audit-metrics strong')).toHaveText(['—', '—', '—', '—']);
      await expect(page.locator('.audit-events .ant-pagination')).toHaveCount(0);
      const pager = page.locator('.authz-audit .audit-switch').last();
      const previous = pager.getByRole('button', { name: labels['workspaceAuthorization.previous'] });
      const next = pager.getByRole('button', { name: labels['workspaceAuthorization.next'] });
      await expect(previous).toBeDisabled();
      await next.press('Enter');
      await expect(page.locator('.audit-events tbody')).toContainText('Priya');
      await expect(next).toBeDisabled();
      await previous.press('Enter');
      await expect(page.locator('.audit-events tbody')).toContainText('Ravi');
      // 1440 x 1000 at 200% browser zoom has a 720 x 500 CSS viewport.
      await page.setViewportSize({ width: 720, height: 500 });
      await checkWidth();
      await tab(labels['permission.roles']).press('Enter');
      await page.locator('.rc-index .rc-row').press('Enter');
      await expect(page.locator('.rc-main')).toBeVisible();
      await checkWidth();
    });
  });
}

test('late role results cannot replace the new workspace after switching', async ({ page }) => {
  await setup(page, 'en');
  let release!: () => void;
  const delayed = new Promise<void>(resolve => { release = resolve; });
  const roles = '**/api/v1/authorization/console/roles';
  await page.route(roles, async route => {
    if (route.request().headers()['x-workspace-id'] === 'alpha') await delayed;
    await route.fallback();
  });
  const started = page.waitForRequest(roles);
  await page.goto('/#/workspace-authorization?workspace=alpha&section=roles', { waitUntil: 'domcontentloaded' });
  await started;
  await page.locator('.authorization-picker .ant-select').click();
  await page.keyboard.press('ArrowDown');
  await page.keyboard.press('Enter');
  const role = page.locator('.rc-index .rc-row');
  await expect(role).toContainText('Support beta');
  const received = page.waitForResponse(response =>
    response.url().endsWith('/authorization/console/roles') && response.request().headers()['x-workspace-id'] === 'alpha');
  release();
  await (await received).finished();
  await role.press('Enter');
  await expect(page.locator('.rc-main')).toContainText('Support beta');
  await expect(page.locator('.authz-console')).not.toContainText('Support alpha');
});
