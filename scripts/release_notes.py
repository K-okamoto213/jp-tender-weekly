#!/usr/bin/env python3
"""最新の週の GitHub Release の本文を標準出力に書く。使い方: python3 scripts/release_notes.py WEEK_ID"""
import json, pathlib, sys

w = json.loads((pathlib.Path(__file__).resolve().parent.parent / "data" / "weeks" / f"{sys.argv[1]}.json").read_text(encoding="utf-8"))
print(f"{w['start']}〜{w['end']} の公告 {len(w['items'])} 件。\n")
print(f"https://k-okamoto213.github.io/jp-tender-weekly/weeks/{w['week']}.html\n")
for i in w["items"][:10]:
    print(f"- {i['date']} {i['org']}: {i['name'][:60]}")
print("\n出典: 官公需情報ポータルサイト検索API https://www.kkj.go.jp/s/")
