"""scripts/awards.py・fetch_awards.py の単体試験。実行: python3 -m unittest discover -s tests"""
import html, io, json, pathlib, sys, tempfile, unittest, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import awards, fetch_awards  # noqa: E402


def line(i, title, amount="1000000.00", mc="S1", name="株式会社テスト", hn="7011003005763", date="2026-05-01"):
    return f'"{i:019d}","{title}","{date}","{amount}","{mc}","8002010","{name}","{hn}"\r\n'


def make_data(d, lines):
    csvtext = "\ufeff" + "".join(lines)
    with zipfile.ZipFile(pathlib.Path(d) / "successful_bid_record_info_all_2026.zip", "w") as z:
        z.writestr("successful_bid_record_info_all_2026.csv", csvtext.encode("utf-8"))
    (pathlib.Path(d) / "meta.json").write_text(json.dumps({"fetched_at": "2026-12-20", "files": {}}), encoding="utf-8")


def page(title, body, path, desc="", ld=None):
    return f"<html><title>{title}</title><body>{body}</body></html>"


class T(unittest.TestCase):
    def test_amount_format(self):
        self.assertEqual(awards.fmt_yen("31389000.00"), "31,389,000 円")
        self.assertEqual(awards.fmt_yen("1073500000.00"), "1,073,500,000 円")
        self.assertEqual(awards.fmt_yen("0.00"), "金額の記載なし")
        self.assertEqual(awards.fmt_yen(""), "金額の記載なし")
        self.assertEqual(awards.fmt_yen("abc"), "金額の記載なし")

    def test_individual_hidden(self):
        rows = awards.parse_rows(line(1, "ホームページ制作", name="山田　太郎", hn="") + line(2, "ホームページ制作", name="株式会社ＡＢＣ"))
        self.assertEqual(rows[0]["winner"], awards.HIDDEN)
        self.assertEqual(rows[0]["houjin"], "")
        self.assertNotIn("山田", json.dumps(rows, ensure_ascii=False))  # 名前はメモリ上にも残さない
        self.assertEqual(rows[1]["winner"], "株式会社ABC")  # NFKC で半角に
        # 法人番号が 13 桁でない行も非表示
        bad = awards.parse_rows(line(3, "x", name="個人事業 花子", hn="123"))
        self.assertEqual(bad[0]["winner"], awards.HIDDEN)

    def test_no_name_in_output_and_houjin_link(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as s:
            ls = [line(i, f"ホームページ更新業務{i}", date=f"2026-05-{i:02d}") for i in range(1, 6)]
            ls.append(line(6, "ホームページ更新業務6", name="山田　花子", hn=""))
            make_data(d, ls)
            out, st = awards.build_awards(d, pathlib.Path(s), "https://x/", page, html.escape, [], "2026-12-20")
            t = (pathlib.Path(s) / "award/kw/homepage.html").read_text(encoding="utf-8")
            self.assertNotIn("山田", t)
            self.assertIn(awards.HIDDEN, t)
            self.assertIn(awards.HOUJIN_URL + "7011003005763", t)
            self.assertIn("1,000,000 円", t)
            self.assertIn("取得日 2026-12-20", t)
            self.assertIn("出典", t)
            self.assertIn("award/index.html", out)

    def test_thin_pages_not_built(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as s:
            ls = [line(i, f"翻訳業務{i}") for i in range(1, 5)] + [line(10 + i, f"ホームページ更新{i}") for i in range(5)]  # 翻訳 4 件・ホームページ 5 件
            make_data(d, ls)
            out, st = awards.build_awards(d, pathlib.Path(s), "https://x/", page, html.escape, [], "2026-12-20")
            self.assertIn("award/kw/homepage.html", out)
            self.assertNotIn("award/kw/translation.html", out)
            self.assertFalse((pathlib.Path(s) / "award/kw/translation.html").exists())
            self.assertEqual(st["kw"], 1)

    def test_english_keyword_boundary(self):
        self.assertEqual(awards.keywords_of(awards.norm("ＭＡＩＮ棟の改修")), [])
        self.assertIn("AI", awards.keywords_of(awards.norm("ＡＩを活用した調査")))
        self.assertIn("DX", awards.keywords_of("DX推進支援"))

    def test_fetch_validate(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("a.csv", "x\n" * 100)
        self.assertEqual(fetch_awards.validate(buf.getvalue()), 100)
        with self.assertRaises(ValueError):
            fetch_awards.validate(buf.getvalue(), prev_rows=1000)  # 行数が半分未満 → 前回を保つ
        with self.assertRaises(Exception):
            fetch_awards.validate(b"not a zip")
        self.assertEqual(fetch_awards.current_fy(__import__("datetime").date(2027, 3, 31)), 2026)
        self.assertEqual(fetch_awards.current_fy(__import__("datetime").date(2027, 4, 1)), 2027)


if __name__ == "__main__":
    unittest.main()
