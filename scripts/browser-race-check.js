async (page) => {
  await page.reload();
  await page.getByRole('button', {name: '开始一次练习', exact: true}).waitFor();
  await page.getByRole('button', {name: '开始一次练习', exact: true}).click();
  await page.getByRole('textbox', {name: '第 1 步', exact: true}).fill('det(A)=5');
  let release;
  let observed;
  const held = new Promise(resolve => { release = resolve; });
  const started = new Promise(resolve => { observed = resolve; });
  await page.route('**/api/sessions', async route => {
    if (route.request().method() !== 'POST') return route.continue();
    const response = await route.fetch();
    observed();
    await held;
    await route.fulfill({ response });
  });
  await page.getByRole('button', {name: '找到我的卡点', exact: true}).click();
  await page.getByRole('button', {name: '学习概览', exact: true}).click();
  try {
    await started;
    await page.getByRole('button',{name:'练习题库',exact:true}).click();
    await page.locator('.exercise-tile').filter({hasText:'矩阵乘法可以交换吗'}).getByRole('button',{name:'开始推导'}).click();
    await page.getByRole('dialog').getByRole('button',{name:'确认',exact:true}).click({timeout:4000});
    await page.getByLabel('选择练习题目').waitFor();
  } finally { release(); }
  await page.locator('.activity-pill').waitFor({state:'hidden', timeout:15000});
  const result = {
    selected: await page.getByRole('combobox', {name:'选择练习题目'}).inputValue(),
    step: await page.getByRole('textbox', {name:'第 1 步', exact:true}).inputValue(),
  };
  result.passed = result.selected === 'product-01' && result.step === '';
  await page.unroute('**/api/sessions');
  return result;
}
