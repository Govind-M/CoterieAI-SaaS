import { test } from 'node:test'
import assert from 'node:assert/strict'
import { registerHooks } from 'node:module'
import { readFileSync } from 'node:fs'
import ts from 'typescript'
registerHooks({
  resolve(specifier, context, next) {
    if (context.parentURL?.endsWith('Copilot.tsx') && specifier === './api') return next('./api.ts', context)
    return next(specifier, context)
  },
  load(url, context, next) {
    if (url.endsWith('.css')) return { format: 'module', source: '', shortCircuit: true }
    if (url.endsWith('.tsx') || url.endsWith('.ts')) return { format: 'module', shortCircuit: true, source: ts.transpileModule(readFileSync(new URL(url), 'utf8'), { compilerOptions: { module: ts.ModuleKind.ESNext, jsx: ts.JsxEmit.ReactJSX, target: ts.ScriptTarget.ES2022 } }).outputText }
    return next(url, context)
  },
})
const { SessionApi, safeBase, conversationPath, upsertTurn } = await import('../src/features/ai-planning/api.ts')
const { ActionCard, Copilot } = await import('../src/features/ai-planning/Copilot.tsx')
const React = await import('react')
const { renderToStaticMarkup } = await import('react-dom/server')

for (const url of ['https://user:secret@service.invalid', 'http://service.invalid', 'https://service.invalid/path', 'https://service.invalid?x=1']) test('reject unsafe origin ' + url.replace('user:secret@', ''), () => assert.throws(() => safeBase(url)))
test('allows configured HTTPS and local development only', () => { assert.equal(safeBase('https://api.invalid/'), 'https://api.invalid'); assert.equal(safeBase('http://localhost:8002'), 'http://localhost:8002') })
test('requires session authentication', async () => { const api = new SessionApi('https://id.invalid', 'https://wedding.invalid', () => assert.fail('Unexpected request')); await assert.rejects(api.request('/api/v1/me/wedding'), /sign in/) })
test('login and Copilot use correct credential boundaries and stable replay keys', async () => {
  const requests = []
  const fake = async (url, init) => { requests.push({ url, ...init }); return Response.json({ success: true, data: url.includes('/auth/') ? { access_token: 'synthetic-access', user: { id: 'user' } } : { id: 'saved' } }) }
  const api = new SessionApi('https://id.invalid', 'https://wedding.invalid', fake)
  await api.login('synthetic@example.invalid', 'synthetic-only')
  await api.request(conversationPath('wedding') + '/conversation/messages', 'POST', { text: 'Help' }, 'stable-client-key')
  assert.equal(requests[0].credentials, 'include'); assert.equal(requests[1].credentials, 'omit')
  assert.equal(requests[1].headers.Authorization, 'Bearer synthetic-access'); assert.equal(requests[1].headers['Idempotency-Key'], 'stable-client-key')
  assert.equal(requests[1].redirect, 'error'); assert.equal(requests[1].cache, 'no-store')
  assert.ok(!('X-Service-Authorization' in requests[1].headers)); api.clear()
  await assert.rejects(api.request('/api/v1/me/wedding'), /sign in/)
})
test('neutral dependency error does not reflect raw server details', async () => {
  let logged = false
  const api = new SessionApi('https://id.invalid', 'https://wedding.invalid', async () => logged ? new Response('secret provider exception', { status: 503 }) : Response.json({ success: true, data: { access_token: 'synthetic', user: { id: 'user' } } }))
  await api.login('a@example.invalid', 'synthetic'); logged = true
  await assert.rejects(api.request('/api/v1/me/wedding'), error => !error.message.includes('secret') && error.status === 503)
})
test('same ID replaces turn and chronological ordering remains stable', () => assert.deepEqual(upsertTurn([{ id: 'b', sequence: 2 }, { id: 'a', sequence: 1 }], { id: 'b', sequence: 2, status: 'COMPLETED' }).map(v => v.id), ['a', 'b']))
test('approval preview escapes model content and has explicit approve/reject controls', () => {
  const html = renderToStaticMarkup(React.createElement(ActionCard, { action: { id: 'a', kind: 'tasks', status: 'PENDING', payload: { title: '<script>alert(1)</script>' }, result: null, error_code: null }, busy: false, onDecision: () => {} }))
  assert.ok(html.includes('&lt;script&gt;')); assert.ok(!html.includes('<script>')); assert.ok(html.includes('Approve &amp; create')); assert.ok(html.includes('Reject'))
})
test('completed action cannot accidentally display approval controls', () => {
  const html = renderToStaticMarkup(React.createElement(ActionCard, { action: { id: 'a', kind: 'tasks', status: 'COMPLETED', payload: {}, result: { resource_id: 'r' }, error_code: null }, busy: false, onDecision: () => {} }))
  assert.ok(!html.includes('Approve &amp; create')); assert.ok(html.includes('Saved by Planning'))
})
test('drawer has labelled controls and begins without fabricated messages', () => {
  const html = renderToStaticMarkup(React.createElement(Copilot, { api: new SessionApi('https://id.invalid', 'https://wedding.invalid'), wedding: 'wedding', onClose: () => {} }))
  for (const value of ['role="dialog"', 'aria-label="Conversation"', 'Message Copilot', 'New chat', 'Close Copilot']) assert.ok(html.includes(value), value)
  assert.ok(!html.includes('cp-user')); assert.ok(html.includes('disabled'))
})

for (const kind of ['tasks','events']) test(kind + ' update shows authoritative current and proposed values', () => {
  const field = kind === 'tasks' ? 'title' : 'name'
  const html = renderToStaticMarkup(React.createElement(ActionCard, { action: { id: 'update', kind, status: 'PENDING',
    payload: { operation: 'UPDATE', resource_id: 'resource', expected_version: 'opaque-precondition', current: { [field]: 'Current organiser value' }, changes: { [field]: '<script>proposed</script>' } }, result: null, error_code: null }, busy: false, onDecision: () => {} }))
  for (const value of ['Current organiser value','&lt;script&gt;proposed&lt;/script&gt;','Review current and proposed values','Approve update','Reject']) assert.ok(html.includes(value), value)
  assert.ok(!html.includes('<script>')); assert.ok(!html.includes('opaque-precondition')); assert.ok(!html.includes('Approve &amp; create'))
})
test('stale updates explain conflict and cannot be silently approved again', () => {
  const html = renderToStaticMarkup(React.createElement(ActionCard, { action: { id: 'stale', kind: 'tasks', status: 'FAILED_TERMINAL',
    payload: { operation: 'UPDATE', current: { title: 'Old' }, changes: { title: 'Proposed' } }, result: null, error_code: 'STALE_TARGET' }, busy: false, onDecision: () => {} }))
  assert.ok(html.includes('Nothing was overwritten')); assert.ok(html.includes('role="alert"')); assert.ok(!html.includes('Approve update')); assert.ok(!html.includes('Check / recover'))
})
test('uncertain updates expose recovery of the same action, not a new approval', () => {
  const html = renderToStaticMarkup(React.createElement(ActionCard, { action: { id: 'retry', kind: 'events', status: 'FAILED_RETRYABLE',
    payload: { operation: 'UPDATE', current: { name: 'Old' }, changes: { name: 'Proposed' } }, result: null, error_code: 'ACTION_DEPENDENCY_UNAVAILABLE' }, busy: false, onDecision: () => {} }))
  assert.ok(html.includes('Check / recover same action')); assert.ok(!html.includes('Approve update'))
})
test('restored session uses refresh CSRF and can load persisted conversation history', async () => {
  const calls=[]
  const api=new SessionApi('https://id.invalid','https://wedding.invalid',async (url,init) => {
    calls.push({url,...init})
    return Response.json({success:true,data:url.includes('/auth/refresh') ? {access_token:'new-synthetic',user:{id:'owner'}} : {items:[{id:'turn',user_text:'Persisted question'}],next_after:1,has_more:false}})
  })
  await api.restore('synthetic-csrf')
  const history=await api.request(conversationPath('wedding')+'/conversation/messages')
  assert.equal(calls[0].headers['X-CSRF-Token'],'synthetic-csrf');assert.equal(calls[1].headers.Authorization,'Bearer new-synthetic')
  assert.equal(history.items[0].user_text,'Persisted question')
})
test('durable approval awaiting dispatch can continue or be rejected', () => {
  const html=renderToStaticMarkup(React.createElement(ActionCard,{action:{id:'approved',kind:'tasks',status:'APPROVED',payload:{operation:'UPDATE',current:{title:'Old'},changes:{title:'New'}},result:null,error_code:null},busy:false,onDecision:()=>{}}))
  assert.ok(html.includes('Continue approved action'));assert.ok(html.includes('Reject'));assert.ok(!html.includes('Saved by Planning'))
})
