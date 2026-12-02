async (page) => {
  const errors=[];
  page.on('pageerror', error=>errors.push(String(error)));
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.goto('https://112.126.95.49/kadian/');
  await page.setViewportSize({width:1440,height:1050});
  await page.getByRole('button',{name:'开始一次练习',exact:true}).click();
  await page.getByRole('textbox',{name:'第 1 步',exact:true}).fill('det(A)=11');
  const pending=page.waitForResponse(r=>r.url().endsWith('/kadian/api/sessions') && r.request().method()==='POST');
  await page.getByRole('button',{name:'找到我的卡点',exact:true}).click();
  const response=await pending;
  const session=await response.json();
  if(session.diagnosis.first_issue!==0) throw new Error('Diagnosis did not detect incorrect determinant');
  await page.locator('.activity-pill').waitFor({state:'hidden'});
  await page.screenshot({path:'output/playwright/cloud-desktop.png',fullPage:true,animations:'disabled'});
  await page.setViewportSize({width:390,height:844});
  await page.screenshot({path:'output/playwright/cloud-mobile.png',fullPage:true,animations:'disabled'});
  const layout=await page.evaluate(()=>({width:innerWidth,contentWidth:document.documentElement.scrollWidth,mathErrors:document.querySelectorAll('.katex-error').length}));
  if(layout.contentWidth>layout.width || layout.mathErrors || errors.length) throw new Error(JSON.stringify({layout,errors}));
  await page.evaluate(async()=>{
    const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
    const me=await (await fetch('/kadian/api/me',{headers})).json();
    const deleted=await fetch('/kadian/api/account',{method:'DELETE',headers,body:JSON.stringify({account_id:me.id})});
    if(!deleted.ok) throw new Error('Test account cleanup failed');
    localStorage.removeItem('stuck-coach-token');
  });
  return {diagnosis:session.diagnosis.status,first_issue:session.diagnosis.first_issue,layout,errors,accountRemoved:true};
}
