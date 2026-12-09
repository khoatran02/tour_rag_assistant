"""Generate a SYNTHETIC sample corpus that mimics the assignment's data folder.

The real (anonymised) data folder was not available when this repo was built,
so this script produces ~30 tour programmes plus a cancellation/change policy
FAQ and amendments, in .docx and .pdf, with realistic data defects planted on
purpose. Every planted defect is listed in data/SAMPLE_DATA_KEY.md (kept
outside data/raw so the ingestion pipeline never reads it).

Replace data/raw with the real folder and re-run `python -m tour_assistant.build_kb`.

Usage:  python scripts/make_sample_data.py
"""
from __future__ import annotations

import datetime as dt
import random
import shutil
import subprocess
import sys
from pathlib import Path

from docx import Document
from pypdf import PdfWriter

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
TOURS = RAW / "tours"
POLICY = RAW / "chinh_sach"

rng = random.Random(20261209)

# ---------------------------------------------------------------------------
# Tour specs: (slug, code, name, region, from, days, nights, transport, base
# price VND, itinerary list). Itinerary has one entry per day.
# ---------------------------------------------------------------------------
TOUR_SPECS = [
    ("DaLat_4N3D", "NDSGN-DLT-4N3D", "Đà Lạt – Thành phố ngàn hoa", "nội địa", "TP. Hồ Chí Minh", 4, 3, "Xe du lịch đời mới", 3_890_000,
     ["TP.HCM – Đà Lạt. Ăn trưa tại Bảo Lộc, chiều tham quan Hồ Xuân Hương, chợ đêm Đà Lạt.",
      "Tham quan Thiền viện Trúc Lâm, Hồ Tuyền Lâm, thác Datanla (chi phí máng trượt tự túc).",
      "Đồi chè Cầu Đất, Làng Cù Lần, tối tự do khám phá phố núi.",
      "Mua sắm đặc sản tại chợ Đà Lạt, trả phòng, về TP.HCM."]),
    ("PhuQuoc_3N2D", "NDSGN-PQC-3N2D", "Phú Quốc – Đảo ngọc", "nội địa", "TP. Hồ Chí Minh", 3, 2, "Máy bay khứ hồi", 4_590_000,
     ["Bay TP.HCM – Phú Quốc. Tham quan Dinh Cậu, ngắm hoàng hôn tại Sunset Town.",
      "Tour cano 3 đảo An Thới, lặn ngắm san hô (dụng cụ lặn đã bao gồm).",
      "Tham quan nhà thùng nước mắm, cơ sở nuôi cấy ngọc trai, bay về TP.HCM."]),
    ("NhaTrang_4N3D", "NDSGN-NTR-4N3D", "Nha Trang – Biển xanh vẫy gọi", "nội địa", "TP. Hồ Chí Minh", 4, 3, "Tàu hỏa SE + xe du lịch", 3_490_000,
     ["Tàu hỏa TP.HCM – Nha Trang, nhận phòng khách sạn 4 sao.",
      "Tour 4 đảo: Hòn Mun, Hòn Tằm, Làng chài Trí Nguyên.",
      "Tháp Bà Ponagar, tắm bùn khoáng I-Resort (đã bao gồm vé).",
      "Tự do mua sắm tại chợ Đầm, tàu hỏa về TP.HCM."]),
    ("DaNang_HoiAn_4N3D", "NDSGN-DAD-4N3D", "Đà Nẵng – Hội An – Bà Nà Hills", "nội địa", "TP. Hồ Chí Minh", 4, 3, "Máy bay khứ hồi", 5_990_000,
     ["Bay TP.HCM – Đà Nẵng, tham quan bán đảo Sơn Trà, chùa Linh Ứng.",
      "Bà Nà Hills – Cầu Vàng, làng Pháp (vé cáp treo đã bao gồm, buffet trưa tự túc).",
      "Phố cổ Hội An, chùa Cầu, thả đèn hoa đăng trên sông Hoài.",
      "Ngũ Hành Sơn, làng đá Non Nước, bay về TP.HCM."]),
    ("Sapa_3N2D", "NDHAN-SPA-4N3D", "Sa Pa – Fansipan huyền thoại", "nội địa", "Hà Nội", 4, 3, "Xe giường nằm cao cấp", 2_990_000,
     ["Hà Nội – Sa Pa, chiều tham quan bản Cát Cát.",
      "Chinh phục Fansipan bằng cáp treo (vé cáp treo đã bao gồm), chợ đêm Sa Pa.",
      "Đèo Ô Quy Hồ, thác Bạc, về Hà Nội."]),
    ("HaLong_2N1D", "NDHAN-HLG-2N1D", "Vịnh Hạ Long – Ngủ đêm trên du thuyền", "nội địa", "Hà Nội", 2, 1, "Xe du lịch + du thuyền 5 sao", 3_290_000,
     ["Hà Nội – Hạ Long, lên du thuyền, tham quan hang Sửng Sốt, chèo kayak, ngủ đêm trên vịnh.",
      "Tập Tai Chi trên boong, thăm hang Luồn, về Hà Nội."]),
    ("HaGiang_4N3D", "NDHAN-HAG-4N3D", "Hà Giang – Cao nguyên đá Đồng Văn", "nội địa", "Hà Nội", 4, 3, "Xe du lịch", 3_590_000,
     ["Hà Nội – Hà Giang, check-in Cột mốc Km0.",
      "Cổng trời Quản Bạ, núi đôi Cô Tiên, dinh thự họ Vương.",
      "Cột cờ Lũng Cú, đèo Mã Pì Lèng, du thuyền sông Nho Quế.",
      "Phố cổ Đồng Văn, về Hà Nội."]),
    ("CanTho_MienTay_3N2D", "NDSGN-VCA-3N2D", "Cần Thơ – Sóc Trăng – Miền Tây sông nước", "nội địa", "TP. Hồ Chí Minh", 3, 2, "Xe du lịch", 2_290_000,
     ["TP.HCM – Cần Thơ, bến Ninh Kiều, du thuyền đêm trên sông Hậu.",
      "Chợ nổi Cái Răng, vườn trái cây, Sóc Trăng – chùa Dơi.",
      "Thiền viện Trúc Lâm Phương Nam, về TP.HCM."]),
    ("QuangBinh_3N2D", "NDHAN-VDH-3N2D", "Quảng Bình – Động Phong Nha – Thiên Đường", "nội địa", "Hà Nội", 3, 2, "Máy bay khứ hồi", 4_190_000,
     ["Bay Hà Nội – Đồng Hới, tắm biển Nhật Lệ.",
      "Động Phong Nha bằng thuyền, động Thiên Đường.",
      "Suối nước Moọc, bay về Hà Nội."]),
    ("ConDao_2N1D", "NDSGN-VCS-2N1D", "Côn Đảo – Hành trình tâm linh", "nội địa", "TP. Hồ Chí Minh", 2, 1, "Máy bay khứ hồi", 0,
     ["Bay TP.HCM – Côn Đảo, viếng nghĩa trang Hàng Dương, hệ thống nhà tù Côn Đảo.",
      "Bãi Đầm Trầu, chùa Núi Một, bay về TP.HCM."]),
    ("MocChau_2N1D", "NDHAN-MCH-2N1D", "Mộc Châu – Mùa hoa cải trắng", "nội địa", "Hà Nội", 2, 1, "Xe du lịch", 1_690_000,
     ["Hà Nội – Mộc Châu, đồi chè trái tim, thác Dải Yếm.",
      "Đồi hoa cải trắng, rừng thông bản Áng, về Hà Nội."]),
    ("NinhBinh_2N1D", "NDHAN-NBH-2N1D", "Ninh Bình – Tràng An – Bái Đính", "nội địa", "Hà Nội", 2, 1, "Xe du lịch", 1_790_000,
     ["Hà Nội – Tràng An đi thuyền, chùa Bái Đính.",
      "Hang Múa, Tam Cốc – Bích Động, về Hà Nội."]),
    ("QuyNhon_PhuYen_4N3D", "NDSGN-UIH-4N3D", "Quy Nhơn – Phú Yên – Xứ nẫu", "nội địa", "TP. Hồ Chí Minh", 4, 3, "Máy bay khứ hồi", 5_290_000,
     ["Bay TP.HCM – Quy Nhơn, Eo Gió, Kỳ Co.",
      "Ghềnh Ráng Tiên Sa, tháp Đôi.",
      "Phú Yên: Gành Đá Đĩa, Bãi Xép, Mũi Điện.",
      "Tự do mua sắm, bay về TP.HCM."]),
    ("Hue_3N2D", "NDSGN-HUI-3N2D", "Huế – Cố đô trầm mặc", "nội địa", "TP. Hồ Chí Minh", 3, 2, "Máy bay khứ hồi", 4_390_000,
     ["Bay TP.HCM – Huế, Đại Nội, chùa Thiên Mụ.",
      "Lăng Khải Định, lăng Tự Đức, nghe ca Huế trên sông Hương.",
      "Chợ Đông Ba, bay về TP.HCM."]),
    ("TayNguyen_4N3D", "NDSGN-BMV-4N3D", "Buôn Ma Thuột – Tây Nguyên đại ngàn", "nội địa", "TP. Hồ Chí Minh", 4, 3, "Xe du lịch", 3_190_000,
     ["TP.HCM – Buôn Ma Thuột, Bảo tàng Thế giới Cà phê.",
      "Thác Dray Nur, buôn Đôn, cưỡi voi thân thiện (tự túc).",
      "Hồ Lắk, đêm cồng chiêng Tây Nguyên.",
      "Mua sắm cà phê, về TP.HCM."]),
    ("PhanThiet_MuiNe_3N2D", "NDSGN-PTH-3N2D", "Phan Thiết – Mũi Né – Đồi cát bay", "nội địa", "TP. Hồ Chí Minh", 3, 2, "Xe du lịch", 2_490_000,
     ["TP.HCM – Phan Thiết, nhận phòng resort, tắm biển.",
      "Đồi cát bay, Bàu Trắng (xe jeep tự túc), Suối Tiên.",
      "Làng chài Mũi Né, về TP.HCM."]),
    ("LySon_3N2D", "NDSGN-LSN-3N2D", "Đảo Lý Sơn – Vương quốc tỏi", "nội địa", "TP. Hồ Chí Minh", 3, 2, "Máy bay + tàu cao tốc", 4_890_000,
     ["Bay TP.HCM – Chu Lai, tàu cao tốc ra đảo Lý Sơn.",
      "Cổng Tò Vò, chùa Hang, đỉnh Thới Lới, Đảo Bé.",
      "Ruộng tỏi, về đất liền, bay về TP.HCM."]),
    ("CatBa_3N2D", "NDHAN-CBA-3N2D", "Cát Bà – Vịnh Lan Hạ", "nội địa", "Hà Nội", 3, 2, "Xe du lịch + tàu", 2_590_000,
     ["Hà Nội – Cát Bà, bãi tắm Cát Cò.",
      "Vịnh Lan Hạ, chèo kayak, làng chài Cái Bèo.",
      "Pháo đài Thần Công, về Hà Nội."]),
    # ---------------- International ----------------
    ("ThaiLan_5N4D", "QTSGN-BKK-5N4D", "Thái Lan – Bangkok – Pattaya", "quốc tế", "TP. Hồ Chí Minh", 5, 4, "Máy bay khứ hồi", 7_990_000,
     ["Bay TP.HCM – Bangkok, di chuyển Pattaya.",
      "Đảo San Hô Coral, show Alcazar.",
      "Vườn nhiệt đới Nong Nooch, về Bangkok.",
      "Chùa Phật Vàng, du thuyền sông Chao Phraya.",
      "Mua sắm Big C, bay về TP.HCM."]),
    ("Singapore_Malaysia_6N5D", "QTSGN-SIN-6N5D", "Singapore – Malaysia", "quốc tế", "TP. Hồ Chí Minh", 6, 5, "Máy bay khứ hồi", 13_990_000,
     ["Bay TP.HCM – Singapore, Merlion Park, Garden by the Bay.",
      "Đảo Sentosa (vé Universal Studios tự túc).",
      "Sang Malaysia, Malacca – thành phố cổ.",
      "Kuala Lumpur: tháp đôi Petronas, động Batu.",
      "Cao nguyên Genting.",
      "Bay về TP.HCM."]),
    ("HanQuoc_5N4D", "QTSGN-ICN-5N4D", "Hàn Quốc – Seoul – Đảo Nami – Everland", "quốc tế", "TP. Hồ Chí Minh", 5, 4, "Máy bay khứ hồi (bay đêm)", 15_990_000,
     ["Bay đêm TP.HCM – Seoul.",
      "Đảo Nami, trượt tuyết (mùa đông, chi phí thuê đồ tự túc).",
      "Cung điện Gyeongbok, làng Bukchon Hanok.",
      "Công viên Everland, khu mua sắm Myeongdong.",
      "Bay về TP.HCM."]),
    ("NhatBan_6N5D", "QTHAN-NRT-6N5D", "Nhật Bản – Tokyo – Núi Phú Sĩ – Kyoto", "quốc tế", "Hà Nội", 6, 5, "Máy bay khứ hồi", 39_900_000,
     ["Bay đêm Hà Nội – Tokyo.",
      "Chùa Asakusa Kannon, tháp Tokyo Skytree.",
      "Núi Phú Sĩ trạm 5, làng cổ Oshino Hakkai.",
      "Tàu cao tốc Shinkansen đi Kyoto, đền Fushimi Inari.",
      "Osaka: lâu đài Osaka, phố Dotonbori.",
      "Bay về Hà Nội."]),
    ("DaiLoan_5N4D", "QTSGN-TPE-5N4D", "Đài Loan – Đài Bắc – Đài Trung – Cao Hùng", "quốc tế", "TP. Hồ Chí Minh", 5, 4, "Máy bay khứ hồi", 12_490_000,
     ["Bay TP.HCM – Cao Hùng, Hồ Liên Trì.",
      "Đài Trung, Hồ Nhật Nguyệt.",
      "Đài Bắc, tòa tháp Taipei 101.",
      "Thập Phần thả đèn trời, phố cổ Cửu Phần.",
      "Bay về TP.HCM."]),
    ("TrungQuoc_TGG_6N5D", "QTHAN-DYG-6N5D", "Trung Quốc – Trương Gia Giới – Phượng Hoàng Cổ Trấn", "quốc tế", "Hà Nội", 6, 5, "Máy bay khứ hồi", 14_990_000,
     ["Bay Hà Nội – Trương Gia Giới.",
      "Thiên Môn Sơn, cầu kính, cáp treo dài nhất thế giới.",
      "Viên Gia Giới – núi Avatar.",
      "Phượng Hoàng Cổ Trấn.",
      "Đại hiệp cốc, cầu kính Đại Hiệp Cốc.",
      "Bay về Hà Nội."]),
    ("Bali_4N3D", "QTSGN-DPS-4N3D", "Bali – Đảo của các vị thần", "quốc tế", "TP. Hồ Chí Minh", 4, 3, "Máy bay khứ hồi", 11_990_000,
     ["Bay TP.HCM – Bali, đền Uluwatu, múa Kecak.",
      "Ruộng bậc thang Tegallalang, đền Tirta Empul.",
      "Đền Tanah Lot, bãi biển Kuta.",
      "Bay về TP.HCM."]),
    ("Dubai_5N4D", "QTSGN-DXB-5N4D", "Dubai – Abu Dhabi", "quốc tế", "TP. Hồ Chí Minh", 5, 4, "Máy bay khứ hồi", 24_990_000,
     ["Bay đêm TP.HCM – Dubai.",
      "Tháp Burj Khalifa (tầng 124), Dubai Mall, nhạc nước.",
      "Safari sa mạc, BBQ tối.",
      "Abu Dhabi: Thánh đường Sheikh Zayed, Louvre Abu Dhabi.",
      "Bay về TP.HCM."]),
    ("ChauAu_Phap_ThuySi_Y_10N9D", "QTSGN-EUR-10N9D", "Châu Âu – Pháp – Thụy Sĩ – Ý", "quốc tế", "TP. Hồ Chí Minh", 10, 9, "Máy bay khứ hồi", 69_900_000,
     ["Bay đêm TP.HCM – Paris.",
      "Paris: tháp Eiffel, khải hoàn môn, du thuyền sông Seine.",
      "Bảo tàng Louvre (bên ngoài), đại lộ Champs-Élysées.",
      "Tàu cao tốc TGV sang Thụy Sĩ – Lucerne, cầu gỗ Chapel.",
      "Đỉnh Titlis (cáp treo đã bao gồm).",
      "Sang Ý: Milan, nhà thờ Duomo.",
      "Venice, quảng trường San Marco, thuyền Gondola (tự túc).",
      "Florence – Pisa, tháp nghiêng.",
      "Rome: đấu trường Colosseum, đài phun nước Trevi, bay về.",
      "Về đến TP.HCM."]),
    ("Uc_7N6D", "QTSGN-SYD-7N6D", "Úc – Sydney – Melbourne", "quốc tế", "TP. Hồ Chí Minh", 7, 6, "Máy bay khứ hồi", 0,
     ["Bay đêm TP.HCM – Sydney.",
      "Nhà hát Opera Sydney, cầu cảng Harbour Bridge.",
      "Blue Mountains, vườn thú Featherdale.",
      "Bay Sydney – Melbourne, Great Ocean Road.",
      "Đảo Phillip xem chim cánh cụt.",
      "Chợ Queen Victoria, tự do mua sắm.",
      "Bay về TP.HCM."]),
    ("MongCo_6N5D", "QTHAN-ULN-6N5D", "Mông Cổ – Thảo nguyên xanh", "quốc tế", "Hà Nội", 6, 5, "Máy bay khứ hồi", 32_900_000,
     ["Bay Hà Nội – Ulaanbaatar.", "Công viên quốc gia Terelj.", "Tượng Thành Cát Tư Hãn.",
      "Ngủ lều Ger.", "Tu viện Gandan.", "Bay về Hà Nội."]),
    ("Campuchia_3N2D", "QTSGN-REP-3N2D", "Campuchia – Siem Reap – Angkor", "quốc tế", "TP. Hồ Chí Minh", 3, 2, "Xe du lịch quốc tế", 4_990_000,
     ["TP.HCM – Siem Reap qua cửa khẩu Mộc Bài.",
      "Quần thể Angkor Wat, Angkor Thom, đền Ta Prohm.",
      "Biển Hồ Tonle Sap, về TP.HCM."]),
]

TET_DATES = {dt.date(2027, 2, 4), dt.date(2027, 2, 6), dt.date(2027, 2, 8)}  # Tết Đinh Mùi: 06/02/2027


def fmt_vnd(v: int) -> str:
    return f"{v:,}".replace(",", ".")


def departure_dates(slug: str) -> list[dt.date]:
    """Upcoming departures Dec 2026 – Mar 2027, every ~2 weeks, plus Tết."""
    start = dt.date(2026, 12, 12) + dt.timedelta(days=rng.randint(0, 6))
    out = [start + dt.timedelta(days=14 * i) for i in range(7)]
    if rng.random() < 0.5:
        out.append(dt.date(2027, 2, 6))
    return sorted(set(out))


def price_for(base: int, d: dt.date) -> int:
    p = base
    if d in TET_DATES or dt.date(2027, 2, 3) <= d <= dt.date(2027, 2, 12):
        p = int(base * 1.35)
    elif d.month == 12 and d.day >= 20:
        p = int(base * 1.15)
    return int(round(p / 10_000) * 10_000)


def child_price(adult: int, international: bool) -> int:
    return int(round(adult * (0.9 if international else 0.75) / 10_000) * 10_000)


INCLUDES_DOM = ["Vận chuyển theo chương trình", "Khách sạn tiêu chuẩn 3–4 sao (2 khách/phòng)",
                "Các bữa ăn theo chương trình", "Vé tham quan các điểm theo chương trình",
                "Hướng dẫn viên suốt tuyến", "Bảo hiểm du lịch mức bồi thường tối đa 100.000.000đ/vụ"]
EXCLUDES_DOM = ["Chi phí cá nhân, giặt ủi, điện thoại", "Phụ thu phòng đơn",
                "Thuế VAT", "Tiền tip hướng dẫn viên và tài xế"]
INCLUDES_INT = ["Vé máy bay khứ hồi (gồm 20kg hành lý ký gửi)", "Khách sạn 4 sao (2 khách/phòng)",
                "Các bữa ăn theo chương trình", "Vé tham quan theo chương trình",
                "Hướng dẫn viên tiếng Việt suốt tuyến", "Bảo hiểm du lịch quốc tế"]
EXCLUDES_INT = ["Hộ chiếu (còn hạn ít nhất 6 tháng)", "Phụ thu phòng đơn", "Tiền tip hướng dẫn viên địa phương",
                "Chi phí cá nhân ngoài chương trình"]


def tour_lines(spec, *, rows=None, updated="20/11/2026", code=None, duration_text=None,
               extra_note=None, promo=None, price_text=None, currency="VND", child_rule=None):
    slug, scode, name, region, frm, days, nights, transport, base, itin = spec
    intl = region == "quốc tế"
    lines: list = []
    lines.append(("h", "CHƯƠNG TRÌNH DU LỊCH"))
    lines.append(("h", name.upper()))
    lines.append(("p", f"Mã tour: {code or scode}"))
    lines.append(("p", f"Loại tour: Tour {region}"))
    lines.append(("p", f"Thời gian: {duration_text or f'{days} ngày {nights} đêm'}"))
    lines.append(("p", f"Khởi hành từ: {frm}"))
    lines.append(("p", f"Phương tiện: {transport}"))
    lines.append(("p", f"Cập nhật: {updated}"))
    if promo:
        lines.append(("p", promo))
    lines.append(("h", "LỊCH TRÌNH"))
    for i, day in enumerate(itin, 1):
        lines.append(("p", f"Ngày {i}: {day}"))
    lines.append(("h", "GIÁ TOUR VÀ NGÀY KHỞI HÀNH"))
    if price_text:
        lines.append(("p", price_text))
    else:
        unit = "USD" if currency == "USD" else "VNĐ"
        header = ["Ngày khởi hành", f"Giá người lớn ({unit})", f"Giá trẻ em 5–11 tuổi ({unit})", "Ghi chú"]
        lines.append(("t", [header] + rows))
    lines.append(("p", child_rule or ("Trẻ em dưới 5 tuổi: 30% giá người lớn (ngủ chung giường với bố mẹ). "
                                      "Trẻ em từ 12 tuổi trở lên: tính như người lớn.")))
    lines.append(("h", "GIÁ TOUR BAO GỒM"))
    for x in (INCLUDES_INT if intl else INCLUDES_DOM):
        lines.append(("p", f"- {x}"))
    lines.append(("h", "GIÁ TOUR KHÔNG BAO GỒM"))
    for x in (EXCLUDES_INT if intl else EXCLUDES_DOM):
        lines.append(("p", f"- {x}"))
    if intl:
        lines.append(("p", "- Phụ thu phòng đơn: theo thông báo tại thời điểm đặt tour"))
    lines.append(("h", "GHI CHÚ"))
    lines.append(("p", "Điều kiện hủy/đổi tour: áp dụng theo Chính sách hủy/đổi tour hiện hành của Công ty."))
    if extra_note:
        lines.append(("p", extra_note))
    return lines


def std_rows(spec, dates=None, *, fmt=fmt_vnd, currency="VND"):
    slug, scode, name, region, frm, days, nights, transport, base, itin = spec
    intl = region == "quốc tế"
    rows = []
    for d in (dates or departure_dates(slug)):
        a = price_for(base, d)
        note = "Tết Nguyên Đán" if d in TET_DATES else ("Cao điểm cuối năm" if d.month == 12 and d.day >= 20 else "")
        rows.append([d.strftime("%d/%m/%Y"), fmt(a), fmt(child_price(a, intl)), note])
    return rows


def write_docx(path: Path, lines) -> None:
    doc = Document()
    for kind, val in lines:
        if kind == "h":
            doc.add_heading(val, level=2)
        elif kind == "p":
            doc.add_paragraph(val)
        elif kind == "t":
            t = doc.add_table(rows=len(val), cols=len(val[0]))
            t.style = "Table Grid"
            for r, row in enumerate(val):
                for c, cell in enumerate(row):
                    t.cell(r, c).text = cell
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)


def docx_to_pdf(docx_path: Path, out_dir: Path) -> Path:
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(out_dir), str(docx_path)],
                   check=True, capture_output=True, timeout=180)
    return out_dir / (docx_path.stem + ".pdf")


def mojibake(s: str) -> str:
    """UTF-8 bytes wrongly decoded as cp1252 – a classic copy/paste defect.

    Bytes undefined in cp1252 (0x81, 0x8D, 0x8F, 0x90, 0x9D) pass through as the
    same code point, like most real tools ("sloppy" cp1252), so it is reversible.
    """
    out = []
    for b in s.encode("utf-8"):
        try:
            out.append(bytes([b]).decode("cp1252"))
        except UnicodeDecodeError:
            out.append(chr(b))
    return "".join(out)


# ---------------------------------------------------------------------------
KEY: list[str] = []


def key(issue_id: str, file: str, text: str) -> None:
    KEY.append(f"| {issue_id} | `{file}` | {text} |")


def build_tours(tmp: Path) -> None:
    specs = {s[0]: s for s in TOUR_SPECS}
    as_pdf = {"DaNang_HoiAn_4N3D", "HaGiang_4N3D", "Hue_3N2D", "ThaiLan_5N4D", "HanQuoc_5N4D",
              "ChauAu_Phap_ThuySi_Y_10N9D", "Dubai_5N4D", "Uc_7N6D"}

    for slug, spec in specs.items():
        fname = f"Tour_{slug}.docx"
        kwargs = {}
        if slug == "DaLat_4N3D":
            past = [dt.date(2026, 11, 7), dt.date(2026, 11, 21)]
            rows = std_rows(spec, past + departure_dates(slug))
            kwargs["rows"] = rows
            key("D4", fname, "Bảng giá còn chứa ngày khởi hành đã qua (07/11/2026, 21/11/2026).")
        elif slug == "PhuQuoc_3N2D":
            dates = departure_dates(slug)
            rows = std_rows(spec, dates)
            write_docx(TOURS / fname, tour_lines(spec, rows=rows, updated="15/11/2026"))
            rows2 = [[r[0], fmt_vnd(int(r[1].replace(".", "")) + 300_000), fmt_vnd(int(r[2].replace(".", "")) + 230_000), r[3]] for r in rows]
            write_docx(TOURS / "Tour_PhuQuoc_3N2D_final_v2.docx", tour_lines(spec, rows=rows2, updated="15/11/2026"))
            key("D1", "Tour_PhuQuoc_3N2D.docx + Tour_PhuQuoc_3N2D_final_v2.docx",
                "Hai phiên bản cùng mã tour, CÙNG ngày cập nhật 15/11/2026 nhưng giá lệch 300.000đ/người lớn → mâu thuẫn không tự giải quyết được.")
            continue
        elif slug == "NhaTrang_4N3D":
            dates = departure_dates(slug)
            old = std_rows(spec, dates)
            write_docx(TOURS / "Tour_NhaTrang_4N3D_cu.docx", tour_lines(spec, rows=old, updated="02/09/2026"))
            spec2 = spec[:8] + (spec[8] + 200_000,) + spec[9:]
            kwargs["rows"] = std_rows(spec2, dates)
            kwargs["updated"] = "25/11/2026"
            fname = "Tour_NhaTrang_4N3D_capnhat_T11.docx"
            key("D1b", "Tour_NhaTrang_4N3D_cu.docx + Tour_NhaTrang_4N3D_capnhat_T11.docx",
                "Hai phiên bản, bản cập nhật 25/11/2026 tăng giá 200.000đ → lấy bản mới, đánh dấu bản cũ là superseded.")
        elif slug == "DaNang_HoiAn_4N3D":
            kwargs["rows"] = std_rows(spec)
            kwargs["promo"] = "🔥 KHUYẾN MÃI: Giá trọn gói chỉ từ 5.490.000đ/khách!"
            key("D2", "Tour_DaNang_HoiAn_4N3D.pdf", "Câu quảng cáo 'chỉ từ 5.490.000đ' thấp hơn giá thấp nhất trong bảng giá (5.990.000đ).")
        elif slug == "Sapa_3N2D":
            kwargs["rows"] = std_rows(spec)
            key("D7", fname, "Tên file 3N2D, mã tour trong nội dung NDHAN-SPA-4N3D, mục 'Thời gian' ghi 4 ngày 3 đêm nhưng lịch trình chỉ có 3 ngày.")
        elif slug == "QuangBinh_3N2D":
            rows = std_rows(spec)
            rows.insert(4, ["31/02/2027", fmt_vnd(4_190_000), fmt_vnd(3_140_000), ""])
            kwargs["rows"] = rows
            key("D3", fname, "Ngày khởi hành không tồn tại 31/02/2027.")
        elif slug == "ConDao_2N1D":
            kwargs["price_text"] = ("Giá tour: Liên hệ. Lịch khởi hành hằng tuần vào thứ Bảy, "
                                    "giá thay đổi theo giá vé máy bay tại thời điểm đặt.")
            key("D6", fname, "Không có giá (ghi 'Liên hệ'), không có ngày khởi hành cụ thể.")
        elif slug == "PhanThiet_MuiNe_3N2D":
            def fmt_tr(v: int) -> str:
                return f"{v / 1_000_000:.2f}".replace(".", ",") + " triệu"
            kwargs["rows"] = std_rows(spec, fmt=fmt_tr)
            key("D5", fname, "Giá ghi dạng 'x,xx triệu' thay vì số đầy đủ.")
        elif slug == "NhatBan_6N5D":
            def fmt_vnd_plain(v: int) -> str:
                return f"{v} VND"
            kwargs["rows"] = std_rows(spec, fmt=fmt_vnd_plain)
            key("D5", fname, "Giá ghi dạng số liền không phân cách '39900000 VND'.")
        elif slug == "Uc_7N6D":
            dates = departure_dates(slug)
            rows = []
            for d in dates:
                a = 2_390 if d.month != 2 else 2_690
                rows.append([d.strftime("%d/%m/%Y"), f"USD {a:,}", f"USD {int(a * 0.9):,}", ""])
            kwargs["rows"] = rows
            kwargs["currency"] = "USD"
            key("D5", "Tour_Uc_7N6D.pdf", "Giá niêm yết bằng USD (không có tỷ giá trong dữ liệu).")
        elif slug == "CanTho_MienTay_3N2D":
            kwargs["rows"] = std_rows(spec)
            kwargs["child_rule"] = "Trẻ em dưới 5 tuổi: miễn phí (ngủ chung giường với bố mẹ). Trẻ em từ 12 tuổi trở lên: tính như người lớn."
        elif slug == "Campuchia_3N2D":
            dates = departure_dates(slug) + [dt.date(2027, 2, 6)]
            kwargs["rows"] = std_rows(spec, sorted(set(dates)))
        else:
            kwargs["rows"] = std_rows(spec)

        lines = tour_lines(spec, **kwargs)
        if slug == "MocChau_2N1D":
            lines = [(k, mojibake(v) if isinstance(v, str) else [[mojibake(c) for c in r] for r in v]) for k, v in lines]
            key("D9", fname, "Toàn bộ văn bản bị lỗi mã hóa (UTF-8 đọc nhầm thành cp1252, dạng 'Ä‘á»“i chÃ¨').")

        if slug == "MongCo_6N5D":
            w = PdfWriter()
            w.add_blank_page(width=595, height=842)
            w.add_blank_page(width=595, height=842)
            with open(TOURS / "Tour_MongCo_6N5D_scan.pdf", "wb") as f:
                w.write(f)
            key("D8", "Tour_MongCo_6N5D_scan.pdf", "PDF dạng ảnh scan, không có lớp text → không trích xuất được nội dung.")
            continue

        if slug in as_pdf:
            d = tmp / fname
            write_docx(d, lines)
            pdf = docx_to_pdf(d, TOURS)
            pdf.rename(TOURS / f"Tour_{slug}.pdf")
        else:
            write_docx(TOURS / fname, lines)

        if slug == "CatBa_3N2D":
            shutil.copy(TOURS / fname, TOURS / "Copy of Tour_CatBa_3N2D.docx")
            key("D12", "Copy of Tour_CatBa_3N2D.docx", "Bản sao y hệt (trùng nội dung byte-by-byte).")

    write_docx(TOURS / "Tour_moi_DRAFT.docx", [("h", "CHƯƠNG TRÌNH DU LỊCH"), ("h", "TOUR MỚI – ĐANG SOẠN"),
                                                ("p", "Nội dung đang cập nhật...")])
    key("D11", "Tour_moi_DRAFT.docx", "File nháp gần như rỗng, không có mã tour/giá/lịch trình.")


# ---------------------------------------------------------------------------
FAQ = [
    ("h", "CÂU HỎI THƯỜNG GẶP – CHÍNH SÁCH HỦY/ĐỔI TOUR"),
    ("p", "Số hiệu: CS-01/2025. Ngày hiệu lực: 01/01/2025."),
    ("h", "Mục 1. Đặt cọc và thanh toán"),
    ("p", "Mục 1.1. Khách hàng đặt cọc 50% giá tour khi đăng ký đối với tour nội địa và 30% đối với tour quốc tế. "
          "Số tiền còn lại thanh toán chậm nhất 7 ngày (nội địa) hoặc 15 ngày (quốc tế) trước ngày khởi hành."),
    ("h", "Mục 2. Phí hủy tour"),
    ("p", "Mục 2.1. Phí hủy được tính trên tổng giá tour, căn cứ theo số ngày trước ngày khởi hành (không tính thứ Bảy, Chủ nhật và ngày lễ)."),
    ("p", "Mục 2.2. Tour nội địa: Hủy trước 15 ngày trở lên: phí 10% giá tour. Hủy từ 8 đến 14 ngày: phí 30%. "
          "Hủy từ 4 đến 7 ngày: phí 50%. Hủy từ 1 đến 3 ngày: phí 80%. Hủy trong ngày khởi hành hoặc không đến: phí 100%."),
    ("p", "Mục 2.3. Tour quốc tế: Hủy trước 30 ngày trở lên: phí 20% giá tour. Hủy từ 15 đến 29 ngày: phí 50%. "
          "Hủy từ 7 đến 14 ngày: phí 75%. Hủy dưới 7 ngày hoặc không đến: phí 100%. "
          "Trường hợp visa đã được nộp, phí visa không được hoàn lại."),
    ("p", "Mục 2.4. Tour khởi hành dịp Lễ, Tết: Sau khi đặt cọc, nếu hủy tour khách chịu phí tối thiểu bằng số tiền đã đặt cọc, "
          "và không thấp hơn mức phí tại Mục 2.2, 2.3."),
    ("h", "Mục 3. Đổi tour"),
    ("p", "Mục 3.1. Đổi ngày khởi hành: miễn phí 01 lần nếu thông báo trước 15 ngày (tour nội địa) hoặc trước 30 ngày (tour quốc tế). "
          "Sau thời hạn trên, việc đổi ngày được xem như hủy tour và áp dụng phí hủy tại Mục 2."),
    ("p", "Mục 3.2. Đổi tên khách: tour nội địa miễn phí nếu báo trước ít nhất 3 ngày. "
          "Tour quốc tế: phí 500.000đ/khách cộng chi phí đổi tên vé máy bay theo quy định hãng (nếu hãng cho phép)."),
    ("p", "Mục 3.3. Đổi sang tour khác: được chuyển toàn bộ tiền đã thanh toán sang tour mới nếu thông báo trước 15 ngày; chênh lệch giá (nếu có) khách hàng thanh toán thêm."),
    ("h", "Mục 4. Hoàn tiền"),
    ("p", "Mục 4.1. Tiền hoàn (sau khi trừ phí hủy) được chuyển khoản trong vòng 7 ngày làm việc kể từ ngày công ty nhận văn bản hủy tour."),
    ("h", "Mục 5. Trường hợp bất khả kháng"),
    ("p", "Mục 5.1. Trường hợp tour bị hủy do thiên tai, dịch bệnh, chiến tranh hoặc quyết định của cơ quan nhà nước, "
          "công ty hoàn lại toàn bộ chi phí chưa phát sinh sau khi trừ các khoản đã thanh toán cho nhà cung cấp không hoàn lại."),
    ("p", "Mục 5.2. Trường hợp công ty hủy tour do không đủ số khách tối thiểu (10 khách), công ty thông báo trước 7 ngày và hoàn 100% tiền tour, "
          "hoặc khách hàng được chuyển sang ngày khởi hành khác."),
]

AMEND_01 = [
    ("h", "VĂN BẢN SỬA ĐỔI SỐ 01/2025"),
    ("p", "V/v: Sửa đổi một số điều của Chính sách hủy/đổi tour CS-01/2025"),
    ("p", "Ngày ban hành: 15/06/2025. Ngày hiệu lực: 01/07/2025."),
    ("p", "Điều 1. Sửa đổi Mục 2.2 như sau: Tour nội địa hủy từ 8 đến 14 ngày trước ngày khởi hành: phí 25% giá tour (thay cho 30%). "
          "Các khoảng thời gian khác của Mục 2.2 giữ nguyên."),
    ("p", "Điều 2. Sửa đổi Mục 4.1 như sau: Tiền hoàn được chuyển khoản trong vòng 10 ngày làm việc kể từ ngày công ty nhận văn bản hủy tour."),
    ("p", "Điều 3. Văn bản này có hiệu lực kể từ ngày 01/07/2025. Các nội dung khác của CS-01/2025 giữ nguyên hiệu lực."),
]

AMEND_02 = [
    ("h", "VĂN BẢN SỬA ĐỔI SỐ 02/2025"),
    ("p", "V/v: Sửa đổi Chính sách hủy/đổi tour quốc tế và tour Tết"),
    ("p", "Ngày ban hành: 01/11/2025. Ngày hiệu lực: 15/11/2025."),
    ("p", "Điều 1. Sửa đổi Mục 2.3 như sau: Tour quốc tế hủy trước 30 ngày trở lên: phí 15% giá tour (thay cho 20%). "
          "Các khoảng thời gian khác giữ nguyên."),
    ("p", "Điều 2. Sửa đổi Mục 2.4 như sau: Tour khởi hành trong giai đoạn Tết Nguyên Đán (từ 7 ngày trước đến 7 ngày sau mùng 1 Tết): "
          "hủy từ 30 ngày trở lên: phí 50% giá tour; hủy dưới 30 ngày: phí 100% giá tour."),
    ("p", "Điều 3. Sửa đổi Mục 4.1 như sau: Tiền hoàn được chuyển khoản trong vòng 15 ngày làm việc kể từ ngày công ty nhận văn bản hủy tour."),
]

AMEND_03_DRAFT = [
    ("h", "DỰ THẢO – VĂN BẢN SỬA ĐỔI SỐ 03/2026"),
    ("p", "V/v: Miễn phí hủy tour nội địa"),
    ("p", "Trạng thái: DỰ THẢO – chưa ban hành. Ngày hiệu lực: (chưa xác định)."),
    ("p", "Điều 1. Sửa đổi Mục 2.2: Tour nội địa hủy trước 15 ngày trở lên: miễn phí hủy (0%)."),
]


def build_policy(tmp: Path) -> None:
    write_docx(POLICY / "FAQ_ChinhSach_HuyDoi_Tour.docx", FAQ)
    d = tmp / "SuaDoi_01-2025.docx"
    write_docx(d, AMEND_01)
    docx_to_pdf(d, POLICY)
    write_docx(POLICY / "SuaDoi_02-2025_tour_quoc_te_va_Tet.docx", AMEND_02)
    write_docx(POLICY / "DuThao_SuaDoi_03-2026.docx", AMEND_03_DRAFT)
    key("P1", "SuaDoi_01-2025.pdf", "Sửa Mục 2.2 (8–14 ngày: 30%→25%) và Mục 4.1 (hoàn tiền 7→10 ngày làm việc).")
    key("P2", "SuaDoi_02-2025_tour_quoc_te_va_Tet.docx",
        "Sửa Mục 2.3 (≥30 ngày: 20%→15%), Mục 2.4 (Tết), và Mục 4.1 lần nữa (10→15 ngày) → phải lấy văn bản có hiệu lực muộn nhất.")
    key("P3", "DuThao_SuaDoi_03-2026.docx", "DỰ THẢO chưa ban hành, không có ngày hiệu lực → không được áp dụng (bẫy: 'hủy trước 15 ngày miễn phí').")
    key("P4", "Tour_CanTho_MienTay_3N2D.docx", "Chính sách trẻ em dưới 5 tuổi 'miễn phí' khác các tour khác (30%) → quy định riêng của tour, không phải mâu thuẫn.")


def main() -> None:
    if RAW.exists():
        shutil.rmtree(RAW)
    tmp = ROOT / "data" / "_tmp_docx"
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        build_tours(tmp)
        build_policy(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    keyfile = ROOT / "data" / "SAMPLE_DATA_KEY.md"
    keyfile.write_text(
        "# Đáp án lỗi dữ liệu đã cài vào bộ dữ liệu MẪU (synthetic)\n\n"
        "File này chỉ để kiểm tra bộ phát hiện lỗi; pipeline KHÔNG đọc file này.\n\n"
        "| ID | File | Lỗi |\n|---|---|---|\n" + "\n".join(KEY) + "\n", encoding="utf-8")
    n = sum(1 for _ in RAW.rglob("*") if _.is_file())
    print(f"Wrote {n} files under {RAW.relative_to(ROOT)} and {keyfile.relative_to(ROOT)}")


if __name__ == "__main__":
    sys.exit(main())
