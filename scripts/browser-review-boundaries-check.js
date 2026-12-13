async (page,base='http://127.0.0.1:8769/')=>{
  const ctx=page.context();
  const state=await ctx.storageState();
  if (!['localhost','127.0.0.1'].includes(new URL(base).hostname) ||
      page.url()!=='about:blank' || state.origins.length || state.cookies.length)
    throw Error('Run in a fresh browser context with a local test service');
  const check=(ok,why)=>{ if (!ok) throw Error(why); };
  const btn=(name,p=page)=>p.getByRole('button',{name,exact:true});
  const tab=name=>btn(name,page.locator('.exam-tabs'));
  const errors=[];
  page.on('pageerror',e=>errors.push(e.name));
  const call=async(path,body,method=body?'POST':'GET')=>page.evaluate(async({path,body,method})=>{
    const r=await fetch('/api/'+path,{method,headers:{Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),
      'Content-Type':'application/json'},body:JSON.stringify(body)});
    if(!r.ok) throw Error(path+' '+r.status);
    return r.status===204 || method==='DELETE'?true:r.json();
  },{path,body,method});
  const minutes=p=>p.getByLabel('每天可用时间');
  const owner=page.waitForResponse(r=>r.url()===new URL('api/auth/guest',base).href&&r.ok());
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.setViewportSize({width:390,height:901});
  await page.goto(base);
  const user=(await (await owner).json()).user;
  check(user.guest,'A new test account is required');
  let other;
  try {
    await btn('进入期末复习').click();
    await btn('制定我的复习计划').click();
    const date=page.locator('.exam-plan-editor input[type=date]');
    const end=new Date(await date.getAttribute('min')+'T00:00:00Z');
    end.setUTCDate(end.getUTCDate()+2);
    await date.fill(end.toISOString().slice(0,10));
    await minutes(page).selectOption('30');
    await btn('对比冲刺方案').click();
    await btn('重点突破').click();
    await btn('采用重点突破').click();
    await call('sessions',{exercise_id:'rank-01',steps:['rank(A)=2']});
    const posted=page.waitForResponse(r=>r.url().endsWith('/api/exam/plan'));
    await btn('确认并保存计划').click();
    check((await posted).status()===409,'Stale proposal was accepted');
    await btn('刷新记录').waitFor();
    check(!(await call('exam')).plan,'Unexpected plan replacement');
    await btn('刷新记录').click();
    await btn('对比冲刺方案').waitFor();
    check(await minutes(page).inputValue()==='30','Conflict discarded the draft');

    await tab('掌握度地图').click();
    await page.locator('[data-topic="eigenvectors"]').click();
    const jump=btn('先补矩阵的秩');
    await jump.waitFor();
    await page.locator('.mastery-route').evaluate(el=>el.scrollIntoView({block:'center'}));
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Mobile overflow');
    await page.screenshot({path:'output/playwright/review-path.png',animations:'disabled'});
    await jump.click();
    const trail=page.locator('.mastery-trail button');
    check(await trail.count()===3,'Three prerequisite links required');
    await btn('看讲义').click();
    await btn('练一题').click();
    await btn('返回复习安排').click();
    await btn('回到特征向量与特征空间').waitFor();
    check(await trail.count()===3,'Lesson exercise lost the path');

    await page.getByRole('button',{name:/查看本专题错因/}).click();
    check(await page.getByLabel('按专题筛选').inputValue()==='rank','Wrong topic filter');
    await btn('查看掌握度地图').click();
    check(await trail.count()===3,'Archive lost the path');
    await tab('错因档案').click();
    await page.locator('.archive-tools button').nth(1).click();
    const category=page.getByLabel('按错因筛选');
    await category.selectOption({index:1});
    const before=await category.inputValue();
    await btn('回到原题订正').click();
    await btn('返回复习安排').click();
    await page.locator('.archive-entry').waitFor();
    check((await page.locator('.archive-tools [aria-pressed=true]').innerText()).includes('待订正') &&
      before && await category.inputValue()===before,'Lost filter on return');

    await btn('制定复习计划').click();
    other=await ctx.newPage();
    await other.goto(base);
    await btn('进入期末复习',other).click();
    await btn('制定复习计划',other).click();
    await minutes(other).selectOption('20');
    await page.bringToFront();
    await minutes(page).selectOption('60');
    await btn('载入另一页设置').waitFor();
    check(await btn('生成我的复习计划').isDisabled(),'Draft conflict did not block submit');
    await btn('载入另一页设置').click();
    check(await minutes(page).inputValue()==='20','Overwrote concurrent draft');
    await btn('对比冲刺方案').click();
    await btn('重点突破').click();
    await btn('采用重点突破').click();
    await btn('确认并保存计划').click();
    await page.locator('.exam-today').waitFor();
    const plan=(await call('exam')).plan;
    check(plan.daily_minutes===20 && plan.scope.includes('rank'),'Refreshed plan lost the urgent topic');
    check(!errors.length,errors.join(','));
    return {rejectedStale:true,trail:3,filters:true,concurrentDraft:true,scope:plan.scope};
  } finally {
    if (other) await other.close();
    const me=await call('me');
    check(me.guest && me.id===user.id,'Test account changed');
    await call('account',{account_id:user.id},'DELETE');
    await page.evaluate(()=>localStorage.removeItem('stuck-coach-token'));
  }
}
