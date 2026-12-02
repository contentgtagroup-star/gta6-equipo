import { exigir, responder } from '../lib/comun.js'

// Radar de Reddit por la API oficial (OAuth). Reddit bloquea el JSON público desde casi cualquier
// conexión (403), así que vamos por OAuth de aplicación: solo lectura de lo que ya es público,
// sin cuenta ni contraseña de nadie. Las claves viven solo en Vercel (REDDIT_CLIENT_ID y
// REDDIT_CLIENT_SECRET); las compus del equipo nunca las ven, igual que con Twitch.
const UA = 'web:gta6-equipo:1.0 (radar de contenido del equipo)'
const ORDENES = ['top', 'rising', 'hot', 'new']
const VENTANAS = ['hour', 'day', 'week', 'month', 'year', 'all']
let token = null

export default async function handler (req, res) {
  const yo = exigir(req, res); if (!yo) return
  const id = process.env.REDDIT_CLIENT_ID
  const secreto = process.env.REDDIT_CLIENT_SECRET
  if (!id || !secreto) return responder(res, 503, { error: 'Falta configurar REDDIT_CLIENT_ID y REDDIT_CLIENT_SECRET en Vercel' })

  const sub = String(req.query.sub || '').replace(/[^A-Za-z0-9_]/g, '')
  if (!sub) return responder(res, 400, { error: 'Falta el sub (?sub=GTA6)' })
  const orden = ORDENES.includes(String(req.query.orden)) ? String(req.query.orden) : 'top'
  const t = VENTANAS.includes(String(req.query.t)) ? String(req.query.t) : 'week'
  const limite = Math.min(Math.max(Number(req.query.limite) || 50, 1), 100)

  try {
    if (!token || token.vence < Date.now() + 60000) {
      const r = await fetch('https://www.reddit.com/api/v1/access_token', {
        method: 'POST',
        headers: {
          Authorization: 'Basic ' + Buffer.from(id + ':' + secreto).toString('base64'),
          'Content-Type': 'application/x-www-form-urlencoded',
          'User-Agent': UA
        },
        body: new URLSearchParams({ grant_type: 'client_credentials' })
      })
      const d = await r.json().catch(() => ({}))
      if (!r.ok || !d.access_token) throw new Error('no se pudo autenticar (' + (d.error || r.status) + ')')
      token = { valor: d.access_token, vence: Date.now() + (d.expires_in || 3600) * 1000 }
    }
    const qs = new URLSearchParams({ limit: String(limite), raw_json: '1' })
    if (orden === 'top') qs.set('t', t)
    const r = await fetch(`https://oauth.reddit.com/r/${sub}/${orden}?${qs}`, {
      headers: { Authorization: 'bearer ' + token.valor, 'User-Agent': UA }
    })
    if (r.status === 401) token = null
    if (!r.ok) throw new Error(`r/${sub} respondió ${r.status}`)
    const d = await r.json()
    // se devuelve tal cual lo da Reddit: reddit.py ya sabe leer esta forma
    return responder(res, 200, d)
  } catch (e) {
    return responder(res, 502, { error: 'Reddit: ' + e.message })
  }
}
