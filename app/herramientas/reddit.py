#!/usr/bin/env python3
"""Radar de Reddit: busca los posts con video más calientes de los subs de GTA, los ordena por
reacción de la gente (upvotes, comentarios y upvotes por hora) y guarda los candidatos para remasterizar.

La idea: investigar en una sola app (Reddit, que es gratis y no gasta IA) y de ahí sacar el material
fresco que ya validó la gente para pasarlo a nuestras cuentas (X, etc.). No baja nada: solo descubre y rankea.

  python3 reddit.py                      top del día de los subs por defecto
  python3 reddit.py --t week             top de la semana
  python3 reddit.py --sub GTA6,gtaonline otros subs (coma)
  python3 reddit.py --caliente           ordena por 'rising' (lo que está subiendo ahora) en vez del top
  python3 reddit.py --diag                prueba qué forma de acceso a Reddit acepta esta conexión

Escribe reddit_resultado.json (lo mismo que ves impreso) y te lista el top 30.
Para cada candidato te dice la URL de la fuente (v.redd.it / YouTube / Streamable / X) para que lo bajes
con nuestro flujo normal (capturar.py / procesar.py) y lo subas con el marco.
"""
import json, sys, time, pathlib, datetime, urllib.request, urllib.error

OUT = pathlib.Path('.')
SUBS = ['GTA6', 'GTA', 'gtaonline', 'GTAV']
# Reddit frena el User-Agent de Python; pide uno de navegador. Si igual da 403 (pasa desde
# servidores/VPN), corré la herramienta desde tu conexión de casa, como el radar de YouTube.
# Reddit rechaza según el User-Agent y el host. No hay uno que ande siempre, así que probamos
# varias combinaciones y nos quedamos con la primera que devuelva 200. Reddit pide un UA
# descriptivo propio (los que imitan navegador los marca como bot y tira 404/403).
ESTRATEGIAS = [
    ('www.reddit.com', 'python:gta6-equipo:1.0 (radar de contenido del equipo)'),
    ('www.reddit.com', 'gta6-equipo/1.0'),
    ('old.reddit.com', 'python:gta6-equipo:1.0 (radar de contenido del equipo)'),
    ('www.reddit.com', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
                       '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'),
]
_SIRVE = []   # cuando una estrategia anda, la usamos primero para los demás subs
# dominios de los que SÍ podemos sacar video para remasterizar
HOSTS_VIDEO = ('v.redd.it', 'youtube.com', 'youtu.be', 'streamable.com',
               'x.com', 'twitter.com', 'clips.twitch.tv', 'twitch.tv', 'imgur.com')
PALABRAS_ALERTA = ['easter egg', 'secret', 'secreto', 'oculto', 'hidden', 'misterio', 'mystery', 'glitch',
                   'alien', 'ovni', 'ufo', 'monster', 'ghost', 'fantasma', 'terror', 'horror', 'creepy',
                   'leak', 'filtrado', 'bug', 'realistic', 'realista', 'bigfoot', 'zombie', 'haunted', 'rage']


def alerta(t):
    t = (t or '').lower()
    return [k for k in PALABRAS_ALERTA if k in t]


def pedir_json(host, ua, sub, orden, t, limite=50):
    """Un intento concreto (host + UA). Devuelve el JSON, o levanta la excepción para que el caller la vea."""
    extra = f'?t={t}&limit={limite}&raw_json=1' if orden == 'top' else f'?limit={limite}&raw_json=1'
    url = f'https://{host}/r/{sub}/{orden}.json{extra}'
    cab = {'User-Agent': ua, 'Accept': 'application/json', 'Accept-Language': 'es-AR,es;q=0.9,en;q=0.8'}
    with urllib.request.urlopen(urllib.request.Request(url, headers=cab), timeout=30) as r:
        return json.loads(r.read().decode('utf-8'))


def por_la_app(sub, orden, t, limite=50):
    """Vía oficial: la app consulta Reddit con OAuth. Las claves están en Vercel, no en esta compu."""
    import equipo
    return equipo.pedir('GET', f'/api/reddit?sub={sub}&orden={orden}&t={t}&limite={limite}', timeout=60)


def traer(sub, orden, t, limite=50):
    """Primero por la app (OAuth). Si no está configurada, prueba el JSON público."""
    try:
        return por_la_app(sub, orden, t, limite)
    except Exception as e:
        msg = str(e)
        if 'REDDIT_CLIENT_ID' in msg:
            print('La app todavía no tiene las claves de Reddit (REDDIT_CLIENT_ID/SECRET en Vercel). '
                  'Pruebo el acceso público…', file=sys.stderr)
        else:
            print(f'r/{sub}: la app no pudo traerlo ({msg[:90]}). Pruebo el acceso público…', file=sys.stderr)
    vistos = []
    for host, ua in (_SIRVE + [e for e in ESTRATEGIAS if e not in _SIRVE]):
        try:
            j = pedir_json(host, ua, sub, orden, t, limite)
            if (host, ua) not in _SIRVE:
                _SIRVE.insert(0, (host, ua))   # a partir de ahora, esta primero
            return j
        except urllib.error.HTTPError as e:
            vistos.append(f'{host} {e.code}')
            if e.code == 429:
                break   # frenó: no sirve seguir martillando
        except Exception as e:
            vistos.append(f'{host} {type(e).__name__}')
    print(f'r/{sub}: sin acceso ({", ".join(vistos)})', file=sys.stderr)
    return None


def diagnostico():
    """Prueba cada estrategia contra r/GTA6 y muestra el código, para ver qué acepta esta conexión."""
    print('Probando acceso a Reddit (r/GTA6):', file=sys.stderr)
    ok = False
    try:
        j = por_la_app('GTA6', 'top', 'week', 5)
        n = len(j.get('data', {}).get('children', []))
        print(f'  OK  200  por la app (OAuth) | posts={n}', file=sys.stderr)
        ok = True
    except Exception as e:
        print(f'  ERR --   por la app (OAuth) | {str(e)[:70]}', file=sys.stderr)
    for host, ua in ESTRATEGIAS:
        try:
            j = pedir_json(host, ua, 'GTA6', 'top', 'week', 5)
            n = len(j.get('data', {}).get('children', []))
            print(f'  OK  200  {host:16} | posts={n} | UA={ua[:34]}', file=sys.stderr)
            ok = True
        except urllib.error.HTTPError as e:
            print(f'  ERR {e.code}  {host:16} | UA={ua[:34]}', file=sys.stderr)
        except Exception as e:
            print(f'  ERR --   {host:16} | {type(e).__name__}: {str(e)[:30]}', file=sys.stderr)
    print(('Hay al menos una estrategia que anda: el radar va a funcionar.' if ok
           else 'Ninguna anda desde esta conexión: toca OAuth de Reddit (gratis, lo configuramos).'), file=sys.stderr)


def media(d):
    """Devuelve (tipo, url) de la fuente de video del post, o None si no hay video que podamos usar."""
    dom = (d.get('domain') or '').lower()
    if d.get('is_video'):
        rv = ((d.get('media') or {}).get('reddit_video') or
              (d.get('secure_media') or {}).get('reddit_video') or {})
        fb = rv.get('fallback_url')
        if fb:
            return ('v.redd.it', d['url'])   # yt-dlp/capturar.py bajan v.redd.it por el permalink/url
    url = d.get('url') or ''
    if any(h in dom for h in HOSTS_VIDEO) and not dom.endswith('redd.it'):
        if 'youtu' in dom:
            return ('youtube', url)
        if 'streamable' in dom:
            return ('streamable', url)
        if 'twitch' in dom:
            return ('twitch', url)
        if 'x.com' in dom or 'twitter' in dom:
            return ('x', url)
        if 'imgur' in dom and (url.endswith('.gifv') or url.endswith('.mp4')):
            return ('imgur', url)
    return None


def main():
    args = sys.argv[1:]
    if '--diag' in args:
        diagnostico()
        return
    t = args[args.index('--t') + 1] if '--t' in args else 'day'
    subs = (args[args.index('--sub') + 1].split(',') if '--sub' in args else SUBS)
    orden = 'rising' if '--caliente' in args else 'top'
    ahora = time.time()
    filas = []
    for sub in [s.strip() for s in subs if s.strip()]:
        j = traer(sub, orden, t)
        if not j:
            continue
        for hijo in j.get('data', {}).get('children', []):
            d = hijo.get('data', {})
            if d.get('over_18') or d.get('stickied'):
                continue
            m = media(d)
            if not m:
                continue
            ups = d.get('ups') or d.get('score') or 0
            coment = d.get('num_comments') or 0
            creado = d.get('created_utc') or 0
            horas = max((ahora - creado) / 3600, 0.5) if creado else None
            vph = round(ups / horas) if horas else 0
            filas.append(dict(
                id=d.get('id'), titulo=(d.get('title') or '').strip(), sub=sub,
                autor=d.get('author'), ups=ups, comentarios=coment,
                ratio=d.get('upvote_ratio'), horas=round(horas, 1) if horas else None, vph=vph,
                fuente_tipo=m[0], fuente_url=m[1],
                permalink='https://www.reddit.com' + (d.get('permalink') or ''),
                fecha=datetime.datetime.fromtimestamp(creado, datetime.timezone.utc).date().isoformat() if creado else None,
                alerta=alerta(d.get('title'))))
    # puntaje: lo caliente (ups/hora) manda, y los comentarios pesan porque es lo que de verdad reacciona la gente
    filas.sort(key=lambda m: (-(m['vph'] + m['comentarios'] * 2), -m['ups'], -bool(m['alerta'])))
    top = filas[:60]
    (OUT / 'reddit_resultado.json').write_text(
        json.dumps({'actualizado': int(ahora * 1000), 'orden': orden, 'ventana': t,
                    'subs': subs, 'posts': top}, ensure_ascii=False, indent=1))
    print(f'Guardado reddit_resultado.json ({len(filas)} candidatos de {len(subs)} subs, orden {orden})', file=sys.stderr)
    for m in top[:30]:
        print(f"{m['vph']:>7} u/h | {m['ups']:>7} ↑ | {m['comentarios']:>5} 💬 | {m['fuente_tipo']:10} | "
              f"r/{m['sub'][:12]:12} | {'ALERTA ' if m['alerta'] else '       '}| {m['titulo'][:62]}")
    if top:
        print('SIGUIENTE: elegí uno, bajá la fuente con capturar.py/procesar.py y subilo con nuestro marco. '
              'La fuente_url es de dónde sale el video (v.redd.it se baja por el permalink).', file=sys.stderr)


if __name__ == '__main__':
    main()
