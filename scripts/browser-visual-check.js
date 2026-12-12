async (page, base='http://127.0.0.1:8769') => {
  // Only run with an isolated local database and a fresh browser context.
  if(!['localhost','127.0.0.1'].includes(new URL(base).hostname)) throw Error('Local fixture required');
  const errors=[];
  page.on('pageerror', e=>errors.push(e.message));
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.setViewportSize({width:1440,height:940});
  const btn = name=>page.getByRole('button',{name,exact:true});
  const dialog = page.getByRole('dialog',{name:'图解练习'});
  const select = page.getByLabel('选择图解题');
  const api = async (path, method='GET', data) => page.evaluate(async ({path,method,data})=>{
    const response=await fetch('/api/'+path,{method,headers:{
      Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'
    },body:data && JSON.stringify(data)});
    if (!response.ok) throw Error(path+' returned '+response.status);
    return response.json();
  },{path,method,data});
  const check = (ok,message)=>{if (!ok) throw Error(message);};
  const layout = async label => {
    check(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth &&
      [...document.querySelectorAll('dialog[open], .study-home, .visual-layout, .visual-options, .spotlight')]
      .every(el=>el.scrollWidth <= el.clientWidth+1)), 'Overflow on '+label);
  };
  const guest = page.waitForResponse(r=>r.url().endsWith('/api/auth/guest') && r.request().method()==='POST');
  await page.goto(base);
  await btn('开始答题').waitFor();
  const owner = (await (await guest).json()).user;
  check(owner.guest && (await api('me')).id===owner.id,'Expected new isolated guest');
  try {
    await page.locator('.today-list button').first().waitFor();
    const resources=await page.evaluate(()=>performance.getEntriesByType('resource').map(r=>({url:r.name,bytes:r.decodedBodySize})));
    const js=resources.filter(r=>r.url.endsWith('.js')).reduce((n,r)=>n+r.bytes,0);
    check(js>0 && js<400000 && !resources.some(r=>/knowledge|RenderedMath|LearningLibrary|ExamCenter|ReviewDesk|ProblemGuide/.test(r.url)), 'Unexpected initial resources');
    const questions=await api('visual-study');
    check(questions.length===18 && questions.every(q=>!q.result),'Expected clean catalog');
    for(const width of [1440,1100,1024,768,390,360,320]) {
      await page.setViewportSize({width,height:width>760 ? 940 : 844});
      await layout('overview '+width);
      check(await page.locator('.spotlight svg.study-plot').isVisible(),'Missing preview');
      if (width===1440 || width===390) await page.screenshot({path:'output/playwright/study-home-'+width+'.png',animations:'disabled'});
    }
    await btn('展开导航').click();
    check(await page.evaluate(()=>document.activeElement.closest('.sidebar') && document.querySelector('.main-shell').inert),'Menu does not own focus');
    await page.keyboard.press('Escape');
    check(await page.evaluate(()=>document.activeElement.classList.contains('mobile-menu')),'Focus was not restored');
    check(!await page.getByRole('navigation',{name:'主导航'}).isVisible(),'Menu stayed open');
    await btn('换一题').click();
    await btn('开始答题').click();
    await dialog.locator('.visual-options button').nth(0).click();
    await dialog.locator('.visual-feedback .katex').waitFor();
    await page.keyboard.press('Escape');
    await page.locator('.spot-copy h2').filter({hasText:'交换两列'}).waitFor();
    await btn('交换列').click();
    await btn('开始答题').click();
    await dialog.waitFor();
    check(await dialog.getByRole('button',{name:'交换列'}).getAttribute('aria-pressed')==='true','Preview state lost');
    await layout('320px question');
    const options=dialog.locator('.visual-options button');
    await options.nth(0).click();
    await dialog.locator('.visual-feedback .katex').waitFor();
    await page.reload();
    await btn('再想一想').click();
    await dialog.getByText('首答 A · 最近 A · 共 1 次').waitFor();
    await btn('重练').click();
    check(await dialog.locator('.visual-feedback').count()===0,'Solution persisted during retry');
    await options.nth(1).click();
    await dialog.getByText('首答 A · 最近 B · 共 2 次').waitFor();
    await layout('320px feedback');
    await page.setViewportSize({width:1440,height:940});
    await page.screenshot({path:'output/playwright/study-answer.png',animations:'disabled'});
    // A concurrent save must not be overwritten by an older browser tab.
    await select.selectOption('flatten');
    await api('visual-study/flatten','POST',{choice:2,expected_attempts:0});
    await options.nth(1).click();
    await btn('重新读取进度').click();
    await btn('开始答题').click();
    check((await api('visual-study'))[2].result.attempts===1,'A stale answer overwrote progress');
    const answers=[1,0,2,2,1,0,1,2,0,2,0,1,2,1,0,1,2,0];
    for (const [index,q] of questions.entries()) {
      await select.selectOption(q.id);
      const plot=dialog.locator('svg.study-plot');
      for(const frame of q.frames){
        await dialog.getByRole('button',{name:frame.label,exact:true}).click();
        check((await plot.getAttribute('aria-label')).includes(frame.caption),'No equivalent caption for '+q.id);
      }
      if (q.id==='compose') check((await plot.textContent()).includes('BAp'),'Wrong composed transformation label');
      if (index>2) await options.nth(answers[index]).click();
      await dialog.locator('.visual-feedback .katex').waitFor();
      check(await dialog.locator('.visual-feedback strong').innerText().then(s=>s.startsWith('答对了')),q.id+' answer');
      check(await dialog.locator('.katex-error').count()===0,'Invalid math '+q.id);
      await page.setViewportSize({width:320,height:740});
      await layout(q.id+' mobile');
      await page.setViewportSize({width:1440,height:940});
      await layout(q.id+' desktop');
    }
    check((await api('visual-study')).every(q=>q.result.is_correct),'Incomplete result set');
    check((await api('progress')).independent_attempted===0 && !(await api('exam')).history.length,'Leaked into grades');
    await btn('查看讲义').click();
    await page.locator('.lesson-visual').waitFor();
    check((await page.locator('.lesson-nav button[aria-current=page]').innerText()).includes('正定'),'Wrong lesson');
    await page.locator('.lesson-visual').click();
    await select.selectOption('saddle');
    await btn('自己写推导').click();
    check(await page.getByLabel('选择练习题目').inputValue()==='positive-definite-02','Wrong exercise');
    const goHome=()=>page.getByRole('navigation',{name:'主导航'}).getByRole('button',{name:'学习概览'}).click();
    await page.getByLabel('第 1 步',{exact:true}).fill('q = x²');
    await goHome();
    await page.locator('.chapter-read').first().click();
    await page.locator('.lesson-next button').first().click();
    await btn('取消').click();
    await goHome();
    await btn('开始一次练习').click();
    await btn('取消').click();
    await page.getByRole('navigation',{name:'主导航'}).getByRole('button',{name:'卡点诊断'}).click();
    check(await page.getByLabel('第 1 步',{exact:true}).inputValue()==='q = x²','Unsaved work discarded');
    await goHome();
    await page.locator('.today-list button').filter({hasText:'制定期末计划'}).click();
    await page.locator('.exam-plan-editor').waitFor();
    await goHome();
    await page.locator('.today-list button').filter({hasText:'做一次章节摸底'}).click();
    await btn('开始章节摸底').click();
    await page.locator('.exam-quiz').waitFor();
    await goHome();
    await page.locator('.today-list button').filter({hasText:'继续章节摸底'}).click();
    await page.locator('.exam-quiz').waitFor();
    await page.route('**/api/visual-study',r=>r.fulfill({status:503,body:'{}'}),{times:1});
    await page.route('**/api/knowledge',r=>r.fulfill({status:503,body:'{}'}),{times:1});
    await page.reload();
    await btn('重新加载图解').click();
    await page.locator('.spot-start').waitFor();
    await page.locator('.chapter-read').first().click();
    await btn('重试加载讲义').click();
    await page.locator('.lesson-nav').waitFor();
    await page.locator('.lesson-nav button').nth(1).click();
    await page.locator('.lesson-visual').click();
    await page.getByLabel('图解章节').selectOption('determinants');
    await select.selectOption('flatten');
    await btn('查看讲义').click();
    await page.locator('.lesson-nav button').first().and(page.locator('[aria-current=page]')).waitFor();
    const solved=await api('sessions','POST',{exercise_id:'det-01',steps:['det(A)=5']});
    await api('sessions/'+solved.id+'/variant','POST',{});
    await page.reload();
    const resume = page.locator('.today-list button').filter({hasText:'继续独立练习'});
    await resume.click();
    await page.locator('#variant-answer').fill('3/2');
    await goHome();
    await resume.click();
    check(await page.locator('#variant-answer').inputValue()==='3/2','Independent answer draft lost');
    await page.route('**/assets/RenderedMath-*.js',r=>r.abort());
    await page.reload();
    await btn('开始一次练习').click();
    await page.getByRole('alert').filter({hasText:'公式组件未能加载'}).waitFor();
    check(await page.locator('.problem-strip .math-block').innerText().then(s=>s.length>0),'Formula fallback missing');
    await page.unroute('**/assets/RenderedMath-*.js');
    await btn('刷新页面').click();
    await btn('开始一次练习').click();
    await page.locator('.problem-strip .katex').waitFor();
    check(errors.length===0,errors.join(', '));
    return {questions:18,frames:36,formulas:18,widths:7,initialScriptBytes:js,conflict:true,refresh:true,
      transfer:true,protectedDraft:true,examResume:true,errorRecovery:true};
  } finally {
    await api('account','DELETE',{account_id:owner.id});
    await page.evaluate(()=>localStorage.removeItem('stuck-coach-token'));
  }
}
