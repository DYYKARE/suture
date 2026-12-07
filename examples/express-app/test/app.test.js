'use strict';
const test = require('node:test');
const assert = require('node:assert');
const app = require('../app');

let server, base;
test.before(() => new Promise((resolve) => {
  server = app.listen(0, '127.0.0.1', () => {
    base = `http://127.0.0.1:${server.address().port}`;
    resolve();
  });
}));
test.after(() => server.close());

test('health', async () => {
  const r = await fetch(`${base}/health`);
  assert.strictEqual(r.status, 200);
  assert.deepStrictEqual(await r.json(), { status: 'ok' });
});

test('token round trip', async () => {
  const r = await fetch(`${base}/token`, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ sub: 'alice', role: 'reader', admin: true }),
  });
  const { token } = await r.json();
  const me = await fetch(`${base}/me`, { headers: { authorization: `Bearer ${token}` } });
  assert.deepStrictEqual(await me.json(), { sub: 'alice', role: 'reader' });
});

test('bad token rejected', async () => {
  const me = await fetch(`${base}/me`, { headers: { authorization: 'Bearer nope' } });
  assert.strictEqual(me.status, 401);
});

test('token needs sub', async () => {
  const r = await fetch(`${base}/token`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: '{}',
  });
  assert.strictEqual(r.status, 400);
});
