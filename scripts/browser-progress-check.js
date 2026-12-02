async(page,base='http://127.0.0.1:8769')=>{
 // Pace all tabs like a person; production deliberately limits API bursts.
 let nextRequest=Date.now();const pace=async route=>{const at=Math.max(Date.now(),nextRequest);nextRequest=at+300;await new Promise(resolve=>setTimeout(resolve,Math.max(0,at-Date.now())));await route.continue();};
 await page.context().route('**/api/**',pace);
 const errors=[];page.on('pageerror',error=>errors.push(String(error)));
 await page.setViewportSize({width:1440,height:1050});await page.goto(base);
 const enter=async()=>{await page.getByRole('button',{name:'知识实验室',exact:true}).click();await page.locator('.workshop-switcher button').nth(3).click();await page.locator('.elimination-stage').waitFor();};
 await enter();
 const action=async(name)=>{const pending=page.waitForResponse(r=>r.url().endsWith('/api/elimination/progress')&&r.request().method()==='POST');await page.getByRole('button',{name,exact:true}).click();const response=await pending;return {status:response.status(),data:await response.json()};};
 const fill=async(values)=>{for(let i=0;i<values.length;i++)await page.getByRole('textbox',{name:`目标行结果第 ${i+1} 列`,exact:true}).fill(values[i]);};
 await fill(['0','1','2']);let response=await action('核验并执行');if(!response.data.accepted)throw new Error('Initial save failed');
 await page.reload();await enter();
 if(await page.locator('.elimination-history button').count()!==2)throw new Error('Reload lost history');
 if(!await page.locator('.training-feedback').textContent().then(t=>t.includes('已随账号保存')))throw new Error('Save status missing');
 const second=await page.context().newPage();await second.goto(base);await second.getByRole('button',{name:'知识实验室',exact:true}).click();await second.locator('.workshop-switcher button').nth(3).click();await second.locator('.elimination-stage').waitFor();
 await action('撤销最近一步');
 const pending=second.waitForResponse(r=>r.url().endsWith('/api/elimination/progress')&&r.request().method()==='POST');await second.getByRole('button',{name:'撤销最近一步',exact:true}).click();if((await pending).status()!==409)throw new Error('Concurrent stale update not rejected');
 await second.getByRole('button',{name:'重新载入保存进度',exact:true}).click();await second.waitForFunction(()=>document.querySelectorAll('.elimination-history button').length===1);await second.close();
 const loaded=page.waitForResponse(r=>r.url().includes('/api/elimination/progress/unique?mode=independent'));
 await page.getByRole('button',{name:'独立挑战 换一组数据，靠自己完成消元',exact:true}).click();await loaded;
 await page.waitForFunction(()=>document.querySelector('.elimination-stage annotation')?.textContent.includes('2&1&5'));
 if(await page.getByRole('button',{name:'需要一点提示',exact:true}).count()||await page.getByRole('button',{name:'演示本步（不算自主完成）',exact:true}).count())throw new Error('Independent assistance exposed');
 await page.getByRole('textbox',{name:'行变换倍数',exact:true}).fill('-1/2');await fill(['0','1/2','1/2']);response=await action('核验并执行');
 if(!response.data.accepted||response.data.version!==1||response.data.next_hint)throw new Error('Independent task data/save failed');
 await page.getByRole('combobox',{name:'行变换操作',exact:true}).selectOption('scale');await page.getByRole('textbox',{name:'行变换倍数',exact:true}).fill('2');await fill(['0','1','1']);response=await action('核验并执行');
 await page.getByRole('combobox',{name:'行变换操作',exact:true}).selectOption('add');await page.getByRole('combobox',{name:'目标行',exact:true}).selectOption('0');await page.getByRole('combobox',{name:'来源行',exact:true}).selectOption('1');await page.getByRole('textbox',{name:'行变换倍数',exact:true}).fill('-1');await fill(['2','0','4']);response=await action('核验并执行');
 await page.getByRole('combobox',{name:'行变换操作',exact:true}).selectOption('scale');await page.getByRole('textbox',{name:'行变换倍数',exact:true}).fill('1/2');await fill(['1','0','2']);response=await action('核验并执行');
 if(response.data.summary.solution.join(',')!=='2,1'||response.data.assisted_steps)throw new Error('Independent completion failed');
 await page.setViewportSize({width:390,height:844});await page.locator('.training-modes').scrollIntoViewIfNeeded();await page.screenshot({path:'output/playwright/v1.6-progress-mobile.png',animations:'disabled'});
 if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw new Error('Mobile overflow');
 await page.setViewportSize({width:1440,height:1050});await page.locator('.elimination-lab').scrollIntoViewIfNeeded();await page.screenshot({path:'output/playwright/v1.6-progress-desktop.png',animations:'disabled'});
 await page.getByRole('button',{name:'引导跟练 可提示、可演示，先把方法练熟',exact:true}).click();await page.waitForFunction(()=>document.querySelectorAll('.elimination-history button').length===1);if(await page.locator('.elimination-conclusion').count())throw new Error('Mode history leaked');
 await page.evaluate(async()=>{const prefix=document.querySelector('meta[name="coach-api-base"]')?.content||'';const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};const me=await(await fetch(prefix+'/api/me',{headers})).json();const deleted=await fetch(prefix+'/api/account',{method:'DELETE',headers,body:JSON.stringify({account_id:me.id})});if(!deleted.ok)throw new Error('Cleanup failed');localStorage.removeItem('stuck-coach-token');});
 if(errors.length)throw new Error(JSON.stringify(errors));
 await page.context().unroute('**/api/**',pace);
 return {reloadRestored:true,twoWindowConflict:409,reloadConflictResolved:true,independentNewMatrix:true,noHintsOrDemo:true,independentCompleted:true,modesSeparated:true,mobileOverflow:false,testAccountRemoved:true,errors};
}
