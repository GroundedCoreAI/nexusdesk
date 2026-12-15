import { test, expect } from '@playwright/test';

test('shows transient text before the durable completion event', async ({ page }) => {
  await page.goto('./');
  const events = await page.evaluate(async () => {
    const path = '/workspace/src/shared/api/client.ts';
    const { streamRunEvents } = await import(path);
    const seen: string[] = [];
    const encoder = new TextEncoder();
    const stream = new TransformStream();
    const writer = stream.writable.getWriter();
    window.fetch = async () => new Response(stream.readable);
    const reading = streamRunEvents('run', 0, new AbortController().signal,
      (event: {type: string, data: {text?: string}}) => seen.push(event.data.text ?? event.type));
    await writer.write(encoder.encode('event: model.delta\r\ndata: {"text":"苏晴"}\r\n\r'));
    await writer.write(encoder.encode('\n'));
    const before = [...seen];
    await writer.write(encoder.encode('id: 3\nevent: run.completed\ndata: {}\n\n'));
    await writer.close();
    await reading;
    return { before, seen };
  });
  expect(events).toEqual({ before: ['苏晴'], seen: ['苏晴', 'run.completed'] });
});
