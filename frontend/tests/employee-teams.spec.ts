import { expect, test } from '@playwright/test';
import type { TeamDetail, TeamDraft, TeamTask } from '../src/features/agents/employeeTeamTypes';

test('creates a team from the employee catalog and shows its dispatched task', async ({ page }) => {
  const teamId = '64226fa1-5d3f-4ab2-86e8-258d234f4f97';
  const agentId = 'edf87484-aafb-4a37-8d76-ed76a10da0a1';
  const name = '客服执行专员';
  let team: TeamDetail | undefined;
  const tasks: TeamTask[] = [];
  await page.route('**/api/v1/**', async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace('/api/v1', '');
    if (path === '/me') return route.fulfill({ json: { role: 'admin', tenant: 'test' } });
    if (path === '/ai-teams/options') return route.fulfill({ json: {
      owners: [],
      agents: [{ id: agentId, name, description: '客户咨询', job_title: '客服', job_description: null,
        employee_no: 'EMP-01', published_version: 1, work_enabled: true }],
    } });
    if (path === '/ai-teams' && request.method() === 'POST') {
      const draft = request.postDataJSON() as TeamDraft;
      expect(draft.default_agent_id).toBe(agentId);
      expect(draft.owner_agent_id).toBe(agentId);
      team = { ...draft, id: teamId, revision: 1, owner_name: name, created_at: '2026-12-08T01:00:00Z',
        members: draft.members.map(member => ({ ...member, name, archived: false, published_version: 1, work_enabled: true })),
      };
      return route.fulfill({ status: 201, json: team });
    }
    if (path === '/ai-teams') return route.fulfill({ json: team ? [{ ...team, member_count: 1 }] : [] });
    if (path === '/ai-teams/' + teamId) return route.fulfill({ json: team });
    if (path === '/ai-teams/' + teamId + '/tasks') {
      if (request.method() === 'POST') {
        tasks.push({ ...request.postDataJSON(), agent_name: name, status: 'completed',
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
