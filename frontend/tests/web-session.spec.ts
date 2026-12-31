import {expect, test, type Page} from '@playwright/test';

// Opt in against a disposable deployment with both web apps and a provisioned user.
const username = process.env.E2E_WEB_USER;
const password = process.env.E2E_WEB_PASSWORD;
test.skip(!username || !password, 'Requires a provisioned local account for both apps');

async function signIn(page: Page) {
  await page.locator('input[autocomplete=username]').fill(username!);
  await page.locator('input[autocomplete=current-password]').fill(password!);
  await page.locator('button[type=submit]').click();
}

test('one browser session covers both apps and either app can revoke it', async ({page, context, baseURL}) => {
  const workspace = await context.newPage();
  const url = new URL('/workspace/', process.env.E2E_WORKSPACE_URL || baseURL);
  url.hash = '/directory';
  await workspace.goto(url.href);
  await expect(workspace).toHaveURL(/\/login\?app=workspace/);
  await signIn(workspace);
  await expect(workspace).toHaveURL(url.href);
  await expect(workspace.locator('.sidebar-account')).toBeVisible();
  await page.goto('/');
  const account = page.locator('.console-frame-account');
  await expect(account).toBeVisible();
  expect((await context.cookies()).some(c => c.httpOnly && ['nd_local_web','__Host-nd_web'].includes(c.name))).toBeTruthy();
  await account.click();
  await expect(page.getByRole('menuitem',{name:'进入工作空间'})).toBeVisible();
  await workspace.locator('.sidebar-sign-out').click();
  const form = (tab: Page) => expect(tab.locator('input[autocomplete=username]')).toBeVisible({timeout:15000});
  await Promise.all([form(page), form(workspace)]);
  await signIn(page);
  await expect(account).toBeVisible();
  await expect(workspace.locator('.sidebar-account')).toBeVisible({timeout:15000});
  await workspace.reload();
  await expect(workspace.locator('.sidebar-account')).toBeVisible();
  await account.click();
  await page.getByRole('menuitem',{name:'退出登录'}).click();
  await page.getByRole('dialog').locator('.ant-btn-primary').click();
  await Promise.all([form(page), form(workspace)]);
  await workspace.reload();
  await form(workspace);
});
