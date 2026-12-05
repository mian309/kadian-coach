// Run against an isolated local app with real OCR dependencies/models installed.
// playwright-cli run-code --filename scripts/browser-formula-structure-check.js
async (page) => {
  await page.reload();
  await page.getByRole('button', { name: '卡点诊断', exact: true }).click();
  const requests = [];
  const track = request => {
    if (request.method() === 'POST' && /\/uploads\/[^/]+\/recognize$/.test(request.url()))
      requests.push(request.postDataJSON());
  };
  page.on('request', track);
  const input = page.locator('input[type="file"][accept="image/png,image/jpeg,image/webp"]');
  const reread = page.getByRole('button', { name: '重新识别选区', exact: true });
  const results = [];
  try {
    await input.setInputFiles('evaluation/formula-ocr/images/structure-aug4-clean.png');
    await reread.waitFor({ state: 'visible', timeout: 60000 });
    await page.getByRole('combobox', { name: '识别方式' }).selectOption('formula');
    const samples = [
      ['structure-aug4-clean', String.raw`\left[\begin{array}{ccc|c}1&0&-2&5\\0&1&3&-4\end{array}\right]`],
      ['structure-system3-clean', String.raw`\begin{cases}x_{1}+2x_{2}-x_{3}=4\\2x_{1}-x_{2}+3x_{3}=5\\x_{1}+x_{2}+x_{3}=6\end{cases}`],
      ['plain-det-clean', String.raw`\det(A)=2\ast4-3\ast1`],
      ['holdout-quadratic-clean', String.raw`f(x)=2x_{1}^{2}+4x_{1}x_{2}-x_{2}^{2}`],
      ['structure-symbolic-clean', String.raw`\begin{pmatrix}a&b\\c&d\end{pmatrix}`],
      ['structure-fractions-clean', String.raw`\begin{pmatrix}\frac{1}{2}&0\\0&\frac{3}{4}\end{pmatrix}`],
      ['structure-two-matrices-clean', String.raw`\begin{pmatrix}1&2\\3&4\end{pmatrix}\begin{pmatrix}5&6\\7&8\end{pmatrix}`],
      ['structure-rect-tiny', String.raw`C=\begin{pmatrix}7&-4&2\\0&8&-3\end{pmatrix}`],
      ['complex-letters-case-clean', String.raw`\begin{pmatrix}A&a\\C&c\end{pmatrix}`],
      ['complex-letters-indexed-small', String.raw`\begin{pmatrix}a_{11}&a_{12}\\a_{21}&a_{22}\end{pmatrix}`],
      ['complex-fraction-full-small', String.raw`\begin{pmatrix}\frac{1}{3}&\frac{2}{5}\\\frac{3}{7}&\frac{4}{9}\end{pmatrix}`],
      ['complex-fraction-nested-clean', String.raw`\begin{pmatrix}\frac{1}{\frac{2}{3}}&0\\0&1\end{pmatrix}`],
      ['complex-fraction-power-small', String.raw`\begin{pmatrix}\frac{2^{3}}{4}&0\\0&1\end{pmatrix}`],
      ['complex-product-plus-small', String.raw`\begin{pmatrix}1&2\\3&4\end{pmatrix}+\begin{pmatrix}5&6\\7&8\end{pmatrix}`],
      ['complex-letters-case-small', String.raw`\begin{pmatrix}A&a\\C&c\end{pmatrix}`],
      ['complex-letters-other-small', String.raw`\begin{bmatrix}e&f\\g&h\end{bmatrix}`],
      ['complex-fraction-nested-small', String.raw`\begin{pmatrix}\frac{1}{\frac{2}{3}}&0\\0&1\end{pmatrix}`],
      ['complex-quadratic-negative-small', String.raw`h(x)=-x_{1}^{2}+6x_{1}x_{2}+4x_{2}^{2}`],
      ['complex-quadratic-short-small', String.raw`f(x)=x_{1}^{2}+x_{2}^{2}`],
      ['complex-polynomial-cubic-small', String.raw`f(x)=x_{1}^{3}+2x_{1}x_{2}-x_{2}^{2}`],
      ['complex-letters-ambiguous-clean', String.raw`\begin{pmatrix}O&0\\I&1\end{pmatrix}`],
      ['complex-letters-ambiguous-small', String.raw`\begin{pmatrix}O&0\\I&1\end{pmatrix}`],
      ['complex-quadratic-y-tiny', String.raw`g(y)=3y_{1}^{2}-5y_{1}y_{2}+2y_{2}^{2}`],
      ['complex-polynomial-fraction-small', String.raw`f(x)=\frac{x_{1}^{2}}{2}+x_{2}^{2}`],
    ];
    for (const [index, [file, expected]] of samples.entries()) {
      // Consecutive images can have identical text. Wait for THIS job, not the
      // previous textarea value, before uploading the next image.
      const started = page.waitForResponse(response => response.request().method() === 'POST' && /\/uploads\/[^/]+\/recognize$/.test(response.url()), { timeout: 60000 });
      const finished = page.waitForResponse(async response => {
        if (response.request().method() !== 'GET' || !/\/jobs\/[^/]+$/.test(response.url())) return false;
        const job = await (await started).json();
        if (!response.url().endsWith('/jobs/' + job.id)) return false;
        return ['done', 'failed'].includes((await response.json()).status);
      }, { timeout: 60000 });
      if (index) await input.setInputFiles('evaluation/formula-ocr/images/' + file + '.png');
      else await reread.click();
      const [, completion] = await Promise.all([started, finished]);
      const job = await completion.json();
      if (job.status !== 'done' || job.result.text !== expected)
        throw Error('Formula job failed or returned unexpected text: ' + file + ' ' + JSON.stringify(job));
      await page.waitForFunction(expected => Array.from(document.querySelectorAll('textarea')).some(t => t.value === expected), expected, { timeout: 60000 });
      await page.waitForFunction(() => Array.from(document.querySelectorAll('button')).some(b => b.textContent === '重新识别选区' && !b.disabled), null, { timeout: 60000 });
      const text = await page.getByRole('textbox', { name: '第 1 步', exact: true }).inputValue();
      const confirmed = await page.getByRole('checkbox', { name: '我已对照原稿检查，并修改了识别错误。' }).isChecked();
      const gated = await page.getByRole('button', { name: '找到我的卡点' }).isDisabled();
      if (text !== expected || confirmed || !gated || requests.at(-1)?.mode !== 'formula')
        throw Error('Formula upload/result/review gate failed: ' + file);
      results.push({ file, text, confirmed, gated, mode: requests.at(-1).mode });
    }
    return { passed: true, results };
  } finally {
    page.off('request', track);
  }
}
