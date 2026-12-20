import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { registerHooks } from 'node:module'
import ts from 'typescript'

registerHooks({
  resolve(specifier, context, next) {
    if (context.parentURL?.endsWith('authApi.ts') && specifier === '../../lib/apiConfig') return next('../../lib/apiConfig.ts', context)
    if (context.parentURL?.endsWith('onboardingApi.ts') && specifier === '../../lib/apiConfig') return next('../../lib/apiConfig.ts', context)
    if (context.parentURL?.endsWith('onboardingApi.ts') && specifier === '../auth/authApi') return next('../auth/authApi.ts', context)
    return next(specifier, context)
  },
  load(url, context, next) {
    if (url.endsWith('.ts') || url.endsWith('.tsx')) return { format: 'module', shortCircuit: true, source: ts.transpileModule(readFileSync(new URL(url), 'utf8').replaceAll('import.meta.env', '{}'), { compilerOptions: { module: ts.ModuleKind.ESNext, jsx: ts.JsxEmit.ReactJSX, target: ts.ScriptTarget.ES2022 } }).outputText }
    return next(url, context)
  },
})

const { login, refreshSession } = await import('../src/features/auth/authApi.ts')
const { onboardingApi } = await import('../src/features/onboarding/onboardingApi.ts')

test('gateway membership lookup uses the authenticated bearer token and accepts no workspace', async () => {
  const originalFetch = globalThis.fetch
  const calls = []
  globalThis.fetch = async (url, init) => {
    calls.push({ url: String(url), init })
    if (String(url).endsWith('/api/v1/auth/login')) return Response.json({ access_token: 'gateway-token', token_type: 'Bearer', user: { id: 'organiser', full_name: 'Ananya Rao', email: 'ananya@example.test', is_email_verified: true, account_status: 'ACTIVE', created_at: '2026-01-01T00:00:00Z' } })
    return Response.json({ success: true, data: null })
  }
  try {
    await login('ananya@example.test', 'synthetic-password')
    assert.equal(await onboardingApi.currentWorkspace(), null)
    assert.equal(calls[1].init.headers.Authorization, 'Bearer gateway-token')
    assert.equal(calls[1].init.credentials, 'omit')
    assert.equal(calls[1].init.redirect, 'error')
  } finally { globalThis.fetch = originalFetch }
})

test('application router recognizes the dashboard hash used after login', () => {
  const router = readFileSync(new URL('../src/features/dashboard/Dashboard.tsx', import.meta.url), 'utf8')
  assert.match(router, /hash === '#\/dashboard'/)
  assert.doesNotMatch(router, /hash === '#dashboard'/)
})

test('simultaneous refreshes share one refresh-token rotation request', async () => {
  const originalFetch = globalThis.fetch
  const originalDocument = globalThis.document
  let refreshCalls = 0
  globalThis.document = { cookie: 'corterie_csrf=synthetic-csrf' }
  globalThis.fetch = async (url) => {
    if (String(url).endsWith('/api/v1/auth/refresh')) {
      refreshCalls += 1
      await new Promise((resolve) => setTimeout(resolve, 5))
      return Response.json({
        access_token: 'rotated-access-token',
        token_type: 'Bearer',
        user: {
          id: 'organiser',
          full_name: 'Ananya Rao',
          email: 'ananya@example.test',
          is_email_verified: true,
          account_status: 'ACTIVE',
          created_at: '2026-01-01T00:00:00Z',
        },
      })
    }
    throw new Error(`Unexpected request: ${url}`)
  }
  try {
    const [first, second] = await Promise.all([refreshSession(), refreshSession()])
    assert.equal(first.access_token, 'rotated-access-token')
    assert.equal(second.access_token, 'rotated-access-token')
    assert.equal(refreshCalls, 1)
  } finally {
    globalThis.fetch = originalFetch
    globalThis.document = originalDocument
  }
})
