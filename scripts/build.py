#!/usr/bin/env python3
"""src/index.src.html に Chart.js を埋め込み、公開用の index.html を生成する。

使い方: python3 scripts/build.py
オフラインでも動くよう、Chart.js を CDN ではなくファイル内に直接埋め込む。
"""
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
OUT.write_text(src.replace(PLACEHOLDER, header + lib), encoding="utf-8")
print(f"built {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes)")
