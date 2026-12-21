import { test, expect } from '@playwright/test';
import { createServer } from 'vite';

test('Synthetic simulation, scoped replay and package test recovery stay separate', async ({ page }, info) => {
  const server = await createServer({
    server: { host: '127.0.0.1', port: 0, strictPort: false },
    plugins: [
      {
        name: 'sandbox-fixture',
        enforce: 'pre',
        load(id) {
          if (id.endsWith('/src/main.tsx'))
            return `
      import React from 'react';
      import {createRoot} from 'react-dom/client';
      import {Simulation} from './features/service-apps/experience/Simulation';
      import {SandboxTest} from './features/skills/SandboxTest';
      createRoot(document.getElementById('root')).render(React.createElement('div',null,
        React.createElement(Simulation,{app:'demo',version:null,disabled:false}),
        React.createElement(SandboxTest,{skillKey:'sum',revision:3,digest:'sha256:'+'0'.repeat(64),disabled:false})));
    `;
        },
      },
    ],
  });
  await server.listen();
  const id = '5d55855b-0713-4cc7-bc41-2dbbcd8a5bfe';
  const base = '/service-apps/demo/simulations';
  const snapshot = {
    digest: 'sha256:' + 'b'.repeat(64),
    version: null,
    scenarios: { 'knowledge-v1': 'answers' },
  };
  const meta = { ...snapshot, scenario: 'knowledge-v1', mode: 'scripted', simulation_id: id };
  const submitted: string[] = [];
  const unexpected: string[] = [];
  let job = '';
  try {
    await page.route('**/api/v1/**', async (route) => {
      const req = route.request();
      const path = new URL(req.url()).pathname.slice('/api/v1'.length);
      if (req.method() === 'POST') submitted.push(path);
      if (path === base + '/snapshot') return route.fulfill({ json: snapshot });
      if (path === base) {
        expect(req.postDataJSON()).toEqual({
          digest: snapshot.digest,
          scenario: meta.scenario,
          mode: 'scripted',
          version: null,
          consent: false,
        });
        return route.fulfill({
          json: {
            ...meta,
            status: 'completed',
            response: 'fixture',
            effects: ['simulated_read'],
            steps_url: base + '/' + id + '/steps',
          },
        });
      }
      if (path === '/skills/sum/sandbox-runs') {
        const data = req.postDataJSON();
        expect(data.input.items).toEqual([1250, 1250]);
        job = data.request_id;
        return route.fulfill({
          status: 202,
          json: { request_id: job, status: 'accepted', cleanup: 'pending' },
        });
      }
      if (job && path === '/skills/sum/sandbox-runs/' + job)
        return route.fulfill({
          json: { request_id: job, status: 'succeeded', cleanup: 'verified', total_cents: 2500 },
        });
      if (path === base + '/' + id + '/steps' || path === '/skills/sum/sandbox-runs/' + job + '/steps') {
        return route.fulfill({
          json: {
            ...meta,
            coverage: 'complete',
            watermark: 1,
            next_after: 1,
            has_more: false,
            items: [
              {
                step_id: 'a1',
                step_seq: 1,
                kind: path.startsWith(base) ? 'simulation.completed' : 'sandbox.succeeded',
                facts: {},
                created_at: new Date().toISOString(),
              },
            ],
          },
        });
      }
      unexpected.push(path);
      await route.abort();
    });
    await page.goto(server.resolvedUrls!.local[0]);
    await expect(page.getByRole('button', { name: '在沙箱中运行' })).toBeVisible();
    await page.screenshot({ path: info.outputPath('separate-actions.png') });
    await page.getByRole('button', { name: '业务模拟' }).click();
    await page.getByRole('button', { name: '模拟一次' }).click();
    await expect(page.getByText('示例退货政策允许在 7 天内退货。')).toBeVisible();
    await page.getByPlaceholder('模拟编号').fill(id);
    await page.getByRole('button', { name: '回放步骤' }).click();
    await expect(page.getByText('simulation.completed', { exact: true })).toHaveCount(2);
    await page.keyboard.press('Escape');
    await page.getByRole('button', { name: '在沙箱中运行' }).click();
    await expect(page.getByText('合计（分） 2500')).toBeVisible();
    await page.reload();
    await expect(page.getByText('合计（分） 2500')).toBeVisible();
    expect(submitted).toEqual([base, '/skills/sum/sandbox-runs']);
    expect(unexpected).toEqual([]);
  } finally {
    await server.close();
  }
});
