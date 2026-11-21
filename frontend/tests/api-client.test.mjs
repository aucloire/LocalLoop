import test from 'node:test';
import assert from 'node:assert/strict';
import { request, ApiError, userFacingError } from '../src/api/client.ts';

process.env.EXPO_PUBLIC_API_URL = 'http://127.0.0.1:8765/';
const response = (status, data, headers = {}) => ({
  ok: status >= 200 && status < 300, status,
  headers: { get: key => headers[key] ?? null },
  json: async () => data,
});

test('uses bearer only for authenticated endpoints', async () => {
  const calls = [];
  const fake = async (url, options) => { calls.push({url, options}); return response(200, {items: []}); };
  await request('/api/events', {}, fake);
  await request('/api/organizer/events', {token: 'token123'}, fake);
  assert.equal(calls[0].url, 'http://127.0.0.1:8765/api/events');
  assert.equal(calls[0].options.headers.Authorization, undefined);
  assert.equal(calls[1].options.headers.Authorization, 'Bearer token123');
});
test('POST signup body has no account role implied by login', async () => {
  let body;
  await request('/api/auth/register', {method: 'POST', body: {role: 'participant'}}, async (_url, opts) => {
    body = JSON.parse(opts.body); return response(201, {id: 'ok'});
  });
  assert.deepEqual(body, {role: 'participant'});
});
test('rate-limit carries Retry-After and does not leak raw response', async () => {
  await assert.rejects(request('/api/auth/login', {}, async () => response(429,
    {code: 'RATE_LIMITED', message: 'Try later'}, {'Retry-After': '30'})), e => {
    assert.ok(e instanceof ApiError);
    assert.equal(e.status, 429);
    assert.equal(e.retryAfter, 30);
    assert.match(userFacingError(e), /30 seconds/);
    return true;
  });
});
test('network failure reports a retryable error', async () => {
  await assert.rejects(request('/api/events', {}, async () => { throw new TypeError('fetch failed'); }),
    e => e instanceof ApiError && e.code === 'NETWORK');
});
