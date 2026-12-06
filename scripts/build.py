#!/usr/bin/env python3
"""src/index.src.html に Chart.js を埋め込み、公開用の index.html を生成する。

使い方: python3 scripts/build.py
オフラインでも動くよう、Chart.js を CDN ではなくファイル内に直接埋め込む。
"""
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "index.src.html"
LIB = ROOT / "vendor" / "chart.umd.min.js"
OUT = ROOT / "index.html"
PLACEHOLDER = "/*__CHARTJS__*/"

src = SRC.read_text(encoding="utf-8")
if src.count(PLACEHOLDER) != 1:
    raise SystemExit(f"{SRC} にプレースホルダ {PLACEHOLDER} がちょうど1つ必要です")
lib = LIB.read_text(encoding="utf-8").replace("</script", "<\\/script")
header = "/*! Chart.js v4.6.2 | MIT License | https://www.chartjs.org */\n"
# 設定画面の一番下に出す「いつ作った版か」（日本時間）。入っているアプリが新しいかどうかを見分けるため
stamp = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M JST")
OUT.write_text(src.replace(PLACEHOLDER, header + lib).replace("__BUILD__", stamp), encoding="utf-8")
print(f"built {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes)")
