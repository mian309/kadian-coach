// Run after evaluate_board_notes.py --browser-inputs and evaluate_dark_notes.py.
async (page, base = 'http://127.0.0.1:8872/', monochrome = false) => {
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
  const shot = async (name) => p.screenshot({ path: 'output/playwright/proof126-' + name + '.png' });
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
    const area = await photo(
      monochrome ? 'output/data125/mono-page-space-2.png' : 'output/data124/page-mapping-03.png',
      'text',
    );
    out.lines = (await area.inputValue()).split('\n').length;
    check(out.lines >= 8 && (await width()), 'page width');
    await p.locator('.proof-lines summary').tap();
    const before = await area.inputValue();
    const kind = p.locator('.proof-kind');
    out.groups = await kind.allTextContents();
    check(
      (monochrome ? ['公式', '边注', '夹注'] : ['公式', '边注']).every((s) =>
        out.groups.some((g) => g.startsWith(s)),
      ),
      'missing group',
    );
    for (const button of await kind.all()) {
      await button.tap();
      check(
        (await p.locator('.proof-lines li button+button').count()) === 0 &&
          (await p.locator('.proof-lines li button').count()) > 0,
        'merge available',
      );
      await p.locator('.proof-lines li button').first().tap();
      await p.locator('.proof-crop canvas').waitFor({ state: 'visible' });
      check(before === (await area.inputValue()) && (await width()), 'modified');
      if ((await button.innerText()).includes('夹注')) {
        await p.locator('.proof-lines').scrollIntoViewIfNeeded();
        await shot('between');
      }
      await button.tap();
    }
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
    const e = await photo('output/data124/nested.png', 'formula');
    out.choices = await p.locator('.ink-choices button').count();
    check(out.choices === 4 && !(await e.inputValue()), 'choices');
    await p.locator('.ink-choices').scrollIntoViewIfNeeded();
    await shot('choices');
    await p.locator('.ink-choices button').last().tap();
    out.picked = await e.inputValue();
    check(
      out.picked.includes('\\mu_{G}') &&
        out.picked.includes('pmatrix') &&
        (await b('确认插入').isEnabled()) &&
        (await width()),
      'choice changed draft',
    );
    await b('确认插入').tap();
    check((await q.inputValue()) === out.picked, 'insert choice');
    await q.fill('');
    const frag = await photo('output/data124/partial.png', 'formula');
    check(!(await frag.inputValue()), 'unexpected insertion');
    check((await p.locator('.review-edge [aria-pressed="true"]').count()) === 0, 'guessed missing ink');
    check(await b('编辑已读片段').isDisabled(), 'unconfirmed prefix');
    await b('补负号').tap();
    check(await b('编辑已读片段').isDisabled(), 'unconfirmed subscript');
    await p.getByRole('group', { name: '原稿下标' }).getByText('6', { exact: true }).tap();
    check(
      !(await frag.inputValue()) && (await b('确认插入').isDisabled()) && (await width()),
      'manual check changed draft',
    );
    await p.locator('.review-edge').scrollIntoViewIfNeeded();
    const highlighted = await p
      .locator('.review-edge [aria-pressed="true"]')
      .evaluateAll((items) =>
        items.map((el) => [getComputedStyle(el).color, getComputedStyle(el).backgroundColor]),
      );
    check(
      highlighted.length === 2 && highlighted.every(([fg, bg]) => fg === 'rgb(255, 255, 255)' && bg !== fg),
      'hidden choice',
    );
    await shot('edge');
    await b('编辑已读片段').tap();
    out.partial = await frag.inputValue();
    check(out.partial === '-|I|>I_{6}', 'fragment');
    await b('插入 γ').tap();
    check((await frag.inputValue()).includes('gamma'), 'Greek');
    await frag.fill('\\theta');
    await frag.selectText();
    await b('插入尖帽').tap();
    check((await frag.inputValue()) === '\\hat{\\theta}', 'selection lost');
    await frag.fill('x');
    await frag.selectText();
    await b('插入分式').tap();
    await p.waitForFunction(() => document.activeElement?.selectionStart === 9);
    await b('插入根号').tap();
    out.edit = await frag.inputValue();
    check(out.edit === '\\frac{x}{\\sqrt{}}' && (await width()), 'nested edit');
    check(await b('确认插入').isDisabled(), 'empty radical');
    await frag.fill('\\frac{x}{\\sqrt{t}}');
    check(await b('确认插入').isEnabled(), 'completed radical');
    await shot('editing');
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
