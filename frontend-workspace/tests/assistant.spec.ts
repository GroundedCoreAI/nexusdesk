import { test, expect, type Page } from '@playwright/test';
import {mockFiles} from './files';
import { randomUUID } from 'node:crypto';

async function setup(page:Page, bound=false) {
  const employee = {id:randomUUID(),name:'苏晴',description:'复核分类和计数',published_version:1};
  const id=randomUUID();
  const run=randomUUID();
  const posts:string[]=[];
  const actions=[{id:randomUUID(),kind:'create_ticket',status:'pending',
    expires_at:new Date(Date.now()+900000).toISOString(),payload:{title:'测试工单',description:'待处理'}}];
  const handleFile=mockFiles();
  await page.route('**/api/v1/**',route=>{
    if (route.request().url().endsWith('/auth/web/session')) return route.fulfill({json:{proof:'web_local_test'}});
    if(new URL(route.request().url()).pathname.startsWith('/api/v1/attachments')) return handleFile(route);
    const req =route.request();
    const path=new URL(req.url()).pathname.slice(7);
    const send=(json:unknown)=>route.fulfill({json});
    if(req.method()==='POST') posts.push(req.postData() || path);
    if(path==='/me') return send({role:'custom',permissions:['runtime.run'],actor:'tester',tenant:'demo',workspace_id:'demo'});
    if(path==='/team-tasks') return send({items:[]});
    if(path==='/ai-teams') return send([]);
    if(path==='/agents/catalog') return send({items:[{...employee,id:randomUUID(),name:'禁用',work_enabled:false},employee],total:2,page_size:50});
    if(path==='/conversations/assistant/sessions') return send(req.method()==='POST'
      ? {id,agent_id:employee.id} : {agent:bound ? employee : null,sessions:[]});
    if(path==='/conversations') return send({id});
    if(path.endsWith('/messages')) return send({run:{id:run}});
    if(path.endsWith('/events')) return route.fulfill({contentType:'text/event-stream',
      body:'id: 1\nevent: tool.completed\ndata: {"name":"lookup","duration_ms":42,"ok":true,"args":"private-input"}\n\nevent: model.delta\ndata: {"text":"检查"}\n\nid: 2\nevent: run.completed\ndata: {}\n\n'});
    if(path.endsWith('/history')) return send({items:[{id,role:'assistant',run_id:run,attachments:[{id:run,name:'report.csv',status:'ready',size_bytes:12,chars:12,
      artifact:{id:run,version:2,sha256:'a'.repeat(64),mime:'text/csv'}}],content:'检查完成\n\n|分类|数量|\n|---|---|\n|服务|2|'}]});
    if(path.endsWith('/decision')) { actions.length=0; return send({}); }
    if(path==='/conversations/'+id) return send({actions});
    return route.abort();
  });
  await page.goto('./');
  return posts;
}

test('mobile recommendation, evidence, delivery and explicit ticket creation', async ({page})=>{
  await page.setViewportSize({width:375,height:812});
  const posts=await setup(page);
  await page.locator('textarea').fill('复核分类和计数');
  await page.locator('input[type=file]').setInputFiles({name:'记录.txt',mimeType:'text/plain',buffer:Buffer.from('来源001')});
  await page.getByRole('button',{name:'自动匹配',exact:true}).click();
  await expect(page.locator('.recommend')).toContainText('苏晴');
  await page.getByText('确认人选，查看需求').click();
  await expect(page.locator('.welcome-agent')).toContainText('复核分类');
  expect(posts).toHaveLength(0);
  await page.getByRole('button',{name:'发送消息'}).click();
  await expect(page.locator('.rich table')).toContainText('服务');
  await expect(page.locator('.attachment-card summary').filter({hasText:'report.csv'})).toContainText('版本 2');
  await page.getByRole('button',{name:/执行详情/}).click();
  await expect(page.getByRole('dialog',{name:'执行详情'})).toContainText('lookup');
  await expect(page.getByRole('dialog',{name:'执行详情'})).toContainText('42 ms');
  await expect(page.getByRole('dialog',{name:'执行详情'})).not.toContainText('private-input');
  await page.keyboard.press('Escape');
  await page.locator('.reply-card summary').first().click();
  await expect(page.locator('.reply-card pre')).toContainText('检查完成');
  expect(posts[1]).not.toContain('来源001');
  expect(JSON.parse(posts[1]).attachment_ids).toHaveLength(1);
  expect(posts).toHaveLength(2);
  await expect(page.getByText('确认创建工单',{exact:true})).toBeVisible();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  page.once('dialog',d=>d.accept());
  await page.getByText('确认创建工单',{exact:true}).click();
  await expect(page.locator('.review-ticket')).toHaveCount(0);
  expect(JSON.parse(posts[2])).toEqual({approve:true});
  await page.getByText('导出成果').click();
  for(const format of ['DOCX','XLSX']) {
    const download=page.waitForEvent('download');
    await page.getByRole('button',{name:format,exact:true}).click();
    const file=await download;
    const path=await file.path();
    await page.locator('input[type=file]').setInputFiles({name:file.suggestedFilename(),mimeType:'application/octet-stream',
      buffer:await (await import('node:fs/promises')).readFile(path)});
    await page.locator('.file-chip-main').last().click();
    await page.locator('.file-panel .attachment-card summary').click();
    await expect(page.locator('.file-panel .ws-text').last()).toContainText('服务');
  }
});

test('PDF and image original upload with local image OCR',async ({page})=>{
  test.setTimeout(90000);
  await setup(page);
  const sample=await page.context().newPage();
  await sample.setContent('<h1 style="font:60px sans-serif">HELLO 123</h1>');
  const pdf=await sample.pdf();
  const image=await sample.locator('h1').screenshot();
  for(const [name,buffer] of [['report.pdf',pdf],['scan.png',image]] as const) {
    await page.locator('input[type=file]').setInputFiles({name,mimeType:name.endsWith('pdf')?'application/pdf':'image/png',buffer});
    await page.locator('.file-chip-main').filter({hasText:name}).click();
    await page.locator('.file-panel .attachment-card summary').click();
    await expect(page.locator('.file-panel .ws-text')).toContainText('HELLO',{timeout:30000});
  }
});

test('mobile navigation and manual override preserve the draft',async ({page})=>{
  await page.setViewportSize({width:375,height:812});
  const posts=await setup(page);
  await page.getByRole('button',{name:'工作站导航'}).click();
  await expect(page.getByRole('button',{name:'资料空间'})).toBeVisible();
  await page.locator('.drawer-shade').click({position:{x:350,y:400}});
  await page.locator('textarea').fill('复核分类 @');
  await page.getByRole('article').filter({hasText:'苏晴'}).getByRole('button',{name:'岗位介绍'}).click();
  await expect(page.getByRole('dialog')).toContainText('复核分类');
  await page.getByRole('dialog').getByText('开始对话').click();
  await expect(page.locator('textarea')).toHaveValue('复核分类 ');
  expect(posts).toHaveLength(0);
});

test('stop requests cancellation of the active run',async ({page})=>{
  await setup(page);
  let release!:()=>void;
  const cancelled=new Promise<void>(resolve=>{release=resolve;});
  await page.route('**/runs/*/events?after=0',async route=>{
    await cancelled;
    await route.fulfill({contentType:'text/event-stream',body:'id: 2\nevent: run.cancelled\ndata: {}\n\n'});
  });
  await page.route('**/runs/*/cancel',route=>{
    expect(route.request().method()).toBe('POST');
    release();
    return route.fulfill({json:{status:'cancelled'}});
  });
  await page.locator('textarea').fill('复核分类');
  await page.getByRole('button',{name:'自动匹配',exact:true}).click();
  await page.getByText('确认人选，查看需求').click();
  await page.getByRole('button',{name:'发送消息'}).click();
  await page.getByText('停止生成').click();
  await expect(page.getByText('本次生成已停止')).toBeVisible();
});

test('system assistant is selected on new work and sends once through its own session', async ({page})=>{
  const posts=await setup(page,true);
  const chip=page.locator('.assistant-chip');
  await expect(chip).toContainText('苏晴');
  await chip.click();
  await expect(page.getByText('自动匹配',{exact:true})).toBeVisible();
  await page.locator('.new').click();
  await expect(chip).toContainText('系统助手');
  const input = page.locator('textarea');
  await input.fill('复核分类');
  await input.dispatchEvent('keydown', {key:'Enter', isComposing:true});
  await input.press('Shift+Enter');
  await input.pressSequentially('123');
  await expect(input).toHaveValue('复核分类\n123');
  expect(posts).toHaveLength(0);
  await input.press('Enter');
  await expect(page.locator('.rich table')).toContainText('服务');
  expect(posts[0]).toBe('/conversations/assistant/sessions');
  expect(posts).toHaveLength(2);
  expect(JSON.parse(posts[1]).content).toBe('复核分类\n123');
});


test('execution drawer follows a live run through failure without a reply',async ({page})=>{
  await setup(page,true);
  let release!:()=>void;
  const ready=new Promise<void>(resolve=>{release=resolve;});
  await page.route('**/runs/*/events*',async route=>{
    await ready;
    await route.fulfill({contentType:'text/event-stream',
      body:'id: 1\nevent: model.completed\ndata: {"context_budget":{"input_chars":5412,"limit_chars":16000},"usage":{"total_tokens":2156}}\n\n'+
        'id: 2\nevent: tool.completed\ndata: {"progress":{"file_index":2,"covered":7,"total":21}}\n\n'+
        'id: 3\nevent: run.failed\ndata: {"secret":"hidden"}\n\n'});
  });
  await page.route('**/conversations/*/history*',route=>route.fulfill({json:{items:[]}}));
  await page.locator('textarea').fill('查询进度');
  await page.locator('textarea').press('Enter');
  await page.getByRole('button',{name:/执行中/}).click();
  const panel=page.getByRole('dialog',{name:'执行详情'});
  await expect(panel).toContainText('等待耗时');
  release();
  await expect(panel).toContainText('5412/16000');
  await expect(panel).toContainText('2156 Token');
  await expect(panel).toContainText('7/21');
  await expect(panel).toContainText('执行失败');
  await expect(panel).not.toContainText('hidden');
  await panel.getByRole('button',{name:'关闭'}).click();
  await expect(page.getByRole('button',{name:/执行失败/})).toBeVisible();
});

test('long paste keeps the request and sends a private reference', async ({page})=>{
  const posts=await setup(page,true);
  const box=page.locator('textarea').first();
  const text='甲'.repeat(8000)+'尾';
  const paste=(value:string)=>box.evaluate((el,value)=>{
    const clipboardData=new DataTransfer();
    clipboardData.setData('text/plain',value);
    return el.dispatchEvent(new ClipboardEvent('paste',{clipboardData,bubbles:true,cancelable:true}));
  },value);
  await box.fill('总结');
  expect(await paste('甲'.repeat(7998))).toBe(true);
  expect(await paste(text)).toBe(false);
  await expect(box).toHaveValue('总结');
  await expect(page.locator('.file-chip-name').last()).toContainText('粘贴内容_001.txt');
  await page.locator('button.send').first().click();
  await expect.poll(()=>posts.some(value=>value.includes('attachment_ids'))).toBe(true);
  expect(posts.some(value=>value.includes(text))).toBe(false);
  await expect(page.locator('.rich table')).toBeVisible();
  await box.fill('继续');
  for(let i=1;i<=10;i++) {
    await paste(text);
    await expect(page.locator('.file-chip')).toHaveCount(i);
  }
  await paste(text);
  await expect(page.getByText(/已有 10 份附件/)).toBeVisible();
  await expect(box).toHaveValue('继续');
});

test('workspace reads UTF-8 source, subtitles and data without executing markup', async ({page})=>{
  const posts=await setup(page,true);
  const input=page.locator('input[type=file]');
  const file=(name:string,text:string)=>({name,mimeType:'text/plain',buffer:Buffer.from(text)});
  await input.setInputFiles(file('unknown.exe','invalid'));
  await expect(page.getByRole('alert')).toContainText('不支持此文件类型');
  const html='<b id="unsafe-markup">示例</b>';
  await input.setInputFiles([file('page.HTML',html),file('字幕.srt','00:01 字幕内容'),file('data.yaml','key: value')]);
  const files=page.locator('.file-chip');
  await expect(files).toHaveCount(3);
  await files.first().locator('.file-chip-main').click();
  await page.locator('.file-panel .attachment-card summary').click();
  await expect(page.locator('.file-panel')).toContainText(html);
  await expect(page.locator('#unsafe-markup')).toHaveCount(0);
  await page.locator('textarea').fill('检查文件');
  await page.locator('button.send').first().click();
  await expect.poll(()=>posts.some(p=>p.includes('attachment_ids') && JSON.parse(p).attachment_ids.length===3 && !p.includes('字幕内容'))).toBe(true);
});

test('model capacity failure restores the request and its reference',async ({page})=>{
  await setup(page,true);
  await page.route('**/runs/*/events*',route=>route.fulfill({contentType:'text/event-stream',
    body:'id: 1\nevent: run.failed\ndata: {"error_code":"model_input_too_large"}\n\n'}));
  await page.route('**/conversations/*/history*',route=>route.fulfill({json:{items:[]}}));
  await page.locator('textarea').fill('核对附件');
  await page.locator('input[type=file]').setInputFiles({name:'记录.txt',mimeType:'text/plain',buffer:Buffer.from('甲'.repeat(9000))});
  await expect(page.locator('.file-chip')).toHaveCount(1);
  await page.locator('.file-chip-main').first().click();
  await expect(page.locator('.file-panel .attachment-card')).toContainText('已解析');
  await page.locator('textarea').press('Enter');
  await expect(page.getByText(/超出当前模型输入容量/)).toBeVisible();
  await expect(page.locator('textarea')).toHaveValue('核对附件');
  await expect(page.locator('.file-chip')).toContainText('记录.txt');
});


test('failed parse blocks send until retry and keeps original ID',async ({page})=>{
  const posts=await setup(page,true);
  const id=randomUUID();
  const file={id,name:'plan.txt',size_bytes:4};
  let attempts=0;
  await page.route('**/api/v1/attachments**',route=>{
    const path=new URL(route.request().url()).pathname;
    if(path.endsWith('/retry')) attempts++;
    return route.fulfill({json:{...file,status:attempts?'ready':'failed',chars:4}});
  });
  await page.locator('textarea').fill('检查');
  await page.locator('input[type=file]').setInputFiles({name:file.name,mimeType:'text/plain',buffer:Buffer.from('test')});
  await expect(page.locator('button.send').first()).toBeDisabled();
  await page.locator('.file-chip-main').click();
  await page.getByRole('button',{name:'重试解析'}).click();
  await expect(page.locator('.file-panel .attachment-card')).toContainText('已解析');
  await page.locator('button.send').first().click();
  await expect.poll(()=>posts.some(p=>p.includes(id))).toBe(true);
  expect(attempts).toBe(1);
});

for (const width of [390,1440]) test('conversation file controls and editable presentation '+width,async ({page},testInfo)=>{
  await page.setViewportSize({width,height:850});
  const posts=await setup(page,true);
  const file={id:randomUUID(),name:'项目简报.md',status:'ready',size_bytes:1024,chars:35};
  const extra={...file,id:randomUUID(),name:'预算.md'};
  let selection={revision:1,items:[file,extra]};
  await page.route('**/attachments?*',route=>route.fulfill({json:{items:[file],has_more:false}}));
  await page.route('**/conversations/*/history?*',route=>route.fulfill({json:{
    attachment_context:selection,has_more:false,items:[
      {id:'1',role:'user',content:'制作 PPT',attachments:[file]},
      {id:'2',role:'assistant',content:'# 项目简报\n## 交付计划\n- 五月交付\n## 预算\n- 预算 42 万元'}
    ]}}));
  await page.route('**/conversations/*/attachments',route=>{
    const body=route.request().postDataJSON();
    expect(body.revision).toBe(selection.revision);
    expect(route.request().method()).toBe('PUT');
    selection={revision:selection.revision+1,items:selection.items.filter(f=>body.attachment_ids.includes(f.id))};
    return route.fulfill({json:selection});
  });
  const button=(name:string)=>page.getByRole('button',{name,exact:true});
  await page.locator('.composer-plus').click();
  await page.getByRole('menuitem',{name:'从我的附件选择'}).click();
  await page.getByRole('dialog').getByRole('searchbox').fill('简报');
  await page.locator('.pick-row').click();
  await page.locator('textarea').fill('制作 PPT');
  await button('发送').click();
  await expect(page.locator('.context-files')).toContainText('项目简报.md');
  expect(JSON.parse(posts.at(-1)! as string).attachment_ids).toEqual([file.id]);
  await page.reload();
  await expect(page.locator('.context-files')).toContainText('预算.md');
  await button('移出会话 预算.md').click();
  await expect(page.locator('.context-files')).not.toContainText('预算.md');
  await page.locator('textarea').fill('继续');
  await button('发送消息').click();
  await expect.poll(()=>posts.length).toBe(3);
  expect(JSON.parse(posts.at(-1)! as string)).toEqual({content:'继续',attachment_revision:2});
  await page.locator('.reply-card .exports summary').click();
  const download=page.waitForEvent('download');
  await button('PPTX').click();
  const result=await download;
  const target=testInfo.outputPath('slides.pptx');
  await result.saveAs(target);
  const {unzipSync,strFromU8}=await import('fflate');
  const {readFileSync}=await import('node:fs');
  const zip=unzipSync(readFileSync(target));
  expect(strFromU8(zip['ppt/slides/slide3.xml'])).toContain('预算 42 万元');
  await button('清空引用').click();
  await expect(page.locator('.context-files')).toHaveCount(0);
  await expect(page.locator('.attachment-card summary')).toContainText('项目简报.md');
  await button('新会话').click();
  await expect(page.locator('.context-files')).toHaveCount(0);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
});

for (const width of [390,1440]) test('execution trace follows team delivery '+width,async ({page})=>{
  await page.setViewportSize({width,height:860});
  await setup(page,true);
  let polls=0;
  let subscriptions=0;
  const commands:string[]=[];
  await page.route('**/runs/worker/steer',route=>{
    const body=route.request().postDataJSON();
    commands.push(body.value);
    expect(body.turn).toBe('current');
    return route.fulfill({status:202,json:{state:'queued'}});
  });
  await page.route('**/runs/worker/interactions/approval/respond',route=>{
    commands.push(route.request().postDataJSON().decision);
    return route.fulfill({status:409,json:{}});
  });
  function trace(id:string,done:boolean){
    const common={status:done?'completed':'running',attachment_count:1,elapsed_ms:800};
    return {trace_id:id,delivery:done?'demo':'pending',
      teams:[{id:'team',name:'制作团队',mode:'parallel',input:'团队需求',output:done?'确认收到':null}],
      nodes:[{...common,id,name:'系统助手',resources:[],waiting:!done},
        {...common,id:'worker',team:'team',event_seq:done?6:5,
          controls:done?[]:[
            {kind:'channel',id:'current',turn:'current',state:'open',display:{steer:true}},
            {kind:'command',id:'approval',turn:'current',state:'pending',display:{command:'pwd',allow:true}},
            {kind:'file',id:'write',turn:'current',state:'pending',display:{allow:false}},
          ],
          plan:[{step:'整理客户材料',status:done?'completed':'inProgress'}],
          activity:[{seq:4,at:'2026-01-01T10:00:00Z',kind:'command_execution',phase:'completed',
            command:'pytest',duration_ms:251,exit_code:0},
            {seq:5,at:'2026-01-01T10:00:01Z',kind:'file_change',phase:'completed',
              changes:[{kind:'update',path:'report.md',added:8,removed:2}]}],
          name:'文档专员',input:'生成三页',output:done?'演示回执':null,
          demo:done,resources:[{kind:'knowledge',name:'产品资料',hits:3},{kind:'skill',name:'排版',status:'injected'}]}]};
  }
  await page.route('**/runs/*/trace/events',async route=>{
    subscriptions++;
    const id=new URL(route.request().url()).pathname.split('/').at(-3)!;
    const frame='event: trace.snapshot\ndata: '+JSON.stringify(trace(id,false))+'\n\n';
    const preview={trace_id:id,text:{worker:'正在整理数据'}};
    await route.fulfill({contentType:'text/event-stream',
      body:frame+frame+'event: trace.preview\ndata: '+JSON.stringify(preview)+'\n\n'});
  });
  let finish!:()=>void;
  const ready=new Promise<void>(resolve=>{finish=resolve;});
  await page.route('**/runs/*/trace',async route=>{
    polls++;
    const id=new URL(route.request().url()).pathname.split('/').at(-2)!;
    await ready;
    return route.fulfill({json:trace(id,true)});
  });
  await page.locator('textarea').fill('制作简报');
  await page.locator('textarea').press('Enter');
  await expect(page.locator('.rich table')).toContainText('服务');
  await page.getByRole('button',{name:/执行详情/}).click();
  const panel=page.getByRole('dialog',{name:'执行详情'});
  await expect(panel).toContainText('实时更新');
  if(width>900) await panel.getByRole('button',{name:'展开宽屏'}).click();
  await panel.getByText('制作团队',{exact:true}).click();
  await expect(panel).toContainText('团队需求');
  await panel.getByText('文档专员',{exact:true}).click();
  await expect(panel).toContainText('生成三页');
  await expect(panel).toContainText('命令执行');
  await expect(panel).toContainText('正在整理数据');
  await expect(panel).toContainText('整理客户材料');
  await panel.locator('.trace-controls textarea').fill('continue');
  await panel.locator('.trace-controls').first().locator('button').first().click();
  await panel.locator('.trace-controls').nth(1).locator('button').first().click();
  await expect.poll(()=>commands).toEqual(['continue','approve_once']);
  await expect(panel.locator('.trace-controls').last().locator('button')).toHaveCount(1);
  await expect(panel.locator('.trace-activity li')).toHaveCount(2);
  await expect(panel.locator('.trace-command')).toContainText('pytest');
  await expect(panel.locator('.trace-change')).toContainText('report.md');
  await expect(panel.locator('.trace-change')).toContainText('+8');
  expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
  finish();
  await expect(panel).toContainText('演示回执');
  await expect(panel).toContainText('演示响应，未实际交付');
  await panel.getByRole('button',{name:'资源',exact:true}).click();
  await panel.locator('select').selectOption('knowledge');
  await expect(panel).toContainText('产品资料');
  await expect(panel).not.toContainText('排版');
  expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
  expect(subscriptions).toBe(1);
  expect(polls).toBe(1);
});

test('one trace stream discovers five employees and stops on the final snapshot',async ({page})=>{
  await setup(page,true);
  let subscriptions=0;
  let polls=0;
  await page.route('**/runs/*/trace',route=>{polls++; return route.abort();});
  await page.route('**/runs/*/trace/events',async route=>{
    subscriptions++;
    const id=new URL(route.request().url()).pathname.split('/').at(-3)!;
    const frame=(count:number,done:boolean)=>{
      const common={status:done?'completed':'running',attachment_count:0,resources:[],delivery:'text'};
      const nodes=[{...common,id,name:'系统助手'},...Array.from({length:count},(_,i)=>({
        ...common,id:'worker'+i,name:'分析员工'+i,engine:i%2?'react':'codex',
        event_seq:done?4:3,output:done?'独立结果'+i:null,
      }))];
      return 'event: trace.snapshot\ndata: '+JSON.stringify({trace_id:id,nodes,teams:[]})+'\n\n';
    };
    await route.fulfill({contentType:'text/event-stream',body:frame(0,false)+frame(5,false)+frame(5,true)});
  });
  await page.locator('textarea').fill('并行分析');
  await page.locator('textarea').press('Enter');
  await expect(page.locator('.rich table')).toContainText('服务');
  await page.getByRole('button',{name:/执行详情/}).click();
  const panel=page.getByRole('dialog',{name:'执行详情'});
  await expect(panel.locator('.trace-node')).toHaveCount(6);
  await panel.getByText('分析员工4',{exact:true}).click();
  await expect(panel).toContainText('独立结果4');
  await expect(panel).not.toContainText('实时更新');
  expect(subscriptions).toBe(1);
  expect(polls).toBe(0);
});

for (const interruption of ['reload','disconnect']) test('pending approval survives '+interruption+' without resubmitting the message',async ({page})=>{
  const posts=await setup(page,true);
  const run=randomUUID();
  let approved=false;
  const decisions:string[]=[];
  await page.route('**/messages',route=>{
    posts.push('message');
    return route.fulfill({json:{run:{id:run,status:'queued'}}});
  });
  await page.route('**/runs/'+run+'/events?*',async route=>{
    await new Promise(resolve=>setTimeout(resolve,interruption==='reload'?2500:300));
    await route.abort().catch(()=>{});
  });
  await page.route('**/conversations/*/history?*',route=>route.fulfill({json:{
    items:[{id:'m',role:'user',seq:1,run_id:run,content:'inspect'},
      ...(approved?[{id:'reply',role:'assistant',seq:2,run_id:run,content:'result workspace'}]:[])],
    has_more:false,
  }}));
  await page.route('**/runs/'+run,route=>route.fulfill({json:{id:run,status:approved?'completed':'running'}}));
  await page.route('**/runs/'+run+'/interactions',route=>route.fulfill({headers:{'X-Sandbox-Phase':'approval'},json:approved?[]:[
    {id:'pending',run_id:run,kind:'command',turn:'bound',state:'pending',display:{allow:true,command:'pwd'}},
  ]}));
  await page.route('**/runs/'+run+'/interactions/pending/respond',route=>{
    const body=route.request().postDataJSON();
    decisions.push(body.turn+'/'+body.decision);
    approved=true;
    return route.fulfill({status:202,json:{state:'queued'}});
  });
  await page.locator('textarea').fill('inspect');
  await page.locator('textarea').press('Enter');
  if(interruption==='reload') {
    await expect(page.locator('.trace-controls')).toContainText('pwd');
    await page.reload();
  } else await page.waitForResponse(response=>response.url().includes('/history?'));
  await expect(page.getByText('等待用户处理',{exact:true})).toBeVisible();
  await expect(page.locator('.trace-controls')).toContainText('pwd');
  await expect(page.getByText('停止生成')).toBeVisible();
  await page.getByText('仅允许一次').click();
  await expect(page.locator('.rich')).toContainText('result workspace');
  expect(decisions).toEqual(['bound/approve_once']);
  expect(posts.filter(value=>value==='message')).toHaveLength(1);
});

test('closed file chips track asynchronous parsing before send',async ({page})=>{
  const posts=await setup(page,true);
  const file={id:randomUUID(),name:'sales.csv',size_bytes:9};
  let checks=0;
  await page.route('**/api/v1/attachments**',route=>{
    if(route.request().method()==='GET') checks++;
    return route.fulfill({json:{...file,status:checks>=2?'ready':'parsing',chars:9}});
  });
  await page.locator('textarea').fill('检查');
  await page.locator('input[type=file]').setInputFiles({
    name:file.name,mimeType:'text/csv',buffer:Buffer.from('A,B\nx,25\n'),
  });
  await expect(page.locator('.file-chip-main')).toHaveAttribute('aria-expanded','false');
  await expect(page.locator('button.send').first()).toBeDisabled();
  await expect(page.locator('button.send').first()).toBeEnabled();
  await expect(page.locator('.file-panel')).not.toBeVisible();
  await page.locator('button.send').first().click();
  await expect.poll(()=>posts.some(body=>body.includes(file.id))).toBe(true);
});
