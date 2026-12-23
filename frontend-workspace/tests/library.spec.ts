import {test, expect} from '@playwright/test';

for (const width of [390,1440]) test('private library '+width, async ({page})=>{
  await page.setViewportSize({width,height:850});
  await page.addInitScript(()=>sessionStorage.setItem('nexusdesk-workspace-token','test-session'));
  let removed=false;
  const file={id:'1',name:'预算.txt',size_bytes:240,status:'failed',error:'parse',chars:80,
    created_at:'2026-12-20T00:00:00Z',expires_at:'2027-01-19T00:00:00Z'};
  await page.route('**/api/v1/**',async route=>{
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
  const button=(name:string)=>page.getByRole('button',{name,exact:true});
  await expect(page.getByRole('heading',{name:'我的附件'})).toBeVisible();
  await button('下一页').click();
  await expect(page.locator('summary')).toContainText('第二份');
  await button('上一页').click();
  await page.getByLabel('全部状态').selectOption('ready');
  await expect(page.getByText(/未找到匹配/)).toBeVisible();
  await page.getByLabel('全部状态').selectOption('');
  await page.getByLabel('搜索文件名').fill('无结果');
  await button('搜索').click();
  await expect(page.getByText(/未找到匹配/)).toBeVisible();
  await page.getByLabel('搜索文件名').fill('预算');
  await button('搜索').click();
  await button('重试解析').click();
  await expect(page.locator('summary')).toContainText('已解析');
  await page.locator('summary').click();
  await expect(page.getByText('已核对的预算')).toBeVisible();
  const download=page.waitForEvent('download');
  await button('下载原件').click();
  expect((await download).suggestedFilename()).toBe(file.name);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  page.once('dialog',dialog=>dialog.dismiss());
  await button('删除附件').click();
  expect(removed).toBe(false);
  page.once('dialog',dialog=>dialog.accept());
  await button('删除附件').click();
  await expect(page.getByText('附件已删除',{exact:true})).toBeVisible();
  await expect(page.locator('article')).toHaveCount(0);
});

test('library navigation and load recovery',async ({page})=>{
  let allowed=true;
  let attempts=0;
  await page.addInitScript(()=>sessionStorage.setItem('nexusdesk-workspace-token','test-session'));
  await page.route('**/api/v1/**',route=>{
    const path=new URL(route.request().url()).pathname;
    if(path.endsWith('/me')) return route.fulfill({json:{actor:'owner',tenant:'demo',workspace_id:'ws',
      permissions:allowed?['team.task.submit']:[]}});
    if(path.endsWith('/attachments') && ++attempts===1) return route.fulfill({status:503,json:{}});
    return route.fulfill({json:{items:[],has_more:false}});
  });
  await page.goto('./#/unknown');
  await page.getByRole('button',{name:'我的附件'}).click();
  await expect(page.getByRole('alert')).toBeVisible();
  await page.getByRole('button',{name:'刷新列表'}).click();
  await expect(page.getByText(/暂无附件/)).toBeVisible();
  allowed=false;
  await page.reload();
  await expect(page.getByRole('navigation')).toBeVisible();
  await expect(page.getByText('我的附件')).toHaveCount(0);
  expect(attempts).toBe(2);
});
