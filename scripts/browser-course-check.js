async(page,base='http://127.0.0.1:8769')=>{
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 let next=Date.now();const pace=async route=>{const at=Math.max(Date.now(),next);next=at+350;await new Promise(r=>setTimeout(r,Math.max(0,at-Date.now())));await route.continue();};
 await page.context().route('**/api/**',pace);
 await page.emulateMedia({reducedMotion:'reduce'});await page.setViewportSize({width:1440,height:1050});
 await page.goto(base);await page.getByRole('button',{name:'开始一次练习',exact:true}).waitFor();
 const request=async(path,method='GET',body)=>page.evaluate(async({path,method,body})=>{
  const prefix=document.querySelector('meta[name="coach-api-base"]')?.content||'';
  const response=await fetch(prefix+'/api'+path,{method,headers:{Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
  if(!response.ok)throw new Error(path+': '+response.status+' '+await response.text());return response.json();
 },{path,method,body});
 const owner=await request('/me');if(!owner.guest)throw new Error('Use an isolated QA guest');
 const nav=async(name)=>page.getByRole('navigation',{name:'主导航',exact:true}).getByRole('button',{name,exact:true}).click();
 const layouts=async(label)=>{for(const width of [1440,768,390,360]){await page.setViewportSize({width,height:900});if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw new Error('Overflow '+label+' '+width);}await page.setViewportSize({width:1440,height:1050});};
 try{
  const knowledge=await request('/knowledge'),exercises=await request('/exercises'),catalog=await request('/course');
  if(knowledge.length!==17||exercises.length!==72)throw new Error('Wrong course size');
  await nav('练习题库');
  for(const chapter of catalog.chapters){
   await page.getByRole('navigation',{name:'筛选练习章节',exact:true}).getByRole('button',{name:new RegExp(chapter.title)}).click();
   if(await page.locator('.exercise-tile').count()!==exercises.filter(e=>e.chapter_id===chapter.id).length)throw new Error('Chapter exercise filter '+chapter.id);
   await layouts('library '+chapter.id);
  }
  await nav('知识实验室');await page.locator('.course-map>summary').click();
  if(await page.locator('.course-map-grid>section').count()!==6)throw new Error('Missing course map');
  await page.screenshot({path:'output/playwright/v1.9-course-map-desktop.png',animations:'disabled'});
  await page.locator('.course-map>summary').click();
  const select=async id=>{await page.getByRole('navigation',{name:'筛选知识章节',exact:true}).getByRole('button',{name:'全部章节',exact:true}).click();await page.locator('.lesson-nav button').nth(knowledge.findIndex(k=>k.id===id)).click();};
  let worked=0,recalls=0;
  for(const card of knowledge.filter(k=>k.course)){
   await select(card.id);
   if(await page.locator('.course-rules>p').count()!==3||await page.locator('.course-counterexample').count()!==1)throw new Error('Missing conditions '+card.id);
   await layouts('lesson '+card.id);
   await page.getByRole('button',{name:'例题与实验',exact:true}).click();
   const examples=page.locator('.course-worked');
   if(await examples.count()!==2)throw new Error('Missing examples '+card.id);
   for(let i=0;i<2;i++){
    const section=examples.nth(i);for(let j=1;j<card.course.examples[i].steps.length;j++)await section.getByRole('button',{name:'展开下一步',exact:true}).click();
    if(await section.locator('li').count()!==card.course.examples[i].steps.length)throw new Error('Worked steps missing');worked++;
   }
   if(await page.locator('.katex-error').count())throw new Error('Math render '+card.id);
   await layouts('worked '+card.id);
   await page.getByRole('button',{name:'回忆与练习',exact:true}).click();
   for(let i=0;i<3;i++){await page.locator('.course-lesson .exam-recall summary').nth(i).click();recalls++;}
   if(await page.locator('.course-lesson .related-practice button').count()!==4)throw new Error('Exercise link count');
  }
  await select('linear-combination');await page.getByRole('button',{name:'例题与实验',exact:true}).click();
  await page.getByRole('checkbox',{name:'把第二个方向改成第一个方向的两倍'}).check();
  await page.getByText('向量数量是 2，张成空间的维数却只有 1。',{exact:false}).waitFor();
  await select('eigenvectors');await page.getByRole('button',{name:'例题与实验',exact:true}).click();
  await page.getByLabel('特征方向实验矩阵',{exact:true}).selectOption('singular');await page.getByRole('button',{name:'90°',exact:true}).click();
  await page.getByText('v 非零，但 Av 为零，仍是合法的特征向量。',{exact:false}).waitFor();
  await page.getByLabel('特征方向实验矩阵',{exact:true}).selectOption('jordan');
  await page.getByText('当前 Av 与 v 不共线，因此这个方向不是特征方向。',{exact:true}).waitFor();
  await page.locator('.course-lab').scrollIntoViewIfNeeded();await page.screenshot({path:'output/playwright/v1.9-eigen-lab-desktop.png',animations:'disabled'});
  await select('positive-definite');await page.getByRole('button',{name:'例题与实验',exact:true}).click();
  await page.getByLabel('二次型实验类型',{exact:true}).selectOption('semi');
  await page.getByText('这是半正定，不能称为正定。',{exact:false}).waitFor();
  await page.setViewportSize({width:390,height:844});await page.locator('.course-lab').scrollIntoViewIfNeeded();await page.screenshot({path:'output/playwright/v1.9-quadratic-mobile.png',animations:'disabled'});await page.setViewportSize({width:1440,height:1050});
  // Test a new exercise through the actual writing UI; 3*(1,1) is also valid.
  await select('eigenvectors');await page.getByRole('button',{name:'回忆与练习',exact:true}).click();await page.locator('.course-lesson .related-practice button').first().click();
  await page.getByRole('textbox',{name:'第 1 步',exact:true}).fill('v=[[3],[3]]');
  await page.getByRole('button',{name:'找到我的卡点',exact:true}).click();
  await page.getByRole('button',{name:'进入独立检验',exact:true}).waitFor();
  await page.getByRole('button',{name:'进入独立检验',exact:true}).click();
  await page.getByLabel('你的答案',{exact:true}).fill('[[-2],[-2]]');
  await page.getByRole('button',{name:'提交我的答案',exact:true}).click();
  await page.getByText('首答正确',{exact:false}).first().waitFor();
  await nav('期末复习');await page.getByRole('button',{name:'制定我的复习计划',exact:true}).click();
  await page.getByRole('button',{name:'生成我的复习计划',exact:true}).click();await page.getByRole('heading',{name:'今天，从这里开始',exact:true}).waitFor();
  let state=await request('/exam');if(state.plan.tasks.length!==74||state.plan.deferred!==0)throw new Error('Full plan incomplete');
  await page.getByRole('button',{name:'复习日程',exact:true}).click();await layouts('full plan');
  const row=page.locator('.exam-task').filter({has:page.getByRole('heading',{name:'特征值与对角化 · 章节检测',exact:true})});
  await row.getByRole('button',{name:'开始任务',exact:true}).click();
  if(await page.locator('.course-check-scope input:checked').count()!==4)throw new Error('Chapter task scope not loaded'); // Three topics and its chapter selector.
  await page.getByRole('button',{name:'开始章节摸底',exact:true}).click();await page.locator('.exam-question').waitFor();
  for(let i=0;i<6;i++){
   await page.locator('.exam-options input').nth(i%4).check();await page.locator('.exam-confidence input').nth(i%3).check();
   if(i===5){
    await page.locator('.exam-quiz-progress').filter({hasText:'已同步 6 题'}).waitFor();
    await page.getByRole('button',{name:'取消本次未提交检测',exact:true}).click();
    await page.getByRole('button',{name:'确认取消草稿',exact:true}).waitFor();
   }
   await page.getByRole('button',{name:i===5?'提交整套，查看解析':'保存并下一题',exact:true}).click();
   if(i===0){await page.getByText('第 2 / 6 题',{exact:false}).waitFor();await page.reload();await nav('期末复习');await page.getByRole('button',{name:/^章节摸底/}).click();}
   if(i<5)await page.getByText(`第 ${i+2} / 6 题`,{exact:false}).waitFor();
  }
  await page.locator('.exam-report-score').waitFor();state=await request('/exam');
  if(state.latest.report.total!==6||state.latest.report.concepts.length!==3)throw new Error('Report scope wrong');
  if(state.plan.tasks.filter(t=>t.kind==='check'&&t.done).map(t=>t.id).join()!=='check:eigen')throw new Error('One paper marked unrelated chapters');
  if(state.evidence.eigenvectors.independent!==1)throw new Error('New exercise missing evidence');
  await page.locator('.exam-report-score').scrollIntoViewIfNeeded();await page.screenshot({path:'output/playwright/v1.9-scoped-report-desktop.png',animations:'disabled'});
  await page.getByRole('button',{name:'按所选范围再检测',exact:true}).click();await page.locator('.exam-question').waitFor();
  const retake=(await request('/exam')).draft;
  if(retake.questions.length!==6 || retake.scope.join()!==state.latest.scope.join())throw new Error('Retake lost the resumed chapter');
  if(await page.getByRole('button',{name:'确认取消草稿',exact:true}).count())throw new Error('Previous cancel confirmation carried into retake');
  await page.getByRole('button',{name:'取消本次未提交检测',exact:true}).click();await page.getByRole('button',{name:'继续保留',exact:true}).click();
  if(!(await request('/exam')).draft)throw new Error('Cancel confirmation did not preserve draft');
  await page.getByRole('button',{name:'取消本次未提交检测',exact:true}).click();await page.getByRole('button',{name:'确认取消草稿',exact:true}).click();await page.locator('.course-check-scope').waitFor();
  if((await request('/exam')).draft)throw new Error('Draft cancellation failed');
  await page.getByRole('button',{name:'考前速记',exact:true}).click();
  let cardRecalls=0;for(const card of Object.values(state.cards)){await page.locator('.exam-card-picker').getByRole('button',{name:card.title,exact:true}).click();if(await page.locator('.exam-revision-card .exam-recall details').count()!==3)throw new Error('Recall card incomplete');cardRecalls+=3;}
  await layouts('revision cards');
  if(errors.length)throw new Error(JSON.stringify(errors));
  return {chapters:6,knowledge:17,exercises:72,workedExamples:worked,newRecalls:recalls,cardRecalls,experiments:3,planTasks:74,scopedCheck:6,draftResume:true,cancelConfirmation:true,equivalentEigenvector:true,independentEvidence:true,widths:[1440,768,390,360],mathErrors:0,errors,testAccountRemoved:true};
 }finally{await request('/account','DELETE',{account_id:owner.id});await page.evaluate(()=>localStorage.removeItem('stuck-coach-token'));await page.context().unroute('**/api/**',pace);}
}
