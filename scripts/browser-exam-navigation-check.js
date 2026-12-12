async (page,base='http://127.0.0.1:8769/')=>{
  const url=new URL(base);
  if(!['localhost','127.0.0.1'].includes(url.hostname)&&base!=='https://112.126.95.49/kadian/')throw Error('Unexpected site');
  const storage=await page.context().storageState();
  if(page.url()!=='about:blank'||storage.origins.length||storage.cookies.length)throw Error('Use a fresh test context');
  const btn=name=>page.getByRole('button',{name,exact:true});
  const tab=name=>page.locator('.exam-tabs').getByRole('button',{name:new RegExp('^'+name)});
  const errors=[], result={};
  page.on('pageerror',e=>errors.push(e.name));
  const api=new URL('api/',url).href;
  const guest=page.waitForResponse(r=>r.url()===api+'auth/guest'&&r.request().method()==='POST'&&r.ok());
  let next=0;
  const pace=async route=>{
    const at=Math.max(Date.now(),next);
    next=at+350;
    await new Promise(resolve=>setTimeout(resolve,Math.max(0,at-Date.now())));
    await route.continue();
  };
  await page.context().route(api+'**',pace);
  await page.setViewportSize({width:390,height:844});
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.goto(base);
  const owner=(await (await guest).json()).user;
  if(!owner.guest)throw Error('Expected a new guest');
  const visible=async item=>{
    await item.waitFor();
    await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
    return item.evaluate(el=>{const r=el.getBoundingClientRect();return r.top>=60&&r.top<innerHeight-100;});
  };
  const shot=name=>page.screenshot({path:'output/playwright/live112-'+name+'.png',animations:'disabled'});
  try {
    await btn('进入期末复习').click();
    await btn('制定我的复习计划').click();
    await page.getByLabel('每天可用时间',{exact:true}).selectOption('30');
    await tab('考前速记').click();
    result.editorHidden=!await page.locator('.exam-plan-editor').isVisible();
    await tab('复习日程').click();
    result.editorKept=await page.getByLabel('每天可用时间',{exact:true}).inputValue()==='30';
    await btn('生成我的复习计划').click();
    result.todayVisible=await visible(page.getByRole('heading',{name:'今天，从这里开始',exact:true}));
    result.guestNotice=(await page.locator('.exam-notice').innerText()).includes('访客');
    await shot('today-landing');
    await tab('章节摸底').click();
    await btn('开始章节摸底').click();
    const choice=page.locator('.exam-options input').nth(1);
    const confidence=page.locator('.exam-confidence input').nth(1);
    const legend=page.locator('.exam-question>legend');
    result.firstQuestion=await visible(legend);
    await choice.check();
    await confidence.check();
    await tab('考前速记').click();
    await tab('章节摸底').click();
    result.unsavedKept=await choice.isChecked()&&await confidence.isChecked();
    if(!result.unsavedKept){await choice.check();await confidence.check();}
    const count=await page.locator('.exam-question-nav button').count();
    if(count<2||count>6)throw Error('Unexpected default scope');
    result.nextVisible=true;
    for(let i=1;i<count;i++){
      await btn('保存并下一题').click();
      await page.locator('.exam-quiz-progress').filter({hasText:'第 '+(i+1)+' /'}).waitFor();
      if(!await visible(legend))result.nextVisible=false;
      await choice.check();await confidence.check();
    }
    await btn('提交整套，查看解析').click();
    result.reportVisible=await visible(page.locator('.exam-report-score'));
    await shot('report-landing');
    await btn('按这次结果调整计划').click();
    result.editorVisible=await visible(page.locator('.exam-plan-editor h2'));
    await btn('保存并从今天重排').click();
    result.replanVisible=await visible(page.getByRole('heading',{name:'今天，从这里开始',exact:true}));
    if(errors.length||Object.values(result).some(ok=>!ok))throw Error(JSON.stringify({result,errors}));
    return result;
  }finally{
    await page.evaluate(async({api,id})=>{
      if(location.origin!==new URL(api).origin)throw Error('Site changed');
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const me=await(await fetch(api+'me',{headers})).json();
      if(!me.guest||me.id!==id)throw Error('Test identity changed');
      const r=await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})});
      if(!r.ok)throw Error('Cannot clean up test data');
      localStorage.removeItem('stuck-coach-token');
    },{api,id:owner.id});
    await page.context().unroute(api+'**',pace);
  }
}
