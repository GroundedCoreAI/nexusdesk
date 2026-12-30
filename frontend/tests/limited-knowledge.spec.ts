import { expect, test } from '@playwright/test';

test('a reader sees only scoped choices without privileged background requests', async ({ page }) => {
  const denied: string[] = [];
  await page.addInitScript(() => {
    sessionStorage.setItem('agent-platform-token', 'reader');
    sessionStorage.setItem('nexusdesk-console-workspace', 'sandbox-test');
  });
  await page.route('**/api/v1/**', route => {
    const path = new URL(route.request().url()).pathname.slice('/api/v1'.length);
    if (path === '/me') return route.fulfill({ json: {
      auth_source: 'local', tenant: 'trial', role: 'custom', actor: 'reader', permissions: ['knowledge.read'],
      eligible_workspaces: [{ business_id: 'customer-service', workspace_id: 'sandbox-test', name: 'Sandbox QA' }],
    } });
    if (path === '/authorization/workspace/menu-access') {
      return route.fulfill({ json: { items: [{ id: 'knowledge', allowed: true }] } });
    }
    if (path === '/extensions/ui') return route.fulfill({ json: [] });
    if (path === '/knowledge-workspace/search-library-choices') {
      expect(route.request().headers()['x-workspace-id']).toBe('sandbox-test');
      return route.fulfill({ json: { items: [{ id: 'qa', name: 'QA Readable Library' }] } });
    }
    if (['/extensions/capabilities', '/knowledge-bases', '/system/settings/preferences',
      '/notifications/unread-count', '/knowledge-workspace/documents'].includes(path)) {
      denied.push(path);
      return route.fulfill({ status: 403, json: { detail: 'insufficient_permission' } });
    }
    return route.fulfill({ json: { items: [] } });
  });
  await page.goto('/#/knowledge/manage');
  await expect(page.getByText('QA Readable Library')).toBeVisible();
  expect(denied).toEqual([]);
});
