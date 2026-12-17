// Local mobile check using the optional public evaluation fixtures only.
async (page, base = 'http://127.0.0.1:8872/') => {
  if (!base.startsWith('http://127.0.0.1:')) throw Error('Use a local test server');
  const c = await page
    .context()
    .browser()
    .newContext({
      viewport: { width: 345, height: 750 },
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
  const shot = async (name) => p.screenshot({ path: 'output/playwright/proof123-' + name + '.png' });
  const width = async () => p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1);
  try {
    await p.goto(base);
    await b('开始一次练习').tap();
    p.on('request', (r) => {
      if (r.method() === 'POST' && /\/api\/ai-(chat|review)$/.test(r.url())) out.posts++;
    });
    await b('打开 AI 答疑').tap();
    const q = p.getByLabel('输入你的问题');
    const photo = async (path, mode) => {
      const [fc] = await Promise.all([
        p.waitForEvent('filechooser'),
        b(mode === 'text' ? '拍照提问' : '从相册提问').tap(),
      ]);
      await fc.setFiles(path);
      await p.locator('.chat-capture img').waitFor();
      if (mode === 'text') await b('多行文字').tap();
      await b(mode === 'text' ? '识别文字' : '识别公式').tap();
      const preview = p.getByLabel('核对识别内容', { exact: true });
      await preview.waitFor({ timeout: 95000 });
      if (await b('采用候选并编辑').isVisible()) await b('采用候选并编辑').tap();
      return preview;
    };
    const area = await photo('output/data123/raw-positive-5.png', 'text');
    out.lines = (await area.inputValue()).split('\n').length;
    check(out.lines >= 8 && (await width()), 'page width');
    await p.locator('.proof-lines summary').tap();
    const filter = p.locator('.proof-filter');
    await filter.tap();
    check(
      (await filter.getAttribute('aria-pressed')) === 'true' &&
        (await p.locator('.proof-lines li button+button').count()) === 0,
      'filter unsafe merge',
    );
    await p.locator('.proof-lines li button').first().tap();
    const cv = p.locator('.proof-crop canvas');
    await cv.waitFor({ state: 'visible' });
    await cv.scrollIntoViewIfNeeded();
    out.canvas = await cv.evaluate((c) => [c.width, c.height, c.offsetWidth]);
    check(out.canvas[0] > 10 && (await width()), 'canvas');
    await shot('page');
    await b('确认插入').tap();
    check((await q.inputValue()).length > 48, 'insert');
    await q.fill('');
    const e = await photo('output/data123/exponent-review.png', 'formula');
    out.choices = await p.locator('.ink-choices button').count();
    check(out.choices === 2 && !(await e.inputValue()), 'choices');
    await p.locator('.ink-choices').scrollIntoViewIfNeeded();
    await shot('choices');
    await p.locator('.ink-choices button').last().tap();
    out.picked = await e.inputValue();
    check(
      out.picked.endsWith('^{p}') && (await b('确认插入').isEnabled()) && (await width()),
      'choice changed draft',
    );
    await b('确认插入').tap();
    check((await q.inputValue()) === out.picked, 'insert choice');
    check(out.posts === 0, 'AI');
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
