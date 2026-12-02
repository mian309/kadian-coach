async(page,base='http://127.0.0.1:8769')=>{
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 let next=Date.now();const pace=async route=>{const at=Math.max(Date.now(),next);next=at+350;await new Promise(r=>setTimeout(r,Math.max(0,at-Date.now())));await route.continue();};
 await page.context().route('**/api/**',pace);
 await page.emulateMedia({reducedMotion:'reduce'});await page.setViewportSize({width:1440,height:1050});
 await page.goto(base);await page.getByRole('button',{name:'开始一次练习',exact:true}).waitFor();
 const request=async(path,method='GET',body)=>page.evaluate(async({path,method,body})=>{
  const prefix=document.querySelector('meta[name="coach-api-base"]')?.content||'';
  const response=await fetch(prefix+'/api'+path,{method,headers:{Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
  if(!response.ok)throw new Error(path+': '+response.status);return response.json();
 },{path,method,body});
 const owner=await request('/me');if(!owner.guest)throw new Error('Browser QA must use isolated guest');
 try{
  await page.getByRole('button',{name:'进入期末复习',exact:true}).click();
  await page.getByRole('heading',{name:'把复习，安排到每一步。'}).waitFor();
  await page.getByRole('button',{name:'制定我的复习计划',exact:true}).click();
  const legacy=['determinant','matrix-product','row-operation','invertibility','rank'];
  const initial=await request('/exam');
  await page.locator('.exam-plan-editor').getByRole('button',{name:'清空选择',exact:true}).click();
  for(const id of legacy)await page.locator('.exam-plan-editor').getByLabel(initial.topics[id].title,{exact:true}).check();
  await page.getByRole('button',{name:'生成我的复习计划',exact:true}).click();
  await page.getByRole('heading',{name:'今天，从这里开始'}).waitFor();
  let state=await request('/exam');if(state.plan.tasks.length!==21)throw new Error('Expected 21 tasks');
  await page.screenshot({path:'output/playwright/v1.9-exam-desktop.png',animations:'disabled'});
  await page.getByRole('button',{name:'考前速记',exact:true}).click();
  let recalls=0;
  for(const [id,card] of Object.entries(state.cards).filter(([id])=>legacy.includes(id))){
   await page.locator('.exam-card-picker').getByRole('button',{name:card.title,exact:true}).click();
   if(await page.locator('.exam-recall details').count()!==3)throw new Error('Missing recall material '+id);
   for(let j=0;j<3;j++){await page.locator('.exam-recall summary').nth(j).click();recalls++;}
   if(await page.locator('.katex-error').count())throw new Error('Formula render failure '+id);
   for(const width of [768,390,360]){await page.setViewportSize({width,height:844});if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw new Error('Card overflow '+id+' '+width);}
   await page.setViewportSize({width:1440,height:1050});
  }
  await page.getByRole('button',{name:'我已读完并核对条件',exact:true}).click();
  await page.getByRole('button',{name:'撤销：补条件',exact:true}).waitFor();
  state=await request('/exam');if(state.evidence.rank.independent!==0)throw new Error('Reading inflated evidence');
  await page.getByRole('button',{name:'章节摸底',exact:true}).click();
  await page.locator('.course-check-scope').getByRole('button',{name:'清空选择',exact:true}).click();
  for(const id of legacy)await page.locator('.course-check-scope').getByLabel(initial.topics[id].title,{exact:true}).check();
  await page.getByRole('button',{name:'开始章节摸底',exact:true}).click();
  await page.locator('.exam-question').waitFor();
  // Deliberately mix confidence and correctness; browser checks must not fetch hidden keys.
  const choices=[0,2,2,0,1,3,1,2,1,3];
  for(let i=0;i<10;i++){
   await page.locator('.exam-options input').nth(choices[i]).check();
   await page.locator('.exam-confidence input').nth(i===2?2:0).check();
   if(i<9)await page.getByRole('button',{name:'保存并下一题',exact:true}).click();
   else await page.getByRole('button',{name:'提交整套，查看解析',exact:true}).click();
   if(i===0){
    await page.getByText('第 2 / 10 题',{exact:false}).waitFor();
    await page.reload();await page.getByRole('button',{name:'进入期末复习',exact:true}).click();await page.getByRole('button',{name:/^章节摸底/}).click();
    await page.getByText('第 2 / 10 题',{exact:false}).waitFor();
   }
   if(i<9)await page.getByText(`第 ${i+2} / 10 题`,{exact:false}).waitFor();
   if(i===3){await page.setViewportSize({width:390,height:844});await page.screenshot({path:'output/playwright/v1.9-quiz-mobile.png',animations:'disabled'});await page.setViewportSize({width:1440,height:1050});}
  }
  await page.locator('.exam-report-score').waitFor();
  state=await request('/exam');
  if(state.latest.report.correct!==9||state.latest.report.items[0].signal!=='confident_error'||state.latest.report.items[2].signal!=='fragile_correct')throw new Error('Confidence diagnosis incorrect');
  await page.locator('.exam-explanations summary').first().click();
  await page.getByRole('button',{name:'按这次结果调整计划',exact:true}).click();
  await page.getByRole('button',{name:'保存并从今天重排',exact:true}).click();
  await page.getByRole('heading',{name:'今天，从这里开始'}).waitFor();
  state=await request('/exam');if(!state.plan.tasks.find(t=>t.id==='read:rank').done)throw new Error('Replan lost reading');
  await page.getByRole('button',{name:'复习日程',exact:true}).click();
  for(const width of [1440,768,390,360]){await page.setViewportSize({width,height:900});if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw new Error('Schedule overflow '+width);}
  await page.setViewportSize({width:1440,height:1050});
  // Complete a real written exercise, then prove it updates plan evidence.
  const exerciseRow=page.locator('.exam-task').filter({has:page.getByRole('heading',{name:'行列式 · 写出推导',exact:true})});
  await exerciseRow.getByRole('button',{name:'开始任务',exact:true}).click();
  await page.getByRole('button',{name:'返回复习安排',exact:true}).waitFor();
  if(await page.getByRole('combobox',{name:'选择练习题目',exact:true}).inputValue()!=='det-01')throw new Error('Wrong exercise route');
  await request('/sessions','POST',{exercise_id:'det-01',steps:['det(A) = 5']});
  await page.getByRole('button',{name:'返回复习安排',exact:true}).click();
  await page.getByRole('heading',{name:'今天，从这里开始'}).waitFor();
  state=await request('/exam');if(!state.plan.tasks.find(t=>t.id==='exercise:determinant').done)throw new Error('Written evidence not reflected');
  await page.getByRole('button',{name:'复习日程',exact:true}).click();
  const independent=page.locator('.exam-task').filter({has:page.getByRole('heading',{name:'行列式 · 换题独立做',exact:true})});
  await independent.getByRole('button',{name:'开始任务',exact:true}).click();
  await page.getByRole('button',{name:'返回复习安排',exact:true}).waitFor();
  if(!await page.locator('.practice-page').count()&&!await page.getByText('独立练习',{exact:false}).count())throw new Error('Independent route failed');
  await page.getByRole('button',{name:'返回复习安排',exact:true}).click();
  await page.getByRole('heading',{name:'今天，从这里开始'}).waitFor();
  // A response arriving after navigation must not pull the student back to the old task.
  await page.getByRole('button',{name:'复习日程',exact:true}).click();
  let release,received,finished;
  const held=new Promise(resolve=>release=resolve),seen=new Promise(resolve=>received=resolve),done=new Promise(resolve=>finished=resolve);
  const delayVariant=async route=>{const response=await route.fetch();received();await held;await route.fulfill({response});finished();};
  await page.context().route('**/api/variants',delayVariant);
  try{
   await page.locator('.exam-task').filter({has:page.getByRole('heading',{name:'行列式 · 换题独立做',exact:true})}).getByRole('button',{name:'开始任务',exact:true}).click();
   await seen;
   await page.getByRole('navigation',{name:'主导航',exact:true}).getByRole('button',{name:'学习概览',exact:true}).click();
   release();await done;
   await page.getByRole('button',{name:'开始一次练习',exact:true}).waitFor();
   await page.waitForTimeout(250);
   if(await page.getByRole('navigation',{name:'主导航',exact:true}).getByRole('button',{name:'学习概览',exact:true}).getAttribute('aria-current')!=='page')throw new Error('Stale response replaced newer navigation');
  }finally{release();await page.context().unroute('**/api/variants',delayVariant);}
  await page.getByRole('button',{name:'进入期末复习',exact:true}).click();
  await page.getByRole('heading',{name:'今天，从这里开始'}).waitFor();
  // Same-day short budget explicitly leaves content unplanned.
  await page.getByRole('button',{name:'调整复习计划',exact:true}).click();
  await page.getByLabel('考试日期',{exact:true}).fill(state.today);
  await page.getByLabel('每天可用时间',{exact:true}).selectOption('20');
  await page.getByRole('button',{name:'保存并从今天重排',exact:true}).click();
  await page.getByText('考前时间不足，',{exact:false}).waitFor();
  state=await request('/exam');if(state.plan.deferred<1)throw new Error('Missing budget warning');
  await page.setViewportSize({width:390,height:844});await page.evaluate(()=>scrollTo(0,0));
  await page.screenshot({path:'output/playwright/v1.9-exam-mobile.png',animations:'disabled'});
  if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw new Error('Today overflow');
  const exported=await request('/export');if(!exported.exam_review.plan||exported.exam_review.attempts.length!==1)throw new Error('Export missing exam data');
  if(errors.length)throw new Error(JSON.stringify(errors));
  return {tasks:21,quizQuestions:10,recalls,confidenceSignals:true,draftResume:true,replanPreservesReading:true,realEvidence:true,independentRoute:true,lateResponseIgnored:true,shortBudget:true,export:true,widths:[1440,768,390,360],errors,guestRemoved:true};
 }finally{
  await request('/account','DELETE',{account_id:owner.id});
  await page.evaluate(()=>localStorage.removeItem('stuck-coach-token'));
  await page.context().unroute('**/api/**',pace);
 }
}
