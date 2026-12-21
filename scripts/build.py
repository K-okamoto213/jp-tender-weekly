#!/usr/bin/env python3
"""data/weeks/*.json から静的サイト(site/)を作る。依存なし。

出力: index.html(最新の週)、weeks/<週>.html、kw/<分野>.html・pref/<地域>.html・org/<機関>.html+org/index.html(発注機関別、2 件以上の機関だけ。週をまたいだ一覧、検索の入口)、
topics.html、feed.xml(Atom)、status.json(自己点検用)、sitemap.xml(lastmod 付き)、robots.txt、about.html、IndexNow の鍵のファイル。
アクセス解析: 環境変数 GOATCOUNTER_CODE があるときだけ GoatCounter(Cookie なし・個人を特定しない)のタグを入れる。
検索の入口のページは、件数が MIN_ITEMS 未満なら作らない(薄いページを増やさない)。
"""
import datetime, hashlib, html, json, os, pathlib, collections, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import awards  # 落札結果のページ(調達ポータルの落札実績オープンデータ)
import guides  # 入札の基礎知識(法令・省庁・調達ポータルの公開資料だけ、t_83681024)

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
BASE = os.environ.get("SITE_URL", "https://k-okamoto213.github.io/jp-tender-weekly/")
GC = os.environ.get("GOATCOUNTER_CODE", "").strip()
JST = datetime.timezone(datetime.timedelta(hours=9))
MIN_ITEMS = 3
MIN_ORG_ITEMS = 2  # 発注機関別の個別ページは、2 件以上たまった機関だけ(1 件の機関は一覧にも出さない)
INDEXNOW_KEY = "afc48e3d1227b9c40541f48214f35f8f"  # 公開が前提の鍵(秘密ではない。IndexNow の仕様で site/ に置く)
_V = ROOT / "google-site-verification.txt"  # Search Console の「HTML タグ」の content の値(公開される値で秘密ではない)。無ければ何も入れない
GSV = _V.read_text(encoding="utf-8").strip() if _V.exists() else ""
DESC = "国・独立行政法人・自治体の入札公告のうち、小さな IT・Web・翻訳・データ・動画の案件を毎週まとめる無料の週報。"
e = html.escape

KW_SLUG = {"ホームページ": "homepage", "ウェブサイト": "website", "システム開発": "system-dev", "システム改修": "system-mod",
           "アプリ": "app", "翻訳": "translation", "多言語": "multilingual", "データ入力": "data-entry", "データ化": "digitize",
           "生成AI": "generative-ai", "AI": "ai", "RPA": "rpa", "動画制作": "video", "SNS": "sns", "デジタル化": "digitalization", "DX": "dx",
           "情報システム": "info-system", "ソフトウェア": "software", "クラウド": "cloud", "運用保守": "operation-maintenance", "ネットワーク": "network"}
PREFS = ("北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 "
         "山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 "
         "愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県").split()
PREF_SLUG = {p: f"{i:02d}" for i, p in enumerate(PREFS, 1)}

CSS = """body{font:16px/1.7 system-ui,sans-serif;max-width:900px;margin:0 auto;padding:1em;color:#222}
a{color:#0b57d0}h1{font-size:1.5em}h2{font-size:1.15em;border-bottom:1px solid #ddd;margin-top:1.6em}
li{margin:.35em 0}.m{color:#666;font-size:.88em}.note{background:#f4f6f8;padding:.7em 1em;border-radius:6px;font-size:.92em}
footer{margin-top:3em;font-size:.85em;color:#555;border-top:1px solid #ddd;padding-top:1em}nav a{margin-right:1em}"""


def analytics():
    if not GC:
        return ""
    return (f'<script data-goatcounter="https://{e(GC)}.goatcounter.com/count" '
            'async src="//gc.zgo.at/count.js"></script>')


def page(title, body, path, desc=DESC, ld=None):
    ldj = (f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>' if ld else "")
    return f"""<!doctype html><html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<meta property="og:type" content="website"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{BASE}{path}"><meta property="og:locale" content="ja_JP"><meta property="og:site_name" content="入札の週報">
<meta name="twitter:card" content="summary">{f'<meta name="google-site-verification" content="{e(GSV)}">' if GSV else ""}
<link rel="canonical" href="{BASE}{path}"><link rel="alternate" type="application/atom+xml" href="{BASE}feed.xml" title="入札の週報">
<style>{CSS}</style>{ldj}{analytics()}</head><body>
<nav><a href="{BASE}">最新の週</a><a href="{BASE}archive.html">過去の週</a><a href="{BASE}topics.html">分野別・地域別</a><a href="{BASE}award/index.html">落札結果</a><a href="{BASE}guide/index.html">入札の基礎知識</a><a href="{BASE}feed.xml">RSS(Atom)</a><a href="{BASE}about.html">このサイトについて</a></nav>
{body}
<footer>出典: <a href="https://www.kkj.go.jp/s/">官公需情報ポータルサイト</a>(中小企業庁)の検索API を用いて作成しています。
ポータルは発注機関の公告のすべての掲載を保証しておらず、このサイトも同様です。入札の参加の前に、必ず各発注機関の原文を確認してください。
解説ページ(入札の基礎知識)は公的資料から作成し、確認日を記載しています。同じ運営のサイト: <a href="https://k-okamoto213.github.io/">公開サイト一覧</a> / <a href="https://k-okamoto213.github.io/invoice-soft-hikaku/">請求書ソフト比較</a>。
このサイトは自動で生成しています(人の編集なし)。</footer></body></html>"""


def place(i):
    return i["pref"] + (i["city"] if i["city"] else "") or "国など"


def item_li(i):
    price = f" / 予定価格 {i['price']:,} 円" if i.get("price") else ""
    link = f'<a href="{e(i["uri"])}" rel="nofollow noopener">{e(i["name"][:110])}</a>' if i["uri"] else e(i["name"][:110])
    return f"<li>{link}<br><span class=m>{e(i['date'])} ・ {e(i['org'])}({e(place(i))}) ・ {e(i['proc'] or '方式の記載なし')}{e(price)}</span></li>"


def org_key(name):
    """機関名の表記ゆれ(末尾の「様」・空白)だけ揃える。別の機関は統合しない。"""
    return (name or "").strip().removesuffix("様").strip()


def org_slug(key):
    """日本語の機関名から URL 用の固定の短い名前(同じ名前なら毎週同じ)。"""
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]


def week_title(w):
    c = collections.Counter(i["kws"][0] for i in w["items"])
    kws = [k for k, _ in c.most_common(3)]
    head = "・".join(kws) + "などの" if kws else ""
    return f"{head}入札公告 {w['start']}〜{w['end']}({len(w['items'])} 件)| 入札の週報"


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
        more = f' <a class=m href="{BASE}kw/{KW_SLUG[kw]}.html">過去の分も見る</a>' if kw in LANDING_KW else ""
        parts.append(f"<h2>{e(kw)}({len(rows)} 件){more}</h2><ul>")
        parts.extend(item_li(i) for i in rows)
        parts.append("</ul>")
    if not items:
        parts.append("<p>この週は該当する公告がありませんでした。</p>")
    return "\n".join(parts)


def listing(label, rows, intro):
    rows = sorted(rows, key=lambda i: i["date"], reverse=True)[:200]
    nweeks = len({i["_week"] for i in rows})
    body = [f"<h1>{e(label)}の入札公告の一覧</h1>",
            f"<p class=note>{e(intro)} 掲載 <b>{len(rows)} 件</b>(新しい順、{nweeks} 週分)。毎週月曜に自動で追加されます。"
            f"件名の語で機械的に選んでいます。参加の判断は必ず原文で。</p><ul>"]
    body.extend(item_li(i) for i in rows)
    body.append("</ul>")
    return "\n".join(body), rows


LANDING_KW = set()


def main():
    weeks = sorted((json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "data" / "weeks").glob("*.json")),
                   key=lambda w: w["start"], reverse=True)
    if not weeks:
        raise SystemExit("data/weeks が空")
    for d in ("weeks", "kw", "pref", "org"):
        (SITE / d).mkdir(parents=True, exist_ok=True)
    # 週をまたいだ一覧(検索の入口)。件数が少ないものは作らない
    allitems = [dict(i, _week=w["week"]) for w in weeks for i in w["items"]]
    by_kw, by_pref = collections.defaultdict(list), collections.defaultdict(list)
    for i in allitems:
        by_kw[i["kws"][0]].append(i)
        by_pref[i["pref"]].append(i)
    LANDING_KW.update(k for k, r in by_kw.items() if k in KW_SLUG and len(r) >= MIN_ITEMS)
    lastmod = {}
    for w in weeks:
        p = f"weeks/{w['week']}.html"
        (SITE / p).write_text(page(week_title(w), week_body(w), p), encoding="utf-8")
        lastmod[p] = w["fetched_at"][:10]
    latest = weeks[0]
    ld_ds = {"@context": "https://schema.org", "@type": "Dataset", "name": "入札の週報(小さな IT・Web・翻訳の官公需)",
             "description": DESC + " 官公需情報ポータルサイトの検索API から件名の語で機械的に選び、毎週月曜に自動で更新します。",
             "url": BASE, "inLanguage": "ja", "isAccessibleForFree": True,
             "temporalCoverage": f"{weeks[-1]['start']}/{latest['end']}", "spatialCoverage": "日本",
             "isBasedOn": "https://www.kkj.go.jp/s/", "creator": {"@type": "Organization", "name": "jp-tender-weekly"},
             "distribution": [{"@type": "DataDownload", "encodingFormat": "application/atom+xml", "contentUrl": BASE + "feed.xml"}]}
    (SITE / "index.html").write_text(page("入札の週報(小さな IT・Web・翻訳・生成AI の官公需、毎週更新・無料)", week_body(latest), "", ld=ld_ds), encoding="utf-8")
    lastmod[""] = latest["fetched_at"][:10]
    topics = {"kw": [], "pref": []}
    for kw in sorted(LANDING_KW):
        p = f"kw/{KW_SLUG[kw]}.html"
        body, rows = listing(kw, by_kw[kw], f"件名に「{kw}」を含む国・独立行政法人・大学・自治体の入札公告。")
        (SITE / p).write_text(page(f"{kw}の入札公告の一覧({len(rows)} 件・毎週更新)| 入札の週報", body, p,
                                   desc=f"件名に「{kw}」を含む入札公告 {len(rows)} 件の一覧。官公需情報ポータルサイトから毎週月曜に自動で更新する無料の週報。"), encoding="utf-8")
        topics["kw"].append((kw, p, len(rows)))
        lastmod[p] = max(i["date"] for i in rows)
    for pref, rows in by_pref.items():
        if pref not in PREF_SLUG or len(rows) < MIN_ITEMS:
            continue
        p = f"pref/{PREF_SLUG[pref]}.html"
        body, rows = listing(pref, rows, f"{pref}の発注機関(国の出先・独立行政法人・大学・自治体)による、小さな IT・Web・翻訳・データ・動画の入札公告。")
        (SITE / p).write_text(page(f"{pref}の IT・Web・翻訳の入札公告({len(rows)} 件・毎週更新)| 入札の週報", body, p,
                                   desc=f"{pref}の小さな IT・Web・翻訳・データ・動画の入札公告 {len(rows)} 件。毎週月曜に自動で更新する無料の週報。"), encoding="utf-8")
        topics["pref"].append((pref, p, len(rows)))
        lastmod[p] = max(i["date"] for i in rows)
    AD = ROOT / "data" / "awards"
    amin = awards.ministry_pages(AD) if AD.exists() and awards.load_meta(AD) else {}  # 府省名 → 落札結果のページ
    by_org = collections.defaultdict(list)
    for i in allitems:
        if org_key(i["org"]):
            by_org[org_key(i["org"])].append(i)
    orgs = []
    for org, rows in sorted(by_org.items(), key=lambda t: (-len(t[1]), t[0])):
        if len(rows) < MIN_ORG_ITEMS:
            continue
        p = f"org/{org_slug(org)}.html"
        body, rows = listing(org, rows, f"{org}が出した、小さな IT・Web・翻訳・データ・動画の入札公告。")
        body += f'<p class=m><a href="{BASE}org/index.html">発注機関別の一覧へ</a> ・ <a href="{BASE}topics.html">分野別・地域別</a></p>'
        for mn, mp in amin.items():  # 府省名で始まる機関 → その府省の落札結果へ
            if org.startswith(mn):
                body += f'<p class=m><a href="{BASE}{mp}">{e(mn)}の落札結果(IT・Web・翻訳などの分野)を見る</a></p>'
                break
        ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{org}の入札公告", "url": BASE + p,
              "inLanguage": "ja", "isPartOf": {"@type": "WebSite", "name": "入札の週報", "url": BASE}}
        (SITE / p).write_text(page(f"{org}の入札公告の一覧({len(rows)} 件・毎週更新)| 入札の週報", body, p, ld=ld,
                                   desc=f"{org}の小さな IT・Web・翻訳・データ・動画の入札公告 {len(rows)} 件。毎週月曜に自動で更新する無料の週報。"), encoding="utf-8")
        orgs.append((org, p, len(rows)))
        lastmod[p] = max(i["date"] for i in rows)
    award_pages, award_stats = {}, {"rows": 0, "kw": 0, "min": 0}
    if amin or (AD.exists() and awards.load_meta(AD)):
        award_pages, award_stats = awards.build_awards(AD, SITE, BASE, page, e, orgs, awards.load_meta(AD)["fetched_at"], LANDING_KW)
        lastmod.update(award_pages)
    aw_note = (f'<p class=m><a href="{BASE}award/index.html">国の機関の落札結果(分野別・府省別)</a>もあります。</p>' if award_pages else "")
    ob = ["<h1>発注機関別の入札公告</h1>",
          f"<p class=note>{MIN_ORG_ITEMS} 件以上たまった発注機関だけ一覧のページを作っています(機関名は公告の表記のまま)。毎週月曜に自動で更新されます。</p><ul>"]
    ob += [f'<li><a href="{BASE}{p}">{e(k)}</a>({n} 件)</li>' for k, p, n in orgs]
    ob.append(f'</ul><p class=m><a href="{BASE}topics.html">分野別・地域別</a></p>{aw_note}')
    (SITE / "org" / "index.html").write_text(page("発注機関別の入札公告の一覧 | 入札の週報", "\n".join(ob), "org/index.html"), encoding="utf-8")
    lastmod["org/index.html"] = lastmod[""]
    tb = ["<h1>分野別・地域別の入札公告</h1>",
          f"<p class=note>{MIN_ITEMS} 件以上たまった分野・地域だけ一覧のページを作っています。毎週月曜に自動で更新されます。</p><h2>分野別</h2><ul>"]
    tb += [f'<li><a href="{BASE}{p}">{e(k)}</a>({n} 件)</li>' for k, p, n in sorted(topics["kw"], key=lambda t: -t[2])]
    tb.append("</ul><h2>地域別</h2><ul>")
    tb += [f'<li><a href="{BASE}{p}">{e(k)}</a>({n} 件)</li>' for k, p, n in sorted(topics["pref"], key=lambda t: t[1])]
    tb.append(f'</ul><p><a href="{BASE}org/index.html">発注機関別の一覧もあります</a>({len(orgs)} 機関)。</p>' + aw_note)
    (SITE / "topics.html").write_text(page("分野別・地域別の入札公告 | 入札の週報", "\n".join(tb), "topics.html"), encoding="utf-8")
    lastmod["topics.html"] = lastmod[""]
    # 入札の基礎知識(guides.py。一次資料の出典・確認日つき)
    (SITE / "guide").mkdir(exist_ok=True)
    gl = []
    for g_path, g_short, g_h1, g_desc, g_body, g_cites in guides.guides(BASE):
        g_ld = {"@context": "https://schema.org", "@graph": [
            {"@type": "Article", "headline": g_h1, "inLanguage": "ja", "datePublished": guides.CHECKED, "dateModified": guides.CHECKED,
             "description": g_desc, "author": {"@type": "Organization", "name": "jp-tender-weekly"}, "mainEntityOfPage": BASE + g_path,
             "citation": [{"@type": "WebPage", "name": n, "url": u} for n, u in g_cites]},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "入札の週報", "item": BASE},
                {"@type": "ListItem", "position": 2, "name": "入札の基礎知識", "item": BASE + "guide/index.html"},
                {"@type": "ListItem", "position": 3, "name": g_short, "item": BASE + g_path}]}]}
        (SITE / g_path).write_text(page(g_h1 + " | 入札の週報", g_body, g_path, desc=g_desc, ld=g_ld), encoding="utf-8")
        lastmod[g_path] = guides.CHECKED
        gl.append((g_path, g_short, g_desc))
    gb = "<h1>入札の基礎知識</h1><p class=note>入札・随意契約・参加資格の基本を、法令・省庁・調達ポータルの公開資料だけを出典にして整理しています(確認日つき)。</p><ul>" + "".join(
        f'<li><a href="{BASE}{p}">{e(n)}</a> — {e(d)}</li>' for p, n, d in gl) + "</ul>"
    gb += f'<p>週ごとの案件の一覧は<a href="{BASE}archive.html">過去の週</a>、分野別・地域別は<a href="{BASE}topics.html">分野別・地域別</a>にあります。</p>'
    (SITE / "guide" / "index.html").write_text(page("入札の基礎知識(少額随意契約・統一資格) | 入札の週報", gb, "guide/index.html"), encoding="utf-8")
    lastmod["guide/index.html"] = guides.CHECKED
    guide_urls = ["guide/index.html"] + [g[0] for g in gl]
    arch = "<h1>過去の週</h1><ul>" + "".join(
        f'<li><a href="{BASE}weeks/{w["week"]}.html">{w["start"]} 〜 {w["end"]}</a>({len(w["items"])} 件)</li>' for w in weeks) + "</ul>"
    arch += f'<p>入札の制度の基本(少額随意契約の基準額・全省庁統一資格)は<a href="{BASE}guide/index.html">入札の基礎知識</a>にまとめています。</p>'
    (SITE / "archive.html").write_text(page("過去の週 | 入札の週報", arch, "archive.html"), encoding="utf-8")
    lastmod["archive.html"] = lastmod[""]
    lastmod["about.html"] = lastmod[""]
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
    urls = ["", "topics.html", "archive.html", "about.html", "org/index.html"] + guide_urls + [t[1] for t in topics["kw"] + topics["pref"] + orgs] + list(award_pages) + [f"weeks/{w['week']}.html" for w in weeks]
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="utf-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
        "".join(f"<url><loc>{BASE}{p}</loc>" + (f"<lastmod>{lastmod[p]}</lastmod>" if p in lastmod else "") + "</url>" for p in urls) + "</urlset>", encoding="utf-8")
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n", encoding="utf-8")
    (SITE / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")
    status = {"built_at": now, "latest_week": latest["week"], "latest_end": latest["end"],
              "latest_items": len(latest["items"]), "weeks": len(weeks), "analytics": bool(GC),
              "pages": len(urls), "landing_pages": len(topics["kw"]) + len(topics["pref"]) + len(orgs) + len(award_pages), "award_pages": len(award_pages), "award_rows": award_stats["rows"], "indexnow_key": INDEXNOW_KEY}
    (SITE / "status.json").write_text(json.dumps(status, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(status, ensure_ascii=False))


if __name__ == "__main__":
    main()
