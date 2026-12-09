"""Vietnamese text normalisation, money/date parsing and mojibake repair."""
from __future__ import annotations

import datetime as dt
import re
import unicodedata
from dataclasses import dataclass

# ---------------------------------------------------------------- folding


def fold(s: str) -> str:
    """Lower-case and strip Vietnamese diacritics ('Đà Lạt' -> 'da lat')."""
    s = unicodedata.normalize("NFD", s.replace("Đ", "D").replace("đ", "d"))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.lower().replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", s).strip()


def tokens(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", fold(s))


def tokens_with_bigrams(s: str) -> list[str]:
    t = tokens(s)
    return t + [f"{a}_{b}" for a, b in zip(t, t[1:])]


# ---------------------------------------------------------------- mojibake

_MOJIBAKE = re.compile(r"(Ã.|á»|áº|Ä‘|Ä\x90|Æ°|Æ¡|â€)")


def mojibake_score(s: str) -> int:
    return len(_MOJIBAKE.findall(s))


def _sloppy_cp1252_bytes(s: str) -> bytes | None:
    out = bytearray()
    for ch in s:
        try:
            out += ch.encode("cp1252")
        except UnicodeEncodeError:
            if ord(ch) < 256:
                out.append(ord(ch))
            else:
                return None
    return bytes(out)


def repair_mojibake(s: str) -> tuple[str, bool]:
    """Undo 'UTF-8 read as cp1252'. Returns (text, repaired?). Line by line so a
    partly-damaged document is fixed where possible and left alone elsewhere."""
    if mojibake_score(s) < 3:
        return s, False
    fixed_any = False
    out = []
    for line in s.split("\n"):
        if mojibake_score(line) == 0:
            out.append(line)
            continue
        b = _sloppy_cp1252_bytes(line)
        try:
            cand = b.decode("utf-8") if b is not None else None
        except UnicodeDecodeError:
            cand = None
        if cand is not None and mojibake_score(cand) < mojibake_score(line):
            out.append(cand)
            fixed_any = True
        else:
            out.append(line)
    return "\n".join(out), fixed_any


# ---------------------------------------------------------------- money


@dataclass
class Money:
    value: float
    currency: str  # "VND" | "USD"
    start: int
    end: int
    raw: str


_MONEY_RE = re.compile(
    r"(?P<usd1>(?:USD|US\$|\$)\s?(?P<u1>\d{1,3}(?:[.,]\d{3})+|\d+))"
    r"|(?P<usd2>(?P<u2>\d{1,3}(?:[.,]\d{3})+|\d+)\s?(?:USD|đô))"
    r"|(?P<tr>(?P<t>\d+(?:[.,]\d{1,3})?)\s*(?:triệu|trieu|tr)\b)"
    r"|(?P<grp>\d{1,3}(?:[.,]\d{3}){1,3})(?![\d/])\s*(?:đ|₫|vnđ|vnd|đồng|dong)?"
    r"|(?P<plain>\b\d{5,10}\b)\s*(?:đ|₫|vnđ|vnd|đồng|dong)?",
    re.IGNORECASE,
)


def _int_grouped(s: str) -> int:
    return int(re.sub(r"[.,]", "", s))


def parse_money(text: str, *, min_vnd: int = 10_000) -> list[Money]:
    out: list[Money] = []
    for m in _MONEY_RE.finditer(text):
        raw = m.group(0).strip()
        if m.group("usd1") or m.group("usd2"):
            v = _int_grouped(m.group("u1") or m.group("u2"))
            out.append(Money(v, "USD", m.start(), m.end(), raw))
        elif m.group("tr"):
            v = float(m.group("t").replace(",", "."))
            out.append(Money(int(round(v * 1_000_000)), "VND", m.start(), m.end(), raw))
        else:
            v = _int_grouped(m.group("grp") or m.group("plain"))
            if v >= min_vnd:
                out.append(Money(v, "VND", m.start(), m.end(), raw))
    return out


def fmt_money(value: float, currency: str) -> str:
    if currency == "USD":
        return f"{int(value):,} USD"
    return f"{int(value):,}".replace(",", ".") + "đ"


# ---------------------------------------------------------------- dates

_DATE_RE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b")
_DATE_NOYEAR_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})\b(?![/-]\d)")
_DATE_WORDS_RE = re.compile(r"ngay (\d{1,2}) thang (\d{1,2})(?: nam (\d{4}))?")


@dataclass
class DateHit:
    date: dt.date | None  # None when the date does not exist (e.g. 31/02)
    raw: str
    start: int
    end: int


def parse_dates(text: str) -> list[DateHit]:
    out = []
    for m in _DATE_RE.finditer(text):
        d, mo, y = map(int, m.groups())
        try:
            out.append(DateHit(dt.date(y, mo, d), m.group(0), m.start(), m.end()))
        except ValueError:
            out.append(DateHit(None, m.group(0), m.start(), m.end()))
    return out


def parse_question_dates(q: str, as_of: dt.date) -> list[DateHit]:
    """Dates in a customer question; year-less dates resolve to the next occurrence."""
    hits = parse_dates(q)
    taken = [(h.start, h.end) for h in hits]

    def resolve(d: int, mo: int, y: int | None, raw: str, s: int, e: int):
        if any(a <= s < b for a, b in taken):
            return
        if y is None:
            y = as_of.year
            try:
                if dt.date(y, mo, d) < as_of:
                    y += 1
            except ValueError:
                pass
        try:
            hits.append(DateHit(dt.date(y, mo, d), raw, s, e))
        except ValueError:
            hits.append(DateHit(None, raw, s, e))

    for m in _DATE_NOYEAR_RE.finditer(q):
        resolve(int(m.group(1)), int(m.group(2)), None, m.group(0), m.start(), m.end())
    fq = fold(q)
    for m in _DATE_WORDS_RE.finditer(fq):
        resolve(int(m.group(1)), int(m.group(2)), int(m.group(3)) if m.group(3) else None, m.group(0), -1, -1)
    return hits


def fmt_date(d: dt.date) -> str:
    return d.strftime("%d/%m/%Y")


# Lunar New Year (mùng 1 Tết) – assumption: a fixed table, not computed.
TET_DAY1 = {2025: dt.date(2025, 1, 29), 2026: dt.date(2026, 2, 17), 2027: dt.date(2027, 2, 6), 2028: dt.date(2028, 1, 26)}


def is_tet_window(d: dt.date, days: int = 7) -> bool:
    for t in (TET_DAY1.get(d.year), TET_DAY1.get(d.year + 1)):
        if t and abs((d - t).days) <= days:
            return True
    return False


# ---------------------------------------------------------------- numbers for grounding

_NUM_RE = re.compile(r"\d+(?:[.,]\d+)*")


def numbers_in(text: str) -> set[str]:
    """Normalised numeric tokens ('5.990.000' -> '5990000', '25%' -> '25')."""
    out = set()
    for m in _NUM_RE.finditer(text):
        n = re.sub(r"[.,](?=\d{3}\b)", "", m.group(0))
        n = n.replace(",", ".")
        out.add(n.lstrip("0") or "0")
    return out
