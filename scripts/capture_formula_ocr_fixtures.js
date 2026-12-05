// Playwright CLI run-code --filename scripts/capture_formula_ocr_fixtures.js
async (page) => {
  await page.goto('http://127.0.0.1:8788/output/formula-ocr/fixtures.html');
  await page.evaluate(() => document.fonts.ready);
  const ids = await page.locator('.formula').evaluateAll(elements => elements.map(e => e.id));
  for (const id of ids) {
    await page.locator('#' + id).screenshot({ path: 'output/formula-ocr/' + id + '.png' });
  }
  return { count: ids.length };
}
