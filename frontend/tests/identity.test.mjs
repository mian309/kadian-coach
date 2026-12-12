import assert from 'node:assert/strict';
import { test } from 'node:test';

const values = new Map();
globalThis.localStorage = {
  getItem: key => values.get(key) ?? null,
  setItem: (key, value) => values.set(key, value),
  removeItem: key => values.delete(key),
};
globalThis.window = { setTimeout, clearTimeout, location:{origin:'https://local.test'} };
const module = await import('../src/api.ts');

test('requests never borrow an identity changed by another tab', async () => {
  module.setToken('identity-A');
  let called = false;
  globalThis.fetch = async () => { called = true; return Response.json({ ok: true }); };
  localStorage.setItem('stuck-coach-token', 'identity-B');
  await assert.rejects(module.api('/account', 'DELETE', { account_id: 'A' }));
  assert.equal(called, false);
});

test('an in-flight response is discarded when identity changes', async () => {
  module.setToken('identity-A');
  let complete;
  globalThis.fetch = () => new Promise(resolve => { complete = resolve; });
  const response = module.api('/sessions');
  module.setToken('identity-B');
  complete(Response.json([{ private_owner: 'A' }]));
  await assert.rejects(response);
});

test('saving the same server preserves the guest identity', async () => {
  module.setToken('guest-identity');
  assert.equal(await module.prepareBackend(''), null);
  assert.equal(module.token(), 'guest-identity');
});

test('private images also reject a changed tab identity', async () => {
  module.setToken('identity-A');
  globalThis.fetch = async () => new Response(new Blob(['private A']));
  localStorage.setItem('stuck-coach-token', 'identity-B');
  await assert.rejects(module.privateFile('/uploads/a/image'));
});

const validHealth = () => Response.json({
  ok:true, version:'1.14.0', providers:{semantic:{enabled:false}}, storage:'sqlite', retention_days:30,
});

test('a server change checks health anonymously and preserves identity until confirmation', async () => {
  module.setToken('test-identity');
  globalThis.fetch = async (url, options) => {
    assert.equal(url, 'https://example.com/kadian/api/health');
    assert.equal(options.credentials,'omit');
    assert.equal(new Headers(options.headers).has('authorization'),false);
    return validHealth();
  };
  const candidate = await module.prepareBackend('https://example.com/kadian/');
  assert.equal(module.token(), 'test-identity');
  assert.equal(module.backend(), '');
  candidate.apply();
  assert.equal(module.token(), '');
  let requested;
  globalThis.fetch = async url => { requested = url; return Response.json({ok:true}); };
  await module.api('/health');
  assert.equal(requested, 'https://example.com/kadian/api/health');
  globalThis.fetch=async()=>validHealth();
  (await module.prepareBackend('')).apply();
});

test('invalid addresses and unhealthy, offline or unrelated services retain the guest and current server', async () => {
  module.setToken('draft-owner');
  let called = false;
  globalThis.fetch = async () => { called=true; return validHealth(); };
  for (const address of ['https://example.com/kadian?key=1','https://example.com/kadian\u0060，即可连接云端。',
    'https://example.com/kadian%60%EF%BC%8C','https://example.com/kadian/api/health#x',
    'https://example.com/kadian\\tutorial','https:example.com','ftp://example.com','http://']) {
    await assert.rejects(module.prepareBackend(address), /服务地址/);
  }
  assert.equal(called,false);
  for (const reply of [()=>Response.json({ok:true}),()=>new Response('offline',{status:503}),
    ()=>new Response('<html>other app</html>'),()=>{throw Error('offline');}]) {
    globalThis.fetch=async()=>reply();
    await assert.rejects(module.prepareBackend('http://example.com:8765'),/卡点教练/);
    assert.equal(module.backend(),'');
    assert.equal(module.token(),'draft-owner');
  }
});

test('a tab changing identity while a switch is awaiting confirmation cancels the switch', async () => {
  module.setToken('first');
  globalThis.fetch=async()=>validHealth();
  const candidate=await module.prepareBackend('https://example.com');
  module.setToken('second');
  assert.throws(()=>candidate.apply(),/切换/);
  assert.equal(module.token(),'second');
  assert.equal(module.backend(),'');
});

test('Android assets require an explicit backend, blank input cannot switch to the bundled pages',async()=>{
  const original=window.location;
  window.location={origin:'https://appassets.androidplatform.net'};
  try {
    const android=await import('../src/api.ts?bundled-check');
    assert.equal(android.bundledApp,true);
    await assert.rejects(android.prepareBackend(' '),/服务地址/);
  } finally { window.location=original; }
});

test('a failed new guest request never clears the previous session', async()=>{
  module.setToken('previous');
  globalThis.fetch=async()=>{throw new Error('offline');};
  await assert.rejects(module.startGuest());
  assert.equal(module.token(),'previous');
  globalThis.fetch=async()=>Response.json({ok:true});
  await assert.rejects(module.startGuest());
  assert.equal(module.token(),'previous');
  globalThis.fetch=async()=>Response.json({token:'new-guest',user:{guest:true}});
  await module.startGuest();
  assert.equal(module.token(),'new-guest');
});

test('deployed web routes API through its configured prefix', async () => {
  globalThis.document = {querySelector: () => ({content:'/kadian'})};
  const prefixed = await import('../src/api.ts?prefix-check');
  let requested;
  globalThis.fetch = async url => { requested = url; return Response.json({ok:true}); };
  await prefixed.api('/health');
  assert.equal(requested, '/kadian/api/health');
  delete globalThis.document;
});
