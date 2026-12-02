async(page,base='http://127.0.0.1:8769')=>{
 const errors=[];page.on('pageerror',error=>errors.push(String(error)));
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.setViewportSize({width:1440,height:1050});await page.goto(base);
 await page.getByRole('button',{name:'开始一次练习',exact:true}).waitFor();
 await page.getByRole('button',{name:'知识实验室',exact:true}).click();
 for(let i=0;i<5;i++){
   await page.locator('.lesson-nav button').nth(i).click();
   if(await page.locator('.conditional-rules article').count()!==3)throw new Error('Missing conditional rules');
   await page.locator('.notation-dictionary summary').click();
   if(await page.locator('.notation-dictionary dt').count()!==3)throw new Error('Missing symbol explanations');
   await page.getByRole('button',{name:'看看为什么不成立',exact:true}).click();
   if(!await page.locator('.counterexample-reason').isVisible())throw new Error('Counterexample did not open');
   if(await page.locator('.katex-error').count())throw new Error('Formula failed in concept '+i);
   await page.setViewportSize({width:390,height:844});
   if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw new Error('Mobile overflow in concept '+i);
   if(i===4){await page.locator('.counterexample').scrollIntoViewIfNeeded();await page.screenshot({path:'output/playwright/v1.4-mobile.png',animations:'disabled'});}
   await page.setViewportSize({width:1440,height:1050});
 }
 await page.locator('.counterexample').screenshot({path:'output/playwright/v1.4-counterexample.png',animations:'disabled'});
 await page.locator('.concept-connections button').first().click();
 if(!(await page.locator('.lesson-nav button[aria-current="page"]').innerText()).includes('行变换'))throw new Error('Related concept route failed');
 const search=page.getByRole('textbox',{name:'搜索知识内容',exact:true});
 await search.fill('主元');
 const pivotMatches=await page.locator('.lesson-nav button').allTextContents();
 if(pivotMatches.length<3||!['行变换','逆矩阵','秩'].every(word=>pivotMatches.some(text=>text.includes(word))))throw new Error('Full text search failed');
 await search.fill('完全不存在123');
 await page.getByRole('heading',{name:'没有找到对应知识点',exact:true}).waitFor();
 await page.getByRole('button',{name:'查看全部知识点',exact:true}).click();
 if(await page.locator('.lesson-nav button').count()!==17)throw new Error('Search reset failed');
 await search.fill('DET(A)');
 if(await page.locator('.lesson-nav button').count()===0)throw new Error('Case insensitive formula search failed');
 await page.getByRole('button',{name:'清除知识搜索',exact:true}).click();
 await page.locator('.lesson-nav button').first().click();
 await page.getByRole('button',{name:'例题与自测',exact:true}).click();
 await page.getByRole('button',{name:'展开下一步',exact:true}).click();
 await page.locator('.deep-lesson .quiz-item').first().locator('.quiz-options button').nth(1).click();
 await page.getByRole('button',{name:'概念与方法',exact:true}).click();
 await page.getByRole('button',{name:'例题与自测',exact:true}).click();
 if(await page.locator('.worked-steps li').count()!==2||await page.locator('.deep-lesson .quiz-explanation.correct').count()!==1)throw new Error('Switching sections lost progress');
 await page.getByRole('button',{name:'概念与方法',exact:true}).click();
 await page.locator('.lesson-recap>summary').click();
 await page.locator('.concept-check>div>button').first().click();
 if(!await page.locator('.check-feedback.correct').isVisible())throw new Error('Original self check failed');
 await page.locator('.course-legacy-path>summary').click();
 await page.locator('.chapter-path>summary').click();
 await page.locator('.path-stages button').last().click();
 if(!(await page.locator('.lesson-nav button[aria-current="page"]').innerText()).includes('秩'))throw new Error('Chapter route failed');
 await page.setViewportSize({width:390,height:844});
 if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)||errors.length)throw new Error(JSON.stringify(errors));
 await page.evaluate(async()=>{
   const prefix=document.querySelector('meta[name="coach-api-base"]')?.content||'';
   const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
   const me=await(await fetch(prefix+'/api/me',{headers})).json();
   const result=await fetch(prefix+'/api/account',{method:'DELETE',headers,body:JSON.stringify({account_id:me.id})});
   if(!result.ok)throw new Error('Test account cleanup failed');localStorage.removeItem('stuck-coach-token');
 });
 return {concepts:5,conditionalRules:15,symbolExplanations:15,counterexamples:5,search:true,relatedNavigation:true,sectionProgressPreserved:true,originalSelfCheck:true,mobileOverflow:false,errors,testAccountRemoved:true};
}
