async (page, base = 'http://127.0.0.1:8871/') => {
  if (!base.startsWith('http://127.0.0.1:')) throw Error('Use a local test server');
  const c = await page
    .context()
    .browser()
    .newContext({
      viewport: { width: 360, height: 720 },
      isMobile: true,
      hasTouch: true,
      reducedMotion: 'reduce',
    });
  const p = await c.newPage(),
    b = (name) => p.getByRole('button', { name, exact: true });
  const out = { errors: [], created: 0, deleted: false, posts: 0 };
  p.setDefaultTimeout(11500);
  const check = (ok, msg) => {
    if (!ok) throw Error(msg);
  };
  p.on('pageerror', (e) => out.errors.push(e.name));
  p.on('response', (r) => {
    if (r.url() === base + 'api/auth/guest' && r.ok() && r.request().method() === 'POST') out.created++;
  });
  await p.route('**/api/auth/guest', (r) => (out.created ? r.abort() : r.continue()));
  const step = (n) => p.getByRole('textbox', { name: '第 ' + n + ' 步', exact: true });
  const shot = async (name) =>
    p.screenshot({ path: 'output/playwright/chat121-analysis-' + name + '.png' });
  const width = async () => p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1);
  let allowed = false;

  await p.route('**/api/ai-review', async (r) => {
    if (r.request().method() === 'GET') {
      return r.fulfill({
        json: { available: true, remaining: 2, provider: 'UniPortAI', model: 'deepseek-v4-flash' },
      });
    }
    const body = r.request().postDataJSON();
    out.posts++;
    if (
      !allowed ||
      !body.consent ||
      !body.analyze_steps ||
      body.source !== 'session' ||
      body.version !== 0 ||
      out.posts !== 1
    ) {
      out.errors.push('unexpected analysis');
      return r.abort();
    }
    allowed = false;
    await new Promise((resolve) => setTimeout(resolve, 250));
    return r.fulfill({
      json: {
        provider: 'UniPortAI',
        model: 'deepseek-v4-flash',
        analysis: {
          steps: [
            { number: 1, text: '2*4=8', state: 'verified' },
            { number: 2, text: 'det(A)=8+3*1', state: 'incorrect' },
          ],
          step: 2,
          finding: 'error',
          basis: '主对角线乘积应减去副对角线乘积。',
          paper: false,
        },
        feedback: {
          strength: '主对角线乘积算对了。',
          issue: '副对角线的符号需要核对。',
          explanation: '交换两列会使行列式变号，副对角线项应取负号。',
          next_step: '检查 3×1 前面的运算符。',
        },
      },
    });
  });
  try {
    await p.goto(base);
    await b('开始一次练习').tap();
    await step(1).fill('2*4=8');
    await step(2).fill('det(A)=8+3*1');
    await p.locator('.analysis-trigger').tap();
    await b('确认核验并分析').waitFor();
    check(
      (await p.locator('.analysis-preview li').count()) === 2 && out.posts === 0 && (await width()),
      'consent',
    );
    await p.locator('.analysis-opt').scrollIntoViewIfNeeded();
    await shot('consent');
    await p.locator('.analysis-opt').getByRole('button', { name: '取消' }).tap();
    check(out.posts === 0, 'cancel');
    await p.locator('.analysis-trigger').tap();
    const done = p.waitForResponse(
      (r) => r.url() === base + 'api/ai-review' && r.request().method() === 'POST',
      { timeout: 52000 },
    );
    await b('确认核验并分析').waitFor();
    allowed = true;
    await b('确认核验并分析').tap();
    const response = await done;
    out.status = response.status();
    check(response.ok(), 'review HTTP ' + out.status);
    const reply = await response.json();
    out.step = reply.analysis.step;
    out.finding = reply.analysis.finding;
    out.issue = reply.feedback.issue;
    out.why = reply.feedback.explanation;
    check(out.step === 2 && out.finding === 'error' && out.why.length > 4, 'wrong analysis');
    await p.locator('.analysis-target').waitFor();
    check((await p.locator('.analysis-target blockquote').innerText()) === 'det(A)=8+3*1', 'wrong quote');
    await p.locator('.analysis-target').evaluate((el) => el.scrollIntoView({ block: 'start' }));
    await shot('result');
    check(await width(), 'overflow');
    await p.locator('.analysis-trace summary').tap();
    check((await p.locator('.analysis-trace li').count()) === 2, 'trace');
    await p.setViewportSize({ width: 320, height: 620 });
    check(await width(), '320 overflow');
    await b('回到第 2 步修改').tap();
    await p.waitForFunction(
      () =>
        document.activeElement?.getAttribute('aria-label') === '第 2 步' ||
        document.activeElement?.id === 'work-step-1',
    );
    await step(2).fill('det(A)=8-3*1');
    await p.locator('.analysis-target').waitFor({ state: 'detached' });
    const revision = p.waitForResponse((r) => r.url().endsWith('/revise'));
    await b('修改好了，再核验').tap();
    out.revised = (await (await revision).json()).diagnosis.status;
    await p.locator('.ai-toggle').waitFor();
    check(
      out.revised === 'verified' && out.posts === 1 && !(await p.locator('.analysis-target').count()),
      'stale review',
    );
    check(!out.errors.length, 'browser error');
  } catch (e) {
    out.error = e.message.slice(0, 140);
    await shot('fail').catch(() => {});
  } finally {
    if (out.created === 1) {
      try {
        if (await b('收起 AI 答疑').isVisible()) await b('收起 AI 答疑').tap();
        await p.setViewportSize({ width: 1350, height: 840 });
        await b('打开账号与设置').click();
        await b('删除全部数据').click();
        const [reply] = await Promise.all([
          p.waitForResponse((r) => r.url() === base + 'api/account' && r.request().method() === 'DELETE'),
          b('确认').click(),
        ]);
        out.deleted = reply.ok();
      } catch {
        out.cleanupFailure = true;
      }
    }
    await c.close();
  }
  if (out.error || !out.deleted || out.errors.length) throw Error(JSON.stringify(out));
  return out;
};
