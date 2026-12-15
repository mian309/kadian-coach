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
  await openLIB();await snap('library');
  await page.locator('.practice-switch button').nth(1).click();
  await waitFor('.assessment-tile');
  check(await page.locator('.assessment-tile').count()===36,'drill bank');
  await click('考研提升');check(await page.locator('.assessment-tile').count()===12,'band');
  await snap('drills');
  await page.locator('.assessment-tile').filter({hasText:'两个平面的交与和'}).getByRole('button',{name:'开始挑战'}).click();
  await waitFor('.paper-controls');
  await snap('drill-open');
  for(const [i,v] of ['1','-2','-2','4','3'].entries()) await dialog.locator('input[type=text]').nth(i).fill(v);
  await click('提交并查看解析');
  await waitFor('.paper-review');await snap('drill-score');
  check(await dialog.locator('.paper-mark.correct').count()===3,'equivalent basis');
  await click('返回题库');
  await mocks();await snap('mock-list');
  await click('开始 A 卷');await waitFor('.paper-choices');await snap('mock-start');
  await dialog.locator('.paper-choices label').nth(3).click();await click('标记');
  await click('答题卡');await snap('card');await page.locator('.paper-number-grid button').nth(6).click();
  await input('D').fill('22/2');
  await jump(13);await input('C₁₃').fill('8');await input('C₃₃').fill('-5');await input('D').fill('20');
  await snap('mock-long');
  await click('保存退出');
  await dialog.waitFor({state:'hidden'});await page.reload();await openLIB();await mocks();
  await click('继续 A 卷');check(await input('D').inputValue()==='20','resume after reload');
  await jump(18);await dialog.locator('.process-copy textarea').fill('列向量无关说明 Ax=0 只有零解。正向与反向均用 xᵀAᵀAx=‖Ax‖²。');
  await snap('proof-input');await click('交卷');await snap('submit');await click('确认交卷');
  await waitFor('.report-summary');await snap('mock-graded');
  const scores=await dialog.locator('.report-scores').innerText();
  check(/12\s*\/\s*88/.test(scores),'score '+scores);
  await jump(18);await dialog.locator('.proof-checks input').nth(0).check();await click('保存自评');
  await button('自评已保存').waitFor();
  await dialog.locator('.proof-checks').scrollIntoViewIfNeeded();await snap('proof-graded');
  await dialog.locator('.ai-toggle').click();await dialog.locator('.ai-message p').first().waitFor();
  await dialog.locator('.ai-message').scrollIntoViewIfNeeded();await snap('ai-status');
  await click('只重练待补题');await waitFor('.paper-controls');
  check(await dialog.locator('.paper-meta').innerText().then(t=>t.includes('第 2 题')),'retry starts at first missed question');
  await snap('retry');await click('保存退出');await dialog.waitFor({state:'hidden'});
  await click('手机导航：首页');await waitFor('.home-mock');
  const resume=page.locator('.home-mock').filter({hasText:'继续 期末 A 卷'});
  await resume.click();await waitFor('.paper-controls');
  check((await dialog.locator('.paper-meta').innerText()).includes('第 2 题'),'homepage resume');
  await click('保存退出');await dialog.waitFor({state:'hidden'});
  await page.locator('.mock-recheck .text-button').click();
  await page.getByText(/所选 1 个专题 · 2 题/).waitFor();
  check(!errors.length,errors.join(','));
  return {scores,shots};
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
