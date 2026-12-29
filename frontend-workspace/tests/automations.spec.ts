import { test, expect, type Page } from '@playwright/test';
import { randomUUID } from 'node:crypto';

async function setup(page: Page, permissions = ['team.task.read', 'team.task.submit']) {
  const activated = new Set<string>();
  const calls: { path: string; body: Record<string, unknown> }[] = [];
  const data = { empty: false, status: 200, conflict: false, version: 4, state: 'enabled' };
  await page.addInitScript(
    (value) => sessionStorage.setItem('nexusdesk-workspace-token', value),
    randomUUID(),
  );
  await page.route('**/api/v1/**', async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname.slice('/api/v1'.length);
    const send = (json: unknown, status = 200) => route.fulfill({ json, status });
    if (path === '/me') return send({ actor: 'Owner', workspace_id: 'demo', permissions });
    if (!path.startsWith('/task-plans')) return send({ items: [] });
    expect(req.headers()['x-workspace-id']).toBe('demo');
    if (data.status !== 200) return send({}, data.status);
    if (path === '/task-plans/metrics')
      return send({ enabled: 12, pending: 3, awaiting_approval: 2, triggered_today: 15 });
    if (req.method() === 'POST') {
      const body = req.postDataJSON();
      calls.push({ path, body });
      if (data.conflict) return send({}, 409);
      if (path.endsWith('/runs')) return send({ approval_state: 'pending' }, 202);
      if (path === '/task-plans/0/state') data.state = body.action === 'pause' ? 'paused' : 'enabled';
      if (path === '/task-plans/0/state') data.version++;
      if (body.action === 'enable') activated.add(path.split('/')[2]);
      return send({});
    }
    const params = url.searchParams;
    const offset = Number(params.get('offset'));
    if (data.empty) return send([]);
    const plans = Array.from({ length: 21 }, (_, i) => ({
      id: String(i),
      name: i === 0 ? '每日运营简报' : i === 1 ? '验收后整理反馈' : '项目进展 ' + i,
      instruction: '汇总最新进展',
      revision: i === 0 ? data.version : 4,
      team_id: i % 2 ? 'team' : null,
      guardrails: i === 0 ? { approval_mode: 'each_run' } : {},
      schedule: i === 1 ? { kind: 'accepted' } : { kind: 'daily', at: '09:00', timezone: 'Asia/Shanghai' },
      state: i === 0 ? data.state : i === 1 || activated.has(String(i)) ? 'enabled' : 'draft',
      next_due_at: i === 0 && data.state === 'enabled' ? '2027-05-12T01:00:00Z' : null,
    })).filter(
      (p) =>
        p.name.includes(params.get('q') || '') && (!params.get('state') || p.state === params.get('state')),
    );
    return send(plans.slice(offset, offset + Number(params.get('size'))));
  });
  return { calls, data };
}

test('navigate, inspect, search all pages and confirm revision-bound actions', async ({ page }) => {
  const { calls } = await setup(page);
  await page.goto('./#/');
  await page.getByRole('navigation').getByText('自动化任务').click();
  const brief = page.getByRole('article', { name: '每日运营简报' });
  await expect(brief).toContainText('每天 09:00');
  await page.screenshot({ path: test.info().outputPath('center.png') });
  await expect(page.locator('.auto-stats')).toContainText('待审批2');
  await expect(page.getByRole('article', { name: '验收后整理反馈' }).getByText('立即触发')).toHaveCount(0);
  await brief.locator('summary').click();
  await expect(brief.getByText('汇总最新进展')).toBeVisible();
  const modal = page.getByRole('dialog');
  await brief.getByText('暂停').click();
  await modal.getByRole('button', { name: '取消' }).click();
  expect(calls).toHaveLength(0);
  await brief.getByText('立即触发').click();
  await modal.getByRole('button', { name: '立即触发' }).click();
  await expect(page.getByRole('status')).toContainText('等待审批');
  expect(calls[0]).toMatchObject({
    path: '/task-plans/0/runs',
    body: { revision: 4, request_id: expect.stringMatching(/^[0-9a-f-]{36}$/) },
  });
  await brief.getByText('暂停', { exact: true }).click();
  await modal.getByRole('button', { name: '暂停' }).click();
  await expect(brief).toContainText('已暂停');
  expect(calls[1].body).toEqual({ revision: 4, action: 'pause' });
  await page
    .getByRole('article', { name: '项目进展 2', exact: true })
    .getByRole('button', { name: '启用' })
    .click();
  await modal.getByRole('button', { name: '启用' }).click();
  await expect(page.getByRole('status')).toContainText('计划已启用');
  expect(calls[2]).toEqual({ path: '/task-plans/2/state', body: { revision: 4, action: 'enable' } });
  await page.getByText('下一页').click();
  await expect(page.getByRole('article')).toHaveCount(1);
  await page.getByRole('searchbox').fill('简报');
  await expect(brief).toBeVisible();
  await page.getByRole('combobox').selectOption('enabled');
  await expect(page.getByText('没有符合条件的计划')).toBeVisible();
});

test('mobile reader has no write controls', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 800 });
  await setup(page, ['team.task.read']);
  await page.goto('./#/automations');
  await expect(page.getByRole('article')).toHaveCount(20);
  await page.screenshot({ path: test.info().outputPath('mobile.png') });
  await expect(page.getByRole('article').getByRole('button', { name: '执行记录' })).toHaveCount(20);
  await expect(
    page.getByRole('article').getByRole('button', { name: /暂停|编辑|启用|归档|立即触发/ }),
  ).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
});

test('no read permission hides navigation and avoids plan requests', async ({ page }) => {
  await setup(page, []);
  const requests: string[] = [];
  page.on('request', (req) => {
    if (req.url().includes('/task-plans')) requests.push(req.url());
  });
  await page.goto('./#/automations');
  await expect(page.getByText('你没有查看自动化任务的权限。')).toBeVisible();
  await expect(page.getByRole('navigation').getByText('自动化任务')).toHaveCount(0);
  expect(requests).toEqual([]);
});

test('disabled service, retry and conflict', async ({ page }) => {
  const { data, calls } = await setup(page);
  data.status = 404;
  await page.goto('./#/automations');
  await expect(page.getByText('当前环境未启用自动化任务。')).toBeVisible();
  data.status = 200;
  data.conflict = true;
  await page.getByText('刷新', { exact: true }).click();
  await page.getByRole('article', { name: '项目进展 2', exact: true }).getByText('启用').click();
  await page.getByRole('dialog').getByRole('button', { name: '启用' }).click();
  await expect(page.getByRole('status')).toContainText('计划已变更');
  expect(calls).toHaveLength(1);
  data.empty = true;
  await page.getByText('刷新', { exact: true }).click();
  await expect(page.getByText('还没有自动化计划')).toBeVisible();
});

test('create, preview, retain policy, review and archive a personal plan', async ({ page }) => {
  const live = process.env.AUTOMATION_FIXTURE_AGENT;
  const employee = live || randomUUID();
  const permissions = [
    'team.task.read',
    'team.task.submit',
    'runtime.run',
    'conversation.write',
    'conversation.read',
    'approval.process',
    'runtime.read',
  ];
  await page.addInitScript(
    (value) => sessionStorage.setItem('nexusdesk-workspace-token', value),
    randomUUID(),
  );
  page.on('dialog', (d) => d.accept());
  const pid = randomUUID(),
    rid = randomUUID();
  let plan: Record<string, unknown> | undefined;
  let pending = false;
  const errors: number[] = [];
  page.on('response', (r) => {
    if (r.url().includes('/task-plans') && r.status() >= 400) errors.push(r.status());
  });
  await page.route('**/api/v1/**', async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname.slice(7);
    const send = (json: unknown) => route.fulfill({ json });
    if (path === '/me') return send({ actor: 'owner', workspace_id: 'default', permissions });
    if (path === '/agents/catalog')
      return send({ items: [{ id: employee, name: 'Reports', published_version: 1 }], total: 1 });
    if (!path.startsWith('/task-plans')) return send({ items: [], total: 0 });
    if (live) return route.continue();
    if (path === '/task-plans/preview') {
      expect(req.postDataJSON()).toMatchObject({
        kind: 'cron',
        cron: '0 9 * * 1-5',
        timezone: 'Asia/Shanghai',
      });
      return send({ upcoming: ['2030-02-01T01:00:00Z'] });
    }
    if (path === '/task-plans/metrics')
      return send({ enabled: 0, pending: 0, awaiting_approval: Number(pending), triggered_today: 0 });
    if (path === '/task-plans/approvals')
      return send(
        pending
          ? [
              {
                id: rid,
                plan_id: pid,
                name: plan?.name,
                revision: 3,
                scheduled_at: new Date().toISOString(),
                approval_deadline: new Date(Date.now() + 60000).toISOString(),
                instruction: plan?.instruction,
              },
            ]
          : [],
      );
    if (req.method() === 'GET') return send(plan ? [plan] : []);
    const body = req.postDataJSON();
    if (path.endsWith('/runs')) {
      pending = true;
      return send({ approval_state: 'pending' });
    }
    if (path.endsWith('/approval')) {
      expect(body).toEqual({ revision: 3, decision: 'approve' });
      pending = false;
      return send({});
    }
    if (path.endsWith('/state'))
      plan = {
        ...plan,
        state: body.action === 'enable' ? 'enabled' : 'archived',
        revision: body.revision + 1,
      };
    else {
      const data = body.plan || body;
      expect(data.guardrails).toMatchObject({ approval_mode: 'each_run', max_runs: 8, allowed_tools: [] });
      expect(data.agent_id).toBe(employee);
      plan = { ...data, id: pid, state: 'draft', revision: (body.revision || 0) + 1 };
    }
    return send(plan);
  });
  await page.goto('./#/automations');
  const button = (name: string) => page.getByRole('button', { name, exact: true });
  await button('新建计划').click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('计划名称').fill('Weekly');
  await dialog.getByLabel('任务指令').fill('Review records');
  await dialog.getByRole('combobox', { name: '员工', exact: true }).selectOption(employee);
  await dialog.getByRole('combobox', { name: '触发方式' }).selectOption('cron');
  await dialog.getByLabel('时区').fill('Asia/Shanghai');
  await button('预览触发时间').click();
  await expect(dialog.getByRole('status')).toContainText('未来触发时间');
  await dialog.locator('summary').click();
  await dialog.getByLabel('每次需审批').check();
  await dialog.getByLabel('累计投递上限').fill('8');
  await dialog.getByRole('checkbox', { name: '工具名称' }).check();
  await button('保存草稿').click();
  await button('编辑').click();
  await dialog.getByLabel('计划名称').fill('Weekly updated');
  await button('保存草稿').click();
  const row = page.getByRole('article', { name: 'Weekly updated' });
  await expect(row).toContainText('每次需审批');
  for (const action of ['启用', '立即触发']) {
    await row.getByText(action, { exact: true }).click();
    await dialog.getByRole('button', { name: action }).click();
  }
  await page.getByRole('button', { name: /待审批.*1/ }).click();
  await expect(dialog).toContainText('Review records');
  await button('批准').click();
  await expect(dialog.getByRole('status')).toContainText('审批已处理');
  await button('关闭').click();
  await button('归档').click();
  await dialog.getByRole('button', { name: '归档' }).click();
  await expect(row).toContainText('已归档');
  expect(errors).toEqual([]);
});

test('inspect team output and follow task link', async ({ page }) => {
  await setup(page, ['team.task.read', 'runtime.read']);
  const id = randomUUID();
  await page.route('**/task-plans/1/usage', (route) =>
    route.fulfill({ json: { tokens: 42, cost_cny: '1.2' } }),
  );
  await page.route('**/task-plans/1/runs**', (route) => {
    const row = {
      id,
      task_id: randomUUID(),
      scheduled_at: new Date().toISOString(),
      invocation_status: 'completed',
      steps_completed: 1,
      steps_total: 1,
    };
    return route.fulfill({
      json: route.request().url().endsWith(id)
        ? { ...row, steps: [{ status: 'completed' }], output: 'Verified output' }
        : [row],
    });
  });
  await page.goto('./#/automations');
  await page.getByRole('article', { name: '验收后整理反馈' }).getByText('执行记录').click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('42 Token');
  await dialog.getByText('详情').click();
  await expect(dialog).toContainText('Verified output');
  await expect(dialog.getByRole('link')).toHaveAttribute('href', /^#\/work\/team\//);
});

test('mobile team assignments and existing chat respect delivery restrictions', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 820 });
  const { calls } = await setup(page, [
    'team.task.read',
    'team.task.submit',
    'runtime.run',
    'conversation.write',
    'conversation.read',
  ]);
  const eligible = { executor_eligible: true, engine_label: 'Codex CLI' };
  const team = { id: randomUUID(), default_agent_id: randomUUID(), name: 'Editors', ...eligible };
  const employee = randomUUID(),
    cid = randomUUID();
  await page.route('**/ai-teams', (r) => r.fulfill({ json: [team] }));
  await page.route('**/ai-teams/*', (r) =>
    r.fulfill({ json: { ...team, members: [{ agent_id: employee, name: 'Reports', ...eligible }] } }),
  );
  await page.route('**/agents/catalog**', (r) =>
    r.fulfill({ json: { items: [{ id: employee, name: 'Reports', published_version: 1 }], total: 1 } }),
  );
  await page.route('**/conversations?**', (r) =>
    r.fulfill({
      json: { items: [{ id: cid, agent_id: employee, mode: 'bot', title: 'Previous' }], total: 1 },
    }),
  );
  await page.goto('./#/automations');
  const dialog = page.getByRole('dialog');
  const choose = (name: string, value: string) =>
    dialog.getByRole('combobox', { name, exact: true }).selectOption(value);
  for (const name of ['Editors', 'Reports']) {
    await page.getByRole('button', { name: '新建计划' }).click();
    await dialog.getByLabel('计划名称').fill(name);
    await dialog.getByLabel('任务指令').fill('Summary');
    if (name === 'Editors') {
      await choose('执行目标', 'team');
      await choose('团队', team.id);
      await choose('协作方式', 'serial');
      await choose('添加成员', employee);
      await dialog.getByLabel('分工指令').fill('Research');
      await choose('触发方式', 'accepted');
    } else {
      await choose('员工', employee);
      await choose('投递会话', 'existing_session');
      await choose('选择会话', cid);
      await choose('忙时策略', 'parallel');
      await dialog.getByText('保存草稿').click();
      await expect(dialog.getByRole('alert')).toContainText('并行投递');
      await choose('忙时策略', 'queue');
      await choose('触发方式', 'interval');
    }
    expect(await dialog.evaluate((d) => d.scrollWidth <= d.clientWidth)).toBeTruthy();
    await dialog.getByText('保存草稿').click();
    await expect(dialog).toHaveCount(0);
  }
  expect(calls.map((c) => c.body)).toEqual([
    expect.objectContaining({
      team_id: team.id,
      mode: 'serial',
      assignments: [{ agent_id: employee, instruction: 'Research' }],
      schedule: expect.objectContaining({ kind: 'accepted' }),
    }),
    expect.objectContaining({
      agent_id: employee,
      session_policy: 'existing_session',
      conversation_id: cid,
      busy_policy: 'queue',
      schedule: expect.objectContaining({ kind: 'interval', interval_minutes: 60 }),
    }),
  ]);
});
