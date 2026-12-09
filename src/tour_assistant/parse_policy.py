"""Parse the cancellation/change policy FAQ and its amendments, then build the
policy *as in force on a given date*.

Precedence rules (assumptions, see report):
  1. A document marked DỰ THẢO / "chưa ban hành" or without an effective date is
     never applied (it is reported as a data issue).
  2. An amendment applies only from its effective date (<= as_of).
  3. Several amendments to the same clause: the latest effective date wins.
  4. An amendment that says the other brackets "giữ nguyên" replaces only the
     brackets it names; otherwise it replaces the whole clause.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import asdict, dataclass, field

from .textnorm import fold, parse_dates


@dataclass
class FeeRule:
    lo: int            # days before departure, inclusive
    hi: int | None     # inclusive, None = no upper bound
    pct: int
    source: str        # "CS-01/2025 Mục 2.2" / "Sửa đổi 01/2025 Điều 1"


@dataclass
class PolicyDoc:
    path: str
    doc_id: str
    kind: str                  # "base" | "amendment"
    status: str                # "in_force" | "draft" | "not_yet_effective" | "no_effective_date"
    effective: str | None
    title: str
    clauses: dict[str, str]    # base: "2.2" -> text ; amendment: "Điều 1" -> text
    targets: dict[str, str]    # amendment: "Điều 1" -> "2.2"
    section_titles: dict[str, str] = field(default_factory=dict)


@dataclass
class ClauseView:
    clause: str
    title: str
    base_text: str
    base_doc: str
    amendments: list[dict]          # in force, oldest -> newest: {doc, effective, article, text, partial}
    rules: list[FeeRule]            # merged fee brackets (if the clause has any)
    scope: str                      # domestic / international / tet / general

    def current_summary(self) -> str:
        if not self.amendments:
            return self.base_text
        last = self.amendments[-1]
        s = f"{last['text']} (theo {last['doc']}, hiệu lực {last['effective_vn']})"
        if last["partial"]:
            s += f". Nội dung gốc còn hiệu lực: {self.base_text}"
        return s


_PCT = r":\s*(?:phi\s*)?(?:mien phi huy\s*\()?(\d+)\s*%"
_RULE_PATTERNS = [
    (re.compile(r"huy (?:truoc|tu) (\d+) ngay tro len[^:;.]*" + _PCT), lambda g: (int(g[0]), None, int(g[1]))),
    (re.compile(r"huy tu (\d+) den (\d+) ngay[^:;.]*" + _PCT), lambda g: (int(g[0]), int(g[1]), int(g[2]))),
    (re.compile(r"huy duoi (\d+) ngay[^:;.]*" + _PCT), lambda g: (0, int(g[0]) - 1, int(g[1]))),
    (re.compile(r"huy trong ngay khoi hanh[^:;.]*" + _PCT), lambda g: (0, 0, int(g[0]))),
]


def parse_rules(text: str, source: str) -> list[FeeRule]:
    f = fold(text)
    out = []
    for rx, conv in _RULE_PATTERNS:
        for m in rx.finditer(f):
            lo, hi, pct = conv(m.groups())
            out.append(FeeRule(lo, hi, pct, source))
    return out


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def parse_policy(text: str, path: str, as_of: dt.date) -> PolicyDoc | None:
    flat = _flat(text)
    f = fold(flat)
    if not re.search(r"muc \d+\.\d+|dieu \d+", f):
        return None
    is_amend = "sua doi" in f[:200]
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    title = lines[0] if lines else path

    m = re.search(r"so hieu:\s*([a-z0-9\-/]+)", f) or re.search(r"(?:sua doi|so)\s+so\s+(\d+/\d{4})", f)
    doc_id = m.group(1).upper() if m else path
    if is_amend:
        doc_id = "Văn bản sửa đổi số " + doc_id
    eff = None
    me = re.search(r"ngay hieu luc:\s*(\d{1,2}/\d{1,2}/\d{4})", f)
    if me:
        d = parse_dates(me.group(1))
        eff = d[0].date if d and d[0].date else None

    if "du thao" in f or "chua ban hanh" in f:
        status = "draft"
    elif eff is None:
        status = "no_effective_date"
    elif eff > as_of:
        status = "not_yet_effective"
    else:
        status = "in_force"

    clauses, targets, titles = {}, {}, {}
    if is_amend:
        for part in re.split(r"(?=Điều \d+\.)", flat):
            ma = re.match(r"Điều (\d+)\.\s*(.*)", part)
            if not ma:
                continue
            art = f"Điều {ma.group(1)}"
            clauses[art] = ma.group(2).strip()
            mt = re.search(r"Sửa đổi Mục (\d+\.\d+)", part)
            if mt:
                targets[art] = mt.group(1)
    else:
        for mt in re.finditer(r"Mục (\d+)\. ([^.]+?)(?= Mục \d)", flat):
            titles[mt.group(1)] = mt.group(2).strip()
        for part in re.split(r"(?=Mục \d+\.\d+\.)", flat):
            mc = re.match(r"Mục (\d+\.\d+)\.\s*(.*)", part)
            if mc:
                body = re.sub(r"\s*Mục \d+\. [^.]+$", "", mc.group(2)).strip()
                clauses[mc.group(1)] = body
    return PolicyDoc(path, doc_id, "amendment" if is_amend else "base", status,
                     eff.isoformat() if eff else None, title, clauses, targets, titles)


SCOPE_BY_CLAUSE = {"2.2": "domestic", "2.3": "international", "2.4": "tet"}


def build_policy_view(docs: list[PolicyDoc]) -> tuple[list[ClauseView], list[str]]:
    issues: list[str] = []
    bases = [d for d in docs if d.kind == "base"]
    amends = [d for d in docs if d.kind == "amendment"]
    if not bases:
        return [], ["Không tìm thấy văn bản chính sách gốc."]
    if len(bases) > 1:
        issues.append("Có nhiều văn bản chính sách gốc: " + ", ".join(b.path for b in bases) + " – dùng văn bản có hiệu lực muộn nhất.")
    base = max(bases, key=lambda b: b.effective or "")

    for a in amends:
        if a.status == "draft":
            issues.append(f"{a.path}: là DỰ THẢO/chưa ban hành – KHÔNG áp dụng khi tư vấn.")
        elif a.status == "no_effective_date":
            issues.append(f"{a.path}: không có ngày hiệu lực – KHÔNG áp dụng, cần xác nhận với pháp chế.")
        elif a.status == "not_yet_effective":
            issues.append(f"{a.path}: hiệu lực từ {a.effective} (tương lai) – chưa áp dụng.")
    active = sorted([a for a in amends if a.status == "in_force"], key=lambda a: a.effective or "")

    views = []
    for cid, text in base.clauses.items():
        sec = cid.split(".")[0]
        amds = []
        for a in active:
            for art, tgt in a.targets.items():
                if tgt == cid:
                    atext = a.clauses[art]
                    amds.append({
                        "doc": a.doc_id, "path": a.path, "effective": a.effective,
                        "effective_vn": dt.date.fromisoformat(a.effective).strftime("%d/%m/%Y"),
                        "article": art, "text": atext,
                        "partial": "giu nguyen" in fold(atext),
                    })
        if len(amds) > 1:
            issues.append(
                f"Mục {cid} bị sửa đổi {len(amds)} lần ("
                + "; ".join(f"{x['doc']} hiệu lực {x['effective_vn']}" for x in amds)
                + ") – áp dụng văn bản có hiệu lực muộn nhất.")
        rules = parse_rules(text, f"{base.doc_id} Mục {cid}")
        for a in amds:
            new = parse_rules(a["text"], f"{a['doc']} {a['article']}")
            if not new:
                continue
            if a["partial"]:
                for r in new:
                    rules = [x for x in rules if (x.lo, x.hi) != (r.lo, r.hi)] + [r]
            else:
                rules = new
        rules.sort(key=lambda r: -r.lo)
        views.append(ClauseView(cid, base.section_titles.get(sec, ""), text, base.doc_id, amds, rules,
                                SCOPE_BY_CLAUSE.get(cid, "general")))
    return views, issues


def fee_for(rules: list[FeeRule], days: int) -> FeeRule | None:
    for r in rules:
        if days >= r.lo and (r.hi is None or days <= r.hi):
            return r
    return None


def to_jsonable(views: list[ClauseView]) -> list[dict]:
    return [asdict(v) for v in views]
