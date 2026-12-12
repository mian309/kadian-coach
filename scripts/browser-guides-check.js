async (page, base='http://127.0.0.1:8769') => {
  // Fresh browser context and isolated local database only.
  if (!['127.0.0.1','localhost'].includes(new URL(base).hostname)) throw Error('Local fixture required');
  const errors=[];
  // The full tour makes over 170 requests. Pace bursts so a preceding local
  // test does not exhaust the minute window during a revision or cleanup.
  let next=0;
  const pace=async route=>{
    const at=Math.max(next,Date.now());
    next=at+305;
    await new Promise(resolve=>setTimeout(resolve,at-Date.now()));
    await route.continue();
  };
  await page.route('**/api/**',pace);
  page.on('pageerror', error => errors.push(error.message));
  const assert=(ok,msg)=>{ if (!ok) throw Error(msg); };
  const btn=name=>page.getByRole('button',{name,exact:true});
  const field=name=>page.getByRole('textbox',{name,exact:true});
  const select=page.getByLabel('选择练习题目');
  const guide=page.getByRole('region',{name:'做题指引'});
  const layout=async label=>{
    const issues=await page.evaluate(()=>[document.documentElement,...document.querySelectorAll(
      '.solve-guide, .solve-practice, .solve-actions, .solve-equation, .solve-matrix, .solve-choice')]
      .filter(el=>el.scrollWidth>el.clientWidth+1).map(el=>[el.className,el.scrollWidth,el.clientWidth]));
    assert(!issues.length,label+' overflow '+JSON.stringify(issues));
  };
  const confirm=()=>page.getByRole('dialog').getByRole('button',{name:'确认',exact:true}).click();
  const reset=async()=>{
    await btn('新练习').click();
    await confirm();
    await page.getByRole('dialog').waitFor({state:'hidden'});
    await page.waitForFunction(()=>document.querySelector('.step-item textarea')?.value==='');
  };
  const write=()=>btn('写入推导').click();
  const solve=async values=>{
    await btn('整理结果').click();
    const cells=guide.locator('input');
    assert(await cells.count()===values.length,'cell count');
    for(let i=0;i<values.length;i++) await cells.nth(i).fill(values[i]);
    await write();
  };
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.setViewportSize({width:1440,height:975});
  const guest=page.waitForResponse(r=>r.url().endsWith('/api/auth/guest')&&r.request().method()==='POST');
  await page.goto(base);
  const owner=(await (await guest).json()).user;
  assert(owner.guest,'Isolated guest required');
  try {
    await btn('开始一次练习').click();
    // At the tightest width, mount all real guides without making grading requests.
    await guide.waitFor();
    await page.locator('.problem-strip .katex').waitFor();
    await page.setViewportSize({width:320,height:800});
    const scan=await page.evaluate(async()=>{
      await document.fonts.ready;
      const select=document.querySelector('.problem-title select');
      const ids=Array.from(select.options,opt=>opt.value);
      const tick=()=>new Promise(done=>requestAnimationFrame(()=>done()));
      const prompts=new Set(), errors=[], scroll=[];
      for (const id of ids) {
        select.value=id;
        select.dispatchEvent(new Event('change',{bubbles:true}));
        await tick();
        const box=document.querySelector('.solve-guide');
        if (!box || select.value!==id) throw Error('Missing guide '+id);
        const buttons=Array.from(box.querySelectorAll('.solve-actions button'));
        const inspect=part=>{
          if (document.documentElement.scrollWidth>innerWidth ||
              [box,...box.querySelectorAll('.solve-equation,.solve-choice,.solve-actions,.solve-practice,.solve-method')]
                .some(el=>el.scrollWidth>el.clientWidth+1)) errors.push(id+':'+part);
          if ([...box.querySelectorAll('.math-block')].some(el=>el.scrollWidth>el.clientWidth+2)) scroll.push(id);
        };
        buttons[0].click(); await tick();
        if(box.querySelectorAll('ol li').length!==3) errors.push(id+':method');
        inspect('method');
        buttons[2].click(); await tick();
        inspect('result');
        buttons[1].click(); await tick();
        prompts.add(box.querySelector('.solve-example h3')?.textContent);
        box.querySelector('.solve-choice').click(); await tick();
        if (box.querySelector('.katex-error') || box.querySelectorAll('.katex').length!==2 ||
            !box.querySelector('.solve-choice.correct')) errors.push(id+':example');
        inspect('example');
      }
      return {ids:ids.length,prompts:prompts.size,errors,scroll};
    });
    assert(scan.ids===72 && scan.prompts===40 && !scan.errors.length && !scan.scroll.length,JSON.stringify(scan));
    // A real diagnosis should lead to a different self-check in each topic.
    const exercises=await page.evaluate(async()=> (await fetch('/api/exercises')).json());
    const topics=[...new Set(exercises.map(e=>e.concept_id))];
    const prompts=new Set();
    const diagnose=async(id,line)=>{
      await select.selectOption(id);
      await field('第 1 步').fill(line);
      await btn('找到我的卡点').click();
      await btn('查看第 1 步的指引').click();
      await guide.locator('.solve-recheck summary').click();
      await layout(id+' self-check');
      return guide.locator('.solve-recheck').innerText();
    };
    for (const topic of topics) {
      const problem=exercises.find(e=>e.concept_id===topic);
      const text=await diagnose(problem.id,problem.kind==='assumption'?'A一定可逆':'1+1=3');
      assert(text.length>30 && !text.includes('人工核对'),topic+' missing prompt');
      prompts.add(text);
      await reset();
    }
    assert(prompts.size===17,'Expected 17 different revision checks');
    const unsure=await diagnose('det-02','这一行需人工核对');
    assert(unsure.includes('人工核对') && !unsure.includes('出错'),'Unsupported input counted wrong');
    await btn('修改第 1 步').click();
    await field('第 1 步').fill('det(A)=11');
    await btn('修改好了，再核验').click();
    await btn('进入独立检验').click();
    await field('你的答案').fill('1/2');
    await page.reload();
    await page.locator('.draft-shelf button').first().click();
    assert(await field('你的答案').inputValue()==='1/2' && !await guide.count(),'Independent draft');
    await page.setViewportSize({width:1440,height:975});
    await page.reload();
    await btn('开始一次练习').click();
    await select.selectOption('linear-systems-01');
    await btn('带我起步').click();
    assert(!(await field('第 1 步').getAttribute('placeholder')).includes('det(A)'),'wrong cue');
    assert(await btn('写入推导').isDisabled(),'empty starter accepted');
    await field('这一步的数值').fill('1/0');
    assert(await btn('写入推导').isDisabled(),'invalid fraction accepted');
    await field('这一步的数值').fill('7');
    await layout('desktop');
    await write();
    assert(await field('第 1 步').inputValue()==='8-2*3 = 7','starter lost');
    await btn('先体验一个教学示例').click();
    await btn('取消').click();
    assert(await field('第 1 步').inputValue()==='8-2*3 = 7','overwritten by sample');
    await btn('找到我的卡点').click();
    await btn('查看第 1 步的指引').click();
    await btn('修改第 1 步').click();
    await page.waitForFunction(()=>document.activeElement===document.querySelector('.step-item textarea'));
    await field('第 1 步').fill('8-2*3 = 2');
    assert(!await btn('查看第 1 步的指引').count()&&!await page.locator('.step-verdict').count(),'stale issue');
    await btn('修改好了，再核验').click();
    await btn('这一步通过了，继续看指引').click();
    await btn('继续填结果').waitFor();
    await solve(['1','2']);
    assert(await field('第 2 步').inputValue()==='x = [[1],[2]]','shape or insertion');
    assert(!await btn('进入独立检验').count(),'accidental submit');
    await btn('修改好了，再核验').click();
    await btn('进入独立检验').click();
    await page.locator('#variant-answer').waitFor();
    assert(!await guide.count(),'assisted independent test');
    await btn('卡点诊断').click();
    await reset();

    await select.selectOption('linear-systems-01');
    await btn('带我起步').click();
    await field('这一步的数值').fill('2');
    await page.evaluate(()=>window.scrollTo(0,0));
    await page.screenshot({path:'output/guides-desktop.png'});
    // A number typed only into the guide is now a recoverable draft.
    await btn('新练习').click();
    await page.getByRole('dialog').getByRole('button',{name:'取消',exact:true}).click();
    assert(await field('这一步的数值').inputValue()==='2','cancel erased guide input');
    await btn('新练习').click();
    await confirm();
    await btn('带我起步').click();
    assert(await field('这一步的数值').inputValue()==='','stale field after reset');
    await select.selectOption('row-05');
    await btn('整理结果').click();
    await btn('填写行操作').click();
    await field('消元倍数').fill('-2');
    assert(await btn('写入推导').isDisabled(),'negative multiplier');
    await field('消元倍数').fill('2');
    await write();
    await solve(['1','2','3','0','1','2']);
    await btn('找到我的卡点').click();
    await btn('进入独立检验').waitFor();
    await reset();
    await select.selectOption('inverse-01');
    await btn('带我起步').click();
    assert(!(await guide.innerText()).includes('不能推出可逆'),'literal solution leak');
    await write();
    await solve(['不能保证A可逆']);
    await btn('找到我的卡点').click();
    await btn('进入独立检验').waitFor();
    await reset();

    await page.setViewportSize({width:320,height:820});
    await select.selectOption('homogeneous-systems-03');
    await btn('整理结果').click();
    const basis=page.getByLabel('你找到了几个基向量？');
    assert(await basis.inputValue()==='0' && !await guide.locator('input').count(),'basis dimension given');
    await basis.selectOption('2');
    await field('结果第 3 行第 2 列').fill('−１');
    await basis.selectOption('4');
    assert(await field('结果第 3 行第 2 列').inputValue()==='−１','column shift');
    await layout('4 x 4 mobile');
    await basis.selectOption('2');
    const cells=guide.locator('input');
    const values=['-1','-1','1','0','0','−１','0','1'];
    for(let i=0;i<values.length;i++) await cells.nth(i).fill(values[i]);
    await write();
    assert(await field('第 1 步').inputValue()==='B = [[-1,-1],[1,0],[0,-1],[0,1]]','basis notation');
    await btn('找到我的卡点').click();
    await btn('进入独立检验').waitFor();
    await reset();
    await select.selectOption('orthogonality-02');
    await field('第 1 步').fill('1*1+2*2 = 5');
    await btn('看同类题').click();
    assert(await guide.locator('.katex').count()===1,'premature solution');
    await guide.locator('.solve-choice').last().click();
    await guide.getByText('再看看这一步').waitFor();
    await guide.locator('.solve-practice .katex').waitFor();
    await layout('wrong answer');
    await btn('重新选').click();
    await guide.locator('.solve-choice').first().click();
    await guide.getByText('判断正确').waitFor();
    await page.setViewportSize({width:390,height:950});
    await page.evaluate(()=>window.scrollBy(0,document.querySelector('.solve-guide').getBoundingClientRect().top-76));
    await page.screenshot({path:'output/guides-mobile.png'});
    await btn('回到本题').click();
    assert(await field('第 1 步').inputValue()==='1*1+2*2 = 5','example lost draft');
    await solve(['1','2']);
    await btn('找到我的卡点').click();
    await btn('进入独立检验').waitFor();
    await reset();

    await select.selectOption('det-01');
    await btn('先体验一个教学示例').click();
    await btn('带我起步').click();
    assert(!await btn('写入推导').count(),'sample mixed with draft');
    await btn('拍照').click();
    await confirm();
    await page.locator('input[type=file]').setInputFiles('evaluation/formula-ocr/images/plain-det-clean.png');
    await page.getByRole('checkbox',{name:/对照原稿/}).waitFor();
    await btn('带我起步').click();
    await guide.getByText(/先对照原稿检查/).waitFor();
    assert(!await btn('写入推导').count() && await btn('找到我的卡点').isDisabled(),'unconfirmed photo');
    assert(errors.length===0,errors.join(','));
    return {passed:true, scan, topicChecks:prompts.size, independentDraft:true, revise:true,independent:true,rows:true,statement:true,basis:true,example:true,sample:true,photo:true};
  } finally {
    await page.evaluate(async id=>{
      const r=await fetch('/api/account',{method:'DELETE',headers:{Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),
        'Content-Type':'application/json'},body:JSON.stringify({account_id:id})});
      if (!r.ok) throw Error('Guest cleanup failed');
      localStorage.removeItem('stuck-coach-token');
    },owner.id);
    await page.unroute('**/api/**',pace);
  }
}
