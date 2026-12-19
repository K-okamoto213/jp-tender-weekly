#!/usr/bin/env python3
"""公開中のサイトの自己点検と指標の記録(推論なし)。GitHub Actions から毎日動かす。

使い方: python3 scripts/check.py SITE_URL MAX_AGE_DAYS
- SITE_URL/status.json を取り、built_at が MAX_AGE_DAYS 日より古ければ失敗。index.html と feed.xml/sitemap.xml の HTTP 200 を確かめる。
- data/metrics.csv に 1 行追記: 日付, http_ok, 最新の週, 件数, stars, watchers, forks, 訪問(解析があれば), 失敗の理由。
- 失敗なら終了コード 1(ワークフローが issue を立てる → GitHub が所有者に通知)。
環境変数: GITHUB_REPOSITORY, GITHUB_TOKEN(公開の数字だけを読む)、GOATCOUNTER_CODE(任意・公開の訪問数)。
"""
import csv, datetime, json, os, pathlib, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
JST = datetime.timezone(datetime.timedelta(hours=9))
site, max_age = sys.argv[1].rstrip("/") + "/", float(sys.argv[2])


def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "site-selfcheck", **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.read()


errors, row = [], {"date": datetime.datetime.now(JST).date().isoformat()}
try:
    st, body = get(site + "status.json?ts=" + str(int(datetime.datetime.now().timestamp())))
    s = json.loads(body)
    age = (datetime.datetime.now(JST) - datetime.datetime.fromisoformat(s["built_at"])).total_seconds() / 86400
    row.update(latest=s.get("latest_week", s.get("updated", "")), items=s.get("latest_items", s.get("rows", "")))
    if age > max_age:
        errors.append(f"built_at が {age:.1f} 日前(上限 {max_age})")
    for extra in s.get("stale", []):
        errors.append("鮮度: " + extra)
except Exception as ex:
    errors.append(f"status.json: {ex}")
for p in ["", "sitemap.xml"]:
    try:
        st, _ = get(site + p)
        if st != 200:
            errors.append(f"{p or 'index'} HTTP {st}")
    except Exception as ex:
        errors.append(f"{p or 'index'}: {ex}")
row["http_ok"] = int(not any(x.startswith(("status.json:", "index", "sitemap")) for x in errors))
repo, tok = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
if repo:
    try:
        _, b = get(f"https://api.github.com/repos/{repo}", {"Authorization": f"Bearer {tok}"} if tok else {})
        r = json.loads(b)
        row.update(stars=r["stargazers_count"], watchers=r["subscribers_count"], forks=r["forks_count"])
    except Exception as ex:
        errors.append(f"github api: {ex}")
gc = os.environ.get("GOATCOUNTER_CODE", "").strip()
row["visits"] = ""
if gc:  # GoatCounter の公開カウンター(サイト全体の総数)。設定で「公開」にしたときだけ読める
    try:
        _, b = get(f"https://{gc}.goatcounter.com/counter/TOTAL.json")
        row["visits"] = json.loads(b).get("count", "").replace("\u202f", "").replace(",", "")
    except Exception as ex:
        row["visits"] = "err"
row["errors"] = " | ".join(errors)
path = ROOT / "data" / "metrics.csv"
cols = ["date", "http_ok", "latest", "items", "stars", "watchers", "forks", "visits", "errors"]
path.parent.mkdir(parents=True, exist_ok=True)
new = not path.exists()
with path.open("a", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
    if new:
        w.writeheader()
    w.writerow(row)
print(json.dumps(row, ensure_ascii=False))
sys.exit(1 if errors else 0)
