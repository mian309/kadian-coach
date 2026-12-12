async (page) => {
  await page.reload();
  await page.getByRole('button',{name:'开始一次练习',exact:true}).click();
  let release, observed;
  const gate=new Promise(resolve=>{release=resolve});
  const started=new Promise(resolve=>{observed=resolve});
  await page.route('**/api/jobs/*',async route=>{
    const response=await route.fetch();
    observed();
    await gate;
    await route.fulfill({response});
  });
  await page.locator('input[type=file]').setInputFiles('evaluation/formula-ocr/images/plain-det-clean.png');
  await started;
  await page.getByRole('button',{name:'学习概览',exact:true}).click();
  try {
    await page.getByRole('button',{name:'练习题库',exact:true}).click();
    await page.locator('.exercise-tile').filter({hasText:'矩阵乘法可以交换吗'}).getByRole('button',{name:'开始推导'}).click();
    await page.getByRole('dialog').getByRole('button',{name:'确认',exact:true}).click({timeout:4000});
    await page.getByLabel('选择练习题目').waitFor();
  } finally { release(); }
  await page.locator('.activity-pill').waitFor({state:'hidden',timeout:15000});
  const result={
    selected:await page.getByRole('combobox',{name:'选择练习题目'}).inputValue(),
    step:await page.getByRole('textbox',{name:'第 1 步',exact:true}).inputValue(),
    oldImageCount:await page.getByRole('img',{name:'本次练习原稿，可拖动选择识别区域'}).count(),
  };
  await page.unroute('**/api/jobs/*');
  return {...result,passed:result.selected==='product-01'&&result.step===''&&result.oldImageCount===0};
}
