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

  const check=(x,why)=>{if(!x)throw Error(why)};
  const first=page.getByRole('textbox',{name:'第 1 步',exact:true});
  const second=page.getByRole('textbox',{name:'第 2 步',exact:true});
  const settings=async()=>{
    await click('展开导航');
    await click('打开账号与设置');
    await page.locator('.avatar-editor').waitFor();
  };
  const snap=async name=>page.screenshot({path:'output/playwright/116-work-'+name+'.png',animations:'disabled'});
  // Mock only the cloud provider endpoint. Neither app startup nor ordinary grading should call it.
  let views=0,posts=0,allowed=false;
  await page.route(endpoint+'ai-review',async route=>{
    const req=route.request();
    if(req.method()==='GET') {
      views++;
      return route.fulfill({json:{available:true,provider:'UniPortAI',model:'deepseek-v4-flash',remaining:2,daily_limit:5}});
    }
    const body=req.postDataJSON();
    if(!allowed||body.consent!==true||body.source!=='session'||body.version!==0) errors.push('Unexpected cloud request');
    allowed=false;
    posts++;
    if(posts===1)return route.fulfill({status:502,json:{detail:'讲解暂不可用。'}});
    return route.fulfill({json:{provider:'UniPortAI',model:'deepseek-v4-flash',
      feedback:{strength:'有推导方向。',issue:'请核对减号。',next_step:'先算两个乘积。',explanation:'按定义相减。'}}});
  });
  await page.setViewportSize({width:390,height:844});
  await page.goto(base);
  const {user}=await (await account).json();
  if(!user?.guest)throw Error('Use a disposable QA guest');
  try{
    await settings();
    const editor=page.locator('.avatar-editor');
    await editor.locator('input[type=file]').setInputFiles('evaluation/formula-ocr/images/plain-det-clean.png');
    await editor.locator('.avatar img').waitFor();
    await page.reload();await settings();
    await editor.locator('.avatar img').waitFor();
    check(await editor.locator('img').evaluate(async x=>{await x.decode();return x.naturalWidth===x.naturalHeight&&x.naturalWidth<=256;}),'avatar crop');
    await snap('avatar');
    await click('移除');await editor.locator('img').waitFor({state:'detached'});
    await click('关闭弹窗');await page.reload();
    await click('开始一次练习');
    await first.waitFor();await page.locator('.solve-guide').waitFor();
    await page.waitForTimeout(300);
    check(await page.locator('.account-chip img').count()===0,'remove avatar');
    check((await first.boundingBox()).y<510,'first input too far below prompt');
    await snap('first');
    await first.fill('先展开第一行');
    await first.press('Enter');
    await second.fill('det(A)=2*4+3*1');
    await click('拍照');
    for(const [label,target] of [['打开相机','environment'],['从相册选',null]]) {
      const picking=page.waitForEvent('filechooser');
      await click(label);
      const pick=await picking;
      check(await pick.element().getAttribute('capture')===target,'wrong file action '+label);
      await pick.setFiles([]);
    }
    await click('手写');
    const cn=page.getByLabel('手写草稿画布');
    await cn.scrollIntoViewIfNeeded();const box=await cn.boundingBox();
    await page.mouse.move(box.x+32,box.y+55);await page.mouse.down();
    await page.mouse.move(box.x+151,box.y+97,{steps:8});await page.mouse.up();
    check(await button('撤销').isEnabled(),'no pen stroke');
    await click('撤销');await click('文字');
    check(await second.inputValue()==='det(A)=2*4+3*1','switch lost text');
    const posted=page.waitForResponse(r=>r.request().method()==='POST'&&r.url()===endpoint+'sessions');
    await click('找到我的卡点');
    const run=await (await posted).json();
    check(run.diagnosis.steps[0].status==='narration'&&run.diagnosis.first_issue===1,'narration hid the error');
    await page.locator('.step-verdict.narration').waitFor();
    await page.locator('.ai-toggle').waitFor();await snap('diagnosis');
    check(views===0&&posts===0,'cloud requested before opt-in');
    await page.locator('.ai-toggle').click();
    await click('暂不发送');
    check(views===1&&posts===0,'cancel sent work');
    await page.locator('.ai-toggle').click();await button('确认发送本题').waitFor();
    allowed=true;await click('确认发送本题');
    await click('重新查看服务状态');
    await button('确认发送本题').waitFor();allowed=true;await click('确认发送本题');
    await page.locator('.ai-message dd').last().waitFor();
    check(posts===2&&await page.locator('.ai-message dd').count()===4,'AI reference');
    check(await page.locator('.step-verdict.narration').isVisible(),'AI affected grading');
    await second.fill('det(A)=5');
    await page.locator('.ai-toggle').waitFor({state:'detached'});
    const revision=page.waitForResponse(r=>r.request().method()==='POST'&&r.url()===endpoint+'sessions/'+run.id+'/revise');
    await click('修改好了，再核验');
    const solved=await (await revision).json();
    check(solved.diagnosis.status==='verified'&&solved.diagnosis.first_issue===null,'revised formula');
    await page.locator('.ai-toggle').waitFor();
    check(await page.locator('.ai-message dd').count()===0,'stale AI reply after revision');
    await snap('solved');
    check(!errors.length,errors.join(','));
    return {avatar:true,methods:3,narration:run.diagnosis.steps[0].status,errorAt:2,revised:solved.diagnosis.status,mockedAI:{views,posts}};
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
