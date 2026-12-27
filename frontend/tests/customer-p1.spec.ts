import { expect, test } from '@playwright/test';

test('support analytics shows actual denominators and switches periods', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/api/v1/**', async route => {
    const url = new URL(route.request().url());
    const path = url.pathname.slice(7);
    const reply = (json: unknown) => route.fulfill({ json });
    if (path === '/system/settings/preferences') return reply({ values: {
      name:'NexusDesk', language:'zh-CN', timezone:'Asia/Shanghai', compactDates:false } });
    if (path === '/me') return reply({role:'admin', actor:'staff', tenant:'test'});
    if (path === '/conversations/analytics') return reply({
      total:10, reviewed:4, resolved:3, transfers:2, autonomous:2, rated:0, rating:null,
      channels:[{label:'web',n:10}], employees:[], applications:[{
        label:'Support '+url.searchParams.get('days'),n:10,version:1,transfers:2}],
    });
    return reply([]);
  });
  await page.goto('/#/business-analytics');
  await expect(page.getByText('75.0%', {exact:true})).toBeVisible();
  await expect(page.getByText('Support 7')).toBeVisible();
  await page.getByText('近 30 天',{exact:true}).click();
  await expect(page.getByText('Support 30')).toBeVisible();
  expect(errors).toEqual([]);
});
