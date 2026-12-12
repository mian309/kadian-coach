async(page,base='http://127.0.0.1:8769')=>{
 const errors=[];page.on('pageerror',error=>errors.push(String(error)));
 let next=Date.now();const pace=async route=>{const at=Math.max(next,Date.now());next=at+300;await new Promise(resolve=>setTimeout(resolve,Math.max(0,at-Date.now())));await route.continue();};
 await page.context().route('**/api/**',pace);
 await page.emulateMedia({reducedMotion:'reduce'});await page.setViewportSize({width:1440,height:1050});await page.goto(base);
 await page.getByRole('button',{name:'开始一次练习',exact:true}).waitFor();
 await page.keyboard.press('Tab');if(!await page.locator('.skip-content').evaluate(el=>el===document.activeElement))throw new Error('Skip link unavailable');
 await page.keyboard.press('Enter');if(!await page.locator('#learning-content').evaluate(el=>el===document.activeElement))throw new Error('Skip target not focused');
 const navigate=async(name,width)=>{if(width<=760)await page.getByRole('button',{name:'展开导航',exact:true}).click();await page.getByRole('navigation',{name:'主导航',exact:true}).getByRole('button',{name,exact:true}).click();};
 const layouts=[];
 for(const width of [1440,1024,768,390,360]){
   await page.setViewportSize({width,height:width<761?844:1050});
   for(const name of ['学习概览','期末复习','练习题库','知识实验室','卡点诊断','独立练习','错题复盘','学习记录','课程资料']){
     await navigate(name,width);
     const current=page.locator('.sidebar nav [aria-current=page]');
     if(await current.count()!==1 || (await current.locator('span').textContent())!==name)throw new Error('Current navigation missing');
     const marker={'学习概览':'.spot-start','知识实验室':'.studio-layout','练习题库':'.exercise-tile','期末复习':'.exam-tabs','错题复盘':'.review-desk'}[name];
     if(marker)await page.locator(marker).first().waitFor();
     const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
     if(overflow)throw new Error(`Overflow ${name} ${width}`);
     if(name==='学习概览'){
       const clipped=await page.locator('.spot-copy h2').evaluate(el=>el.scrollWidth>el.clientWidth+1);
       if(clipped)throw new Error(`Hero clipped ${width}`);
       if(width===1440||width===390)await page.screenshot({path:`output/playwright/study-home-${width}.png`,animations:'disabled'});
     }
     if(name==='知识实验室'){
       for(let module=0;module<4;module++){
         await page.locator('.workshop-switcher button').nth(module).click();
         if(module===3)await page.locator('.elimination-stage').waitFor();
         if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw new Error(`Module overflow ${module} ${width}`);
         if(module===3&&(width===1440||width===390))await page.screenshot({path:`output/playwright/study-training-${width}.png`,animations:'disabled'});
       }
     }
     if(await page.locator('.katex-error').count())throw new Error(`Math render failure ${name}`);
     layouts.push({width,page:name});
   }
 }
 await page.getByRole('button',{name:'手机导航：知识',exact:true}).click();
 if(await page.getByRole('button',{name:'手机导航：知识',exact:true}).getAttribute('aria-current')!=='page')throw new Error('Knowledge mobile entry failed');
 await page.evaluate(async()=>{const prefix=document.querySelector('meta[name="coach-api-base"]')?.content||'';const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};const me=await(await fetch(prefix+'/api/me',{headers})).json();const deleted=await fetch(prefix+'/api/account',{method:'DELETE',headers,body:JSON.stringify({account_id:me.id})});if(!deleted.ok)throw new Error('Cleanup failed');localStorage.removeItem('stuck-coach-token');});
 await page.context().unroute('**/api/**',pace);
 if(errors.length)throw new Error(JSON.stringify(errors));
 return {pageLayouts:layouts.length,widths:[1440,1024,768,390,360],workshopLayouts:20,skipLink:true,currentNavigation:true,mobileKnowledgeEntry:true,heroClipping:false,overflow:false,mathErrors:0,errors,testAccountRemoved:true};
}
