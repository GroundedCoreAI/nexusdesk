import { test, expect, type Page } from '@playwright/test';
import {mockFiles} from './files';
import { randomUUID } from 'node:crypto';

const id = randomUUID();
const a = randomUUID();
const b = randomUUID();
const allowed = {engine_label:'Codex CLI',executor_eligible:true};
const blocked = {engine_label:'ReAct',executor_eligible:false,executor_block_reason:'ai_team_codex_cli_required'};
const team = {id, name:'业务组',owner_name:'负责人甲',executor_name:'甲',default_agent_id:a,revision:5,
  settings:{app_ids:[1],duties:['统计']},member_count:3,...allowed,
  members:[{agent_id:a,name:'甲',...allowed},{agent_id:b,name:'乙',...allowed},{agent_id:randomUUID(),name:'丙',...blocked}]};
const tid = randomUUID();

async function setup(page: Page, role = 'operator', disabled = false, actions?: string[]) {
  const calls: Record<string,unknown>[] = [];
  const current = disabled ? {...team,...blocked} : team;
  const state = {status:'running',fail:false,output:'',requests:0,mode:'single',delivery:'pending',
    attachment_ids:[] as string[], reviews:[] as Record<string,unknown>[],materials:[] as {name:string;text:string}[]};
  page.on('dialog', dialog => dialog.accept());
  const handleFile=mockFiles();
  await page.route('**/api/v1/**', async route => {
    if (route.request().url().endsWith('/auth/web/session')) return route.fulfill({json:{proof:'web_local_test'}});
    if(new URL(route.request().url()).pathname.startsWith('/api/v1/attachments')) return handleFile(route);
    const req = route.request();
    const path = new URL(req.url()).pathname.slice('/api/v1'.length);
    const send = (json: unknown) => route.fulfill({json});
    if (path === '/me') return send({role,permissions:actions ?? (role === 'viewer' ? [] : ['runtime.run','team.task.submit','team.task.control','team.task.review']),actor:'tester',workspace_id:'test-workspace',tenant:'demo'});
    expect(req.headers()['x-workspace-id']).toBe('test-workspace');
    if (path === '/workspace-links' || path.endsWith('/workspace-steps')) return send({items:[]});
    if (path === '/ai-teams') return send([current]);
    if (path === '/ai-teams/' + id) return send(current);
    if (path === '/agents/catalog') return send({items:[{id:a,name:'甲'}],total:1,page_size:12});
    if (path === '/conversations' && req.method()==='GET') return send({
      items:[{id:tid,agent_id:a,agent_name:'甲',preview:'上次对话',updated_at:new Date().toISOString()}],total:1,
    });
    const task = {delivery:state.delivery,attachment_ids:state.attachment_ids,reviews:state.reviews,materials:state.materials,id:tid,team_id:id,team_name:team.name,agent_name:'甲',executor_id:a,mode:state.mode,mine:true,
      status:state.status,steps:state.mode === 'single' ? [] : [
        {agent_id:b,agent_name:'乙',instruction:'检查',status:'completed',output:'检查通过'},
        {agent_id:a,agent_name:'甲',instruction:'分析',status:state.status},
        {agent_id:a,agent_name:'甲',instruction:'',status:state.status},
      ],content:'数据整理',output:state.output,created_at:new Date().toISOString()};
    if (path === '/team-tasks') return send({total:1,items:[task]});
    if (req.method() === 'POST') {
      const body = req.postDataJSON();
      calls.push(body);
      if (path === '/conversations') return send({id:tid});
      if (path.endsWith('/messages')) return send({});
      expect(path).toBe('/ai-teams/' + id + '/tasks' + (body.action ? '/' + tid + '/control' : ''));
      if (state.fail) return route.abort();
      if (body.mode) state.mode = body.mode;
      if(body.attachment_ids) state.attachment_ids=body.attachment_ids;
      if (body.materials) state.materials = body.materials;
      if (['approve','return','accept'].includes(body.action)) {
        state.delivery=body.action==='approve'?'approved':body.action==='return'?'returned':'accepted';
        state.reviews.push({...body,actor:'tester',at:new Date().toISOString()});
        return send({...task,id:tid,delivery:state.delivery});
      }
      if (body.action === 'cancel') state.status = 'cancelled';
      return send({...task,id:body.action === 'cancel' ? tid : body.id});
    }
    if (path.endsWith('/history')) return send({items:[{id:a,role:'assistant',content:'处理完毕'}]});
    if (path.startsWith('/ai-teams/' + id + '/tasks/')) {
      state.requests++;
      return send({...task,id:path.split('/').pop()});
    }
    return route.abort();
  });
  return {calls,state};
}

test('home to individual employee chat', async ({page}) => {
  const {calls} = await setup(page);
  await page.goto('./');
  await page.locator('textarea').fill('整理');
  await page.locator('.executor-pill').click();
  await page.getByRole('menuitem',{name:/选择执行者/}).click();
  await page.getByText('开始工作').click();
  await expect(page.locator('textarea')).toHaveValue('整理');
  await page.getByRole('button',{name:'发送消息'}).click();
  await expect(page.getByText('处理完毕')).toBeVisible();
  expect(calls[0]).toMatchObject({agent_id:a,channel:'workspace',source:'business'});
  expect(calls[1]).toEqual({content:'整理'});
});

for (const mode of ['single','serial','parallel']) test('dispatch ' + mode, async ({page}) => {
  const {calls,state} = await setup(page);
  await page.goto('./');
  await page.locator('textarea').fill('数据整理');
  await page.locator('.executor-pill').click();
  await page.getByRole('menuitem',{name:/选择执行者/}).click();
  await page.getByRole('button',{name:'AI 团队',exact:true}).click();
  await page.getByPlaceholder('搜索团队、负责人或职责').fill('统计');
  await page.locator('select').selectOption('1');
  await page.getByText('查看团队',{exact:false}).click();
  await page.locator('select').selectOption(mode);
  if (mode !== 'single') {
    const boxes = page.getByRole('checkbox');
    await expect(boxes.nth(2)).toBeDisabled();
    await boxes.nth(1).check();
    await boxes.first().check();
    await page.getByPlaceholder('分工说明').first().fill('检查');
    await page.getByPlaceholder('分工说明').last().fill('分析');
  }
  const submit = page.getByText('确认委派');
  if (mode === 'serial') {
    state.fail = true;
    await submit.click();
    await expect(page.getByRole('alert')).toBeVisible();
    state.fail = false;
  }
  await submit.click();
  await expect(page.getByRole('heading',{name:'任务详情'})).toBeVisible();
  expect(calls[0]).toMatchObject({content:'数据整理',team_revision:5,mode,
    assignments:mode === 'single' ? [] : [{agent_id:b,instruction:'检查'},{agent_id:a,instruction:'分析'}]});
  expect(calls.at(-1)?.id).toBe(calls[0].id);
  await page.reload();
  await expect(page.getByText('取消任务')).toBeVisible();
  if (mode !== 'single') {
    await page.locator('summary').first().click();
    await expect(page.getByText('检查通过')).toBeVisible();
  }
  state.status = 'completed';
  state.output = '汇总完成';
  await expect(page.getByText('汇总完成')).toBeVisible({timeout:8000});
});

for (const [role,disabled] of [['viewer',false],['operator',true]] as const)
  test('block ' + role, async ({page}) => {
    const {calls} = await setup(page,role,disabled);
    await page.goto('./#/teams/' + id);
    await expect(page.getByText('确认委派')).toBeDisabled();
    if (disabled) await expect(page.getByText('参与员工必须使用 Codex CLI').first()).toBeVisible();
    else await expect(page.locator('textarea')).toBeDisabled();
    expect(calls).toHaveLength(0);
  });

for (const [status,label,action] of [['running','取消任务','cancel'],['failed','重试失败步骤','retry'],['completed','重新执行','rerun']])
  test(action, async ({page}) => {
    const {calls,state} = await setup(page);
    state.status = status;
    await page.goto('./#/work/' + id + '/' + tid);
    await page.getByText(label).click();
    await expect.poll(() => calls.length).toBe(1);
    expect(calls[0].action).toBe(action);
    if (action !== 'cancel') await expect(page).toHaveURL(new RegExp(String(calls[0].id) + '$'));
    else await expect(page.locator('main').getByText('已取消')).toBeVisible();
  });

test('viewer cannot control a running task or bypass chat permissions', async ({page}) => {
  const {calls} = await setup(page,'viewer');
  await page.goto('./#/work/' + id + '/' + tid);
  await expect(page.locator('main').getByText('执行中')).toBeVisible();
  await expect(page.getByText('取消任务')).toHaveCount(0);
  await page.goto('./#/employee-chat/' + a);
  await expect(page.getByText('记录不存在或不可访问。')).toBeVisible();
  expect(calls).toHaveLength(0);
});

test('directory retries a failed load and respects worker health', async ({page}) => {
  const {calls} = await setup(page);
  let offline = true;
  await page.route('**/api/v1/ai-teams', route => offline
    ? route.fulfill({status:503,json:{detail:'offline'}})
    : route.fulfill({json:[team]}));
  await page.route('**/api/v1/ai-teams/' + id, route => route.fulfill({
    json:{...team,executor_eligible:false,executor_block_reason:'no_verified_worker'},
  }));
  await page.goto('./#/directory/teams');
  await expect(page.getByRole('alert')).toBeVisible();
  offline = false;
  await page.getByText('重新加载').click();
  await page.locator('select').selectOption('0');
  await expect(page.getByText('没有符合条件的团队')).toBeVisible();
  await page.locator('select').selectOption('1');
  await page.getByText('查看团队',{exact:false}).click();
  await page.locator('textarea').fill('数据整理');
  await expect(page.getByText('没有已验证的在线 Codex Worker')).toBeVisible();
  await expect(page.getByText('确认委派')).toBeDisabled();
  expect(calls).toHaveLength(0);
});

test('completed task list links to downloadable server output', async ({page}) => {
  const {state} = await setup(page);
  state.output = '统计结果';
  state.status = 'completed';
  await page.goto('./#/results');
  const row = page.locator('.library-space .lib-row').first();
  await expect(row).toContainText('业务组');
  await row.getByRole('button', { name: '预览', exact: true }).click();
  await expect(row.locator('.lib-preview')).toContainText('统计结果');
  const download = page.waitForEvent('download');
  await row.getByRole('button', { name: '下载', exact: true }).click();
  expect((await download).suggestedFilename()).toBe(tid + '.txt');
  await row.getByRole('link', { name: '查看任务' }).click();
  await expect(page.getByText('统计结果')).toBeVisible();
  const again = page.waitForEvent('download');
  await page.getByText('下载文本').click();
  expect((await again).suggestedFilename()).toBe(tid + '.txt');
});

test('demo case prefills draft and assignments without dispatching', async ({page}) => {
  const {calls} = await setup(page);
  await page.route('**/api/v1/ai-teams/' + id, route => route.fulfill({json:{
    ...team, ...blocked, demo_cases:[{case_id:'C03',mode:'parallel',timeout_minutes:15,
      content:'示例周报',assignments:[{agent_id:b,instruction:'复核数据'}]}],
  }}));
  await page.goto('./#/teams/' + id);
  await page.getByText('C03 · 并行协作').click();
  await expect(page.locator('textarea')).toHaveValue('示例周报');
  await expect(page.getByPlaceholder('分工说明')).toHaveValue('复核数据');
  await expect(page.getByText('确认委派')).toBeDisabled();
  expect(calls).toHaveLength(0);
});

test('resume saved employee conversation without creating another', async ({page}) => {
  const {calls}=await setup(page);
  await page.goto('./#/history');
  await expect(page.locator('.ws-box').getByText('上次对话')).toBeVisible();
  await page.getByText('继续对话').click();
  await expect(page.getByText('处理完毕')).toBeVisible();
  await page.reload();
  await expect(page.getByText('处理完毕')).toBeVisible();
  await page.locator('textarea').fill('继续');
  await page.getByRole('button',{name:'发送消息'}).click();
  await expect.poll(()=>calls.length).toBe(1);
  expect(calls[0]).toEqual({content:'继续'});
});

test('combine API filters and mark activity read', async ({page}) => {
  await setup(page);
  await page.goto('./#/inbox');
  await page.getByRole('button',{name:'异常',exact:true}).click();
  const request=page.waitForRequest(req=>{
    const q=new URL(req.url()).searchParams;
    return q.get('status')==='exception' && q.get('q')==='统计' && q.get('employee')==='乙';
  });
  await page.getByPlaceholder('搜索需求、团队、执行员工或附件名').fill('统计');
  await page.getByPlaceholder('参与员工').fill('乙');
  await request;
  await page.getByText('工作动态',{exact:true}).click();
  await page.getByText('全部标为已读').click();
  await expect(page.locator('.ws-dot')).toHaveCount(0);
});

test('attach UTF-8 file, preview and download after refresh',async ({page})=>{
  const {calls}=await setup(page);
  await page.goto('./#/teams/'+id);
  const file=page.locator('input[type=file]');
  await file.setInputFiles({name:'bad.exe',mimeType:'text/plain',buffer:Buffer.from('sample')});
  await expect(page.getByRole('alert')).toBeVisible();
  await file.setInputFiles({name:'报告.md',mimeType:'text/markdown',buffer:Buffer.from('样例材料')});
  await expect(page.locator('.ws-files .ws-row summary')).toContainText('报告.md');
  await page.locator('textarea').fill('总结');
  await page.getByText('确认委派').click();
  await expect(page.getByText('任务附件')).toBeVisible();
  expect(calls[0].materials).toEqual([]);
  expect(calls[0].attachment_ids).toHaveLength(1);
  await page.reload();
  await page.locator('summary').click();
  await expect(page.getByText('样例材料')).toBeVisible();
  const download=page.waitForEvent('download');
  await page.getByText('下载原件').click();
  expect((await download).suggestedFilename()).toBe('报告.md');
});

test('approve then accept completed task and preserve decisions',async ({page})=>{
  const {state,calls}=await setup(page);
  state.status='completed';state.output='成果内容';
  await page.goto('./#/work/'+id+'/'+tid);
  await page.getByRole('button',{name:'审核通过'}).click();
  await page.getByRole('button',{name:'确认验收'}).click();
  await expect(page.locator('main').getByText('已验收')).toBeVisible();
  await page.reload();
  await expect(page.locator('main').getByText('已验收')).toBeVisible();
  expect(calls.map(x=>x.action)).toEqual(['approve','accept']);
  await expect(page.getByRole('button',{name:'退回修改'})).toHaveCount(0);
});

test('return requires a reason and resubmission is explicit',async ({page})=>{
  const {state,calls}=await setup(page);
  state.status='completed';state.output='成果内容';
  await page.goto('./#/work/'+id+'/'+tid);
  const back=page.getByRole('button',{name:'退回修改'});
  await expect(back).toBeDisabled();
  await page.locator('.ws-note').fill('补充依据');
  await back.click();
  await expect(page.locator('.ws-note')).toHaveValue(/补充依据/);
  await page.getByText('按修改意见重新执行').click();
  await expect.poll(()=>calls.length).toBe(2);
  expect(calls[1].content).toContain('补充依据');
  await expect(page).toHaveURL(new RegExp(String(calls[1].id)+'$'));
});

for (const permission of ['submit','control','review']) {
  test('custom role limited to team task ' + permission, async ({page}) => {
    const {state,calls} = await setup(page,'custom',false,[
      'team.read','team.task.read','team.task.' + permission,
    ]);
    state.status='completed';
    state.output='成果';
    await page.goto('./#/teams/'+id);
    const draft=page.locator('fieldset textarea').first();
    await expect(draft).toBeEnabled({enabled:permission==='submit'});
    await page.goto('./#/work/'+id+'/'+tid);
    await expect(page.getByText('成果',{exact:true})).toBeVisible();
    await expect(page.getByRole('button',{name:'审核通过'})).toHaveCount(permission==='review' ? 1 : 0);
    await expect(page.getByRole('button',{name:'重新执行',exact:true})).toHaveCount(permission==='control' ? 1 : 0);
    expect(calls).toHaveLength(0);
  });
}
test('chat shortcuts, profile, keyboard and recent threads', async ({page})=>{
  const {calls}=await setup(page);
  await page.goto('./#/directory');
  await page.getByText('开始工作').click();
  await page.route('**/conversations/*/history*',route=>route.fulfill({json:{items:[
    {id:'question',role:'user',content:'整理'},
    {id:'reply',role:'assistant',content:'处理完毕'},
  ]}}));
  await page.locator('header h1 button').click();
  await expect(page.locator('dialog[open]')).toBeVisible();
  await page.keyboard.press('Escape');
  await page.locator('.welcome-agent button').first().click();
  const field=page.locator('textarea');
  await expect(field).toBeFocused();
  await field.fill('整理');
  await field.press('Shift+Enter');
  await expect(field).toHaveValue('整理\n');
  expect(calls).toHaveLength(0);
  await field.fill('整理');
  await field.press('Enter');
  await expect(page.locator('.rich')).toContainText('处理完毕');
  await expect(page.locator('.mine')).toHaveCSS('justify-content','flex-end');
  await expect(page.getByRole('button',{name:'重新生成'})).toBeVisible();
  await page.locator('.feedback').click();
  await expect(field).toHaveValue(/修改/);
  await field.fill('');
  await page.locator('.fold').click();
  await expect(page.locator('.sidebar')).toBeHidden();
  await page.locator('.fold').click();
  await page.locator('.chat-list button').first().click();
  await expect(page.locator('.rich')).toContainText('处理完毕');
  expect(calls).toHaveLength(2);
});

test('workspace links save requests and replies, inspect steps and reopen source', async ({page})=>{
  await setup(page);
  const saved=new Set<string>();
  const messages=[
    {id:a,role:'user',content:'整理订单'},
    {id:b,role:'assistant',content:'合计 12 份'},
  ];
  await page.route('**/conversations/*/history*',r=>r.fulfill({json:{items:messages}}));
  await page.route('**/workspace-steps',r=>r.fulfill({json:{items:[{
    type:'tool.completed',name:'lookup',duration_ms:45,result_chars:42,ok:false,args:'private',
  }]}}));
  await page.route('**/workspace-links/**',r=>{
    expect(r.request().method()).toBe('PUT');
    saved.add(r.request().url().split('/').pop()!);
    return r.fulfill({json:{saved:true}});
  });
  await page.route('**/workspace-links?*',r=>{
    const role=new URL(r.request().url()).searchParams.get('role');
    return r.fulfill({json:{items:messages.filter(m=>saved.has(m.id)&&m.role===role)
      .map(m=>({...m,agent_id:a,agent_name:'甲',conversation_id:tid,saved_at:new Date().toISOString()}))}});
  });
  await page.goto('./#/history');
  await page.getByText('继续对话').click();
  await page.getByText('加入我的工作').click();
  await page.getByText('保存到工作成果').click();
  await expect(page.locator('.save-link:disabled')).toHaveCount(2);
  await page.getByText('工作详情').click();
  await expect(page.getByRole('dialog',{name:'工作详情'})).toContainText('45 ms');
  await expect(page.getByRole('dialog',{name:'工作详情'})).toContainText('调用失败');
  await expect(page.getByRole('dialog',{name:'工作详情'})).not.toContainText('private');
  await page.keyboard.press('Escape');
  await page.locator('nav').getByText('我的工作').click();
  await expect(page.locator('.work-links')).toContainText('整理订单');
  await page.locator('nav').getByText('资料空间').click();
  await page.reload();
  const linkRow = page.locator('.library-space .lib-row', { hasText: '合计 12 份' });
  await expect(linkRow).toBeVisible();
  await linkRow.getByRole('button', { name: '打开会话' }).click();
  await expect(page.locator('.rich')).toHaveText('合计 12 份');
});

test('one recent chat list keeps latest IDs and first questions', async ({page})=>{
  await setup(page);
  const items = Array.from({length: 11}, (_, i) => ({
    id: randomUUID(), agent_id: a, agent_name: '甲', preview: '助手回复',
    title: '问题 ' + i, updated_at: new Date(2026, 0, i + 1).toISOString(),
  }));
  items[10] = {...items[10], updated_at: new Date(Date.now() - 2 * 3600000).toISOString()};
  await page.route('**/conversations?workspace_history=true&page_size=10&page=1', route =>
    route.fulfill({json: {items: [
      {...items[10], updated_at: new Date(2025, 0, 1).toISOString(), title:'旧标题'},
      ...items,
    ], total: items.length}}));
  await page.goto('./');
  const sidebar = page.locator('.sidebar');
  await expect(sidebar.getByRole('heading', {name:'最近会话'})).toHaveCount(1);
  await expect(sidebar.getByText('历史会话')).toHaveCount(0);
  await expect(sidebar.locator('.chat-list .chat-title')).toHaveText(
    items.slice(1).reverse().map(chat=>chat.title));
  await expect(sidebar.locator('.chat-list .chat-time')).toHaveText(['2小时前',
    ...items.slice(1, 10).reverse().map(chat => {
      const d = new Date(chat.updated_at);
      const md = `${d.getMonth() + 1}月${d.getDate()}日`;
      return d.getFullYear() === new Date().getFullYear() ? md : `${d.getFullYear()}年${md}`;
    })]);
  await expect(sidebar.getByRole('heading', {name:'最近团队任务'})).toBeVisible();
});

test('execution details switch by run and share the desktop work panel',async ({page})=>{
  await setup(page);
  const ids=[randomUUID(),randomUUID()];
  await page.route('**/conversations/*/history*',r=>r.fulfill({json:{items:
    ids.map((run_id,i)=>({id:randomUUID(),run_id,role:'assistant',content:'答复 '+i}))}}));
  await page.route('**/workspace-steps?*',r=>r.fulfill({json:{items:ids.flatMap((run_id,i)=>[
    {run_id,type:'tool.completed',name:'lookup'+i,ok:true,args:'private',
      progress:{covered:3,total:21,file_index:i+1}},
    {run_id,type:'model.completed',context_budget:{input_chars:7210,limit_chars:16000,removed_messages:1},total_tokens:3456},
  ])}}));
  await page.goto('./#/history');
  await page.getByText('继续对话').click();
  const buttons=page.getByRole('button',{name:'执行详情'});
  const dialog=page.getByRole('dialog',{name:'执行详情'});
  const messages=page.locator('.messages');
  const width=await messages.evaluate(el=>el.clientWidth);
  await buttons.first().click();
  await expect(dialog).toContainText('lookup0');
  await expect(dialog).toContainText('3/21');
  await expect(dialog).toContainText('7210/16000');
  await expect(dialog).toContainText('3456 Token');
  await expect(dialog).not.toContainText('lookup1');
  expect(await messages.evaluate(el=>el.clientWidth)).toBeLessThan(width);
  expect((await messages.boundingBox())!.x+(await messages.boundingBox())!.width)
    .toBeLessThanOrEqual((await dialog.boundingBox())!.x+1);
  await buttons.last().click();
  await expect(dialog).toContainText('lookup1');
  await expect(dialog).not.toContainText('lookup0');
  await expect(dialog).not.toContainText('private');
  await page.getByRole('button',{name:'工作详情'}).click();
  await expect(page.getByRole('dialog',{name:'工作详情'})).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toHaveCount(0);
  expect(await messages.evaluate(el=>el.clientWidth)).toEqual(width);
});
