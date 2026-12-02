"""Prueba offline del radar de Reddit: con un payload de ejemplo (sin red), detecta las fuentes de
video, descarta lo que no sirve y ordena por reacción de la gente."""
import json, os, sys, importlib.util, tempfile, unittest

H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'herramientas')
spec = importlib.util.spec_from_file_location('reddit', os.path.join(H, 'reddit.py'))
reddit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reddit)


def post(**d):
    base = dict(id='x', title='GTA 6 clip', ups=10, score=10, num_comments=1,
                upvote_ratio=0.9, created_utc=0, author='a', permalink='/r/GTA6/comments/x/', domain='')
    base.update(d)
    return {'data': base}


class Reddit(unittest.TestCase):
    def test_detecta_fuentes(self):
        # v.redd.it (is_video con fallback)
        self.assertEqual(reddit.media({'is_video': True, 'url': 'https://v.redd.it/abc',
                                        'media': {'reddit_video': {'fallback_url': 'https://v.redd.it/abc/DASH_720.mp4'}}})[0], 'v.redd.it')
        # youtube
        self.assertEqual(reddit.media({'domain': 'youtu.be', 'url': 'https://youtu.be/xyz'})[0], 'youtube')
        # streamable
        self.assertEqual(reddit.media({'domain': 'streamable.com', 'url': 'https://streamable.com/aa'})[0], 'streamable')
        # imagen/texto -> None
        self.assertIsNone(reddit.media({'domain': 'i.redd.it', 'url': 'https://i.redd.it/p.jpg'}))
        self.assertIsNone(reddit.media({'domain': 'self.GTA6', 'url': 'https://reddit.com/r/GTA6/x'}))

    def test_rankea_y_filtra(self):
        payload = {'data': {'children': [
            post(id='v', title='glitch increíble', ups=500, num_comments=40, created_utc=0,
                 is_video=True, url='https://v.redd.it/v', media={'reddit_video': {'fallback_url': 'https://v.redd.it/v/DASH.mp4'}}),
            post(id='img', ups=9000, domain='i.redd.it', url='https://i.redd.it/p.jpg'),  # sin video -> fuera
            post(id='yt', title='momento gracioso', ups=100, num_comments=5, created_utc=0,
                 domain='youtube.com', url='https://youtube.com/watch?v=k'),
            post(id='nsfw', over_18=True, is_video=True, url='https://v.redd.it/n',
                 media={'reddit_video': {'fallback_url': 'https://v.redd.it/n/DASH.mp4'}}),  # nsfw -> fuera
        ]}}
        reddit.traer = lambda *a, **k: payload
        with tempfile.TemporaryDirectory() as d:
            reddit.OUT = __import__('pathlib').Path(d)
            sys.argv = ['reddit.py', '--sub', 'GTA6']
            reddit.main()
            res = json.loads((reddit.OUT / 'reddit_resultado.json').read_text())
        ids = [p['id'] for p in res['posts']]
        self.assertEqual(ids, ['v', 'yt'])            # imagen y nsfw descartados
        self.assertEqual(res['posts'][0]['id'], 'v')  # el de más reacción primero
        self.assertIn('glitch', res['posts'][0]['alerta'] and 'glitch' or '')  # detecta alerta


if __name__ == '__main__':
    unittest.main()
