"""Extract a structured tour record from the plain text of one tour document.

The heuristics target the layout seen in the provided documents (header fields
"Mã tour:", "Thời gian:", sections "LỊCH TRÌNH", "GIÁ TOUR ...", a price table
with one departure date per row). A document that does not fit gets issues
attached instead of silently producing wrong facts.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import asdict, dataclass, field

from .textnorm import fold, parse_dates, parse_money

FIELD_KEYS = {
    "ma tour": "code",
    "loai tour": "region_raw",
    "thoi gian": "duration_raw",
    "khoi hanh tu": "depart_from",
    "phuong tien": "transport",
    "cap nhat": "updated_raw",
    "ngay cap nhat": "updated_raw",
}

SECTION_HEADS = [  # longest first
    ("gia tour khong bao gom", "excludes"),
    ("gia tour bao gom", "includes"),
    ("gia tour va ngay khoi hanh", "prices"),
    ("bang gia", "prices"),
    ("lich khoi hanh", "prices"),
    ("gia tour", "prices"),
    ("lich trinh", "itinerary"),
    ("ghi chu", "notes"),
    ("dieu kien", "notes"),
]


@dataclass
class PriceRow:
    date: str | None        # ISO date, None if the written date does not exist
    date_raw: str
    adult: float | None
    child: float | None
    currency: str
    note: str = ""


@dataclass
class Tour:
    code: str
    name: str
    region: str                       # "domestic" | "international" | "unknown"
    duration_days: int | None
    duration_nights: int | None
    depart_from: str
    transport: str
    updated: str | None               # ISO
    itinerary: list[str]
    prices: list[PriceRow]
    price_status: str                 # "table" | "contact" | "missing"
    child_policy: str
    includes: list[str]
    excludes: list[str]
    notes: list[str]
    headline_prices: list[float]
    source: str
    issues: list[str] = field(default_factory=list)
    duration_sources: dict = field(default_factory=dict)  # filled when sources disagree
    price_formats: list[str] = field(default_factory=list)  # non-standard raw formats seen
    price_notes: list[str] = field(default_factory=list)    # free text in the price section

    def to_dict(self):
        return asdict(self)


def _duration(s: str) -> tuple[int | None, int | None]:
    f = fold(s)
    m = re.search(r"(\d+)\s*ngay\s*(\d+)\s*dem", f) or re.search(r"(\d+)\s*n\s*(\d+)\s*d\b", f)
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def _section_of(line: str) -> str | None:
    # Headings are written in capitals ("GIÁ TOUR BAO GỒM") or end with ':'.
    # This keeps a table header cell like "Ghi chú" (own line in PDFs) from
    # being mistaken for a section heading.
    if not (line.isupper() or line.rstrip().endswith(":")):
        return None
    clean = fold(line).strip(" :.-|")
    for head, sec in SECTION_HEADS:
        if clean == head or (clean.startswith(head) and len(clean) <= len(head) + 25 and ":" not in clean):
            return sec
    return None


def unwrap(lines: list[str]) -> list[str]:
    """Re-join lines that a PDF wrapped mid-sentence (next line starts lower-case)."""
    out: list[str] = []
    for l in lines:
        if out and l[:1].islower() and not out[-1].endswith((".", ":", "!", "?")):
            out[-1] = out[-1].rstrip() + " " + l
        else:
            out.append(l)
    return out


def parse_tour(text: str, source: str) -> Tour:
    lines = unwrap([l.strip() for l in text.split("\n") if l.strip()])
    fields: dict[str, str] = {}
    sections: dict[str, list[str]] = {"head": []}
    cur = "head"
    for line in lines:
        sec = _section_of(line)
        if sec:
            cur = sec
            sections.setdefault(cur, [])
            continue
        m = re.match(r"^([^:]{2,25}):\s*(.+)$", line)
        if cur == "head" and m and fold(m.group(1)) in FIELD_KEYS:
            fields[FIELD_KEYS[fold(m.group(1))]] = m.group(2).strip()
            continue
        sections.setdefault(cur, []).append(line)

    issues: list[str] = []
    head = sections.get("head", [])
    name = ""
    for l in head:
        if "chuong trinh du lich" in fold(l):
            continue
        name = l.title() if l.isupper() else l
        break

    code = fields.get("code", "").strip()
    region_raw = fold(fields.get("region_raw", ""))
    if "quoc te" in region_raw or code.upper().startswith("QT"):
        region = "international"
    elif "noi dia" in region_raw or code.upper().startswith("ND"):
        region = "domestic"
    else:
        region = "unknown"

    # ---- itinerary (join wrapped lines onto their "Ngày N" line)
    itinerary: list[str] = []
    for l in sections.get("itinerary", []):
        if re.match(r"^ng[aà]y\s*\d+", fold(l)):
            itinerary.append(l)
        elif itinerary:
            itinerary[-1] += " " + l

    # ---- prices: scan tokens; each valid/invalid date starts a row
    price_lines = sections.get("prices", [])
    rows: list[PriceRow] = []
    child_policy = []
    contact = False
    fmts: set[str] = set()
    notes_free: list[str] = []
    for l in price_lines:
        fl = fold(l)
        if "lien he" in fl:
            contact = True
        dates = parse_dates(l)
        if not dates:
            if "tre em" in fl and not parse_money(l) and "gia tre em" not in fl:
                child_policy.append(l)
            elif "|" not in l and len(l) > 25 and not re.search(
                    r"ngay khoi hanh|gia nguoi lon|gia tre em|\((vnd|usd)\)|ghi chu", fl):
                notes_free.append(l)
            continue
        dh = dates[0]
        rest = l[dh.end:]
        money = parse_money(rest)
        note = rest[money[-1].end:] if money else rest
        note = note.strip(" |")
        for mo in money:
            if re.search(r"tri[eệ]u|\btr\b", mo.raw) or re.fullmatch(r"\d{6,}\s*\D*", mo.raw):
                fmts.add(mo.raw)
        rows.append(PriceRow(
            date=dh.date.isoformat() if dh.date else None,
            date_raw=dh.raw,
            adult=money[0].value if money else None,
            child=money[1].value if len(money) > 1 else None,
            currency=money[0].currency if money else "VND",
            note=note,
        ))
    if contact and not rows:
        price_status = "contact"
    elif rows:
        price_status = "table"
    else:
        price_status = "missing"

    # ---- prices written outside the table ("chỉ từ 5.490.000đ")
    headline = [m.value for l in head for m in parse_money(l)]

    def bullets(sec):
        return [l.lstrip("-•* ").strip() for l in sections.get(sec, [])]

    d_days, d_nights = _duration(fields.get("duration_raw", ""))
    tour = Tour(
        code=code, name=name or source, region=region,
        duration_days=d_days, duration_nights=d_nights,
        depart_from=fields.get("depart_from", ""), transport=fields.get("transport", ""),
        updated=None, itinerary=itinerary, prices=rows, price_status=price_status,
        child_policy=" ".join(child_policy), includes=bullets("includes"), excludes=bullets("excludes"),
        notes=bullets("notes"), headline_prices=headline, source=source, issues=issues,
        price_formats=sorted(fmts)[:3], price_notes=notes_free,
    )
    up = parse_dates(fields.get("updated_raw", ""))
    if up and up[0].date:
        tour.updated = up[0].date.isoformat()
    return tour


def check_tour(t: Tour, filename: str, as_of: dt.date) -> None:
    """Attach data-quality issues to a parsed tour (mutates t.issues)."""
    iss = t.issues
    if not t.code:
        iss.append("Thiếu mã tour.")
    if not t.itinerary:
        iss.append("Không tìm thấy lịch trình.")
    # duration consistency: declared vs itinerary vs code vs filename
    cands = {}
    if t.duration_days:
        cands["mục Thời gian"] = t.duration_days
    if t.itinerary:
        cands["số ngày trong lịch trình"] = len(t.itinerary)
    mc = re.search(r"(\d+)N(\d+)[DĐ]", t.code.upper())
    if mc:
        cands["mã tour"] = int(mc.group(1))
    mf = re.search(r"(\d+)N(\d+)D", filename.upper())
    if mf:
        cands["tên file"] = int(mf.group(1))
    if len(set(cands.values())) > 1:
        iss.append("Số ngày không thống nhất: " + ", ".join(f"{k}={v}" for k, v in cands.items()) + ".")
        t.duration_sources = cands
    # price table
    if t.price_status == "contact":
        iss.append("Không có giá cụ thể (ghi 'Liên hệ').")
    elif t.price_status == "missing":
        iss.append("Không tìm thấy bảng giá.")
    for r in t.prices:
        if r.date is None:
            iss.append(f"Ngày khởi hành không tồn tại: {r.date_raw} – đã loại khỏi lịch khởi hành.")
        elif dt.date.fromisoformat(r.date) < as_of:
            iss.append(f"Ngày khởi hành đã qua: {r.date_raw} – không đưa vào lịch sắp tới.")
        if r.adult is None:
            iss.append(f"Dòng giá {r.date_raw} thiếu giá người lớn.")
    if t.price_formats:
        iss.append("Giá ghi theo định dạng không chuẩn (vd: " + ", ".join(t.price_formats) + ") – đã chuẩn hóa về số đồng.")
    curr = {r.currency for r in t.prices}
    if "USD" in curr:
        iss.append("Giá niêm yết bằng USD – dữ liệu không có tỷ giá, trợ lý giữ nguyên USD.")
    if len(curr) > 1:
        iss.append("Bảng giá trộn nhiều loại tiền tệ.")
    valid = [r.adult for r in t.prices if r.adult and r.date]
    if t.headline_prices and valid and min(t.headline_prices) < min(valid):
        iss.append(
            f"Giá quảng cáo ({int(min(t.headline_prices)):,}) thấp hơn giá thấp nhất trong bảng giá ({int(min(valid)):,})"
            " – trợ lý chỉ dùng giá trong bảng theo ngày.".replace(",", "."))
