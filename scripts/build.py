#!/usr/bin/env python3
"""data/weeks/*.json から静的サイト(site/)を作る。依存なし。

出力: index.html(最新の週)、weeks/<週>.html、feed.xml(Atom)、status.json(自己点検用)、sitemap.xml、robots.txt、about.html
アクセス解析: 環境変数 GOATCOUNTER_CODE があるときだけ GoatCounter(Cookie なし・個人を特定しない)のタグを入れる。
"""
import datetime, html, json, os, pathlib, collections

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
BASE = os.environ.get("SITE_URL", "https://k-okamoto213.github.io/jp-tender-weekly/")
GC = os.environ.get("GOATCOUNTER_CODE", "").strip()
JST = datetime.timezone(datetime.timedelta(hours=9))
e = html.escape

CSS = """body{font:16px/1.7 system-ui,sans-serif;max-width:900px;margin:0 auto;padding:1em;color:#222}
a{color:#0b57d0}h1{font-size:1.5em}h2{font-size:1.15em;border-bottom:1px solid #ddd;margin-top:1.6em}
li{margin:.35em 0}.m{color:#666;font-size:.88em}.note{background:#f4f6f8;padding:.7em 1em;border-radius:6px;font-size:.92em}
footer{margin-top:3em;font-size:.85em;color:#555;border-top:1px solid #ddd;padding-top:1em}nav a{margin-right:1em}"""


def analytics():
    if not GC:
        return ""
    return (f'<script data-goatcounter="https://{e(GC)}.goatcounter.com/count" '
            'async src="//gc.zgo.at/count.js"></script>')


def page(title, body, path):
    return f"""<!doctype html><html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="国・独立行政法人・自治体の入札公告のうち、小さな IT・Web・翻訳・データ・動画の案件を毎週まとめる無料の週報。">
<link rel="canonical" href="{BASE}{path}"><link rel="alternate" type="application/atom+xml" href="{BASE}feed.xml" title="入札の週報">
<style>{CSS}</style>{analytics()}</head><body>
<nav><a href="{BASE}">最新の週</a><a href="{BASE}archive.html">過去の週</a><a href="{BASE}feed.xml">RSS(Atom)</a><a href="{BASE}about.html">このサイトについて</a></nav>
{body}
<footer>出典: <a href="https://www.kkj.go.jp/s/">官公需情報ポータルサイト</a>(中小企業庁)の検索API を用いて作成しています。
ポータルは発注機関の公告のすべての掲載を保証しておらず、このサイトも同様です。入札の参加の前に、必ず各発注機関の原文を確認してください。
このサイトは自動で生成しています(人の編集なし)。</footer></body></html>"""


def week_body(w):
    items = w["items"]
    by_kw = collections.defaultdict(list)
    for i in items:
        by_kw[i["kws"][0]].append(i)
    prefs = collections.Counter(i["pref"] or "国など" for i in items).most_common(8)
    parts = [f"<h1>入札の週報 {e(w['start'])} 〜 {e(w['end'])}</h1>",
             f"<p class=note>対象: 公告の件名に {len(w['keywords'])} の語(ホームページ・システム開発・翻訳・生成AI など)を含む案件 <b>{len(items)} 件</b>。"
             f"都道府県の上位: {e('、'.join(f'{p} {n}' for p, n in prefs))}。<br>"
             f"取得: {e(w['fetched_at'])}。件名の語で機械的に分類しており、内容の要約や評価はしていません。</p>"]
    for kw in w["keywords"]:
        rows = by_kw.get(kw)
        if not rows:
            continue
        parts.append(f"<h2>{e(kw)}({len(rows)} 件)</h2><ul>")
        for i in rows:
            place = i["pref"] + (i["city"] if i["city"] else "") or "国など"
            price = f" / 予定価格 {i['price']:,} 円" if i.get("price") else ""
            link = f'<a href="{e(i["uri"])}" rel="nofollow noopener">{e(i["name"][:110])}</a>' if i["uri"] else e(i["name"][:110])
            parts.append(f"<li>{link}<br><span class=m>{e(i['date'])} ・ {e(i['org'])}({e(place)}) ・ {e(i['proc'] or '方式の記載なし')}{e(price)}</span></li>")
        parts.append("</ul>")
    if not items:
        parts.append("<p>この週は該当する公告がありませんでした。</p>")
    return "\n".join(parts)


def main():
    weeks = sorted((json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "data" / "weeks").glob("*.json")),
                   key=lambda w: w["start"], reverse=True)
    if not weeks:
        raise SystemExit("data/weeks が空")
    (SITE / "weeks").mkdir(parents=True, exist_ok=True)
    for w in weeks:
        (SITE / "weeks" / f"{w['week']}.html").write_text(page(f"入札の週報 {w['start']}〜{w['end']}", week_body(w), f"weeks/{w['week']}.html"), encoding="utf-8")
    latest = weeks[0]
    (SITE / "index.html").write_text(page("入札の週報(小さな IT・Web・翻訳の官公需)", week_body(latest), ""), encoding="utf-8")
    arch = "<h1>過去の週</h1><ul>" + "".join(
        f'<li><a href="{BASE}weeks/{w["week"]}.html">{w["start"]} 〜 {w["end"]}</a>({len(w["items"])} 件)</li>' for w in weeks) + "</ul>"
    (SITE / "archive.html").write_text(page("過去の週 | 入札の週報", arch, "archive.html"), encoding="utf-8")
    about = """<h1>このサイトについて</h1>
<p>国・独立行政法人・大学・自治体の入札公告から、小さな事業者でも取りやすい IT・Web・翻訳・データ・動画の案件を、毎週月曜に自動でまとめています。無料です。</p>
<h2>更新を受け取る</h2><p><a href="feed.xml">RSS(Atom)</a> を RSS リーダーに登録するか、GitHub の
<a href="https://github.com/K-okamoto213/jp-tender-weekly">リポジトリ</a>で Watch → Custom → Releases を選ぶと、毎週の公開の通知が届きます。</p>
<h2>データと限界</h2><p>出典は官公需情報ポータルサイト(中小企業庁)の検索API です。ポータルへの登録は公開から 1 日程度遅れ、すべての公告を含むとは限りません。
件名の語だけで選んでいるため、関係のない案件が混ざることも、関係のある案件が漏れることもあります。参加の判断は必ず原文で行ってください。</p>
<h2>アクセスの計測とプライバシー</h2><p>このサイトは Cookie を使わず、個人を特定する情報を集めません。訪問数を数える場合は GoatCounter(IP アドレスを保存しない集計)だけを使います。</p>"""
    (SITE / "about.html").write_text(page("このサイトについて | 入札の週報", about, "about.html"), encoding="utf-8")
    now = datetime.datetime.now(JST).isoformat(timespec="seconds")
    entries = "".join(f"""<entry><title>入札の週報 {w['start']}〜{w['end']}({len(w['items'])} 件)</title>
<id>{BASE}weeks/{w['week']}.html</id><link href="{BASE}weeks/{w['week']}.html"/><updated>{w['fetched_at']}</updated>
<summary>{e(', '.join(i['name'][:40] for i in w['items'][:5]))}</summary></entry>""" for w in weeks[:12])
    (SITE / "feed.xml").write_text(f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>入札の週報(小さな IT・Web・翻訳の官公需)</title>
<id>{BASE}</id><link href="{BASE}"/><link rel="self" href="{BASE}feed.xml"/><updated>{latest['fetched_at']}</updated>
<author><name>jp-tender-weekly</name></author>{entries}</feed>""", encoding="utf-8")
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="utf-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
        "".join(f"<url><loc>{BASE}{p}</loc></url>" for p in ["", "archive.html", "about.html"] + [f"weeks/{w['week']}.html" for w in weeks]) + "</urlset>", encoding="utf-8")
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n", encoding="utf-8")
    status = {"built_at": now, "latest_week": latest["week"], "latest_end": latest["end"],
              "latest_items": len(latest["items"]), "weeks": len(weeks), "analytics": bool(GC)}
    (SITE / "status.json").write_text(json.dumps(status, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(status, ensure_ascii=False))


if __name__ == "__main__":
    main()
