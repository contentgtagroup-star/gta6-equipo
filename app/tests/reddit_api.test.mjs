import test from 'node:test'
import assert from 'node:assert/strict'

Object.assign(process.env, {
  TEAM_KEYS: JSON.stringify({ Eze: 'clave-de-prueba-suficientemente-larga' }),
  SUPABASE_URL: 'https://unit.supabase.co', SUPABASE_SERVICE_KEY: 'fixture'
})
const CLAVE = { 'x-clave': 'clave-de-prueba-suficientemente-larga' }
const { default: handler } = await import('../api/reddit.js')

function pedir (query, headers = CLAVE) {
  let out
  const res = {
    setHeader () {},
    status (c) { this.c = c; return this },
    send (b) { out = { c: this.c, body: b } },
    json (d) { out = { c: this.c, body: d } }
  }
  return handler({ method: 'GET', query, headers }, res).then(() => out)
}

test('sin las claves de Reddit avisa que faltan (503)', async () => {
  delete process.env.REDDIT_CLIENT_ID
  delete process.env.REDDIT_CLIENT_SECRET
  const r = await pedir({ sub: 'GTA6' })
  assert.equal(r.c, 503)
  assert.match(r.body.error, /REDDIT_CLIENT_ID/)
})

test('sin sub devuelve 400', async () => {
  process.env.REDDIT_CLIENT_ID = 'id'; process.env.REDDIT_CLIENT_SECRET = 'secreto'
  assert.equal((await pedir({})).c, 400)
})

test('sin la clave del equipo no responde', async () => {
  process.env.REDDIT_CLIENT_ID = 'id'; process.env.REDDIT_CLIENT_SECRET = 'secreto'
  assert.equal((await pedir({ sub: 'GTA6' }, {})).c, 401)
})

test('con claves pide token y devuelve el listado tal cual lo da Reddit', async () => {
  process.env.REDDIT_CLIENT_ID = 'id'; process.env.REDDIT_CLIENT_SECRET = 'secreto'
  const llamadas = []
  const listado = { data: { children: [{ data: { id: 'abc', title: 'un clip' } }] } }
  globalThis.fetch = async (url, opts) => {
    llamadas.push(String(url))
    if (String(url).includes('access_token')) {
      assert.match(opts.headers.Authorization, /^Basic /)
      return { ok: true, status: 200, json: async () => ({ access_token: 'tok', expires_in: 3600 }) }
    }
    assert.equal(opts.headers.Authorization, 'bearer tok')
    assert.ok(opts.headers['User-Agent'])
    return { ok: true, status: 200, json: async () => listado }
  }
  const r = await pedir({ sub: 'GTA6', orden: 'top', t: 'week', limite: '5' })
  assert.equal(r.c, 200)
  assert.deepEqual(r.body, listado)
  assert.ok(llamadas.some(u => u.includes('oauth.reddit.com/r/GTA6/top')), 'pega al endpoint OAuth')
  assert.ok(llamadas.some(u => u.includes('t=week')), 'manda la ventana')
})

test('un orden o ventana raros no se pasan a Reddit', async () => {
  process.env.REDDIT_CLIENT_ID = 'id'; process.env.REDDIT_CLIENT_SECRET = 'secreto'
  let pedido = ''
  globalThis.fetch = async (url) => {
    pedido = String(url)
    if (pedido.includes('access_token')) return { ok: true, status: 200, json: async () => ({ access_token: 'tok', expires_in: 3600 }) }
    return { ok: true, status: 200, json: async () => ({ data: { children: [] } }) }
  }
  await pedir({ sub: 'GTA6', orden: 'borrar', t: 'siempre' })
  assert.ok(pedido.includes('/top'), 'cae en top')
  assert.ok(pedido.includes('t=week'), 'cae en week')
})
