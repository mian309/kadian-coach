async (page, base = 'http://127.0.0.1:8872/') => {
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
  const shot = async (name) => p.screenshot({ path: 'output/playwright/proof122-' + name + '.png' });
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
    const area = await photo('output/ocr-1163/typeset-1.png', 'text');
    out.proof = await area.inputValue();
    check(out.proof.split('\n').length === 4 && out.proof.includes('x'), 'proof');
    await p.locator('.proof-lines summary').tap();
    await b('定位第 2 行').tap();
    check(
      await area.evaluate((el) =>
        el.value.substring(el.selectionStart, el.selectionEnd).includes('列向量'),
      ),
      'selection',
    );
    await b('将第 3 行与上一行合并').tap();
    check((await area.inputValue()).split('\n').length === 3, 'merge');
    await b('撤销合并').tap();
    check((await area.inputValue()) === out.proof && (await width()), 'undo');
    await p.locator('.proof-lines').scrollIntoViewIfNeeded();
    await shot('proof');
    await b('确认插入').tap();
    check((await q.inputValue()).includes(out.proof), 'lost lines');
    await q.fill('');
    out.readings = [];
    for (const path of ['output/ocr-1163/typeset-5.png', 'output/ocr-1163/context-0.png']) {
      const editor = await photo(path, 'formula');
      const after = await editor.inputValue();
      out.readings.push(after);
      check(!!after && (await width()), 'formula');
      await b('确认插入').tap();
      await q.fill('');
    }
    check(
      out.readings[0].endsWith('\nx=5') && out.readings[0].split('\n').length === 4,
      'changed written error',
    );
    check(out.readings[1] === '5x+10=20\n5x=', 'invented missing result');
    check(out.posts === 0, 'unexpected AI call');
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
