async(page,base='http://127.0.0.1:8769/')=>{
  if(!['127.0.0.1','localhost'].includes(new URL(base).hostname)) throw Error('Local isolate only');
  const ctx=page.context(), host='https://appassets.androidplatform.net';
  const state=await ctx.storageState();
  if(page.url()!=='about:blank'||state.origins.length||state.cookies.length)throw Error('Fresh browser context required');
  const btn=name=>page.getByRole('button',{name,exact:true});
  const faults=[]; let contact=0;
  page.on('pageerror',e=>faults.push(e.message));
  page.setDefaultTimeout(8500);
  await page.route('**/*',async route=>{
    const u=new URL(route.request().url());
    if(u.origin===host && !u.pathname.includes('/api/')) {
      const asset=u.pathname.replace(/^\/assets\//,'');
      const file=await page.request.get(new URL(asset==='index.html'?'':asset,base).href);
      return route.fulfill({response:file});
    }
    contact++;
    return route.abort('internetdisconnected');
  });
  await page.setViewportSize({width:360,height:800});
  await page.goto(host+'/assets/index.html');
  await btn('填入云端地址').click();
  if(contact!==0||await page.locator('#initial-server').inputValue()!=='https://112.126.95.49/kadian')throw Error('Unexpected initial access');
  await page.screenshot({path:'output/playwright/android-offline-first.png'});
  await btn('连接服务').click();
  await page.getByText(/未能连接到卡点教练/).first().waitFor();
  await page.screenshot({path:'output/playwright/android-offline-error.png'});
  await btn('关闭消息').click();
  if(contact!==1||!await btn('连接服务').isVisible()||faults.length)throw Error(JSON.stringify({contact,faults}));
  await page.setViewportSize({width:320,height:680});
  if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)) throw Error('Android layout');
  await btn('连接服务').click();
  await btn('关闭消息').waitFor();
  if(contact!==2 || faults.length)throw Error('Retry unavailable');
  return {initialCalls:0,fill:true,offlineRecovered:true};
}
