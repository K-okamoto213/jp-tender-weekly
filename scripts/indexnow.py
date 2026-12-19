#!/usr/bin/env python3
"""公開した URL を IndexNow(Bing・Yandex・Naver・Seznam などが共有する通知の仕組み)に知らせる。依存なし・アカウント不要・費用 0。

使い方: python3 scripts/indexnow.py [--send]
- site/sitemap.xml の URL と site/status.json の indexnow_key を読み、送る内容を表示する。
- --send のときだけ https://api.indexnow.org/indexnow に POST する(GitHub Actions の公開の後で使う)。
- 鍵のファイルはサイトの下(<BASE><key>.txt)にあるので keyLocation を付ける。この場合、鍵はその下の URL だけを認める(仕様)。
- 失敗してもサイトの公開には影響しない(ワークフローは continue-on-error)。
"""
import json, pathlib, re, sys, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
urls = re.findall(r"<loc>([^<]+)</loc>", (SITE / "sitemap.xml").read_text(encoding="utf-8"))
key = json.loads((SITE / "status.json").read_text(encoding="utf-8"))["indexnow_key"]
if not urls or not (SITE / f"{key}.txt").exists():
    raise SystemExit("sitemap か鍵のファイルが無い")
base = urls[0] if urls[0].endswith("/") else urls[0].rsplit("/", 1)[0] + "/"
payload = {"host": urllib.parse.urlparse(base).netloc, "key": key, "keyLocation": f"{base}{key}.txt", "urlList": urls}
print(json.dumps({k: (v if k != "urlList" else f"{len(v)} 件") for k, v in payload.items()}, ensure_ascii=False))
if "--send" not in sys.argv:
    print("dry-run(--send で送る)")
    sys.exit(0)
req = urllib.request.Request("https://api.indexnow.org/indexnow", data=json.dumps(payload).encode(),
                             headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": "site-indexnow"})
try:
    with urllib.request.urlopen(req, timeout=60) as r:
        print("IndexNow HTTP", r.status)  # 200/202 = 受理
except urllib.error.HTTPError as ex:
    print("IndexNow HTTP", ex.code, ex.read()[:200])
    sys.exit(1)
