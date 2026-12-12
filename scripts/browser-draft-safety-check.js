async (page, base='http://127.0.0.1:8769/')=>{
  const ctx=page.context();
  const state=await ctx.storageState();
  if(!['localhost','127.0.0.1'].includes(new URL(base).hostname) || page.url()!=='about:blank' ||
     state.origins.length || state.cookies.length) throw Error('Isolated local browser required');
  const assert=(value,message)=>{if(!value)throw Error(message);};
  const button=(name,p=page)=>p.getByRole('button',{name,exact:true});
  const first=(p=page)=>p.getByRole('textbox',{name:'第 1 步',exact:true});
  const saved=()=>page.evaluate(()=>Object.entries(localStorage).filter(([k])=>k.endsWith('work:det-01'))
    .map(([,v])=>JSON.parse(v).value.steps[0])[0]??null);
  const api=new URL('api/',base).href;
  const errors=[];
  ctx.on('weberror',e=>errors.push(e.error().message));
  page.setDefaultTimeout(10000);
  await page.emulateMedia({reducedMotion:'reduce'});
  const created=page.waitForResponse(r=>r.url()===api+'auth/guest'&&r.request().method()==='POST'&&r.ok());
  await page.goto(base);
  const owner=(await (await created).json()).user;
  assert(owner.guest,'QA guest expected');
  let second;
  try {
    await button('开始一次练习').click();
    await first().fill('1+1=1');
    await button('拍照').click();
    await first().fill('1+1=2');
    assert(await saved()==='1+1=2','Photo chooser disabled text saving');
    await button('手写').click();
    const canvas=page.getByLabel('手写草稿画布');
    await canvas.click();
    await button('文字').click();
    await button('手写').click();
    assert(await button('撤销').isEnabled(),'Strokes lost when switching input');
    await button('找到我的卡点').click();
    await button('取消',page.getByRole('dialog',{name:'仅核验文字步骤？'})).click();
    assert(await button('撤销').isEnabled(),'Cancelling text submission dropped ink');
    await button('撤销').click();
    await button('文字').click();
    await page.reload();
    await button('继续上次推导').click();
    assert(await first().inputValue()==='1+1=2','Reload lost latest manual edit');
    second=await ctx.newPage();
    await second.goto(base);
    await button('继续上次推导',second).click();
    await first(second).fill('det(A)=5');
    await button('保留本页草稿').click();
    await button('取消').click();
    assert(await saved()==='det(A)=5','Cancel overwrote newer draft');
    await first().fill('2+2=4');
    assert(await saved()==='det(A)=5','Older edits replaced another page');
    await button('拍照').click();
    const sent=page.waitForResponse(r=>r.url()===api+'sessions'&&r.request().method()==='POST');
    await button('找到我的卡点').click();
    const submitted=await (await sent).json();
    assert(submitted.steps[0]==='2+2=4' && submitted.input_mode==='text','Wrong draft or source submitted');
    await button('这一步通过了，继续看指引').waitFor();
    assert(await page.locator('.upload-zone').count()===0,'File chooser stayed active after manual submission');
    assert(await saved()==='det(A)=5','Submitting a stale page cleared a different draft');
    await second.close();
    second=null;

    await page.route(api+'me',r=>r.abort('internetdisconnected'),{times:1});
    await page.reload();
    await button('关闭消息').click();
    await button('重新连接').click();
    await button('继续上次推导').waitFor();
    await button('账号与设置').click();
    const dialog=page.getByRole('dialog',{name:'账号与设置'});
    const server=dialog.locator('#server-url');
    const save=button('保存',dialog);
    await server.fill(base+'kadian'+String.fromCharCode(96)+'，即可连接云端');
    await save.click();
    await dialog.getByText(/请移除说明文字/).waitFor();
    let requests=0;
    const bad=new URL('other/api/health',base).href;
    await page.route(bad,route=>{
      requests++;
      if(route.request().headers().authorization)errors.push('Health probe used account');
      return route.fulfill({json:{ok:true}});
    });
    await server.fill(new URL('other',base).href);
    await save.click();
    await dialog.getByText(/当前账号和草稿已保留/).waitFor();
    assert(requests===1 && await saved()==='det(A)=5','Invalid service discarded progress');
    await page.route(bad,async route=>route.fulfill({response:await page.request.get(api+'health')}));
    await save.click();
    await page.getByRole('dialog',{name:'切换学习服务？'}).getByRole('button',{name:'取消',exact:true}).click();
    assert(await saved()==='det(A)=5','Cancelled service switch discarded work');
    await page.reload();
    await button('继续上次推导').click();
    assert(await first().inputValue()==='det(A)=5','Draft not recoverable');
    assert(errors.length===0,errors.join(','));
    return {inputSwitch:true,ink:true,conflict:true,lateSubmit:true,retry:true,invalidService:true,cancelSwitch:true};
  } finally {
    if(second)await second.close();
    await page.evaluate(async ({api,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const me=await (await fetch(api+'me',{headers})).json();
      if(!me.guest || me.id!==id)throw Error('QA identity changed');
      const response=await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})});
      if(!response.ok)throw Error('QA cleanup failed');
      localStorage.removeItem('stuck-coach-token');
    },{api,id:owner.id});
  }
}
