import {test, expect} from '@playwright/test';

for (const width of [390,1440]) test('private library '+width, async ({page})=>{
  await page.setViewportSize({width,height:850});
  let removed=false;
  const file={id:'1',name:'预算.txt',size_bytes:240,status:'failed',error:'parse',chars:80,
    created_at:'2026-12-20T00:00:00Z',expires_at:'2027-01-19T00:00:00Z'};
  await page.route('**/api/v1/**',async route=>{
    if (route.request().url().endsWith('/auth/web/session')) return route.fulfill({json:{proof:'web_local_test'}});
    const req=route.request();
    const url=new URL(req.url());
    const path=url.pathname.slice('/api/v1'.length);
    const send=(json:unknown)=>route.fulfill({json});
    if(path==='/me') return send({tenant:'demo',actor:'owner',workspace_id:'ws',permissions:['conversation.write']});
    if(path==='/attachments'){
      expect(req.headers()['x-workspace-id']).toBe('ws');
      const status=url.searchParams.get('status');
      const match=file.name.includes(url.searchParams.get('q')||'') && (!status||status===file.status);
      const second=url.searchParams.get('offset')==='20';
      return send({items:removed||!match?[]:[second?{...file,name:'第二份.txt'}:file],has_more:!second&&!removed&&match});
    }
    if(path==='/attachments/1/retry'){file.status='ready';return send({status:'parsing'});}
    if(path==='/attachments/1/preview') return send({chunks:[{content:'已核对的预算'}],next_chunk:null});
    if(path==='/attachments/1/download') return route.fulfill({body:'sample',contentType:'application/octet-stream'});
    if(path==='/attachments/1'&&req.method()==='DELETE'){
      removed=true;
      return route.fulfill({status:204});
    }
    if(path==='/attachments/1') return send(file);
    return send({items:[]});
  });
  await page.goto('./#/attachments');
  await expect(page.getByRole('heading',{name:'资料空间'})).toBeVisible();
  await expect(page.getByRole('tab',{name:/我的附件/})).toHaveAttribute('aria-selected','true');
  const panel=page.locator('.lib-panel:not([hidden])');
  const button=(name:string)=>panel.getByRole('button',{name,exact:true});
  await button('下一页').click();
  await expect(panel.locator('.lib-name')).toContainText('第二份');
  await button('上一页').click();
  await panel.getByLabel('解析状态').selectOption('ready');
  await expect(page.getByText(/未找到匹配/)).toBeVisible();
  await panel.getByLabel('解析状态').selectOption('');
  await expect(panel.locator('.lib-name')).toContainText('预算.txt');
  const search=async (value:string)=>{
    const response=page.waitForResponse(r=>r.url().includes('/api/v1/attachments?')&&
      new URL(r.url()).searchParams.get('q')===value&&r.request().method()==='GET');
    await panel.getByLabel('搜索文件名').fill(value);
    await response;
  };
  await search('无结果');
  await expect(page.getByText(/未找到匹配/)).toBeVisible();
  await search('预算');
  await expect(panel.locator('.lib-name')).toContainText('预算.txt');
  await button('重试解析').click();
  await expect(panel.locator('.lib-row').first()).toContainText('解析完成');
  await button('预览').click();
  await expect(panel.locator('.lib-preview')).toContainText('已核对的预算');
  const download=page.waitForEvent('download');
  await button('下载').click();
  expect((await download).suggestedFilename()).toBe(file.name);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  page.once('dialog',dialog=>dialog.dismiss());
  await button('删除').click();
  expect(removed).toBe(false);
  page.once('dialog',dialog=>dialog.accept());
  await button('删除').click();
  await expect(page.getByText('附件已删除',{exact:true})).toBeVisible();
  await expect(panel.locator('.lib-row')).toHaveCount(0);
});

test('library header and tabs align with directory page',async ({page})=>{
  await page.setViewportSize({width:1440,height:900});
  await page.route('**/api/v1/**',route=>{
    if (route.request().url().endsWith('/auth/web/session')) return route.fulfill({json:{proof:'web_local_test'}});
    const path=new URL(route.request().url()).pathname.slice('/api/v1'.length);
    if(path==='/me') return route.fulfill({json:{tenant:'demo',actor:'owner',workspace_id:'ws',
      permissions:['runtime.run','conversation.write']}});
    return route.fulfill({json:{items:[]}});
  });
  const measure=async (hash:string,tabs:string,firstTab:string,below:string)=>{
    await page.goto('./'+hash);
    await expect(page.locator(tabs)).toBeVisible();
    const box=(sel:string)=>page.locator(sel).first().boundingBox();
    return {h1:await box('.page h1'),tabs:await box(tabs),tab:await box(firstTab),below:await box(below)};
  };
  const dir=await measure('#/directory','.tabs','.tabs button','.filters');
  const lib=await measure('#/library','.lib-tabs','.lib-tabs button','.lib-filters');
  expect(lib.h1!.x).toBe(dir.h1!.x);
  expect(lib.h1!.y).toBe(dir.h1!.y);
  expect(lib.tabs!.x).toBe(dir.tabs!.x);
  expect(lib.tabs!.y).toBeCloseTo(dir.tabs!.y,1);
  expect(lib.tabs!.width).toBe(dir.tabs!.width);
  expect(lib.tabs!.height).toBeCloseTo(dir.tabs!.height,1);
  expect(lib.tab!.height).toBeCloseTo(dir.tab!.height,1);
  expect(lib.below!.y).toBeCloseTo(dir.below!.y,1);
  const before=lib.tabs!;
  const headBefore=(await page.locator('.lib-head').boundingBox())!;
  await page.getByRole('tab',{name:/我的附件/}).click();
  await expect(page.locator('.lib-tabs button').nth(1)).toHaveAttribute('aria-selected','true');
  const after=(await page.locator('.lib-tabs').boundingBox())!;
  const headAfter=(await page.locator('.lib-head').boundingBox())!;
  expect(after.y).toBeCloseTo(before.y,1);
  expect(after.x).toBe(before.x);
  expect(after.width).toBe(before.width);
  expect(headAfter.height).toBeCloseTo(headBefore.height,1);
});

test('library navigation and load recovery',async ({page})=>{
  let allowed=true;
  let attempts=0;
  await page.route('**/api/v1/**',route=>{
    if (route.request().url().endsWith('/auth/web/session')) return route.fulfill({json:{proof:'web_local_test'}});
    const path=new URL(route.request().url()).pathname;
    if(path.endsWith('/me')) return route.fulfill({json:{actor:'owner',tenant:'demo',workspace_id:'ws',
      permissions:allowed?['team.task.submit']:[]}});
    if(path.endsWith('/attachments') && ++attempts===1) return route.fulfill({status:503,json:{}});
    return route.fulfill({json:{items:[],has_more:false}});
  });
  await page.goto('./#/unknown');
  await page.getByRole('button',{name:'资料空间'}).click();
  await page.getByRole('tab',{name:/我的附件/}).click();
  const panel=page.locator('.lib-panel:not([hidden])');
  await expect(panel.getByRole('alert')).toBeVisible();
  await panel.getByRole('button',{name:'刷新列表'}).click();
  await expect(page.getByText(/暂无附件/)).toBeVisible();
  allowed=false;
  await page.reload();
  await expect(page.getByRole('navigation')).toBeVisible();
  await expect(page.getByText('我的附件')).toHaveCount(0);
  expect(attempts).toBe(2);
});

test('upload a file from the library header',async ({page})=>{
  let items:Record<string,unknown>[]=[];
  await page.route('**/api/v1/**',async route=>{
    if (route.request().url().endsWith('/auth/web/session')) return route.fulfill({json:{proof:'web_local_test'}});
    const req=route.request();
    const url=new URL(req.url());
    const path=url.pathname.slice('/api/v1'.length);
    const send=(json:unknown)=>route.fulfill({json});
    if(path==='/me') return send({tenant:'demo',actor:'owner',workspace_id:'ws',permissions:['conversation.write']});
    if(path==='/attachments' && req.method()==='POST'){
      const item={id:'9',name:url.searchParams.get('name')||'资料.txt',size_bytes:req.postDataBuffer()?.length||0,
        status:'parsing',created_at:new Date().toISOString(),expires_at:null};
      items=[item];
      return send(item);
    }
    if(path==='/attachments') return send({items,has_more:false});
    if(path==='/attachments/9') return send({...items[0],status:'ready',chars:5});
    return send({items:[]});
  });
  await page.goto('./#/library/attachments');
  const panel=page.locator('.lib-panel:not([hidden])');
  const chooser=page.waitForEvent('filechooser');
  await page.getByRole('button',{name:'上传资料'}).click();
  await (await chooser).setFiles({name:'补充资料.txt',mimeType:'text/plain',buffer:Buffer.from('hello')});
  await expect(page.getByText('已上传 1 份资料',{exact:true})).toBeVisible();
  await expect(panel.locator('.lib-name')).toContainText('补充资料.txt');
  await expect(panel.locator('.lib-row').first()).toContainText('解析完成');
});
