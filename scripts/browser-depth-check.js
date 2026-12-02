async(page,base='http://127.0.0.1:8769')=>{
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 await page.emulateMedia({reducedMotion:'reduce'});await page.goto(base);await page.setViewportSize({width:1440,height:1050});
 await page.getByRole('button',{name:'开始一次练习',exact:true}).waitFor();
 await page.getByRole('button',{name:'知识实验室',exact:true}).click();
 await page.locator('.chapter-path>summary').click();
 if(await page.locator('.path-stages button').count()!==5)throw new Error('Learning route missing');
 const answers=[[1,0,2],[0,1,2],[1,2,0],[1,2,0],[0,1,2]];
 for(let i=0;i<5;i++){
   await page.locator('.lesson-nav button').nth(i).click();
   await page.getByRole('button',{name:'例题与自测',exact:true}).click();
   if(await page.locator('.worked-steps li').count()!==1)throw new Error('Example should start with one step');
   await page.getByRole('button',{name:'展开下一步',exact:true}).click();
   await page.getByRole('button',{name:'展开下一步',exact:true}).click();
   if(await page.locator('.worked-steps li').count()!==3)throw new Error('Example expansion failed');
   for(let j=0;j<3;j++)await page.locator('.deep-lesson .quiz-item').nth(j).locator('.quiz-options button').nth(answers[i][j]).click();
   if(await page.locator('.deep-lesson .quiz-explanation.correct').count()!==3)throw new Error('Consolidation feedback failed');
   await page.locator('.lesson-faq summary').first().click();
   if(await page.locator('.related-practice>button').count()!==3)throw new Error('Practice links missing');
   if(await page.locator('.katex-error').count())throw new Error('Math rendering error in lesson '+i);
 }
 const slider=page.getByRole('slider',{name:'改变相关性参数 t'});
 await slider.focus();await slider.press('Home');
 for(let i=0;i<4;i++)await slider.press('ArrowRight');
 if(await slider.inputValue()!=='4'||!(await page.locator('.experiment-output').innerText()).includes('不可逆'))throw new Error('Rank experiment failed');
 await page.locator('.worked-example').screenshot({path:'output/playwright/v1.3-example.png',animations:'disabled'});
 await page.setViewportSize({width:390,height:844});
 await page.locator('.worked-example').scrollIntoViewIfNeeded();
 await page.screenshot({path:'output/playwright/v1.3-mobile.png',animations:'disabled'});
 const layout=await page.evaluate(()=>({width:innerWidth,contentWidth:document.documentElement.scrollWidth,mathErrors:document.querySelectorAll('.katex-error').length}));
 if(layout.width!==layout.contentWidth||layout.mathErrors||errors.length)throw new Error(JSON.stringify({layout,errors}));
 await page.locator('.related-practice>button').first().click();
 if(await page.getByRole('combobox',{name:'选择练习题目'}).inputValue()!=='rank-02')throw new Error('Wrong practice route');
 await page.getByRole('textbox',{name:'第 1 步',exact:true}).fill('rank(A)=1');
 const diagnosis=page.waitForResponse(r=>r.url().endsWith('/api/sessions')&&r.request().method()==='POST');
 await page.getByRole('button',{name:'找到我的卡点',exact:true}).click();await diagnosis;
 await page.locator('.activity-pill').waitFor({state:'hidden'});
 const hint=page.waitForResponse(r=>r.url().endsWith('/hints')&&r.request().method()==='POST');
 await page.getByRole('button',{name:/回忆概念/}).click();
 if(!(await (await hint).json()).text.includes('零矩阵'))throw new Error('Contextual hint missing');
 await page.getByRole('button',{name:'回到概念讲解',exact:true}).click();
 if(!(await page.locator('.lesson-nav button[aria-current="page"]').innerText()).includes('秩'))throw new Error('Wrong concept from workspace');
 await page.getByRole('button',{name:'继续当前推导',exact:true}).click();
 if(await page.getByRole('textbox',{name:'第 1 步',exact:true}).inputValue()!=='rank(A)=1')throw new Error('Work lost after lesson');
 await page.getByRole('button',{name:'手机导航：复盘',exact:true}).click();
 if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw new Error('Review mobile overflow');
 await page.getByRole('button',{name:'回顾这个概念',exact:true}).first().click();
 if(!(await page.locator('.lesson-nav button[aria-current="page"]').innerText()).includes('秩'))throw new Error('Wrong concept from review');
 await page.evaluate(async()=>{
   const prefix=document.querySelector('meta[name="coach-api-base"]')?.content||'';
   const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
   const me=await(await fetch(prefix+'/api/me',{headers})).json();
   const deleted=await fetch(prefix+'/api/account',{method:'DELETE',headers,body:JSON.stringify({account_id:me.id})});
   if(!deleted.ok)throw new Error('Test account cleanup failed');localStorage.removeItem('stuck-coach-token');
 });
 return {lessons:5,workedSteps:15,consolidationChecks:15,route:true,rankExperiment:true,contextualHints:true,conceptReturnLinks:true,layout,errors,testAccountRemoved:true};
}
