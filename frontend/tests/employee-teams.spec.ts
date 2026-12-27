import { expect, test } from '@playwright/test';
import type { TeamDetail, TeamDraft, TeamTask } from '../src/features/agents/employeeTeamTypes';

test('creates a team from the employee catalog and shows its dispatched task', async ({ page }) => {
  const teamId = '64226fa1-5d3f-4ab2-86e8-258d234f4f97';
  const agentId = 'edf87484-aafb-4a37-8d76-ed76a10da0a1';
  const name = '客服执行专员';
  const eligibility = { executor_eligible: true, executor_block_reason: null, engine_label: 'Codex CLI' };
  let team: TeamDetail | undefined;
  const tasks: TeamTask[] = [];
  await page.route('**/api/v1/**', async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace('/api/v1', '');
    if (path === '/system/settings/preferences') return route.fulfill({ json: {
      version: 1, values: { name: 'NexusDesk', language: 'zh-CN', timezone: 'Asia/Shanghai', compactDates: false },
    } });
    if (path === '/me') return route.fulfill({ json: { role: 'admin', can_operate: true, permissions: ['role.manage', 'team.task.submit', 'team.task.control'], tenant: 'test' } });
    if (path === '/ai-teams/options') return route.fulfill({ json: {
      owners: [],
      agents: [{ id: agentId, name, description: '客户咨询', job_title: '客服', job_description: null,
        ...eligibility, employee_no: 'EMP-01', published_version: 1, work_enabled: true }],
    } });
    if (path === '/ai-teams' && request.method() === 'POST') {
      const draft = request.postDataJSON() as TeamDraft;
      expect(draft.default_agent_id).toBe(agentId);
      expect(draft.owner_agent_id).toBe(agentId);
      team = { ...draft, ...eligibility, executor_name: name, id: teamId, revision: 1, owner_name: name, created_at: '2026-12-08T01:00:00Z',
        members: draft.members.map(member => ({ ...member, ...eligibility, name, archived: false, published_version: 1, work_enabled: true })),
      };
      return route.fulfill({ status: 201, json: team });
    }
    if (path === '/ai-teams') return route.fulfill({ json: team ? [{ ...team, member_count: 1 }] : [] });
    if (path === '/ai-teams/' + teamId) return route.fulfill({ json: team });
    if (path === '/ai-teams/' + teamId + '/tasks') {
      if (request.method() === 'POST') {
        tasks.push({ ...request.postDataJSON(), steps: [], conversation_id: null, agent_name: name, status: 'completed',
          created_at: '2026-12-08T01:00:00Z', output: '处理成功' });
        return route.fulfill({ status: 202, json: tasks[0] });
      }
      return route.fulfill({ json: tasks });
    }
    return route.fulfill({ json: {} });
  });

  await page.goto('/#/employee-teams');
  await page.getByRole('button', { name: '创建团队' }).click();
  await page.getByLabel('团队名称').fill('客服团队');
  await page.getByLabel('团队描述').fill('处理客户问题');
  await page.getByRole('button', { name: /下一步.*业务绑定/ }).click();
  await page.getByRole('checkbox', { name: /AI 客服/ }).check();
  await page.getByRole('button', { name: /下一步.*选择团队成员/ }).click();
  await page.getByRole('checkbox', { name: new RegExp(name) }).check();
  await page.getByRole('button', { name: /下一步.*团队负责人/ }).click();
  await page.getByRole('button', { name: /完成创建/ }).click();
  await expect(page).toHaveURL(new RegExp(teamId + '$'));
  await page.reload();
  await expect(page.getByRole('heading', { name: '客服团队' })).toBeVisible();
  await page.getByRole('tab', { name: '执行任务' }).click();
  await page.getByLabel('任务内容').fill('处理一条客户咨询');
  await page.getByRole('button', { name: '派发任务' }).click();
  await expect(page.getByRole('row', { name: /处理一条客户咨询.*客服执行专员.*已完成/ })).toBeVisible();
});

test('keeps legacy teams readable and blocks non-CLI submission', async ({ page }) => {
  const id = '64226fa1-5d3f-4ab2-86e8-258d234f4f97';
  const employee = {
    agent_id: 'edf87484-aafb-4a37-8d76-ed76a10da0a1', name: '旧客服',
    engine_label: 'ReAct', executor_eligible: false, executor_block_reason: 'ai_team_codex_cli_required',
    published_version: 1, work_enabled: true, archived: false,
  };
  const team = {
    ...employee, id, name: '历史团队', member_count: 1, members: [employee], description: '客服',
    created_at: '2026-12-08T01:00:00Z', settings: { app_ids: [], duties: [], channels: [] },
    default_agent_id: employee.agent_id, executor_name: employee.name,
  };
  await page.route('**/api/v1/**', async route => {
    const path = new URL(route.request().url()).pathname.replace('/api/v1', '');
    if (path === '/system/settings/preferences') return route.fulfill({ json: {
      version: 1, values: { name: 'NexusDesk', language: 'zh-CN', timezone: 'Asia/Shanghai', compactDates: false },
    } });
    if (path === '/me') return route.fulfill({ json: { role: 'operator', can_operate: true, permissions: ['team.task.submit', 'team.task.control'], tenant: 'test' } });
    if (path === '/ai-teams') return route.fulfill({ json: [team] });
    if (path === '/ai-teams/' + id) return route.fulfill({ json: team });
    if (path.endsWith('/tasks')) {
      expect(route.request().method()).toBe('GET');
      return route.fulfill({ json: [{ id: 'old', content: '历史咨询', mode: 'single',
        status: 'completed', agent_name: employee.name, created_at: team.created_at, steps: [] }] });
    }
    return route.fulfill({ json: {} });
  });
  await page.goto('/#/employee-teams');
  await page.getByRole('button', { name: /可运行/ }).click();
  await page.getByRole('button', { name: '清空筛选' }).click();
  await page.getByRole('button', { name: team.name }).click();
  await page.getByRole('tab', { name: '执行任务' }).click();
  await page.getByLabel('任务内容').fill('新请求');
  await expect(page.getByRole('button', { name: '派发任务' })).toBeDisabled();
  await expect(page.getByText('历史咨询')).toBeVisible();
});

test('retains assignments on a stale revision and displays ordered collaboration results', async ({ page }) => {
  const id = '64226fa1-5d3f-4ab2-86e8-258d234f4f97';
  const members = ['客服主管', '质检员'].map((name, i) => ({
    agent_id: 'edf87484-aafb-4a37-8d76-ed76a10da0a' + i, name, role: name,
    engine_label: 'Codex CLI', executor_eligible: true, published_version: 1, work_enabled: true,
  }));
  const team = { id, name: '协作团队', members, description: '处理反馈', revision: 1,
    created_at: '2026-12-08T01:00:00Z', settings: { app_ids: [], duties: [], channels: [] },
    default_agent_id: members[0].agent_id, executor_name: members[0].name,
    engine_label: 'Codex CLI', executor_eligible: true };
  const tasks: TeamTask[] = [];
  await page.route('**/api/v1/**', async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace('/api/v1', '');
    if (path === '/system/settings/preferences') return route.fulfill({ json: {
      version: 1, values: { name: 'NexusDesk', language: 'zh-CN', timezone: 'Asia/Shanghai', compactDates: false },
    } });
    if (path === '/me') return route.fulfill({ json: { role: 'operator', can_operate: true, permissions: ['team.task.submit', 'team.task.control'], tenant: 'test' } });
    if (path === '/ai-teams/' + id) return route.fulfill({ json: team });
    if (path === '/ai-teams/' + id + '/tasks') {
      if (request.method() === 'GET') return route.fulfill({ json: tasks });
      const payload = request.postDataJSON();
      expect(payload.team_revision).toBe(team.revision);
      expect(payload.mode).toBe('serial');
      expect(payload.assignments).toEqual(members.map((m, index) => ({agent_id: m.agent_id, instruction: '处理' + index})));
      if (team.revision === 1) {
        team.revision++;
        return route.fulfill({ status: 409, json: { detail: 'ai_team_revision_conflict' } });
      }
      tasks.push({ ...payload, created_at: team.created_at, agent_name: members[0].name, status: 'completed',
        steps: [...members, members[0]].map((m, i) => ({ ...m, agent_name: m.name, version: 1, status: 'completed',
          instruction: payload.assignments[i]?.instruction || '', output: '结果' + i, conversation_id: m.agent_id })) });
      return route.fulfill({ status: 202, json: tasks[0] });
    }
    return route.fulfill({ json: {} });
  });
  await page.goto('/#/employee-teams/' + id + '/tasks');
  await page.getByText('串行协作', { exact: true }).click();
  await page.locator('.et-assign .ant-select').click();
  for (const m of members) await page.locator('.ant-select-item-option').filter({ hasText: m.name }).click();
  await page.keyboard.press('Escape');
  for (const i of [0, 1]) await page.locator('.et-assign textarea').nth(i).fill('处理' + i);
  await page.getByLabel('任务内容').fill('检查回复');
  const send = page.getByRole('button', { name: '派发任务' });
  await send.click();
  await expect(page.getByRole('tabpanel').getByText(/已刷新团队信息/)).toBeVisible();
  await expect(page.getByLabel('任务内容')).toHaveValue('检查回复');
  await send.click();
  await page.locator('.ant-table-row-expand-icon').click();
  await expect(page.getByText('结果2')).toBeVisible();
  await expect(page.getByText('查看会话')).toHaveCount(3);
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByText('汇总结果')).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test('task center filters, opens execution evidence and cancels an active task', async ({ page }) => {
  const team = '64226fa1-5d3f-4ab2-86e8-258d234f4f97';
  const id = 'edf87484-aafb-4a37-8d76-ed76a10da0a1';
  const task = { id, team_id: team, team_name: '协作团队', mine: true, operation: 'submit',
    mode: 'single', agent_name: '质检员', created_at: '2026-12-08T01:00:00Z', status: 'running',
    content: '核对订单', events: [{ type: 'run.started', created_at: '2026-12-08T01:01:00Z', seq: 1 }], steps: [] };
  await page.route('**/api/v1/**', async route => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname.replace('/api/v1', '');
    if (path === '/system/settings/preferences') return route.fulfill({ json: {
      version: 1, values: { name: 'NexusDesk', language: 'zh-CN', timezone: 'Asia/Shanghai', compactDates: false },
    } });
    if (path === '/me') return route.fulfill({ json: { role: 'operator', can_operate: true, permissions: ['team.task.submit', 'team.task.control'], tenant: 'test' } });
    if (path === '/ai-teams') return route.fulfill({ json: [{ id: team, name: task.team_name }] });
    if (path === '/team-tasks') {
      expect(url.searchParams.get('team')).toBe(team);
      return route.fulfill({ json: { total: 1, items: [task] } });
    }
    if (path.endsWith('/control')) {
      expect(req.postDataJSON().action).toBe('cancel');
      task.status = 'cancelled';
      return route.fulfill({ json: task });
    }
    if (path.endsWith('/tasks/' + id)) return route.fulfill({ json: task });
    return route.fulfill({ json: {} });
  });
  await page.goto('/#/team-tasks?team=' + team);
  await expect(page.getByRole('heading', { name: /团队任务/ })).toBeVisible();
  const search = page.getByPlaceholder('搜索执行员工');
  await search.fill(task.agent_name);
  const filtered = page.waitForRequest(req => new URL(req.url()).searchParams.get('employee') === task.agent_name);
  await search.press('Enter');
  await filtered;
  await page.getByRole('button', { name: '任务详情' }).click();
  await expect(page.getByText(/run.started/)).toBeVisible();
  await page.getByRole('button', { name: '取消任务' }).click();
  await page.locator('.ant-popconfirm .ant-btn-primary').click();
  await expect(page.getByRole('button', { name: '重新执行' })).toBeVisible();
  Object.assign(task, {status:'completed', output:'可下载的交付结果'});
  await page.reload();
  await page.getByRole('button', { name: '任务详情' }).click();
  await expect(page.getByText('可下载的交付结果')).toBeVisible();
  const downloading = page.waitForEvent('download');
  await page.getByRole('button', { name: '下载结果' }).click();
  expect((await downloading).suggestedFilename()).toBe('team-' + id + '.txt');
});

test('paginates filtered employee teams and resets the page on search', async ({ page }) => {
  const teams = Array.from({ length: 25 }, (_, index) => ({
    id: String(index), name: `Team ${index + 1}`, member_count: 1,
    settings: { app_ids: [0], realtime: false }, executor_eligible: true,
  }));
  await page.route('**/api/v1/**', route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith('/system/settings/preferences')) return route.fulfill({ json: { version: 1, values: { language: 'zh-CN', timezone: 'Asia/Shanghai', name: 'NexusDesk' } } });
    if (path.endsWith('/me')) return route.fulfill({ json: { role: 'admin', tenant: 'test' } });
    return route.fulfill({ json: path.endsWith('/ai-teams') ? teams : {} });
  });
  await page.goto('/#/employee-teams');
  const items = page.locator('.et-team');
  const pager = page.locator('.et-pagination .ant-pagination');
  await expect(items).toHaveCount(12);
  await pager.getByText('3', { exact: true }).click();
  await expect(items).toHaveCount(1);
  await expect(items.first()).toContainText('Team 25');
  const search = page.locator('.et-toolbar input.ant-input');
  await search.fill('Team 2');
  await expect(items).toHaveCount(7);
  await expect(pager).toHaveCount(0);
  await search.clear();
  await expect(items.first()).toContainText('Team 1');
  await pager.locator('.ant-select').click();
  await page.locator('.ant-select-item-option').filter({ hasText: '24' }).click();
  await expect(items).toHaveCount(24);
});
