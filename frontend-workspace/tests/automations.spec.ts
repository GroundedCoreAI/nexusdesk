import { test, expect, type Page } from '@playwright/test';
import { randomUUID } from 'node:crypto';

async function setup(page: Page, permissions = ['team.task.read','team.task.submit']) {
  const activated = new Set<string>();
  const calls: {path:string; body:Record<string,unknown>}[] = [];
  const data = {empty:false,status:200, conflict:false, version:4, state:'enabled'};
  await page.addInitScript(value => sessionStorage.setItem('nexusdesk-workspace-token',value),randomUUID());
  await page.route('**/api/v1/**', async route => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname.slice('/api/v1'.length);
    const send = (json:unknown,status=200) => route.fulfill({json,status});
    if (path === '/me') return send({actor:'Owner',workspace_id:'demo',permissions});
    if (!path.startsWith('/task-plans')) return send({items:[]});
    expect(req.headers()['x-workspace-id']).toBe('demo');
    if (data.status !== 200) return send({},data.status);
    if (path === '/task-plans/metrics') return send({enabled:12,pending:3,awaiting_approval:2,triggered_today:15});
    if (req.method() === 'POST') {
      const body = req.postDataJSON();
      calls.push({path,body});
      if (data.conflict) return send({},409);
      if (path.endsWith('/runs')) return send({approval_state:'pending'},202);
      if (path === '/task-plans/0/state') data.state = body.action === 'pause' ? 'paused' : 'enabled';
      if (path === '/task-plans/0/state') data.version++;
      if (body.action === 'enable') activated.add(path.split('/')[2]);
      return send({});
    }
    const params = url.searchParams;
    const offset = Number(params.get('offset'));
    if (data.empty) return send([]);
    const plans = Array.from({length:21},(_,i)=>({
      id:String(i), name:i===0?'每日运营简报': i===1?'验收后整理反馈':'项目进展 '+i,
      instruction:'汇总最新进展',revision:i===0?data.version:4,team_id:i%2?'team':null,
      guardrails:i===0?{approval_mode:'each_run'}:{},
      schedule:i===1?{kind:'accepted'}:{kind:'daily',at:'09:00',timezone:'Asia/Shanghai'},
      state:i===0?data.state:i===1 || activated.has(String(i))?'enabled':'draft',
      next_due_at:i===0 && data.state==='enabled'?'2027-05-12T01:00:00Z':null,
    })).filter(p=>p.name.includes(params.get('q') || '') && (!params.get('state') || p.state===params.get('state')));
    return send(plans.slice(offset,offset+Number(params.get('size'))));
  });
  return {calls,data};
}

test('navigate, inspect, search all pages and confirm revision-bound actions',async ({page})=>{
  const {calls} = await setup(page);
  await page.goto('./#/');
  await page.getByRole('navigation').getByText('自动化任务').click();
  const brief = page.getByRole('article',{name:'每日运营简报'});
  await expect(brief).toContainText('每天 09:00');
  await page.screenshot({path:test.info().outputPath('center.png')});
  await expect(page.locator('.auto-stats')).toContainText('待审批2');
  await expect(page.getByRole('article',{name:'验收后整理反馈'}).getByText('立即触发')).toHaveCount(0);
  await brief.locator('summary').click();
  await expect(brief.getByText('汇总最新进展')).toBeVisible();
  const modal = page.getByRole('dialog');
  await brief.getByText('暂停').click();
  await modal.getByRole('button',{name:'取消'}).click();
  expect(calls).toHaveLength(0);
  await brief.getByText('立即触发').click();
  await modal.getByRole('button',{name:'立即触发'}).click();
  await expect(page.getByRole('status')).toContainText('等待审批');
  expect(calls[0]).toMatchObject({path:'/task-plans/0/runs',body:{revision:4,request_id:expect.stringMatching(/^[0-9a-f-]{36}$/)}});
  await brief.getByText('暂停',{exact:true}).click();
  await modal.getByRole('button',{name:'暂停'}).click();
  await expect(brief).toContainText('已暂停');
  expect(calls[1].body).toEqual({revision:4,action:'pause'});
  await page.getByRole('article',{name:'项目进展 2',exact:true}).getByRole('button',{name:'启用'}).click();
  await modal.getByRole('button',{name:'启用'}).click();
  await expect(page.getByRole('status')).toContainText('计划已启用');
  expect(calls[2]).toEqual({path:'/task-plans/2/state',body:{revision:4,action:'enable'}});
  await page.getByText('下一页').click();
  await expect(page.getByRole('article')).toHaveCount(1);
  await page.getByRole('searchbox').fill('简报');
  await expect(brief).toBeVisible();
  await page.getByRole('combobox').selectOption('enabled');
  await expect(page.getByText('没有符合条件的计划')).toBeVisible();
});

test('mobile reader has no write controls',async ({page})=>{
  await page.setViewportSize({width:375,height:800});
  await setup(page,['team.task.read']);
  await page.goto('./#/automations');
  await expect(page.getByRole('article')).toHaveCount(20);
  await page.screenshot({path:test.info().outputPath('mobile.png')});
  await expect(page.getByRole('article').getByRole('button')).toHaveCount(0);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
});

test('no read permission hides navigation and avoids plan requests',async ({page})=>{
  await setup(page,[]);
  const requests:string[]=[];
  page.on('request',req=>{if(req.url().includes('/task-plans'))requests.push(req.url());});
  await page.goto('./#/automations');
  await expect(page.getByText('你没有查看自动化任务的权限。')).toBeVisible();
  await expect(page.getByRole('navigation').getByText('自动化任务')).toHaveCount(0);
  expect(requests).toEqual([]);
});

test('disabled service, retry and conflict',async ({page})=>{
  const {data,calls}=await setup(page);
  data.status=404;
  await page.goto('./#/automations');
  await expect(page.getByText('当前环境未启用自动化任务。')).toBeVisible();
  data.status=200;
  data.conflict=true;
  await page.getByText('刷新',{exact:true}).click();
  await page.getByRole('article',{name:'项目进展 2',exact:true}).getByText('启用').click();
  await page.getByRole('dialog').getByRole('button',{name:'启用'}).click();
  await expect(page.getByRole('status')).toContainText('计划已变更');
  expect(calls).toHaveLength(1);
  data.empty = true;
  await page.getByText('刷新',{exact:true}).click();
  await expect(page.getByText('还没有自动化计划')).toBeVisible();
});
