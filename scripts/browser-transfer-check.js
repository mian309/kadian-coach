async(page,base='http://127.0.0.1:8769')=>{
 if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Local fixture required');
 const created=page.waitForResponse(r=>r.url().endsWith('/api/auth/guest')&&r.request().method()==='POST');
 const errors=[];page.on('pageerror',error=>errors.push(String(error)));
 let next=Date.now();const pace=async route=>{const at=Math.max(Date.now(),next);next=at+300;await new Promise(resolve=>setTimeout(resolve,Math.max(0,at-Date.now())));await route.continue();};
 await page.context().route('**/api/**',pace);
 await page.emulateMedia({reducedMotion:'reduce'});await page.setViewportSize({width:1440,height:1050});await page.goto(base);
 await page.getByRole('button',{name:'开始一次练习',exact:true}).waitFor();
 const cards=await page.evaluate(async()=>{const prefix=document.querySelector('meta[name="coach-api-base"]')?.content||'';return (await (await fetch(prefix+'/api/knowledge')).json()).filter(card=>card.extension);});
 const owner=(await (await created).json()).user;
 if(!owner.guest)throw Error('Use a fresh test context');
 await page.getByRole('navigation',{name:'主导航'}).getByRole('button',{name:'知识实验室',exact:true}).click();
 if(cards.length!==5)throw Error('Expected five transfer lessons');
 let steps=0,quizzes=0,repairs=0;
 for(let i=0;i<cards.length;i++){
   const content=cards[i].extension;
   await page.locator('.lesson-nav button').nth(i).click();await page.getByRole('button',{name:'推导与迁移',exact:true}).click();
   const lesson=page.locator('.transfer-lesson');
   if(await lesson.locator('.transfer-principles details').count()!==2)throw new Error('Principles missing');
   await lesson.locator('.transfer-principles details').nth(1).locator('summary').click();
   for(let j=0;j<2;j++){
     const example=lesson.locator('.transfer-example').nth(j);await example.locator('summary').click();
     if(await example.locator('.transfer-steps li').count()!==1)throw new Error('Example should reveal gradually');
     for(let k=0;k<3;k++)await example.getByRole('button',{name:'继续这道推导',exact:true}).click();
     if(await example.locator('.transfer-steps li').count()!==4||await example.locator('.transfer-takeaway').count()!==1)throw new Error('Example incomplete');
     steps+=4;
   }
   const repair=lesson.locator('.transfer-repair');
   await repair.locator('.transfer-options button').nth((content.repair.answer+1)%3).click();
   if(await repair.locator('.transfer-answer.retry').count()!==1)throw new Error('Wrong repair not explained');
   await repair.locator('.transfer-options button').nth(content.repair.answer).click();
   if(await repair.locator('.transfer-answer.correct').count()!==1)throw new Error('Repair answer failed');repairs++;
   if(await lesson.locator('.transfer-question').count()!==2)throw new Error('Default foundational level failed');
   await lesson.locator('.transfer-levels button').nth(2).click();
   if(await lesson.locator('.transfer-question').count()!==2)throw new Error('Transfer filter failed');
   await lesson.locator('.transfer-levels button').nth(3).click();
   const first=lesson.locator('.transfer-question').first();
   await first.locator('.transfer-options button').nth((content.questions[0].answer+1)%3).click();
   await first.getByRole('button',{name:'回看这一题的依据',exact:true}).click();
   const ref=lesson.locator('.transfer-principles details').nth(content.questions[0].reference);
   if(!await ref.evaluate(el=>el.open)||!await ref.locator('summary').evaluate(el=>el===document.activeElement))throw new Error('Reason reference failed');
   for(let q=0;q<6;q++)await lesson.locator('.transfer-question').nth(q).locator('.transfer-options button').nth(content.questions[q].answer).click();
   if(await lesson.locator('.transfer-question .transfer-answer.correct').count()!==6)throw new Error('Quiz correctness feedback failed');quizzes+=6;
   await page.getByRole('button',{name:'概念与方法',exact:true}).click();await page.getByRole('button',{name:'推导与迁移',exact:true}).click();
   if(await lesson.locator('.transfer-question .transfer-answer.correct').count()!==6)throw new Error('Tab switch lost answers');
   const urls=await lesson.locator('.transfer-sources a').evaluateAll(items=>items.map(el=>el.href));
   if(!urls.length||urls.some(url=>!url.startsWith('https://textbooks.math.gatech.edu/ila/')))throw new Error('Source links missing');
   if(await page.locator('.katex-error').count())throw new Error('Math error in '+cards[i].id);
   for(const width of [768,390,360]){await page.setViewportSize({width,height:844});if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw new Error(`Overflow ${cards[i].id} ${width}`);}
   if(i===4){await lesson.locator('.transfer-example').first().scrollIntoViewIfNeeded();await page.screenshot({path:'output/playwright/v1.7-transfer-mobile.png',animations:'disabled'});}
   await page.setViewportSize({width:1440,height:1050});
   if(i===4){await lesson.locator('.transfer-example').first().scrollIntoViewIfNeeded();await page.screenshot({path:'output/playwright/v1.7-transfer-desktop.png',animations:'disabled'});}
   await lesson.getByRole('button',{name:'重新做本节自测与辨析',exact:true}).click();
   if(await lesson.locator('.transfer-answer').count())throw new Error('Reset left old feedback');
 }
 const search=page.getByRole('textbox',{name:'搜索知识内容',exact:true});
 await search.fill('特解 齐次解');
 const matches=await page.locator('.lesson-nav button strong').allTextContents();
 if(matches.length!==2||!matches.includes('矩阵的秩')||!matches.includes('齐次解与自由变量'))throw new Error('Deep reasoning search failed '+matches);
 await search.fill('订单');if(await page.locator('.lesson-nav button').count()!==1)throw new Error('Applied case search failed');
 await page.locator('.lesson-nav button').first().click();await page.getByRole('button',{name:'推导与迁移',exact:true}).click();
 if(!await page.locator('.transfer-intro h3').textContent().then(t=>t.includes('复合')))throw new Error('Search selected wrong concept');
 await page.locator('.transfer-practice>button').first().click();
 if(await page.getByRole('combobox',{name:'选择练习题目',exact:true}).inputValue()!==cards[1].extension.practice[0])throw new Error('Practice route failed');
 await page.evaluate(async ownerId=>{const prefix=document.querySelector('meta[name="coach-api-base"]')?.content||'';const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};const me=await(await fetch(prefix+'/api/me',{headers})).json();if(me.id!==ownerId)throw Error("Guest changed during test");const deleted=await fetch(prefix+'/api/account',{method:'DELETE',headers,body:JSON.stringify({account_id:me.id})});if(!deleted.ok)throw new Error('Cleanup failed');localStorage.removeItem('stuck-coach-token');},owner.id);
 await page.context().unroute('**/api/**',pace);if(errors.length)throw new Error(JSON.stringify(errors));
 return {concepts:cards.length,principles:10,examples:10,workedSteps:steps,selfChecks:quizzes,repairs,levelFilter:true,referenceFocus:true,tabStatePreserved:true,reset:true,search:true,practiceRoute:true,mobileWidths:[768,390,360],overflow:false,mathErrors:0,errors,testAccountRemoved:true};
}
