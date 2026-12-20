#!/usr/bin/env python3
"""調達ポータルの落札実績オープンデータ(data/awards/*.zip)から「分野別・府省別の落札結果」のページを作る。依存なし。

出典・条件(一次資料: https://www.p-portal.go.jp/pps-web-biz/resources/app/html/sitepolicy.html の「利用条件」):
  政府標準利用規約(第2.0版)準拠・CC BY 互換。商用・複製・公衆送信・翻案が自由。条件は ①出典の記載 ②編集・加工した旨の記載
  ③国が作成したかのような態様にしない。→ 各ページに出典(取得日つき)・加工した旨・非公式の旨を入れる。
個人情報: 法人番号の無い行(個人の可能性)は受注者名を出さず「個人等(非表示)」にする。
薄いページ: 件数が MIN_AWARD_ITEMS(5)未満の分野・府省のページは作らない。
"""
import csv, hashlib, io, json, pathlib, re, unicodedata, zipfile, collections

MIN_AWARD_ITEMS = 5
MAX_ROWS = 300  # 1 ページに載せる行の上限(新しい順)
HIDDEN = "個人等(非表示)"
HOUJIN_URL = "https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo="
SRC = "https://www.p-portal.go.jp/"
# 府省コード(CSV の 5 列目)→ 府省名。research/discovery16/scripts/analyze_pp_kkj.awk の対応表と同じ
MINISTRY = {
    "G1": "会計検査院", "H1": "人事院", "J1": "内閣府", "J3": "公正取引委員会", "J4": "公正取引委員会", "J5": "警察庁", "J6": "金融庁",
    "J7": "消費者庁", "J8": "個人情報保護委員会", "J9": "カジノ管理委員会", "JA": "こども家庭庁", "K1": "総務省", "K2": "公害等調整委員会",
    "K3": "消防庁", "L1": "法務省", "L2": "検察庁", "L3": "公安調査庁", "M1": "外務省", "N1": "財務省", "N2": "国税庁", "O1": "文部科学省",
    "O2": "文化庁", "P1": "厚生労働省", "Q1": "農林水産省", "Q2": "林野庁", "Q3": "水産庁", "R1": "経済産業省", "R2": "資源エネルギー庁",
    "R3": "特許庁", "R4": "中小企業庁", "S1": "国土交通省", "S3": "観光庁", "S4": "気象庁", "S5": "海上保安庁", "T1": "環境省",
    "T2": "原子力規制委員会", "U1": "防衛省", "W1": "デジタル庁", "A1": "衆議院", "B1": "参議院", "C1": "最高裁判所", "D1": "国立国会図書館"}
# 同じ名前の府省は 1 ページにまとめる(公正取引委員会)。URL 用の名前は最初のコード
MIN_SLUG = {}
for _c, _n in MINISTRY.items():
    MIN_SLUG.setdefault(_n, _c.lower())
# 分野 = scripts/fetch.py の KEYWORDS(build.py の KW_SLUG と同じ URL 名)。件名に語を含む落札を載せる
KW_SLUG = {"ホームページ": "homepage", "ウェブサイト": "website", "システム開発": "system-dev", "システム改修": "system-mod",
           "アプリ": "app", "翻訳": "translation", "多言語": "multilingual", "データ入力": "data-entry", "データ化": "digitize",
           "生成AI": "generative-ai", "AI": "ai", "RPA": "rpa", "動画制作": "video", "SNS": "sns", "デジタル化": "digitalization", "DX": "dx",
           "情報システム": "info-system", "ソフトウェア": "software", "クラウド": "cloud", "運用保守": "operation-maintenance",
           "ネットワーク": "network"}


def kw_regex(kw):
    """英字だけの語(AI・DX・SNS・RPA)は、他の英単語の一部(MAIN・INDEX など)に反応しないよう前後を限る。"""
    k = re.escape(kw)
    return re.compile((r"(?<![A-Za-z])" + k + r"(?![A-Za-z])") if re.fullmatch(r"[A-Za-z]+", kw) else k, re.I)


KW_RE = {k: kw_regex(k) for k in KW_SLUG}


def norm(s):
    return unicodedata.normalize("NFKC", s or "").strip()


def fmt_yen(v):
    """金額の書式: 31389000.00 → '31,389,000 円'。空・0・数字でない値は '金額の記載なし'。"""
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return "金額の記載なし"
    return f"{n:,} 円" if n > 0 else "金額の記載なし"


def valid_houjin(s):
    return bool(re.fullmatch(r"[0-9]{13}", (s or "").strip()))


def parse_rows(text):
    """CSV(UTF-8 BOM 付き、ヘッダなし)→ 行の辞書。列: 案件番号・件名・落札日・金額・府省コード・機関コード・受注者名・法人番号。"""
    out = []
    for r in csv.reader(io.StringIO(text.lstrip("\ufeff"))):
        if len(r) < 8:
            continue
        hn = r[7].strip()
        ok = valid_houjin(hn)
        out.append({"id": r[0].strip(), "title": norm(r[1]), "date": r[2].strip()[:10], "amount": r[3].strip(),
                    "min": r[4].strip(), "organ": r[5].strip(),
                    # 法人番号が無い・不正な行は受注者名を保持しない(個人の可能性。ここで落とし、以降の工程に名前を渡さない)
                    "winner": norm(r[6]) if ok else HIDDEN, "houjin": hn if ok else ""})
    return out


def load_rows(data_dir):
    rows = {}
    for z in sorted(pathlib.Path(data_dir).glob("successful_bid_record_info_all_*.zip")):
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                if n.lower().endswith(".csv"):
                    for r in parse_rows(zf.read(n).decode("utf-8", "replace")):
                        rows[r["id"] + "|" + r["date"] + "|" + r["houjin"] + r["winner"]] = r  # 重複は 1 件に
    return sorted(rows.values(), key=lambda r: (r["date"], r["id"]), reverse=True)


def keywords_of(title):
    return [k for k in KW_SLUG if KW_RE[k].search(title)]


def group(rows):
    """→ (分野 → 行, 府省名 → 行)。5 件未満は含めない。"""
    by_kw, by_min = collections.defaultdict(list), collections.defaultdict(list)
    for r in rows:
        ks = keywords_of(r["title"])
        for k in ks:
            by_kw[k].append(r)
        if ks and r["min"] in MINISTRY:  # 府省別も分野(H の検索語)に当たる件名だけ
            by_min[MINISTRY[r["min"]]].append(r)
    return ({k: v for k, v in by_kw.items() if len(v) >= MIN_AWARD_ITEMS},
            {k: v for k, v in by_min.items() if len(v) >= MIN_AWARD_ITEMS})


def row_li(r, e, show_min=True):
    w = e(r["winner"])
    if r["houjin"]:
        w = f'<a href="{HOUJIN_URL}{r["houjin"]}" rel="nofollow noopener">{w}</a>(法人番号 {r["houjin"]})'
    m = f" ・ {e(MINISTRY.get(r['min'], ''))}" if show_min and r["min"] in MINISTRY else ""
    return f"<li>{e(r['title'][:120])}<br><span class=m>{e(r['date'])} ・ {e(fmt_yen(r['amount']))} ・ 受注者: {w}{m}</span></li>"


def credit(fetched, e):
    return (f"<p class=m>出典: <a href=\"{SRC}\">調達ポータル</a>(デジタル庁)の落札実績オープンデータ(政府標準利用規約 第2.0版)。"
            f"取得日 {e(fetched)}。このサイトが件名の語・府省で分類して並べ替えたもの(編集・加工)で、国(府省等)が作成したものではありません。"
            f"法人番号の無い受注者(個人の可能性)は名称を載せていません。金額は落札価格(単価契約は単価)。契約の確認は必ず発注機関の公表資料で。</p>")


def build_awards(data_dir, site, base, page, e, org_pages, fetched, landing_kw=()):
    """site/award/ にページを書き、(URL のパス, 最終更新日(YYYY-MM-DD)) の辞書と統計を返す。
    org_pages: [(機関名, パス, 件数)]  既存の org/ ページ(府省名で始まる機関を相互にリンクする)。"""
    rows = load_rows(data_dir)
    by_kw, by_min = group(rows)
    if not by_kw and not by_min:
        return {}, {"rows": len(rows), "kw": 0, "min": 0}
    (site / "award").mkdir(parents=True, exist_ok=True)
    pages = {}
    kw_links, min_links = [], []
    for kw, rs in sorted(by_kw.items(), key=lambda t: -len(t[1])):
        p = f"award/kw/{KW_SLUG[kw]}.html"
        (site / "award" / "kw").mkdir(parents=True, exist_ok=True)
        pages[p] = (kw, rs, "kw")
        kw_links.append((kw, p, len(rs)))
    for mn, rs in sorted(by_min.items(), key=lambda t: -len(t[1])):
        p = f"award/org/{MIN_SLUG[mn]}.html"
        (site / "award" / "org").mkdir(parents=True, exist_ok=True)
        pages[p] = (mn, rs, "org")
        min_links.append((mn, p, len(rs)))
    out = {}
    for p, (label, rs, kind) in pages.items():
        shown = rs[:MAX_ROWS]
        total = sum(int(float(r["amount"])) for r in rs if r["amount"].replace(".", "", 1).isdigit())
        who = "分野" if kind == "kw" else "府省"
        if kind == "kw":
            head = f"{label}の落札結果(国の機関・{len(rs)} 件)"
            intro = f"件名に「{label}」を含む、国の機関(府省など)の落札実績。"
        else:
            head = f"{label}の落札結果(IT・Web・翻訳など分野別・{len(rs)} 件)"
            intro = f"{label}が発注した落札実績のうち、件名が入札の週報の分野(ホームページ・システム開発・翻訳・生成AI など)に当たるもの。"
        body = [f"<h1>{e(head)}</h1>",
                f"<p class=note>{e(intro)} 全 <b>{len(rs)} 件</b>(落札日が新しい順に {len(shown)} 件を掲載)、金額の合計 {e(f'{total:,}')} 円(取得日 {e(fetched)} 時点のデータ)。"
                f"件名の語で機械的に選んでいます。</p><ul>"]
        body += [row_li(r, e, show_min=(kind == "kw")) for r in shown]
        body.append("</ul>")
        body.append(credit(fetched, e))
        if kind == "kw":
            ann = f'この分野の入札公告: <a href="{base}kw/{KW_SLUG[label]}.html">{e(label)}の入札公告の一覧</a> ・ ' if label in landing_kw else ""
            body.append(f'<p class=m>{ann}<a href="{base}award/index.html">落札結果の一覧</a> ・ <a href="{base}topics.html">分野別・地域別</a></p>')
        else:
            rel = [(n, q) for n, q, c in org_pages if n.startswith(label)]
            if rel:
                body.append("<h2>この府省・機関の入札公告</h2><ul>" + "".join(f'<li><a href="{base}{q}">{e(n)}の入札公告</a></li>' for n, q in rel[:20]) + "</ul>")
            body.append(f'<p class=m><a href="{base}org/index.html">発注機関別の入札公告</a> ・ <a href="{base}award/index.html">落札結果の一覧</a></p>')
        ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": head, "url": base + p, "inLanguage": "ja",
              "isBasedOn": SRC, "isPartOf": {"@type": "WebSite", "name": "入札の週報", "url": base}}
        (site / p).write_text(page(f"{head}| 入札の週報", "\n".join(body), p, ld=ld,
                                   desc=f"{label}の落札結果 {len(rs)} 件(落札日・金額・受注者の法人名と法人番号)。調達ポータルの落札実績オープンデータを加工した、毎週更新の無料の索引。"), encoding="utf-8")
        out[p] = max(r["date"] for r in rs)
    ib = ["<h1>落札結果(分野別・府省別)</h1>",
          f"<p class=note>国の機関(府省など)の落札実績から、入札の週報の分野に当たる件名のものと、府省ごとの結果を並べたページです。{MIN_AWARD_ITEMS} 件以上ある分野・府省だけ作っています。"
          f"元データ全 {len(rows):,} 件。毎週月曜に自動で更新されます。</p><h2>分野別</h2><ul>"]
    ib += [f'<li><a href="{base}{p}">{e(k)}</a>({n} 件)</li>' for k, p, n in kw_links]
    ib.append("</ul><h2>府省別</h2><ul>")
    ib += [f'<li><a href="{base}{p}">{e(k)}</a>({n} 件)</li>' for k, p, n in min_links]
    ib.append(f'</ul>{credit(fetched, e)}<p class=m><a href="{base}topics.html">分野別・地域別の入札公告</a> ・ <a href="{base}org/index.html">発注機関別の入札公告</a></p>')
    ld = {"@context": "https://schema.org", "@type": "Dataset", "name": "国の機関の落札結果(分野別・府省別)", "url": base + "award/index.html",
          "inLanguage": "ja", "isAccessibleForFree": True, "isBasedOn": SRC, "creator": {"@type": "Organization", "name": "jp-tender-weekly"}}
    (site / "award" / "index.html").write_text(page("国の機関の落札結果(分野別・府省別)| 入札の週報", "\n".join(ib), "award/index.html", ld=ld,
                                                    desc=f"国の機関の落札結果を分野別・府省別に並べた索引({len(rows):,} 件のデータから)。調達ポータルの落札実績オープンデータを加工。"), encoding="utf-8")
    out["award/index.html"] = max(r["date"] for r in rows)
    return out, {"rows": len(rows), "kw": len(kw_links), "min": len(min_links)}


def load_meta(data_dir):
    p = pathlib.Path(data_dir) / "meta.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def ministry_pages(data_dir):
    """→ {府省名: ページのパス}(5 件以上ある府省だけ)。既存の org/ ページから落札結果へリンクするため。"""
    _, by_min = group(load_rows(data_dir))
    return {mn: f"award/org/{MIN_SLUG[mn]}.html" for mn in by_min}
