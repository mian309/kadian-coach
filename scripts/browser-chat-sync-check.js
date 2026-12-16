async (page, base = 'http://127.0.0.1:8870/') => {
  if (!['localhost', '127.0.0.1'].includes(new URL(base).hostname)) throw Error('Use local service only');
  const browser = page.context().browser();
  const report = { stage: 'start', errors: [], ops: [], deleted: false },
    calls = [];
  const id = await page.evaluate(() =>
    [...crypto.getRandomValues(new Uint32Array(3))].map((n) => n.toString(36)).join(''),
  );
  const username = 'study_' + id.slice(0, 14);
  const password = 'T' + id + '!';
  const device = async (name, width) => {
    const c = await browser.newContext({
      viewport: { width, height: 780 },
      isMobile: true,
      hasTouch: true,
    });
    const p = await c.newPage();
    p.setDefaultTimeout(9000);
    p.on('pageerror', (e) => report.errors.push(e.name));
    p.on('response', (r) => {
      if (r.url().includes('/ai-chat/history') && r.request().method() === 'PUT')
        report.ops.push([name, r.request().postDataJSON().op, r.status()]);
    });
    await p.route('**/api/ai-chat', (r) => {
      const options = {
        available: true,
        model: 'deepseek-v4-flash',
        provider: 'UniPortAI',
        remaining: 17,
        daily_limit: 20,
      };
      if (r.request().method() === 'GET') return r.fulfill({ json: options });
      calls.push(r.request().postDataJSON());
      return r.fulfill({ json: { ...options, answer: '第' + calls.length + '条回复，先做行变换。' } });
    });
    const b = (name) => p.getByRole('button', { name, exact: true });
    const tap = async (name) => b(name).tap();
    const q = p.getByLabel('输入你的问题');
    const shot = (tag) =>
      p.screenshot({ path: 'output/playwright/chat120-cloud-' + name + '-' + tag + '.png' });
    const synced = () => p.locator('.chat-cloud strong').filter({ hasText: '已同步到云端' }).waitFor();
    const open = async () => {
      await tap('打开 AI 答疑');
      await p.locator('.chat-top small').filter({ hasText: 'DeepSeek' }).waitFor({ state: 'attached' });
    };
    const send = async (text) => {
      const n = calls.length + 1;
      await q.fill(text);
      await tap('发送问题');
      await tap('确认发送');
      await p
        .locator('.chat-reply')
        .filter({ hasText: '第' + n + '条回复' })
        .waitFor();
    };
    const fill = async () => {
      await p.locator('.auth-form [name=username]').fill(username);
      await p.locator('.auth-form [name=password]').fill(password);
    };
    const saved = () => p.locator('.chat-saved').filter({ hasText: '已同步' }).waitFor();
    const set = async (width, height) => {
      await p.setViewportSize({ width, height });
      await p.waitForTimeout(200);
    };
    return { p, c, tap, b, q, shot, synced, open, send, fill, saved, set };
  };
  const a = await device('phone', 1320),
    b = await device('second', 390);
  const check = (ok, label) => {
    if (!ok) throw Error(label);
  };
  let created = false;
  try {
    await a.p.goto(base);
    await a.tap('打开账号与设置');
    await a.fill();
    await a.tap('建立我的账号');
    await a.p.locator('.auth-form').waitFor({ state: 'detached' });
    created = true;
    report.stage = 'local';
    await a.set(320, 610);
    await a.open();
    await a.send('如何判断向量组的秩？');
    await a.q.fill('能举一个矩阵的例子吗？');
    await a.tap('历史对话');
    check(!report.ops.length, 'data sent before opt-in');
    await a.tap('开启同步');
    await a.shot('consent');
    await a.tap('同意并同步');
    await a.synced();
    await a.shot('list');
    report.stage = 'login';
    // Start at the sign-in screen without creating a second visitor record.
    await b.p.route('**/api/auth/guest', (r) => r.abort(), { times: 1 });
    await b.p.goto(base);
    await b.tap('登录已有账号');
    await b.fill();
    await b.tap('登录学习空间');
    await b.b('打开 AI 答疑').waitFor();
    await b.open();
    await b.tap('历史对话');
    await b.synced();
    await b.p.locator('.chat-resume').first().tap();
    check(
      (await b.q.inputValue()) === '能举一个矩阵的例子吗？' && calls.length === 1,
      'draft or auto-post',
    );
    await b.shot('continued');
    report.stage = 'followup';
    await b.send('用二阶方阵举个例子');
    await b.saved();
    check(
      calls.length === 2 && calls[1].history[0]?.question === '如何判断向量组的秩？',
      'missing followup',
    );
    await a.tap('立即同步');
    await a.p.locator('.chat-resume').filter({ hasText: '2 轮' }).waitFor();
    await a.p.locator('.chat-resume').first().tap();
    await a.p.locator('.chat-reply').filter({ hasText: '第2条回复' }).waitFor();
    await a.p.reload();
    await a.open();
    await a.p.locator('.chat-reply').filter({ hasText: '第2条回复' }).waitFor();
    report.stage = 'offline';
    await a.c.setOffline(true);
    await a.q.fill('手机离线时编辑的内容');
    await a.p.waitForTimeout(1300);
    await b.q.fill('另一台设备同步后的草稿');
    await b.saved();
    await a.c.setOffline(false);
    await a.tap('历史对话');
    await a.synced();
    await a.p.locator('.chat-resume').nth(1).waitFor();
    check((await a.p.locator('.chat-resume').count()) === 2, 'fork lost');
    await a.shot('conflict');
    report.stage = 'delete';
    await a.p.locator('.chat-record button[aria-label^="删除对话"]').first().tap();
    await a.tap('确认删除');
    await a.synced();
    await b.tap('历史对话');
    await b.synced();
    await b.p.locator('.chat-resume').nth(1).waitFor({ state: 'detached' });
    check((await b.p.locator('.chat-resume').count()) === 1, 'delete');
    await b.tap('清空全部');
    await b.tap('确认清空');
    await b.synced();
    await a.tap('立即同步');
    await a.p.locator('.chat-resume').waitFor({ state: 'detached' });
    report.stage = 'disable';
    await a.tap('返回当前对话');
    await a.q.fill('关闭后仅保留本机');
    await a.saved();
    await b.tap('立即同步');
    await b.p.locator('.chat-resume').first().waitFor();
    await a.tap('历史对话');
    await a.tap('关闭同步');
    await a.tap('关闭并清空');
    await a.b('开启同步').waitFor();
    check((await a.p.locator('.chat-resume').count()) === 1, 'disabled lost local history');
    await b.tap('立即同步');
    await b.b('开启同步').waitFor();
    check(!(await b.p.locator('.chat-resume').count()), 'disabled cloud retained');
    check(!report.errors.length && calls.length === 2, 'unexpected events');
    report.stage = 'ok';
  } catch (e) {
    report.error = e.message.slice(0, 185);
    for (const d of [a, b]) await d.shot('fail').catch(() => {});
  } finally {
    await b.c.close();
    await a.c.setOffline(false);
    if (created) {
      try {
        await a.set(1320, 830);
        if (await a.b('收起 AI 答疑').isVisible()) await a.tap('收起 AI 答疑');
        await a.tap('打开账号与设置');
        await a.tap('删除全部数据');
        await a.p.route('**/api/auth/guest', (r) => r.abort());
        const [response] = await Promise.all([
          a.p.waitForResponse((r) => r.url() === base + 'api/account' && r.request().method() === 'DELETE'),
          a.tap('确认'),
        ]);
        report.deleted = response.ok();
      } catch {
        report.cleanupFailed = true;
      }
    }
    await a.c.close();
  }
  return report;
};
