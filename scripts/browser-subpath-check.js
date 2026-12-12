// Mirror install.sh's meta tag and Nginx prefix on an isolated local service.
async (page, base='http://127.0.0.1:8769') => {
  const server = new URL(base);
  if (!['127.0.0.1','localhost'].includes(server.hostname)) throw Error('Local fixture required');
  const root = server.origin+'/kadian/';
  const requests = new Set();
  await page.route(root+'**',async route=>{
    const target = route.request().url().slice(root.length);
    requests.add(target);
    const response = await route.fetch({url:server.origin+'/'+target});
    if (target) return route.fulfill({response});
    if (response.headers()['cache-control'] !== 'no-cache') throw Error('Stale HTML cache policy');
    const body = (await response.text()).replace('<head>','<head><meta name="coach-api-base" content="/kadian">');
    await route.fulfill({response,body});
  });
  const guest = page.waitForResponse(r=>r.url()===root+'api/auth/guest' && r.request().method()==='POST');
  await page.setViewportSize({width:1440,height:940});
  await page.goto(root);
  const identity = await (await guest).json();
  if (!identity.user.guest) throw Error('Use a fresh browser context');
  try {
    const open = name=>page.getByRole('navigation',{name:'主导航'}).getByRole('button',{name,exact:true}).click();
    await page.locator('.spot-start').waitFor();
    await open('知识实验室');
    await page.locator('.lesson-column .katex').first().waitFor();
    await open('练习题库');
    await page.locator('.exercise-tile .katex').first().waitFor();
    await open('期末复习');
    await page.locator('.exam-tabs').waitFor();
    await open('错题复盘');
    await page.locator('.review-desk').waitFor();
    await open('卡点诊断');
    await page.getByRole('button',{name:'看同类题',exact:true}).click();
    await page.locator('.solve-example .katex').first().waitFor();
    const chunks=['RenderedMath','LearningLibrary','ExamCenter','ReviewDesk','ProblemGuide'];
    for (const name of chunks) {
      if (![...requests].some(p=>p.startsWith('assets/'+name+'-') && p.endsWith('.js'))) throw Error('Missing lazy chunk '+name);
    }
    if (!requests.has('api/knowledge') || !requests.has('api/visual-study')) throw Error('Incorrect API prefix');
    return {prefix:'/kadian/',chunks,apiPrefix:true,htmlRevalidation:true};
  } finally {
    const deleted=await page.request.delete(server.origin+'/api/account',{
      headers:{Authorization:'Bearer '+identity.token},data:{account_id:identity.user.id}});
    if (!deleted.ok()) throw Error('Subpath test guest cleanup failed');
    await page.evaluate(()=>localStorage.removeItem('stuck-coach-token'));
  }
}
