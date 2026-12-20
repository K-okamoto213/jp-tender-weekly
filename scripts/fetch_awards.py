#!/usr/bin/env python3
"""調達ポータルの落札実績オープンデータ(全件データ・当年度分の zip 1 ファイル、約 1MB)を 1 回だけ取得して data/awards/ に置く。

規約: https://www.p-portal.go.jp/pps-web-biz/resources/app/html/sitepolicy.html の「利用条件」(政府標準利用規約 第2.0版準拠)。
  全件データは月 1 回(前月末時点)更新なので、週 1 回・1 リクエストで十分。取得の上限: 1 回の実行で 1 ファイル(20MB まで)。
取得や検証に失敗したら、前回のデータをそのまま残して正常終了する(ページは前回のデータで保たれる)。標準ライブラリのみ。
使い方: python3 scripts/fetch_awards.py [--fy 2026]
"""
import argparse, datetime, hashlib, io, json, pathlib, sys, urllib.request, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "awards"
URL = "https://api.p-portal.go.jp/pps-web-biz/UAB03/OAB0301?fileversion=v001&filename=successful_bid_record_info_all_{fy}.zip"
JST = datetime.timezone(datetime.timedelta(hours=9))
MAX_BYTES = 20 * 1024 * 1024
UA = "jp-tender-weekly (+https://github.com/K-okamoto213/jp-tender-weekly)"


def current_fy(today):
    return today.year if today.month >= 4 else today.year - 1


def validate(blob, prev_rows=0):
    """zip として読め、CSV が 1 つあり、行数が前回の半分以上であること。行数を返す。"""
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
        if len(names) != 1:
            raise ValueError(f"csv が {len(names)} 個")
        n = zf.read(names[0]).count(b"\n")
    if n < 10 or (prev_rows and n < prev_rows * 0.5):
        raise ValueError(f"行数が不自然: {n}(前回 {prev_rows})")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fy", type=int)
    a = ap.parse_args()
    now = datetime.datetime.now(JST)
    fy = a.fy or current_fy(now.date())
    name = f"successful_bid_record_info_all_{fy}.zip"
    DATA.mkdir(parents=True, exist_ok=True)
    meta_p = DATA / "meta.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {"files": {}}
    try:
        req = urllib.request.Request(URL.format(fy=fy), headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as r:
            blob = r.read(MAX_BYTES + 1)
        if len(blob) > MAX_BYTES:
            raise ValueError("20MB 超")
        rows = validate(blob, meta["files"].get(name, {}).get("rows", 0))
    except Exception as ex:  # 失敗しても前回のデータを残す(公開は止めない)
        print(f"WARN 落札実績の取得に失敗。前回のデータを使う: {ex}", file=sys.stderr)
        return
    (DATA / name).write_bytes(blob)
    meta["files"][name] = {"sha256": hashlib.sha256(blob).hexdigest(), "rows": rows}
    meta["fetched_at"] = now.date().isoformat()
    meta["source"] = "調達ポータル 落札実績オープンデータ https://www.p-portal.go.jp/"
    meta_p.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{name} rows={rows} -> {DATA.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
