import assert from 'node:assert/strict';
import { test } from 'node:test';

const values = new Map();
globalThis.localStorage = {
  getItem: key => values.get(key) ?? null,
  setItem: (key, value) => values.set(key, value),
  removeItem: key => values.delete(key),
};
globalThis.window = { setTimeout, clearTimeout };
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

test('saving the same server preserves the guest identity', () => {
  module.setToken('guest-identity');
  module.setBackend('');
  assert.equal(module.token(), 'guest-identity');
});

test('private images also reject a changed tab identity', async () => {
  module.setToken('identity-A');
  globalThis.fetch = async () => new Response(new Blob(['private A']));
  localStorage.setItem('stuck-coach-token', 'identity-B');
  await assert.rejects(module.privateFile('/uploads/a/image'));
});

test('custom Android server supports a project subpath', async () => {
  module.setToken('test-identity');
  module.setBackend('https://example.com/kadian/');
  let requested;
  globalThis.fetch = async url => { requested = url; return Response.json({ok:true}); };
  await module.api('/health');
  assert.equal(requested, 'https://example.com/kadian/api/health');
  assert.throws(() => module.setBackend('https://example.com/kadian?secret=value'));
  module.setBackend('');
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
