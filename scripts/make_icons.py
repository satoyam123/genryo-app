"""ロゴ（円を切ってKにしたマーク）から、Web・Androidのアイコンと起動画面の画像を作り直す。
使い方: python3 scripts/make_icons.py   （必要: pip install playwright && playwright install chromium）"""
import os
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, 'android/app/src/main/res')
VOLT, INK, SPLASH = '#D4F25A', '#0C0E0D', '#161C36'
DISC = 'M36 7.23A45 45 0 0 0 36 92.77ZM45 50V5.28A45 45 0 0 1 83.48 19.94ZM45 50V94.72A45 45 0 0 0 83.48 80.06Z'

def mark(color, scale):  # マークを中央に置く。scale はマークの直径÷画像の辺（マーク自体は100中90）
    k = scale / 0.9
    return f'<g transform="translate(50 50) scale({k}) translate(-50 -50)"><path d="{DISC}" fill="{color}"/></g>'
def svg(w, h, inner, vb='0 0 100 100'):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{vb}">{inner}</svg>'
full = lambda s, scale: svg(s, s, f'<rect width="100" height="100" fill="{VOLT}"/>{mark(INK, scale)}')
rounded = lambda s: svg(s, s, f'<rect x="4" y="4" width="92" height="92" rx="21" fill="{VOLT}"/>{mark(INK, .62)}')
circle = lambda s: svg(s, s, f'<circle cx="50" cy="50" r="48" fill="{VOLT}"/>{mark(INK, .56)}')
fore = lambda s: svg(s, s, mark(INK, .44))   # アダプティブアイコン：中央66/108の安全な円の中に収める
def splash(w, h):
    d = min(w, h) * .26
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><rect width="{w}" height="{h}" fill="{SPLASH}"/><g transform="translate({w/2-d/2} {h/2-d/2}) scale({d/100})"><path d="{DISC}" fill="{VOLT}"/></g></svg>'

jobs = [('icon-192.png', 192, 192, full(192, .62), False), ('icon-512.png', 512, 512, full(512, .56), False), ('apple-touch-icon.png', 180, 180, full(180, .66), False)]
for d, s in (('mdpi', 48), ('hdpi', 72), ('xhdpi', 96), ('xxhdpi', 144), ('xxxhdpi', 192)):
    f = round(s * 108 / 48)
    jobs += [(f'{RES}/mipmap-{d}/ic_launcher.png', s, s, rounded(s), True), (f'{RES}/mipmap-{d}/ic_launcher_round.png', s, s, circle(s), True),
             (f'{RES}/mipmap-{d}/ic_launcher_foreground.png', f, f, fore(f), True)]
for d, (w, h) in {'drawable': (480, 320), 'drawable-land-mdpi': (480, 320), 'drawable-land-hdpi': (800, 480), 'drawable-land-xhdpi': (1280, 720), 'drawable-land-xxhdpi': (1600, 960),
                  'drawable-land-xxxhdpi': (1920, 1280), 'drawable-port-mdpi': (320, 480), 'drawable-port-hdpi': (480, 800), 'drawable-port-xhdpi': (720, 1280),
                  'drawable-port-xxhdpi': (960, 1600), 'drawable-port-xxxhdpi': (1280, 1920)}.items():
    jobs.append((f'{RES}/{d}/splash.png', w, h, splash(w, h), False))

with sync_playwright() as p:
    b = p.chromium.launch()
    for path, w, h, s, transparent in jobs:
        out = path if os.path.isabs(path) else os.path.join(ROOT, path)
        if not os.path.isdir(os.path.dirname(out)): continue
        pg = b.new_page(viewport={'width': w, 'height': h})
        pg.set_content(f'<html><body style="margin:0;background:transparent">{s}</body></html>')
        pg.screenshot(path=out, clip={'x': 0, 'y': 0, 'width': w, 'height': h}, omit_background=transparent); pg.close()
    b.close()
print(len(jobs), 'images written')
