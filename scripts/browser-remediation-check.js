async(page,base='http://127.0.0.1:8769')=>{
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 let next=Date.now();const pace=async route=>{const at=Math.max(next,Date.now());next=at+350;await new Promise(r=>setTimeout(r,Math.max(0,at-Date.now())));await route.continue();};
 await page.context().route('**/api/**',pace);await page.emulateMedia({reducedMotion:'reduce'});await page.setViewportSize({width:1440,height:1050});
 await page.goto(base);await page.getByRole('button',{name:'开始一次练习',exact:true}).waitFor();
 const request=async(path,method='GET',body)=>page.evaluate(async({path,method,body})=>{
  const prefix=document.querySelector('meta[name="coach-api-base"]')?.content||'';
  const response=await fetch(prefix+'/api'+path,{method,headers:{Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
  if(!response.ok)throw new Error(path+': '+response.status+' '+await response.text());return response.json();
 },{path,method,body});
 const owner=await request('/me');if(!owner.guest)throw new Error('Isolated QA guest required');
 const nav=async name=>page.getByRole('navigation',{name:'主导航',exact:true}).getByRole('button',{name,exact:true}).click();
 const layouts=async label=>{for(const width of [1440,768,390,360]){await page.setViewportSize({width,height:900});if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw new Error('Overflow '+label+' '+width);}await page.setViewportSize({width:1440,height:1050});};
 const submit=async choices=>{const draft=await request('/exam/attempts','POST',{scope:['determinant']});const answers=Object.fromEntries(draft.questions.map((q,i)=>[q.id,{choice:choices[i][0],confidence:choices[i][1]}]));return request('/exam/attempts/'+draft.id,'PUT',{expected_version:draft.version,answers,submit:true});};
 try{
  const catalog=await request('/course'),knowledge=await request('/knowledge'),exercises=await request('/exercises');
  if(catalog.synthesis_cases.length!==6||Object.keys(catalog.misconceptions).length!==17)throw new Error('Missing knowledge expansion');
  await nav('期末复习');await page.getByRole('button',{name:'补弱清单',exact:true}).click();
  await page.getByRole('heading',{name:'先做一次检测，找到值得补的地方',exact:true}).waitFor();
  await submit([[0,'sure'],[0,'sure']]); // Known original A questions: correct choices are 1,2.
  await submit([[1,'unsure'],[3,'sure']]); // Original B: determinant 7; det(2A)=24.
  await page.getByRole('button',{name:'刷新进度',exact:true}).click();await page.locator('.remediation-questions>details').first().waitFor();
  if(await page.locator('.remediation-questions>details').count()!==3)throw new Error('Earlier exam mistakes disappeared');
  await page.locator('.remediation-questions>details>summary').first().click();await layouts('mistakes expanded');
  await page.screenshot({path:'output/playwright/v1.10-remediation-desktop.png',animations:'disabled'});
  await page.getByRole('button',{name:/^答对但把握不足/}).click();if(await page.locator('.remediation-questions>details').count()!==1)throw new Error('Signal filter');
  await page.getByRole('button',{name:'检测这些薄弱专题',exact:true}).click();
  if(await page.locator('.course-check-scope').getByLabel(catalog.topics.determinant.title,{exact:true}).isChecked()!==true)throw new Error('Weak topic recheck scope');
  await page.getByRole('button',{name:'按所选范围再检测',exact:true}).click();await page.locator('.exam-question').waitFor();
  for(const [i,choice] of [1,2].entries()){
   await page.locator('.exam-options input').nth(choice).check();await page.locator('.exam-confidence input').first().check();
   await page.getByRole('button',{name:i===0?'保存并下一题':'提交整套，查看解析',exact:true}).click();
   if(i===0)await page.getByText('第 2 / 2 题',{exact:false}).waitFor();
  }
  await page.locator('.exam-report-score').waitFor();await page.getByRole('button',{name:'补弱清单',exact:true}).click();
  await page.waitForFunction(()=>document.querySelectorAll('.remediation-questions>details').length===1);
  await page.setViewportSize({width:390,height:844});await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:'output/playwright/v1.10-remediation-mobile.png',animations:'disabled'});await page.setViewportSize({width:1440,height:1050});
  // Plan chooses the real outstanding attempt, keeps the assignment and checks that exercise.
  await request('/sessions','POST',{exercise_id:'det-02',steps:['det(A)=999']});
  await page.getByRole('button',{name:'制定复习计划',exact:true}).click();
  await page.locator('.exam-plan-editor').getByRole('button',{name:'清空选择',exact:true}).click();
  await page.locator('.exam-plan-editor').getByLabel(catalog.topics.determinant.title,{exact:true}).check();
  await page.getByRole('button',{name:'生成我的复习计划',exact:true}).click();await page.getByRole('heading',{name:'今天，从这里开始',exact:true}).waitFor();
  let state=await request('/exam');if(state.plan.tasks.find(t=>t.kind==='exercise').exercise_id!=='det-02')throw new Error('Plan did not choose current difficulty');
  await page.getByRole('button',{name:'复习日程',exact:true}).click();
  const task=page.locator('.exam-task').filter({has:page.getByRole('heading',{name:'行列式 · 写出推导',exact:true})});await task.getByRole('button',{name:'开始任务',exact:true}).click();
  if(await page.getByRole('combobox',{name:'选择练习题目',exact:true}).inputValue()!=='det-02')throw new Error('Plan started wrong exercise');
  const a=exercises.find(e=>e.id==='det-02').matrices.A;const result=a[0][0]*a[1][1]-a[0][1]*a[1][0];
  await page.getByRole('textbox',{name:'第 1 步',exact:true}).fill('det(A)='+result);await page.getByRole('button',{name:'找到我的卡点',exact:true}).click();await page.getByRole('button',{name:'进入独立检验',exact:true}).waitFor();
  await page.getByRole('button',{name:'返回复习安排',exact:true}).click();await page.getByRole('heading',{name:'今天，从这里开始',exact:true}).waitFor();
  state=await request('/exam');if(!state.plan.tasks.find(t=>t.kind==='exercise').done)throw new Error('Planned exercise evidence missing');
  await request('/sessions','POST',{exercise_id:'det-03',steps:['det(A)=999']});
  await page.getByRole('button',{name:'调整复习计划',exact:true}).click();await page.getByRole('button',{name:'保存并从今天重排',exact:true}).click();await page.getByRole('heading',{name:'今天，从这里开始',exact:true}).waitFor();
  state=await request('/exam');if(state.plan.tasks.find(t=>t.kind==='exercise').exercise_id!=='det-02'||!state.plan.tasks.find(t=>t.kind==='exercise').done)throw new Error('Replan switched assignment');
  await nav('知识实验室');
  for(let i=0;i<knowledge.length;i++){
   await page.locator('.lesson-nav button').nth(i).click();await page.locator('.misconception-card summary').click();
   if(!await page.locator('.misconception-card details>p').isVisible())throw new Error('Missing misconception answer');await layouts('misconception '+knowledge[i].id);
  }
  await page.getByRole('button',{name:'综合串讲',exact:true}).click();await page.locator('.synthesis-picker button').first().waitFor();
  let steps=0;for(const item of catalog.synthesis_cases){
   await page.getByRole('navigation',{name:'筛选综合案例章节',exact:true}).getByRole('button',{name:'全部章节',exact:true}).click();
   await page.getByRole('navigation',{name:'选择综合案例',exact:true}).getByRole('button',{name:new RegExp(item.title.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'))}).click();
   for(let i=1;i<4;i++)await page.getByRole('button',{name:'继续推下一步',exact:true}).click();
   if(await page.locator('.synthesis-steps>li').count()!==4)throw new Error('Missing synthesis steps');steps+=4;
   await page.getByRole('textbox',{name:'综合案例迁移思考',exact:true}).fill('先检查条件，再讨论零与非零的情形。');await page.getByText('展开参考思路',{exact:true}).click();
   if(await page.locator('.katex-error').count())throw new Error('Synthesis math '+item.id);
   await layouts('synthesis '+item.id);
  }
  await page.locator('.synthesis-reading').scrollIntoViewIfNeeded();await page.screenshot({path:'output/playwright/v1.10-synthesis-desktop.png',animations:'disabled'});
  await page.setViewportSize({width:390,height:844});await page.locator('.synthesis-transfer').scrollIntoViewIfNeeded();await page.screenshot({path:'output/playwright/v1.10-synthesis-mobile.png',animations:'disabled'});await page.setViewportSize({width:1440,height:1050});
  await page.locator('.synthesis-connections button').first().click();await page.locator('.misconception-card').waitFor();
  if(await page.locator('.synthesis-reading').count())throw new Error('Concept return failed');
  if(errors.length)throw new Error(JSON.stringify(errors));
  return {misconceptions:17,synthesisCases:6,steps,latestQuestionResolution:true,priorReportsRetained:true,signalFilters:true,targetedRecheck:true,planChoosesError:true,planAssignmentFrozen:true,plannedEvidence:true,widths:[1440,768,390,360],mathErrors:0,errors,testAccountRemoved:true};
 }finally{await request('/account','DELETE',{account_id:owner.id});await page.evaluate(()=>localStorage.removeItem('stuck-coach-token'));await page.context().unroute('**/api/**',pace);}
}
