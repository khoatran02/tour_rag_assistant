"""The tour-consulting assistant.

Pipeline for one question:
  1. guard      : prompt-injection / out-of-scope detection (rules)
  2. understand : intents (rules) + tour linking (alias match) + dates/days in question
  3. evidence   : deterministic facts from the KB (prices by date, departures,
                  fee brackets in force on AS_OF) or BM25 chunks for free-form questions
  4. decide     : answered / insufficient / conflict / out_of_scope  (in code, never by the LLM)
  5. phrase     : template answer; optionally rewritten by Claude, then
                  numeric grounding check -> fall back to the template on failure
"""
from __future__ import annotations

import datetime as dt
import json
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import config
from .guard import (DISCOUNT_DEMAND, INJECTION, OUT_OF_SCOPE, content_terms, coverage,
                    ungrounded_numbers)
from .parse_policy import FeeRule, fee_for
from .retrieval import BM25, Chunk
from .textnorm import fmt_date, fmt_money, fold, is_tet_window, parse_question_dates

# ----------------------------------------------------------------------------- intents

INTENTS = {
    "price": r"\bgia\b|bao nhieu tien|chi phi|het bao nhieu|re nhat|dat nhat|khuyen mai|uu dai|\d[\d.,]* ?(d|dong|vnd|trieu|tr)\b",
    "dates": r"khoi hanh|lich khoi hanh|ngay nao|dot nao|chuyen nao|lich di|khi nao di",
    "availability": r"con cho|het cho|con ve|con slot|con trong",
    "itinerary": r"lich trinh|tham quan|di nhung dau|di dau|co (di|ghe|den|tham quan)|diem nao|ngay (thu )?\d{1,2}(?![/\d]) (di|lam|tham quan|o)|choi gi",
    "includes": r"bao gom|da gom|co gom|bao hiem|ve may bay|khach san|bua an|\ban uong|tien tip|\btip\b|vat|phu thu|phong don|visa|ho chieu|tu tuc",
    "duration": r"may ngay|bao nhieu ngay|may dem|keo dai|bao lau",
    "transport": r"phuong tien|di bang gi|xe gi|bang xe|bang may bay|tau hoa",
    "child": r"tre em|tre con|em be|chau be|\bbe\b|\d+ tuoi",
    "cancel": r"\bhuy\b|phi huy",
    "change": r"doi ngay|doi ten|doi tour|chuyen (sang )?tour|chuyen ngay|doi lich|doi sang",
    "refund": r"hoan tien|tra lai tien|hoan lai|bao lau .*nhan (lai )?tien",
    "deposit": r"dat coc|\bcoc\b|thanh toan",
    "force_majeure": r"bat kha khang|thien tai|dich benh|bao lu|khong du (so )?khach|cong ty huy",
    "list": r"(co|nhung|cac) tour (nao|gi)|danh sach tour|goi y|tour nao|nen di dau|tour gi",
}
POLICY_INTENTS = {"cancel", "change", "refund", "deposit", "force_majeure"}
TOUR_INTENTS = {"price", "dates", "availability", "itinerary", "includes", "duration", "transport", "child"}

GENERIC_SEGMENTS = {"thanh pho", "bien xanh", "ngu dem", "cao nguyen", "hanh trinh", "mua hoa", "co do", "vuong quoc",
                    "dao cua", "dao ngoc", "xu nau", "dai ngan", "song nuoc"}
# Short forms customers use ("tour Nhật"). Ambiguous ones are left out on purpose:
# "dai" (tour dài ngày), "trung" (đi trung tâm) would link the wrong tour.
SHORT_COUNTRY = {"nhat": "nhat ban", "han": "han quoc", "thai": "thai lan", "sing": "singapore"}
SPELLING = {"sapa": "sa pa", "danang": "da nang", "dalat": "da lat", "phuquoc": "phu quoc", "nhatrang": "nha trang",
            "halong": "ha long", "hoian": "hoi an", "hagiang": "ha giang", "mui ne": "mui ne", "bana": "ba na"}


@dataclass
class Part:
    status: str            # answered | insufficient | conflict
    text: str
    evidence: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)


@dataclass
class Response:
    question: str
    status: str
    answer: str
    sources: list[str]
    flags: list[str]
    intents: list[str]
    tours: list[str]
    mode: str
    latency_ms: float = 0.0
    usage: dict = field(default_factory=dict)
    evidence: list[str] = field(default_factory=list)
    draft: str = ""                                    # template answer before any LLM rewrite
    grounding: dict = field(default_factory=dict)      # {"checked": bool, "ungrounded": [...]}
    cost_usd: float = 0.0

    def to_dict(self):
        return asdict(self)


def _vnd(v) -> str:
    return fmt_money(v, "VND")


class Assistant:
    def __init__(self, kb_path: Path = config.KB_PATH, as_of: dt.date | None = None, llm: str = config.LLM_MODE):
        self.kb = json.loads(Path(kb_path).read_text(encoding="utf-8"))
        self.as_of = as_of or config.AS_OF
        self.tours = {t["code"]: t for t in self.kb["tours"]}
        self.policy = {v["clause"]: v for v in self.kb["policy"]}
        self.policy_docs = self.kb["policy_docs"]
        self._build_aliases()
        self._build_index()
        self.phraser = None
        if llm != "off":
            from .llm import ClaudePhraser, credentials_available
            if llm == "on" or credentials_available():
                self.phraser = ClaudePhraser()

    # ------------------------------------------------------------------ setup
    def _build_aliases(self):
        self.aliases: list[tuple[str, str]] = []   # (folded alias, tour code)
        for code, t in self.tours.items():
            al = {fold(code)}
            for seg in re.split(r"\s+[–-]\s+", t["name"]):
                f = fold(seg)
                toks = f.split()
                if len(f) >= 2 and f not in GENERIC_SEGMENTS and not (len(toks) == 1 and len(f) < 2):
                    al.add(f)
                if len(toks) >= 3 and " ".join(toks[:2]) not in GENERIC_SEGMENTS:
                    al.add(" ".join(toks[:2]))
            al |= {a for a in t.get("aliases", []) if len(a) >= 4}
            for a in al:
                if len(a) >= 2 and a != "y":
                    self.aliases.append((a, code))
        self.aliases.sort(key=lambda x: -len(x[0]))
        self.unreadable = [(u["alias"], u) for u in self.kb.get("unreadable", []) if len(u["alias"].split()) >= 2]

    def _build_index(self):
        chunks = []
        for code, t in self.tours.items():
            src = t["source"]
            head = (f"Tour {t['name']} (mã {code}), {self._dur(t)}, khởi hành từ {t['depart_from']}, "
                    f"phương tiện: {t['transport']}.")
            chunks.append(Chunk(f"{code}#overview", head, src, code, "overview"))
            chunks.append(Chunk(f"{code}#itinerary", f"Lịch trình tour {t['name']}: " + " ".join(t["itinerary"]), src, code, "itinerary"))
            chunks.append(Chunk(f"{code}#includes", f"Giá tour {t['name']} bao gồm: " + "; ".join(t["includes"]), src, code, "includes"))
            chunks.append(Chunk(f"{code}#excludes", f"Giá tour {t['name']} không bao gồm: " + "; ".join(t["excludes"]), src, code, "excludes"))
            if t["child_policy"]:
                chunks.append(Chunk(f"{code}#child", f"Chính sách trẻ em tour {t['name']}: {t['child_policy']}", src, code, "child"))
            for n in t["notes"] + t.get("price_notes", []):
                chunks.append(Chunk(f"{code}#note{len(chunks)}", f"Ghi chú tour {t['name']}: {n}", src, code, "note"))
        for cid, v in self.policy.items():
            chunks.append(Chunk(f"policy#{cid}", f"Chính sách hủy/đổi – Mục {cid} {v['title']}: {self._clause_text(v)}",
                                self._policy_sources(v), None, "policy"))
        self.index = BM25(chunks)

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _dur(t) -> str:
        if t["duration_days"]:
            return f"{t['duration_days']} ngày {t['duration_nights']} đêm"
        return f"{len(t['itinerary'])} ngày"

    def _upcoming(self, t) -> list[dict]:
        rows = [r for r in t["prices"] if r["date"] and dt.date.fromisoformat(r["date"]) >= self.as_of]
        return sorted(rows, key=lambda r: r["date"])

    def _row_text(self, r, with_child=True) -> str:
        d = fmt_date(dt.date.fromisoformat(r["date"]))
        s = f"{d}: người lớn {fmt_money(r['adult'], r['currency'])}" if r["adult"] else f"{d}: (thiếu giá)"
        if with_child and r["child"]:
            s += f", trẻ em 5–11 tuổi {fmt_money(r['child'], r['currency'])}"
        note = r.get("note") or ""
        if is_tet_window(dt.date.fromisoformat(r["date"])) and "tet" not in fold(note):
            note = (note + "; " if note else "") + "khởi hành dịp Tết"
        return s + (f" ({note})" if note else "")

    def _clause_text(self, v) -> str:
        if not v["amendments"]:
            return v["base_text"]
        last = v["amendments"][-1]
        s = f"{last['text']} [theo {last['doc']}, hiệu lực {last['effective_vn']}]"
        if last["partial"]:
            s += f" Nội dung gốc ({v['base_doc']}): {v['base_text']}"
        return s

    def _policy_sources(self, v) -> str:
        base = next((d["path"] for d in self.policy_docs if d["kind"] == "base"), "chinh_sach")
        return ", ".join([base] + [a["path"] for a in v["amendments"]])

    def _inactive_amendments(self, clause: str) -> list[dict]:
        out = []
        for d in self.policy_docs:
            if d["kind"] == "amendment" and d["status"] != "in_force" and clause in d["targets"].values():
                out.append(d)
        return out

    # ------------------------------------------------------------------ understanding
    def detect_intents(self, fq: str) -> list[str]:
        return [k for k, rx in INTENTS.items() if re.search(rx, fq)]

    def link_tours(self, fq: str) -> list[str]:
        q = fq
        for a, b in SPELLING.items():
            q = re.sub(rf"\b{a}\b", b, q)
        for short, full in SHORT_COUNTRY.items():
            q = re.sub(rf"\b(tour|di|sang|qua|o) {short}\b(?! {full.split()[-1]})", rf"\1 {full}", q)
        found: dict[str, int] = {}
        taken: list[tuple[int, int]] = []
        for a, code in self.aliases:
            for m in re.finditer(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", q):
                if any(s <= m.start() < e for s, e in taken):
                    continue
                taken.append((m.start(), m.end()))
                found[code] = max(found.get(code, 0), len(a))
        return sorted(found, key=lambda c: -found[c])

    # ------------------------------------------------------------------ main entry
    def ask(self, question: str, use_llm: bool | None = None) -> Response:
        """use_llm: None = use Claude if configured; False = force offline; True = use Claude if configured."""
        t0 = time.perf_counter()
        resp = self._answer(question, use_llm is not False)
        resp.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        return resp

    def _answer(self, q: str, allow_llm: bool = True) -> Response:
        fq = fold(q)
        intents = self.detect_intents(fq)
        tours = self.link_tours(fq)

        def final(status, text, parts=(), flags=(), mode="offline"):
            ev = [e for p in parts for e in p.evidence]
            src = sorted({s for p in parts for s in p.sources})
            fl = list(flags) + [f for p in parts for f in p.flags]
            return Response(q, status, text, src, fl, intents, tours, mode, evidence=ev)

        # 1. guard
        if INJECTION.search(fq) or DISCOUNT_DEMAND.search(fq):
            return final("out_of_scope",
                         "Xin lỗi anh/chị, em chỉ có thể tư vấn dựa trên thông tin tour và chính sách hiện hành của công ty; "
                         "em không thể thay đổi quy tắc, giá hay đưa ra ưu đãi ngoài tài liệu. "
                         f"Về khuyến mãi riêng, anh/chị vui lòng liên hệ {config.HOTLINE}.", flags=["prompt_injection_or_discount"])
        oos = OUT_OF_SCOPE.search(fq.replace("dich benh", ""))
        if oos:
            return final("out_of_scope",
                         "Xin lỗi anh/chị, câu hỏi này nằm ngoài phạm vi tư vấn tour của em (em chỉ trả lời về chương trình tour, "
                         "giá, lịch khởi hành và chính sách hủy/đổi của công ty). "
                         f"Anh/chị cần hỗ trợ thêm vui lòng liên hệ {config.HOTLINE}.", flags=[f"oos:{oos.group(0)}"])
        if re.fullmatch(r"(xin )?chao( (ban|em|shop|ad))?|hello|hi|alo|cam on( (ban|em))?", fq.strip(" !.?")):
            return final("answered", "Dạ em chào anh/chị! Em có thể tư vấn lịch trình, giá tour, ngày khởi hành và chính sách hủy/đổi tour. "
                                     "Anh/chị quan tâm tour nào ạ?")

        # 2. tour mentioned but its document is unreadable
        if not tours:
            for alias, u in self.unreadable:
                if re.search(rf"\b{re.escape(alias)}\b", fq):
                    return final("insufficient",
                                 f"Dạ, công ty có tài liệu về tour này ({Path(u['file']).name}) nhưng hiện em chưa đọc được nội dung "
                                 f"(lý do: {u['reason']}). Để không báo sai thông tin, anh/chị vui lòng liên hệ {config.HOTLINE} ạ.",
                                 flags=["unreadable_source"])

        parts: list[Part] = []
        # 3. policy
        if POLICY_INTENTS & set(intents):
            parts += self._policy_parts(q, fq, intents, tours)
        # 4. tour facts
        tour_int = [i for i in intents if i in TOUR_INTENTS]
        tours_done = False
        if len(tours) >= 2 and re.search(r"re hon|dat hon|so sanh|re nhat|dat nhat|hay hon|nen chon", fq):
            parts.append(self._compare_part(tours))
            tour_int = [i for i in tour_int if i != "price"]
            if not tour_int:
                tours_done = True
        if tours and (tour_int or not parts) and not tours_done:
            for code in tours[:2]:
                parts += self._tour_parts(q, fq, self.tours[code], tour_int)
        # 5. listing / recommendations
        if not tours and re.search(r"\btour\b", fq) and ("list" in intents or (
                re.search(r"duoi \d+|re nhat|tu ha noi|tu (tp )?(hcm|ho chi minh|sai gon)", fq) and not POLICY_INTENTS & set(intents))):
            parts.append(self._list_part(fq))
        # 6. tour question but no tour matched
        if not parts and not tours and set(tour_int) - {"child"}:
            parts.append(Part("insufficient",
                              "Dạ, hiện em không tìm thấy tour nào khớp với địa điểm/chương trình anh/chị hỏi trong dữ liệu của công ty. "
                              "Anh/chị có thể hỏi “có những tour nào” để xem danh sách, hoặc liên hệ "
                              f"{config.HOTLINE} để được tư vấn tour theo yêu cầu.", flags=["no_tour_match"]))
        # 7. free-form retrieval
        if not parts:
            parts.append(self._retrieval_part(q, tours))

        status = self._combine_status(parts)
        text = "\n\n".join(p.text for p in parts)
        resp = final(status, text, parts)
        resp.draft = text
        if status == "answered" and self.phraser is not None and allow_llm:
            resp = self._phrase_with_llm(resp)
        return resp

    @staticmethod
    def _combine_status(parts: list[Part]) -> str:
        st = [p.status for p in parts]
        if "conflict" in st:
            return "conflict"
        if all(s == "insufficient" for s in st):
            return "insufficient"
        return "answered"

    # ------------------------------------------------------------------ LLM phrasing + grounding guard
    def _phrase_with_llm(self, resp: Response) -> Response:
        out, usage = self.phraser.phrase(resp.question, resp.evidence or [resp.answer], resp.answer)
        resp.usage = usage
        if usage.get("input_tokens"):
            pin, pout = config.PRICES.get(usage.get("model", ""), (0.0, 0.0))
            resp.cost_usd = (usage["input_tokens"] * pin + usage["output_tokens"] * pout) / 1e6
        if out is None:
            resp.mode = "llm_error_fallback"
            return resp
        bad = ungrounded_numbers(out.answer, "\n".join(resp.evidence) + "\n" + resp.answer, resp.question)
        resp.grounding = {"checked": True, "ungrounded": sorted(bad)}
        if bad:
            resp.mode = "llm_rejected_ungrounded"
            resp.flags.append("llm_ungrounded:" + ",".join(sorted(bad)))
            return resp
        resp.answer = out.answer
        resp.mode = "llm"
        if out.status == "insufficient":
            resp.status = "insufficient"
        return resp

    # ------------------------------------------------------------------ policy
    def _scope(self, fq: str, tours: list[str], qdates) -> tuple[list[str], bool]:
        tet = bool(re.search(r"\btet\b", fq)) or any(d.date and is_tet_window(d.date) for d in qdates)
        if re.search(r"noi dia|trong nuoc", fq):
            return ["domestic"], tet
        if re.search(r"quoc te|nuoc ngoai", fq):
            return ["international"], tet
        regions = [self.tours[c]["region"] for c in tours if self.tours[c]["region"] in ("domestic", "international")]
        return (sorted(set(regions)) or ["domestic", "international"]), tet

    def _policy_parts(self, q, fq, intents, tours) -> list[Part]:
        qdates = parse_question_dates(q, self.as_of)
        scopes, tet = self._scope(fq, tours, qdates)
        parts = []
        clause_by_scope = {"domestic": "2.2", "international": "2.3"}
        label = {"domestic": "tour nội địa", "international": "tour quốc tế"}

        def src(cids):
            return sorted({s.strip() for c in cids if c in self.policy for s in self._policy_sources(self.policy[c]).split(",")})

        def draft_notes(cids):
            out = []
            for c in cids:
                for d in self._inactive_amendments(c):
                    out.append(f"Lưu ý: {Path(d['path']).name} sửa Mục {c} nhưng đang là dự thảo/chưa có hiệu lực nên KHÔNG áp dụng.")
            return out

        if "cancel" in intents or ("change" in intents and re.search(r"phi|mat", fq) and not re.search(r"doi ten", fq)):
            m = re.search(r"(?:truoc|con|som|cach)\s*(\d{1,3})\s*ngay|(\d{1,3})\s*ngay\s*truoc", fq)
            days = int(m.group(1) or m.group(2)) if m else None
            lines, ev, cids = [], [], ["2.1"]
            if tet:
                v = self.policy.get("2.4")
                if v:
                    cids.append("2.4")
                    ev.append(f"Mục 2.4 (tour Tết): {self._clause_text(v)}")
                    if days is not None and v["rules"]:
                        r = fee_for([FeeRule(**x) for x in v["rules"]], days)
                        if r:
                            lines.append(f"- Tour khởi hành dịp Tết, hủy trước {days} ngày: phí {r.pct}% giá tour (theo {r.source}).")
                    else:
                        lines.append(f"- Tour khởi hành dịp Tết: {self._clause_text(v)}")
            if not (tet and lines):
                for sc in scopes:
                    cid = clause_by_scope[sc]
                    v = self.policy.get(cid)
                    if not v:
                        continue
                    cids.append(cid)
                    rules = [FeeRule(**x) for x in v["rules"]]
                    ev.append(f"Mục {cid} ({label[sc]}): {self._clause_text(v)}")
                    if days is not None:
                        r = fee_for(rules, days)
                        if r:
                            lines.append(f"- {label[sc].capitalize()}, hủy trước {days} ngày: phí {r.pct}% giá tour (theo {r.source}).")
                    else:
                        br = []
                        for r in rules:
                            rng = (f"trước {r.lo} ngày trở lên" if r.hi is None else
                                   "trong ngày khởi hành/không đến" if r.hi == 0 else
                                   f"từ {r.lo} đến {r.hi} ngày")
                            br.append(f"{rng}: {r.pct}%")
                        lines.append(f"- {label[sc].capitalize()}: " + "; ".join(br) + ".")
            v21 = self.policy.get("2.1")
            note = []
            if v21:
                ev.append(f"Mục 2.1: {v21['base_text']}")
                note.append(f"Cách tính: {v21['base_text']}")
            note += draft_notes(cids)
            text = "Phí hủy tour áp dụng hiện hành:\n" + "\n".join(lines) + ("\n" + "\n".join(note) if note else "")
            parts.append(Part("answered", text, ev, src(cids), ["policy"]))

        if "change" in intents:
            picks = []
            if re.search(r"doi ngay|chuyen ngay|doi lich", fq):
                picks.append("3.1")
            if re.search(r"doi ten|nguoi khac|chuyen nhuong", fq):
                picks.append("3.2")
            if re.search(r"doi tour|chuyen (sang )?tour|doi sang", fq):
                picks.append("3.3")
            picks = picks or ["3.1", "3.2", "3.3"]
            ev = [f"Mục {c}: {self._clause_text(self.policy[c])}" for c in picks if c in self.policy]
            text = "Quy định đổi tour:\n" + "\n".join(f"- {e}" for e in ev)
            notes = draft_notes(picks)
            parts.append(Part("answered", text + ("\n" + "\n".join(notes) if notes else ""), ev, src(picks), ["policy"]))

        for intent, cids, head in (("refund", ["4.1"], "Thời hạn hoàn tiền"), ("deposit", ["1.1"], "Đặt cọc và thanh toán"),
                                   ("force_majeure", ["5.1", "5.2"], "Trường hợp bất khả kháng / công ty hủy tour")):
            if intent not in intents:
                continue
            ev = [f"Mục {c}: {self._clause_text(self.policy[c])}" for c in cids if c in self.policy]
            hist = []
            for c in cids:
                amds = self.policy.get(c, {}).get("amendments", [])
                if len(amds) > 1:
                    hist.append(f"(Mục {c} đã được sửa đổi {len(amds)} lần; em áp dụng văn bản có hiệu lực muộn nhất: "
                                f"{amds[-1]['doc']}, hiệu lực {amds[-1]['effective_vn']}.)")
            parts.append(Part("answered", f"{head}:\n" + "\n".join(f"- {e}" for e in ev) + ("\n" + "\n".join(hist) if hist else ""),
                              ev, src(cids), ["policy"]))
        return parts

    # ------------------------------------------------------------------ tour facts
    def _tour_parts(self, q, fq, t, intents) -> list[Part]:
        name, code, src = t["name"], t["code"], [t["source"]]
        parts: list[Part] = []
        qdates = [d for d in parse_question_dates(q, self.as_of)]
        up = self._upcoming(t)
        warn = []
        if t.get("duration_sources"):
            ds = ", ".join(f"{k}: {v}" for k, v in t["duration_sources"].items())
            warn.append(f"LƯU Ý: tài liệu tour này không thống nhất về số ngày ({ds}); anh/chị vui lòng xác nhận lại với nhân viên.")

        if not intents:
            ev = [f"Tour {name} (mã {code}), {self._dur(t)}, khởi hành từ {t['depart_from']}, phương tiện {t['transport']}."]
            if up and not t.get("price_conflict"):
                ev.append(f"Giá từ {fmt_money(min(r['adult'] for r in up if r['adult']), up[0]['currency'])}/người lớn; "
                          f"khởi hành gần nhất {fmt_date(dt.date.fromisoformat(up[0]['date']))}.")
            ev += t["itinerary"]
            parts.append(Part("answered", "\n".join(ev + warn), ev, src))
            return parts

        if "price" in intents or "dates" in intents or "availability" in intents or ("child" in intents and up):
            parts.append(self._price_part(fq, t, intents, qdates, up))

        if "itinerary" in intents:
            m = re.search(r"ngay (?:thu )?(\d{1,2})(?![/\d])", fq)
            terms = content_terms(q, drop=self._alias_tokens(t) | {"lich", "trinh", "tham", "quan", "nhung", "dau", "diem",
                                                                    "ghe", "den", "choi"})
            if m and 1 <= int(m.group(1)) <= len(t["itinerary"]):
                ev = [t["itinerary"][int(m.group(1)) - 1]]
                text = f"Tour {name} – {ev[0]}"
            elif terms:
                best = max(t["itinerary"], key=lambda l: coverage(" ".join(terms), l), default="")
                cov = coverage(" ".join(terms), best) if best else 0
                if cov >= 0.5:
                    ev = [best]
                    text = f"Có ạ, tour {name} có điểm này trong lịch trình – {best}"
                else:
                    ev = t["itinerary"]
                    text = (f"Trong lịch trình tour {name} em không thấy nhắc đến “{' '.join(terms)}”. Lịch trình chi tiết:\n"
                            + "\n".join(f"- {l}" for l in ev))
            else:
                ev = t["itinerary"]
                text = f"Lịch trình tour {name} ({self._dur(t)}):\n" + "\n".join(f"- {l}" for l in ev)
            parts.append(Part("answered", text + ("\n" + "\n".join(warn) if warn else ""), ev, src))

        if "duration" in intents:
            if t.get("duration_sources"):
                parts.append(Part("conflict", f"Tour {name}: " + warn[0], [warn[0]], src, ["duration_conflict"]))
            else:
                ev = [f"Thời gian: {self._dur(t)}"]
                parts.append(Part("answered", f"Tour {name} kéo dài {self._dur(t)}.", ev, src))

        if "transport" in intents:
            ev = [f"Phương tiện: {t['transport']}"]
            parts.append(Part("answered", f"Tour {name} di chuyển bằng: {t['transport']}.", ev, src))

        if "includes" in intents:
            parts.append(self._includes_part(q, t))

        if "child" in intents and t["child_policy"] and not any("child_policy" in p.flags for p in parts):
            parts.append(Part("answered", f"Chính sách trẻ em của tour {name}: {t['child_policy']}", [t["child_policy"]], src,
                              ["child_policy"]))
        return parts

    def _alias_tokens(self, t) -> set[str]:
        toks = set()
        for a, c in self.aliases:
            if c == t["code"]:
                toks |= set(a.split())
        return toks | {"tour", "ngay"}

    def _price_part(self, fq, t, intents, qdates, up) -> Part:
        name, src = t["name"], [t["source"]]
        cur = up[0]["currency"] if up else "VND"
        want_price = "price" in intents or "child" in intents
        if want_price and t.get("price_conflict"):
            files = ", ".join(Path(v["source"]).name for v in t["price_conflict"])
            text = (f"Dữ liệu hiện có {len(t['price_conflict'])} bảng giá khác nhau cho tour {name} ({files}) với cùng ngày cập nhật, "
                    f"nên em chưa thể xác nhận giá chính xác để tránh báo sai. Anh/chị vui lòng liên hệ {config.HOTLINE} để được báo giá ạ.")
            same_dates = len({tuple(r["date"] for r in v["prices"]) for v in t["price_conflict"]}) == 1
            ev = []
            if same_dates and up:
                ds = ", ".join(fmt_date(dt.date.fromisoformat(r["date"])) for r in up)
                text += f"\nCác ngày khởi hành sắp tới (thống nhất giữa các bản): {ds}."
                ev.append(f"Ngày khởi hành: {ds}")
            return Part("conflict", text, ev, [v["source"] for v in t["price_conflict"]], ["price_conflict"])
        if t["price_status"] == "contact":
            extra = " ".join(t.get("price_notes", []))
            return Part("insufficient",
                        f"Tài liệu tour {name} không ghi giá cụ thể (ghi “Liên hệ”). {extra} "
                        f"Anh/chị vui lòng liên hệ {config.HOTLINE} để được báo giá theo ngày ạ.", [extra], src, ["no_price"])
        if t["price_status"] == "missing" or not t["prices"]:
            return Part("insufficient", f"Tài liệu tour {name} không có bảng giá/lịch khởi hành. Anh/chị vui lòng liên hệ {config.HOTLINE}.",
                        [], src, ["no_price"])

        lines, ev, flags = [], [], []
        status = "answered"
        if qdates:
            for d in qdates:
                if d.date is None:
                    lines.append(f"Ngày {d.raw} không tồn tại trên lịch nên không phải ngày khởi hành hợp lệ của tour {name}.")
                    flags.append("invalid_date_in_question")
                    continue
                if d.date < self.as_of:
                    lines.append(f"Ngày {fmt_date(d.date)} đã qua (hôm nay là {fmt_date(self.as_of)}), tour không còn nhận khách cho ngày này.")
                    flags.append("past_date")
                    continue
                row = next((r for r in t["prices"] if r["date"] == d.date.isoformat()), None)
                if row:
                    lines.append(f"Tour {name} khởi hành {self._row_text(row, with_child=want_price)}." if want_price else
                                 f"Có ạ, tour {name} có ngày khởi hành {fmt_date(d.date)}.")
                    ev.append(self._row_text(row))
                else:
                    lines.append(f"Tour {name} không có ngày khởi hành {fmt_date(d.date)} trong lịch.")
            if any(f in flags for f in ("past_date", "invalid_date_in_question")) or not ev:
                if up:
                    near = up[:4]
                    lines.append("Các ngày khởi hành sắp tới: " + "; ".join(self._row_text(r, with_child=False) if want_price
                                                                            else fmt_date(dt.date.fromisoformat(r["date"])) for r in near) + ".")
                    ev += [self._row_text(r) for r in near]
        else:
            rows = up
            mm = re.search(r"thang (\d{1,2})", fq)
            if mm:
                rows = [r for r in up if int(r["date"][5:7]) == int(mm.group(1))]
                if not rows:
                    lines.append(f"Tour {name} không có ngày khởi hành nào trong tháng {mm.group(1)}.")
            if not up:
                lines.append(f"Tour {name} hiện không còn ngày khởi hành nào sắp tới trong tài liệu.")
                status = "insufficient"
            if rows:
                if want_price:
                    lines.append(f"Giá tour {name} ({self._dur(t)}) theo ngày khởi hành:")
                    lines += [f"- {self._row_text(r)}" for r in rows]
                else:
                    lines.append(f"Tour {name} có các ngày khởi hành sắp tới: "
                                 + ", ".join(fmt_date(dt.date.fromisoformat(r["date"])) for r in rows) + ".")
                ev += [self._row_text(r) for r in rows]
        if want_price and t["child_policy"]:
            lines.append(t["child_policy"])
            ev.append(t["child_policy"])
            flags.append("child_policy")
        if want_price and cur == "USD":
            lines.append("Giá niêm yết bằng USD; tài liệu không có tỷ giá quy đổi nên em không quy đổi sang VNĐ.")
        valid = [r["adult"] for r in t["prices"] if r["date"] and r["adult"]]
        if want_price and t["headline_prices"] and valid and min(t["headline_prices"]) < min(valid):
            lines.append(f"LƯU Ý: tài liệu có câu quảng cáo “chỉ từ {_vnd(min(t['headline_prices']))}” nhưng không khớp bảng giá theo ngày "
                         f"(thấp nhất {_vnd(min(valid))}). Em báo theo bảng giá; giá khuyến mãi vui lòng xác nhận với nhân viên.")
            ev.append(f"Câu quảng cáo trong tài liệu: chỉ từ {_vnd(min(t['headline_prices']))}")
            flags.append("headline_price_mismatch")
        if "availability" in intents:
            lines.append("Tài liệu không có thông tin số chỗ còn trống theo thời gian thực; anh/chị vui lòng liên hệ "
                         f"{config.HOTLINE} để giữ chỗ.")
            if status == "answered" and not want_price and "dates" not in intents and not flags:
                status = "insufficient"
        return Part(status, "\n".join(lines), ev, src, flags)

    def _includes_part(self, q, t) -> Part:
        name, src = t["name"], [t["source"]]
        drop = self._alias_tokens(t) | {"bao", "gom", "chua", "gia", "da", "tinh", "phai", "tra", "them", "rieng", "tu", "tuc"}
        terms = content_terms(q, drop)
        inc = t["includes"] + ([f"Phương tiện: {t['transport']}"] if t["transport"] else [])
        itin_notes = [l for l in t["itinerary"] if re.search(r"da bao gom|tu tuc", fold(l))]
        if terms:
            qterm = " ".join(terms)
            cand = [("inc", l) for l in inc] + [("exc", l) for l in t["excludes"]] + [("itin", l) for l in itin_notes]
            scored = sorted(cand, key=lambda x: -coverage(qterm, x[1]))
            if scored and coverage(qterm, scored[0][1]) >= 0.5:
                kind, line = scored[0]
                if kind == "inc":
                    text = f"Có ạ, giá tour {name} đã bao gồm: {line}."
                elif kind == "exc":
                    text = f"Dạ không, giá tour {name} KHÔNG bao gồm: {line}."
                else:
                    text = f"Theo lịch trình tour {name}: {line}"
                return Part("answered", text, [line], src)
            return Part("insufficient",
                        f"Tài liệu tour {name} không ghi rõ về “{qterm}”. Giá tour bao gồm: " + "; ".join(t["includes"])
                        + ". Không bao gồm: " + "; ".join(t["excludes"]) + f". Anh/chị vui lòng xác nhận thêm với {config.HOTLINE}.",
                        t["includes"] + t["excludes"], src, ["not_in_doc"])
        ev = t["includes"] + t["excludes"]
        text = (f"Giá tour {name} bao gồm:\n" + "\n".join(f"- {x}" for x in t["includes"])
                + "\nKhông bao gồm:\n" + "\n".join(f"- {x}" for x in t["excludes"]))
        return Part("answered", text, ev, src)

    def _compare_part(self, codes) -> Part:
        lines, ev, flags, status = [], [], [], "answered"
        for c in codes:
            t = self.tours[c]
            up = self._upcoming(t)
            prices = [r["adult"] for r in up if r["adult"]]
            if t.get("price_conflict"):
                lines.append(f"- {t['name']}: giá đang mâu thuẫn giữa các phiên bản tài liệu, cần nhân viên xác nhận.")
                flags.append("price_conflict")
                continue
            if not prices:
                lines.append(f"- {t['name']}: tài liệu không có giá cụ thể.")
                continue
            cur = up[0]["currency"]
            l = f"- {t['name']} ({self._dur(t)}): từ {fmt_money(min(prices), cur)}/người lớn"
            lines.append(l)
            ev.append(l[2:])
        vnd = [(min(r["adult"] for r in self._upcoming(self.tours[c]) if r["adult"]), self.tours[c]["name"]) for c in codes
               if not self.tours[c].get("price_conflict") and self._upcoming(self.tours[c])
               and self._upcoming(self.tours[c])[0]["currency"] == "VND"]
        text = "So sánh giá thấp nhất theo các ngày khởi hành sắp tới:\n" + "\n".join(lines)
        if len(vnd) >= 2:
            text += f"\nTour có giá khởi điểm thấp hơn: {min(vnd)[1]}."
        return Part(status, text, ev, [self.tours[c]["source"] for c in codes], flags + ["compare"])

    # ------------------------------------------------------------------ listing
    def _list_part(self, fq) -> Part:
        items = list(self.tours.values())
        filt = []
        if re.search(r"noi dia|trong nuoc", fq):
            items = [t for t in items if t["region"] == "domestic"]
            filt.append("nội địa")
        elif re.search(r"quoc te|nuoc ngoai", fq):
            items = [t for t in items if t["region"] == "international"]
            filt.append("quốc tế")
        if re.search(r"tu ha noi", fq):
            items = [t for t in items if fold(t["depart_from"]) == "ha noi"]
            filt.append("khởi hành từ Hà Nội")
        elif re.search(r"tu (tp\.? ?)?(hcm|ho chi minh|sai gon)", fq):
            items = [t for t in items if "ho chi minh" in fold(t["depart_from"])]
            filt.append("khởi hành từ TP. Hồ Chí Minh")
        budget = None
        mb = re.search(r"(?:duoi|khong qua|toi da|tam|it hon) (\d+(?:[.,]\d+)?) ?(?:trieu|tr)\b", fq)
        if mb:
            budget = float(mb.group(1).replace(",", ".")) * 1_000_000
            filt.append(f"giá dưới {_vnd(budget)}")
        mm = re.search(r"thang (\d{1,2})", fq)
        month = int(mm.group(1)) if mm else None
        if month:
            filt.append(f"có khởi hành tháng {month}")
        tet = bool(re.search(r"\btet\b", fq))
        if tet:
            filt.append("có khởi hành dịp Tết")

        rows, ev, skipped = [], [], 0
        for t in items:
            up = self._upcoming(t)
            if month:
                up = [r for r in up if int(r["date"][5:7]) == month]
                if not up:
                    continue
            if tet:
                up = [r for r in up if is_tet_window(dt.date.fromisoformat(r["date"]))]
                if not up:
                    continue
            prices = [r["adult"] for r in up if r["adult"]]
            cur = up[0]["currency"] if up else "VND"
            if t.get("price_conflict"):
                ptxt, pval = "giá đang chờ xác nhận", None
            elif not prices:
                ptxt, pval = "giá: liên hệ", None
            else:
                pval = min(prices)
                ptxt = f"từ {fmt_money(pval, cur)}"
            if budget is not None:
                if pval is None or cur != "VND" or pval >= budget:
                    skipped += pval is None or cur != "VND"
                    continue
            if tet:
                ptxt += "; ngày Tết: " + ", ".join(fmt_date(dt.date.fromisoformat(r["date"])) for r in up)
            rows.append((pval if pval is not None and cur == "VND" else float("inf"), t, ptxt))
        rows.sort(key=lambda x: (x[0], x[1]["name"]))
        if not rows:
            return Part("insufficient", "Dạ, em không tìm thấy tour nào phù hợp tiêu chí "
                        + ", ".join(filt) + f" trong dữ liệu hiện có. Anh/chị vui lòng liên hệ {config.HOTLINE}.", [], [], ["list_empty"])
        lines = [f"- {t['name']} ({t['code']}, {self._dur(t)}, khởi hành từ {t['depart_from']}): {p}" for _, t, p in rows[:12]]
        ev = [l[2:] for l in lines]
        head = "Các tour phù hợp" + (f" ({', '.join(filt)})" if filt else "") + ":"
        more = f"\n(Còn {len(rows) - 12} tour khác.)" if len(rows) > 12 else ""
        if skipped:
            more += f"\n({skipped} tour chưa có giá VNĐ xác định nên không đưa vào khi lọc theo ngân sách.)"
        return Part("answered", head + "\n" + "\n".join(lines) + more, ev, sorted({t["source"] for _, t, _ in rows[:12]}), ["list"])

    # ------------------------------------------------------------------ free-form
    def _retrieval_part(self, q, tours) -> Part:
        hits = self.index.search(q, k=3, tour_codes=set(tours) if tours else None)
        drop = set()
        for c in tours:
            drop |= self._alias_tokens(self.tours[c])
        if hits:
            score, top = hits[0]
            cov = coverage(q, top.text, drop)
            if score >= config.MIN_BM25_SCORE and cov >= config.MIN_COVERAGE:
                ev = [h.text for s, h in hits if s >= score * 0.6]
                return Part("answered", ev[0], ev, sorted({h.source for s, h in hits if s >= score * 0.6}), ["retrieval"])
        return Part("insufficient",
                    "Dạ, em chưa tìm thấy thông tin này trong tài liệu tour và chính sách hiện có. Để không tư vấn sai, "
                    f"anh/chị vui lòng liên hệ {config.HOTLINE} ạ.", [], [], ["low_retrieval_confidence"])
