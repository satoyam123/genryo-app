#!/usr/bin/env python3
"""Android アプリ（Capacitor）に入れる Web ファイルを www/ にそろえる。

使い方: python3 scripts/build.py && python3 scripts/copy_www.py
www/ は毎回作り直す生成物なので、Git には入れない。
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "www"
FILES = ["index.html", "manifest.webmanifest", "icon-192.png", "icon-512.png", "apple-touch-icon.png"]

if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir()
for name in FILES:
    shutil.copy2(ROOT / name, OUT / name)
print(f"copied {len(FILES)} files to {OUT.relative_to(ROOT)}/")
