#!/usr/bin/env python3
"""官公需情報ポータルサイト検索API から、前の週(月〜日、JST)の公告を集めて data/weeks/<週>.json に保存する。

使い方: python3 scripts/fetch.py [--end YYYY-MM-DD]
- 規約(https://www.kkj.go.jp/s/?tc=1 の 3): API 利用の旨とポータルへのリンクを明記する。継続的な大量アクセスをしない
  → 週 1 回、語ごとに 1 リクエスト、間隔 2 秒。語数の上限は 32(=呼び出し 32 回/週、2026-12 時点は 21)。増やすときは上限内で。
- 依存なし(標準ライブラリのみ)。
"""
import argparse, datetime, json, pathlib, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
KEYWORDS = ["ホームページ", "ウェブサイト", "システム開発", "システム改修", "アプリ",
            "翻訳", "多言語", "データ入力", "データ化", "生成AI", "AI", "RPA",
            "動画制作", "SNS", "デジタル化", "DX",
            "情報システム", "ソフトウェア", "クラウド", "運用保守", "ネットワーク"]
API = "http://www.kkj.go.jp/api/"
JST = datetime.timezone(datetime.timedelta(hours=9))
price_re = re.compile(r"予定価格[^0-9]{0,20}([0-9,]{4,})\s*円")


def z2h(s):
    return s.translate(str.maketrans("０１２３４５６７８９，", "0123456789,"))


def fetch(kw, period):
    q = urllib.parse.urlencode({"Project_Name": kw, "CFT_Issue_Date": period, "Count": 1000})
    req = urllib.request.Request(API + "?" + q, headers={"User-Agent": "jp-tender-weekly (+https://github.com/K-okamoto213/jp-tender-weekly)"})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except Exception as e:  # 一時的な失敗は 3 回まで
            last = e
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"API failed for {kw}: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", help="週の最後の日(日曜)。省略時は直前の日曜(JST)")
    a = ap.parse_args()
    today = datetime.datetime.now(JST).date()
    end = datetime.date.fromisoformat(a.end) if a.end else today - datetime.timedelta(days=(today.weekday() + 1) % 7 or 7)
    start = end - datetime.timedelta(days=6)
    iso = start.isocalendar()
    week_id = f"{iso[0]}-W{iso[1]:02d}"
    period = f"{start.isoformat()}/{end.isoformat()}"
    rows, hits = {}, {}
    for kw in KEYWORDS:
        root = ET.fromstring(fetch(kw, period))
        h = root.findtext(".//SearchHits")
        hits[kw] = int(h) if h and h.isdigit() else h
        for r in root.iter("SearchResult"):
            name = (r.findtext("ProjectName") or "").strip()
            date = (r.findtext("CftIssueDate") or "")[:10]
            org = (r.findtext("OrganizationName") or "").strip()
            key = (name, date, org)
            m = price_re.search(z2h(r.findtext("ProjectDescription") or ""))
            d = rows.setdefault(key, {
                "name": name, "date": date, "org": org,
                "pref": r.findtext("PrefectureName") or "", "city": r.findtext("CityName") or "",
                "proc": r.findtext("ProcedureType") or "", "uri": r.findtext("ExternalDocumentURI") or "",
                "price": int(m.group(1).replace(",", "")) if m else None, "kws": []})
            if kw not in d["kws"]:
                d["kws"].append(kw)
        time.sleep(2)
    items = sorted(rows.values(), key=lambda i: (i["date"], i["org"], i["name"]))
    out = {"week": week_id, "start": start.isoformat(), "end": end.isoformat(),
           "fetched_at": datetime.datetime.now(JST).isoformat(timespec="seconds"),
           "source": "官公需情報ポータルサイト検索API https://www.kkj.go.jp/s/",
           "keywords": KEYWORDS, "api_hits": hits, "items": items}
    p = ROOT / "data" / "weeks" / f"{week_id}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{week_id} {period} items={len(items)} -> {p.relative_to(ROOT)}")
    if not items and sum(v for v in hits.values() if isinstance(v, int)) == 0:
        sys.exit("0 件: API の変更か障害の疑い")


if __name__ == "__main__":
    main()
