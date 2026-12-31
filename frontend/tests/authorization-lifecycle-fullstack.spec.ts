import { randomUUID } from 'node:crypto';
import { expect, test, type Locator, type Page } from '@playwright/test';

const enabled = process.env.E2E_AUTHORIZATION_KNOWLEDGE === '1';

async function select(page: Page, field: Locator, label: string) {
  await field.click();
  await page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden) .ant-select-item-option-content')
    .getByText(label, { exact: true }).click();
}

async function webProof(page: Page): Promise<string> {
  const response = await page.request.get('/api/v1/auth/web/session', {headers:{'X-NexusDesk-Web':'1'}});
  expect(response.ok()).toBeTruthy();
  const {proof} = await response.json();
  expect(proof).toBeTruthy();
  return proof;
}

async function signIn(page: Page, path: string, username: string, password: string) {
  await page.addInitScript(() => localStorage.setItem('agent-platform-language', 'zh-CN'));
  await page.route(/^https:\/\/fonts\./, route => route.abort());
  await page.goto('/#/' + path, { waitUntil: 'domcontentloaded' });
  await expect(page).toHaveURL(/#\/login$/);
  await page.locator('input[autocomplete=username]').fill(username);
  await page.locator('input[autocomplete=current-password]').fill(password);
  await page.locator('input[autocomplete=current-password]').press('Enter');
  await expect(page).toHaveURL(url => url.hash === '#/' + path);
}

async function createAndAssign(page: Page, role: string, member: string) {
  await page.goto('/#/workspace-authorization?section=roles');
  await page.getByRole('button', { name: '新建角色' }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('textbox', { name: '角色名称' }).fill(role);
  await dialog.getByRole('button', { name: '新建角色' }).click();
  await expect(page.locator('.rc-row[aria-pressed=true]')).toContainText(role);
  await changeRole(page, role, member, true);
}

async function changeRole(page: Page, role: string, member: string, assign: boolean) {
  await page.goto('/#/workspace-authorization?section=members');
  await page.locator('.mc-filters input').first().fill(member);
  const row = page.locator('.mc-grid tr').filter({ hasText: member });
  await row.locator('.mc-name').click();
  await page.locator('.mc-details').getByRole('button', { name: '分配角色' }).click();
  const editor = page.locator('.ant-modal');
  await editor.getByRole('checkbox', { name: role, exact: true }).setChecked(assign);
  await editor.getByRole('button', { name: '预览变更' }).click();
  if (!assign) await editor.getByRole('checkbox', { name: /可能失去/ }).check();
  await editor.getByRole('button', { name: '确认变更' }).click();
  await expect(editor).toBeHidden();
  if (assign) await expect(row).toContainText(role);
  else await expect(row).not.toContainText(role);
  if (await page.locator('.ant-drawer .mc-details').isVisible()) await page.keyboard.press('Escape');
}

test('Quickstart configures and withdraws business-role access through the browser', async ({ page, browser, baseURL }) => {
  test.skip(!enabled, 'Run against a Quickstart with the protected Knowledge demo enabled');
  test.setTimeout(150000);
  page.setDefaultTimeout(15000);
  const suffix = randomUUID().slice(0, 8);
  const role = '售后业务 ' + suffix;
  const nameA = '客服甲 ' + suffix;
  const nameB = '客服乙 ' + suffix;
  const libraryName = '售后政策 ' + suffix;

  await signIn(page, 'workspace-authorization?section=members', process.env.E2E_QA_ADMIN_USER ?? 'admin', process.env.E2E_QA_ADMIN_PASSWORD ?? 'nexusdesk');
  async function invite(name: string, username: string) {
    await page.getByRole('button', { name: /新增成员/ }).click();
    const dialog = page.getByRole('dialog');
    await dialog.getByLabel('姓名', { exact: true }).fill(name);
    await dialog.getByLabel('登录账号', { exact: true }).fill(username);
    const received = page.waitForResponse(response =>
      response.url().endsWith('/api/v1/members/invite') && response.request().method() === 'POST');
    await dialog.getByRole('button', { name: /确\s*定/ }).click();
    const response = await received;
    expect(response.status()).toBe(201);
    const data = await response.json() as { temporary_password: string };
    await expect(page.locator('.access-credential')).toContainText(name);
    return data.temporary_password;
  }

  const usernameA = 'qa-first-' + suffix;
  const usernameB = 'qa-second-' + suffix;
  const passA = await invite(nameA, usernameA);
  const passB = await invite(nameB, usernameB);
  await changeRole(page, '操作员', nameA, true);
  await changeRole(page, '操作员', nameB, true);
  await createAndAssign(page, role, nameA);
  await page.locator('.mc-filters input').first().fill(nameB);
  const other = page.locator('.mc-grid tr').filter({ hasText: nameB });
  await expect(other).toBeVisible();
  await expect(other).not.toContainText(role);

  await page.goto('/#/knowledge/manage/create');
  await page.getByLabel('知识库名称').fill(libraryName);
  await page.getByLabel('知识库描述').fill('授权 UI 测试');
  await select(page, page.getByRole('combobox', { name: '检索方式' }), '仅关键词检索');
  await page.getByRole('button', { name: /下一步.*数据处理配置/ }).click();
  await page.getByRole('button', { name: /下一步.*访问权限/ }).click();
  await page.getByRole('button', { name: /下一步.*确认创建/ }).click();
  const newLibrary = page.waitForResponse(response => response.url().endsWith('/api/v1/knowledge-bases')
    && response.request().method() === 'POST');
  await page.getByRole('button', { name: /确认创建/ }).click();
  const createdLibrary = await newLibrary;
  expect(createdLibrary.ok()).toBeTruthy();
  const { id: libraryId } = await createdLibrary.json() as { id: string };
  await page.goto('/#/knowledge/manage/library/' + libraryId + '/import');
  await page.locator('input[type=file]').setInputFiles([
    { name: 'allowed.md', mimeType: 'text/markdown', buffer: Buffer.from('# Standard\nreturns marker permitted 15 days ' + suffix) },
    { name: 'denied.md', mimeType: 'text/markdown', buffer: Buffer.from('# Restricted\nreturns marker restricted 90 days ' + suffix) },
  ]);
  await page.getByRole('button', { name: /确认导入/ }).click();
  await page.getByRole('button', { name: /查看文档/ }).click();
  await page.getByRole('button', { name: '发布管理' }).click();
  await page.getByRole('dialog').getByRole('button', { name: /发\s*布/ }).click();
  const processing = page.getByText('已完成', { exact: true }).first();
  await expect(processing).toBeVisible({ timeout: 30000 });

  const restrictedId = await page.evaluate(async ({id, proof}) => {
    const response = await fetch('/api/v1/knowledge-workspace/libraries/' + id, {
      headers: { Authorization: 'Bearer ' + proof },
    });
    const library = await response.json() as { documents: { title: string; document_id: string }[] };
    return library.documents.find(doc => doc.title.startsWith('denied'))?.document_id;
  }, {id: libraryId, proof: await webProof(page)});
  expect(restrictedId).toBeTruthy();
  await page.getByRole('tab', { name: '权限管理' }).click();
  const enrolled = page.waitForResponse(response => response.url().includes('/libraries/' + libraryId + '/enrollment')
    && response.request().method() === 'PUT');
  await page.getByRole('button', { name: '配置权限' }).click();
  await page.getByRole('dialog').getByRole('button', { name: '确认切换' }).click();
  expect((await enrolled).status()).toBe(204);

  await page.goto('/#/workspace-authorization?section=resources');
  await page.getByRole('tab', { name: '知识库', exact: true }).click();
  const libraryPicker = page.getByRole('combobox', { name: '选择知识库' });
  await libraryPicker.fill(libraryName);
  await page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden)')
    .getByText(libraryName, { exact: false }).click();
  const form = page.getByRole('dialog').locator('form');
  await page.locator('.authorization-rule-actions').getByRole('button', { name: '新增授权' }).click();
  await select(page, form.getByRole('combobox', { name: '规则目标', exact: true }), '整个知识库');
  await select(page, form.getByRole('combobox', { name: /权限$/ }), '检索');
  await select(page, form.getByRole('combobox', { name: /授权对象$/ }), role);
  await form.getByRole('button', { name: '新增授权' }).click();
  await expect(page.getByRole('row').filter({ hasText: role })).toContainText('生效');
  await page.locator('.authorization-rule-actions').getByRole('button', { name: '新增授权' }).click();
  await form.getByRole('combobox', { name: '规则目标', exact: true }).click();
  await page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden) .ant-select-item-option-content')
    .getByText(/denied/i).click();
  await select(page, form.getByRole('combobox', { name: /权限$/ }), '检索');
  await select(page, form.getByRole('combobox', { name: /授权对象$/ }), role);
  await select(page, form.getByRole('combobox', { name: /授权效果$/ }), '拒绝');
  await form.getByRole('button', { name: '新增授权' }).click();
  await expect(page.getByRole('row').filter({ hasText: /denied/i })).toContainText('拒绝');


  const [contextA, contextB] = await Promise.all([
    browser.newContext({ baseURL, ignoreHTTPSErrors: true, locale: 'zh-CN' }),
    browser.newContext({ baseURL, ignoreHTTPSErrors: true, locale: 'zh-CN' }),
  ]);
  try {
    const [memberA, memberB] = await Promise.all([contextA.newPage(), contextB.newPage()]);
    await signIn(memberA, 'workspace-authorization', usernameA, passA);
    await signIn(memberB, 'workspace-authorization', usernameB, passB);
    const libraryMenu = (member: Page) => member.getByRole('combobox', { name: /知识库$/ });
    await libraryMenu(memberB).fill(libraryName);
    const memberChoices = memberB.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden)');
    await expect(memberChoices.getByText(libraryName, { exact: true })).toHaveCount(0);
    await libraryMenu(memberA).fill(libraryName);
    await memberA.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden)')
      .getByText(libraryName, { exact: true }).click();
    await select(memberA, memberA.getByRole('combobox', { name: '查询示例', exact: true }).first(),
      '普通订单退货期限');
    await expect(memberA.getByLabel('查询内容').first()).toHaveValue('普通订单收到后多少天内可以申请退货？');
    async function search(member: Page) {
      await member.getByLabel('查询内容').first().fill('returns marker');
      const response = member.waitForResponse(result =>
        result.url().endsWith('/api/v1/knowledge-workspace/search') && result.request().method() === 'POST');
      await member.getByRole('button', { name: /^检\s*索$/ }).click();
      const result = await response;
      expect(result.ok()).toBeTruthy();
      return (await result.json() as { items: unknown[] }).items;
    }
    await search(memberA);
    await expect(memberA.getByText('returns marker permitted 15 days', { exact: false })).toBeVisible();
    await expect(memberA.getByText('returns marker restricted 90 days', { exact: false })).toHaveCount(0);

    await changeRole(page, role, nameA, false);
    // Removal invalidates the old session. Verify the old token and the new sign-in separately.
    const token = await webProof(memberA);
    const stale = await memberA.request.get('/api/v1/me', { headers: { Authorization: 'Bearer ' + token } });
    expect(stale.status()).toBe(401);
    const fresh = await contextA.newPage();
    await signIn(fresh, 'workspace-authorization', usernameA, passA);
    await libraryMenu(fresh).fill(libraryName);
    await expect(fresh.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden)')
      .getByText(libraryName, { exact: true })).toHaveCount(0);
    await expect(fresh.getByText('returns marker permitted 15 days', { exact: false })).toHaveCount(0);
  } finally {
    await contextA.close();
    await contextB.close();
  }
});

test('menu grant denies a member deep links and revoke restores inherited access', async ({ page, browser, baseURL }) => {
  test.skip(process.env.E2E_AUTHORIZATION_MENU !== '1', 'Requires an isolated Quickstart');
  page.setDefaultTimeout(12000);
  const username = 'menu-' + randomUUID().slice(0, 8);
  await page.goto('/#/workspace-authorization?resource=menu');
  await expect(page).toHaveURL(/#\/login$/);
  await page.locator('input[autocomplete=current-password]').press('Enter');
  for (const [tab, hash] of [['知识库', '#/knowledge/manage'], ['Skill', '#/skills'], ['连接器', '#/tools']]) {
    await page.getByRole('tab', { name: tab, exact: true }).click();
    const opened = page.waitForEvent('popup');
    await page.locator('.authorization-rule-actions a').click();
    const center = await opened;
    await expect(center).toHaveURL(url => url.hash === hash);
    await expect(center.getByRole('navigation')).toBeVisible();
    expect(await center.evaluate(() => window.opener === null)).toBe(true);
    await center.close();
    await expect(page.getByRole('tab', { name: tab, exact: true })).toHaveAttribute('aria-selected', 'true');
  }
  await page.getByRole('tab', { name: '菜单页面' }).click();
  const tree = page.locator('.authorization-menu-tree');
  await tree.getByText('知识库', { exact: true }).click();
  const adminToken = await webProof(page);
  const invited = await page.request.post('/api/v1/members/invite', {
    headers: { Authorization: 'Bearer ' + adminToken }, data: { username, name: username, role: 'viewer' },
  });
  expect(invited.status()).toBe(201);
  await page.getByRole('button', { name: '新增授权', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await select(page, dialog.getByRole('combobox', { name: /授权对象类型/ }), '成员');
  await dialog.getByRole('combobox', { name: /授权对象$/ }).fill(username);
  await page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden) .ant-select-item-option-content')
    .getByText(username, { exact: true }).click();
  await select(page, dialog.getByRole('combobox', { name: /授权效果/ }), '拒绝');
  await dialog.getByRole('button', { name: '新增授权' }).click();
  const row = page.getByRole('row').filter({ hasText: username });
  await expect(row).toContainText('拒绝');
  const context = await browser.newContext({ baseURL, locale: 'zh-CN', ignoreHTTPSErrors: true });
  try {
    const viewer = await context.newPage();
    viewer.setDefaultTimeout(10000);
    await signIn(viewer, 'knowledge/manage', username, (await invited.json()).temporary_password);
    await expect(viewer.getByText('当前账号无权访问此页面。')).toBeVisible();
    await viewer.goto('/#/workspace-authorization?resource=menu');
    await viewer.getByRole('combobox', { name: '菜单页面' }).fill('知识库');
    await viewer.locator('.ant-select-item-option-content').getByText('知识库', { exact: true }).click();
    await expect(viewer.getByText('知识库 · 拒绝')).toBeVisible();
    await row.getByRole('button', { name: /撤\s*销/ }).click();
    await page.getByRole('tooltip').getByRole('button', { name: /确\s*定/ }).click();
    await expect(row).toContainText('已撤销');
    await viewer.getByRole('button', { name: /刷\s*新/ }).click();
    await expect(viewer.getByText('知识库 · 允许')).toBeVisible();
    await viewer.goto('/#/knowledge/manage');
    await expect(viewer.locator('.module-knowledge')).toBeVisible();
    await expect(viewer.getByText('当前账号无权访问此页面。')).toHaveCount(0);
  } finally {
    await context.close();
  }
});

test('published Skill and exact Tool grants control a real browser run', async ({ page, browser, baseURL }) => {
  test.skip(process.env.E2E_AUTHORIZATION_SKILL !== '1', 'Requires protected Knowledge Quickstart with no prior reviewed Skill draft');
  test.setTimeout(180000);
  page.setDefaultTimeout(15000);
  const suffix = randomUUID().slice(0, 8);
  const name = '授权运行 ' + suffix;
  const memberName = '运行成员 ' + suffix;
  const login = 'qa-skill-' + suffix;
  await signIn(page, 'workspace-authorization?section=roles', process.env.E2E_QA_ADMIN_USER ?? 'admin', process.env.E2E_QA_ADMIN_PASSWORD ?? 'nexusdesk');
  const adminToken = await webProof(page);
  const headers = { 'X-Workspace-ID': 'default', Authorization: 'Bearer ' + adminToken };
  async function fixture<T>(path: string, data: unknown, expected: number): Promise<T> {
    const result = await page.request.post('/api/v1' + path, { headers, data });
    expect(result.status(), path).toBe(expected);
    return result.json() as Promise<T>;
  }

  // Supporting runtime fixtures. Role, Skill release, permission rules and runs use the browser controls.
  const connection = await fixture<{ id: string }>('/model-gateway/connections', { name, protocol: 'demo' }, 201);
  const model = await fixture<{ id: string }>('/model-gateway/models', {
    name, connection_id: connection.id, model_name: 'demo', operations: ['chat'], tool_calling: true,
  }, 201);
  const profile = await fixture<{ id: string }>('/model-gateway/profiles', {
    name, model_id: model.id, operation: 'chat',
  }, 201);
  await fixture('/model-gateway/profiles/' + profile.id + '/publish', { revision: 1 }, 200);
  const employee = await fixture<{ id: string }>('/agents', {
    name,
    config: {
      system_prompt: 'Use the ticket lookup tool.', model_profile_id: profile.id,
      model_profile_version: 1, tool_names: ['ticket_lookup'],
    },
  }, 201);
  await fixture('/agents/' + employee.id + '/publish', { revision: 1 }, 200);
  const invited = await fixture<{ temporary_password: string }>('/members/invite', {
    username: login, name: memberName, role: 'operator',
  }, 201);

  await createAndAssign(page, name, memberName);

  const existingSkill = await page.request.get('/api/v1/skills/ticket-lookup-query', { headers });
  if (existingSkill.ok()) {
    expect((await existingSkill.json()).published_version).toBe(1);
  } else {
    expect(existingSkill.status()).toBe(404);
    await page.goto('/#/workspace-authorization?section=resources');
    await page.getByRole('tab', { name: 'Skill', exact: true }).click();
    await page.getByRole('button', { name: '创建已审核查询 Skill 草稿' }).click();
    await expect(page).toHaveURL(/#\/skills\/ticket-lookup-query\/edit$/);
    await page.getByRole('button', { name: /测试$/ }).first().click();
    await page.getByLabel(/ticket_id/).fill('00000000-0000-4000-8000-000000000001');
    const resultReady = page.waitForResponse(result => result.url().endsWith('/test-runs')
      && result.request().method() === 'POST');
    await page.getByRole('button', { name: /运行测试/ }).click();
    expect((await (await resultReady).json()).status).toBe('passed');
    await page.getByRole('button', { name: /继续.*发布/ }).click();
    await page.getByRole('button', { name: /发布首个版本/ }).click();
    await page.getByPlaceholder('概述本次变更以及发布原因').fill('Authorization lifecycle acceptance');
    const release = page.waitForResponse(result => result.url().endsWith('/publish')
      && result.request().method() === 'POST');
    await page.getByRole('dialog').getByRole('button', { name: /确认发布/ }).click();
    expect((await (await release).json()).version).toBe(1);
  }

  const scope = { 'X-Workspace-ID': 'default' };
  const memberContext = await browser.newContext({ baseURL, ignoreHTTPSErrors: true, locale: 'zh-CN' });
  try {
    const member = await memberContext.newPage();
    await signIn(member, 'workspace-authorization', login, invited.temporary_password);
    await member.getByRole('tab', { name: 'Skill', exact: true }).click();
    const employees = member.getByRole('combobox', { name: /已发布 AI 员工/ });
    await employees.fill(name);
    await member.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden)')
      .getByText(name, { exact: true }).click();
    await select(member, member.getByRole('combobox', { name: /Skill$/ }), 'Ticket lookup query');
    await expect(member.getByText('1.0.0 · #1', { exact: true })).toBeVisible();
    await select(member, member.getByRole('combobox', { name: '查询示例', exact: true }).last(),
      '查询客服工单状态');
    await expect(member.getByLabel(/查询内容/).last()).toHaveValue('查询工单 00000000-0000-4000-8000-000000000001');
    async function checkRun() {
      const submitted = member.waitForResponse(result => result.url().endsWith('/api/v1/runs')
        && result.request().method() === 'POST');
      await member.getByRole('button', { name: /运行已审核查询 Skill/ }).click();
      const response = await submitted;
      expect(response.status()).toBe(202);
      const { id } = await response.json() as { id: string };
      const token = await webProof(member);
      let run: { status: string; error_code: string | null; output: string | null } | undefined;
      await expect.poll(async () => {
        const status = await member.request.get('/api/v1/runs/' + id, {
          headers: { ...scope, Authorization: 'Bearer ' + token },
        });
        if (!status.ok()) return false;
        run = await status.json() as typeof run;
        return run?.status === 'completed' || run?.status === 'failed';
      }).toBeTruthy();
      return run!;
    }
    expect((await checkRun()).error_code).toBe('SKILL_GRANT_DENY');

    await page.goto('/#/workspace-authorization?section=resources');
    await page.getByRole('tab', { name: 'Skill', exact: true }).click();
    const form = page.getByRole('dialog').locator('form');
    for (const [tab, key] of [['Skill', 'Ticket lookup query'], ['连接器', '客服工单查询']]) {
      await page.getByRole('tab', { name: tab, exact: true }).click();
      const pane = page.getByRole('tabpanel', { name: tab, exact: true });
      await pane.getByRole('combobox', { name: tab === '连接器' ? '选择连接器或工具' : '选择 Skill', exact: true }).click();
      await page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden) .ant-select-item-option-content').filter({ hasText: key }).click();
      await page.locator('.authorization-rule-actions').getByRole('button', { name: '新增授权' }).click();
      await select(page, form.getByRole('combobox', { name: /授权对象$/ }), name);
      const created = page.waitForResponse(response => response.url().endsWith('/authorization/grants')
        && response.request().method() === 'POST');
      await form.getByRole('button', { name: '新增授权' }).click();
      expect((await created).status()).toBe(201);
      await expect(page.getByRole('row').filter({ hasText: key }).filter({ hasText: name })).toContainText('生效');
    }
    const allowed = await checkRun();
    expect(allowed.status).toBe('completed');
    expect(allowed.output).toContain('ticket_not_found');

    await page.locator('.authorization-rule-actions').getByRole('button', { name: '新增授权' }).click();
    await select(page, form.getByRole('combobox', { name: /授权对象$/ }), name);
    await select(page, form.getByRole('combobox', { name: /授权效果$/ }), '拒绝');
    const toolDenyCreated = page.waitForResponse(response => response.url().endsWith('/authorization/grants')
      && response.request().method() === 'POST');
    await form.getByRole('button', { name: '新增授权' }).click();
    expect((await toolDenyCreated).status()).toBe(201);
    const toolDeny = page.getByRole('row').filter({ hasText: '客服工单查询' }).filter({ hasText: name })
      .filter({ has: page.getByRole('cell', { name: '拒绝', exact: true }) });
    await expect(toolDeny).toContainText('生效');
    expect((await checkRun()).output ?? '').not.toContain('ticket_not_found');
    await toolDeny.getByRole('button', { name: /撤\s*销/ }).click();
    const toolDenyRevoked = page.waitForResponse(response => response.url().includes('/authorization/grants/')
      && response.request().method() === 'DELETE');
    await page.getByRole('tooltip').getByRole('button', { name: /确\s*定/ }).click();
    expect((await toolDenyRevoked).status()).toBe(204);
    expect((await checkRun()).output).toContain('ticket_not_found');

    await page.getByRole('tab', { name: 'Skill', exact: true }).click();
    const skillRule = page.getByRole('row').filter({ hasText: 'Ticket lookup query' }).filter({ hasText: name });
    await skillRule.getByRole('button', { name: /撤\s*销/ }).click();
    const revoked = page.waitForResponse(response => response.url().includes('/authorization/grants/')
      && response.request().method() === 'DELETE');
    await page.getByRole('tooltip').getByRole('button', { name: /确\s*定/ }).click();
    expect((await revoked).status()).toBe(204);
    expect((await checkRun()).error_code).toBe('SKILL_GRANT_DENY');
  } finally {
    await memberContext.close();
  }
});
