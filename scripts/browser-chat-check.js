async (page, base = 'http://127.0.0.1:8868/') => {
  if (!['127.0.0.1', 'localhost'].includes(new URL(base).hostname)) throw Error('Local test only');
  const c = await page
    .context()
    .browser()
    .newContext({ viewport: { width: 390, height: 830 } });
  const p = await c.newPage();
  const b = (name) => p.getByRole('button', { name, exact: true });
  const input = p.getByLabel('输入你的问题');
  const shot = (name) => p.screenshot({ path: 'output/playwright/chat118-' + name + '.png' });
  const expect = (value, msg) => {
    if (!value) throw Error(msg);
  };
  const errors = [],
    posts = [];
  let fail = false;
  const status = {
    provider: 'UniPortAI',
    model: 'deepseek-v4-flash',
    available: true,
    remaining: 20,
    daily_limit: 20,
  };
  const launch = async () => {
    await b('打开 AI 答疑').click();
    await p.locator('.chat-top small').filter({ hasText: 'DeepSeek' }).waitFor();
  };
  const hide = async () => b('收起 AI 答疑').click();
  p.setDefaultTimeout(5000);
  p.on('pageerror', (e) => errors.push(e.message.slice(0, 60)));
  await p.route('**/api/ai-chat', async (r) => {
    if (r.request().method() === 'GET') return r.fulfill({ json: status });
    posts.push(r.request().postDataJSON());
    status.remaining--;
    await p.waitForTimeout(300);
    if (fail) return r.fulfill({ status: 502, json: { detail: '稍后再试。' } });
    const answer =
      '第 ' +
      posts.length +
      ' 次回复。**先看符号**，比较 $ad$ 和 $bc$。\n\\[\\det(A) = ad-bc\\]\n接下来，请把两个乘积分别写出来。';
    return r.fulfill({ json: { ...status, answer } });
  });
  const send = async (text, consent) => {
    await input.fill(text);
    await b('发送问题').click();
    if (consent) await b('确认发送').click();
  };
  const responded = async (n) =>
    p
      .getByText('第 ' + n + ' 次回复。', { exact: false })
      .last()
      .waitFor();
  try {
    await p.goto(base);
    await launch();
    await input.fill('问一个概念');
    await b('发送问题').click();
    expect(posts.length === 0, 'no requests until consent');
    await b('返回修改').click();
    await send('行列式怎么理解？', true);
    await hide();
    await p.locator('.chat-fab i.chat-dot').waitFor();
    await launch();
    await responded(1);
    expect(!posts[0].context && !posts[0].history.length, 'free chat must be clean');
    await send('举个例子', false);
    await responded(2);
    expect(posts[1].history.length === 1, 'missing follow-up');
    await b('新对话').click();
    await b('清空并新建').click();
    await hide();
    await b('开始一次练习').click();
    const step = p.locator('#work-step-0');
    await step.fill('det(A)=2*4+3*1');
    await launch();
    await shot('start');
    await b('帮我检查哪一步最先出错').click();
    await b('发送问题').click();
    await shot('consent');
    await b('确认发送').click();
    await responded(3);
    expect(posts[2].context.steps[0] === 'det(A)=2*4+3*1' && posts[2].history.length === 0, 'context');
    await p.locator('.chat-reply .katex').first().waitFor();
    await shot('reply');
    await hide();
    await step.fill('det(A)=8-3');
    await launch();
    await send('这次呢？', true);
    await responded(4);
    expect(posts[3].context.steps[0] === 'det(A)=8-3' && posts[3].history.length === 1, 'draft updated');
    await b('只带题目').click();
    await send('说说这题', true);
    await responded(5);
    expect(!posts[4].context.steps.length && !posts[4].history.length, 'no steps selected');
    await b('自由提问').click();
    await send('测试自由问', true);
    await responded(6);
    expect(!posts[5].context && !posts[5].history.length, 'free and context mixed');
    await b('题目和步骤').click();
    fail = true;
    await send('测试超时', false);
    await p.getByRole('alert').filter({ hasText: '已保留问题' }).waitFor();
    expect((await input.inputValue()) === '测试超时', 'lost question');
    fail = false;
    await b('重新发送问题').click();
    await responded(8);
    expect(posts[7].history.length === 2, 'failed query in chat context');
    const checks = [];
    for (const [width, height] of [
      [320, 640],
      [360, 390],
      [390, 830],
      [1280, 820],
    ]) {
      await p.setViewportSize({ width, height });
      await p.waitForTimeout(140);
      const result = await p.evaluate(() => {
        const box = document.querySelector('.tutor-window'),
          f = box.querySelector('textarea');
        return {
          width: innerWidth,
          height: innerHeight,
          overflow: box.scrollWidth - box.clientWidth,
          bottom: Math.round(f.getBoundingClientRect().bottom),
          body: box.querySelector('.chat-body').clientHeight,
        };
      });
      checks.push(result);
      expect(result.overflow === 0 && result.bottom <= height && result.body > 30, JSON.stringify(result));
      if (height === 390 || width === 1280) await shot('width' + width);
    }
    await p.keyboard.press('Escape');
    expect((await step.inputValue()) === 'det(A)=8-3', 'practice draft lost');
    await p.getByLabel('选择练习题目').selectOption('det-04');
    await b('确认').click();
    await launch();
    expect((await p.locator('.chat-reply').count()) === 0, 'cross-exercise reply');
    await send('教我看题目', true);
    await responded(9);
    await hide();
    await step.fill('det(A)=12');
    await launch();
    await send('这步对吗？', true);
    await responded(10);
    expect(
      posts[9].context.steps[0] === 'det(A)=12' && posts[9].history[0]?.question === '教我看题目',
      'did not carry the first question forward',
    );
    await b('新对话').click();
    await b('清空并新建').click();
    await send('新问题', true);
    await responded(11);
    expect(!posts[10].history.length, 'previous context reappeared after clearing');
    await hide();
    await p.setViewportSize({ width: 390, height: 830 });
    const fab = b('打开 AI 答疑');
    const before = await fab.boundingBox();
    await p.mouse.move(before.x + 17, before.y + 18);
    await p.mouse.down();
    await p.mouse.move(40, 250, { steps: 12 });
    await p.mouse.up();
    const after = await fab.boundingBox();
    expect(after && after.x < 55 && after.y < 305, 'could not reposition the chat button');
    await launch();
    await hide();
    expect(errors.length === 0, errors.join('/'));
    const examCheck = async (page) => {
      const p = await page
        .context()
        .browser()
        .newPage({ viewport: { width: 360, height: 755 } });
      p.setDefaultTimeout(5500);
      const b = (name) => p.getByRole('button', { name, exact: true });
      const snap = (name) => p.screenshot({ path: 'output/playwright/chat118-' + name + '.png' });
      try {
        await p.goto(base);
        await b('手机导航：题库').click();
        await p
          .getByRole('button', { name: /综合提高/ })
          .first()
          .click();
        await p.locator('.assessment-tile footer button').first().click();
        await p.locator('.paper-dialog[open]').waitFor();
        await snap('inDrill');
        await p.locator('.paper-dialog .chat-fab').click();
        await p.locator('.chat-scope').click();
        await snap('drillPreview');
        await p.keyboard.press('Escape');
        const stayed = await p.locator('.paper-dialog[open]').isVisible();
        await b('保存退出').click();
        await p
          .getByRole('button', { name: /模拟卷.*套/ })
          .first()
          .click();
        await p.locator('.assessment-tile footer button').first().click();
        await p.locator('.paper-dialog[open]').waitFor();
        const mockButtons = await p.getByRole('button', { name: '打开 AI 答疑' }).count();
        await snap('mock');
        return { stayed, mockButtons };
      } catch (e) {
        await snap('problem');
        return {
          error: e.message.slice(0, 240),
          actions: (await p.getByRole('button').allTextContents()).slice(0, 16),
        };
      } finally {
        await p.close();
      }
    };
    const exam = await examCheck(page);
    expect(exam.stayed && !exam.mockButtons, JSON.stringify(exam));
    return { messages: posts.length, checks, errors, exam };
  } catch (e) {
    await shot('fault');
    throw e;
  } finally {
    await c.close();
  }
};
