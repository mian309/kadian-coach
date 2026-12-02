async (page) => {
  const origin = new URL(page.url()).origin;
  const previous = await page.evaluate(() => localStorage.getItem('stuck-coach-token'));
  const first = await page.request.post(origin+'/api/auth/guest', {data:{name:'审查甲'}}).then(r=>r.json());
  const second = await page.request.post(origin+'/api/auth/guest', {data:{name:'审查乙'}}).then(r=>r.json());
  let other;
  try {
    await page.evaluate(value=>localStorage.setItem('stuck-coach-token',value),first.token);
    await page.reload();
    await page.getByRole('heading',{name:'审查甲，今天也把思路走通。'}).waitFor();
    await page.getByRole('button',{name:'账号与设置',exact:true}).click();
    await page.getByRole('button',{name:'删除全部数据',exact:true}).click();
    await page.getByRole('heading',{name:'永久删除账号与全部数据？'}).waitFor();
    other=await page.context().newPage();
    await other.goto(origin);
    await other.evaluate(value=>localStorage.setItem('stuck-coach-token',value),second.token);
    await page.getByRole('heading',{name:'审查乙，今天也把思路走通。'}).waitFor({timeout:15000});
    const result={
      oldConfirmationClosed:await page.locator('dialog[open]').count()===0,
      identityUpdated:true,
      secondAccountAlive:(await page.request.get(origin+'/api/me',{headers:{Authorization:'Bearer '+second.token}})).status()===200,
    };
    return {...result,passed:Object.values(result).every(Boolean)};
  } finally {
    if(other)await other.close();
    await page.request.delete(origin+'/api/account',{headers:{Authorization:'Bearer '+first.token},data:{account_id:first.user.id}});
    await page.request.delete(origin+'/api/account',{headers:{Authorization:'Bearer '+second.token},data:{account_id:second.user.id}});
    await page.evaluate(value=>{if(value)localStorage.setItem('stuck-coach-token',value);else localStorage.removeItem('stuck-coach-token')},previous);
    await page.reload();
  }
}
