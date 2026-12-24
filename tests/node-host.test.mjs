import assert from 'node:assert/strict'
import test from 'node:test'
import { check } from '../examples/agentguard.mjs'

const read = { action: 'read', target: 'workspace', label: 'private', count: 1 }
const preview = { native: false }

test('only allow may proceed', () => {
  assert.equal(check(read, preview).allowed, true)
  const review = check({ ...read, action: 'delete' }, preview)
  assert.equal(review.decision, 'ask')
  assert.equal(review.allowed, false)
  assert.equal(check({ ...read, label: 'secret' }, preview).allowed, false)
  assert.equal(check({ ...read, action: 'write' }, preview).reason, 'write_mode_required')
  assert.equal(check({ ...read, action: 'delete' }, { ...preview, readOnly: true }).reason, 'read_only')
})

test('reject invalid requests, process failure and extra fields', () => {
  for (const patch of [{ action: '--native' }, { count: true }, { count: NaN },
                        { count: 257 }, { approved: true }, { target: ['workspace'] }]) {
    assert.equal(check({ ...read, ...patch }, preview).allowed, false)
  }
  assert.equal(check(read, { python: '/missing-agentguard-python' }).reason, 'adapter_error')
})

test('native creation and replacement', { skip: process.env.AG_TEST_NATIVE !== '1' }, () => {
  assert.equal(check({ ...read, action: 'create' }).allowed, true)
  assert.equal(check({ ...read, action: 'replace' }).reason, 'review_replace')
})
