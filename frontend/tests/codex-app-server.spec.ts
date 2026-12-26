import { expect, test } from '@playwright/test';

const token = process.env.ND_CODEX_TEST_TOKEN;
const profile = process.env.ND_CODEX_TEST_PROFILE;

// Opt in only on a disposable stack with a published tool-capable chat profile.
test('App Server saves, reloads, publishes and switches back to CLI', async ({ page, request, baseURL }) => {
  test.skip(!token || !profile || !baseURL || new URL(baseURL).hostname !== '127.0.0.1',
    'Requires the isolated Codex validation stack');
  const headers = { Authorization: 'Bearer ' + token };
  const api = '/api/v1/agents';
  const schema = await request.get(api + '/config-schema', { headers });
  expect((await schema.json()).codex.app_server).toBe(true);
  const created = await request.post(api, { headers, data: {
    name: 'P36-' + Date.now(), description: 'Local validation',
    config: { system_prompt: 'Validation only', model_profile_id: profile, model_profile_version: 1 },
  } });
  expect(created.status(), await created.text()).toBe(201);
  const { id } = await created.json();
  const path = api + '/' + id;
  await page.addInitScript(value => {
    sessionStorage.setItem('agent-platform-token', value);
    localStorage.setItem('agent-platform-language', 'zh-CN');
  }, token!);
  const field = (label: string) => page.getByLabel(label, { exact: true });
  async function choose(label: string, option: string) {
    await field(label).click();
    const item = page.locator('.ant-select-item-option:visible').filter({ hasText: option }).first();
    await expect(item).not.toHaveClass(/option-disabled/);
    await item.click();
  }
  async function submit(publish: boolean) {
    const url = path + (publish ? '/publish' : '');
    const response = page.waitForResponse(r => new URL(r.url()).pathname === url &&
      r.request().method() === (publish ? 'POST' : 'PUT'), { timeout: 10000 });
    await page.getByRole('button', { name: publish ? /^发\s*布$/ : '保存草稿' }).click();
    const result = await response;
    expect(result.status(), await result.text()).toBe(200);
    return (await request.get(path, { headers })).json();
  }
  await page.goto('/#/employees/' + id + '/config');
  await choose('运行方式', 'Codex CLI');
  await choose('Codex 模型方案（模型网关）', ' · v1');
  await choose('Codex 协议', 'Codex App Server');
  await choose('命令审批', '逐次询问');
  await choose('运行方式', '平台对话');
  await choose('运行方式', 'Codex CLI');
  await expect(field('命令审批')).toHaveCount(0);
  await choose('Codex 协议', 'Codex App Server');
  await expect(page.locator('#agent-engine')).toContainText('始终拒绝');
  await choose('命令审批', '逐次询问');
  await choose('会话模式', '持续会话');
  await field('允许补充信息和追加指令').uncheck();
  await field('执行超时（秒）').fill('123');
  const saved = await submit(false);
  expect(saved.draft).toMatchObject({
    engine: { engine_id: 'codex', protocol_id: 'app_server' },
    codex: { protocol: 'app_server', version: '0.177.0', timeout_seconds: 123,
      approval_mode: 'on-request', session_mode: 'persistent', sandbox_mode: 'read-only' },
    disabled_capabilities: expect.arrayContaining(['interactive_input']),
  });
  await page.reload();
  await expect(field('执行超时（秒）')).toHaveValue('123');
  await expect(field('允许补充信息和追加指令')).not.toBeChecked();
  await expect(page.locator('#agent-engine')).toContainText('逐次询问');
  expect((await submit(true)).published_version).toBe(1);
  await page.reload();
  await choose('Codex 协议', 'Codex CLI');
  await expect(field('命令审批')).toHaveCount(0);
  const fallback = await submit(true);
  expect(fallback.published_version).toBe(2);
  expect(fallback.draft).toMatchObject({
    engine: { protocol_id: 'cli_exec' }, codex: { protocol: 'cli_exec', approval_mode: 'never' },
  });

  // Rollback promotes a historical version and must leave the CLI draft intact.
  for (const version of [1, 2]) {
    const rollback = await request.post(path + '/rollback', { headers, data: { version } });
    expect(rollback.status(), await rollback.text()).toBe(200);
    const current = await (await request.get(path, { headers })).json();
    expect(current.published_version).toBe(version);
    expect(current.draft.engine.protocol_id).toBe('cli_exec');
  }
});
