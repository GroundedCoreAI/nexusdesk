import { test, expect } from '@playwright/test';

// Phase 5 · Agent memory configuration switches (docs/requirement/agent-memory/phase-5-agent-memory-config).
// Covers P5-FE-01..07. The app must be running; this spec only drives the mocked API.

const CAPS = { summary_enabled: true, memory_inject_enabled: true, memory_extract_enabled: true, memory_inject_max_items: 20, memory_search_limit: 5, memory_blacklist_auto_handoff: false };

function draft(overrides: Record<string, unknown> = {}) {
  return {
    system_prompt: '你是一位专业的售后客服。',
    tool_names: [],
    knowledge_base_ids: [],
    max_model_rounds: 6,
    model_profile_id: null,
    model_profile_version: null,
    reply_language: 'auto',
    summary_enabled: true,
    memory_enabled: true,
    memory_read_enabled: true,
    memory_write: true,
    memory_types: ['profile', 'preference', 'event'],
    memory_search_enabled: true,
    memory_write_mode: 'auto',
    memory_inject_max_items: null,
    memory_search_limit: null,
    memory_blacklist_auto_handoff: false,
    ...overrides,
  };
}

/** Route handler mirroring the agent editor's API surface. */
function agentRoutes(options: { role: string; caps?: Record<string, unknown>; draft?: Record<string, unknown>; onSave?: (config: any) => void }) {
  const caps = options.caps ?? CAPS;
  let agent: any = { id: 'agent-1', name: '售后服务助手', description: '解答产品问题', draft: draft(options.draft), draft_revision: 1, published_version: 1, archived: false, updated_at: '2026-10-01T00:00:00Z' };
  return async (route: any) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace('/api/v1', '');
    if (path === '/me') return route.fulfill({ json: { role: options.role, can_operate: options.role !== 'viewer', permissions: (options.role ?? 'admin') === 'admin' ? ['role.manage'] : [], tenant: '测试企业' } });
    if (path === '/agents/memory-config-caps') return route.fulfill({ json: caps });
    if (path === '/agents/catalog') return route.fulfill({ json: { items: [agent], total: 1, page: 1, page_size: 12 } });
    if (path === '/agents/agent-1' && request.method() === 'PUT') {
      const body = request.postDataJSON();
      options.onSave?.(body.config);
      agent = { ...agent, name: body.name, description: body.description, draft: body.config, draft_revision: agent.draft_revision + 1 };
      return route.fulfill({ json: agent });
    }
    if (path === '/agents/agent-1') return route.fulfill({ json: agent });
    if (path === '/agents/agent-1/evaluation-reports') return route.fulfill({ json: { items: [], total: 0, page: 1, page_size: 1, versions: [] } });
    if (path.startsWith('/model-gateway/catalog/')) return route.fulfill({ json: { items: [], total: 0 } });
    if (path === '/extensions/ui') return route.fulfill({ json: [] });
    if (path === '/tools' || path === '/knowledge-bases' || path === '/modules') return route.fulfill({ json: [] });
    return route.fulfill({ json: {} });
  };
}

async function openEditor(page: any, options: Parameters<typeof agentRoutes>[0]) {
  await page.addInitScript(() => sessionStorage.setItem('agent-platform-token', 'memory-ui-fixture'));
  await page.route('**/api/v1/**', agentRoutes(options));
  await page.goto('/#/agents/agent-1/config');
  await expect(page.getByLabel('AI 员工名称')).toHaveValue('售后服务助手');
}

async function openAdvanced(page: import('@playwright/test').Page) {
  await page.locator('#agent-memory').getByRole('button', { name: '高级配置' }).click();
  const dialog = page.getByRole('dialog', { name: '记忆高级配置' });
  await expect(dialog).toBeVisible();
  return dialog;
}

test('memory is simple by default and limits inherit platform values', async ({ page }) => {
  await openEditor(page, { role: 'admin' });
  const memory = page.locator('#agent-memory');
  await expect(memory.getByRole('switch', { name: '客户长期记忆' })).toBeChecked();
  await expect(memory.getByRole('switch')).toHaveCount(1);
  const advanced = await openAdvanced(page);
  await expect(advanced.getByRole('switch', { name: '读取记忆' })).toBeChecked();
  await expect(advanced.getByRole('switch', { name: '滚动摘要' })).toBeChecked();
  await expect(advanced.getByLabel('单次注入上限')).toHaveValue('');
  await expect(advanced.getByLabel('检索返回上限')).toHaveAttribute('placeholder', '使用平台默认值');
});

test('toggling long-term memory preserves settings and cancelling discards edits', async ({ page }) => {
  await openEditor(page, { role: 'admin', draft: { memory_write_mode: 'review', memory_inject_max_items: 12 } });
  const master = page.getByRole('switch', { name: '客户长期记忆' });
  await master.click();
  await expect(master).not.toBeChecked();
  await expect(page.getByText('关闭后，此 AI 员工 不再读取、写入或检索客户记忆。')).toBeVisible();
  await master.click();
  let advanced = await openAdvanced(page);
  await expect(advanced.getByRole('radio', { name: '全部人工确认', exact: true })).toBeChecked();
  await expect(advanced.getByLabel('单次注入上限')).toHaveValue('12');
  await advanced.getByRole('switch', { name: '读取记忆' }).click();
  await expect(advanced.getByLabel('单次注入上限')).toBeDisabled();
  await advanced.getByRole('button', { name: /取\s*消/ }).click();
  advanced = await openAdvanced(page);
  await expect(advanced.getByRole('switch', { name: '读取记忆' })).toBeChecked();
});

test('advanced edits apply to the draft before the existing save flow', async ({ page }) => {
  let saved: Record<string, unknown> | undefined;
  await openEditor(page, { role: 'admin', onSave: config => { saved = config; } });
  const advanced = await openAdvanced(page);
  await advanced.getByRole('radio', { name: '全部人工确认', exact: true }).check();
  await advanced.getByLabel('单次注入上限').fill('12');
  await advanced.getByRole('button', { name: '应用到草稿' }).click();
  await expect(page.locator('#agent-memory')).toContainText('写入需人工确认');
  expect(saved).toBeUndefined();
  await page.getByRole('button', { name: '保存草稿' }).click();
  await expect.poll(() => saved?.memory_write_mode).toBe('review');
  expect(saved?.memory_inject_max_items).toBe(12);
});

test('platform restrictions and read-only access are visible in advanced settings', async ({ page }) => {
  await openEditor(page, { role: 'viewer', caps: { ...CAPS, summary_enabled: false, memory_inject_enabled: false, memory_blacklist_auto_handoff: true } });
  await expect(page.getByRole('switch', { name: '客户长期记忆' })).toBeDisabled();
  await expect(page.locator('#agent-memory')).toContainText('受平台限制');
  const advanced = await openAdvanced(page);
  await expect(advanced.getByRole('switch', { name: '读取记忆' })).toBeDisabled();
  await expect(advanced.getByRole('switch', { name: '滚动摘要' })).not.toBeChecked();
  await expect(advanced.getByRole('switch', { name: '黑名单客户自动转人工' })).toBeChecked();
  await expect(advanced.getByRole('button', { name: '应用到草稿' })).toBeDisabled();
});
