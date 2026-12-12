async (page, base='http://127.0.0.1:8769/') => {
  // Only run on a fresh page with a new context. All graded work goes through the normal UI.
  const url = new URL(base);
  if (base !== 'https://112.126.95.49/kadian/' && !['127.0.0.1','localhost'].includes(url.hostname))
    throw Error('Unexpected deployment');
  const state = await page.context().storageState();
  if (page.url() !== 'about:blank' || state.origins.length || state.cookies.length)
    throw Error('A fresh Playwright context is required');
  const check = (ok, label) => { if (!ok) throw Error(label); };
  const button = name => page.getByRole('button',{name,exact:true});
  const field = name => page.getByRole('textbox',{name,exact:true});
  const guide = page.getByRole('region',{name:'做题指引'});
  const first = field('第 1 步');
  const select = page.getByLabel('选择练习题目');
  const screenshot = name => page.screenshot({path:'output/playwright/live112-'+name+'.png',animations:'disabled'});
  const errors = [];
  page.on('pageerror', e => errors.push(e.name));
  const api = new URL('api/',url).href;
  page.on('response', r => {
    if (r.url().startsWith(url.origin) && r.status()>=400) errors.push('HTTP '+r.status());
  });
  // Stay at a normal single-learner request rate, including on reload.
  let next = 0;
  const pace = async route => {
    const now = Date.now(), at = Math.max(now,next);
    next = at + 350;
    if (at>now) await new Promise(r=>setTimeout(r,at-now));
    await route.continue();
  };
  await page.context().route(api+'**',pace);
  const created=page.waitForResponse(r=>r.url()===api+'auth/guest' && r.request().method()==='POST' && r.ok());
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.setViewportSize({width:1440,height:1000});
  await page.goto(base);
  const owner=(await (await created).json()).user;
  check(owner.guest,'Expected a new guest');
  const request = path => page.evaluate(async ({api,path,id})=>{
    if (location.origin!==new URL(api).origin) throw Error('Origin changed');
    const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
    if(path==='account'){
      const me=await (await fetch(api+'me',{headers})).json();
      if(!me.guest || me.id!==id) throw Error('Guest changed, refusing cleanup');
    }
    const r=await fetch(api+path,{headers,...(path==='account'?{method:'DELETE',body:JSON.stringify({account_id:id})}:{})});
    if(!r.ok)throw Error(path+' '+r.status);
    if(path==='account'){localStorage.removeItem('stuck-coach-token');return true;}
    return r.json();
  },{api,path,id:owner.id});
  const today=()=>page.getByRole('heading',{name:'今天，从这里开始',exact:true}).waitFor();
  const assertLayout=async label=>{
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth &&
      !document.querySelector('.katex-error') && [...document.querySelectorAll('.solve-guide,.solve-actions,.solve-practice')]
        .every(n=>n.scrollWidth<=n.clientWidth+1)),label);
  };
  try {
    await button('开始答题').waitFor();
    check((await request('me')).id===owner.id,'Guest mismatch');
    check((await request('visual-study')).length===18,'Visual study unavailable');
    await button('开始一次练习').click();
    await guide.waitFor();
    await page.locator('.problem-strip .katex').waitFor();
    await page.setViewportSize({width:320,height:840});
    // Traverse the already loaded exercise catalog locally, without submitting or calling an API per item.
    const scan=await page.evaluate(async()=>{
      const select=document.querySelector('.problem-title select');
      const ids=Array.from(select.options,o=>o.value), prompts=new Set(), errors=[];
      const frame=()=>new Promise(r=>requestAnimationFrame(()=>r()));
      await document.fonts.ready;
      for (const id of ids) {
        select.value=id;select.dispatchEvent(new Event('change',{bubbles:true}));await frame();
        const box=document.querySelector('.solve-guide');
        const buttons=box.querySelectorAll('.solve-actions button');
        const fits=()=>document.documentElement.scrollWidth<=innerWidth && !box.querySelector('.katex-error') &&
          [box,...box.querySelectorAll('.math-block,.solve-method,.solve-practice,.solve-matrix,.solve-actions')]
          .every(el=>el.scrollWidth<=el.clientWidth+2);
        buttons[0].click();await frame();
        if(!fits()||box.querySelectorAll('ol li').length!==3)errors.push(id+' steps');
        buttons[2].click();await frame();
        if(!fits())errors.push(id+' result');
        buttons[1].click();await frame();
        prompts.add(box.querySelector('.solve-example h3').textContent);
        box.querySelector('.solve-choice').click();await frame();
        if(!fits() || box.querySelectorAll('.katex').length!==2)errors.push(id+' example');
      }
      return {count:ids.length,examples:prompts.size,errors};
    });
    check(scan.count===72&&scan.examples===40&&!scan.errors.length,JSON.stringify(scan));
    check(!(await request('sessions')).length,'Viewing examples created a grading record');
    await button('手机导航：首页').click();
    await button('进入期末复习').click();
    await button('制定我的复习计划').click();
    const editor=page.locator('.exam-plan-editor');
    await editor.getByRole('button',{name:'清空选择',exact:true}).click();
    await editor.getByLabel('特征向量与特征空间',{exact:true}).check();
    await button('生成我的复习计划').click();
    await today();
    const task=(dashboard,kind)=>dashboard.plan.tasks.find(t=>t.kind===kind);
    let dashboard=await request('exam');
    const written=task(dashboard,'exercise');
    check(dashboard.plan.tasks.length===5&&written.exercise_id==='eigenvectors-01'&&!written.done,'Unexpected plan');
    await button('复习日程').click();
    const exercise=page.locator('.exam-task').filter({has:page.getByRole('heading',{name:written.title,exact:true})});
    await exercise.getByRole('button',{name:'开始任务',exact:true}).click();
    await guide.waitFor();
    check(await select.inputValue()===written.exercise_id,'Wrong task loaded');
    check(!(await first.getAttribute('placeholder')).includes('det(A)'),'Incorrect prompt');
    await button('看同类题').click();
    await guide.locator('.solve-choice').last().click();
    await guide.getByText('再看看这一步').waitFor();
    await guide.locator('.solve-practice .katex').waitFor();
    await assertLayout('example at 320px');
    await button('回到本题').click();
    await field('这一步的数值').fill('1/0');
    check(await button('写入推导').isDisabled(),'Invalid fraction allowed');
    await field('这一步的数值').fill('2');
    await button('写入推导').click();
    check(await first.inputValue()==='1-2 = 2','Wrong line inserted');
    await button('先体验一个教学示例').click();
    await button('取消').click();
    check(await first.inputValue()==='1-2 = 2','Draft replaced');
    await button('找到我的卡点').click();
    await button('查看第 1 步的指引').click();
    await button('修改第 1 步').click();
    await page.waitForFunction(()=>document.activeElement===document.querySelector('.step-item textarea'));
    await first.fill('1-2 = -1');
    await page.locator('.work-save').filter({hasText:'已自动保存'}).waitFor();
    await page.reload();
    await button('继续上次推导').click();
    await page.locator('.work-save').filter({hasText:'已恢复'}).waitFor();
    check(await first.inputValue()==='1-2 = -1','Edited step failed to resume');
    check(!task(await request('exam'),'exercise').done,'Unsubmitted correction credited');
    await button('修改好了，再核验').click();
    await button('这一步通过了，继续看指引').click();
    check(!task(await request('exam'),'exercise').done,'Partial step earned completion');
    await button('继续填结果').click();
    await field('结果第 1 行第 1 列').fill('−1/2');
    await field('结果第 2 行第 1 列').fill('−1/2');
    await page.setViewportSize({width:390,height:995});
    await guide.evaluate(el=>el.scrollIntoView({block:'start'}));
    await assertLayout('matrix at 390px');
    await screenshot('guide-mobile');
    await button('写入推导').click();
    check(await field('第 2 步').inputValue()==='v = [[-1/2],[-1/2]]','Vector transposed or rounded');
    await button('修改好了，再核验').click();
    await button('进入独立检验').waitFor();
    dashboard=await request('exam');
    check(task(dashboard,'exercise').done&&!task(dashboard,'independent').done,'Wrong evidence after guided work');
    await button('进入独立检验').click();
    await page.locator('#variant-answer').waitFor();
    check(!await guide.count(),'Unexpected guidance in independent exercise');
    await field('你的答案').fill('[[3],[3]]');
    await page.locator('.practice-save').filter({hasText:'已自动保存'}).waitFor();
    await page.reload();
    await button('进入期末复习').click();
    await today();
    await button('复习日程').click();
    const independent=task(await request('exam'),'independent');
    check(!independent.done,'Draft counted as submission');
    await page.locator('.exam-task').filter({has:page.getByRole('heading',{name:independent.title,exact:true})})
      .getByRole('button',{name:'开始任务',exact:true}).click();
    await page.locator('.practice-save').filter({hasText:'已恢复'}).waitFor();
    check(await field('你的答案').inputValue()==='[[3],[3]]','Independent draft was not restored');
    await button('提交我的答案').click();
    await page.getByText('首答正确',{exact:false}).first().waitFor();
    await button('返回复习安排').click();
    await today();
    await page.reload();
    await button('进入期末复习').click();
    await today();
    await button('复习日程').click();
    await page.locator('.exam-task-done').first().waitFor();
    dashboard=await request('exam');
    check(task(dashboard,'exercise').done&&task(dashboard,'independent').done,'Reload lost completion');
    check(dashboard.evidence.eigenvectors.independent===1&&dashboard.evidence.eigenvectors.steps===1,'Counts changed');
    check(await page.locator('.exam-task-done').count()===2,'Schedule missing completed work');
    await assertLayout('saved schedule');
    await page.setViewportSize({width:1440,height:1030});
    await page.locator('.exam-day').first().evaluate(el=>el.scrollIntoView({block:'center'}));
    await screenshot('guide-plan');
    await button('章节摸底').click();
    await button('开始章节摸底').click();
    await page.locator('.exam-question').waitFor();
    check(!await guide.count(),'Unexpected guidance in mock exam');
    check(!errors.length,errors.join(','));
    return {scan,plan:5,revision:true,revisionRestored:true,variantRestored:true,exactFraction:true,independent:true,afterReload:2,visual:18,errors};
  } finally {
    await request('account');
    await page.context().unroute(api+'**',pace);
  }
}
