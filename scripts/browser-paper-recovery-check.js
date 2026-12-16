async (page,base='http://127.0.0.1:18717/')=>{
  const state=await page.context().storageState();
  if(page.url()!=='about:blank'||state.origins.length||state.cookies.length)throw Error('A fresh browser context is required');
  const endpoint=new URL('api/',base).href;
  const account=page.waitForResponse(r=>r.url()===endpoint+'auth/guest'&&r.ok()&&r.request().method()==='POST');
  const errors=[];
  page.setDefaultTimeout(9600);
  page.on('pageerror',e=>errors.push(e.name));
  await page.emulateMedia({reducedMotion:'reduce'});
  const button=name=>page.getByRole('button',{name,exact:true});
  const click=async name=>button(name).click();
  const dialog=page.locator('.paper-dialog');
  const input=name=>dialog.getByRole('textbox',{name,exact:true});
  const check=(x,why)=>{if(!x)throw Error(why)};
  const waitFor=async selector=>page.locator(selector).first().waitFor();
  const shots=[];
  const snap=async name=>{
    await page.waitForTimeout(200);
    const shape=await page.evaluate(()=>{
      const scope=document.querySelector('.paper-dialog[open] .paper-frame')||document.documentElement;
      return {width:scope.scrollWidth,overflow:scope.scrollWidth-scope.clientWidth,
        errors:document.querySelectorAll('.katex-error').length,
        hidden:[...scope.querySelectorAll('.paper-question,.paper-input,.answer-card,.paper-review,.paper-bottom,.paper-progress,.report-summary,.exam-blueprint,.assessment-tile')].filter(e=>e.clientWidth>0&&e.scrollWidth>e.clientWidth+2).map(e=>e.className)};
    });
    check(!shape.errors&&!shape.hidden.length&&shape.overflow<=1,'overflow '+name+' '+JSON.stringify(shape));
    await page.screenshot({path:'output/playwright/116-'+name+'.png',animations:'disabled'});
    shots.push(name);
  };
  const openLIB=async()=>{await button('开始一次练习').waitFor();await click('手机导航：题库');await waitFor('.practice-switch');};
  const mocks=async()=>{await page.locator('.practice-switch button').last().click();await waitFor('.assessment-list .assessment-tile');};
  const jump=async i=>{await click('答题卡');await page.locator('.paper-number-grid button').nth(i-1).click();};
  await page.setViewportSize({width:390,height:844});await page.goto(base);
  const {user}=await (await account).json();
  if(!user?.guest)throw Error('Use a disposable QA guest');
  try{
  await openLIB();await mocks();await click('开始 A 卷');await waitFor('.paper-choices');
  await jump(13);
  const fields=dialog.locator('.paper-part input');
  await fields.nth(0).fill('8');
  const before=await fields.nth(1).evaluate(el=>el.offsetTop);
  await fields.nth(0).press('Enter');
  check(await fields.nth(1).evaluate(el=>el===document.activeElement),'enter not on next input');
  const after=await fields.nth(1).evaluate(el=>el.offsetTop);
  check(before===after,'key bar moved');
  await dialog.locator('fieldset.paper-part').nth(1).getByRole('button',{name:'插入 −'}).click();
  check(await fields.nth(1).inputValue()==='-'&&await fields.nth(0).inputValue()==='8','wrong math key target');
  await fields.nth(1).press('5');
  await fields.nth(1).press('Enter');
  await fields.nth(2).fill('19');
  await jump(18);
  const copy=dialog.locator('.process-copy textarea');
  await copy.fill('我先说明必要性。');
  await page.route(endpoint+'uploads/*/recognize',route=>route.fulfill({json:{id:'qa-ocr'}}));
  await page.route(endpoint+'jobs/qa-ocr',route=>route.fulfill({json:{status:'done',result:{text:'x=1',steps:['x=1'],lines:[]}}}));
  await click('手写');const cn=dialog.getByLabel('手写草稿画布');
  await cn.scrollIntoViewIfNeeded();const pos=await cn.boundingBox();
  await page.mouse.move(pos.x+46,pos.y+57);await page.mouse.down();await page.mouse.move(pos.x+143,pos.y+79,{steps:8});await page.mouse.up();
  await click('拍照');await button('撤销').waitFor();
  check(await button('撤销').isEnabled(),'ink lost on switch');
  await click('上一题');await click('回去核对');
  await click('保存草稿并识别');
  const preview=dialog.locator('.paper-preview textarea');
  await preview.waitFor();await page.waitForFunction(()=>document.querySelector('.paper-preview textarea')?.value==='x=1');
  await preview.fill('取任意非零向量 x。');
  await click('重新识别选区');await click('保留修改');
  await click('继续手写');await click('保留修改');
  await click('放弃图片');await click('保留修改');
  check(await preview.inputValue()==='取任意非零向量 x。','lost manual corrections');
  await click('确认并追加');
  check(await copy.inputValue()==='我先说明必要性。\n取任意非零向量 x。','replaced essay with OCR');
  await click('拍照');
  await dialog.locator('input[type=file]').setInputFiles('evaluation/formula-ocr/images/plain-det-clean.png');
  await page.waitForFunction(()=>document.querySelector('.paper-preview textarea')?.value==='x=1');
  await click('交卷');await click('确认交卷');await click('回去核对');
  await click('放弃图片');
  check((await copy.inputValue()).startsWith('我先说明'),'discard cleared answer');
  await click('保存退出');await dialog.waitFor({state:'hidden'});
  await click('继续 A 卷');await copy.waitFor();
  const other=await page.evaluate(async endpoint=>{
    const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
    const {active}=await (await fetch(endpoint+'assessments',{headers})).json();
    const path=endpoint+'assessments/'+active[0].id;
    const r=await (await fetch(path,{headers})).json();
    return await (await fetch(path,{headers,method:'PUT',body:JSON.stringify({version:r.version,answers:{...r.answers,17:{work:'另一页已提交。'}},submit:true})})).json();
  },endpoint);
  check(other.report.earned===10,'three parts');
  await copy.fill('本页推理仍然保留。');await click('读取最新版本');
  await waitFor('.report-summary');
  await dialog.locator('.paper-copy summary').click();
  check((await dialog.locator('.paper-copy textarea').inputValue()).includes('本页推理仍然保留。'),'lost local draft');
  await click('清除本页副本');await dialog.locator('.paper-copy').waitFor({state:'detached'});
  await jump(18);
  check((await dialog.locator('.paper-review').innerText()).includes('另一页已提交。'),'overwrote report');
  check(!errors.length,errors.join(','));
  return {stableKeys:true,confirmedInk:true,photoDiscard:true,conflictBackup:true,score:other.report.earned};
  } finally {
    const cleaned=await page.evaluate(async({endpoint,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const owner=await (await fetch(endpoint+'me',{headers})).json();
      if(owner.id!==id||!owner.guest)return false;
      const deleted=await fetch(endpoint+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})});
      if(deleted.ok)localStorage.removeItem('stuck-coach-token');
      return deleted.ok;
    },{endpoint,id:user.id});
    check(cleaned,'QA guest cleanup failed');
  }
}
