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
  await page.locator('input[type=file]').setInputFiles('D:/软件比赛/卡点教练/output/ocr-printed-fixture.png');
  await started;
  await page.getByRole('button',{name:'学习概览',exact:true}).click();
  await page.getByRole('button',{name:/02 矩阵乘法/}).click();
  release();
  await page.locator('.activity-pill').waitFor({state:'hidden',timeout:15000});
  const result={
    selected:await page.getByRole('combobox',{name:'选择练习题目'}).inputValue(),
    step:await page.getByRole('textbox',{name:'第 1 步',exact:true}).inputValue(),
    oldImageCount:await page.getByRole('img',{name:'本次练习原稿，可拖动选择识别区域'}).count(),
  };
  await page.unroute('**/api/jobs/*');
  return {...result,passed:result.selected==='product-01'&&result.step===''&&result.oldImageCount===0};
}
