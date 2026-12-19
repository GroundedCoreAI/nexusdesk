import { expect, test } from '@playwright/test';

const root = '/authorization/governance';
const previewId = '3a04fa12-10aa-43b5-9a38-d8d553e9de2d';
const batch = { operations: [{ operation: 'revoke', id: '302d12ba-2968-4c67-bb79-a833f2cda107' }] };

test('scoped governance uses server preview and preserves the replay key on retry', async ({ page }) => {
  const commits: { key: string; body: unknown }[] = [];
  await page.route('**/api/v1/**', async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace('/api/v1', '');
    if (path === '/me') return route.fulfill({ json: { role: 'operator', can_operate: true, tenant: 'test', permissions: [] } });
    if (path === '/deployment') return route.fulfill({ json: { quickstart: false } });
    if (path === '/policy') return route.fulfill({ json: { tool_allowed_hosts: [] } });
    if (path === root + '/capabilities') {
      return route.fulfill({ json: { workspace_id: 'pilot', read: true, export: true, preview: true, commit: true } });
    }
    if (path === root + '/decisions') {
      expect(request.headers()['x-workspace-id']).toBe('pilot');
      return route.fulfill({
        json: {
          items: [{
            correlation_id: previewId, created_at: '2026-12-08T00:00:00Z',
            resource_type: 'TOOL', action: 'INVOKE', decision: 'deny',
            reason_code: 'GRANT_DENY', policy_version: 'v1',
          }],
          cursor: null,
        },
      });
    }
    if (path === root + '/grants/batches/preview') {
      expect(request.headers()['x-workspace-id']).toBe('pilot');
      expect(request.postDataJSON()).toEqual(batch);
      return route.fulfill({
        json: { id: previewId, revision: 7, creates: 0, revokes: 1, expires_at: '2026-12-08T01:00:00Z' },
      });
    }
    if (path === root + '/grants/batches/' + previewId + '/commit') {
      expect(request.headers()['x-workspace-id']).toBe('pilot');
      commits.push({ key: request.headers()['idempotency-key'], body: request.postDataJSON() });
      if (commits.length === 1) return route.fulfill({ status: 503, json: { detail: 'BATCH_STORE_UNAVAILABLE' } });
      return route.fulfill({ json: { ids: [batch.operations[0].id], changed: [true], revision: 8 } });
    }
    return route.fulfill({ json: [] });
  });
  await page.goto('/#/access');
  await expect(page.getByText('工作区 pilot', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: '查询决策' }).click();
  await expect(page.getByRole('cell', { name: 'GRANT_DENY' })).toBeVisible();
  await page.getByLabel('批量操作（JSON）').fill(JSON.stringify(batch));
  await expect(page.getByRole('button', { name: '提交批次' })).toBeDisabled();
  await page.getByRole('button', { name: '预览批次' }).click();
  await expect(page.getByText('预览到期时间')).toBeVisible();
  await page.getByRole('button', { name: '提交批次' }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('执行 0 项新增和 1 项撤销');
  await dialog.getByRole('button', { name: '提交批次' }).click();
  await expect(dialog.getByRole('alert')).toBeVisible();
  await dialog.getByRole('button', { name: '提交批次' }).click();
  await expect(page.getByText('批次已提交，版本 8，1 项操作生效')).toBeVisible();
  expect(commits).toHaveLength(2);
  expect(commits[0].key).toMatch(/^[0-9a-f-]{36}$/);
  expect(commits[0]).toEqual(commits[1]);
});

test('governance stays hidden when no lane is available', async ({ page }) => {
  await page.route('**/api/v1/**', async route => {
    const path = new URL(route.request().url()).pathname.replace('/api/v1', '');
    if (path === '/me') return route.fulfill({ json: { role: 'admin', can_operate: true, permissions: ['role.manage'], tenant: 'test' } });
    if (path === '/policy') return route.fulfill({ json: { tool_allowed_hosts: [] } });
    if (path === root + '/capabilities') {
      return route.fulfill({ status: 404, json: { detail: 'GOVERNANCE_NOT_AVAILABLE' } });
    }
    return route.fulfill({ json: [] });
  });
  const checked = page.waitForResponse(response => response.url().endsWith(root + '/capabilities'));
  await page.goto('/#/access');
  await checked;
  await expect(page.getByText('授权治理', { exact: true })).toHaveCount(0);
});
