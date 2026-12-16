// Playwright run-code in a fresh mobile context, against a real OCR installation.
// Uses only a new, disposable guest and synthetic images. The base URL may be passed by a harness.
async (page, base = 'http://127.0.0.1:8765/') => {
  const state = await page.context().storageState();
  if (page.url() !== 'about:blank' || state.origins.length || state.cookies.length)
    throw Error('A fresh browser context is required');
  const endpoint = new URL('api/', base).href;
  const account = page.waitForResponse(
    (r) => r.url() === endpoint + 'auth/guest' && r.ok() && r.request().method() === 'POST',
  );
  const button = (name) => page.getByRole('button', { name, exact: true });
  const click = async (name) => button(name).click();
  const check = (x, why) => {
    if (!x) throw Error(why);
  };
  const first = page.getByRole('textbox', { name: '第 1 步', exact: true });
  const mode = page.getByRole('combobox', { name: '识别方式' });
  const confirm = page.getByRole('checkbox', { name: /核对|检查/ });

  const errors = [],
    results = [];
  page.on('pageerror', (e) => errors.push(e.name));
  page.on('request', (r) => {
    if (r.method() === 'POST' && /(ai-review|sessions)$/.test(r.url())) errors.push('unexpected post');
  });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  page.setDefaultTimeout(25000);
  const recognize = async (perform, expected, cropped = false) => {
    const req = page.waitForRequest((r) => r.method() === 'POST' && r.url().endsWith('/recognize'));
    const finished = page.waitForResponse(
      async (r) =>
        r.url().startsWith(endpoint + 'jobs/') && ['done', 'failed'].includes((await r.json()).status),
      { timeout: 100000 },
    );
    await perform();
    const body = (await req).postDataJSON();
    check(body.mode === 'formula' && !!body.crop === cropped, 'incorrect recognition route');
    const job = await (await finished).json();
    check(job.status === 'done', job.error || 'not done');
    await page.waitForFunction(
      (v) => document.querySelector('#work-step-0')?.value === v,
      job.result.steps[0],
    );
    check(
      job.result.needs_confirmation &&
        !(await confirm.isChecked()) &&
        (await button('找到我的卡点').isDisabled()),
      'review gate',
    );
    if (expected) check(job.result.text === expected, 'unexpected formula ' + job.result.text);
    results.push({ text: job.result.text.slice(0, 140), cropped });
  };
  await page.goto(base);
  const { user } = await (await account).json();
  if (!user?.guest) throw Error('Use a disposable QA guest');
  try {
    await click('开始一次练习');
    await first.waitFor();
    await click('手写');
    await mode.selectOption('formula');
    const cn = page.getByLabel('手写草稿画布');
    await cn.scrollIntoViewIfNeeded();
    await page.waitForTimeout(350);
    const pos = await cn.boundingBox();
    const pen = async (points) => {
      const move = ([x, y]) =>
        page.mouse.move(pos.x + (x * pos.width) / 900, pos.y + (y * pos.height) / 600, { steps: 3 });
      await move(points[0]);
      await page.mouse.down();
      for (const p of points.slice(1)) await move(p);
      await page.mouse.up();
    };
    // Synthetic pen strokes through pointer input. Do not treat this as a handwriting benchmark.
    for (const path of [
      [
        [194, 279],
        [224, 245],
        [224, 351],
      ],
      [
        [190, 351],
        [255, 351],
      ],
      [
        [291, 301],
        [363, 301],
      ],
      [
        [327, 265],
        [327, 338],
      ],
      [
        [405, 279],
        [410, 263],
        [423, 251],
        [449, 250],
        [465, 259],
        [470, 278],
        [464, 292],
        [403, 350],
        [476, 350],
      ],
      [
        [509, 281],
        [585, 281],
      ],
      [
        [509, 320],
        [585, 320],
      ],
      [
        [625, 265],
        [638, 253],
        [661, 249],
        [683, 258],
        [685, 279],
        [671, 294],
        [646, 300],
        [671, 300],
        [686, 314],
        [685, 336],
        [670, 350],
        [644, 352],
        [624, 337],
      ],
    ])
      await pen(path);

    await recognize(() => click('保存草稿并识别'), '1+2=3');
    await page.locator('.ocr-typeset').scrollIntoViewIfNeeded();
    await click('继续手写');
    check(await button('撤销').isEnabled(), 'cannot restore ink');
    await click('清空画布');
    await click('拍照');
    const photo = page.locator('.answer-sheet input[type=file]');
    const pick = async () => {
      const event = page.waitForEvent('filechooser');
      await click('打开相机');
      const chooser = await event;
      check((await chooser.element().getAttribute('capture')) === 'environment', 'camera action');
      await chooser.setFiles('evaluation/formula-ocr/images/structure-fractions-clean.png');
    };
    await recognize(pick, String.raw`\begin{pmatrix}\frac{1}{2}&0\\0&\frac{3}{4}\end{pmatrix}`);
    await page.locator('.image-input').scrollIntoViewIfNeeded();
    await confirm.check();
    const area = page.locator('.crop-area img');
    await area.scrollIntoViewIfNeeded();
    await page.waitForTimeout(350);
    const r = await area.boundingBox();
    await page.mouse.move(r.x + r.width * 0.05, r.y + r.height * 0.05);
    await page.mouse.down();
    await page.mouse.move(r.x + r.width * 0.95, r.y + r.height * 0.95, { steps: 3 });
    await page.mouse.up();
    await page.locator('.crop-selection').waitFor();
    await recognize(() => click('重新识别选区'), results[1].text, true);
    await click('使用整图');
    await recognize(
      () => photo.setInputFiles('evaluation/formula-ocr/images/structure-aug4-clean.png'),
      String.raw`\left[\begin{array}{ccc|c}1&0&-2&5\\0&1&3&-4\end{array}\right]`,
    );
    await recognize(() => photo.setInputFiles('evaluation/formula-ocr/ink/ink-1.png'), '2+3=4');
    const review = page.getByRole('region', { name: '识别待核对' });
    for (const name of ['tiny-nested-missing-small', 'four-wide-zero-small', 'four-y-double-tiny']) {
      await photo.setInputFiles('evaluation/formula-ocr/images/' + name + '.png');
      await review.waitFor({ timeout: 90000 });
      check(!(await first.inputValue()) && await button('找到我的卡点').isDisabled(), 'automatic promotion');
      if (name.includes('missing')) {
        check((await review.innerText()).includes('内层') && !(await button('采用候选并编辑').count()),
          'invented denominator');
        await click('手动填写');
      } else {
        await review.locator('.katex').first().waitFor();
        check(!await review.locator('.katex-error').count(), 'review math rendering');
        check(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), 'review width');
        if (name.includes('zero')) {
          await first.fill('保留手动修改');
          check(!await review.count(), 'stale candidate');
          await first.fill('');
        } else {
          await click('采用候选并编辑');
          check(await first.inputValue() === 'g(y)=y_{11}^2+y_{12}^2', 'small index');
          check(!(await confirm.isChecked()) && await button('找到我的卡点').isDisabled(), 'missing review gate');
          await confirm.check();
          await first.fill('修改下标');
          check(!(await confirm.isChecked()), 'old confirmation');
        }
      }
      await review.waitFor({ state: 'hidden' });
    }
    check(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
      'mobile overflow',
    );
    check(!errors.length, errors.join(','));
    return { results, restoredInk: true, verifiedGate: true };
  } finally {
    const cleaned = await page.evaluate(
      async ({ endpoint, id }) => {
        const headers = {
          Authorization: 'Bearer ' + localStorage.getItem('stuck-coach-token'),
          'Content-Type': 'application/json',
        };
        const owner = await (await fetch(endpoint + 'me', { headers })).json();
        if (owner.id !== id || !owner.guest) return false;
        const deleted = await fetch(endpoint + 'account', {
          method: 'DELETE',
          headers,
          body: JSON.stringify({ account_id: id }),
        });
        if (deleted.ok) localStorage.removeItem('stuck-coach-token');
        return deleted.ok;
      },
      { endpoint, id: user.id },
    );
    check(cleaned, 'QA guest cleanup failed');
  }
};
