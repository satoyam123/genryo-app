#!/usr/bin/env python3
"""src/index.src.html に Chart.js と src/ext/ の追加機能を埋め込み、公開用の index.html を生成する。

使い方: python3 scripts/build.py
オフラインでも動くよう、Chart.js を CDN ではなくファイル内に直接埋め込む。
src/ext/ は本体（index.src.html）と別ファイルにして、同時に編集してもぶつからないようにするための置き場。ファイル名の順で埋め込む。
  *.css     </head> の直前
  *.pre.js  本体のスクリプトの前（本体が起動時に呼ぶ関数を置く）
  *.js      本体のスクリプトの後（</body> の直前。本体の関数や画面を使う）
"""
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "index.src.html"
EXT = ROOT / "src" / "ext"
LIB = ROOT / "vendor" / "chart.umd.min.js"
OUT = ROOT / "index.html"
PLACEHOLDER = "/*__CHARTJS__*/"
MAIN = "<script>\n"  # 本体のスクリプトの始まり（Chart.js の <script> の次）

src = SRC.read_text(encoding="utf-8")
if src.count(PLACEHOLDER) != 1:
    raise SystemExit(f"{SRC} にプレースホルダ {PLACEHOLDER} がちょうど1つ必要です")
lib = LIB.read_text(encoding="utf-8").replace("</script", "<\\/script")
header = "/*! Chart.js v4.6.2 | MIT License | https://www.chartjs.org */\n"
# 設定画面の一番下に出す「いつ作った版か」（日本時間）。入っているアプリが新しいかどうかを見分けるため
stamp = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M JST")


def ext(match):
    return sorted(p for p in EXT.glob("*") if match(p.name)) if EXT.is_dir() else []


def inline(files):
    return "".join(f"/* {p.name} */\n{p.read_text(encoding='utf-8')}\n" for p in files)


css = inline(ext(lambda n: n.endswith(".css")))
pre = inline(ext(lambda n: n.endswith(".pre.js"))).replace("</script", "<\\/script")
post = inline(ext(lambda n: n.endswith(".js") and not n.endswith(".pre.js"))).replace("</script", "<\\/script")

out = src
if css:
    i = out.index("</head>")
    out = out[:i] + "<style>\n" + css + "</style>\n" + out[i:]
if pre:
    i = out.index(MAIN, out.index(PLACEHOLDER))
    out = out[:i] + "<script>\n" + pre + "</script>\n" + out[i:]
if post:
    i = out.rindex("</body>")
    out = out[:i] + "<script>\n" + post + "</script>\n" + out[i:]
out = out.replace(PLACEHOLDER, header + lib).replace("__BUILD__", stamp)
OUT.write_text(out, encoding="utf-8")
print(f"built {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes)")
