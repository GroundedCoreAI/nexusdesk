import {test,expect} from '@playwright/test';
import {createServer} from 'vite';

test('Run Inspector reads pinned history without live events and retains unlinked rows',async ({page})=>{
  const server=await createServer({server:{host:'127.0.0.1',port:0,strictPort:false},
    plugins:[{name:'inspector-fixture',enforce:'pre',load(id){
      if(id.endsWith('/src/main.tsx')) return `
        import React from 'react';
        import {createRoot} from 'react-dom/client';
        import {RunOverview} from './shared/components/RunOverview';
        createRoot(document.getElementById('root')).render(
          React.createElement(RunOverview,{id:'example',finished:true,events:[]}));
      `;
    }}]});
  await server.listen();
  try {
    await page.route('**/api/v1/**',async route=>{
      const url=new URL(route.request().url());
      if (url.pathname.endsWith('/detail')) {
        await route.fulfill({json:{id:'example',status:'completed',engine:'react',usage:{},models:[],tools:[],
          timeline:[{seq:1,type:'run.queued'},{seq:2,type:'knowledge.retrieved'}]}});
        return;
      }
      if (!url.pathname.endsWith('/steps')) {await route.abort();return;}
      const next=url.searchParams.get('after')==='1';
      if(next) expect(url.searchParams.get('watermark')).toBe('2');
      await route.fulfill({json:{coverage:'complete',watermark:2,next_after:next?2:1,has_more:!next,
        items:[{step_id:'a1',step_seq:next?2:1,event_seq:next?null:1,round:next?1:null,
          kind:next?'feedback.consumed':'run.queued',facts:{},created_at:new Date().toISOString()}]}});
    });
    await page.goto(server.resolvedUrls!.local[0]);
    await expect(page.locator('[data-step]')).toHaveCount(2);
    await expect(page.getByText('run.queued',{exact:true})).toHaveCount(1);
    await expect(page.getByText('knowledge.retrieved')).toBeVisible();
    await expect(page.getByText('下一轮读取结果')).toBeVisible();
    await page.route('**/api/v1/observability/runs/**', route =>
      route.fulfill({status:403,json:{detail:'OWNER_UNRESOLVED'}}));
    await page.reload();
    await expect(page.getByRole('alert')).toContainText('没有可验证的个人归属');
    await expect(page.locator('[data-step]')).toHaveCount(0);
  } finally {await server.close();}
});
