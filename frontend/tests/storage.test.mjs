import assert from 'node:assert/strict';
import { test } from 'node:test';

globalThis.window = { setTimeout, clearTimeout, location: { origin: 'https://local.test' } };

test('blocked storage does not stop a guest session from starting', async () => {
  globalThis.localStorage = {
    getItem() { throw new Error('storage blocked'); },
    setItem() { throw new Error('storage blocked'); },
    removeItem() { throw new Error('storage blocked'); },
  };
  const module = await import('../src/api.ts?blocked-storage');
  assert.equal(module.token(), '');
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/api/auth/guest');
    assert.equal(options.headers.Authorization, undefined);
    return Response.json({ token: 'guest-in-memory', user: { guest: true } });
  };
  await module.startGuest();
  assert.equal(module.token(), 'guest-in-memory');
  let requested;
  globalThis.fetch = async (url, options) => {
    requested = url;
    assert.equal(options.headers.Authorization, 'Bearer guest-in-memory');
    return Response.json({ ok: true });
  };
  assert.deepEqual(await module.api('/me'), { ok: true });
  assert.equal(requested, '/api/me');
});

test('a failed write keeps the new identity instead of reviving the old one', async () => {
  const values = new Map([['stuck-coach-token', 'old-token']]);
  globalThis.localStorage = {
    getItem: key => values.get(key) ?? null,
    setItem() { throw new Error('quota exceeded'); },
    removeItem: key => { values.delete(key); },
  };
  const module = await import('../src/api.ts?full-storage');
  assert.equal(module.token(), 'old-token');
  module.setToken('new-token');
  assert.equal(module.token(), 'new-token');
  assert.equal(values.has('stuck-coach-token'), false);
  let requested;
  globalThis.fetch = async (url, options) => {
    requested = url;
    assert.equal(options.headers.Authorization, 'Bearer new-token');
    return Response.json({ ok: true });
  };
  assert.deepEqual(await module.api('/me'), { ok: true });
  assert.equal(requested, '/api/me');
});
