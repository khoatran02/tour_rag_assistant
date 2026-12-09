"""Unit tests for parsing, policy resolution, guards and the LLM fallback path.

    .venv/bin/python -m pytest -q        (or: python -m unittest discover tests)
"""
from __future__ import annotations

import datetime as dt
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tour_assistant.guard import ungrounded_numbers  # noqa: E402
from tour_assistant.parse_policy import build_policy_view, fee_for, parse_policy  # noqa: E402
from tour_assistant.parse_tour import check_tour, parse_tour  # noqa: E402
from tour_assistant.textnorm import fold, parse_money, parse_question_dates, repair_mojibake  # noqa: E402

AS_OF = dt.date(2026, 12, 9)


class TextNorm(unittest.TestCase):
    def test_fold(self):
        self.assertEqual(fold("Đà Lạt – Thành phố"), "da lat - thanh pho")

    def test_money_formats(self):
        vals = [(m.value, m.currency) for m in parse_money("5.990.000đ | 2,49 triệu | 39900000 VND | USD 2,390")]
        self.assertEqual(vals, [(5990000, "VND"), (2490000, "VND"), (39900000, "VND"), (2390, "USD")])

    def test_question_dates(self):
        hits = parse_question_dates("đi ngày 6/2 hoặc 31/02/2027", AS_OF)
        self.assertEqual({h.raw: h.date for h in hits}, {"31/02/2027": None, "6/2": dt.date(2027, 2, 6)})

    def test_mojibake_roundtrip(self):
        good = "Đồi chè trái tim, thác Dải Yếm"
        bad = "".join(bytes([b]).decode("cp1252", errors="ignore") or chr(b) for b in good.encode("utf-8"))
        fixed, ok = repair_mojibake(bad + "\n" + bad + "\n" + bad)
        self.assertTrue(ok)
        self.assertEqual(fixed.split("\n")[0], good)


TOUR = """CHƯƠNG TRÌNH DU LỊCH
SA PA – FANSIPAN
Mã tour: NDHAN-SPA-4N3D
Thời gian: 4 ngày 3 đêm
Cập nhật: 20/11/2026
🔥 Giá chỉ từ 1.990.000đ
LỊCH TRÌNH
Ngày 1: Hà Nội – Sa Pa.
Ngày 2: Fansipan.
Ngày 3: Về Hà Nội.
GIÁ TOUR VÀ NGÀY KHỞI HÀNH
Ngày khởi hành | Giá người lớn (VNĐ) | Giá trẻ em (VNĐ) | Ghi chú
01/11/2026 | 2.990.000 | 2.240.000 |
31/02/2027 | 2.990.000 | 2.240.000 |
18/12/2026 | 2.990.000 | 2.240.000 | Cao điểm
"""


class Tour(unittest.TestCase):
    def test_parse_and_issues(self):
        t = parse_tour(TOUR, "Tour_Sapa_3N2D.docx")
        self.assertEqual(t.code, "NDHAN-SPA-4N3D")
        self.assertEqual(len(t.itinerary), 3)
        self.assertEqual([r.date for r in t.prices], ["2026-11-01", None, "2026-12-18"])
        self.assertEqual(t.prices[2].note, "Cao điểm")
        check_tour(t, "Tour_Sapa_3N2D.docx", AS_OF)
        joined = " ".join(t.issues)
        for frag in ("không thống nhất", "không tồn tại", "đã qua", "quảng cáo"):
            self.assertIn(frag, joined)


BASE = """CÂU HỎI THƯỜNG GẶP – CHÍNH SÁCH
Số hiệu: CS-01/2025. Ngày hiệu lực: 01/01/2025.
Mục 2. Phí hủy tour
Mục 2.2. Tour nội địa: Hủy trước 15 ngày trở lên: phí 10% giá tour. Hủy từ 8 đến 14 ngày: phí 30%. Hủy trong ngày khởi hành hoặc không đến: phí 100%.
Mục 4. Hoàn tiền
Mục 4.1. Hoàn trong vòng 7 ngày làm việc."""
A1 = """VĂN BẢN SỬA ĐỔI SỐ 01/2025
Ngày hiệu lực: 01/07/2025.
Điều 1. Sửa đổi Mục 2.2 như sau: Tour nội địa hủy từ 8 đến 14 ngày trước ngày khởi hành: phí 25% giá tour. Các khoảng khác giữ nguyên."""
DRAFT = """DỰ THẢO – VĂN BẢN SỬA ĐỔI SỐ 03/2026
Trạng thái: chưa ban hành.
Điều 1. Sửa đổi Mục 2.2: Tour nội địa hủy trước 15 ngày trở lên: miễn phí hủy (0%)."""
FUTURE = """VĂN BẢN SỬA ĐỔI SỐ 09/2027
Ngày hiệu lực: 01/01/2027.
Điều 1. Sửa đổi Mục 2.2 như sau: Tour nội địa hủy từ 8 đến 14 ngày: phí 40%. Các khoảng khác giữ nguyên."""


class Policy(unittest.TestCase):
    def test_precedence(self):
        docs = [parse_policy(t, n, AS_OF) for t, n in ((BASE, "faq"), (A1, "a1"), (DRAFT, "draft"), (FUTURE, "future"))]
        self.assertEqual([d.status for d in docs], ["in_force", "in_force", "draft", "not_yet_effective"])
        views, issues = build_policy_view(docs)
        v22 = next(v for v in views if v.clause == "2.2")
        self.assertEqual(fee_for(v22.rules, 10).pct, 25)    # amended, future 40% not applied
        self.assertEqual(fee_for(v22.rules, 20).pct, 10)    # draft 0% not applied
        self.assertEqual(fee_for(v22.rules, 0).pct, 100)
        self.assertTrue(any("DỰ THẢO" in i for i in issues))
        self.assertTrue(any("tương lai" in i for i in issues))


class Guard(unittest.TestCase):
    def test_grounding(self):
        ev = "Giá người lớn 5.990.000đ, phí 25%"
        self.assertEqual(ungrounded_numbers("Giá 5.990.000đ, phí 25%", ev), set())
        self.assertEqual(ungrounded_numbers("Giá 5.490.000đ", ev), {"5490000"})
        self.assertEqual(ungrounded_numbers("dưới 2.000.000đ", ev, "tour dưới 2 triệu"), set())


class LLMFallback(unittest.TestCase):
    """The Claude path is exercised with a fake phraser (no network)."""

    @classmethod
    def setUpClass(cls):
        from tour_assistant.assistant import Assistant
        kb = ROOT / "data" / "kb.json"
        if not kb.exists():
            raise unittest.SkipTest("run build_kb first")
        cls.bot = Assistant(kb, as_of=AS_OF, llm="off")

    def _with(self, answer, status="answered"):
        from tour_assistant.llm import LLMAnswer
        self.bot.phraser = SimpleNamespace(
            phrase=lambda q, ev, draft: (LLMAnswer(status=status, answer=answer), {"input_tokens": 500, "output_tokens": 80}),
            model="fake")

    def tearDown(self):
        self.bot.phraser = None

    def test_llm_answer_accepted_when_grounded(self):
        self._with("Dạ, tour Huế khởi hành 09/01/2027 giá 4.390.000đ/người lớn ạ.")
        r = self.bot.ask("Giá tour Huế ngày 09/01/2027?")
        self.assertEqual((r.mode, r.status), ("llm", "answered"))

    def test_llm_answer_rejected_when_number_invented(self):
        self._with("Dạ, tour Huế giá 3.990.000đ ạ.")
        r = self.bot.ask("Giá tour Huế ngày 09/01/2027?")
        self.assertEqual(r.mode, "llm_rejected_ungrounded")
        self.assertIn("4.390.000", r.answer)

    def test_llm_not_called_for_conflict(self):
        self._with("Giá 1đ")
        r = self.bot.ask("Tour Phú Quốc giá bao nhiêu?")
        self.assertEqual((r.status, r.mode), ("conflict", "offline"))


class WebAPI(unittest.TestCase):
    """Handler functions of the test console, called directly (no socket)."""

    @classmethod
    def setUpClass(cls):
        from tour_assistant import server
        cls.srv = server
        cls.st = server.State(AS_OF, "off")

    def test_fee_uses_amended_bracket_and_skips_draft(self):
        r = self.srv.h_fee(self.st, {"scope": "domestic", "days": 10, "price": 3_000_000})
        self.assertEqual((r["pct"], r["amount"]), (25, 750_000))
        self.assertIn("DuThao", r["note"])

    def test_tour_detail_marks_invalid_and_tet_dates(self):
        code = next(c for c, t in self.st.bot().tours.items() if any(p["date"] is None for p in t["prices"]))
        t = self.srv.h_tour(self.st, {"code": [code]})
        self.assertIn("invalid", {p["state"] for p in t["prices"]})

    def test_upload_rejects_bad_folder_and_extension(self):
        for body in ({"folder": "../x", "filename": "a.txt", "b64": "YQ=="},
                     {"folder": "tours", "filename": "../../evil.sh", "b64": "YQ=="},
                     {"folder": "tours", "filename": "a.txt", "b64": "not base64!"}):
            with self.assertRaises(ValueError):
                self.srv.h_upload(self.st, body)

    def test_ask_validates_input(self):
        with self.assertRaises(ValueError):
            self.srv.h_ask(self.st, {"question": "  "})
        out = self.srv.h_ask(self.st, {"question": "Tour Phú Quốc giá bao nhiêu?", "use_llm": False})
        self.assertEqual(out["primary"]["status"], "conflict")


if __name__ == "__main__":
    unittest.main()
