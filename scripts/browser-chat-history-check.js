async (page, base = 'http://127.0.0.1:8869/') => {
  if (!['localhost', '127.0.0.1'].includes(new URL(base).hostname)) throw Error('Use local service only');
  const c = await page
    .context()
    .browser()
    .newContext({ viewport: { width: 390, height: 830 }, isMobile: true, hasTouch: true });
  const p = await c.newPage();
  const b = (name) => p.getByRole('button', { name, exact: true });
  const q = p.getByLabel('输入你的问题'),
    preview = p.getByLabel('核对识别内容', { exact: true });
  const check = (ok, msg) => {
    if (!ok) throw Error(msg);
  };
  const shot = (name) => p.screenshot({ path: 'output/playwright/chat119-' + name + '.png' });
  const requests = [],
    errors = [],
    result = {};
  let uploads = 0,
    stage = 'boot';
  p.on('pageerror', (e) => errors.push(e.message.slice(0, 80)));
  p.on('request', (r) => {
    if (r.url() === base + 'api/uploads' && r.method() === 'POST') uploads++;
  });
  p.setDefaultTimeout(10000);
  await p.route('**/api/ai-chat', (r) => {
    const options = {
      available: true,
      provider: 'UniPortAI',
      model: 'deepseek-v4-flash',
      remaining: 17,
      daily_limit: 20,
    };
    if (r.request().method() === 'GET') return r.fulfill({ json: options });
    requests.push(r.request().postDataJSON());
    return r.fulfill({ json: { ...options, answer: '回复 ' + requests.length + '。\\(x^2+1\\)' } });
  });
  const open = async () => {
    await b('打开 AI 答疑').tap();
    await p.locator('.chat-top small').filter({ hasText: 'DeepSeek' }).waitFor({ state: 'attached' });
  };
  const hide = () => b('收起 AI 答疑').tap();
  async function send(text, confirm = true) {
    if (text) await q.fill(text);
    const next = requests.length + 1;
    await b('发送问题').tap();
    if (confirm) await b('确认发送').tap();
    await p
      .locator('.chat-reply')
      .filter({ hasText: '回复 ' + next + '。' })
      .waitFor();
  }
  const reload = async () => {
    await p.reload();
    await open();
  };
  try {
    await p.goto(base);
    await open();
    await shot('first');
    stage = 'restore';
    await send('如何求秩？');
    await q.fill('还可用什么方法？');
    await reload();
    check((await q.inputValue()) === '还可用什么方法？' && requests.length === 1, 'draft or auto-post');
    await send(null);
    check(requests[1].history[0].question === '如何求秩？', 'missing history');
    await hide();
    await b('开始一次练习').tap();
    const step = p.locator('#work-step-0');
    await step.fill('det(A)=2*4+3*1');
    await step.blur();
    await open();
    await send('我这个步骤对吗？');
    check(requests[2].context.steps[0] === 'det(A)=2*4+3*1', 'missing step');
    await reload();
    stage = 'snapshot';
    await p.locator('.chat-scope').filter({ hasText: '历史题' }).waitFor();
    await shot('restored');
    await send('上一行为什么？');
    check(
      requests[3].context.steps[0] === requests[2].context.steps[0] && requests[3].history.length === 1,
      'lost context',
    );
    await b('新对话').tap();
    await b('保留并新建').tap();
    stage = 'photo';
    await q.fill('这个矩阵有什么特点？');
    const pick = async (name, camera) => {
      const [fc] = await Promise.all([p.waitForEvent('filechooser'), b(name).tap()]);
      check(
        (await p.locator('input[aria-label="答疑图片"]').getAttribute('capture')) ===
          (camera ? 'environment' : null),
        'camera vs album',
      );
      await fc.setFiles('evaluation/formula-ocr/images/structure-fractions-clean.png');
    };
    await pick('拍照提问', true);
    await p.locator('.chat-capture img').waitFor();
    check(uploads === 0, 'early upload');
    await b('返回提问').last().tap();
    await pick('从相册提问', false);
    await p.locator('.chat-capture img').waitFor();
    await shot('photo');
    await b('识别公式').tap();
    await hide();
    await open();
    await preview.waitFor({ timeout: 150000 });
    const answer = await preview.inputValue();
    result.photo = answer;
    await shot('scanned');
    check(
      requests.length === 4 && uploads === 1 && answer.includes('frac') && answer.includes('pmatrix'),
      'photo OCR or premature send',
    );
    await preview.fill('A=diag(1/2,3/4)');
    await b('确认插入').tap();
    check((await q.inputValue()) === '这个矩阵有什么特点？\nA=diag(1/2,3/4)', 'append clobbered question');
    await send(null);
    check(
      !requests[4].context &&
        requests[4].history.length === 0 &&
        requests[4].question.endsWith('A=diag(1/2,3/4)'),
      'edited only',
    );
    stage = 'ink';
    await b('手写公式提问').tap();
    const canvas = p.locator('.chat-capture canvas');
    const rect = await canvas.boundingBox();
    const lines = [
      [
        [16, 43],
        [19, 40],
        [22, 36],
        [22, 63],
      ],
      [
        [34, 50],
        [49, 50],
      ],
      [
        [41, 40],
        [41, 60],
      ],
      [
        [61, 43],
        [65, 40],
        [68, 36],
        [68, 63],
      ],
    ];
    for (const line of lines) {
      let down = false;
      for (const [x, y] of line) {
        await p.mouse.move(rect.x + (x * rect.width) / 85, rect.y + (y * rect.height) / 100, {
          steps: down ? 8 : 1,
        });
        if (!down) {
          await p.mouse.down();
          down = true;
        }
      }
      await p.mouse.up();
    }
    await shot('ink');
    await hide();
    await open();
    check(await b('撤销').isEnabled(), 'lost strokes while minimized');
    await b('识别公式').tap();
    await preview.waitFor({ timeout: 150000 });
    result.ink = await preview.inputValue();
    await shot('ink-ocr');
    check(result.ink === '1+1' && uploads === 1 && requests.length === 5, 'local ink / unexpected POST');
    await b('改用本站识别整图').tap();
    await preview.waitFor({ timeout: 150000 });
    check(uploads === 2 && requests.length === 5, 'server OCR');
    if ((await preview.inputValue()) !== '1+1') {
      await p.locator('.chat-alts summary').tap();
      await p.getByRole('button', { name: /采用本机笔画候选/ }).tap();
    }
    check((await preview.inputValue()) === '1+1', 'recover stroke result');
    await b('确认插入').tap();
    await send(null);
    check(requests[5].history.length === 1 && requests[5].question === '1+1', 'ink context');
    stage = 'math-display';
    const raw = '计算行列式\n' + result.photo;
    await reload();
    await q.fill(raw);
    await b('发送问题').tap();
    await p.locator('.chat-quote .chat-question-line .katex').first().waitFor();
    await p.getByText('核对发送原文', { exact: true }).first().tap();
    check((await p.locator('.chat-verbatim p').first().textContent()) === raw, 'preview mismatch');
    await b('确认发送').tap();
    await p.locator('.chat-question .katex').last().waitFor();
    await shot('typeset');
    check(requests[6].question === raw, 'changed OCR data');
    await reload();
    await p.locator('.chat-question .katex').last().waitFor();
    stage = 'shelf';
    await b('历史对话').tap();
    await shot('shelf');
    const rows = p.locator('.chat-resume');
    check((await rows.count()) === 3, 'history count');
    const search = p.getByLabel('搜索历史对话');
    await search.fill('秩');
    check((await rows.count()) === 1, 'search');
    await rows.first().tap();
    await send('再举例');
    check(
      requests[7].history.length === 2 &&
        requests[7].history[0].question === '如何求秩？' &&
        !requests[7].context,
      'wrong history',
    );
    await b('历史对话').tap();
    await p.locator('.chat-record button[aria-label^="删除对话"]').first().tap();
    await b('确认删除').tap();
    check((await rows.count()) === 2, 'delete failed');
    await b('清空全部').tap();
    await b('确认清空').tap();
    await reload();
    check(!(await p.locator('.chat-reply').count()) && (await q.inputValue()) === '', 'clear failed');
    check(
      await p.evaluate(() => Object.keys(localStorage).every((k) => !k.includes('ai-chat-v1:'))),
      'stale local history',
    );
    check(errors.length === 0, errors.join('|'));
    return { stage: 'ok', requests: requests.length, uploads, ...result };
  } catch (e) {
    await shot('combo-error');
    throw Error(JSON.stringify({ stage, errors, uploads, result, err: e.message.slice(0, 270) }));
  } finally {
    await c.close();
  }
};
